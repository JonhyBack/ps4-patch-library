"""Interactive GoldHEN patch installer for a PS4 on a trusted LAN."""
import contextlib
import datetime
import ftplib
import hashlib
import io
import ipaddress
import json
import re
import struct
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from verify import ROOT, verify_entry

BASE = "/data/GoldHEN"
PATCHES = BASE + "/patches"
BACKUPS = Path.home() / ".ps4-patch-library" / "backups"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def prompt(label, parse, valid=lambda x: True):
    while True:
        try:
            value = parse(input(label).strip())
            if valid(value):
                return value
        except ValueError:
            pass
        print("Invalid choice. Try again.")


@contextlib.contextmanager
def connect(host, port):
    ftp = ftplib.FTP(timeout=20)
    try:
        ftp.connect(host, port)
        ftp.login()
        yield ftp
    finally:
        ftp.close()


def listing(ftp, directory):
    # GoldHEN provides Unix LIST, including sizes. Never infer absence from a 550.
    rows = []
    ftp.retrlines("LIST " + directory, rows.append)
    result = {}
    for row in rows:
        fields = row.split(maxsplit=8)
        require(len(fields) == 9 and fields[4].isdigit(), f"Unreadable listing in {directory}")
        result[fields[8]] = (fields[0][0], int(fields[4]))
    return result


def read(ftp, path):
    buf = io.BytesIO()
    ftp.retrbinary("RETR " + path, buf.write)
    return buf.getvalue()


def snapshot(ftp, path):
    parent, name = path.rsplit("/", 1)
    entries = listing(ftp, parent)
    matches = [k for k in entries if k.lower() == name.lower()]
    if not matches:
        return None
    require(matches == [name] and entries[name][0] == "-", f"Ambiguous path {path}")
    data = read(ftp, path)
    require(len(data) == entries[name][1], f"Incomplete download of {path}")
    return data


def game_info(data):
    magic, _, keys, values, count = struct.unpack_from("<4sIIII", data)
    require(magic == b"\0PSF" and 20 + count * 16 <= keys <= values <= len(data),
            "Invalid game metadata")
    fields = {}
    for i in range(count):
        key, fmt, size, _, offset = struct.unpack_from("<HHIII", data, 20 + 16 * i)
        if fmt == 0x204:
            name = data[keys + key:data.index(b"\0", keys + key, values)].decode()
            start = values + offset
            require(start + size <= len(data), "Incomplete game metadata")
            fields[name] = data[start:start + size].rstrip(b"\0").decode()
    return fields


def preflight(ftp, tid, spec):
    mounts = listing(ftp, "/mnt/sandbox")
    require(not any(n.startswith(tid + "_") for n in mounts), "Close the game first.")
    info = game_info(read(ftp, f"/system_data/priv/appmeta/{tid}/param.sfo"))
    # The tested Witcher build reports VERSION 04.06 but APP_VER 01.00.
    app = info.get("APP_VER")
    version = info.get("VERSION") if app == "01.00" else app
    require(info.get("TITLE_ID") == tid and version == spec["game_version"].zfill(5),
            f"Wrong game or update. Found {info.get('TITLE_ID')} {version}")
    cfg = read(ftp, BASE + "/config.ini").decode("utf-8-sig")
    for key in ("PluginLoader_Enabled", "Game_Patch_Enabled"):
        require(re.search(rf"(?m)^\s*{key}\s*=\s*1\s*$", cfg), f"Enable {key} first.")
    require(listing(ftp, BASE + "/plugins").get("game_patch.prx", (None,))[0] == "-",
            "Missing game_patch.prx")
    section = None
    enabled = False
    for line in read(ftp, BASE + "/plugins.ini").decode("utf-8-sig").splitlines():
        line = line.split(";", 1)[0].strip()
        if line.startswith("["):
            section = line
        path, _, state = line.partition("=")
        if section in ("[default]", f"[{tid}]") and path.strip() == BASE + "/plugins/game_patch.prx":
            require(state.strip().lower() in ("", "true", "1"), "Game Patch is disabled.")
            enabled = True
    require(enabled, f"Enable game_patch.prx for {tid} in plugins.ini first.")


def same_code(a, b):
    # GoldHEN masks vary in case, spacing and wildcards. Match if one contains the other.
    # FF counts as a wildcard, since verify.py bans it in patterns.
    short, long = sorted(([None if t[0] == "?" or t == "ff" else t
                           for t in re.findall(r"[0-9a-f]{2}|\?{1,2}", mask.lower())]
                          for mask in (a, b)), key=len)
    return bool(short) and any(
        all(x is None or y is None or x == y for x, y in zip(short, long[i:]))
        for i in range(len(long) - len(short) + 1))


def merge_xml(old, patch, tid):
    if old is None or old == patch:
        return patch
    root = ET.fromstring(old)
    require(root.tag == "Patch" and tid in [n.text for n in root.findall("TitleID/ID")],
            f"Existing XML does not list {tid}")
    new = ET.fromstring(patch).find("Metadata")
    key = ("Title", "Name", "AppVer", "AppElf")
    entries = root.findall("Metadata")
    matches = [e for e in entries if all(e.get(k) == new.get(k) for k in key)]
    for e in entries:
        if e in matches:
            continue
        if e.get("AppElf") == new.get("AppElf") and any(
                line.get("Type", "").startswith("mask")
                and same_code(line.get("Address", ""), new.find("PatchList/Line").get("Address"))
                for line in e.findall("PatchList/Line")):
            raise ValueError("Overlapping patch. Review existing entries and INSTALL.md before retrying.")
    if matches:
        require(len(matches) == 1 and len(matches[0].findall("PatchList")) == 1
                and ET.canonicalize(ET.tostring(matches[0].find("PatchList")), strip_text=True)
                == ET.canonicalize(ET.tostring(new.find("PatchList")), strip_text=True),
                "Duplicate or conflicting entry. Review the backup before retrying.")
        return old  # Preserve the installed notes, comments and formatting.
    # Insert before the root closing tag without reserializing other patches.
    ending = re.search(rb"</Patch\s*>\s*\Z", old)
    require(ending, "Unexpected XML ending. Merge manually using INSTALL.md.")
    block = patch[patch.index(b"<Metadata "):patch.index(b"</Metadata>") + len(b"</Metadata>")]
    result = old[:ending.start()] + b"    " + block + b"\n" + old[ending.start():]
    require(len(ET.fromstring(result).findall("Metadata")) == len(entries) + 1, "XML merge failed")
    return result


def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def backup(tid, before):
    BACKUPS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = Path(tempfile.mkdtemp(prefix=f"{tid}-{stamp}-", dir=BACKUPS))
    for path, data in before.items():
        if data is not None:
            dest = folder / path.removeprefix(PATCHES + "/")
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(data)
            require(dest.read_bytes() == data, f"Local backup failed for {path}")
    manifest = {path: digest(data) for path, data in before.items()}
    (folder / "before.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Backup {folder} (null means previously absent)", flush=True)
    return folder


def ensure_dirs(ftp):
    for path in (PATCHES, PATCHES + "/settings", PATCHES + "/xml"):
        parent, name = path.rsplit("/", 1)
        entries = listing(ftp, parent)
        if name not in entries:
            require(not any(n.lower() == name.lower() for n in entries), f"Check case of {path}")
            ftp.mkd(path)
        else:
            require(entries[name][0] == "d", f"Expected directory {path}")


def restore(ftp, path, old, new, saved):
    current = snapshot(ftp, path)
    if current == old:
        return
    require(current in (None, new), f"Concurrent change at {path}. Restore manually.")
    if old is not None:
        require(snapshot(ftp, saved) == old, f"Check original backup at {saved}")
    if current == new:
        ftp.rename(path, saved + ".failed")
    if old is not None:
        ftp.rename(saved, path)
    require(snapshot(ftp, path) == old, f"Restore failed for {path}")


def install(session, tid, spec):
    verify_entry(tid, spec)
    flag = "settings/" + spec["activation"]
    xml = f"xml/{tid}.xml"
    files = {PATCHES + "/" + p: (ROOT / p).read_bytes() for p in (flag, xml)}
    staged = {}
    attempted = []
    with session() as ftp:
        preflight(ftp, tid, spec)
        ensure_dirs(ftp)
        before = {path: snapshot(ftp, path) for path in files}
        folder = backup(tid, before)
        xml_path = PATCHES + "/" + xml
        files[xml_path] = merge_xml(before[xml_path], files[xml_path], tid)
        changed = [p for p in files if before[p] != files[p]]
        suffix = "." + folder.name
    try:
        if changed:
            with session() as ftp:
                preflight(ftp, tid, spec)
                for path in changed:
                    temp = path + suffix + ".part"
                    require(snapshot(ftp, temp) is None, f"Staging conflict at {temp}")
                    staged[path] = temp
                    ftp.storbinary("STOR " + temp, io.BytesIO(files[path]))
                    require(snapshot(ftp, temp) == files[path], f"Staging mismatch at {temp}")
                for path in files:
                    require(snapshot(ftp, path) == before[path], f"Changed during backup: {path}")
                for path in changed:
                    saved = path + suffix + ".bak"
                    require(snapshot(ftp, saved) is None and snapshot(ftp, path) == before[path],
                            f"Concurrent change at {path}")
                    attempted.append(path)
                    if before[path] is not None:
                        ftp.rename(path, saved)
                        require(snapshot(ftp, saved) == before[path], f"Backup mismatch at {saved}")
                    ftp.rename(staged[path], path)
                    del staged[path]
                    require(snapshot(ftp, path) == files[path], f"Upload mismatch at {path}")
        with session() as ftp:
            for path, data in files.items():
                require(snapshot(ftp, path) == data, f"Fresh readback mismatch at {path}")
    except (Exception, KeyboardInterrupt):
        if attempted or staged:
            print("Install interrupted. Checking original files before restoring.", file=sys.stderr)
            try:
                with session() as ftp:
                    for path in reversed(attempted):
                        restore(ftp, path, before[path], files[path], path + suffix + ".bak")
                    for path, temp in staged.items():
                        data = snapshot(ftp, temp)
                        if data is not None:
                            require(files[path].startswith(data), f"Unexpected contents at {temp}")
                            ftp.delete(temp)
                print("Recovery checks completed.", file=sys.stderr)
            except Exception as error:
                print(f"Automatic recovery incomplete. Check {folder} and INSTALL.md. {error}", file=sys.stderr)
        raise
    report = {path: digest(data) for path, data in files.items()}
    (folder / "verified.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Installed and verified." if changed else "Already installed and verified.")
    print("Launch the game and check FPS during gameplay.")


def main():
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    require(catalog, "Empty catalog")
    print("GoldHEN FTP installer · Close the game and Cheats Manager first.")
    host = str(prompt("PS4 IPv4 address: ", ipaddress.IPv4Address))
    port = prompt("FTP port [2121]: ", lambda s: int(s or "2121"), lambda n: 1 <= n <= 65535)
    for i, (tid, spec) in enumerate(catalog.items(), 1):
        require(re.fullmatch(r"CUSA[0-9]{5}", tid), "Invalid title ID")
        title = ET.parse(ROOT / "xml" / f"{tid}.xml").find("Metadata").get("Title")
        print(f"{i}. {title} · {tid} · game {spec['game_version']} · patch {spec['patch_version']}")
    number = prompt("Game number: ", int, lambda n: 1 <= n <= len(catalog))
    tid = list(catalog)[number - 1]
    if input(f"Install {tid} on {host}:{port}? [y/N] ").strip().lower() not in ("y", "yes"):
        print("Cancelled.")
        return
    install(lambda: connect(host, port), tid, catalog[tid])


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("Interrupted.")
    except ftplib.all_errors + (ValueError, KeyError, ET.ParseError, struct.error) as error:
        sys.exit(f"Installer stopped. {error}")

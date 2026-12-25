"""Validate the patch library, check a local ELF or build individual ZIPs."""
import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def settings_name(entry, title_id):
    # GoldHEN game_patch/source/patch.cpp, patch_hash_calc
    path = f"/data/GoldHEN/patches/xml/{title_id}.xml"
    key = entry["Title"] + entry["Name"] + entry["AppVer"] + path + entry["AppElf"]
    value = 5381
    for byte in key.encode("ascii"):
        value = ((value * 33) ^ byte) & 0xffffffffffffffff
    return f"0x{value:016x}.txt"


def verify_entry(title_id, spec):
    check(re.fullmatch(r"CUSA[0-9]{5}", title_id), "Invalid title ID")
    root = ET.parse(ROOT / "xml" / f"{title_id}.xml").getroot()
    check(root.tag == "Patch" and [n.tag for n in root] == ["TitleID", "Metadata"]
          and [n.tag for n in root[0]] == ["ID"] and root[0][0].text == title_id,
          f"{title_id}: unexpected title or XML structure")
    entry = root[1]
    check(entry.get("AppVer") == "mask" and entry.get("AppElf") == "eboot.bin"
          and entry.get("PatchVer") == spec["patch_version"],
          f"{title_id}: unexpected version or target")
    check([n.tag for n in entry.iter()] == ["Metadata", "PatchList", "Line"]
          and entry[0][0].attrib == {"Type": "mask", "Address": spec["address"],
                                     "Offset": spec["offset"], "Value": spec["value"]},
          f"{title_id}: patch line differs from catalog")
    pattern = bytes.fromhex(spec["address"])
    value = bytes.fromhex(spec["value"])
    offset = int(spec["offset"])
    check(0 < len(pattern) < 256 and 255 not in pattern and pattern.hex(" ") == spec["address"]
          and spec["offset"] == f"+{offset}" and offset >= 0 and value
          and value.hex() == spec["value"] and offset + len(value) <= len(pattern)
          and pattern[offset:offset + len(value)] != value, f"{title_id}: invalid mask edit")
    name = settings_name(entry.attrib, title_id)
    check(name == spec["activation"], f"{title_id}: activation filename mismatch")
    check((ROOT / "settings" / name).read_bytes() == b"1\n", f"{title_id}: invalid activation")
    print(f"OK {title_id} · {entry.get('Title')} · {spec['game_version']} · {name}")


def verify_elf(catalog, path):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    matches = [tid for tid, spec in catalog.items() if spec["elf_sha256"] == digest]
    check(len(matches) == 1, "No unique reference build for this executable")
    title_id = matches[0]
    spec = catalog[title_id]
    pattern = bytes.fromhex(spec["address"])
    pos = int(spec["pattern_offset"], 16)
    check(data.find(pattern) == pos and pos >= 0 and data.find(pattern, pos + 1) == -1,
          f"{title_id}: expected one match at {pos:#x}")
    sample = bytearray(data[pos:pos + len(pattern)])
    start = int(spec["offset"])
    value = bytes.fromhex(spec["value"])
    sample[start:start + len(value)] = value
    # Each supported edit changes either the flip-rate argument or the 30.0 FPS option.
    edits = {bytes.fromhex("be01000000"): bytes.fromhex("be00000000"),
             bytes.fromhex("c7000000f041"): bytes.fromhex("c70000007042")}
    check(any(pattern.startswith(old) and sample == new + pattern[len(old):]
              for old, new in edits.items()), f"{title_id}: unexpected simulated edit")
    print(f"OK {title_id} · reference SHA-256, unique match and simulated edit")


def pack(directory, catalog):
    directory.mkdir(parents=True, exist_ok=True)
    for title_id, spec in catalog.items():
        name = f"{spec['slug']}-{title_id}-{spec['game_version']}-v{spec['patch_version']}.zip"
        check(re.fullmatch(r"[A-Za-z0-9._-]+", name), "Invalid archive filename")
        files = ["INSTALL.md", f"xml/{title_id}.xml", f"settings/{spec['activation']}"]
        with zipfile.ZipFile(directory / name, "w") as archive:
            for rel in files:
                # Use fixed timestamps and an explicit file list for reproducible downloads.
                archive.writestr(zipfile.ZipInfo(rel), (ROOT / rel).read_bytes())
        print(f"Built {directory / name}")


def verify_readme(catalog, text):
    rows = [line for line in text.splitlines() if line.startswith("|") and "](xml/" in line]
    check(len(rows) == len(catalog), "README.md: expected one table row per catalog title")
    for title_id, spec in catalog.items():
        name = spec["activation"]
        row = (f"| {spec['game_version']} | v{spec['patch_version']} "
               f"| [{title_id}](xml/{title_id}.xml) | [{name}](settings/{name}) |")
        check(any(line.endswith(row) for line in rows), f"{title_id}: README.md row differs from catalog")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, nargs="?", help="optional local reference ELF")
    parser.add_argument("--pack", type=Path, metavar="DIR", help="write one ZIP per game")
    args = parser.parse_args()
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    check(catalog, "Empty catalog")
    for title_id, spec in catalog.items():
        verify_entry(title_id, spec)
    expected = {spec["activation"] for spec in catalog.values()}
    check(len(expected) == len(catalog), "Duplicate activation key")
    check({p.name for p in (ROOT / "settings").glob("*.txt")} == expected, "Extra activation files")
    check({p.stem for p in (ROOT / "xml").glob("*.xml")} == set(catalog), "Extra XML files")
    verify_readme(catalog, (ROOT / "README.md").read_text(encoding="utf-8"))
    if args.executable:
        verify_elf(catalog, args.executable)
    if args.pack:
        pack(args.pack, catalog)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ET.ParseError, ValueError, KeyError) as error:
        raise SystemExit(str(error)) from error

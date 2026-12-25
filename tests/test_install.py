"""Installer regression tests. No network, game files or console required."""
import contextlib
import ftplib
import io
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import install


class TransferTests(unittest.TestCase):
    tid = "CUSA43980"
    spec = json.loads((install.ROOT / "catalog.json").read_text())[tid]
    xml = f"{install.PATCHES}/xml/{tid}.xml"
    flag = f"{install.PATCHES}/settings/{spec['activation']}"
    existing = (b'<Patch><TitleID><ID>CUSA43980</ID></TitleID><!-- custom -->'
                b'<Metadata Name="Other"><PatchList/></Metadata></Patch>')

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.backups = Path(temp.name)
        self.files = {self.xml: self.existing, self.flag: b"0\n"}
        self.sessions = 0
        self.uploads = []
        self.fail_xml = False

    def session(self):
        self.sessions += 1
        return contextlib.nullcontext(self)

    def storbinary(self, command, stream):
        path = command.removeprefix("STOR ")
        self.uploads.append(path)
        self.files[path] = stream.read()

    def rename(self, src, dest):
        if self.fail_xml and dest == self.xml and src.endswith(".part"):
            raise ftplib.error_perm("550 rename failed")
        self.assertNotIn(dest, self.files)
        self.files[dest] = self.files.pop(src)

    def delete(self, path):
        del self.files[path]

    def run_install(self):
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            stack.enter_context(patch.object(install, "BACKUPS", self.backups))
            stack.enter_context(patch.object(install, "preflight"))
            stack.enter_context(patch.object(install, "ensure_dirs"))
            stack.enter_context(patch.object(install, "snapshot", lambda ftp, p: ftp.files.get(p)))
            install.install(self.session, self.tid, self.spec)

    def test_backup_merge_verify_and_repeat(self):
        self.run_install()
        self.assertEqual(self.sessions, 3)
        self.assertTrue(self.uploads[0].startswith(self.flag + "."))
        self.assertTrue(self.files[self.xml].startswith(self.existing[:-8]))
        self.assertEqual(self.files[self.flag], b"1\n")
        folder, = self.backups.iterdir()
        self.assertEqual((folder / "xml/CUSA43980.xml").read_bytes(), self.existing)
        report = json.loads((folder / "verified.json").read_text())
        self.assertEqual(report[self.xml], install.digest(self.files[self.xml]))
        self.run_install()
        self.assertEqual(len(self.uploads), 2)
        self.assertEqual(self.files[self.xml].count(b'Name="60 FPS'), 1)

    def test_failure_restores_originals_and_absent_paths(self):
        for initial in (dict(self.files), {}):
            with self.subTest(existing=bool(initial)):
                self.files = initial.copy()
                self.fail_xml = True
                with self.assertRaises(ftplib.error_perm):
                    self.run_install()
                for path in (self.flag, self.xml):
                    self.assertEqual(self.files.get(path), initial.get(path))
                self.assertFalse(any(p.endswith(".part") for p in self.files))

    def test_wrong_title_and_conflicting_patch_stop_before_upload(self):
        xml = (install.ROOT / "xml/CUSA43980.xml").read_bytes()
        for bad in (xml.replace(b"CUSA43980", b"CUSA43978"), xml.replace(b"7042", b"0000")):
            self.files[self.xml] = bad
            with self.assertRaises(ValueError):
                self.run_install()
            self.assertFalse(self.uploads)

    def test_concurrent_edit_is_preserved(self):
        saved = self.xml + ".bak"
        self.files[saved] = self.existing
        self.files[self.xml] = b"newer edit"
        with patch.object(install, "snapshot", lambda ftp, p: ftp.files.get(p)):
            with self.assertRaisesRegex(ValueError, "Concurrent change"):
                install.restore(self, self.xml, self.existing, b"expected", saved)
        self.assertEqual(self.files[self.xml], b"newer edit")

    def test_equivalent_masks_conflict(self):
        new = (install.ROOT / "xml/CUSA43980.xml").read_bytes()
        address = self.spec["address"]
        cases = {address: True, address.upper(): True, address.replace(" ", ""): True,
                 address[:-9]: True, "90 " + address: True, address.replace("f0", "??"): True,
                 address.replace("0f 4e 73", "0f 51 71"): False, "": False}
        for mask, conflict in cases.items():
            with self.subTest(mask=mask):
                old = new.replace(address.encode(), mask.encode()).replace(b'Name="', b'Name="Other ')
                if conflict:
                    with self.assertRaisesRegex(ValueError, "Overlapping patch"):
                        install.merge_xml(old, new, self.tid)
                else:
                    self.assertEqual(install.merge_xml(old, new, self.tid).count(b"<Metadata "), 2)


def sfo(**fields):
    keys = values = index = b""
    for name, value in fields.items():
        data = value.encode() + b"\0"
        index += struct.pack("<HHIII", len(keys), 0x204, len(data), len(data), len(values))
        keys += name.encode() + b"\0"
        values += data
    start = 20 + len(index)
    return struct.pack("<4sIIII", b"\0PSF", 0x101, start, start + len(keys), len(fields)) + index + keys + values


class FakeFTP:
    """Files and directories served through the raw FTP calls the installer uses."""

    def __init__(self, files, dirs=()):
        self.files, self.dirs = files, set(dirs)

    def retrlines(self, command, callback):
        parent = command.removeprefix("LIST ")
        if parent not in self.dirs:
            raise ftplib.error_perm("550 denied")
        for path in self.dirs:
            if path.rpartition("/")[0] == parent:
                callback(f"drwxr-xr-x 1 ftp ftp 0 Dec 12 12:00 {path.rpartition('/')[2]}")
        for path, data in self.files.items():
            if path.rpartition("/")[0] == parent:
                callback(f"-rw-r--r-- 1 ftp ftp {len(data)} Dec 12 12:00 {path.rpartition('/')[2]}")

    def retrbinary(self, command, callback):
        callback(self.files[command.removeprefix("RETR ")])

    def mkd(self, path):
        self.dirs.add(path)


class PreflightTests(unittest.TestCase):
    tid = "CUSA05571"
    spec = json.loads((install.ROOT / "catalog.json").read_text())[tid]
    param = f"/system_data/priv/appmeta/{tid}/param.sfo"
    config = install.BASE + "/config.ini"
    plugins = install.BASE + "/plugins.ini"
    prx = install.BASE + "/plugins/game_patch.prx"

    def setUp(self):
        self.ftp = FakeFTP({
            self.param: sfo(APP_VER="01.00", TITLE_ID=self.tid, VERSION="04.06"),
            self.config: b"PluginLoader_Enabled=1\nGame_Patch_Enabled = 1\n",
            self.plugins: f"[default]\n{self.prx}=true ; on\n".encode(),
            self.prx: b"prx",
        }, ["/mnt/sandbox", install.BASE, install.BASE + "/plugins"])

    def preflight(self):
        install.preflight(self.ftp, self.tid, self.spec)

    def test_accepts_supported_setups(self):
        self.preflight()
        self.ftp.files[self.param] = sfo(APP_VER="04.06", TITLE_ID=self.tid, VERSION="01.00")
        self.ftp.files[self.plugins] = f"[{self.tid}]\n{self.prx}\n".encode()
        self.preflight()

    def test_running_game_stops(self):
        self.ftp.dirs.add(f"/mnt/sandbox/{self.tid}_000")
        with self.assertRaisesRegex(ValueError, "Close the game"):
            self.preflight()

    def test_unsafe_setups_stop(self):
        cases = [
            (self.param, sfo(APP_VER="01.00", TITLE_ID=self.tid, VERSION="01.00"), "Wrong game or update"),
            (self.param, sfo(APP_VER="04.06", TITLE_ID="CUSA05573"), "Wrong game or update"),
            (self.param, b"X" * 40, "Invalid game metadata"),
            (self.param, self.ftp.files[self.param][:-3], "Incomplete game metadata"),
            (self.config, b"PluginLoader_Enabled=0\nGame_Patch_Enabled=1\n", "Enable PluginLoader_Enabled"),
            (self.config, b"PluginLoader_Enabled=1\n", "Enable Game_Patch_Enabled"),
            (self.plugins, f"[default]\n{self.prx}=false\n".encode(), "Game Patch is disabled"),
            (self.plugins, f"[CUSA00001]\n{self.prx}=true\n".encode(), "Enable game_patch.prx"),
            (self.plugins, f"[default]\n;{self.prx}=true\n".encode(), "Enable game_patch.prx"),
        ]
        for path, data, message in cases:
            with self.subTest(message=message, data=data), patch.dict(self.ftp.files, {path: data}):
                with self.assertRaisesRegex(ValueError, message):
                    self.preflight()
        del self.ftp.files[self.prx]
        with self.assertRaisesRegex(ValueError, "Missing game_patch.prx"):
            self.preflight()

    def test_snapshot_never_guesses(self):
        self.assertEqual(install.snapshot(self.ftp, self.prx), b"prx")
        self.assertIsNone(install.snapshot(self.ftp, install.BASE + "/absent"))
        with self.assertRaises(ftplib.error_perm):
            install.snapshot(self.ftp, "/denied/file")
        with self.assertRaisesRegex(ValueError, "Ambiguous path"):
            install.snapshot(self.ftp, self.prx.upper().replace(install.BASE.upper(), install.BASE)
                             .replace("/PLUGINS/", "/plugins/"))
        with patch.object(install, "read", return_value=b"p"):
            with self.assertRaisesRegex(ValueError, "Incomplete download"):
                install.snapshot(self.ftp, self.prx)
        with patch.object(self.ftp, "retrlines", lambda command, callback: callback("total 0")):
            with self.assertRaisesRegex(ValueError, "Unreadable listing"):
                install.snapshot(self.ftp, self.prx)

    def test_ensure_dirs(self):
        for _ in range(2):
            install.ensure_dirs(self.ftp)
            self.assertLessEqual({install.PATCHES, install.PATCHES + "/xml",
                                  install.PATCHES + "/settings"}, self.ftp.dirs)
        self.ftp.dirs.remove(install.PATCHES + "/xml")
        self.ftp.dirs.add(install.PATCHES + "/XML")
        with self.assertRaisesRegex(ValueError, "Check case"):
            install.ensure_dirs(self.ftp)

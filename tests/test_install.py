"""Installer regression tests. No network, game files or console required."""
import contextlib
import ftplib
import io
import json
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

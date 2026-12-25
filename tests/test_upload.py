"""Upload tests with no network or console access."""
import contextlib
import ftplib
import io
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from unittest.mock import patch

import upload


class UploadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = PurePosixPath("/data/Incoming files")
        self.local = Path(tmp.name) / "sample file.txt"
        self.final = str(self.folder / self.local.name)
        self.data = b"12345678" * 1024 + b"!"
        self.local.write_bytes(self.data)
        self.files = {}
        self.stores = []
        self.sessions = 0
        self.drop = 0
        self.corrupt = False
        self.before_rename = False

    def session(self):
        self.sessions += 1
        return contextlib.nullcontext(self)

    def retrlines(self, command, callback):
        self.assertEqual(command, "LIST " + str(self.folder))
        for path, data in self.files.items():
            callback(f"-rw-r--r-- 1 ftp ftp {len(data)} Dec 12 12:00 {PurePosixPath(path).name}")

    def voidcmd(self, command):
        self.assertEqual(command, "TYPE I")

    def size(self, path):
        return len(self.files[path])

    def storbinary(self, command, source, block, callback, rest):
        path = command.removeprefix("STOR ")
        self.assertTrue(path.endswith(".part"))
        self.assertEqual(source.tell(), rest or 0)
        self.stores.append(rest)
        self.files[path] = self.files.get(path, b"")[:rest] if rest else b""
        while part := source.read(block):
            self.files[path] += part
            callback(part)
            if self.drop:
                self.drop -= 1
                raise ConnectionResetError("interrupted")
        if self.corrupt:
            self.files[path] = b"!" + self.files[path][1:]

    def retrbinary(self, command, callback, block):
        data = self.files[command.removeprefix("RETR ")]
        for offset in range(0, len(data), block):
            callback(data[offset:offset + block])
        if self.before_rename:
            self.files[self.final] = b"created during readback"

    def rename(self, src, dst):
        self.assertNotIn(dst, self.files)
        self.files[dst] = self.files.pop(src)

    def send(self, retries=1):
        with self.local.open("rb") as source, contextlib.redirect_stdout(io.StringIO()), \
                patch.object(upload, "BLOCK", 1024), patch.object(upload.time, "sleep"):
            upload.transfer(self.session, source, self.folder, self.local.name, retries)

    def test_reconnect_and_resume(self):
        self.drop = 1
        self.send()
        self.assertEqual(self.stores, [None, 1024])
        self.assertEqual(self.sessions, 3)
        self.assertEqual(self.files, {self.final: self.data})

    def test_progress_resets_retry_count(self):
        self.drop = 4
        self.send(retries=1)
        self.assertEqual(self.stores, [None, 1024, 2048, 3072, 4096])
        self.assertEqual(self.files, {self.final: self.data})

    def test_retries_stop_without_progress(self):
        with patch.object(self, "storbinary", side_effect=ConnectionResetError) as store:
            with self.assertRaises(ConnectionResetError):
                self.send(retries=2)
        self.assertEqual(store.call_count, 3)

    def test_resume_beyond_four_gib(self):
        # Simulate a large prefix without allocating it. Stop at the first STOR.
        offset = 2**32 + 123
        with patch.object(upload, "fingerprint", return_value=(offset + 10, 0, 0)), \
                patch.object(upload, "local_digest", return_value="00" * 32), \
                patch.object(upload, "remote_size", side_effect=[None, offset]), \
                patch.object(self, "storbinary", side_effect=ConnectionResetError) as store, \
                contextlib.redirect_stdout(io.StringIO()), self.local.open("rb") as source:
            with self.assertRaises(ConnectionResetError):
                upload.transfer(self.session, source, self.folder, self.local.name, 0)
            self.assertEqual(source.tell(), offset)
            self.assertEqual(store.call_args.kwargs["rest"], offset)

    def test_restart_and_repeat(self):
        self.drop = 1
        with self.assertRaises(ConnectionResetError):
            self.send(retries=0)
        self.assertNotIn(self.final, self.files)
        self.send()
        self.send()
        self.assertEqual(self.stores, [None, 1024])
        self.assertEqual(self.files, {self.final: self.data})

    def test_new_source_ignores_stale_partial(self):
        self.drop = 1
        with self.assertRaises(ConnectionResetError):
            self.send(retries=0)
        self.local.write_bytes(self.data[::-1])
        self.send()
        self.assertEqual(self.stores, [None, None])
        self.assertEqual(self.files[self.final], self.data[::-1])

    def test_corrupt_partial_is_never_published(self):
        self.corrupt = True
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            self.send()
        self.assertNotIn(self.final, self.files)

    def test_existing_destination_is_preserved(self):
        for original in (b"short", self.data[::-1]):
            self.files[self.final] = original
            with self.assertRaises(ValueError):
                self.send()
            self.assertEqual(self.files[self.final], original)
        self.assertFalse(self.stores)

    def test_destination_created_during_transfer(self):
        self.before_rename = True
        with self.assertRaisesRegex(ValueError, "Destination appeared"):
            self.send()
        self.assertEqual(self.files[self.final], b"created during readback")

    def test_permission_error_does_not_trigger_retry(self):
        with patch.object(self, "retrlines", side_effect=ftplib.error_perm("550 denied")):
            with self.assertRaises(ftplib.error_perm):
                self.send()
        self.assertEqual(self.sessions, 1)
        self.assertFalse(self.stores)

    def test_empty_file(self):
        self.local.write_bytes(b"")
        self.send()
        self.assertEqual(self.files, {self.final: b""})

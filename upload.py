"""Upload one file to an existing PS4 folder over passive FTP, with automatic resume."""
import argparse
import ftplib
import hashlib
import ipaddress
import os
from pathlib import Path, PurePosixPath
import sys
import time

from install import connect, listing, prompt, require

BLOCK = 256 * 1024


class Progress:
    def __init__(self, label, total, offset=0):
        self.label, self.total = label, total
        self.done = self.offset = offset
        self.start = time.monotonic()
        self.last = None
        self.advance(0)

    def advance(self, count):
        self.done += count
        now = time.monotonic()
        if self.last is not None and now - self.last < 0.25 and self.done < self.total:
            return
        self.last = now
        ratio = self.done / self.total if self.total else 1
        rate = (self.done - self.offset) / max(now - self.start, 0.001)
        seconds = int((self.total - self.done) / rate) if rate else 0
        eta = f"{seconds // 3600}:{seconds // 60 % 60:02}:{seconds % 60:02}" if rate else "--:--:--"
        bar = ("#" * int(20 * ratio)).ljust(20, "-")
        print(f"\r{self.label:7} [{bar}] {ratio:6.2%}  {self.done / 2**20:.1f}/"
              f"{self.total / 2**20:.1f} MiB  {rate / 2**20:.1f} MiB/s  ETA {eta}   ",
              end="\n" if self.done == self.total else "", flush=True)


def fingerprint(source):
    stat = os.fstat(source.fileno())
    return stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def local_digest(source, total):
    meter = Progress("Hash", total)
    digest = hashlib.sha256()
    while chunk := source.read(BLOCK):
        digest.update(chunk)
        meter.advance(len(chunk))
    return digest.hexdigest()


def remote_size(ftp, directory, name):
    # Check the listing before treating a file as absent. A 550 can mean access denied.
    entries = listing(ftp, str(directory))
    matches = [n for n in entries if n.casefold() == name.casefold()]
    if not matches:
        return None
    require(matches == [name] and entries[name][0] == "-", f"Ambiguous remote path: {name}")
    ftp.voidcmd("TYPE I")
    size = ftp.size(str(directory / name))
    require(size is not None and size >= 0, f"Missing binary size for {name}")
    return size


def verify_remote(ftp, path, total, expected):
    meter = Progress("Verify", total)
    digest = hashlib.sha256()

    def consume(chunk):
        require(meter.done + len(chunk) <= total, "Remote data exceeds source size")
        digest.update(chunk)
        meter.advance(len(chunk))

    ftp.retrbinary(f"RETR {path}", consume, BLOCK)
    if meter.done != total:
        raise EOFError("Interrupted verification")
    require(digest.hexdigest() == expected, f"SHA-256 mismatch. Inspect {path} before retrying.")


def transfer(session, source, directory, name, retries):
    original = fingerprint(source)
    total = original[0]
    expected = local_digest(source, total)
    # Include both destination name and content so unrelated uploads never share a prefix.
    key = hashlib.sha256(name.encode() + bytes.fromhex(expected)).hexdigest()
    part = f"ps4-upload-{key}.part"
    staging, final = directory / part, directory / name
    require(name != part, "Reserved upload name")
    print(f"Temporary file  {staging}")
    renamed = False
    attempt = stored = 0
    while True:
        try:
            require(fingerprint(source) == original, "Source changed. Run again with a stable file.")
            with session() as ftp:
                size = remote_size(ftp, directory, name)
                if size is not None:
                    require(size == total, f"Destination already exists. Refusing to overwrite {final}")
                    if not renamed:
                        print("Checking existing destination without overwriting it.")
                        verify_remote(ftp, final, total, expected)
                    break
                require(not renamed, f"Final file missing after rename: {final}")
                remote = remote_size(ftp, directory, part)
                offset = remote or 0
                require(offset <= total, f"Partial file is too large. Inspect {staging}")
                if offset > stored:
                    attempt, stored = 0, offset
                if remote != total:
                    if offset:
                        print(f"Resuming from byte {offset:,}.")
                    source.seek(offset)
                    meter = Progress("Upload", total, offset)
                    ftp.storbinary(f"STOR {staging}", source, BLOCK,
                                   callback=lambda chunk: meter.advance(len(chunk)), rest=offset or None)
                    require(fingerprint(source) == original, "Source changed during upload.")
            # A fresh connection checks what was actually stored, even after an interrupted STOR.
            with session() as ftp:
                require(remote_size(ftp, directory, part) == total,
                        f"Unexpected stored size. Check server upload resume support and {staging}")
                verify_remote(ftp, staging, total, expected)
                require(fingerprint(source) == original, "Source changed during verification.")
                require(remote_size(ftp, directory, name) is None, f"Destination appeared: {final}")
                ftp.rename(str(staging), str(final))
                renamed = True
                require(remote_size(ftp, directory, name) == total, "Final size check failed")
            break
        except (ftplib.error_temp, EOFError, OSError) as error:
            if attempt == retries:
                raise
            delay = min(2 ** (attempt + 1), 30)
            print(f"\nConnection interrupted ({error}). Retry {attempt + 1}/{retries} in {delay}s.")
            time.sleep(delay)
            attempt += 1
    print(f"Verified {final} ({total:,} bytes)\nSHA-256  {expected}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path, help="local file")
    parser.add_argument("--host", type=ipaddress.IPv4Address, help="PS4 IPv4 address")
    parser.add_argument("--port", type=int, help="FTP port (default 2121)")
    parser.add_argument("--directory", help="existing absolute PS4 directory (default /data)")
    parser.add_argument("--retries", type=int, default=5, help="reconnect attempts without upload progress (default 5)")
    args = parser.parse_args()
    if args.file is None:
        args.file = Path(input("Local file path: ").strip())
    path = args.file.expanduser()
    require(path.is_file(), f"Not a regular file: {path}")
    host = args.host or prompt("PS4 IPv4 address: ", ipaddress.IPv4Address)
    port = args.port
    if port is None:
        port = prompt("FTP port [2121]: ", lambda s: int(s or "2121"), lambda n: 1 <= n <= 65535)
    require(1 <= port <= 65535 and args.retries >= 0, "Invalid port or retry count")
    target = args.directory or input("PS4 destination folder [/data]: ").strip() or "/data"
    directory = PurePosixPath(target)
    require(directory.root == "/" and ".." not in directory.parts, "Use an absolute PS4 folder")
    require(path.name == path.name.strip() and all(c.isprintable() for c in target + path.name),
            "Invalid FTP path or filename")
    print(f"{path} → {host}:{port}{directory / path.name}")
    with path.open("rb") as source:
        transfer(lambda: connect(str(host), port), source, directory, path.name, args.retries)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped. Run the same command to resume.")
    except ftplib.all_errors + (ValueError,) as error:
        sys.exit(f"\nUpload stopped. {error}")

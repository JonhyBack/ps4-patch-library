# PS4 Patch Library

A collection of unofficial PS4 game patches for GoldHEN. The current collection includes 60 FPS unlocks for The Witcher 3 GOTY and the S.T.A.L.K.E.R. trilogy. All four games reached 60 FPS in gameplay tests on a PS4 Pro. Performance varies by scene. Other editions, updates and console models are unverified.

## Install over FTP

Download and extract the full repository. Close the game, enable GoldHEN FTP and Game Patch, then run this from the repository folder with Python 3.9 or newer.

```sh
python3 install.py
```

Enter the PS4 IP and port, pick a game and confirm. The installer backs up existing files, preserves unrelated patches and verifies both files after reconnecting. See [FTP setup and recovery](INSTALL.md#automatic-ftp-installation) for details.

Working on this repo with an AI agent? Start with [GOLDHEN.md](GOLDHEN.md) and [AGENTS.md](AGENTS.md).

## Upload a large file from a Mac

Use `upload.py` for a single file. For game patches use `install.py` above so existing XML entries are preserved. Run the uploader from a full repository checkout with Python 3.9 or newer. No extra packages are needed.

1. Connect the Mac and PS4 to the same trusted network, enable GoldHEN FTP and check that the destination has enough space. Use an existing writable folder. FTP sends data unencrypted.
2. Run `python3 upload.py` and enter the local path, PS4 IPv4 address, FTP port (default `2121`) and PS4 folder (default `/data`). Alternatively use the command below with your own path and address. On macOS, `caffeinate -i` prevents idle sleep while the command runs. Keep the lid open.
3. Follow the **Hash**, **Upload** and **Verify** bars, including speed and estimated time remaining. Wait for the final verified path and SHA-256 before using the file. Disable FTP when finished.

```sh
caffeinate -i python3 upload.py "$HOME/Downloads/large file.zip" \
  --host 192.0.2.10 --port 2121 --directory /data
```

The uploader uses anonymous passive FTP and keeps the local filename. It streams a temporary `ps4-upload-….part` file and reconnects to read it back for SHA-256 verification. A full transfer uses roughly twice the file size in network traffic. The Mac does not store a second copy. Only a verified file is renamed to its destination. Avoid simultaneous writers to the same path.

**Resume.** The default is five retries with increasing delays for temporary connection errors. The count resets whenever the stored upload grows. Use `--retries 10` for a longer retry window. Press Ctrl+C to pause, then run the same command with the same unmodified file and destination. The initial local hash is recalculated. Matching partial uploads resume from the stored byte count. Verification restarts from the beginning if interrupted. The FTP server must support binary SIZE and upload restart (REST with STOR).

**Conflicts.** An existing file of equal size is checked by SHA-256. A matching file is skipped. A different file is left untouched. If verification of a temporary file fails, inspect the exact `.part` path printed by the uploader. Move that partial aside before retrying from scratch. Upload ordinary data files only, since some FTP servers transform executable files during downloads.

## 60 FPS unlocks

Match **both the title ID and game version**. Download the XML and activation file in the same row using GitHub’s **Download raw file** button, or use **Code → Download ZIP** and extract the pair. [Read the installation and rollback guide](INSTALL.md) before replacing any files.

| Game | Game version | Patch | XML by title ID | Activation file |
| --- | --- | --- | --- | --- |
| The Witcher 3 GOTY | 4.06 | v1.1 | [CUSA05571](xml/CUSA05571.xml) | [0xb05c8ae890cac0e6.txt](settings/0xb05c8ae890cac0e6.txt) |
| S.T.A.L.K.E.R. · Shadow of Chornobyl | 1.06 | v0.1 | [CUSA43932](xml/CUSA43932.xml) | [0x227664951cfc5f1c.txt](settings/0x227664951cfc5f1c.txt) |
| S.T.A.L.K.E.R. · Clear Sky | 1.06 | v0.1 | [CUSA43980](xml/CUSA43980.xml) | [0x18f384ba0d829662.txt](settings/0x18f384ba0d829662.txt) |
| S.T.A.L.K.E.R. · Call of Prypiat | 1.06 | v0.1 | [CUSA43978](xml/CUSA43978.xml) | [0x10880c2d55a18841.txt](settings/0x10880c2d55a18841.txt) |

## What worked on PS4 Pro

- **The Witcher 3 GOTY** changes the frame presentation interval. The tested 4.06 build reports `VERSION=04.06` and `APP_VER=01.00`. The original 1.00 game is untested. The [standalone Witcher v1.1 release](https://github.com/JonhyBack/ps4-patch-library/releases/tag/v1.1) uses the same patch and activation file.
- **Shadow of Chornobyl** stayed at 30 FPS with Fliprate Remover alone. It reached 60 FPS after adding the XML patch. Whether it also works with the XML alone remains unverified.
- **Clear Sky and Call of Prypiat** reached 60 FPS with Game Patch alone. Leave Fliprate Remover off for these two titles.

The trilogy patches each change the first engine frame-rate option from 30 to 60 in memory. The three builds report `APP_VER=01.06` and `VERSION=01.00`. Each uses a different instruction sequence. Renaming a file to another title ID will not port the patch.

## Verify or package the library

Python 3.9 or later, standard library only. No game files are needed to validate the library or create one ZIP per title.

```sh
python3 verify.py
python3 -m unittest discover -s tests
python3 verify.py --pack dist
```

To check a local reference ELF, supply its path. The verifier identifies the build by SHA-256, checks that the instruction sequence occurs once at the expected location and simulates the edit without writing to the executable.

```sh
python3 verify.py /path/to/eboot.bin
```

[The catalog](catalog.json) records each tested build, expected patch line and activation filename. When adding a game, add its XML and matching settings file, record the reference data and update the table. Keep executables, SFOs, saves, plugin binaries and console backups out of Git.

## Credits

The Witcher adaptation builds on [illusion’s work](https://github.com/illusionyy/PS-Game-Patch/blob/main/patches/xml/TheWitcher3-Orbis.xml) and [Arksama001-PHU’s CUSA05573 proposal](https://github.com/illusionyy/PS-Game-Patch/pull/224/files). The trilogy patches are by JonhyBack. Thanks to the [GoldHEN plugin developers](https://github.com/GoldHEN/GoldHEN_Plugins_Repository).

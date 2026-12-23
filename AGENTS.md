# PS4 Patch Library

Use Python 3.9+ and the standard library for the CLI tools and offline tests. Run commands from the repository root.

## Checks

- `python3 -m unittest discover -s tests` runs installer and uploader regression tests without a console.
- `python3 verify.py` checks the catalog, XML instructions and activation files.
- After packaging or guide changes, run `python3 verify.py --pack dist`. Inspect the per-title archives. Each contains only the install guide, one XML and its activation TXT.
- `git diff --check` checks changed lines. Review the staged file list before committing.

## Patch data

- Keep `catalog.json`, `xml/<CUSA>.xml`, `settings/` and the README table in sync. Game updates and patch revisions are independent.
- GoldHEN derives the settings filename from the title, patch name, AppVer, destination XML path and AppElf. Use `verify.settings_name` after changing these. Keep the enabled TXT as a single 1 followed by LF.
- The legacy loader uses both `AppVer="mask"` and `Type="mask"`. Keep literal patterns unique to the intended build. `python3 verify.py /path/to/eboot.bin` checks a local reference and simulates the edit in memory.
- Distinguish static verification, FTP readback and gameplay results. Report only observed hardware, versions and plugin combinations.

## File transfers

- `install.py` handles catalog patches, preserving unrelated XML entries and backing up prior files. `upload.py` sends one arbitrary file to an existing directory. It shares connection and directory listing helpers with the installer.
- Keep transfers bounded in memory. Check the stored binary size before resuming, preserve partial data after interruption and verify the full SHA-256 before renaming. A failed directory listing must never be interpreted as an empty directory.
- Use test doubles or disposable loopback FTP fixtures for development. A real PS4 write or a public push needs authorization for that task. Never assume a previously used console address.
- Keep local game files, firmware, plugins, saves, backups, network addresses and credentials out of commits. Avoid logging file contents. Keep generated ZIPs in ignored `dist/`.

## GoldHEN reference

See [GOLDHEN.md](GOLDHEN.md) for upstream repositories, console paths, the patch XML format and troubleshooting. Update it when upstream paths or releases change.

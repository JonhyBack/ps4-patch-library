# The Witcher 3 GOTY · PS4 60 FPS unlock

An unofficial GoldHEN Game Patch for **The Witcher 3: Wild Hunt – Game of the Year Edition**, title ID **CUSA05571**, game version **4.06**.

**v1.1 was confirmed working in gameplay on a PS4 Pro.** It allows the game to present up to 60 frames per second on a 60 Hz display. Performance varies by scene. The patch changes one byte in memory at launch and leaves the installed game files, resolution and saves unchanged.

[Download v1.1](https://github.com/JonhyBack/witcher3-60fps-cusa05571/archive/refs/tags/v1.1.zip) · [Installation, upgrade and rollback](INSTALL.md)

## Before installing

- Check that your game is **CUSA05571, version 4.06**. The tested build reports `VERSION=04.06` and `APP_VER=01.00`. The original 1.00 game and other title IDs are untested.
- Enable the [GoldHEN Game Patch plugin](https://github.com/GoldHEN/GoldHEN_Plugins_Repository#quick-start). The plugin and game are separate from this repository.
- Back up any existing `CUSA05571.xml`. The [patch XML](xml/CUSA05571.xml) contains one entry. Follow the [merge instructions](INSTALL.md#keep-existing-patches) to retain other patches. The [activation file](settings/0xb05c8ae890cac0e6.txt) enables this entry.

## Why the version says “mask”

The [May 2023 loader](https://github.com/GoldHEN/GoldHEN_Plugins_Repository/blob/caacf01174654235459d48ab9d0b9e00a588b300/plugin_src/game_patch/source/main.cpp#L168-L181) selects pattern scanning with `AppVer="mask"`. Its [patch handler](https://github.com/GoldHEN/GoldHEN_Plugins_Repository/blob/caacf01174654235459d48ab9d0b9e00a588b300/plugin_src/game_patch/source/patch.cpp#L259-L266) accepts `Type="mask"`. Version 1.1 uses both. This fixes a v1.0 compatibility issue where the loader could show an applied notification while gameplay stayed at 30 FPS.

The plugin searches for an exact 18-byte instruction sequence, so the two version fields on the tested build can differ. It does not check the full executable checksum. Use only the tested build.

## Optional verification

Run these from the extracted folder with Python 3.9 or later. The first command checks the patch and activation file. The second also checks a local reference executable and simulates the one-byte change without writing to the file.

```sh
python3 verify.py
python3 verify.py /path/to/eboot.bin
```

## Credits

Based on [illusion’s Witcher 3 patches](https://github.com/illusionyy/PS-Game-Patch/blob/main/patches/xml/TheWitcher3-Orbis.xml) and [Arksama001-PHU’s CUSA05573 4.06 proposal](https://github.com/illusionyy/PS-Game-Patch/pull/224/files). This adaptation targets CUSA05571.

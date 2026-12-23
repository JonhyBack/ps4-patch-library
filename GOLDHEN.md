# GoldHEN reference for LLM agents

Facts for working on this library. Verify anything marked "check" against the upstream source before relying on it. Do not write to a console without explicit authorization for that task.

## Upstream repositories

| Purpose | URL |
| --- | --- |
| GoldHEN (loader, releases) | https://github.com/GoldHEN/GoldHEN |
| GoldHEN plugins source and releases (includes `game_patch.prx`) | https://github.com/GoldHEN/GoldHEN_Plugins_Repository |
| Community patch collection (PS4 and PS5 XML files, `patch1.zip` release) | https://github.com/illusionyy/PS-Game-Patch |
| Same collection, older URL still used by Cheats Manager | https://github.com/illusion0001/PS4-PS5-Game-Patch |
| Cheats repository | https://github.com/GoldHEN/GoldHEN_Cheat_Repository |
| Cheats browser | https://goldhen.github.io/GoldHEN_Cheat_Repository/ |
| PS4 Cheats Manager (installs cheats, patches and plugins on console) | https://github.com/bucanero/PS4CheatsManager |
| Witcher 3 4.06 60 FPS patch discussion | https://github.com/illusionyy/PS-Game-Patch/issues/170 |

Useful source files in the plugins repository: `plugin_src/game_patch/source/main.cpp` (XML parsing, `AppVer` matching) and `plugin_src/game_patch/source/patch.cpp` (`patch_hash_calc`, patch types).

Release assets checked on 2026-12-22: GoldHEN `2.3` (`GoldHEN_v2.3.7z`), plugins `1.188`, patches `patch1.zip`, Cheats Manager `v1.2.2`. Newer releases may exist.

## Console paths

Everything lives under `/data/GoldHEN` on the PS4.

| Path | Content |
| --- | --- |
| `/data/GoldHEN/config.ini` | Needs `PluginLoader_Enabled=1` and `Game_Patch_Enabled=1` |
| `/data/GoldHEN/plugins.ini` | Per-game plugin list. `game_patch.prx` must be enabled under `[default]` or `[<CUSA>]` |
| `/data/GoldHEN/plugins/game_patch.prx` | Patch loader plugin |
| `/data/GoldHEN/patches/xml/<CUSA>.xml` | Patch definitions. File name is the title ID |
| `/data/GoldHEN/patches/settings/<hash>.txt` | Per-patch enable flag. Content is `1` and LF to enable |
| `/data/GoldHEN/cheats/` | Cheat files |
| `/system_data/priv/appmeta/<CUSA>/param.sfo` | Installed game metadata (`TITLE_ID`, `APP_VER`, `VERSION`) |
| `/mnt/sandbox/<CUSA>_*` | Present while the game runs. Do not install then |

## Patch XML

```xml
<Patch>
  <TitleID><ID>CUSA00000</ID></TitleID>
  <Metadata Title="Game" Name="Patch name" Author="You" PatchVer="1.0"
            AppVer="mask" AppElf="eboot.bin" Note="...">
    <PatchList>
      <Line Type="mask" Address="aa bb cc ?? dd" Offset="+4" Value="7042"/>
    </PatchList>
  </Metadata>
</Patch>
```

- `AppVer` is either an exact game version such as `01.06`, or `mask` / `all` to skip the version check. This library uses `mask` with `Type="mask"` so the loader finds the instruction sequence by pattern. Keep the pattern unique to the intended build.
- `Address` is the byte pattern, `Offset` is added to the match, `Value` is the hex written.
- Some builds report `APP_VER=01.00` and put the real update in `VERSION` (Witcher 3 4.06). The installer handles this in `preflight`.

## Enabling a patch

The activation file name is a hash of `Title + Name + AppVer + "/data/GoldHEN/patches/xml/<CUSA>.xml" + AppElf`, computed by `patch_hash_calc` in the plugins repository. This repo reimplements it as `verify.settings_name`. Changing `Title`, `Name`, `AppVer` or `AppElf` changes the file name, so regenerate `settings/` and `catalog.json`.

## Workflow tips

1. Read `catalog.json` first. It maps each CUSA to game version, patch version, activation file, ELF SHA-256 and pattern.
2. To research an existing patch, search `patches/xml/<CUSA>.xml` in PS-Game-Patch and check open issues and pull requests for the same title.
3. Run `python3 verify.py` after any XML, settings or catalog change. Add `/path/to/eboot.bin` to check a pattern against a local executable.
4. Use `install.py` for catalog patches and `upload.py` for single large files. Both talk to GoldHEN FTP (default port `2121`, set the client to passive mode).
5. Report only what was observed: static checks, FTP readback and gameplay are different levels of evidence. Name the console model, game version and plugin combination.
6. Never commit game files, firmware, saves, backups, console addresses or credentials.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Patch has no effect | `config.ini` flags, `game_patch.prx` enabled in `plugins.ini`, activation file name and content, game restarted after install |
| Installer says wrong version | Compare `VERSION` and `APP_VER` in `param.sfo` with `catalog.json` |
| FTP client cannot connect | GoldHEN FTP enabled, same port as in the client, passive mode on |
| Listing fails or looks empty | Treat as an error, not as an empty directory. Retry before writing |
| Large upload stalls on Wi-Fi | Rerun `upload.py`. It resumes from the stored size and verifies SHA-256 |

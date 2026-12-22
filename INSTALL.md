# PS4 Patch Library · Installation and rollback

Use the pair for your exact CUSA and update. A single-game ZIP contains one XML and one activation file. If you downloaded the full library, use the table in README.md to select the pair. The XML filename is the title ID. The patch revision and game update are separate version numbers.

## Prepare

1. Close the game and Cheats Manager. Back up your saves before testing mods.
2. Enable plugin loading and Game Patch in GoldHEN. Check that `/data/GoldHEN/plugins/game_patch.prx` is enabled for your game. If it already loads under `[default]` in `/data/GoldHEN/plugins.ini`, keep that single entry. See the [official plugin setup](https://github.com/GoldHEN/GoldHEN_Plugins_Repository#quick-start).
3. Disable conflicting FPS patches for the same game. Only Shadow of Chornobyl was tested with Fliprate Remover enabled. To reproduce that setup, use the official plugin under `[CUSA43932]` only. Its necessity is unconfirmed. Leave other games’ settings alone.
4. Connect with Cyberduck or another FTP client using the address and port displayed by GoldHEN. Open `/data/GoldHEN/patches/`. Create `xml` and `settings` if missing. Download backups of both destination files if present. Record which files were absent.

## Keep existing patches

If the game has no existing XML, use the supplied XML as is. Otherwise, work on a copy of your backup. Uploading a standalone XML over an existing one removes the other entries for that game.

1. Confirm the title ID matches. Leave unrelated entries, the XML declaration and title IDs intact.
2. Copy the complete new `<Metadata>…</Metadata>` block immediately before the closing `</Patch>` tag. Include it once. If upgrading the same patch, replace its old block. Keep the title, name, AppVer and AppElf fields unchanged so the activation filename still matches.
3. Save as UTF-8 with the original CUSA filename. Compare your backup with the live file before uploading to catch any intervening edits.

**Witcher v1.0 upgrade only.** Remove the two older custom blocks titled `The Witcher 3 GOTY` for `04.06` and `01.00` before inserting v1.1. Older activation files are ignored once those blocks are gone.

## Transfer the files

Upload only the two individual files in order. Keep the filenames exact.

| Order | Local file | PS4 destination folder |
| --- | --- | --- |
| 1 | Matching activation TXT from `settings/` | `/data/GoldHEN/patches/settings/` |
| 2 | Supplied or merged XML from `xml/` | `/data/GoldHEN/patches/xml/` |

Download the two files again into a separate folder and compare with your copies. The activation file contains `1` and a newline. Skip a patch database refresh, which can overwrite custom entries. No executable, SFO or save changes are needed.

## Verify in gameplay

Enable the GoldHEN FPS counter, launch the game and load a save. With just this patch enabled, expect one patch and one line. Check for sustained readings above 30 FPS during gameplay, including a busy area. Check movement speed, audio sync and input. The trilogy may show duplicate 60 FPS choices.

If FPS stays at 30, check the version, plugin settings, exact filenames and activation file. A startup notification alone does not verify the effect. Fully close the game before each change. If a database update replaced your XML, merge the patch back into the new file.

The [legacy loader](https://github.com/GoldHEN/GoldHEN_Plugins_Repository/blob/caacf01174654235459d48ab9d0b9e00a588b300/plugin_src/game_patch/source/main.cpp#L168-L181) uses `AppVer="mask"` for pattern matching. Leave it unchanged even if Cheats Manager displays “mask” as the version. The runtime check searches for a byte sequence and does not verify the entire executable hash.

## Roll back

Close the game. Restore your backups. If a file was previously absent, remove only the new file. If the XML has gained other entries, remove just this patch’s Metadata block. Restore any plugin settings you changed for testing and relaunch the game.

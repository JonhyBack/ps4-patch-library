# Install the v1.1 FPS unlock

For **The Witcher 3 GOTY · CUSA05571 · game version 4.06**. The tested console was a PS4 Pro. You need GoldHEN with Game Patch enabled and an FTP client such as Cyberduck.

## Prepare

1. Confirm the game version, close the game completely and exit Cheats Manager. Back up your saves before testing mods.
2. In GoldHEN, enable plugin loading and check that Game Patch is enabled for this title. If it is missing, follow the [official plugin setup](https://github.com/GoldHEN/GoldHEN_Plugins_Repository#quick-start). The plugin file is `/data/GoldHEN/plugins/game_patch.prx`. If it already loads under `[default]`, avoid adding a duplicate entry. Disable other frame-rate plugins for this test.
3. [Download v1.1](https://github.com/JonhyBack/witcher3-60fps-cusa05571/archive/refs/tags/v1.1.zip) and extract it on your computer.
4. Connect to the address and port shown by GoldHEN FTP on your local network. Open `/data/GoldHEN/patches/` and create the `xml` and `settings` folders if needed. Download any existing copies of the two files below to a separate backup folder before overwriting them.

## Keep existing patches

If you have no existing `CUSA05571.xml`, skip to [Transfer the files](#transfer-the-files). Uploading the standalone XML replaces all other entries for this title. To keep those entries, work on a copy of your backup.

1. If upgrading from v1.0, remove only the two custom `<Metadata>…</Metadata>` blocks titled `The Witcher 3 GOTY` for `04.06` and `01.00`. Leave unrelated entries intact. Old activation files are ignored after those blocks are removed.
2. Copy the complete v1.1 `<Metadata>…</Metadata>` block from [the supplied XML](xml/CUSA05571.xml) into the copy immediately before its closing `</Patch>` tag. Include the block only once. Keep the existing XML declaration, root and title IDs.
3. Save as plain UTF-8 text named `CUSA05571.xml`. Use this merged file in the next step. Preserve the patch title, name, version field and filename so the activation file matches.

## Transfer the files

Upload the individual files in this order. Keep their exact filenames.

| Local file | PS4 destination folder |
| --- | --- |
| `settings/0xb05c8ae890cac0e6.txt` | `/data/GoldHEN/patches/settings/` |
| `xml/CUSA05571.xml` or your merged copy | `/data/GoldHEN/patches/xml/` |

The activation file contains `1` and a newline. Confirm both transfers completed and disconnect FTP. No database refresh is needed. A refresh can replace the custom XML. Leave the game executable and SFO untouched.

## Verify in gameplay

1. Enable the FPS counter in GoldHEN and launch the game. If only this patch is active, expect one patch and one line applied. Cheats Manager may show `mask` as the version. Leave that field unchanged.
2. Load a save and compare the FPS in a quiet area and a busy town. Check for sustained readings above 30 FPS during normal gameplay. A notification or a single flash of 60 FPS alone is inconclusive.
3. If the game stays at 30 FPS, check the plugin, both filenames and the activation file. Fully close and relaunch the game after any change. If a patch database update replaced the XML, merge the v1.1 entry back into the new file.

## Roll back

Close the game. Restore the two files you backed up. If a file was absent before installation, remove only the new copy. If you have edited the XML since installation, remove just the v1.1 block to preserve later edits. Relaunch the game.

"""Check the standalone patch files and optionally a local copy of the game."""
import argparse
import hashlib
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TITLE_ID = "CUSA05571"
XML = TITLE_ID + ".xml"
PS4_PATH = "/data/GoldHEN/patches/xml/" + XML
REFERENCE = "846826e257868520f612914360087a66f17acf63f0b2fb0276e204babfb466a1"
PATTERN = bytes.fromhex("be 01 00 00 00 e8 5a a8 bc 00 85 c0 0f 85 e1 01 00 00")
ACTIVATION = "0xb05c8ae890cac0e6.txt"


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def settings_name(entry):
    # GoldHEN game_patch/source/patch.cpp, patch_hash_calc
    key = entry["Title"] + entry["Name"] + entry["AppVer"] + PS4_PATH + entry["AppElf"]
    value = 5381
    for byte in key.encode("ascii"):
        value = ((value * 33) ^ byte) & 0xffffffffffffffff
    return f"0x{value:016x}.txt"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, nargs="?")
    args = parser.parse_args()
    root = ET.parse(ROOT / "xml" / XML).getroot()
    check([node.tag for node in root.iter()] ==
          ["Patch", "TitleID", "ID", "Metadata", "PatchList", "Line"],
          "Unexpected standalone XML structure")
    check(root.findtext("TitleID/ID") == TITLE_ID, "Unexpected title ID")
    entry = root.find("Metadata")
    check(entry.get("AppVer") == "mask" and entry.get("PatchVer") == "1.1"
          and entry.get("AppElf") == "eboot.bin", "Unexpected version or target")
    check(entry.get("Title") and entry.get("Name"), "Missing title or patch name")
    line = entry.find("PatchList/Line")
    check(line.attrib == {"Type": "mask", "Address": PATTERN.hex(" "),
                          "Offset": "+1", "Value": "00"}, "Unexpected patch line")
    check(settings_name(entry.attrib) == ACTIVATION, "Activation filename mismatch")
    settings = ROOT / "settings"
    check({p.name for p in settings.glob("*.txt")} == {ACTIVATION},
          "Missing or extra activation file")
    check((settings / ACTIVATION).read_bytes() == b"1\n", "Invalid activation file")
    print("OK: v1.1 XML, legacy-compatible pattern and activation file")
    if args.executable:
        data = args.executable.read_bytes()
        check(hashlib.sha256(data).hexdigest() == REFERENCE, "Different game build. Stop here.")
        check(data.count(PATTERN) == 1, "Expected exactly one match")
        index = data.index(PATTERN)
        sample = bytearray(PATTERN)
        sample[int(line.get("Offset"))] = int(line.get("Value"), 16)
        check(index == 0x12b614c and sample[:5].hex() == "be00000000",
              "Unexpected FPS instruction")
        print("OK: reference executable, unique pattern and simulated interval change")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ET.ParseError) as error:
        raise SystemExit(str(error)) from error

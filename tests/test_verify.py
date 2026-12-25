"""README sync regression test."""
import json
import unittest

import verify


class ReadmeTests(unittest.TestCase):
    def test_table_drift_is_rejected(self):
        catalog = json.loads((verify.ROOT / "catalog.json").read_text(encoding="utf-8"))
        text = (verify.ROOT / "README.md").read_text(encoding="utf-8")
        verify.verify_readme(catalog, text)
        row = next(line for line in text.splitlines() if "](xml/CUSA05571.xml)" in line)
        for bad in (text.replace(row, row.replace("4.06", "4.07")), text.replace(row, ""),
                    text.replace(row, row + "\n" + row)):
            with self.assertRaises(SystemExit):
                verify.verify_readme(catalog, bad)

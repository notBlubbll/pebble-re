"""Tests for the static command help-table extractor."""
from pathlib import Path
import re
import unittest

from _re import command_catalog as catalog
from _re import entity_catalog as base
from _re import item_catalog


class BoundsTests(unittest.TestCase):
    def test_bad_ranges_are_rejected(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.read_pairs(b"", 0, 1)
        with self.assertRaises(catalog.CatalogError):
            catalog.extract(b"not the pinned executable")

    def test_restrictions_cover_each_help_entry_once(self):
        document = (catalog.ROOT / "docs" / "mods" / "COMMANDS.md").read_text(encoding="utf-8")
        section = document.split("<!-- BEGIN COMMAND-RESTRICTIONS -->", 1)[1]
        section = section.split("Additional multiplayer names", 1)[0]
        indices = []
        for line in section.splitlines():
            if not line.startswith("| `"):
                continue
            cell = line.split("|")[1]
            match = re.search(r"\(([0-9–, ]+)\)", cell)
            self.assertIsNotNone(match, cell)
            for part in match.group(1).split(","):
                if "–" in part:
                    first, last = map(int, part.split("–"))
                    indices.extend(range(first, last + 1))
                else:
                    indices.append(int(part))
        self.assertEqual(sorted(indices), list(range(catalog.HELP_COUNT)))


@unittest.skipUnless(base.DEFAULT_EXE.is_file(), "1207 executable not installed")
class BinaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = base.DEFAULT_EXE.read_bytes()
        if not item_catalog.check_build(data):
            raise unittest.SkipTest("1207 executable not installed")
        cls.pairs, cls.names = catalog.extract(data)

    def test_help_table(self):
        self.assertEqual(len(self.pairs), 78)
        self.assertEqual(self.pairs[0], ("/help [page|command]", "browse commands. /commands also opens this list"))
        self.assertEqual(self.pairs[17], ("/reload", "rebuild the game and reopen it in this world"))
        self.assertEqual(self.pairs[69][0], "/lostbooks")

    def test_multiplayer_table(self):
        self.assertEqual(len(self.names), 13)
        self.assertEqual(self.names[0], "/help")
        self.assertEqual(self.names[-1], "/clearchat")

    def test_document_matches(self):
        document = (catalog.ROOT / "docs" / "mods" / "COMMANDS.md").read_text(encoding="utf-8")
        catalog.verify_document(document, self.pairs, self.names)

    def test_multiplayer_names_have_restriction_entries(self):
        document = (catalog.ROOT / "docs" / "mods" / "COMMANDS.md").read_text(encoding="utf-8")
        section = document.split("<!-- BEGIN COMMAND-RESTRICTIONS -->", 1)[1]
        section = section.split("<!-- END COMMAND-RESTRICTIONS -->", 1)[0]
        for name in self.names:
            with self.subTest(name=name):
                self.assertIn(f"`{name}`", section)

    def test_wrong_document_is_rejected(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.verify_document("not a catalog", self.pairs, self.names)


if __name__ == "__main__":
    unittest.main()

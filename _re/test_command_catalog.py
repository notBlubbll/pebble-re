"""Tests for the static command help-table extractor."""
from pathlib import Path
import unittest

from _re import command_catalog as catalog
from _re import entity_catalog as base


class BoundsTests(unittest.TestCase):
    def test_bad_ranges_are_rejected(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.read_pairs(b"", 0, 1)
        with self.assertRaises(catalog.CatalogError):
            catalog.extract(b"not the pinned executable")


@unittest.skipUnless(base.DEFAULT_EXE.is_file(), "1207 executable not installed")
class BinaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs, cls.names = catalog.extract(base.DEFAULT_EXE.read_bytes())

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
        document = (catalog.ROOT / "docs" / "COMMANDS.md").read_text(encoding="utf-8")
        catalog.verify_document(document, self.pairs, self.names)

    def test_wrong_document_is_rejected(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.verify_document("not a catalog", self.pairs, self.names)


if __name__ == "__main__":
    unittest.main()

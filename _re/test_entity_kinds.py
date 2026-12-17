"""Read-only regressions for the 1602 mob-kind name getter."""
import importlib.util
import unittest

from _re import entity_catalog, entity_kinds


EXPECTED = {
    0: ["sneak_bomb"], 1: ["sneak_stone"], 2: ["sneak_redshell"],
    3: ["sneak_greenshell"], 4: ["jelly"], 5: ["fire_jelly"],
    6: ["water_jelly"], 7: ["gold_jelly"], 8: ["sneak", "sneak_chest"],
    9: ["ghost"], 10: ["lava_monster"], 11: ["skull"], 12: ["fire_bat"],
    13: ["potted_bitebloom"], 14: ["bitebloom"], 15: ["potling"],
    16: ["angler"], 17: ["angler_pup"], 18: ["flying_fish"], 19: ["peeper"],
    20: ["bounder"], 21: ["thornback"], 22: ["lurker"], 23: ["spiderling"],
    24: ["gazer"], 25: ["bat"], 26: ["paintling"],
}


class KindDocumentTests(unittest.TestCase):
    def test_formats_grouped_names(self):
        self.assertEqual(entity_kinds.format_groups({0: ["a"], 8: ["b", "c"]}),
                         "0 a\n8 b c")

    def test_rejects_missing_and_duplicate_markers(self):
        with self.assertRaises(entity_kinds.KindError):
            entity_kinds.document_groups("no marker")
        with self.assertRaises(entity_kinds.KindError):
            entity_kinds.document_groups(entity_kinds.MARKER * 2)

    def test_wrong_executable_fails_closed(self):
        with self.assertRaises(entity_catalog.CatalogError):
            entity_kinds.Matcher(b"not the pinned executable")


@unittest.skipUnless(importlib.util.find_spec("unicorn"), "optional unicorn package not installed")
@unittest.skipUnless(entity_catalog.DEFAULT_EXE.is_file(), "1602 executable not installed")
class PinnedMatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matcher = entity_kinds.Matcher(entity_catalog.DEFAULT_EXE.read_bytes())

    def test_mob_kind_names_and_sneak_chest_variant(self):
        self.assertEqual(self.matcher.groups(), EXPECTED)
        self.assertEqual(self.matcher.name_for(8), "sneak")
        self.assertEqual(self.matcher.name_for(8, sneak_chest=True), "sneak_chest")

    def test_invalid_kind_is_rejected(self):
        for kind in (-1, 27):
            with self.subTest(kind=kind), self.assertRaises(entity_kinds.KindError):
                self.matcher.name_for(kind)
        with self.assertRaises(entity_kinds.KindError):
            self.matcher.name_for(7, sneak_chest=True)

    def test_document_matches_emulated_values(self):
        text = entity_kinds.DOCUMENT.read_text(encoding="utf-8")
        groups = self.matcher.groups()
        self.assertEqual(entity_kinds.document_groups(text), entity_kinds.format_groups(groups))


if __name__ == "__main__":
    unittest.main()

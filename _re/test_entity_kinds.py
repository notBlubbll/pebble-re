"""Read-only regressions for the bounded client mob-kind matcher."""
import importlib.util
import unittest

from _re import entity_catalog, entity_kinds


EXPECTED = {
    0: ["sneak_bomb"], 1: ["sneak_stone"], 2: ["sneak_redshell"],
    3: ["sneak_greenshell"], 4: ["jelly"], 5: ["fire_jelly"],
    6: ["water_jelly"], 7: ["gold_jelly"], 8: ["sneak", "sneak_chest"],
    9: ["ghost"], 10: ["lava_monster"], 11: ["skull"], 12: ["fire_bat"],
    13: ["pot_snapper"], 14: ["snapper"], 15: ["potling"], 16: ["angler"],
    17: ["angler_pup"], 18: ["flying_fish"], 19: ["peeper"], 20: ["bounder"],
    21: ["thornback"], 22: ["lurker"], 23: ["spiderling"], 24: ["gazer"],
    25: ["bat"],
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
@unittest.skipUnless(entity_catalog.DEFAULT_EXE.is_file(), "1207 executable not installed")
class PinnedMatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matcher = entity_kinds.Matcher(entity_catalog.DEFAULT_EXE.read_bytes())

    def test_completion_names_and_kind_values(self):
        groups, unmatched = self.matcher.completion_groups()
        self.assertEqual(groups, EXPECTED)
        self.assertEqual(unmatched, ["pig", "skeleton", "red_skeleton", "goblin", "mage",
                                     "trader", "frog", "snowman", "item"])

    def test_additional_aliases_and_negative_controls(self):
        for name, value in entity_kinds.ALIASES.items():
            with self.subTest(name=name):
                self.assertEqual(self.matcher.match(name), value)
        for name in ("", "nonsense", "a" * 17):
            with self.subTest(name=name):
                self.assertEqual(self.matcher.match(name), 0xff)

    def test_rejects_non_lowercase_or_non_ascii_fixture(self):
        for name in ("JELLY", "é", "a" * 65):
            with self.subTest(name=name), self.assertRaises(entity_kinds.KindError):
                self.matcher.match(name)

    def test_document_matches_emulated_values(self):
        text = entity_kinds.DOCUMENT.read_text(encoding="utf-8")
        groups, _unmatched = self.matcher.completion_groups()
        self.assertEqual(entity_kinds.document_groups(text), entity_kinds.format_groups(groups))

    def test_separate_spawn_branch(self):
        for name, value in entity_kinds.LEGACY.items():
            with self.subTest(name=name):
                self.assertEqual(self.matcher.match_legacy(name), value)
        for name in ("jelly", "trader", "nonsense"):
            with self.subTest(name=name):
                self.assertIsNone(self.matcher.match_legacy(name))

    def test_separate_spawn_branch_document(self):
        text = entity_kinds.DOCUMENT.read_text(encoding="utf-8")
        self.assertEqual(entity_kinds.document_groups(text, entity_kinds.LEGACY_MARKER),
                         "3 pig\n4 skeleton red_skeleton\n5 goblin\n6 mage goblin_mage")

    def test_death_cause_values_and_fallback(self):
        for index, name in enumerate(self.matcher.death_names):
            with self.subTest(name=name):
                self.assertEqual(self.matcher.match_death_cause(name), index)
        for name in ("", "PIG", "not_a_cause"):
            with self.subTest(name=name):
                self.assertEqual(self.matcher.match_death_cause(name), 41)


if __name__ == "__main__":
    unittest.main()

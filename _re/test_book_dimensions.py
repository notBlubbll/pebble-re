"""Parity tests for _re/book_dimensions.py (the C# BookDimensions rules)."""
import unittest

from _re import book_dimensions


class BookDimensionsTests(unittest.TestCase):
    def test_only_tagged_book_keys_are_valid(self):
        self.assertTrue(book_dimensions.is_valid_key("book-b3e62f123456789a"))
        # The exact destination the 2103 client was dropped on, 2026-12-23.
        self.assertFalse(book_dimensions.is_valid_key("book-00000000000000aa"))
        self.assertFalse(book_dimensions.is_valid_key("book-0123456789abcdef"))
        self.assertFalse(book_dimensions.is_valid_key("book-xyz"))
        self.assertFalse(book_dimensions.is_valid_key("zhub"))
        self.assertFalse(book_dimensions.is_valid_key(None))

    def test_seed_of_reads_the_key_hex(self):
        self.assertEqual(book_dimensions.seed_of("book-b3e62f123456789a"), 0xb3e62f123456789a)
        self.assertIsNone(book_dimensions.seed_of("book-b3e62f123456789"))
        self.assertEqual(book_dimensions.key_for_seed(0xb3e62f123456789a), "book-b3e62f123456789a")

    def test_known_terrain_is_the_migration_range(self):
        for terrain in (2, 4, 5, 6, 8, 9, 33, 39):
            self.assertTrue(book_dimensions.is_known_terrain(terrain), terrain)
        for terrain in (0, -1, 40, 999, None, "33"):
            self.assertFalse(book_dimensions.is_known_terrain(terrain), terrain)

    def test_entry_defect_one_valid_and_three_invalid(self):
        key = "book-b3e62f123456789a"
        seed = 0xb3e62f123456789a
        good_record = {"key": key, "seed": seed}
        good_destination = {"key": key, "seed": seed, "terrain": 33}
        self.assertIsNone(book_dimensions.entry_defect(key, good_record, good_destination))

        untagged = "book-00000000000000aa"
        self.assertIsNotNone(book_dimensions.entry_defect(
            untagged, {"key": untagged, "seed": 170},
            {"key": untagged, "seed": 170, "terrain": 39}))

        self.assertIsNotNone(book_dimensions.entry_defect(
            key, {"key": key, "seed": seed ^ 1}, good_destination))

        self.assertIsNotNone(book_dimensions.entry_defect(
            key, good_record, {"key": key, "seed": seed, "terrain": 999}))


if __name__ == "__main__":
    unittest.main()

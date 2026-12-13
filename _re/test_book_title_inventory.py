"""Tests use synthetic frames and never read private captures."""
import json
from pathlib import Path
import tempfile
import unittest

from _re.book_title_inventory import dimension_titles, scan_log
from _re.export_book_titles import public_titles


class BookTitleInventoryTests(unittest.TestCase):
    def test_public_export_strips_everything_but_titles(self):
        source = {"titles": [{"title": "Example", "occurrences": 2,
                              "sources": {"private.log": 2}}]}
        self.assertEqual(public_titles(source), ["Example"])

    def test_public_export_rejects_suspicious_or_malformed_values(self):
        values = ["https://example.invalid/path", "token: definitely-private",
                  "a" * 32, "contact@example.invalid", None]
        for value in values:
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaises(ValueError):
                    public_titles({"titles": [{"title": value}]})

    def test_extracts_only_observed_book_dimension_shapes(self):
        message = {"player": {"name": "Private Player", "title": "Not a dimension"},
                   "dimensions": [{"key": "book-0123456789abcdef", "title": "Example"},
                                  {"key": "other", "title": "Not a book dimension"},
                                  {"key": "book-bad", "title": "Not a valid key"}],
                   "book": {"destination": {"key": "book-fedcba9876543210", "title": "Other"}}}
        self.assertCountEqual(dimension_titles(message), ["Example", "Other"])

    def test_log_scan_counts_only_valid_json_frames(self):
        dim = {"type": "dimension_added", "dimension": {
            "key": "book-0123456789abcdef", "title": "Example", "seed": 1, "terrain": 8}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "capture.log"
            path.write_text("00:00:00.000 S>C 123: " + json.dumps(dim) + "\n"
                            "00:00:00.001 bad book-0123456789abcdef Example\n"
                            "00:00:00.002 S>C 123: {invalid book-0123456789abcdef}\n",
                            encoding="utf-8")
            self.assertEqual(scan_log(path), {"Example": 1})


if __name__ == "__main__":
    unittest.main()

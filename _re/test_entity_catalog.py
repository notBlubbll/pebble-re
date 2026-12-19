"""Tests for the read-only 1602 entity string-table checker."""
from pathlib import Path
import struct
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import entity_catalog as ec  # noqa: E402


def fixture():
    data = bytearray(128)
    struct.pack_into("<QQ", data, 0, 0x1000 + 64, 3)
    struct.pack_into("<QQ", data, 16, 0x1000 + 67, 4)
    data[64:71] = b"pigfrog"
    return data


class TableTests(unittest.TestCase):
    def read_fixture(self, data, count=2):
        return ec.read_table(data, 0, count, rdata_offset=0,
                             rdata_size=128, va_delta=0x1000)

    def test_reads_exact_pointer_length_pairs(self):
        self.assertEqual(self.read_fixture(fixture()), ["pig", "frog"])

    def test_rejects_wrong_binary_hash(self):
        with self.assertRaises(ec.CatalogError):
            ec.extract_tables(bytes(fixture()))

    def test_rejects_table_outside_section(self):
        with self.assertRaises(ec.CatalogError):
            self.read_fixture(fixture(), 9)

    def test_rejects_string_outside_section(self):
        data = fixture()
        struct.pack_into("<QQ", data, 0, 0x1000 + 127, 3)
        with self.assertRaises(ec.CatalogError):
            self.read_fixture(data)

    def test_rejects_unbacked_section(self):
        with self.assertRaises(ec.CatalogError):
            self.read_fixture(fixture()[:100])

    def test_rejects_duplicate_names(self):
        data = fixture()
        struct.pack_into("<QQ", data, 16, 0x1000 + 64, 3)
        with self.assertRaises(ec.CatalogError):
            self.read_fixture(data)

    def test_rejects_invalid_name(self):
        data = fixture()
        data[64] = 0xFF
        with self.assertRaises(ec.CatalogError):
            self.read_fixture(data)


class DocumentTests(unittest.TestCase):
    def test_document_matches_in_order(self):
        doc = "<!-- ENTITY-TABLE:summon -->\n```text\npig frog\n```\n"
        ec.verify_document(doc, {"summon": ["pig", "frog"]})
        with self.assertRaises(ec.CatalogError):
            ec.verify_document(doc, {"summon": ["frog", "pig"]})

    def test_duplicate_markers_fail_closed(self):
        doc = "<!-- ENTITY-TABLE:summon -->\n```text\npig\n```\n"
        with self.assertRaises(ec.CatalogError):
            ec.document_table(doc + doc, "summon")

    def test_missing_block_fails_closed(self):
        with self.assertRaises(ec.CatalogError):
            ec.document_table("<!-- ENTITY-TABLE:summon -->\nno block", "summon")

    def test_installed_build_and_document_when_available(self):
        if not ec.DEFAULT_EXE.is_file():
            self.skipTest("1602 executable not present")
        data = ec.DEFAULT_EXE.read_bytes()
        tables = ec.extract_tables(data)
        document = (ec.ROOT / "docs" / "entities" / "ENTITIES.md").read_text(encoding="utf-8")
        ec.verify_document(document, tables)


if __name__ == "__main__":
    unittest.main()

"""Offline tests for the embedded Hub portal-preview cell table."""
import base64
import os
import struct
import unittest
from pathlib import Path

from _re import export_hub_preview_cells as export

ROOT = Path(__file__).resolve().parents[1]
TABLE = (ROOT / "mods" / "native" / "pebble_native" / "src" / "mods"
         / "hub_preview_cells.bin")
HUB_CELLS = Path(os.environ.get(
    "PEBBLE_HUB_CELLS", ROOT / "_re" / "state" / "hall_cells_hub_terraform_fit.txt"))


def cell(x, y, z, state):
    return struct.pack("<HHBH", x, z, y, state)


class EncodeTests(unittest.TestCase):
    def test_runs_are_relative_to_the_end_of_the_previous_run(self):
        cells = [(0, 0, 0, 10), (1, 0, 0, 10), (5, 0, 0, 20), (6, 0, 0, 20)]
        table = export.encode_table(cells)
        version, decoded = export.decode_table(table)
        self.assertEqual(version, 1)
        self.assertEqual(decoded, {0: 10, 1: 10, 5: 20, 6: 20})

    def test_air_is_dropped_and_runs_break_on_state_change(self):
        cells = [(0, 0, 0, 0), (1, 0, 0, 7), (2, 0, 0, 8), (3, 0, 0, 8)]
        count, runs = export.encode_runs(cells)
        self.assertEqual(count, 3)
        # 1 -> 2 -> 3 with a state change after key 1: two runs, the second
        # delta 0 because it starts right where the first run ended.
        self.assertEqual(runs, [(1, 1, 7), (0, 2, 8)])

    def test_duplicate_positions_with_different_states_are_rejected(self):
        with self.assertRaises(export.CellsError):
            export.encode_runs([(0, 0, 0, 1), (0, 0, 0, 2)])

    def test_decoding_rejects_a_bad_header(self):
        with self.assertRaises(export.CellsError):
            export.decode_table(b"NOPE" + b"\x00" * 10)

    def test_cells_decode_uses_xz_y_order(self):
        raw = cell(1, 2, 3, 0x1234)
        self.assertEqual(export.decode_cells(raw), [(1, 2, 3, 0x1234)])

    def test_extended_cells_skip_the_extension(self):
        raw = cell(1, 0x82, 3, 0x1234) + b"\xde\xff"
        self.assertEqual(export.decode_cells(raw), [(1, 2, 3, 0x1234)])


class EmbeddedTableTests(unittest.TestCase):
    def test_committed_table_is_valid(self):
        version, decoded = export.decode_table(TABLE.read_bytes())
        self.assertEqual(version, 1)
        self.assertGreater(len(decoded), 0)

    @unittest.skipUnless(HUB_CELLS.is_file(), "Hub cells source not present")
    def test_committed_table_matches_the_hub_cells(self):
        table = export.encode_table(export.load_source(HUB_CELLS))
        self.assertEqual(TABLE.read_bytes(), table,
                         "regenerate with _re/export_hub_preview_cells.py")

    @unittest.skipUnless(HUB_CELLS.is_file(), "Hub cells source not present")
    def test_cli_check(self):
        self.assertEqual(export.main(["--check", "--source", str(HUB_CELLS)]), 0)


if __name__ == "__main__":
    unittest.main()

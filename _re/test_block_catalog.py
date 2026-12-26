"""Tests for the read-only block evidence extractor.

Run:
    python -m unittest _re.test_block_catalog -v

The installed 2026121207 binary is used when present; PEBBLE_1207_EXE can point
at another copy with the same hash.  No game code is executed and no assets are
read.
"""
import hashlib
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import block_catalog as bc

DEFAULT_EXE = os.path.join(os.environ.get("APPDATA", ""), "Pebble", "updates",
                          "2026121207", "Pebble", "Pebble.exe")
EXE = os.environ.get("PEBBLE_1207_EXE", DEFAULT_EXE)
REPO_EXE = os.path.join(os.path.dirname(HERE), "Pebble.exe")


def load(path):
    with open(path, "rb") as fh:
        return fh.read()


@unittest.skipUnless(os.path.exists(EXE), "pinned 2026121207 binary not installed")
class BlockCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load(EXE)
        cls.image_base, cls.secs = bc.pe_sections(cls.data)

    def test_build_is_pinned(self):
        self.assertTrue(bc.check_build(self.data))
        self.assertEqual(bc.sha256_hex(self.data).upper(), bc.BUILD_SHA256)

    def test_other_binary_is_rejected(self):
        if not os.path.exists(REPO_EXE):
            self.skipTest("repository-root Pebble.exe not present")
        self.assertFalse(bc.check_build(load(REPO_EXE)))

    def test_name_pool_is_a_merged_literal_not_an_id_table(self):
        va, text = bc.find_name_pool(self.data, self.image_base, self.secs)
        self.assertEqual(va, 0x142206490)
        self.assertEqual(len(text), bc.NAME_POOL_LEN)
        self.assertTrue(text.startswith(b"airAirstoneStone"))
        refs = bc.name_pool_references(self.data, self.image_base, self.secs, va, len(text))
        targets = {ptr for _site, ptr, _size, _text in refs}
        # Only the pouch-name table and one "stone" slice point into the pool.
        self.assertIn(0x142206496, targets)
        self.assertIn(0x1422065AB, targets)
        self.assertLess(len(targets), 60)

    def test_state_encoding(self):
        lines = bc.verify_state_encoding(self.data, self.image_base, self.secs)
        self.assertEqual(lines, ["0x1403471bb: and r9d, 0x3f",
                                 "0x1403471bf: shr r10d, 6"])

    def test_registry_globals(self):
        lines = bc.verify_registry_access(self.data, self.image_base, self.secs)
        self.assertEqual(len(lines), 2)
        self.assertIn("0x141e82eb0", lines[0])
        self.assertIn("0x141e82eb8", lines[1])

    def test_clear_state_is_zero(self):
        lines = bc.verify_air_clear(self.data, self.image_base, self.secs)
        self.assertIn("0x14025a552: xor r8d, r8d", lines)
        self.assertIn("0x14025a5b9: xor r8d, r8d", lines)

    def test_mirror_bed_states(self):
        self.assertEqual(bc.verify_bed_states(self.data, self.image_base, self.secs),
                         ["0x1402dfc82: mov r8w, 0x180",
                          "0x1402dfcd2: mov r8w, 0x180",
                          "0x1402dfcec: mov r8w, 0x1d80",
                          "0x1402dfd13: mov r8w, 0x1d84"])


if __name__ == "__main__":
    unittest.main()

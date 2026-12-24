"""Offline tests for the one-shot bn.py argument parsing; no BN analysis."""
import unittest

from _re import bn


class ParseAddrTests(unittest.TestCase):
    def test_addr_only_for_address_commands(self):
        self.assertEqual(bn.parse_addr("hlil", ["0x140001020"]), 0x140001020)
        self.assertEqual(bn.parse_addr("xrefs", ["1234"]), 1234)
        self.assertIsNone(bn.parse_addr("dump", ["_re/decompiled", "0x140001020"]))
        self.assertIsNone(bn.parse_addr("funcs", ["gpu"]))
        self.assertIsNone(bn.parse_addr("strings", ["PEBBLE_GPU"]))

    def test_address_command_without_address_raises(self):
        with self.assertRaises(ValueError):
            bn.parse_addr("hlil", [])


class ParseDumpTests(unittest.TestCase):
    def test_dump_dir_and_addrs(self):
        self.assertEqual(bn.parse_dump_args(["_re/decompiled", "0x10", "32"]),
                         ("_re/decompiled", [0x10, 32]))

    def test_dump_without_dir_raises(self):
        with self.assertRaises(ValueError):
            bn.parse_dump_args([])


if __name__ == "__main__":
    unittest.main()

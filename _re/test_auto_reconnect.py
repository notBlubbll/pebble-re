"""Offline tests for the auto-reconnect never-expire patches; never starts a game.

Byte-level only: the generated patch is applied to the hash-pinned image in
memory and the two patched branches are checked against the exe.
"""
import hashlib
import unittest

import pefile

from mods.clientside.src import auto_reconnect_1207, build_pbmod, builds, pbmod


class Build2301Tests(unittest.TestCase):
    def test_2301_table(self):
        table = builds.mod_table(auto_reconnect_1207, "2301")
        self.assertIsNotNone(table)
        self.assertEqual(table.SOURCE_SHA256, builds.by_id("2301").sha256)
        self.assertEqual([name for name, *_ in table.SCALAR_PATCHES],
                         ["retry-never-expires", "disconnect-never-expires"])
        self.assertEqual([(va, orig, pat)
                          for _name, va, orig, pat in table.SCALAR_PATCHES],
                         [(0x1403D1756, b"\x76\x6c", b"\xeb\x6c"),
                          (0x1403ED398, b"\x76\x64", b"\xeb\x64")])


class Build2801Tests(unittest.TestCase):
    def test_2801_table(self):
        table = builds.mod_table(auto_reconnect_1207, "2801")
        self.assertIsNotNone(table)
        self.assertEqual(table.SOURCE_SHA256, builds.by_id("2801").sha256)
        self.assertEqual(table.TARGET_BUILD, 2026122801)
        self.assertEqual([name for name, *_ in table.SCALAR_PATCHES],
                         ["retry-never-expires", "disconnect-never-expires"])
        self.assertEqual([(va, orig, pat)
                          for _name, va, orig, pat in table.SCALAR_PATCHES],
                         [(0x140475317, b"\x76\x6c", b"\xeb\x6c"),
                          (0x140497206, b"\x76\x64", b"\xeb\x64")])
        # the 2301 table is untouched by the overlay
        self.assertEqual(auto_reconnect_1207.RETRY_CHECK_VA, 0x1403D1756)
        self.assertEqual(auto_reconnect_1207.DISCONNECT_CHECK_VA, 0x1403ED398)

    def test_2801_exe_patch_verifies(self):
        exe = builds.by_id("2801").find_exe()
        if exe is None:
            self.skipTest("2801 executable not available")
        source = exe.read_bytes()
        if hashlib.sha256(source).hexdigest() != builds.by_id("2801").sha256:
            self.skipTest("2801 executable is not the registered build")
        table = builds.mod_table(auto_reconnect_1207, "2801")
        for name, va, original, _replacement in table.SCALAR_PATCHES:
            context = table.UNIQUE_CONTEXTS[name]
            with self.subTest(name=name):
                self.assertEqual(source.count(context), 1)
                self.assertTrue(context.endswith(original))
        mod = build_pbmod.auto_reconnect(source)
        self.assertEqual(mod["name"], "auto-reconnect")
        self.assertEqual(mod["target_build"], 2026122801)
        self.assertEqual(mod["target_sha256"],
                         auto_reconnect_1207.BUILDS["2801"]["SOURCE_SHA256"])
        patched, report = pbmod.apply_mods(source, [mod])
        self.assertEqual(len(report), 2)
        pe = pefile.PE(data=source, fast_load=True)
        for name, va, original, replacement in table.SCALAR_PATCHES:
            offset = pe.get_offset_from_rva(va - auto_reconnect_1207.IMAGE_BASE)
            with self.subTest(name=name):
                self.assertEqual(source[offset:offset + len(original)], original)
                self.assertEqual(patched[offset:offset + len(replacement)], replacement)


if __name__ == "__main__":
    unittest.main()

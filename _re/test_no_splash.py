"""Offline tests for the no-splash window patch; never starts a game.

Byte-level only: the generated patch is applied to the hash-pinned
2026121602 image in memory and the style immediate is checked against the
disassembly (``mov r9d, 0x90800201`` -> ``0x80800201``, i.e. WS_VISIBLE
cleared).  No process is launched or patched.
"""
import hashlib
import os
from pathlib import Path
import unittest

import pefile

from mods.clientside.src import build_pbmod, builds, no_splash_1602, pbmod


def _installed_1602():
    candidates = [Path(os.environ.get("PEBBLE_1602_EXE", ""))]
    if os.environ.get("TEMP"):
        candidates.append(Path(os.environ["TEMP"]) / "opencode" / "Pebble-2026121602"
                          / "Pebble" / "Pebble.exe")
    candidates += [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Pebble" / "Pebble.exe",
        Path(os.environ.get("APPDATA", "")) / "Pebble" / "updates" / "2026121602"
        / "Pebble" / "Pebble.exe",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return candidates[-1]


INSTALLED = _installed_1602()
HAVE = (INSTALLED.is_file()
        and hashlib.sha256(INSTALLED.read_bytes()).hexdigest() == no_splash_1602.SOURCE_SHA256)


class Constants(unittest.TestCase):
    def test_patch_only_clears_ws_visible(self):
        self.assertEqual(no_splash_1602.SPLASH_STYLE_ORIGINAL,
                         bytes.fromhex("41b9") + no_splash_1602.SPLASH_STYLE_VISIBLE.to_bytes(4, "little"))
        self.assertEqual(no_splash_1602.SPLASH_STYLE_PATCH,
                         bytes.fromhex("41b9") + no_splash_1602.SPLASH_STYLE_HIDDEN.to_bytes(4, "little"))
        self.assertEqual(no_splash_1602.SPLASH_STYLE_VISIBLE & ~0x10000000,
                         no_splash_1602.SPLASH_STYLE_HIDDEN)
        self.assertEqual(no_splash_1602.make_patch(), no_splash_1602.SPLASH_STYLE_PATCH)
        self.assertEqual(len(no_splash_1602.SPLASH_STYLE_PATCH),
                         len(no_splash_1602.SPLASH_STYLE_ORIGINAL))

    def test_patch_image_refuses_a_foreign_source(self):
        with self.assertRaises(ValueError):
            no_splash_1602.patch_image(b"not the client")


@unittest.skipUnless(HAVE, "hash-pinned 2026121602 executable not installed")
class ImagePatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLED.read_bytes()

    def test_original_bytes_at_the_style_site(self):
        pe = pefile.PE(data=self.source, fast_load=True)
        offset = pe.get_offset_from_rva(no_splash_1602.SPLASH_STYLE_VA
                                       - no_splash_1602.IMAGE_BASE)
        self.assertEqual(self.source[offset:offset + 6],
                         no_splash_1602.SPLASH_STYLE_ORIGINAL)
        self.assertEqual(self.source.count(no_splash_1602.SPLASH_STYLE_ORIGINAL), 1)

    def test_patch_image_changes_only_the_style_immediate(self):
        patched = no_splash_1602.patch_image(self.source)
        pe = pefile.PE(data=self.source, fast_load=True)
        offset = pe.get_offset_from_rva(no_splash_1602.SPLASH_STYLE_VA
                                       - no_splash_1602.IMAGE_BASE)
        self.assertEqual(patched[offset:offset + 6],
                         no_splash_1602.SPLASH_STYLE_PATCH)
        self.assertEqual(patched[:offset], self.source[:offset])
        self.assertEqual(patched[offset + 6:], self.source[offset + 6:])

    def test_mod_manifest_patches_the_style_site(self):
        mod = build_pbmod.no_splash(self.source)
        self.assertEqual(mod["name"], "no-splash")
        self.assertEqual(mod["target_sha256"], no_splash_1602.SOURCE_SHA256)
        self.assertEqual([p["name"] for p in mod["patches"]], ["hide-splash-window"])
        patch = mod["patches"][0]
        self.assertEqual((patch["va"], patch["original"], patch["patch"]),
                         (no_splash_1602.SPLASH_STYLE_VA,
                          no_splash_1602.SPLASH_STYLE_ORIGINAL,
                          no_splash_1602.SPLASH_STYLE_PATCH))
        patched, report = pbmod.apply_mods(self.source, [mod])
        self.assertEqual(len(report), 1)
        self.assertEqual(patched, no_splash_1602.patch_image(self.source))

    def test_default_roster_contains_it(self):
        mods = build_pbmod.default_mods(self.source, extra_mods=False)
        self.assertIn("no-splash", [m["name"] for m in mods])
        combined, report = pbmod.apply_mods(self.source, mods)
        self.assertEqual(len(report), sum(len(m["patches"]) for m in mods))
        pe = pefile.PE(data=self.source, fast_load=True)
        offset = pe.get_offset_from_rva(no_splash_1602.SPLASH_STYLE_VA
                                       - no_splash_1602.IMAGE_BASE)
        self.assertEqual(combined[offset:offset + 6],
                         no_splash_1602.SPLASH_STYLE_PATCH)

    def test_missing_style_bytes_are_refused(self):
        broken = bytearray(self.source)
        pe = pefile.PE(data=self.source, fast_load=True)
        offset = pe.get_offset_from_rva(no_splash_1602.SPLASH_STYLE_VA
                                       - no_splash_1602.IMAGE_BASE)
        broken[offset + 2] ^= 0xFF
        with self.assertRaises(ValueError):
            build_pbmod.no_splash(bytes(broken))


class Build2001Tests(unittest.TestCase):
    """The 2001 overlay of the same patch (verified against the 2001 exe if present)."""

    def test_2001_table_clears_ws_visible(self):
        table = builds.mod_table(no_splash_1602, "2001")
        self.assertIsNotNone(table)
        self.assertEqual(table.SPLASH_STYLE_ORIGINAL, bytes.fromhex("41b900008090"))
        self.assertEqual(table.SPLASH_STYLE_PATCH, bytes.fromhex("41b900008080"))
        self.assertEqual(table.SPLASH_STYLE_VISIBLE & ~0x10000000,
                         table.SPLASH_STYLE_HIDDEN)
        self.assertEqual(table.make_patch(table), table.SPLASH_STYLE_PATCH)
        # the 1602 table is untouched by the overlay
        self.assertEqual(no_splash_1602.SPLASH_STYLE_VA, 0x140600D86)

    def test_2001_exe_patch_verifies(self):
        exe = builds.by_id("2001").find_exe()
        if exe is None:
            self.skipTest("2001 executable not available")
        source = exe.read_bytes()
        if hashlib.sha256(source).hexdigest() != builds.by_id("2001").sha256:
            self.skipTest("2001 executable is not the registered build")
        mod = build_pbmod.no_splash(source)
        self.assertEqual(mod["target_build"], 2026122001)
        self.assertEqual(mod["target_sha256"],
                         no_splash_1602.BUILDS["2001"]["SOURCE_SHA256"])
        patch = mod["patches"][0]
        self.assertEqual(patch["va"], 0x14098F526)
        self.assertEqual(patch["original"], bytes.fromhex("41b900008090"))
        self.assertEqual(patch["patch"], bytes.fromhex("41b900008080"))
        _patched, report = pbmod.apply_mods(source, [mod])
        self.assertEqual(len(report), 1)


class Build2103Tests(unittest.TestCase):
    """The 2103 overlay of the same patch (verified against the 2103 exe if present)."""

    def test_2103_table_clears_ws_visible(self):
        table = builds.mod_table(no_splash_1602, "2103")
        self.assertIsNotNone(table)
        self.assertEqual(table.SOURCE_SHA256, builds.by_id("2103").sha256)
        self.assertEqual(table.SPLASH_STYLE_ORIGINAL, bytes.fromhex("41b900008090"))
        self.assertEqual(table.SPLASH_STYLE_PATCH, bytes.fromhex("41b900008080"))
        self.assertEqual(table.SPLASH_STYLE_VISIBLE & ~0x10000000,
                         table.SPLASH_STYLE_HIDDEN)
        self.assertEqual(table.make_patch(table), table.SPLASH_STYLE_PATCH)
        # the 1602 and 2001 tables are untouched by the overlay
        self.assertEqual(no_splash_1602.SPLASH_STYLE_VA, 0x140600D86)
        self.assertEqual(no_splash_1602.BUILDS["2001"]["SPLASH_STYLE_VA"], 0x14098F526)

    def test_2103_exe_patch_verifies(self):
        exe = builds.by_id("2103").find_exe()
        if exe is None:
            self.skipTest("2103 executable not available")
        source = exe.read_bytes()
        if hashlib.sha256(source).hexdigest() != builds.by_id("2103").sha256:
            self.skipTest("2103 executable is not the registered build")
        mod = build_pbmod.no_splash(source)
        self.assertEqual(mod["target_build"], 2026122103)
        self.assertEqual(mod["target_sha256"],
                         no_splash_1602.BUILDS["2103"]["SOURCE_SHA256"])
        patch = mod["patches"][0]
        self.assertEqual(patch["va"], 0x140D84B06)
        self.assertEqual(patch["original"], bytes.fromhex("41b900008090"))
        self.assertEqual(patch["patch"], bytes.fromhex("41b900008080"))
        patched, report = pbmod.apply_mods(source, [mod])
        self.assertEqual(len(report), 1)
        pe = pefile.PE(data=source, fast_load=True)
        offset = pe.get_offset_from_rva(0x140D84B06 - no_splash_1602.IMAGE_BASE)
        self.assertEqual(patched[offset:offset + 6], bytes.fromhex("41b900008080"))


class Build2801Tests(unittest.TestCase):
    """The 2801 overlay of the same patch (verified against the 2801 exe if present)."""

    def test_2801_table_clears_ws_visible(self):
        table = builds.mod_table(no_splash_1602, "2801")
        self.assertIsNotNone(table)
        self.assertEqual(table.SOURCE_SHA256, builds.by_id("2801").sha256)
        self.assertEqual(table.SPLASH_STYLE_VA, 0x141E412D6)
        self.assertEqual(table.SPLASH_STYLE_ORIGINAL, bytes.fromhex("41b900008090"))
        self.assertEqual(table.SPLASH_STYLE_PATCH, bytes.fromhex("41b900008080"))
        self.assertEqual(table.SPLASH_STYLE_VISIBLE & ~0x10000000,
                         table.SPLASH_STYLE_HIDDEN)
        self.assertEqual(table.make_patch(table), table.SPLASH_STYLE_PATCH)
        # the 1602/2001/2103 tables are untouched by the overlay
        self.assertEqual(no_splash_1602.SPLASH_STYLE_VA, 0x140600D86)
        self.assertEqual(no_splash_1602.BUILDS["2001"]["SPLASH_STYLE_VA"], 0x14098F526)
        self.assertEqual(no_splash_1602.BUILDS["2103"]["SPLASH_STYLE_VA"], 0x140D84B06)
        self.assertEqual(no_splash_1602.BUILDS["2301"]["SPLASH_STYLE_VA"], 0x140CCD936)

    def test_2801_exe_patch_verifies(self):
        exe = builds.by_id("2801").find_exe()
        if exe is None:
            self.skipTest("2801 executable not available")
        source = exe.read_bytes()
        if hashlib.sha256(source).hexdigest() != builds.by_id("2801").sha256:
            self.skipTest("2801 executable is not the registered build")
        mod = build_pbmod.no_splash(source)
        self.assertEqual(mod["target_build"], 2026122801)
        self.assertEqual(mod["target_sha256"],
                         no_splash_1602.BUILDS["2801"]["SOURCE_SHA256"])
        self.assertEqual(source.count(no_splash_1602.BUILDS["2801"]["SPLASH_STYLE_ORIGINAL"]), 1)
        patch = mod["patches"][0]
        self.assertEqual(patch["va"], 0x141E412D6)
        self.assertEqual(patch["original"], bytes.fromhex("41b900008090"))
        self.assertEqual(patch["patch"], bytes.fromhex("41b900008080"))
        patched, report = pbmod.apply_mods(source, [mod])
        self.assertEqual(len(report), 1)
        pe = pefile.PE(data=source, fast_load=True)
        offset = pe.get_offset_from_rva(0x141E412D6 - no_splash_1602.IMAGE_BASE)
        self.assertEqual(patched[offset:offset + 6], bytes.fromhex("41b900008080"))


if __name__ == "__main__":
    unittest.main()

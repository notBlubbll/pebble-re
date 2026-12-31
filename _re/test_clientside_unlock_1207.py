"""Offline tests for the clientside 1602 unlock patcher; never launches a client."""
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from mods.clientside.src import builds, unlock_1207 as unlock


def _installed_1602():
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Pebble" / "Pebble.exe",
        Path(os.environ.get("APPDATA", "")) / "Pebble" / "updates" / "2026121602" / "Pebble" / "Pebble.exe",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return candidates[-1]


INSTALLED_1602 = _installed_1602()
HAVE_SOURCE = (INSTALLED_1602.is_file()
               and hashlib.sha256(INSTALLED_1602.read_bytes()).hexdigest() == unlock.SOURCE_SHA256)

# The overlay builds are working copies under TEMP (update the registry's
# find_exe if they move); each table is checked byte by byte only when its exe
# is present and hash-pinned.
UNLOCK_OVERLAY_MODS = {
    "creative-unlocker": "SCALAR_PATCHES",
    "test-realm": "TEST_REALM_PATCHES",
    "tpa-unlocker": "TPA_PATCHES",
}

OVERLAY_EXES = {}
for _build_id in ("2001", "2103", "2301", "2801"):
    _exe = builds.by_id(_build_id).find_exe()
    if _exe is not None and _exe.is_file() and hashlib.sha256(
            _exe.read_bytes()).hexdigest() == builds.by_id(_build_id).sha256:
        OVERLAY_EXES[_build_id] = _exe

INSTALLED_2001 = OVERLAY_EXES.get("2001")
HAVE_SOURCE_2001 = INSTALLED_2001 is not None
INSTALLED_2103 = OVERLAY_EXES.get("2103")
HAVE_SOURCE_2103 = INSTALLED_2103 is not None

# Kept for the older 2001-only test names.
UNLOCK_2001_MODS = UNLOCK_OVERLAY_MODS


class PatcherMetadata(unittest.TestCase):
    def test_wrong_build_is_rejected_before_pe_parsing(self):
        with self.assertRaisesRegex(ValueError, "expected build"):
            unlock.patch_image(b"not a Pebble executable")
        with self.assertRaisesRegex(ValueError, "expected build"):
            unlock.patch_image(b"not a Pebble executable", "0" * 64)

    def test_patch_list_is_same_length_unique_and_effective(self):
        names = [name for name, *_ in unlock.SCALAR_PATCHES]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(unlock.SCALAR_PATCHES), 24)
        for name, va, original, replacement in unlock.SCALAR_PATCHES:
            with self.subTest(name=name):
                self.assertEqual(len(original), len(replacement))
                self.assertNotEqual(original, replacement)
                self.assertGreaterEqual(va, unlock.IMAGE_BASE)
                self.assertIsInstance(replacement, bytes)

    def test_unknown_command_fallback_is_never_patched(self):
        # 0x14006EC8A is the 1602 "Unknown command: /..." template emitter.
        emitter = 0x14006EC8A
        for name, va, *_ in unlock.SCALAR_PATCHES:
            self.assertGreaterEqual(abs(va - emitter), 0x100,
                                    f"{name} must stay clear of the unknown-command fallback")
            self.assertTrue(va < emitter or va > emitter + 0x20, name)

    def test_creative_inventory_constants(self):
        self.assertEqual(unlock.CREATIVE_INVENTORY_FUNCTION, 0x1403B70E0)
        self.assertEqual(unlock.CREATIVE_INVENTORY_CATALOGUE, 0x142576F98)
        self.assertEqual(unlock.CREATIVE_INVENTORY_ITEM_COUNT, 749)
        self.assertEqual(len(unlock.CREATIVE_INVENTORY_GATES), 14)


@unittest.skipUnless(HAVE_SOURCE, "installed 2026121602 build not available")
class PatcherAgainstInstalledBuild(unittest.TestCase):
    def setUp(self):
        self.source = INSTALLED_1602.read_bytes()
        self.patched, self.applied = unlock.patch_image(self.source)

    def test_size_and_everything_outside_patch_sites_is_unchanged(self):
        self.assertEqual(len(self.patched), len(self.source))
        self.assertEqual(self.applied[-1], "creative-inventory-hard-deny-2")
        pe = unlock.pefile.PE(data=self.source, fast_load=True)
        allowed = set()
        for _, va, original, _ in unlock.SCALAR_PATCHES:
            start = pe.get_offset_from_rva(va - unlock.IMAGE_BASE)
            allowed.update(range(start, start + len(original)))
        for offset in range(len(self.source)):
            if offset in allowed:
                continue
            if self.patched[offset] != self.source[offset]:
                self.fail(f"unexpected change at file offset {offset:#x}")

    def test_each_scalar_patch_landed_exactly(self):
        pe = unlock.pefile.PE(data=self.source, fast_load=True)
        for name, va, original, replacement in unlock.SCALAR_PATCHES:
            offset = pe.get_offset_from_rva(va - unlock.IMAGE_BASE)
            with self.subTest(name=name):
                self.assertEqual(self.source[offset:offset + len(original)], original)
                self.assertEqual(self.patched[offset:offset + len(replacement)], replacement)

    def test_emitter_bytes_are_untouched(self):
        pe = unlock.pefile.PE(data=self.source, fast_load=True)
        offset = pe.get_offset_from_rva(0x14006EC8A - unlock.IMAGE_BASE)
        self.assertEqual(self.patched[offset:offset + 16], self.source[offset:offset + 16])

    def test_repeated_patch_is_stable(self):
        again, _ = unlock.patch_image(self.source)
        self.assertEqual(again, self.patched)

    def test_cli_verifies_dry_run_and_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "patched.exe"
            run = [sys.executable, str(Path(unlock.__file__)),
                   str(INSTALLED_1602), str(out)]
            dry = subprocess.run(run + ["--dry-run"], capture_output=True, text=True, timeout=120)
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn("nothing written", dry.stdout)
            self.assertFalse(out.exists())
            first = subprocess.run(run, capture_output=True, text=True, timeout=120)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertTrue(out.exists())
            written = out.read_bytes()
            self.assertEqual(written, self.patched)
            second = subprocess.run(run, capture_output=True, text=True, timeout=120)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(out.read_bytes(), written)


class _OverlayTables:
    """The overlay tables of one build resolve through builds.mod_table."""

    BUILD_ID = None

    def test_every_mod_has_a_table(self):
        for mod, attr in UNLOCK_OVERLAY_MODS.items():
            table = builds.mod_table(unlock, self.BUILD_ID, mod)
            self.assertIsNotNone(table, mod)
            self.assertEqual(table.SOURCE_SHA256, builds.by_id(self.BUILD_ID).sha256)
            patches = getattr(table, attr)
            names = [name for name, *_ in patches]
            self.assertEqual(len(names), len(set(names)), mod)
            for name, va, original, replacement in patches:
                with self.subTest(mod=mod, name=name):
                    self.assertEqual(len(original), len(replacement))
                    self.assertNotEqual(original, replacement)
                    self.assertGreaterEqual(va, unlock.IMAGE_BASE)
                    self.assertIsInstance(replacement, bytes)

    def test_each_patch_matches_the_pristine_build(self):
        exe = OVERLAY_EXES.get(self.BUILD_ID)
        if exe is None:
            self.skipTest(f"{self.BUILD_ID} build not available")
        source = exe.read_bytes()
        pe = unlock.pefile.PE(data=source, fast_load=True)
        for mod, attr in UNLOCK_OVERLAY_MODS.items():
            table = builds.mod_table(unlock, self.BUILD_ID, mod)
            for name, va, original, _ in getattr(table, attr):
                offset = pe.get_offset_from_rva(va - unlock.IMAGE_BASE)
                with self.subTest(mod=mod, name=name):
                    self.assertEqual(source[offset:offset + len(original)], original)

    def test_2103_table_copies_the_2001_key_set(self):
        if self.BUILD_ID != "2103":
            self.skipTest("only the 2103 table is asserted here")
        for mod, attr in UNLOCK_OVERLAY_MODS.items():
            old = [name for name, *_ in getattr(builds.mod_table(unlock, "2001", mod), attr)]
            new = [name for name, *_ in getattr(builds.mod_table(unlock, "2103", mod), attr)]
            self.assertEqual(new, old, mod)


class Build2001Tables(_OverlayTables, unittest.TestCase):
    BUILD_ID = "2001"


class Build2103Tables(_OverlayTables, unittest.TestCase):
    BUILD_ID = "2103"


class Build2301Tables(_OverlayTables, unittest.TestCase):
    BUILD_ID = "2301"

    def test_2301_table_copies_the_2103_key_set(self):
        # Every 2103 patch must survive the port; 2301 may add its own patches.
        # test-realm adds the PBTEST pong version-byte mask (owner byte writer).
        extra = {"test-realm": ["test-realm-owner-pong"]}
        for mod, attr in UNLOCK_OVERLAY_MODS.items():
            old = [name for name, *_ in getattr(builds.mod_table(unlock, "2103", mod), attr)]
            new = [name for name, *_ in getattr(builds.mod_table(unlock, "2301", mod), attr)]
            self.assertEqual(new, old + extra.get(mod, []), mod)


class Build2801Tables(_OverlayTables, unittest.TestCase):
    BUILD_ID = "2801"

    def test_2801_table_copies_the_2301_key_set(self):
        # 2801 is a straight port of the 2301 roster: every patch name is
        # kept, with 2801 addresses and 2801 original bytes.
        for mod, attr in UNLOCK_OVERLAY_MODS.items():
            old = [name for name, *_ in getattr(builds.mod_table(unlock, "2301", mod), attr)]
            new = [name for name, *_ in getattr(builds.mod_table(unlock, "2801", mod), attr)]
            self.assertEqual(new, old, mod)

    def test_2801_creative_inventory_constants(self):
        table = builds.mod_table(unlock, "2801", "creative-unlocker")
        self.assertEqual(table.CREATIVE_INVENTORY_FUNCTION, 0x140523D50)
        self.assertEqual(table.CREATIVE_INVENTORY_CATALOGUE, 0x1437199B0)
        self.assertEqual(table.CREATIVE_INVENTORY_ITEM_COUNT, 815)
        self.assertEqual(len(table.CREATIVE_INVENTORY_GATES), 16)


if __name__ == "__main__":
    unittest.main()

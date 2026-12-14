"""Offline tests for the clientside 1207 unlock patcher; never launches a client."""
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from mods.clientside import unlock_1207 as unlock

INSTALLED_1207 = Path(os.environ.get("APPDATA", "")) / "Pebble" / "updates" / "2026121207" / "Pebble" / "Pebble.exe"
HAVE_SOURCE = INSTALLED_1207.is_file() and hashlib.sha256(INSTALLED_1207.read_bytes()).hexdigest() == unlock.SOURCE_SHA256


class PatcherMetadata(unittest.TestCase):
    def test_wrong_build_is_rejected_before_pe_parsing(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            unlock.patch_image(b"not a Pebble executable")

    def test_patch_list_is_same_length_unique_and_effective(self):
        names = [name for name, *_ in unlock.SCALAR_PATCHES]
        self.assertEqual(len(names), len(set(names)))
        for name, va, original, replacement in unlock.SCALAR_PATCHES:
            with self.subTest(name=name):
                self.assertEqual(len(original), len(replacement))
                self.assertNotEqual(original, replacement)
                self.assertGreaterEqual(va, unlock.IMAGE_BASE)
                self.assertIsInstance(replacement, bytes)

    def test_unknown_command_fallback_is_never_patched(self):
        # 0x140069a01 is the "That command is unavailable in this session."
        # emitter. Patching it would mis-dispatch every unknown command.
        emitter = 0x140069A01
        for name, va, *_ in unlock.SCALAR_PATCHES:
            self.assertGreaterEqual(abs(va - emitter), 0x100,
                                    f"{name} must stay clear of the unknown-command fallback")
            self.assertTrue(va < emitter or va > emitter + 0x20, name)

    def test_table_constants(self):
        self.assertEqual(unlock.WHITELIST_GIVE_ARM - unlock.WHITELIST_TABLE, -0x1C3C0C9)
        self.assertEqual(unlock.WHITELIST_ALLOWED, 26)
        self.assertEqual(unlock.WHITELIST_ENTRIES, 206)
        self.assertNotEqual(unlock.WHITELIST_DENY_ARM, unlock.WHITELIST_GIVE_ARM)


@unittest.skipUnless(HAVE_SOURCE, "installed 2026121207 build not available")
class PatcherAgainstInstalledBuild(unittest.TestCase):
    def setUp(self):
        self.source = INSTALLED_1207.read_bytes()
        self.patched, self.applied = unlock.patch_image(self.source)

    def test_size_and_everything_outside_patch_sites_is_unchanged(self):
        self.assertEqual(len(self.patched), len(self.source))
        self.assertEqual(self.applied[-1], "creative-inventory-item-table")
        pe = unlock.pefile.PE(data=self.source, fast_load=True)
        allowed = set()
        for _, va, original, _ in unlock.SCALAR_PATCHES:
            start = pe.get_offset_from_rva(va - unlock.IMAGE_BASE)
            allowed.update(range(start, start + len(original)))
        table_start = pe.get_offset_from_rva(unlock.WHITELIST_TABLE - unlock.IMAGE_BASE)
        table_end = table_start + 4 * unlock.WHITELIST_ENTRIES
        for offset in range(len(self.source)):
            if table_start <= offset < table_end or offset in allowed:
                continue
            if self.patched[offset] != self.source[offset]:
                self.fail(f"unexpected change at file offset {offset:#x}")
        self.assertEqual(self.patched[table_start:table_end],
                         struct.pack("<i", unlock.WHITELIST_GIVE_ARM - unlock.WHITELIST_TABLE) * unlock.WHITELIST_ENTRIES)

    def test_each_scalar_patch_landed_exactly(self):
        pe = unlock.pefile.PE(data=self.source, fast_load=True)
        for name, va, original, replacement in unlock.SCALAR_PATCHES:
            offset = pe.get_offset_from_rva(va - unlock.IMAGE_BASE)
            with self.subTest(name=name):
                self.assertEqual(self.source[offset:offset + len(original)], original)
                self.assertEqual(self.patched[offset:offset + len(replacement)], replacement)

    def test_emitter_bytes_are_untouched(self):
        pe = unlock.pefile.PE(data=self.source, fast_load=True)
        offset = pe.get_offset_from_rva(0x140069A01 - unlock.IMAGE_BASE)
        self.assertEqual(self.patched[offset:offset + 16], self.source[offset:offset + 16])

    def test_repeated_patch_is_stable(self):
        again, _ = unlock.patch_image(self.source)
        self.assertEqual(again, self.patched)

    def test_cli_verifies_dry_run_and_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "patched.exe"
            run = [sys.executable, str(Path(unlock.__file__)),
                   str(INSTALLED_1207), str(out)]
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


if __name__ == "__main__":
    unittest.main()

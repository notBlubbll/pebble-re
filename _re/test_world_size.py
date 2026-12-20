"""Offline tests for the opt-in world-size control; never starts a game.

Byte-level only: the generated patches are applied to the hash-pinned
2026121602 image in memory and compared with what the disassembly says each
layout-mode immediate should become.  No process is launched or patched.
"""
import hashlib
import os
from pathlib import Path
from unittest import mock
import unittest

import pefile

from mods.clientside.src import build_pbmod, launcher, memory_patch, world_size_1602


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
        and hashlib.sha256(INSTALLED.read_bytes()).hexdigest() == world_size_1602.SOURCE_SHA256)


def apply_patches(source, patches):
    """Apply mod patches to an in-memory image; return the new bytes."""
    pe = pefile.PE(data=bytes(source), fast_load=True)
    result = bytearray(source)
    for patch in patches:
        offset = pe.get_offset_from_rva(patch["va"] - world_size_1602.IMAGE_BASE)
        end = offset + len(patch["original"])
        if bytes(result[offset:end]) != patch["original"]:
            raise AssertionError(f"original bytes changed at {patch['va']:#x}")
        result[offset:end] = patch["patch"]
    return bytes(result)


class ValueValidation(unittest.TestCase):
    def test_rejects_bad_world_sizes(self):
        source = INSTALLED.read_bytes() if HAVE else None
        for blocks in (0, 8, 15, 16, 17, 96, 111, 4097, 4112, -16, True, "32"):
            with self.subTest(blocks=blocks):
                if HAVE:
                    with self.assertRaises(ValueError):
                        world_size_1602.make_patches(source, blocks)
                else:
                    # Range checking happens after the hash check, so pin the
                    # hash path only when the exact image is available.
                    pass


@unittest.skipUnless(HAVE, "hash-pinned 2026121602 executable not installed")
class ImagePatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLED.read_bytes()

    def test_original_bytes_at_every_site_match_the_1602_image(self):
        pe = pefile.PE(data=self.source, fast_load=True)
        for name, va, original, _operand in world_size_1602.SITES:
            with self.subTest(name=name):
                offset = pe.get_offset_from_rva(va - world_size_1602.IMAGE_BASE)
                self.assertEqual(self.source[offset:offset + len(original)], original)

    def test_patch_bytes_for_several_values(self):
        pe = pefile.PE(data=self.source, fast_load=True)
        for blocks in (112, 128, 512, 1248, 2496, 384, 4096):
            chunks = blocks // 16
            with self.subTest(blocks=blocks):
                patches = world_size_1602.make_mod(self.source, blocks)["patches"]
                patched = apply_patches(self.source, patches)
                self.assertEqual(len(patched), len(self.source))
                allowed = set()
                for patch in patches:
                    _name, _va, original, operand = next(
                        site for site in world_size_1602.SITES if site[0] == patch["name"])
                    expected = (original[:operand] + chunks.to_bytes(4, "little")
                                + original[operand + 4:])
                    self.assertEqual(patch["patch"], expected)
                    offset = pe.get_offset_from_rva(patch["va"] - world_size_1602.IMAGE_BASE)
                    allowed.update(range(offset, offset + len(expected)))
                    self.assertEqual(patched[offset:offset + len(expected)], expected)
                changed = {index for index, (a, b) in enumerate(zip(self.source, patched))
                           if a != b}
                self.assertTrue(changed)
                self.assertLessEqual(changed, allowed)
                self.assertEqual(
                    len(changed),
                    sum(sum(a != b for a, b in zip(p["original"], p["patch"]))
                        for p in patches))

    def test_values_already_native_are_skipped(self):
        # 2496 is already the mode 2/3 value; 384 is already the mode 1 value.
        self.assertEqual({p["name"] for p in world_size_1602.make_mod(self.source, 2496)["patches"]},
                         {"mode0-normal", "mode1-legacy-a", "mode1-legacy-b"})
        self.assertEqual({p["name"] for p in world_size_1602.make_mod(self.source, 384)["patches"]},
                         {"mode0-normal", "mode2", "mode3-streamed"})

    def test_wrong_executable_fails_closed(self):
        with self.assertRaises(ValueError):
            world_size_1602.make_patches(b"not the pinned executable", 32)

    def test_nothing_is_patched_without_the_option(self):
        mods = build_pbmod.default_mods(self.source)
        v_as = {patch.get("va") for mod in mods for patch in mod["patches"]}
        self.assertFalse(v_as & {site[1] for site in world_size_1602.SITES})
        self.assertNotIn("world-size", {mod["name"] for mod in mods})

    def test_launcher_default_roster_is_unchanged(self):
        class FakeGame:
            pid = 4242

            def wait(self):
                return 0

        # --no-extra-mods: the built-in roster only, so extra mods from a
        # sibling znw_pb-server checkout cannot change the expected counts.
        with mock.patch.object(memory_patch, "launch_patched", return_value=FakeGame()) as launch:
            self.assertEqual(launcher.main(["--game", str(INSTALLED), "--launch",
                                            "--no-extra-mods"]), 0)
        mods = launch.call_args.args[1]
        self.assertEqual((len(mods), sum(len(mod["patches"]) for mod in mods)), (13, 75))

    def test_launcher_option_adds_one_opt_in_mod(self):
        class FakeGame:
            pid = 4242

            def wait(self):
                return 0

        with mock.patch.object(memory_patch, "launch_patched", return_value=FakeGame()) as launch:
            self.assertEqual(launcher.main(["--game", str(INSTALLED), "--launch",
                                            "--no-extra-mods", "--world-size", "128"]), 0)
        mods = launch.call_args.args[1]
        self.assertEqual(len(mods), 14)
        self.assertEqual(mods[-1]["name"], "world-size")
        self.assertEqual(len(mods[-1]["patches"]), 5)
        self.assertEqual(sum(len(mod["patches"]) for mod in mods), 80)

    def test_launcher_layout_environment(self):
        class FakeGame:
            pid = 4242

            def wait(self):
                return 0

        def env_for(argv):
            with mock.patch.object(memory_patch, "launch_patched",
                                   return_value=FakeGame()) as launch:
                self.assertEqual(launcher.main(["--game", str(INSTALLED), "--launch"] + argv), 0)
            return launch.call_args.args[2]

        with mock.patch.dict(os.environ, {"PEBBLE_LAYOUT": "normal"}):
            # The default overrides an inherited value.
            self.assertEqual(env_for([])["PEBBLE_LAYOUT"], "streamed")
            self.assertEqual(env_for(["--layout", "normal"])["PEBBLE_LAYOUT"], "normal")
            self.assertEqual(env_for(["--layout", "streamed"])["PEBBLE_LAYOUT"], "streamed")
            self.assertNotIn("PEBBLE_LAYOUT", env_for(["--layout", "none"]))


if __name__ == "__main__":
    unittest.main()

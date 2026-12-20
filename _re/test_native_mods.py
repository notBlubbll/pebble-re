"""Offline tests for the native-mod launcher plumbing; never starts a game."""
import json
from pathlib import Path
import struct
import unittest

from mods.clientside.src import native_mods

MANIFEST = native_mods.load_manifest()
TEMPLATE = "chat_notice.immune"


class RequestedTests(unittest.TestCase):
    def test_off_by_default(self):
        self.assertEqual(native_mods.requested(environ={}), [])
        self.assertEqual(native_mods.requested(None, environ={native_mods.ENV: "  "}), [])

    def test_cli_wins_over_environment(self):
        env = {native_mods.ENV: "all"}
        self.assertEqual(native_mods.requested("chat_notice.immune", environ=env),
                         ["chat_notice.immune"])
        self.assertEqual(native_mods.requested(None, environ=env), ["all"])

    def test_comma_list_is_stripped(self):
        self.assertEqual(
            native_mods.requested(" a , b ,, c ", environ={}), ["a", "b", "c"])


class SelectTests(unittest.TestCase):
    def test_selects_known_hook(self):
        hooks = native_mods.select([TEMPLATE], MANIFEST)
        self.assertEqual([hook["id"] for hook in hooks], [TEMPLATE])
        self.assertEqual(hooks[0]["hook_va"], "0x14031B44E")

    def test_all_expands_to_every_hook(self):
        self.assertEqual([hook["id"] for hook in native_mods.select(["all"], MANIFEST)],
                         [hook["id"] for hook in MANIFEST["hooks"]])

    def test_empty_is_off(self):
        self.assertEqual(native_mods.select([], MANIFEST), [])

    def test_unknown_hook_is_rejected(self):
        with self.assertRaisesRegex(native_mods.NativeModError, "unknown native mod hook"):
            native_mods.select(["no.such.hook"], MANIFEST)


class ExclusionTests(unittest.TestCase):
    def test_template_excludes_the_assembly_immune_hook(self):
        hooks = native_mods.select([TEMPLATE], MANIFEST)
        self.assertEqual(native_mods.excluded_patches(hooks),
                         {("chat-notice", "snowman-immune"),
                          ("chat-notice", "immune-stub")})

    def test_filter_keeps_every_other_patch(self):
        mods = [{"name": "chat-notice", "version": "0",
                 "patches": [{"name": "snowman-immune"}, {"name": "immune-stub"},
                             {"name": "hook"}, {"name": "helper"}]},
                {"name": "god-mode", "version": "0", "patches": [{"name": "stub"}]}]
        hooks = native_mods.select([TEMPLATE], MANIFEST)
        filtered = native_mods.filter_mods(mods, native_mods.excluded_patches(hooks))
        self.assertEqual([patch["name"] for patch in filtered[0]["patches"]],
                         ["hook", "helper"])
        self.assertEqual(filtered[1], mods[1])
        # Original list is untouched.
        self.assertEqual(len(mods[0]["patches"]), 4)

    def test_no_exclusions_is_identity(self):
        mods = [{"name": "x", "patches": [{"name": "y"}]}]
        self.assertIs(native_mods.filter_mods(mods, set()), mods)


class ThunkTests(unittest.TestCase):
    def test_thunk_is_a_register_preserving_absolute_jump(self):
        target = 0x7FF612345678
        thunk = native_mods.make_thunk(target)
        self.assertEqual(thunk, b"\xff\x25\x00\x00\x00\x00" + struct.pack("<Q", target))
        self.assertEqual(len(thunk), 14)
        # jmp qword ptr [rip+0] reads the address right after the opcode.
        self.assertEqual(struct.unpack_from("<Q", thunk, 6)[0], target)

    def test_invalid_target_is_rejected(self):
        for bad in (0, -1, None, 2**64):
            with self.assertRaises(native_mods.NativeModError):
                native_mods.make_thunk(bad)

    def test_call_rel32_round_trips(self):
        hook, thunk = 0x14031B44E, 0x142B00000
        patch = native_mods.make_call(hook, thunk)
        self.assertEqual(patch[0], 0xE8)
        self.assertEqual(len(patch), 5)
        delta = struct.unpack_from("<i", patch, 1)[0]
        self.assertEqual(hook + 5 + delta, thunk)

    def test_call_out_of_rel32_range_is_rejected(self):
        with self.assertRaisesRegex(native_mods.NativeModError, "rel32"):
            native_mods.make_call(0x14031B44E, 0x14031B44E + 2**31 + 0x1000)


class ManifestTests(unittest.TestCase):
    def test_every_hook_is_complete(self):
        self.assertTrue(MANIFEST["hooks"])
        for hook in MANIFEST["hooks"]:
            self.assertIn(hook["entry"], ("call", "jmp"))
            int(hook["hook_va"], 16)
            bytes.fromhex(hook["original"])
            self.assertEqual(len(bytes.fromhex(hook["original"])), 5)
            self.assertTrue(hook["trampoline_export"])
            # A ported assembly mod excludes the patches it replaces; a
            # brand-new hook (no assembly counterpart) legitimately has none.
            self.assertIsInstance(hook["exclude_patches"], list)
            if hook["entry"] == "jmp":
                int(hook["resume_va"], 16)

    def test_manifest_is_json(self):
        json.loads(native_mods.MANIFEST.read_text(encoding="utf-8"))


@unittest.skipUnless(native_mods.DLL.is_file(), "pebble_native.dll not built")
class ExportTests(unittest.TestCase):
    def test_exports_resolve(self):
        exports = native_mods.export_rvas()
        for hook in MANIFEST["hooks"]:
            self.assertIn(hook["trampoline_export"], exports)


if __name__ == "__main__":
    unittest.main()

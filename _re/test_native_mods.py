"""Offline tests for the native-mod launcher plumbing; never starts a game."""
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock

from mods.clientside.src import native_mods

# The real merged manifest: whatever the crate's manifest/ dir and the checked
# out extra-mod roots provide (possibly empty on a machine without znw).
MANIFEST = native_mods.load_manifest()

# Behaviour tests use this fixture, not the real roster, so they do not depend
# on which native mods happen to be checked out next to the repo.
FIXTURE = {"hooks": [
    {"id": "demo.hook", "mod": "demo-mod", "hook_va": "0x140001000",
     "original": "e800000000", "entry": "call",
     "trampoline_export": "PEBBLE_TRAMP_DEMO",
     "exclude_patches": [["demo-mod", "stub"], ["demo-mod", "helper"]]}]}


class RequestedTests(unittest.TestCase):
    def test_off_by_default(self):
        self.assertEqual(native_mods.requested(environ={}), [])
        self.assertEqual(native_mods.requested(None, environ={native_mods.ENV: "  "}), [])

    def test_cli_wins_over_environment(self):
        env = {native_mods.ENV: "all"}
        self.assertEqual(native_mods.requested("demo.hook", environ=env), ["demo.hook"])
        self.assertEqual(native_mods.requested(None, environ=env), ["all"])

    def test_comma_list_is_stripped(self):
        self.assertEqual(
            native_mods.requested(" a , b ,, c ", environ={}), ["a", "b", "c"])


class SelectTests(unittest.TestCase):
    def test_selects_known_hook(self):
        hooks = native_mods.select(["demo.hook"], FIXTURE)
        self.assertEqual([hook["id"] for hook in hooks], ["demo.hook"])
        self.assertEqual(hooks[0]["hook_va"], "0x140001000")

    def test_all_expands_to_every_hook(self):
        self.assertEqual([hook["id"] for hook in native_mods.select(["all"], FIXTURE)],
                         [hook["id"] for hook in FIXTURE["hooks"]])

    def test_empty_is_off(self):
        self.assertEqual(native_mods.select([], FIXTURE), [])

    def test_unknown_hook_is_rejected(self):
        with self.assertRaisesRegex(native_mods.NativeModError, "unknown native mod hook"):
            native_mods.select(["no.such.hook"], FIXTURE)


class ExclusionTests(unittest.TestCase):
    def test_excluded_patches_come_from_every_hook(self):
        hooks = native_mods.select(["demo.hook"], FIXTURE)
        self.assertEqual(native_mods.excluded_patches(hooks),
                         {("demo-mod", "stub"), ("demo-mod", "helper")})

    def test_filter_keeps_every_other_patch(self):
        mods = [{"name": "demo-mod", "version": "0",
                 "patches": [{"name": "stub"}, {"name": "helper"},
                             {"name": "hook"}, {"name": "other"}]},
                {"name": "god-mode", "version": "0", "patches": [{"name": "stub"}]}]
        hooks = native_mods.select(["demo.hook"], FIXTURE)
        filtered = native_mods.filter_mods(mods, native_mods.excluded_patches(hooks))
        self.assertEqual([patch["name"] for patch in filtered[0]["patches"]],
                         ["hook", "other"])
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
        self.assertIsInstance(MANIFEST["hooks"], list)
        for hook in MANIFEST["hooks"]:
            self.assertIn(hook["entry"], ("call", "jmp"))
            int(hook["hook_va"], 16)
            bytes.fromhex(hook["original"])
            self.assertEqual(len(bytes.fromhex(hook["original"])), 5)
            self.assertTrue(hook["trampoline_export"])
            # A ported assembly mod excludes the patches it replaces; a
            # brand-new hook (no assembly counterpart) legitimately has none.
            self.assertIsInstance(hook["exclude_patches"], list)
            self.assertTrue(hook["source"])
            if hook["entry"] == "jmp":
                int(hook["resume_va"], 16)

    def test_manifest_is_merged_from_per_mod_files(self):
        # One file per mod, no shared hand-edited manifest: every hook comes
        # from a source file and ids are unique across the merge.
        sources = native_mods.manifest_sources()
        for path, _source in sources:
            self.assertTrue(Path(path).is_file(), path)
        ids = [hook["id"] for hook in MANIFEST["hooks"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_duplicate_hook_ids_are_rejected(self):
        hook = {"id": "dup.hook", "hook_va": "0x140000000", "original": "00",
                "entry": "call", "trampoline_export": "X", "exclude_patches": []}
        sources = [(Path("a.json"), "a"), (Path("b.json"), "b")]
        with mock.patch.object(native_mods.Path, "read_text",
                               side_effect=lambda *a, **k: json.dumps([hook])):
            with self.assertRaisesRegex(native_mods.NativeModError, "duplicate native hook id"):
                native_mods.merge_manifests(sources)

    def test_manifest_entries_must_be_arrays(self):
        with mock.patch.object(native_mods.Path, "read_text",
                               side_effect=lambda *a, **k: json.dumps({"hooks": []})):
            with self.assertRaisesRegex(native_mods.NativeModError, "JSON array"):
                native_mods.merge_manifests([(Path("a.json"), "a")])


class ExtraModsTests(unittest.TestCase):
    """Root discovery mirrors build_pbmod: env > sibling > submodule."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.mods = self.root / "mods"
        native = self.mods / "demo" / "native"
        native.mkdir(parents=True)
        (native / "mod.rs").write_text("", encoding="utf-8")
        (native / "manifest.json").write_text(json.dumps([
            {"id": "demo.hook", "hook_va": "0x140000000", "original": "90",
             "entry": "call", "trampoline_export": "PEBBLE_TRAMP_DEMO",
             "exclude_patches": []}]), encoding="utf-8")

    def test_explicit_empty_disables_every_root(self):
        self.assertEqual(native_mods.extra_mod_roots({native_mods.EXTRA_ENV: ""}), [])
        self.assertEqual(native_mods.native_mod_dirs({native_mods.EXTRA_ENV: ""}), [])

    def test_env_root_is_discovered(self):
        environ = {native_mods.EXTRA_ENV: str(self.mods)}
        self.assertEqual(native_mods.native_mod_dirs(environ),
                         [(self.mods / "demo", native_mods.EXTRA_ENV)])
        sources = native_mods.manifest_sources(environ)
        self.assertIn((self.mods / "demo" / "native" / "manifest.json",
                       f"{native_mods.EXTRA_ENV}: mods/demo/native"), sources)

    def test_multiple_env_roots_are_pathsep_separated(self):
        other = self.root / "other"
        other.mkdir()
        environ = {native_mods.EXTRA_ENV: os.pathsep.join([str(other), str(self.mods)])}
        self.assertEqual([root for root, _ in native_mods.extra_mod_roots(environ)][:2],
                         [other, self.mods])

    def test_folder_without_native_mod_is_ignored(self):
        (self.mods / "plain").mkdir()
        environ = {native_mods.EXTRA_ENV: str(self.mods)}
        self.assertEqual([mod.name for mod, _ in native_mods.native_mod_dirs(environ)],
                         ["demo"])

    def test_duplicate_folder_keeps_the_higher_priority_root(self):
        second = self.root / "second"
        (second / "demo" / "native").mkdir(parents=True)
        (second / "demo" / "native" / "mod.rs").write_text("", encoding="utf-8")
        environ = {native_mods.EXTRA_ENV: os.pathsep.join([str(self.mods), str(second)])}
        self.assertEqual([root for root, _ in native_mods.native_mod_dirs(environ)],
                         [self.mods / "demo"])


class NativeCheckDiscoveryTests(unittest.TestCase):
    """`_re/native_check.py` merges one definition file per native mod."""

    def test_discovered_specs_are_well_formed(self):
        from _re import native_check

        hooks = native_check.discover()
        for hook_id, spec in hooks.items():
            self.assertTrue(spec["source"], hook_id)
            for field in ("cases", "native", "compare"):
                self.assertIn(field, spec, f"{hook_id}: {field}")
            self.assertTrue(spec.get("assembly") or spec.get("expected"),
                            f"{hook_id}: needs assembly or expected")

    def test_extra_mod_check_files_are_discovered(self):
        from _re import native_check

        with tempfile.TemporaryDirectory() as tmp:
            native = Path(tmp) / "demo" / "native"
            native.mkdir(parents=True)
            (native / "mod.rs").write_text("", encoding="utf-8")
            (native / "native_check.py").write_text(
                "HOOKS = {'demo.hook': {'cases': [], 'native': lambda dll: None, "
                "'compare': ()}}\n", encoding="utf-8")
            hooks = native_check.discover({native_mods.EXTRA_ENV: tmp})
            self.assertIn("demo.hook", hooks)
            self.assertIn("mods/demo/native/native_check.py",
                          hooks["demo.hook"]["source"])


if __name__ == "__main__":
    unittest.main()

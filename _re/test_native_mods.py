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

    def test_explicit_only_hooks_are_left_out_of_all(self):
        manifest = {"hooks": [
            dict(FIXTURE["hooks"][0]),
            {"id": "demo.risky", "mod": "demo-mod", "hook_va": "0x140002000",
             "original": "e800000000", "entry": "call",
             "trampoline_export": "PEBBLE_TRAMP_RISKY", "explicit_only": True}]}
        self.assertEqual([hook["id"] for hook in native_mods.select(["all"], manifest)],
                         ["demo.hook"])
        self.assertEqual(
            [hook["id"] for hook in native_mods.select(["demo.risky"], manifest)],
            ["demo.risky"])

    def test_all_plus_a_name_adds_the_named_hook_once(self):
        manifest = {"hooks": [
            dict(FIXTURE["hooks"][0]),
            {"id": "demo.risky", "mod": "demo-mod", "hook_va": "0x140002000",
             "original": "e800000000", "entry": "call",
             "trampoline_export": "PEBBLE_TRAMP_RISKY", "explicit_only": True}]}
        # `all` used to swallow the names next to it (2026-12-29).
        self.assertEqual(
            [hook["id"] for hook in native_mods.select(["all", "demo.risky", "demo.hook"],
                                                       manifest)],
            ["demo.hook", "demo.risky"])
        with self.assertRaises(native_mods.NativeModError):
            native_mods.select(["all", "no.such.hook"], manifest)

    def test_a_bare_string_is_one_id(self):
        manifest = {"hooks": [
            dict(FIXTURE["hooks"][0]),
            {"id": "demo.risky", "mod": "demo-mod", "hook_va": "0x140002000",
             "original": "e800000000", "entry": "call",
             "trampoline_export": "PEBBLE_TRAMP_RISKY", "explicit_only": True}]}
        self.assertEqual([hook["id"] for hook in native_mods.select("all", manifest)],
                         ["demo.hook"])
        self.assertEqual([hook["id"] for hook in native_mods.select("demo.risky", manifest)],
                         ["demo.risky"])

    def test_empty_is_off(self):
        self.assertEqual(native_mods.select([], FIXTURE), [])

    def test_group_id_selects_every_hook_of_the_group(self):
        manifest = {"hooks": [
            {"id": "g.one", "mod": "demo", "entry": "call",
             "group": "demo.probe", "exclude_patches": []},
            {"id": "g.two", "mod": "demo", "entry": "call",
             "group": "demo.probe", "exclude_patches": []},
            {"id": "other", "mod": "demo", "entry": "call", "exclude_patches": []},
        ]}
        chosen = native_mods.select(["demo.probe"], manifest)
        self.assertEqual([hook["id"] for hook in chosen], ["g.one", "g.two"])

    def test_resume_must_follow_the_displaced_bytes(self):
        # Round 4: a 10-byte probe prefix with resume_va = hook + 12 skipped
        # push rbp/push rbx that the worker's epilogue pops anyway.
        hook = {"id": "probe.hook", "entry": "function",
                "hook_va": "0x14024B360",
                "original": "41574156415541545657",  # 10 bytes
                "resume_va": "0x14024B36C",  # hook + 12
                "original_export": "PEBBLE_ORIGINAL_PROBE"}
        with self.assertRaisesRegex(native_mods.NativeModError, "resume_va"):
            native_mods.hook_entry(hook)
        hook["resume_va"] = hex(0x14024B360 + 10)
        self.assertEqual(native_mods.hook_entry(hook), "function")

    def test_unknown_hook_is_rejected(self):
        with self.assertRaisesRegex(native_mods.NativeModError, "unknown native mod hook"):
            native_mods.select(["no.such.hook"], FIXTURE)

    def test_entry_kind_defaults_to_call(self):
        self.assertEqual(native_mods.hook_entry({"id": "x.hook"}), "call")

    def test_unknown_entry_kind_is_rejected(self):
        with self.assertRaisesRegex(native_mods.NativeModError, "unknown entry 'ret'"):
            native_mods.hook_entry({"id": "x.hook", "entry": "ret"})

    def test_function_entry_needs_its_sled_slot(self):
        with self.assertRaisesRegex(native_mods.NativeModError,
                                    "entry 'function' needs resume_va, original_export"):
            native_mods.hook_entry({"id": "x.hook", "entry": "function"})

    def test_mid_function_entry_needs_every_field(self):
        hook = {"id": "x.hook", "entry": "jmp"}
        with self.assertRaisesRegex(native_mods.NativeModError,
                                    "entry 'jmp' needs resume_va, skip_va, "
                                    "original_export, skip_export"):
            native_mods.hook_entry(hook)
        hook.update({"resume_va": "0x140001005", "skip_va": "0x140002000",
                     "original_export": "PEBBLE_ORIGINAL_X",
                     "skip_export": "PEBBLE_SKIP_X"})
        self.assertEqual(native_mods.hook_entry(hook), "jmp")

    def test_select_validates_the_chosen_hooks(self):
        manifest = {"hooks": [
            {"id": "bad.hook", "entry": "jmp", "hook_va": "0x140001000",
             "original": "9090909090", "trampoline_export": "T",
             "exclude_patches": []}]}
        with self.assertRaisesRegex(native_mods.NativeModError, "entry 'jmp' needs"):
            native_mods.select(["bad.hook"], manifest)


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

    def test_jump_rel32_round_trips(self):
        hook, thunk = 0x1402A2BD0, 0x142B00000
        patch = native_mods.make_jump(hook, thunk)
        self.assertEqual(patch[0], 0xE9)
        self.assertEqual(len(patch), 5)
        delta = struct.unpack_from("<i", patch, 1)[0]
        self.assertEqual(hook + 5 + delta, thunk)

    def test_continuation_replays_the_prologue_then_resumes(self):
        original = bytes.fromhex("415741564155")
        resume, sled = 0x1402A2BD6, 0x142B00000
        continuation = native_mods.make_continuation(original, resume, sled)
        self.assertEqual(continuation[:len(original)], original)
        self.assertEqual(continuation[len(original)], 0xE9)
        at = sled + len(original)
        delta = struct.unpack_from("<i", continuation, len(original) + 1)[0]
        self.assertEqual(at + 5 + delta, resume)

    def test_continuation_needs_a_full_hook_patch(self):
        with self.assertRaises(native_mods.NativeModError):
            native_mods.make_continuation(b"\x90\x90", 0x140000000, 0x142B00000)

    def test_continuation_relocates_a_leading_call(self):
        # `call 0x1404000B0` displaced from 0x14007899A (hub_speed.chat): the
        # sled must still reach the dispatcher.  Copied verbatim it would jump
        # to 0x1404000B0 + (sled - hook) - free address space in the client.
        hook, target, resume, sled = (0x14007899A, 0x1404000B0, 0x14007899F,
                                      0x142B00000)
        original = b"\xE8" + struct.pack("<i", target - (hook + 5))
        continuation = native_mods.make_continuation(original, resume, sled,
                                                     source_va=hook)
        self.assertEqual(continuation[0], 0xE8)
        delta = struct.unpack_from("<i", continuation, 1)[0]
        self.assertEqual(sled + 5 + delta, target)
        # The trailing jump resumes at the hook's resume address.
        at = sled + len(original)
        self.assertEqual(continuation[len(original)], 0xE9)
        delta = struct.unpack_from("<i", continuation, len(original) + 1)[0]
        self.assertEqual(at + 5 + delta, resume)

    def test_continuation_relocates_a_leading_jump(self):
        hook, target, sled = 0x14007898B, 0x140078A46, 0x142B00000
        original = b"\xE9" + struct.pack("<i", target - (hook + 5))
        continuation = native_mods.make_continuation(original, hook + 5, sled,
                                                     source_va=hook)
        delta = struct.unpack_from("<i", continuation, 1)[0]
        self.assertEqual(sled + 5 + delta, target)

    def test_continuation_refuses_a_relative_branch_without_source(self):
        original = b"\xE8" + struct.pack("<i", 0x10)
        with self.assertRaisesRegex(native_mods.NativeModError, "rel32"):
            native_mods.make_continuation(original, 0x140000000, 0x142B00000)

    def test_continuation_relocation_out_of_range_is_rejected(self):
        hook = 0x14007899A
        original = b"\xE8" + struct.pack("<i", 0x1000)
        with self.assertRaisesRegex(native_mods.NativeModError, "rel32"):
            native_mods.make_continuation(original, hook + 5,
                                          hook + 2**31, source_va=hook)

    def test_continuation_keeps_the_instructions_after_a_relocated_call(self):
        hook, target, sled = 0x14007899A, 0x1404000B0, 0x142B00000
        original = b"\xE8" + struct.pack("<i", target - (hook + 5)) + b"\x90"
        continuation = native_mods.make_continuation(original, hook + 6, sled,
                                                     source_va=hook)
        self.assertEqual(continuation[5:6], b"\x90")
        delta = struct.unpack_from("<i", continuation, 1)[0]
        self.assertEqual(sled + 5 + delta, target)


class DefaultAndBuildTests(unittest.TestCase):
    def fixture(self):
        return {"hooks": [
            {"id": "always.hook", "mod": "demo", "entry": "call", "exclude_patches": []},
            {"id": "default.hook", "mod": "demo", "entry": "call", "default": True,
             "exclude_patches": []},
            {"id": "old.hook", "mod": "demo", "entry": "call", "default": True,
             "builds": ["1602"], "exclude_patches": []},
            {"id": "new.hook", "mod": "other", "entry": "function", "default": True,
             "builds": ["2001"], "resume_va": "0x140000006",
             "original": "415741564155",
             "original_export": "PEBBLE_ORIGINAL_NEW", "exclude_patches": []},
        ]}

    def test_default_ids_are_per_build(self):
        self.assertEqual(native_mods.default_ids("1602", self.fixture()),
                         ["default.hook", "old.hook"])
        self.assertEqual(native_mods.default_ids("2001", self.fixture()),
                         ["default.hook", "new.hook"])

    def test_default_ids_need_the_owning_mod_in_the_roster(self):
        self.assertEqual(
            native_mods.default_ids("1602", self.fixture(),
                                    mods=[{"name": "demo"}]),
            ["default.hook", "old.hook"])
        self.assertEqual(
            native_mods.default_ids("2001", self.fixture(),
                                    mods=[{"name": "demo"}]),
            ["default.hook"])
        self.assertEqual(
            native_mods.default_ids("2001", self.fixture(),
                                    mods=[{"name": "other"}]),
            ["new.hook"])

    def test_no_native_wins_over_everything(self):
        fixture = self.fixture()
        self.assertEqual(
            native_mods.resolve_requested("always.hook", {}, no_native=True,
                                          build="1602", manifest=fixture), [])
        self.assertEqual(
            native_mods.resolve_requested(None, {native_mods.ENV: "always.hook"},
                                          no_native=True, build="1602",
                                          manifest=fixture), [])

    def test_explicit_list_wins_over_defaults(self):
        self.assertEqual(
            native_mods.resolve_requested("always.hook", {}, build="1602",
                                          manifest=self.fixture()),
            ["always.hook"])

    def test_defaults_apply_without_an_explicit_list(self):
        self.assertEqual(
            native_mods.resolve_requested(None, {}, build="1602",
                                          manifest=self.fixture()),
            ["default.hook", "old.hook"])

    def test_select_respects_builds(self):
        fixture = self.fixture()
        self.assertEqual([h["id"] for h in native_mods.select(["all"], fixture, "1602")],
                         ["always.hook", "default.hook", "old.hook"])
        self.assertEqual([h["id"] for h in native_mods.select(["all"], fixture, "2001")],
                         ["always.hook", "default.hook", "new.hook"])
        with self.assertRaisesRegex(native_mods.NativeModError, "not available for build 2001"):
            native_mods.select(["old.hook"], fixture, "2001")

    def test_select_without_a_build_keeps_every_hook(self):
        self.assertEqual(len(native_mods.select(["all"], self.fixture())), 4)


class ManifestTests(unittest.TestCase):
    def test_every_hook_is_complete(self):
        self.assertIsInstance(MANIFEST["hooks"], list)
        for hook in MANIFEST["hooks"]:
            self.assertIn(hook["entry"], ("call", "function", "jmp"))
            native_mods.hook_entry(hook)
            int(hook["hook_va"], 16)
            original = bytes.fromhex(hook["original"])
            # A call hook replaces one call (5 bytes); a function-entry hook
            # covers the displaced prologue prefix (5 bytes or more).
            self.assertGreaterEqual(len(original), 5)
            if hook["entry"] == "call":
                self.assertGreaterEqual(len(original), 5)
            self.assertTrue(hook["trampoline_export"])
            # A ported assembly mod excludes the patches it replaces; a
            # brand-new hook (no assembly counterpart) legitimately has none.
            self.assertIsInstance(hook["exclude_patches"], list)
            self.assertTrue(hook["source"])
            if hook["entry"] in ("jmp", "function"):
                int(hook["resume_va"], 16)
            if hook["entry"] == "function":
                # The launcher writes the continuation sled into this slot.
                self.assertTrue(hook["original_export"])
            if hook["entry"] == "jmp":
                # Mid-function: the sled plus the skip target slot.
                int(hook["skip_va"], 16)
                self.assertTrue(hook["original_export"])
                self.assertTrue(hook["skip_export"])
            if "builds" in hook:
                self.assertIsInstance(hook["builds"], list)
                self.assertTrue(hook["builds"])
            # `slots` (per-build constants) must parse for every hook.
            native_mods.hook_slots(hook)


class ProfileSaveSitesTests(unittest.TestCase):
    """Every profile_save hook's `original` is the build's executable bytes.

    Checks the installed builds' manifests: 2103 (base manifest), 2301 and
    2801 (`manifest/profile_save-2301.json` / `-2801.json`).  The default
    build (2801) is checked through its per-build override.
    """

    def test_every_profile_save_hook_matches_the_executable(self):
        # Round 6: profile_save.probe.journal_live declared `83 ec 80`
        # (sub rsp, imm8) where 0x141343B70 begins with `81 ec 80 00 00 00`
        # (imm32), so the launch was refused inside the suspended process.
        import hashlib
        from mods.clientside.src import builds
        try:
            import pefile
        except ImportError:
            self.skipTest("pefile is not installed")
        checked = []
        for build in ("2103", "2301", "2801"):
            spec = builds.by_id(build)
            exe = spec.find_exe()
            if exe is None:
                continue
            data = exe.read_bytes()
            # find_exe's fallback install directory may hold another build
            # (the 2103 slot resolves to the installed 2301 exe here); the
            # SHA-256 is the identity.
            if hashlib.sha256(data).hexdigest() != spec.sha256:
                continue
            pe = pefile.PE(data=data, fast_load=True)
            base = pe.OPTIONAL_HEADER.ImageBase
            hooks = [hook for hook in native_mods.load_manifest(build=build)["hooks"]
                     if hook["id"].startswith("profile_save.")]
            self.assertEqual(len(hooks), 11,
                             f"build {build}: expected 11 profile_save hooks")
            for hook in hooks:
                native_mods.hook_entry(hook)
                va = int(hook["hook_va"], 16)
                want = bytes.fromhex(hook["original"])
                have = pe.get_data(va - base, len(want))
                with self.subTest(build=build, hook=hook["id"]):
                    self.assertIn(build, hook["builds"])
                    self.assertEqual(have, want,
                                     f"{build} {hook['id']}: bytes at {va:#x} "
                                     f"are {have.hex()}, expected {want.hex()}")
            checked.append(build)
        if not checked:
            self.skipTest("no Pebble build is installed")
        self.assertIn(builds.DEFAULT_ID, checked)

    def test_the_profile_save_group_selects_all_eleven_hooks(self):
        for build in ("2103", "2301", "2801"):
            group = native_mods.select(["profile_save"], build=build)
            self.assertEqual(len(group), 11, build)
            self.assertEqual(
                {hook["id"] for hook in group},
                {hook["id"] for hook in
                 native_mods.load_manifest(build=build)["hooks"]
                 if hook["id"].startswith("profile_save.")},
                build)
            probes = native_mods.select(["profile_save.probe"], build=build)
            self.assertEqual(len(probes), 9, build)
            self.assertTrue(all(hook["id"].startswith("profile_save.probe.")
                                for hook in probes), build)
            self.assertEqual(
                len(native_mods.select(
                    ["profile_save.capture", "profile_save.send",
                     "profile_save.probe"], build=build)),
                11, build)


class SlotTests(unittest.TestCase):
    def test_slots_parse_hex_strings_and_ints(self):
        hook = {"id": "demo.hook", "slots": {"A": "0x8570", "B": 3}}
        self.assertEqual(native_mods.hook_slots(hook), [("A", 0x8570), ("B", 3)])

    def test_no_slots_is_empty(self):
        self.assertEqual(native_mods.hook_slots({"id": "x"}), [])
        self.assertEqual(native_mods.hook_slots({"id": "x", "slots": {}}), [])

    def test_bad_slots_are_rejected(self):
        for slots in ({"A": "nope"}, {"A": -1}, {"A": 1 << 64}, {"not an id": 1},
                      {"A": 1.5}, []):
            with self.assertRaises(native_mods.NativeModError, msg=repr(slots)):
                native_mods.hook_slots({"id": "x", "slots": slots})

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
        # The submodule root is always searched; pin the repo root to the
        # empty temp tree so these tests see only the roots they set up,
        # whichever native mods the checked-out mods/znw submodule contains.
        from mods.clientside.src import build_pbmod
        for module, attribute, value in (
                (native_mods, "REPO_ROOT", self.root),
                (build_pbmod, "repo_root", lambda: self.root)):
            patched = mock.patch.object(module, attribute, value)
            patched.start()
            self.addCleanup(patched.stop)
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


class JmpTrampolineTests(unittest.TestCase):
    """The mid-function trampoline's real compiled bytes, emulated in unicorn.

    Runs the same emulation as ``_re/native_checks/jmp_entry.py`` (which
    ``python -m _re.native_check --all`` executes) at both possible entry
    parities: the game must see identical registers, flags and ``rsp`` at the
    continuation sled and at the skip target.
    """

    @classmethod
    def setUpClass(cls):
        try:
            cls.dll = native_mods.build_dll()
        except Exception as exc:  # no cargo and no prebuilt DLL
            raise unittest.SkipTest(f"native mod DLL not available: {exc}")

    def emulate(self, alignment, skip=False, patch=None):
        from _re.native_checks.common import emulate_jmp_trampoline

        return emulate_jmp_trampoline(self.dll, alignment, skip, patch=patch)

    def assert_restored(self, result, path):
        self.assertIsNone(result["fault"], result)
        self.assertEqual(result["path"], path)
        self.assertTrue(result["rsp_restored"], result)
        self.assertEqual(result["flags"], "0x0246")
        self.assertTrue(result["gprs_restored"], result)
        self.assertTrue(result["xmm_restored"], result)
        self.assertTrue(result["stack_intact"], result)
        # The handler's frame is 16-byte aligned whichever parity we entered.
        self.assertEqual(result["handler_rsp_mod16"], 0, result)

    def test_continue_restores_everything_at_both_parities(self):
        for alignment in (0, 8):
            with self.subTest(alignment=alignment):
                self.assert_restored(self.emulate(alignment), "continue")

    def test_skip_lands_on_the_target_with_the_original_state(self):
        for alignment in (0, 8):
            with self.subTest(alignment=alignment):
                self.assert_restored(self.emulate(alignment, skip=True), "skip")

    def test_a_broken_alignment_is_caught(self):
        # Negative control: drop the `add rsp, 8` that makes the frame aligned
        # for an rsp%16==8 entry.  The handler then runs on a misaligned stack
        # (its movaps spills would fault on real hardware) - the check must see
        # it, proving the positive cases above are not vacuous.
        result = self.emulate(0, patch=(bytes.fromhex("4883c408"),
                                        bytes.fromhex("4883c400")))
        self.assertEqual(result["handler_rsp_mod16"], 8, result)


class PositionIndependenceTests(unittest.TestCase):
    """check_displaced: a displaced stream must be replayable from the sled."""

    def test_rip_relative_stream_is_rejected(self):
        # The old profile_save.send hook: `jmp qword [rip+0xdf25a2]`, the send
        # import thunk.  Replayed at the sled it jumped into invalid memory.
        with self.assertRaisesRegex(native_mods.NativeModError, "rip-relative"):
            native_mods.check_displaced("profile_save.send", "ff25a225df00")

    def test_short_branch_is_rejected(self):
        with self.assertRaisesRegex(native_mods.NativeModError, "short branch"):
            native_mods.check_displaced("short.hook", "eb0590909090")

    def test_short_jcc_into_the_stream_is_refused(self):
        hook, sled = 0x14010AB29, 0x142B00000
        original = bytes.fromhex("833e0174fb")  # je -> hook, the stream's own start
        with self.assertRaisesRegex(native_mods.NativeModError, "displaced stream"):
            native_mods.make_continuation(original, hook + 5, sled, source_va=hook)

    def test_short_jcc_to_the_resume_address_is_allowed(self):
        # `je +0` targets the instruction after the displaced bytes: that is the
        # resume address, a legitimate target.
        hook, sled = 0x14010AB29, 0x142B00000
        original = bytes.fromhex("833e017400")
        continuation = native_mods.make_continuation(
            original, hook + 5, sled, source_va=hook)
        delta = struct.unpack_from("<i", continuation, 5)[0]
        self.assertEqual(sled + 9 + delta, hook + 5)

    def test_short_jcc_is_widened_and_relocated(self):
        # hub_arena_pvp.target: `cmp dword [rsi],1; je +0xd` at 0x14010AB29.  The
        # sled replays the compare as is and the short `je` as `0F 84 rel32` to
        # the same target, then resumes after the five displaced bytes.
        hook, sled = 0x14010AB29, 0x142B00000
        original = bytes.fromhex("833e01740d")
        native_mods.check_displaced("hub_arena_pvp.target", original.hex())
        continuation = native_mods.make_continuation(
            original, hook + len(original), sled, source_va=hook)
        self.assertEqual(continuation[:3], b"\x83\x3e\x01")
        self.assertEqual(continuation[3:5], b"\x0f\x84")
        delta = struct.unpack_from("<i", continuation, 5)[0]
        self.assertEqual(sled + 9 + delta, hook + 5 + 0x0D)
        self.assertEqual(continuation[9], 0xE9)
        delta = struct.unpack_from("<i", continuation, 10)[0]
        self.assertEqual(sled + 14 + delta, hook + 5)
        self.assertEqual(len(continuation), 14)

    def test_short_jcc_needs_the_source_address(self):
        with self.assertRaisesRegex(native_mods.NativeModError, "source_va"):
            native_mods.make_continuation(bytes.fromhex("833e01740d"), 0x14010AB2E,
                                          0x142B00000)

    def test_truncated_stream_is_rejected(self):
        with self.assertRaisesRegex(native_mods.NativeModError, "whole instructions"):
            native_mods.check_displaced("short.hook", "488b")

    def test_unknown_opcode_fails_closed_in_the_fallback(self):
        # 0x62 is an EVEX prefix the minimal decoder does not implement.
        with self.assertRaises(native_mods.NativeModError):
            native_mods._decode_minimal(bytes.fromhex("62f17c48"))

    def test_fallback_decoder_knows_the_byte_size_alu_forms(self):
        # A hook placed in a code cave carries the cave's `00` filler as its
        # displaced stream; without these forms a launcher with no capstone
        # refused such a hook (hub_snowman.hall_gate).
        try:
            import capstone
        except ImportError:
            self.skipTest("capstone not installed")
        streams = (
            "0000", "41005010", "44005010", "004201", "800805", "80481005",
            "44005010" "41084110" "42104110" "44184110" "42204110"
            "44284110" "42304110" "44384110" "3a08" "02c8",
        )
        for stream in streams:
            with self.subTest(stream=stream):
                data = bytes.fromhex(stream)
                self.assertEqual(native_mods._decode_minimal(data),
                                 native_mods._decode_capstone(data, capstone))

    def test_rel32_branch_is_allowed_and_relocated(self):
        hook, target, sled = 0x14007899F, 0x140078DE5, 0x142B00000
        original = bytes.fromhex("84c0") + b"\x0f\x85" + struct.pack("<i", target - (hook + 8))
        native_mods.check_displaced("back_command.chat", original.hex())
        continuation = native_mods.make_continuation(
            original, hook + len(original), sled, source_va=hook)
        delta = struct.unpack_from("<i", continuation, 4)[0]
        self.assertEqual(sled + 8 + delta, target)

    def test_branch_into_the_displaced_stream_is_refused(self):
        hook, sled = 0x140000000, 0x142B00000
        original = b"\x90\xe9" + struct.pack("<i", -6)  # jmp hook+1
        with self.assertRaisesRegex(native_mods.NativeModError, "displaced stream"):
            native_mods.make_continuation(original, hook + 7, sled, source_va=hook)

    def _displaced_hooks(self):
        for hook in native_mods.load_manifest(build="2103")["hooks"]:
            if hook.get("entry", "call") in ("jmp", "function"):
                if native_mods.hook_applies(hook, "2103"):
                    yield hook

    def test_every_merged_2103_hook_passes_the_position_check(self):
        hooks = list(self._displaced_hooks())
        self.assertTrue(hooks, "no displaced hooks in the merged manifest")
        for hook in hooks:
            with self.subTest(hook=hook["id"]):
                native_mods.check_displaced(hook["id"], hook["original"])

    def test_fallback_decoder_agrees_with_capstone_on_the_merged_manifest(self):
        try:
            import capstone
        except ImportError:
            self.skipTest("capstone not installed")
        for hook in self._displaced_hooks():
            with self.subTest(hook=hook["id"]):
                data = bytes.fromhex(hook["original"])
                self.assertEqual(native_mods._decode_minimal(data),
                                 native_mods._decode_capstone(data, capstone))

    def test_hook_entry_rejects_the_old_thunk(self):
        hook = {"id": "profile_save.send", "entry": "jmp", "mod": "profile-save",
                "original": "ff25a225df00", "hook_va": "0x141211DD0",
                "resume_va": "0x141211DD6", "skip_va": "0x141211DD6",
                "trampoline_export": "PEBBLE_TRAMP_X",
                "original_export": "A", "skip_export": "B"}
        with self.assertRaisesRegex(native_mods.NativeModError, "profile_save.send"):
            native_mods.select(["profile_save.send"], {"hooks": [hook]}, build="2103")


if __name__ == "__main__":
    unittest.main()

class VerifySitesTests(unittest.TestCase):
    """`verify_sites` against the installed default build (skipped without it)."""

    @classmethod
    def setUpClass(cls):
        from mods.clientside.src import build_pbmod, builds, pbmod
        exe = builds.by_id("2103").find_exe()
        if exe is None:
            raise unittest.SkipTest("build 2103 is not installed")
        try:
            source = exe.read_bytes()
            cls.mods = build_pbmod.default_mods(source, "local", extra_mods=True,
                                                build="2103")
            cls.hooks = native_mods.select("all", build="2103")
            # The launcher's order: drop the patches the hooks supersede, then apply.
            cls.mods = native_mods.filter_mods(cls.mods,
                                               native_mods.excluded_patches(cls.hooks))
            cls.patched, _report = pbmod.apply_mods(source, cls.mods, allow_mapped=True)
        except Exception as error:  # no mod tables on this machine
            raise unittest.SkipTest(f"default roster unavailable: {error}")

    def test_every_default_hook_matches_the_executable(self):
        checked = native_mods.verify_sites(self.patched, self.mods, self.hooks)
        self.assertEqual(checked, len(self.hooks))
        self.assertGreater(len(self.hooks), 0)

    def test_a_wrong_original_is_named_before_any_launch(self):
        hook = dict(self.hooks[0])
        flipped = "00" if not hook["original"].startswith("00") else "ff"
        hook["original"] = flipped + hook["original"][2:]
        with self.assertRaisesRegex(native_mods.NativeModError,
                                    hook["id"].replace(".", "\\.")):
            native_mods.verify_sites(self.patched, self.mods, [hook])


class Build2801OverrideTests(unittest.TestCase):
    """The 2801 per-build override files (`manifest/<mod>-2801.json`).

    An override replaces its base manifest for build 2801 (`manifest_sources`),
    so it must stay within the base roster: every hook id it names exists in
    the base file, a `builds` list names 2801, the displaced bytes decode, and
    - when the crate's DLL is built - every export it needs is in the DLL.
    These tests never launch a game.
    """

    def setUp(self):
        directory = native_mods.MANIFEST_DIR
        self.base = {}
        for path in sorted(directory.glob("*.json")):
            if not native_mods._is_per_build(path):
                self.base[path.stem] = _read_hooks(path)
        self.overrides = {path.name[: -len("-2801.json")]: path
                          for path in sorted(directory.glob("*-2801.json"))}
        if not self.overrides:
            raise unittest.SkipTest("no manifest/<mod>-2801.json beside the crate")

    def test_an_override_never_introduces_a_hook_id(self):
        for mod, path in self.overrides.items():
            base = self.base.get(mod)
            if base is None:
                continue
            known = {hook["id"] for hook in base}
            strangers = [hook["id"] for hook in _read_hooks(path)
                          if hook["id"] not in known]
            self.assertEqual(strangers, [], f"{path.name}")

    def test_an_override_hook_names_build_2801(self):
        named = 0
        for path in self.overrides.values():
            for hook in _read_hooks(path):
                if hook.get("builds") is not None:
                    named += 1
                    self.assertIn("2801", hook["builds"], hook["id"])
        self.assertGreater(named, 0)

    def test_a_jmp_or_function_original_decodes_to_whole_instructions(self):
        checked = 0
        parked = 0
        for path in self.overrides.values():
            for hook in _read_hooks(path):
                if "original" not in hook:
                    # A parked entry (explicit-only, site not located on 2801).
                    parked += 1
                    continue
                if hook.get("entry") in ("jmp", "function"):
                    native_mods.check_displaced(hook["id"], hook["original"])
                    checked += 1
        self.assertGreater(checked, 0)

    def test_a_call_entry_resumes_right_after_the_displaced_call(self):
        for path in self.overrides.values():
            for hook in _read_hooks(path):
                if "original" in hook and hook.get("entry", "call") == "call":
                    self.assertEqual(
                        int(hook["resume_va"], 16),
                        int(hook["hook_va"], 16) + len(hook["original"]) // 2,
                        hook["id"])

    def test_every_override_export_is_in_the_built_dll(self):
        if not native_mods.DLL.is_file():
            raise unittest.SkipTest(f"native mod DLL not built: {native_mods.DLL}")
        exports = native_mods.export_rvas()
        for path in self.overrides.values():
            for hook in _read_hooks(path):
                for field in ("trampoline_export", "original_export", "skip_export"):
                    if hook.get(field):
                        self.assertIn(hook[field], exports,
                                      f"{hook['id']}: {field}")


def _read_hooks(path):
    """The hook array of one manifest file (``{"hooks": [...]}`` or a bare list)."""
    document = json.loads(path.read_text(encoding="utf-8"))
    hooks = document["hooks"] if isinstance(document, dict) else document
    return [hook for hook in hooks if isinstance(hook, dict) and "id" in hook]
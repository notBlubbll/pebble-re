"""Offline tests for extra-mod discovery from znw_pb-server / PEBBLE_EXTRA_MODS."""
import os
from pathlib import Path
import struct
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

from mods.clientside.src import build_pbmod, launcher, pbmod, unlock_1207

HAVE = False
try:
    from _re.test_pbmod import HAVE as _HAVE_INSTALLED, INSTALLED
    HAVE = _HAVE_INSTALLED
except ImportError:  # pragma: no cover - only when run outside the repo root
    INSTALLED = None

_SERIAL = [0]


def _mod_source(stem, mod_name=None, version="1.0.0", patch_va=None, patch_offset=None):
    _SERIAL[0] += 1
    if patch_va is None:
        offset = _SERIAL[0] if patch_offset is None else patch_offset
        body = (f'[{{"name": {mod_name or stem!r}, "version": {version!r},\n'
                f'  "target_build": 2026121602, "target_sha256": "0" * 64,\n'
                f'  "description": "",\n'
                f'  "patches": [{{"name": "p", "offset": {offset}, '
                f'"original": b"\\x00", "patch": b"\\x01"}}]}}]')
    else:
        body = (f'[{{"name": {mod_name or stem!r}, "version": {version!r},\n'
                f'  "target_build": 2026121602, "target_sha256": SOURCE_SHA256,\n'
                f'  "description": "",\n'
                f'  "patches": [{{"name": "p", "va": {patch_va:#x}, '
                f'"original": bytes(8), "patch": b"\\x90" * 8}}]}}]')
    return ("import hashlib\n"
            f"SOURCE_SHA256 = {unlock_1207.SOURCE_SHA256!r}\n\n"
            "def mods(source):\n"
            "    return " + textwrap.indent(body, "    ").lstrip() + "\n")


def write_mod(root, stem, **kwargs):
    """Write a loose entry module directly in an extra-mods root."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{stem}_1602.py"
    path.write_text(_mod_source(stem, **kwargs), encoding="utf-8")
    return path


def write_package(root, folder, stem, **kwargs):
    """Write one mod folder with exactly one entry module."""
    directory = Path(root) / folder
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{stem}_1602.py"
    path.write_text(_mod_source(stem, **kwargs), encoding="utf-8")
    return path


class DiscoveryTests(unittest.TestCase):
    """Discovery order: env > sibling > submodule.

    The fixture entries are named ``*_1602.py``, so the loads below pin build
    1602: this class tests discovery, not the build switch.
    """
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "pebble-re"
        self.root.mkdir()
        self.patcher = mock.patch.object(build_pbmod, "repo_root", return_value=self.root)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        before = set(sys.modules)

        def cleanup():
            for name in set(sys.modules) - before:
                sys.modules.pop(name, None)
        self.addCleanup(cleanup)

    def sibling_root(self):
        return Path(self.tmp.name) / "znw_pb-server" / "mods"

    def submodule_root(self):
        return self.root / "mods" / "znw" / "mods"

    def test_loose_entry_file_is_loaded_and_labelled(self):
        write_mod(Path(self.tmp.name) / "env-mods", "env_demo")
        mods = build_pbmod.load_extra_mods(
            b"source", {"PEBBLE_EXTRA_MODS": str(Path(self.tmp.name) / "env-mods")},
            build="1602")
        self.assertEqual([m["name"] for m in mods], ["env_demo"])
        self.assertEqual(mods[0]["origin"], "PEBBLE_EXTRA_MODS")
        self.assertEqual(mods[0]["module"], "env_demo_1602")

    def test_mod_folder_with_one_entry_is_one_mod(self):
        write_package(self.sibling_root(), "hub_demo", "hub_demo")
        mods = build_pbmod.load_extra_mods(b"source", {}, build="1602")
        self.assertEqual([m["name"] for m in mods], ["hub_demo"])
        self.assertEqual(mods[0]["module"], "hub_demo_1602")
        self.assertEqual(mods[0]["origin"], "znw_pb-server (sibling)")

    def test_mod_folder_with_two_entries_is_rejected(self):
        directory = self.sibling_root() / "ambiguous"
        directory.mkdir(parents=True)
        (directory / "one_1602.py").write_text(_mod_source("one"), encoding="utf-8")
        (directory / "two_1207.py").write_text(_mod_source("two"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "exactly one entry module"):
            build_pbmod.load_extra_mods(b"source", {})

    def test_empty_env_disables_every_source(self):
        write_package(self.submodule_root(), "sub_demo", "sub_demo")
        self.assertEqual(build_pbmod.load_extra_mods(b"source", {"PEBBLE_EXTRA_MODS": ""}), [])
        self.assertEqual(build_pbmod.extra_mod_sources({"PEBBLE_EXTRA_MODS": ""}), [])

    def test_missing_directory_is_ignored(self):
        self.assertEqual(build_pbmod.load_extra_mods(
            b"source", {"PEBBLE_EXTRA_MODS": str(Path(self.tmp.name) / "nope")}), [])

    def test_sibling_precedes_submodule_and_each_mod_loads_once(self):
        write_package(self.sibling_root(), "shared", "shared")
        write_package(self.sibling_root(), "sibling_only", "sibling_only")
        write_package(self.submodule_root(), "shared", "shared")
        write_package(self.submodule_root(), "submodule_only", "submodule_only")
        mods = build_pbmod.load_extra_mods(b"source", {}, build="1602")
        self.assertEqual(sorted(m["name"] for m in mods),
                         ["shared", "sibling_only", "submodule_only"])
        shared = next(m for m in mods if m["name"] == "shared")
        self.assertEqual(shared["origin"], "znw_pb-server (sibling)")

    def test_env_precedes_sibling_and_submodule(self):
        env_dir = Path(self.tmp.name) / "env-mods"
        write_package(env_dir, "shared", "shared")
        write_package(self.sibling_root(), "shared", "shared")
        write_package(self.submodule_root(), "shared", "shared")
        mods = build_pbmod.load_extra_mods(b"source", {"PEBBLE_EXTRA_MODS": str(env_dir)},
                                           build="1602")
        self.assertEqual(len(mods), 1)
        self.assertEqual(mods[0]["origin"], "PEBBLE_EXTRA_MODS")

    def test_empty_submodule_directory_is_absent_and_hinted(self):
        (self.root / "mods" / "znw" / "mods").mkdir(parents=True)
        self.assertEqual(build_pbmod.load_extra_mods(b"source", {}), [])
        hint = build_pbmod.submodule_hint({})
        self.assertIn("git submodule update --init mods/znw", hint)
        self.assertIsNone(build_pbmod.submodule_hint({"PEBBLE_EXTRA_MODS": ""}))

    def test_no_hint_when_submodule_checkout_is_absent(self):
        self.assertIsNone(build_pbmod.submodule_hint({}))

    def test_file_without_contract_entry_point_is_rejected(self):
        directory = Path(self.tmp.name) / "bad-mods"
        directory.mkdir()
        (directory / "broken_1602.py").write_text("VALUE = 1\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "must define mods"):
            build_pbmod.load_extra_mods(b"source", {"PEBBLE_EXTRA_MODS": str(directory)},
                                        build="1602")

    def test_later_patch_supersedes_the_same_address(self):
        directory = Path(self.tmp.name) / "layer-mods"
        write_mod(directory, "a_first", mod_name="first", patch_offset=0x100)
        write_mod(directory, "b_second", mod_name="second", patch_offset=0x100)
        mods = build_pbmod.load_extra_mods(b"source", {"PEBBLE_EXTRA_MODS": str(directory)},
                                           build="1602")
        self.assertEqual([m["name"] for m in mods], ["second"])
        self.assertEqual(len(mods[0]["patches"]), 1)


class ClaimMergeTests(unittest.TestCase):
    """A marker-table slot has exactly one owner, whatever the load order."""

    TABLE = 0x14262E818

    @staticmethod
    def _mod(name, *patches):
        return {"name": name, "patches": list(patches)}

    @staticmethod
    def _patch(va, value, claim=False):
        entry = {"name": f"p{value:x}", "va": va, "original": bytes(8),
                 "patch": struct.pack("<q", value)}
        if claim:
            entry["claim"] = True
        return entry

    def test_claim_wins_over_a_default_in_either_order(self):
        claimer = self._mod("claimer", self._patch(self.TABLE, 0x88, claim=True))
        default = self._mod("default", self._patch(self.TABLE, 0x80))
        for mods in ([claimer, default], [default, claimer]):
            merged = build_pbmod.merge_superseded_patches(mods)
            kept = [patch for mod in merged for patch in mod["patches"]]
            self.assertEqual([patch["patch"] for patch in kept],
                             [struct.pack("<q", 0x88)])

    def test_two_claims_for_one_address_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "claimed by"):
            build_pbmod.merge_superseded_patches(
                [self._mod("one", self._patch(self.TABLE, 0x88, claim=True)),
                 self._mod("two", self._patch(self.TABLE, 0x90, claim=True))])

    def test_unclaimed_duplicates_still_keep_the_later_patch(self):
        merged = build_pbmod.merge_superseded_patches(
            [self._mod("first", self._patch(self.TABLE, 0x80)),
             self._mod("second", self._patch(self.TABLE, 0x88))])
        self.assertEqual([m["name"] for m in merged], ["second"])


@unittest.skipUnless(HAVE, "installed 2026121602 build not available")
class AgainstInstalledBuild(unittest.TestCase):
    def setUp(self):
        self.source = INSTALLED.read_bytes()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        # Isolate from the real checkout: no sibling and no submodule roots.
        root = self.dir / "pebble-re"
        root.mkdir()
        patcher = mock.patch.object(build_pbmod, "repo_root", return_value=root)
        patcher.start()
        self.addCleanup(patcher.stop)
        before = set(sys.modules)

        def cleanup():
            for name in set(sys.modules) - before:
                sys.modules.pop(name, None)
        self.addCleanup(cleanup)

    def test_builtins_come_first_then_extras(self):
        write_package(self.dir / "mods", "extra_demo", "extra_demo",
                      patch_va=0x14262E818)
        env = {"PEBBLE_EXTRA_MODS": str(self.dir / "mods")}
        mods = build_pbmod.default_mods(self.source, environ=env)
        self.assertEqual(mods[0]["name"], "creative-unlocker")
        self.assertEqual(mods[-1]["name"], "extra_demo")
        self.assertEqual(len(mods), 14)

    def test_no_extra_mods_flag_skips_extras(self):
        write_package(self.dir / "mods", "extra_demo", "extra_demo",
                      patch_va=0x14262E818)
        env = {"PEBBLE_EXTRA_MODS": str(self.dir / "mods")}
        with mock.patch.dict(os.environ, env):
            with_extras = build_pbmod.default_mods(self.source)
            without = build_pbmod.default_mods(self.source, extra_mods=False)
        self.assertEqual(len(with_extras), 14)
        self.assertEqual(len(without), 13)
        self.assertEqual(sum(len(m["patches"]) for m in without), 75)

    def test_combined_plan_is_disjoint_and_verified(self):
        write_package(self.dir / "mods", "extra_demo", "extra_demo",
                      patch_va=0x14262E818)
        env = {"PEBBLE_EXTRA_MODS": str(self.dir / "mods")}
        mods = build_pbmod.default_mods(self.source, environ=env)
        _patched, report = pbmod.apply_mods(self.source, mods)
        self.assertEqual(len(report), sum(len(m["patches"]) for m in mods))

    def test_launcher_lists_origin(self):
        write_package(self.dir / "mods", "extra_demo", "extra_demo",
                      patch_va=0x14262E818)
        env = {"PEBBLE_EXTRA_MODS": str(self.dir / "mods")}
        with mock.patch.dict(os.environ, env), \
                mock.patch("sys.stdout") as stdout:
            self.assertEqual(launcher.main(["--game", str(INSTALLED), "--list"]), 0)
        printed = "".join(str(c.args[0]) for c in stdout.write.call_args_list)
        self.assertIn("[PEBBLE_EXTRA_MODS] extra_demo 1.0.0", printed)


if __name__ == "__main__":
    unittest.main()

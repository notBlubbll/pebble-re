"""Offline tests for extra-mod discovery from znw_pb-server / PEBBLE_EXTRA_MODS."""
import hashlib
import os
from pathlib import Path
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


def write_mod(directory, stem, mod_name=None, version="1.0.0", patch_va=None, patch_offset=None):
    """Write one tiny extra mod file and return its path."""
    _SERIAL[0] += 1
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{stem}_1602.py"
    if patch_va is None:
        offset = _SERIAL[0] if patch_offset is None else patch_offset
        body = f'[{{"name": {mod_name or stem!r}, "version": {version!r}, "target_build": 2026121602,\n' \
               f'  "target_sha256": "0" * 64, "description": "",\n' \
               f'  "patches": [{{"name": "p", "offset": {offset}, "original": b"\\x00", "patch": b"\\x01"}}]}}]'
    else:
        body = f'[{{"name": {mod_name or stem!r}, "version": {version!r}, "target_build": 2026121602,\n' \
               f'  "target_sha256": SOURCE_SHA256, "description": "",\n' \
               f'  "patches": [{{"name": "p", "va": {patch_va:#x}, "original": bytes(8), "patch": b"\\x90" * 8}}]}}]'
    text = ("import hashlib\n"
            f"SOURCE_SHA256 = {unlock_1207.SOURCE_SHA256!r}\n\n"
            "def mods(source):\n"
            "    return " + textwrap.indent(body, "    ").lstrip() + "\n")
    path.write_text(text, encoding="utf-8")
    return path


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "pebble-re"
        self.root.mkdir()
        self.patcher = mock.patch.object(build_pbmod, "repo_root", return_value=self.root)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self._drop_new_modules()

    def _drop_new_modules(self):
        before = set(sys.modules)

        def cleanup():
            for name in set(sys.modules) - before:
                sys.modules.pop(name, None)
        self.addCleanup(cleanup)

    def mods_dir(self, base, name="znw_pb-server"):
        return Path(base) / name / "clientside" / "mods"

    def test_env_directory_is_loaded_and_labelled(self):
        directory = Path(self.tmp.name) / "env-mods"
        write_mod(directory, "env_demo")
        mods = build_pbmod.load_extra_mods(b"source", {"PEBBLE_EXTRA_MODS": str(directory)})
        self.assertEqual([m["name"] for m in mods], ["env_demo"])
        self.assertEqual(mods[0]["origin"], "PEBBLE_EXTRA_MODS")
        self.assertEqual(mods[0]["module"], "env_demo_1602")

    def test_empty_env_disables_every_source(self):
        write_mod(self.mods_dir(self.root), "sub_demo")
        self.assertEqual(build_pbmod.load_extra_mods(b"source", {"PEBBLE_EXTRA_MODS": ""}), [])
        self.assertEqual(build_pbmod.extra_mod_sources({"PEBBLE_EXTRA_MODS": ""}), [])

    def test_missing_directory_is_ignored(self):
        self.assertEqual(build_pbmod.load_extra_mods(
            b"source", {"PEBBLE_EXTRA_MODS": str(Path(self.tmp.name) / "nope")}), [])

    def test_sibling_precedes_submodule_and_each_mod_loads_once(self):
        write_mod(self.mods_dir(self.root.parent), "shared")
        write_mod(self.mods_dir(self.root.parent), "sibling_only")
        write_mod(self.mods_dir(self.root), "shared")
        write_mod(self.mods_dir(self.root), "submodule_only")
        mods = build_pbmod.load_extra_mods(b"source", {})
        names = sorted(m["name"] for m in mods)
        self.assertEqual(names, ["shared", "sibling_only", "submodule_only"])
        shared = next(m for m in mods if m["name"] == "shared")
        self.assertEqual(shared["origin"], "znw_pb-server (sibling)")

    def test_env_precedes_sibling_and_submodule(self):
        env_dir = Path(self.tmp.name) / "env-mods"
        write_mod(env_dir, "shared")
        write_mod(self.mods_dir(self.root.parent), "shared")
        write_mod(self.mods_dir(self.root), "shared")
        mods = build_pbmod.load_extra_mods(b"source", {"PEBBLE_EXTRA_MODS": str(env_dir)})
        self.assertEqual(len(mods), 1)
        self.assertEqual(mods[0]["origin"], "PEBBLE_EXTRA_MODS")

    def test_empty_submodule_directory_is_absent_and_hinted(self):
        (self.root / "znw_pb-server" / "clientside" / "mods").mkdir(parents=True)
        self.assertEqual(build_pbmod.load_extra_mods(b"source", {}), [])
        hint = build_pbmod.submodule_hint({})
        self.assertIn("git submodule update --init znw_pb-server", hint)
        self.assertIsNone(build_pbmod.submodule_hint({"PEBBLE_EXTRA_MODS": ""}))

    def test_no_hint_when_submodule_checkout_is_absent(self):
        self.assertIsNone(build_pbmod.submodule_hint({}))

    def test_file_without_contract_entry_point_is_rejected(self):
        directory = Path(self.tmp.name) / "bad-mods"
        directory.mkdir()
        (directory / "broken_1602.py").write_text("VALUE = 1\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "must define mods"):
            build_pbmod.load_extra_mods(b"source", {"PEBBLE_EXTRA_MODS": str(directory)})

    def test_later_patch_supersedes_the_same_address(self):
        directory = Path(self.tmp.name) / "layer-mods"
        write_mod(directory, "a_first", mod_name="first", patch_offset=0x100)
        write_mod(directory, "b_second", mod_name="second", patch_offset=0x100)
        mods = build_pbmod.load_extra_mods(b"source", {"PEBBLE_EXTRA_MODS": str(directory)})
        self.assertEqual([m["name"] for m in mods], ["second"])
        self.assertEqual(len(mods[0]["patches"]), 1)


@unittest.skipUnless(HAVE, "installed 2026121602 build not available")
class AgainstInstalledBuild(unittest.TestCase):
    def setUp(self):
        self.source = INSTALLED.read_bytes()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        before = set(sys.modules)

        def cleanup():
            for name in set(sys.modules) - before:
                sys.modules.pop(name, None)
        self.addCleanup(cleanup)

    def test_builtins_come_first_then_extras(self):
        directory = self.dir / "mods"
        write_mod(directory, "extra_demo", patch_va=0x14262E818)
        env = {"PEBBLE_EXTRA_MODS": str(directory)}
        mods = build_pbmod.default_mods(self.source, environ=env)
        self.assertEqual(mods[0]["name"], "creative-unlocker")
        self.assertEqual(mods[-1]["name"], "extra_demo")
        self.assertEqual(len(mods), 12)

    def test_no_extra_mods_flag_skips_extras(self):
        directory = self.dir / "mods"
        write_mod(directory, "extra_demo", patch_va=0x14262E818)
        env = {"PEBBLE_EXTRA_MODS": str(directory)}
        with mock.patch.dict(os.environ, env):
            with_extras = build_pbmod.default_mods(self.source)
            without = build_pbmod.default_mods(self.source, extra_mods=False)
        self.assertEqual(len(with_extras), 12)
        self.assertEqual(len(without), 11)
        self.assertEqual(sum(len(m["patches"]) for m in without), 68)

    def test_combined_plan_is_disjoint_and_verified(self):
        directory = self.dir / "mods"
        write_mod(directory, "extra_demo", patch_va=0x14262E818)
        env = {"PEBBLE_EXTRA_MODS": str(directory)}
        mods = build_pbmod.default_mods(self.source, environ=env)
        _patched, report = pbmod.apply_mods(self.source, mods)
        self.assertEqual(len(report), sum(len(m["patches"]) for m in mods))

    def test_launcher_lists_origin(self):
        directory = self.dir / "mods"
        write_mod(directory, "extra_demo", patch_va=0x14262E818)
        env = {"PEBBLE_EXTRA_MODS": str(directory)}
        with mock.patch.dict(os.environ, env), \
                mock.patch("sys.stdout") as stdout:
            self.assertEqual(launcher.main(["--game", str(INSTALLED), "--list"]), 0)
        printed = "".join(str(c.args[0]) for c in stdout.write.call_args_list)
        self.assertIn("[PEBBLE_EXTRA_MODS] extra_demo 1.0.0", printed)


if __name__ == "__main__":
    unittest.main()

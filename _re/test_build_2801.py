"""Build-2801 acceptance for the launcher: registry, cave map and dry run.

Build 2026122801 (`docs/builds/2801/`) is the first build whose port was
driven by a drift report against 2301 (`drift.md`) and by the cave-map column
of ``caves.py``.  These tests pin what "ported" means for the launcher:

* the registry entry and the local working copy agree (size and SHA-256);
* every cave family of the 2801 column was read zero from a live client
  (``caves.RUNTIME_VERIFIED["2801"]``);
* the merged plan verifies against the real exe: every byte patch's original
  matches and every native hook site matches, in the three launch modes.

They need the 2801 exe on this machine (the working copy under TEMP or the
updater copy); without it they skip.  They never launch a game.
"""
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

from mods.clientside.src import builds
from mods.clientside.src import caves

ROOT = Path(__file__).resolve().parents[1]
BUILD = "2801"


def _exe():
    return builds.by_id(BUILD).find_exe()


def _extra_mods():
    """The extra-mod root: the live znw checkout first, the submodule copy second.

    The submodule ``mods/znw`` only moves when pebble-re bumps its gitlink,
    so during a port the live checkout holds the newer tables.
    """
    live = ROOT.parent / "znw_pb-server" / "mods"
    if live.is_dir():
        return live
    submodule = ROOT / "mods" / "znw" / "mods"
    if submodule.is_dir():
        return submodule
    return None


def _dry_run(extra_args=(), env=None):
    exe = _exe()
    if exe is None:
        raise unittest.SkipTest("the 2801 exe is not on this machine")
    environment = dict(os.environ, **(env or {}))
    extra = _extra_mods()
    if extra is not None:
        environment.setdefault("PEBBLE_EXTRA_MODS", str(extra))
    command = [sys.executable, "-m", "mods.clientside.src.launcher", "--dry-run",
               "--game", str(exe), *extra_args]
    result = subprocess.run(command, cwd=str(ROOT), env=environment,
                            capture_output=True, text=True, timeout=600)
    return result


def _summary(stdout, label):
    """``(patches, mods, skipped)`` of the launcher's ``Verified ...`` line."""
    match = re.search(rf"{re.escape(label)}\s+(\d+) patches from (\d+) mod\(s\)"
                      rf"(?:, skipped (\d+))?", stdout)
    return None if match is None else tuple(int(group or 0) for group in match.groups())


class Build2801RegistryTests(unittest.TestCase):
    def test_the_registry_entry(self):
        build = builds.by_id(BUILD)
        self.assertEqual(build.number, 2026122801)
        self.assertEqual(build.size, 64183808)
        self.assertEqual(build.sha256,
                         "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2")

    def test_the_local_copy_matches_the_registry(self):
        exe = _exe()
        if exe is None:
            self.skipTest("the 2801 exe is not on this machine")
        self.assertEqual(exe.stat().st_size, builds.by_id(BUILD).size)
        import hashlib
        digest = hashlib.sha256(exe.read_bytes()).hexdigest()
        self.assertEqual(digest, builds.by_id(BUILD).sha256)

    def test_the_default_build_is_2301_until_the_ladder_passes(self):
        # docs/builds/2801/verification.md records when this changes.
        self.assertIn(builds.DEFAULT_ID, ("2301", BUILD))

    def test_2301_stays_registered_beside_2801(self):
        self.assertEqual(builds.by_id("2301").number, 2026122301)


class Build2801CaveTests(unittest.TestCase):
    def test_every_family_is_runtime_verified(self):
        families = caves.for_build(BUILD)
        self.assertEqual(len(families), 23)
        missing = sorted(name for name in families
                         if not caves.runtime_verified(BUILD, name))
        self.assertEqual(missing, [], "not read zero from a live client")

    def test_families_do_not_overlap(self):
        families = sorted(caves.for_build(BUILD).values(), key=lambda cave: cave.va)
        for left, right in zip(families, families[1:]):
            self.assertLessEqual(left.va + left.size, right.va,
                                  f"{left.name} overlaps {right.name}")

    def test_the_audit_status_names_no_proposed_family(self):
        verified, proposed = caves.audit_status(BUILD)
        self.assertFalse(proposed, proposed)


class Build2801PlanTests(unittest.TestCase):
    def test_all_native_hooks_verify(self):
        result = _dry_run(["--native-mods", "all"])
        self.assertEqual(result.returncode, 0, result.stderr[-3000:])
        self.assertIn("caves 2801: 23 runtime-verified, 0 proposed", result.stdout)
        patches = _summary(result.stdout, "Verified")
        self.assertIsNotNone(patches, result.stdout[-2000:])
        # v-trigger has no 2801 table, exactly as on 2301.
        self.assertEqual(patches[2], 1)
        self.assertIn("skipped v-trigger: no table for build 2801", result.stdout)
        self.assertIn("extra mod hub_layout_1602 ", result.stdout)
        self.assertIn("extra mod dimension_hallway_1602 ", result.stdout)
        self.assertIn("extra mod hub_signs_1602 ", result.stdout)
        hooks = re.search(r"native: (\d+) hooks from (\d+) mods", result.stdout)
        self.assertIsNotNone(hooks, result.stdout[-2000:])
        # 59 since hub_backdrop.hall_plan_data (58 before: 57 before
        # lookup_guard.null_identity; 56 with the two hub_backdrop.hall_plan
        # hooks, 54 since the hub_preview port, 49 before it): the test pins
        # the roster the docs record, so bump it with the port that adds a hook.
        self.assertEqual(int(hooks.group(1)), 59)

    def test_the_default_launch_verifies(self):
        result = _dry_run()
        self.assertEqual(result.returncode, 0, result.stderr[-3000:])
        self.assertIsNotNone(_summary(result.stdout, "Verified"), result.stdout[-2000:])

    def test_the_python_stubs_verify_without_native_hooks(self):
        result = _dry_run(["--no-native"])
        self.assertEqual(result.returncode, 0, result.stderr[-3000:])
        self.assertIsNotNone(_summary(result.stdout, "Verified"), result.stdout[-2000:])


if __name__ == "__main__":
    unittest.main()

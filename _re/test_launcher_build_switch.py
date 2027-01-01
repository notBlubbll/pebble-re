"""Offline tests for the launcher's build switch (2801 is the default); no game starts.

The executables are only read (never launched): the dry run verifies the
per-build mod tables, and the launch test replaces `memory_patch.launch_patched`
with a fake so only the environment the launcher would pass is inspected.
"""
import contextlib
import io
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock

from mods.clientside.src import builds, launcher


def _build_exe(build_id):
    try:
        path = builds.by_id(build_id).find_exe()
        # Older builds can all resolve to the installed launcher. Only run
        # an executable-specific check when the file is actually that build.
        if path and path.is_file() and builds.identify(path.read_bytes()).id == build_id:
            return path
        return None
    except builds.UnknownBuild:
        return None


EXE_2001 = _build_exe("2001")
HAVE_2001 = EXE_2001 is not None and EXE_2001.is_file()
HAVE_1602 = _build_exe("1602") is not None and _build_exe("1602").is_file()
EXE_2103 = _build_exe("2103")
HAVE_2103 = EXE_2103 is not None and EXE_2103.is_file()
EXE_2301 = _build_exe("2301")
HAVE_2301 = EXE_2301 is not None and EXE_2301.is_file()
HAVE_DEFAULT = _build_exe(builds.DEFAULT_ID) is not None

#: The built-in roster.
ROSTER = ("creative-unlocker", "test-realm", "v-trigger", "tp-command", "god-mode",
          "slash-prefix", "pose-motion", "tpa-unlocker", "chat-channels",
          "styled-chat-format", "summon-1602", "back-command", "no-splash")


class DryRunTests(unittest.TestCase):
    @unittest.skipUnless(HAVE_2001, "2001 executable not installed")
    def test_dry_run_targets_2001_and_skips_mods_without_a_table(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            code = launcher.main(["--dry-run", "--build", "2001", "--game", str(EXE_2001),
                                  "--no-extra-mods"])
        self.assertEqual(code, 0)
        text = stream.getvalue()
        self.assertIn("Build 2001 (2026122001)", text)
        self.assertIn("skipped v-trigger: no table for build 2001", text)
        self.assertIn("Verified 94 patches from 12 mod(s), skipped 1", text)
        self.assertIn("caves 2001: 23 runtime-verified, 0 proposed", text)

    @unittest.skipUnless(HAVE_DEFAULT, "default executable not installed")
    def test_dry_run_without_a_build_targets_the_default_build(self):
        """A plain launch targets the default build (2801 since 2026-12-31)."""
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            code = launcher.main(["--dry-run", "--no-extra-mods"])
        self.assertEqual(code, 0)
        text = stream.getvalue()
        default = builds.by_id(builds.DEFAULT_ID)
        self.assertIn(f"Build {default.id} ({default.number})", text)
        self.assertIn(f"caves {default.id}: 23 runtime-verified, 0 proposed", text)

    @unittest.skipUnless(HAVE_2103, "2103 executable not installed")
    def test_dry_run_targets_2103_and_skips_mods_without_a_table(self):
        """2103 is in porting: the dry run reports the identity and never aborts.

        Mods gain 2103 tables over time, so the exact split is not pinned: every
        roster mod is either built or skipped once, and a mod with no table is
        skipped with its name - never built from another build's constants.
        """
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            code = launcher.main(["--dry-run", "--build", "2103", "--game", str(EXE_2103),
                                  "--no-extra-mods"])
        self.assertEqual(code, 0)
        text = stream.getvalue()
        self.assertIn("Build 2103 (2026122103)", text)
        self.assertNotIn("Traceback", text)
        skipped = set(re.findall(r"skipped (\S+): no table for build 2103", text))
        self.assertLessEqual(skipped, set(ROSTER))
        summary = re.search(r"Verified (\d+) patches from (\d+) mod\(s\)"
                            r"(?:, skipped (\d+))?", text)
        self.assertIsNotNone(summary, text)
        built, n_skipped = int(summary.group(2)), int(summary.group(3) or 0)
        self.assertEqual(built + n_skipped, len(ROSTER))
        self.assertEqual(n_skipped, len(skipped))
        if built == 0:
            self.assertIn(f"Verified 0 patches from 0 mod(s), skipped {len(ROSTER)}",
                          text)
        self.assertIn("caves 2103:", text)

    @unittest.skipUnless(HAVE_1602, "1602 executable not installed")
    def test_an_explicit_1602_game_is_still_identified(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            code = launcher.main(["--dry-run", "--game", str(_build_exe("1602")),
                                  "--no-extra-mods"])
        self.assertEqual(code, 0)
        self.assertIn("Build 1602 (2026121602)", stream.getvalue())


class PresetSafetyTests(unittest.TestCase):
    def test_local_preset_refuses_a_non_default_build_without_saves(self):
        for build in builds.ids():
            if build == builds.DEFAULT_ID:
                continue
            with self.subTest(build=build), self.assertRaises(SystemExit):
                launcher.main(["--dry-run", "--local", "--build", build, "--no-extra-mods"])

    @unittest.skipUnless(HAVE_DEFAULT, "default executable not installed")
    def test_local_preset_allows_the_default_build_and_its_saves_root(self):
        # The user's own game: --local with no --saves is the normal launch.
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            code = launcher.main(["--dry-run", "--local", "--no-extra-mods"])
        self.assertEqual(code, 0)
        default = builds.by_id(builds.DEFAULT_ID)
        self.assertIn(f"Build {default.id} ({default.number})", stream.getvalue())


class LaunchEnvironmentTests(unittest.TestCase):
    class FakeGame:
        pid = 4242

        def wait(self):
            return 0

    def launch_env(self, extra, exe=None):
        exe = exe or EXE_2001
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(launcher.pbmod, "apply_mods",
                                  side_effect=lambda source, mods, allow_mapped=False: (source, [])), \
                mock.patch.object(launcher.memory_patch, "launch_patched",
                                  return_value=self.FakeGame()) as launch:
            code = launcher.main(
                ["--launch", "--game", str(exe), "--assets",
                 str(exe.parent / "assets"), "--saves", tmp,
                 "--no-extra-mods", *extra])
            self.assertEqual(code, 0)
        return launch.call_args.args[2]

    @unittest.skipUnless(HAVE_2001, "2001 executable not installed")
    def test_2001_launch_turns_off_vendor_diagnostics(self):
        env = self.launch_env(["--build", "2001"])
        self.assertEqual(env["PEBBLE_NO_DIAGNOSTICS"], "1")
        self.assertNotIn("PEBBLE_RESET_GPU", env)

    @unittest.skipUnless(HAVE_2001, "2001 executable not installed")
    def test_reset_gpu_is_opt_in(self):
        env = self.launch_env(["--build", "2001", "--reset-gpu"])
        self.assertEqual(env["PEBBLE_RESET_GPU"], "1")

    @unittest.skipUnless(HAVE_2001, "2001 executable not installed")
    def test_the_build_is_identified_from_the_exe_hash(self):
        env = self.launch_env(["--reset-gpu"])  # no --build: identify by SHA-256
        self.assertEqual(env["PEBBLE_NO_DIAGNOSTICS"], "1")
        self.assertEqual(env["PEBBLE_RESET_GPU"], "1")

    @unittest.skipUnless(HAVE_2103, "2103 executable not installed")
    def test_2103_local_catches_diagnostics_instead_of_disabling_them(self):
        # --local points PEBBLE_WEB_URL at our own listener, so the records are
        # caught there; an inherited opt-out is dropped.
        with mock.patch.dict("os.environ", {"PEBBLE_NO_DIAGNOSTICS": "1"}):
            env = self.launch_env(["--local", "--build", "2103"], exe=EXE_2103)
        self.assertNotIn("PEBBLE_NO_DIAGNOSTICS", env)
        self.assertEqual(env["PEBBLE_WEB_URL"], "http://127.0.0.1:28081")
        self.assertEqual(env["PEBBLE_SERVER"], "127.0.0.1:28444")

    @unittest.skipUnless(HAVE_2103, "2103 executable not installed")
    def test_no_telemetry_opt_out(self):
        env = self.launch_env(["--local", "--build", "2103", "--no-telemetry"], exe=EXE_2103)
        self.assertEqual(env["PEBBLE_NO_DIAGNOSTICS"], "1")


if __name__ == "__main__":
    unittest.main()

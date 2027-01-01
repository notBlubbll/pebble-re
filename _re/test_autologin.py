"""Offline tests for the menu automation; no window is touched."""
import unittest
import json
from pathlib import Path
import tempfile
from unittest.mock import MagicMock, patch
import time

from mods.clientside.src import autologin, launcher


class WindowChoice(unittest.TestCase):
    def test_no_match_is_an_error(self):
        with self.assertRaises(SystemExit):
            autologin.choose([])

    def test_single_match_wins(self):
        self.assertEqual(autologin.choose([(0x1234, "Pebble", 11)]), (0x1234, "Pebble", 11))

    def test_several_matches_need_a_decision(self):
        matches = [(0x1, "Pebble", 11), (0x2, "Pebble (2)", 22)]
        with self.assertRaises(SystemExit) as caught:
            autologin.choose(matches)
        self.assertIn("--hwnd", str(caught.exception))
        self.assertEqual(autologin.choose(matches, first=True), (0x1, "Pebble", 11))
        self.assertEqual(autologin.choose(matches, hwnd=0x2), (0x2, "Pebble (2)", 22))
        with self.assertRaises(SystemExit):
            autologin.choose(matches, hwnd=0x3)


class ArgumentHandling(unittest.TestCase):
    def test_negative_presses_are_rejected(self):
        with self.assertRaises(SystemExit):
            autologin.main(["--presses", "-1"])

    def test_dry_run_reports_and_presses_nothing(self):
        with patch.object(autologin, "find_windows", return_value=[(0x1, "Pebble", 11)]), \
             patch.object(autologin, "press", side_effect=AssertionError("pressed")) as press:
            self.assertEqual(autologin.main(["--dry-run"]), 0)
            press.assert_not_called()

    def test_presses_are_sent_the_requested_number_of_times(self):
        with patch.object(autologin, "find_windows", return_value=[(0x1, "Pebble", 11)]), \
             patch.object(autologin, "press") as press, patch.object(autologin.time, "sleep"):
            self.assertEqual(autologin.main(["--presses", "3"]), 0)
            self.assertEqual(press.call_count, 3)
            press.assert_called_with(0x1)

    def test_missing_launch_target_is_refused(self):
        with self.assertRaises(SystemExit):
            autologin.main(["--launch", "Z:\\does\\not\\exist.exe"])

    def test_title_match_is_case_insensitive(self):
        with patch.object(autologin, "find_windows", return_value=[(0x1, "PEBBLE 0.1.0", 11)]) as find, \
             patch.object(autologin, "press"):
            autologin.main(["--title", "pebble", "--presses", "0"])
            find.assert_called_with("pebble")


class LocalResume(unittest.TestCase):
    def test_only_matching_local_session(self):
        with tempfile.TemporaryDirectory() as root:
            saves = Path(root)
            path = saves / "multiplayer" / autologin.LOCAL_ACCOUNT
            path.parent.mkdir()
            for value in (None, "bad", '{"name":"test"}', '{"name":"other","token":"fake"}'):
                if value is not None:
                    path.write_text(value)
                with self.assertRaises(ValueError):
                    autologin.require_local_account(saves, "test")
            data = json.dumps({"name": "test", "token": "fake"})
            path.write_text(data)
            self.assertEqual(autologin.require_local_account(saves), "test")
            self.assertEqual(autologin.require_local_account(saves, "test"), "test")
            self.assertEqual(path.read_text(), data)

    def test_local_native_hooks_without_ui(self):
        with patch.object(autologin, "require_local_account", return_value="test"), \
             patch.object(launcher, "load_mods", return_value=[]), \
             patch.object(launcher.native_mods, "select", return_value=[]) as select, \
             patch.object(launcher.memory_patch, "launch_patched") as launch, \
             patch("threading.Thread") as thread, tempfile.TemporaryDirectory() as saves:
            launch.return_value.wait.return_value = 0
            launcher.main(["--local", "--launch", "--login-as", "test", "--saves", saves])
            self.assertTrue({"session_resume.title", "session_resume.server",
                             "session_resume.play"}.issubset(select.call_args.args[0]))
            self.assertEqual(launch.call_args.args[2]["PEBBLE_RESUME_NAME"], "test")
            thread.assert_not_called()

    def test_no_remote_or_alternative_login(self):
        for flags in (["--server", "example.org:28444"], ["--web-url", "https://example.org"],
                      ["--browser-login"], ["--no-native"], ["--copy"]):
            with self.subTest(flags=flags), self.assertRaises(SystemExit):
                launcher.main(["--local", "--launch", "--login-as", "test", *flags])

class LauncherWiring(unittest.TestCase):
    def test_autologin_flags_exist(self):
        import inspect
        source = inspect.getsource(launcher.main)
        self.assertIn("--autologin", source)
        self.assertIn("autologin.main", source)

    def test_autologin_is_not_started_without_the_flag(self):
        import pathlib
        fake = MagicMock(pid=4321)
        fake.wait.return_value = 0
        with patch.object(launcher, "build", return_value=(pathlib.Path("x.exe"), [], True)), \
             patch.object(launcher.subprocess, "Popen", return_value=fake) as popen, \
             patch.object(launcher, "discover", return_value=[]), \
             patch.object(launcher.pbmod, "load", return_value={"name": "m", "version": "1",
                                                                "target_sha256": "0" * 64,
                                                                "patches": []}), \
             patch("mods.clientside.src.autologin.main") as auto:
            self.assertEqual(launcher.main(["--mod", "m.pbmod", "--launch", "--copy"]), 0)
            popen.assert_called_once()
            auto.assert_not_called()
            fake.wait.assert_called_once()

    def test_autologin_targets_the_started_pid(self):
        import pathlib
        fake = MagicMock(pid=4321)
        fake.wait.return_value = 0
        with patch.object(launcher, "build", return_value=(pathlib.Path("x.exe"), [], True)), \
             patch.object(launcher.subprocess, "Popen", return_value=fake), \
             patch.object(launcher, "discover", return_value=[]), \
             patch.object(launcher.pbmod, "load", return_value={"name": "m", "version": "1",
                                                                "target_sha256": "0" * 64,
                                                                "patches": []}), \
             patch("mods.clientside.src.autologin.main") as auto:
            launcher.main(["--mod", "m.pbmod", "--launch", "--copy", "--autologin",
                           "--build", "2103"])
            for _ in range(100):
                if auto.called:
                    break
                time.sleep(0.01)
            auto.assert_called_once()
            argv = auto.call_args.kwargs["argv"]
            self.assertIn(str(fake.pid), argv)
            self.assertIn("--pid", argv)

    def test_pid_narrowing_beats_two_identical_titles(self):
        matches = [(0x10, "Pebble", 111), (0x20, "Pebble", 222)]
        self.assertEqual(autologin.choose(matches, title="Pebble", pid=222)[0], 0x20)
        with self.assertRaises(SystemExit):
            autologin.choose(matches, title="Pebble")
        with self.assertRaises(SystemExit):
            autologin.choose(matches, pid=333)


if __name__ == "__main__":
    unittest.main()

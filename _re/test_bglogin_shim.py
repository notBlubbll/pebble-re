"""Offline tests for the bglogin shim: discovery, staleness and argv; no game."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from mods.clientside.src import bglogin


def make_crate(root):
    crate = Path(root) / "bglogin" / "native"
    (crate / "src").mkdir(parents=True)
    (crate / "Cargo.toml").write_text("[package]\nname = \"bglogin\"\n", encoding="utf-8")
    (crate / "src" / "main.rs").write_text("fn main() {}\n", encoding="utf-8")
    return crate


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.first = self.root / "first"
        self.second = self.root / "second"
        self.repo = self.root / "pebble-re"
        self.repo.mkdir()

    def test_extra_env_roots_are_tried_in_order(self):
        make_crate(self.first)
        make_crate(self.second)
        env = {bglogin.ENV: os.pathsep.join([str(self.first), str(self.second)])}
        self.assertEqual(bglogin.find_crate(env, self.repo), self.first / "bglogin" / "native")

    def test_first_root_without_the_crate_falls_through(self):
        make_crate(self.second)
        env = {bglogin.ENV: os.pathsep.join([str(self.first), str(self.second)])}
        self.assertEqual(bglogin.find_crate(env, self.repo), self.second / "bglogin" / "native")

    def test_an_empty_env_disables_extra_roots(self):
        make_crate(self.first)
        env = {bglogin.ENV: ""}
        self.assertIsNone(bglogin.find_crate(env, self.repo))

    def test_the_submodule_root_is_checked_by_default(self):
        sub = self.repo / "mods" / "znw" / "mods"
        make_crate(sub)
        self.assertEqual(bglogin.find_crate({}, self.repo), sub / "bglogin" / "native")

    def test_an_empty_env_disables_the_submodule_too(self):
        make_crate(self.repo / "mods" / "znw" / "mods")
        self.assertIsNone(bglogin.find_crate({bglogin.ENV: ""}, self.repo))

    def test_the_sibling_checkout_is_the_default_root(self):
        sibling = self.repo.parent / "znw_pb-server" / "mods"
        make_crate(sibling)
        self.assertEqual(bglogin.find_crate({}, self.repo), sibling / "bglogin" / "native")

    def test_missing_crate_is_none(self):
        self.assertIsNone(bglogin.find_crate({bglogin.ENV: ""}, self.repo))

    def test_ensure_without_a_crate_raises(self):
        with self.assertRaises(RuntimeError) as caught:
            bglogin.ensure_bglogin({bglogin.ENV: ""}, self.repo)
        self.assertIn("bglogin source not found", str(caught.exception))


class StalenessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.crate = make_crate(Path(self.tmp.name))
        self.binary = bglogin.binary_path(self.crate)
        self.stamp = self.crate / bglogin.STAMP_REL

    def build_stamp(self):
        self.binary.parent.mkdir(parents=True, exist_ok=True)
        self.binary.write_bytes(b"fake exe")
        self.stamp.write_text(bglogin.source_hash(self.crate), encoding="utf-8")

    def test_a_missing_binary_needs_a_build(self):
        self.assertTrue(bglogin.needs_build(self.crate))

    def test_a_current_stamp_is_up_to_date(self):
        self.build_stamp()
        self.assertFalse(bglogin.needs_build(self.crate))

    def test_a_source_change_invalidates_the_stamp(self):
        self.build_stamp()
        (self.crate / "src" / "main.rs").write_text("fn main() { println!(\"x\"); }\n", encoding="utf-8")
        self.assertTrue(bglogin.needs_build(self.crate))

    def test_a_new_source_file_invalidates_the_stamp(self):
        self.build_stamp()
        (self.crate / "src" / "extra.rs").write_text("pub fn extra() {}\n", encoding="utf-8")
        self.assertTrue(bglogin.needs_build(self.crate))

    def test_a_stamp_without_a_binary_is_stale(self):
        self.stamp.parent.mkdir(parents=True, exist_ok=True)
        self.stamp.write_text(bglogin.source_hash(self.crate), encoding="utf-8")
        self.assertTrue(bglogin.needs_build(self.crate))

    def test_a_foreign_stamp_is_stale(self):
        self.build_stamp()
        self.stamp.write_text("0" * 64, encoding="utf-8")
        self.assertTrue(bglogin.needs_build(self.crate))


class JoinArgvTests(unittest.TestCase):
    def test_defaults(self):
        argv = bglogin.join_argv([], "C:/saves", "znwtest1")
        pairs = list(zip(argv, argv[1:]))
        self.assertEqual(argv[0], "join")
        self.assertIn("--json", argv)
        self.assertIn(("--saves", "C:/saves"), pairs)
        self.assertIn(("--user", "znwtest1"), pairs)
        self.assertIn(("--password", "x"), pairs)
        self.assertIn(("--python", sys.executable), pairs)
        self.assertIn(("--cwd", str(bglogin.REPO_ROOT)), pairs)
        # join_world parks only when asked; the CLI default is explicit.
        self.assertIn("--no-park", argv)
        self.assertNotIn("--park", argv)

    def test_every_option_is_translated(self):
        argv = bglogin.join_argv(
            ["--local", "--native-mods", "all"], "C:/saves", "znwtest1", password="pw",
            commands=[".home", ".hub"], game_pid=99, hwnd=0x10, first_frame_timeout=60,
            login_timeout=10, world_delay=2, cwd="C:/repo", env={"A": "B"}, park=True,
            visible=True, visible_wait=30, resume=True, shots="C:/shots", python="py.exe")
        pairs = list(zip(argv, argv[1:]))
        self.assertIn("--park", argv)
        self.assertNotIn("--no-park", argv)
        self.assertIn("--visible", argv)
        self.assertIn("--resume", argv)
        self.assertIn(("--visible-wait", "30.0"), pairs)
        self.assertIn(("--hwnd", "16"), pairs)
        self.assertIn(("--game-pid", "99"), pairs)
        self.assertIn(("--shots", "C:/shots"), pairs)
        self.assertIn(("--cwd", "C:/repo"), pairs)
        self.assertIn(("--python", "py.exe"), pairs)
        self.assertIn(("--wait", "60.0"), pairs)
        self.assertIn(("--login-timeout", "10.0"), pairs)
        self.assertIn(("--world-delay", "2.0"), pairs)
        self.assertEqual([value for flag, value in pairs if flag == "--launcher-arg"],
                         ["--local", "--native-mods", "all"])
        self.assertEqual([value for flag, value in pairs if flag == "--command"],
                         [".home", ".hub"])
        self.assertIn(("--env", "A=B"), pairs)

    def test_event_lines_parse(self):
        events = bglogin._parse_events(
            '{"event": "log", "message": "hi"}\n\nnot json\n{"hwnd": 1, "pid": 2, "launcher_pid": 3}\n')
        self.assertEqual(events[0], {"event": "log", "message": "hi"})
        self.assertEqual(events[1], {"event": "text", "text": "not json"})
        self.assertEqual(events[2]["launcher_pid"], 3)

    def test_build_is_passed_only_when_asked(self):
        argv = bglogin.join_argv([], "C:/saves", "znwtest1")
        self.assertNotIn("--build", argv)
        argv = bglogin.join_argv([], "C:/saves", "znwtest1", build="2001")
        pairs = list(zip(argv, argv[1:]))
        self.assertIn(("--build", "2001"), pairs)

    def test_run_command_passes_the_build_to_the_chat_key(self):
        calls = []

        def fake_events(argv, environ=None):
            calls.append(argv)
            return [{"event": "command"}]

        with mock.patch.object(bglogin, "_events", side_effect=fake_events):
            bglogin.run_command(0x10, ".hub", build="2001")
            bglogin.run_command(0x10, ".hub")
        self.assertIn("--build", calls[0])
        self.assertEqual(calls[0][calls[0].index("--build") + 1], "2001")
        self.assertNotIn("--build", calls[1])


class ApiTests(unittest.TestCase):
    def test_account_file_without_an_account(self):
        with mock.patch.object(bglogin, "_events",
                               return_value=[{"event": "account", "account": None, "file": None}]):
            self.assertIsNone(bglogin.account_file("C:/saves"))

    def test_account_file_returns_a_path(self):
        with mock.patch.object(bglogin, "_events",
                               return_value=[{"event": "account", "account": "x",
                                              "file": "C:/saves/multiplayer/account-1.json"}]):
            self.assertEqual(bglogin.account_file("C:/saves"),
                             Path("C:/saves/multiplayer/account-1.json"))

    def test_session_close_passes_both_pids(self):
        calls = []

        def fake_events(argv, environ=None):
            calls.append(argv)
            return [{"event": "closed"}]

        with mock.patch.object(bglogin, "_events", side_effect=fake_events):
            bglogin.Session(1, 2, 3, "C:/saves", "u").close()
        self.assertEqual(calls, [["close", "--json", "--pid", "2", "--launcher-pid", "3"]])

    def test_session_alive_reads_the_status(self):
        with mock.patch.object(bglogin, "_events",
                               return_value=[{"event": "status", "alive": True}]):
            self.assertTrue(bglogin.Session(1, 2, 3, "C:/saves", "u").alive())
        with mock.patch.object(bglogin, "_events",
                               return_value=[{"event": "status", "alive": False}]):
            self.assertFalse(bglogin.Session(1, 2, 3, "C:/saves", "u").alive())
        self.assertFalse(bglogin.Session(1, 0, 0, "C:/saves", "u").alive())


class JoinWorldTests(unittest.TestCase):
    def test_join_reads_a_file_not_a_pipe(self):
        """The game inherits the tool's stdout: a pipe would never reach EOF."""
        with tempfile.TemporaryDirectory() as tmp:
            saves = Path(tmp) / "saves"
            saves.mkdir()
            captured = {}

            class FakeProc:
                def __init__(self, stdout):
                    self.stdout = stdout

                def wait(self, timeout=None):
                    self.stdout.write(
                        '{"event": "client", "hwnd": 16, "pid": 7}\n'
                        '{"hwnd": 16, "pid": 7, "launcher_pid": 8}\n')
                    self.stdout.flush()
                    return 0

            def fake_popen(argv, stdout, stderr):
                captured["argv"] = argv
                captured["stdout"] = stdout
                return FakeProc(stdout)

            with mock.patch.object(bglogin, "ensure_bglogin",
                                   return_value=Path("C:/fake/bglogin.exe")), \
                    mock.patch.object(bglogin.subprocess, "Popen", side_effect=fake_popen):
                session = bglogin.join_world([], saves, "u", log=lambda message: None)

            self.assertNotEqual(captured["stdout"], subprocess.PIPE)
            self.assertTrue(hasattr(captured["stdout"], "name"))
            self.assertEqual(session.hwnd, 16)
            self.assertEqual(session.game_pid, 7)
            self.assertEqual(session.launcher_pid, 8)
            self.assertTrue((saves / "bglogin-events.jsonl").is_file())


if __name__ == "__main__":
    unittest.main()

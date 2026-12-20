"""Home join timing regressions.

A Home with ~1000 edited cells is the size of the live one. Joining it used to
pay a state-file read per catalog entry (the realm entry was rebuilt with
REALMS.setdefault(key, new_realm(r)) on every access) and replay the whole join
payload for the duplicate join the 1602 client sends right after a transition.
Runs the real server process against disposable fixtures, never live saves.
"""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

from _re.test_server_protocol import Wire, synthetic_server_environment

ROOT = Path(__file__).resolve().parent
PLAYER = "00000000000000000000000000000002"
HOME = {"kind": "home", "owner": PLAYER}
HALL = {"kind": "hall"}


class HomeJoinTiming(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture_env = synthetic_server_environment(self.tmp.name)
        reference = Path(self.tmp.name) / "reference.jsonl"
        reference.write_text("", encoding="utf-8")
        self.reference = reference
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.extra_env = {}
        self.start_server()

    def start_server(self):
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name, PEBBLE_REFERENCE_CAPTURE=str(self.reference),
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="1",
                   PEBBLE_ACCOUNT_DB="", PEBBLE_ADMIN_USERS="Test", PEBBLE_UNTAGGED_CHAT="",
                   PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
                   PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
        env.update(self.fixture_env)
        env.update(self.extra_env)
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(100):
            try:
                self.wire = Wire(self.port)
                break
            except OSError:
                if self.proc.poll() is not None:
                    self.fail(self.proc.stderr.read().decode())
                time.sleep(.05)
        else:
            self.fail("server did not start")
        self.wire.send({"type": "hello", "version": 4, "name": "Test"})
        self.wire.until("welcome")

    def stop_server(self):
        self.wire.close()
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()

    def tearDown(self):
        self.stop_server()
        self.tmp.cleanup()

    def join(self, realm):
        self.wire.send({"type": "join", "realm": realm})
        return self.wire.until("joined")

    def flush(self):
        """Collect every frame up to a pong (the server handles messages in order)."""
        self.wire.send({"type": "ping", "nonce": 12345})
        seen = list(self.wire.pending)
        self.wire.pending.clear()
        while True:
            msg = self.wire.recv()
            seen.append(msg)
            if msg["type"] == "pong":
                return seen

    def test_home_join_with_1000_edits_is_fast(self):
        self.join(HALL)
        self.join(HOME)
        edits = [{"position": [40 + i % 40, 60 + i // 40 % 10, 40 + i // 400], "state": 1}
                 for i in range(1000)]
        # The wire carries a 16 KiB frame cap; the client edits in small batches.
        for start in range(0, len(edits), 200):
            self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": edits[start:start + 200]})
            self.wire.until("blocks_changed")

        self.join(HALL)
        started = time.perf_counter()
        self.wire.send({"type": "join", "realm": HOME})
        joined = self.wire.until("joined")
        join_s = time.perf_counter() - started
        self.assertEqual(joined["realm"], HOME)
        self.assertLess(join_s, 2.0, f"Home join payload took {join_s * 1000:.0f} ms")

        # The duplicate join the client sends after a transition is a no-op.
        self.wire.send({"type": "join", "realm": HOME})
        seen = self.flush()
        self.assertNotIn("joined", [m["type"] for m in seen],
                         "a duplicate Home join must not replay the payload")

        started = time.perf_counter()
        self.wire.send({"type": "get_block_snapshot", "realm": HOME})
        pages = 0
        while True:
            msg = self.wire.until("block_snapshot_cells")
            pages += 1
            if msg.get("complete"):
                break
        snapshot_s = time.perf_counter() - started
        self.assertGreater(pages, 0)
        self.assertLess(snapshot_s, 5.0, f"Home snapshot took {snapshot_s * 1000:.0f} ms")

        # The directory walks every dimension; it must not re-read their state.
        started = time.perf_counter()
        self.wire.send({"type": "list_realms"})
        self.wire.until("dimension_directory")
        directory_s = time.perf_counter() - started
        self.assertLess(directory_s, 2.0, f"dimension directory took {directory_s * 1000:.0f} ms")


if __name__ == "__main__":
    unittest.main()

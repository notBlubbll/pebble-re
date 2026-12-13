"""Independent local account and ticket tests with disposable databases."""
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from _re import accounts
from _re.local_auth import GuestLogin, ThreadingHTTPServer
from _re.test_server_protocol import Wire, synthetic_server_environment

ROOT = Path(__file__).resolve().parent


class LocalAccounts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "accounts.sqlite3")

    def tearDown(self):
        self.tmp.cleanup()

    def test_register_password_ticket_and_reconnect_rotation(self):
        name, ticket = accounts.login(self.db, "NewGuest", "unique-test-password")
        with self.assertRaises(ValueError):
            accounts.login(self.db, "newguest", "wrong-password")
        with self.assertRaises(ValueError):
            accounts.exchange(self.db, "otherguest", ticket, None)
        name, reconnect = accounts.exchange(self.db, name, ticket, None)
        with self.assertRaises(ValueError):
            accounts.exchange(self.db, name, ticket, None)
        _, next_token = accounts.exchange(self.db, name, None, reconnect)
        self.assertNotEqual(reconnect, next_token)
        with self.assertRaises(ValueError):
            accounts.exchange(self.db, name, None, reconnect)
        contents = Path(self.db).read_bytes()
        self.assertNotIn(b"unique-test-password", contents)
        self.assertNotIn(ticket.encode(), contents)
        self.assertNotIn(next_token.encode(), contents)

    def test_http_account_ticket_is_required_by_game_server(self):
        auth = ThreadingHTTPServer(("127.0.0.1", 0), GuestLogin)
        auth.account_db = self.db
        worker = threading.Thread(target=auth.serve_forever, daemon=True)
        worker.start()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        env = dict(os.environ, PEBBLE_PORT=str(port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name, PEBBLE_REFERENCE_CAPTURE="",
                   PEBBLE_ACCOUNT_DB=self.db, PEBBLE_GUEST_MIRROR="0")
        env.update(synthetic_server_environment(self.tmp.name))
        proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        wires = []
        try:
            conn = http.client.HTTPConnection("127.0.0.1", auth.server_port, timeout=3)
            conn.request("POST", "/api/game-login", json.dumps({"username": "NewGuest", "password": "test-password"}))
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            ticket = json.loads(response.read())["ticket"]
            conn.close()
            for _ in range(100):
                try:
                    first = Wire(port)
                    wires.append(first)
                    break
                except OSError:
                    if proc.poll() is not None:
                        self.fail(proc.stderr.read().decode())
                    time.sleep(.05)
            else:
                self.fail("server did not start")
            first.send({"type": "hello", "version": 4, "name": "NewGuest", "invite": ticket})
            welcome = first.until("welcome")
            reconnect = welcome["reconnect"]
            first.close()
            wires.remove(first)
            # Process disconnect before opening the next authenticated session.
            for _ in range(100):
                probe = Wire(port)
                probe.send({"type": "hello", "version": 4, "name": "NewGuest", "reconnect": reconnect})
                msg = probe.recv()
                if msg.get("type") == "welcome":
                    wires.append(probe)
                    break
                probe.close()
                self.assertIn("already in use", msg.get("message", ""))
                time.sleep(.02)
            else:
                self.fail("reconnect did not succeed")
            attacker = Wire(port)
            wires.append(attacker)
            attacker.send({"type": "hello", "version": 4, "name": "OtherGuest", "invite": ticket})
            self.assertIn("authentication failed", attacker.until("error")["message"])
            conn = http.client.HTTPConnection("127.0.0.1", auth.server_port, timeout=3)
            conn.request("POST", "/api/game-login", json.dumps({"username": "NewGuest", "password": "wrong"}))
            response = conn.getresponse()
            self.assertEqual(response.status, 401)
            response.read()
            conn.close()
        finally:
            for wire in wires:
                wire.close()
            proc.terminate()
            proc.wait(timeout=5)
            proc.stderr.close()
            auth.shutdown()
            worker.join()
            auth.server_close()

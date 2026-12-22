"""Network-isolated tests; never submit credentials to the real website."""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from _re.local_auth import GuestLogin, TelemetryLog, ThreadingHTTPServer


class LocalAuthTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), GuestLogin)
        self.tmp = tempfile.TemporaryDirectory()
        self.server.telemetry = TelemetryLog(self.tmp.name)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.tmp.cleanup()

    def request(self, payload, headers=None, path="/api/game-login"):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request("POST", path, json.dumps(payload), headers or {})
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def get(self, path, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request("GET", path, headers=headers or {})
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_online_endpoint_returns_counts_and_uses_provider(self):
        status, payload = self.get("/api/online")
        self.assertEqual(status, 200)
        self.assertEqual(payload, {
            "online": [], "counts": {"online": 0, "guests": 0, "bots": 0},
            "users": 0, "active": 0, "latest": None})
        self.server.online_provider = lambda: {
            "online": [{"name": "Test", "style": "pebble"}],
            "counts": {"online": 1, "guests": 0, "bots": 0},
            "users": 1, "active": 1, "latest": {"name": "Test", "style": "pebble"}}
        status, payload = self.get("/api/online?x=1")
        self.assertEqual(status, 200)
        self.assertEqual(payload["counts"]["online"], 1)
        self.assertEqual(payload["online"], [{"name": "Test", "style": "pebble"}])
        self.assertEqual(self.get("/api/online", {"Origin": "https://example.com"})[0], 403)

    def test_guest_login_does_not_return_password(self):
        status, data = self.request({"username": "OfflinePlayer", "password": "not-a-real-password"})
        self.assertEqual(status, 200)
        self.assertEqual(data["username"], "OfflinePlayer")
        self.assertRegex(data["ticket"], r"^pb_[0-9a-f]{64}$")
        self.assertNotIn("password", data)

    def test_bad_requests_and_browser_origins_rejected(self):
        self.assertEqual(self.request({"username": ""})[0], 400)
        self.assertEqual(self.request({"username": "ab"})[0], 400)
        self.assertEqual(self.request({"username": "contains spaces"})[0], 400)
        self.assertEqual(self.request({"username": "a" * 25})[0], 400)
        for _ in range(10):
            self.assertEqual(self.request({"username": "OfflinePlayer"}, {"Origin": "https://example.com"})[0], 403)
            self.assertEqual(self.request({"username": "OfflinePlayer"}, path="/api/unknown")[0], 404)

    def test_2001_web_endpoints_are_absorbed_locally(self):
        # The 2001 client calls these against the website; a custom server
        # answers them itself and never forwards anything upstream.
        status, payload = self.request({}, path="/api/device/start")
        self.assertEqual(status, 200)
        self.assertEqual(sorted(payload), ["deviceCode", "expiresIn", "interval", "userCode"])
        self.assertIsInstance(payload["expiresIn"], int)
        status, payload = self.request({"deviceCode": payload["deviceCode"]}, path="/api/device/poll")
        self.assertEqual(status, 200)
        self.assertEqual(sorted(payload), ["ticket", "username"])
        self.assertRegex(payload["ticket"], r"^pb_[0-9a-f]{64}$")
        status, payload = self.request({}, path="/api/device/download")
        self.assertEqual(status, 200)
        self.assertIn("ticket", payload)
        for path in ("/api/startup/v1", "/api/game-start", "/api/game-crash", "/api/game-report"):
            conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
            try:
                conn.request("POST", path, "{}", {"Content-Type": "application/json"})
                response = conn.getresponse()
                self.assertEqual(response.status, 204)
                self.assertEqual(response.read(), b"")
            finally:
                conn.close()

    def test_telemetry_is_caught_redacted_and_never_forwarded(self):
        payload = {"install": "0123456789abcdef", "build": 2026122103,
                   "platform": "windows-x64", "events": [{"kind": "first_frame"}],
                   "ticket": "pb_deadbeef", "nested": {"password": "hunter2", "scale": 1.5}}
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request("POST", "/api/game-start", json.dumps(payload),
                         {"Content-Type": "application/json"})
            response = conn.getresponse()
            self.assertEqual(response.status, 204)
            self.assertEqual(response.read(), b"")
        finally:
            conn.close()
        status, tail = self.get("/v1/telemetry")
        self.assertEqual(status, 200)
        self.assertEqual(tail["count"], 1)
        entry = tail["entries"][0]
        self.assertEqual(entry["path"], "/api/game-start")
        self.assertEqual(entry["body"]["build"], 2026122103)
        self.assertEqual(entry["body"]["events"], [{"kind": "first_frame"}])
        self.assertEqual(entry["body"]["install"], "<redacted>")
        self.assertEqual(entry["body"]["ticket"], "<redacted>")
        self.assertEqual(entry["body"]["nested"], {"password": "<redacted>", "scale": 1.5})
        logs = list(Path(self.tmp.name).glob("telemetry-*.log"))
        self.assertEqual(len(logs), 1)
        self.assertEqual(json.loads(logs[0].read_text(encoding="utf-8").splitlines()[0]),
                         entry)

    def test_sign_in_is_never_logged(self):
        self.request({"username": "OfflinePlayer", "password": "not-a-real-password"})
        _, tail = self.get("/v1/telemetry")
        self.assertEqual(tail["entries"], [])

    def test_update_check_answers_nothing_newer(self):
        for method in ("GET", "POST"):
            conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
            try:
                conn.request(method, "/api/latest", "" if method == "GET" else "{}",
                             {"Content-Type": "application/json"})
                response = conn.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read()), {"platforms": {}})
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()

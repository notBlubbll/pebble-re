"""Network-isolated tests; never submit credentials to the real website."""
import http.client
import json
import threading
import unittest

from _re.local_auth import GuestLogin, ThreadingHTTPServer


class LocalAuthTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), GuestLogin)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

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
            self.assertEqual(self.request({"username": "OfflinePlayer"}, path="/api/device/start")[0], 404)


if __name__ == "__main__":
    unittest.main()

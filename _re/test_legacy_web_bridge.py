"""Website bridge tests with a synthetic upstream; never contact Pebble."""
import http.client
from http.server import ThreadingHTTPServer
import threading
import unittest

from _re.legacy_web_bridge import LegacyWebBridge


class FakeResponse:
    def __init__(self, status=200, data=b'{"ticket":"synthetic"}'):
        self.status = status
        self.data = data

    def read(self, limit):
        return self.data[:limit]

    def getheader(self, name):
        return "application/json" if name == "Content-Type" else None


class FakeUpstream:
    def __init__(self, requests, status):
        self.requests = requests
        self.status = status

    def request(self, method, path, body=None, headers=None):
        self.requests.append((method, path, body, headers))

    def getresponse(self):
        return FakeResponse(self.status)

    def close(self):
        pass


class LegacyWebBridgeTest(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.status = 200
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), LegacyWebBridge)
        self.server.upstream_factory = lambda: FakeUpstream(self.requests, self.status)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()

    def tearDown(self):
        self.server.shutdown()
        self.worker.join(timeout=5)
        self.server.server_close()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def test_update_and_unrecognized_paths_fail_closed(self):
        self.assertEqual(self.request("GET", "/api/latest")[0], 404)
        self.assertEqual(self.request("GET", "/api/not-allowed")[0], 404)
        self.assertEqual(self.requests, [])

    def test_official_login_request_forwarded_without_modification(self):
        body = b'{"username":"Synthetic","password":"synthetic-only"}'
        status, result = self.request("POST", "/api/game-login", body,
                                      {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(result, b'{"ticket":"synthetic"}')
        self.assertEqual(self.requests[0][:3], ("POST", "/api/game-login", body))
        self.assertEqual(self.requests[0][3]["Content-Type"], "application/json")

    def test_online_endpoint_is_forwarded(self):
        status, result = self.request("GET", "/api/online")
        self.assertEqual(status, 200)
        self.assertEqual(result, b'{"ticket":"synthetic"}')
        self.assertEqual(self.requests[0][:3], ("GET", "/api/online", None))

    def test_foreign_origins_and_redirects_are_blocked(self):
        self.assertEqual(self.request("POST", "/api/game-login", b"{}",
                                      {"Origin": "https://example.invalid"})[0], 403)
        self.assertEqual(self.request("GET", "/api/latest", headers={"Host": "evil.invalid"})[0], 403)
        self.assertEqual(self.requests, [])
        self.status = 302
        status, body = self.request("POST", "/api/game-login", b"{}")
        self.assertEqual(status, 502)
        self.assertNotIn(b"synthetic", body)


if __name__ == "__main__":
    unittest.main()

"""Experimental loopback-only login for the local Pebble emulator.

With PEBBLE_ACCOUNT_DB it creates local password-protected accounts; without it,
legacy guest mode does not check passwords. Never expose it outside this machine.
"""
import argparse
import json
import os
import re
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from . import accounts
except ImportError:
    import accounts


def default_online_payload():
    return {"online": [],
            "counts": {"online": 0, "guests": 0, "bots": 0},
            "users": 0, "active": 0, "latest": None}


# Website endpoints the 2001 client calls that a custom server has no
# upstream for: the browser device flow, startup diagnostics and crash
# telemetry. They are absorbed locally and never forwarded.
STUB_ROUTES = frozenset({"/api/device/start", "/api/device/poll",
                         "/api/device/download", "/api/startup/v1",
                         "/api/game-start", "/api/game-crash", "/api/game-report"})


class GuestLogin(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Never write login requests, usernames, passwords or tokens to logs.
        pass

    def reply(self, status, payload):
        if status == 204:
            self.send_response(204)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def reject_post(self, status, payload):
        # Consume a bounded request body before closing. On Windows, closing a
        # socket with unread data can reset the connection before the response
        # reaches the client. Never parse or log rejected credentials.
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if 0 < size <= 16384:
                self.connection.settimeout(2)
                self.rfile.read(size)
        except (ValueError, OSError):
            pass
        self.close_connection = True
        return self.reply(status, payload)

    def do_GET(self):
        route = self.path.split("?", 1)[0]
        if route == "/api/online":
            if (self.headers.get("Origin")
                    or self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost")):
                return self.reply(403, {"error": "local client only"})
            provider = getattr(self.server, "online_provider", None)
            try:
                payload = provider() if provider else default_online_payload()
            except Exception:
                return self.reply(503, {"error": "online status unavailable"})
            return self.reply(200, payload)
        if route in STUB_ROUTES:
            return self.stub(route)
        return self.reply(404, {"error": "not found"})

    def do_POST(self):
        route = self.path.split("?", 1)[0]
        if route == "/api/game-login":
            return self.game_login()
        if route in STUB_ROUTES:
            return self.stub(route)
        return self.reject_post(404, {"error": "not found"})

    def read_body(self):
        """Consume a bounded request body; returns bytes or None when invalid."""
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if not 0 < size <= 16384:
            return None
        self.connection.settimeout(2)
        try:
            return self.rfile.read(size)
        except OSError:
            return None

    def stub(self, route):
        """Absorb the 2001 web endpoints locally; never forward anything.

        The 2001 client talks to the website for the browser device flow and
        for startup/crash telemetry. A custom server has no upstream, so these
        answer with a local success payload instead of a 404 (which the client
        surfaces as "Could not reach Pebble"). Shapes follow the client's serde
        structs where they are known from the binary: DeviceStart has exactly
        deviceCode/userCode/expiresIn/interval and WebAccount has
        username/ticket.
        """
        if (self.headers.get("Origin")
                or self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost")):
            return self.reject_post(403, {"error": "local client only"})
        self.read_body()
        if route == "/api/device/start":
            return self.reply(200, {"deviceCode": "local-device",
                                    "userCode": "LOCAL-01",
                                    "expiresIn": 600, "interval": 1})
        if route == "/api/device/poll":
            # Approve locally at once: the browser half of the flow does not
            # exist here, so the device flow succeeds with the local identity.
            return self.reply(200, {"username": getattr(self.server, "default_username", "test"),
                                    "ticket": "pb_" + secrets.token_hex(32)})
        if route == "/api/device/download":
            return self.reply(200, {"username": getattr(self.server, "default_username", "test"),
                                    "ticket": "pb_" + secrets.token_hex(32)})
        # /api/startup/v1, /api/game-start, /api/game-crash, /api/game-report
        return self.reply(204, {})

    def game_login(self):
        if self.headers.get("Origin") or self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
            return self.reject_post(403, {"error": "local client only"})
        try:
            raw = self.read_body()
            if raw is None:
                raise ValueError("invalid size")
            request = json.loads(raw)
            username = request.get("username")
            if not isinstance(username, str) or not re.fullmatch(r"[A-Za-z0-9_]{3,24}", username):
                raise ValueError("invalid username")
        except (ValueError, TypeError, AttributeError):
            return self.reply(400, {"error": "invalid request"})
        path = getattr(self.server, "account_db", None)
        if path:
            try:
                username, ticket = accounts.login(path, username, request.get("password"))
            except ValueError:
                return self.reply(401, {"error": "invalid username or password"})
            except (OSError, sqlite3.Error):
                return self.reply(503, {"error": "local account service unavailable"})
            return self.reply(200, {"username": username, "ticket": ticket})
        return self.reply(200, {"username": username, "ticket": "pb_" + secrets.token_hex(32)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=28081)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), GuestLogin)
    server.account_db = os.environ.get("PEBBLE_ACCOUNT_DB")
    server.default_username = os.environ.get("PEBBLE_DEFAULT_USER") or "test"
    online_url = os.environ.get("PEBBLE_ONLINE_URL")
    token_file = os.environ.get("PEBBLE_ADMIN_API_TOKEN_FILE")
    if online_url and token_file:
        import urllib.request
        def online_provider():
            with open(token_file, encoding="utf-8") as f:
                token = f.read().strip()
            request = urllib.request.Request(
                online_url, headers={"Authorization": "Bearer " + token})
            with urllib.request.urlopen(request, timeout=3) as response:
                return json.loads(response.read(65536).decode("utf-8"))
        server.online_provider = online_provider
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

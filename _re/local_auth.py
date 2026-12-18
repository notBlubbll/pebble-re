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


class GuestLogin(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Never write login requests, usernames, passwords or tokens to logs.
        pass

    def reply(self, status, payload):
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
        if self.path.split("?", 1)[0] != "/api/online":
            return self.reply(404, {"error": "not found"})
        if (self.headers.get("Origin")
                or self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost")):
            return self.reply(403, {"error": "local client only"})
        provider = getattr(self.server, "online_provider", None)
        try:
            payload = provider() if provider else default_online_payload()
        except Exception:
            return self.reply(503, {"error": "online status unavailable"})
        return self.reply(200, payload)

    def do_POST(self):
        if self.path != "/api/game-login":
            return self.reject_post(404, {"error": "not found"})
        # This deliberately isn't a network-accessible user/password service.
        if self.headers.get("Origin") or self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
            return self.reject_post(403, {"error": "local client only"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                raise ValueError("invalid size")
            request = json.loads(self.rfile.read(size))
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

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
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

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

# Endpoints whose body is the client's telemetry: kept (redacted) so the
# operator can see what the official website would have received.
TELEMETRY_ROUTES = frozenset({"/api/startup/v1", "/api/game-start",
                              "/api/game-crash", "/api/game-report"})

# A "nothing newer" answer for GET /api/latest: the updater looks the
# windows-x64 entry up in this map and does nothing when it is absent.
LATEST_NO_UPDATE = {"platforms": {}}

# Redaction rules (documented in docs/protocol/WEB_API.md): credential-ish
# keys are masked wherever they occur at any depth. The install id, build,
# platform and graphics facts are kept - they name an install, not a person.
REDACT_KEYS = frozenset({"token", "ticket", "password", "secret", "authorization",
                        "cookie", "session", "reconnect", "devicecode", "usercode"})
REDACTED = "<redacted>"

MAX_TELEMETRY_BODY = 262144
RECENT_LIMIT = 200


def telemetry_dir():
    """Where the telemetry JSONL mirror lives."""
    override = os.environ.get("ZNW_TELEMETRY_DIR")
    if override:
        return override
    return os.path.join(os.getcwd(), "runtime", "logs")


def telemetry_db(directory=None):
    """The sqlite database the records are persisted in.

    The account DB when one is configured (the client's sign-in state already
    lives there), else a telemetry DB next to the JSONL mirror.
    """
    return (os.environ.get("ZNW_TELEMETRY_DB")
            or os.environ.get("PEBBLE_ACCOUNT_DB")
            or os.path.join(directory or telemetry_dir(), "telemetry.sqlite3"))


TELEMETRY_SCHEMA = """
CREATE TABLE IF NOT EXISTS telemetry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route TEXT NOT NULL,
    account TEXT,
    install_id TEXT,
    build INTEGER,
    platform TEXT,
    payload TEXT NOT NULL,
    received_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_telemetry_route ON telemetry(route, received_at DESC);
"""


def redact(value):
    """Mask credentials recursively; keeps every other field verbatim."""
    if isinstance(value, dict):
        return {k: (REDACTED if k.lower() in REDACT_KEYS else redact(v))
                for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


def parse_body(raw, content_type):
    if not raw:
        return None
    if "json" in (content_type or "").lower():
        try:
            return redact(json.loads(raw))
        except ValueError:
            pass
    text = raw.decode("utf-8", "replace")
    return text if len(text) <= 4096 else text[:4096] + "…"


def telemetry_record(route, method, remote, content_type, user_agent, raw):
    """One caught record: the column values plus the redacted payload."""
    body = parse_body(raw, content_type)
    account = install = build = platform = None
    if isinstance(body, dict):
        account = body.get("username") or body.get("account") or body.get("player")
        install = body.get("install") or body.get("install_id")
        build = body.get("build") if isinstance(body.get("build"), int) else None
        platform = body.get("platform")
    return {"route": route, "method": method, "remote": remote,
            "content_type": content_type, "user_agent": user_agent,
            "account": account, "install": install, "build": build,
            "platform": platform, "payload": body,
            "received_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())}


class TelemetryLog:
    """JSONL mirror + sqlite persistence + a bounded in-memory tail."""

    def __init__(self, directory=None, db_path=None, limit=RECENT_LIMIT):
        self.directory = directory
        self.db_path = db_path
        self.recent = deque(maxlen=limit)
        self.lock = threading.Lock()

    def directory_path(self):
        return self.directory if self.directory is not None else telemetry_dir()

    def database_path(self):
        return self.db_path if self.db_path is not None else telemetry_db(self.directory_path())

    def path(self, when=None):
        stamp = time.strftime("%Y%m%d", time.localtime(when))
        return os.path.join(self.directory_path(), f"telemetry-{stamp}.log")

    def connect(self):
        path = self.database_path()
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        db = sqlite3.connect(path, timeout=10, isolation_level=None)
        db.executescript(TELEMETRY_SCHEMA)
        return db

    def add(self, entry):
        entry = dict(entry)
        entry.setdefault("received_at", time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()))
        with self.lock:
            self.recent.append(entry)
            try:
                os.makedirs(self.directory_path(), exist_ok=True)
                with open(self.path(), "a", encoding="utf-8") as handle:
                    handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
            except OSError:
                pass
            try:
                db = self.connect()
                try:
                    db.execute(
                        "INSERT INTO telemetry(route, account, install_id, build,"
                        " platform, payload, received_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (entry.get("route"), entry.get("account"), entry.get("install"),
                         entry.get("build"), entry.get("platform"),
                         json.dumps(entry.get("payload"), ensure_ascii=False),
                         entry["received_at"]))
                finally:
                    db.close()
            except sqlite3.Error:
                pass  # persistence must never break the client's request
        return entry

    @staticmethod
    def _filters(since, route):
        where, params = [], []
        if since:
            where.append("received_at >= ?")
            params.append(since)
        if route:
            where.append("route = ?")
            params.append(route)
        return (" WHERE " + " AND ".join(where) if where else ""), params

    def tail(self, limit=50, since=None, route=None):
        limit = max(1, min(int(limit), 1000))
        try:
            db = self.connect()
            try:
                clause, params = self._filters(since, route)
                rows = db.execute(
                    "SELECT id, route, account, install_id, build, platform, payload,"
                    " received_at FROM telemetry" + clause
                    + " ORDER BY id DESC LIMIT ?", (*params, limit)).fetchall()
            finally:
                db.close()
            entries = []
            for row in reversed(rows):
                payload = row[6]
                try:
                    payload = json.loads(payload)
                except ValueError:
                    pass
                entries.append({"id": row[0], "route": row[1], "account": row[2],
                                "install": row[3], "build": row[4], "platform": row[5],
                                "payload": payload, "received_at": row[7]})
            return entries
        except sqlite3.Error:
            with self.lock:
                entries = list(self.recent)
            return entries[-limit:]

    def count(self, since=None, route=None):
        try:
            db = self.connect()
            try:
                clause, params = self._filters(since, route)
                return db.execute("SELECT COUNT(*) FROM telemetry" + clause,
                                  params).fetchone()[0]
            finally:
                db.close()
        except sqlite3.Error:
            return 0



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
        if route == "/api/latest":
            return self.latest()
        if route == "/v1/telemetry":
            return self.telemetry_tail()
        if route in STUB_ROUTES:
            return self.stub(route)
        return self.reply(404, {"error": "not found"})

    def do_POST(self):
        route = self.path.split("?", 1)[0]
        if route == "/api/game-login":
            return self.game_login()
        if route == "/api/latest":
            return self.latest()
        if route in STUB_ROUTES:
            return self.stub(route)
        return self.reject_post(404, {"error": "not found"})

    def read_body(self, limit=16384):
        """Consume a bounded request body; returns bytes or None when invalid."""
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if not 0 < size <= limit:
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
        raw = self.read_body(MAX_TELEMETRY_BODY)
        if route in TELEMETRY_ROUTES:
            log = getattr(self.server, "telemetry", None)
            if log is not None:
                log.add(telemetry_record(route, self.command, self.client_address[0],
                                         self.headers.get("Content-Type", ""),
                                         self.headers.get("User-Agent", ""), raw))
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
        if route == "/api/startup/v1":
            # The client clears its startup queue only on HTTP 200 (0x141330290
            # compares the status with 0xc8); a 204 leaves it queued forever.
            return self.reply(200, {})
        # /api/game-start, /api/game-crash, /api/game-report
        return self.reply(204, {})

    def latest(self):
        """The update check: answer "nothing newer" and never forward it."""
        if (self.headers.get("Origin")
                or self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost")):
            return self.reject_post(403, {"error": "local client only"})
        if self.command == "POST":
            self.read_body()
        return self.reply(200, LATEST_NO_UPDATE)

    def telemetry_tail(self):
        if (self.headers.get("Origin")
                or self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost")):
            return self.reply(403, {"error": "local client only"})
        query = parse_qs(urlsplit(self.path).query)
        try:
            limit = int((query.get("limit") or ["50"])[0])
        except ValueError:
            limit = 50
        since = (query.get("since") or [None])[0]
        route = (query.get("route") or [None])[0]
        log = getattr(self.server, "telemetry", None)
        entries = log.tail(limit, since, route) if log is not None else []
        total = log.count(since, route) if log is not None else 0
        return self.reply(200, {"entries": entries, "count": len(entries),
                                "total": total, "limit": limit, "since": since,
                                "route": route})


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
    parser.add_argument("--telemetry-dir", default=None,
                        help="where telemetry-*.log is written (default: "
                             "$ZNW_TELEMETRY_DIR or ./runtime/logs)")
    parser.add_argument("--telemetry-db", default=None,
                        help="sqlite database for the caught records (default: "
                             "$ZNW_TELEMETRY_DB, else $PEBBLE_ACCOUNT_DB, else "
                             "<telemetry-dir>/telemetry.sqlite3)")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), GuestLogin)
    server.account_db = os.environ.get("PEBBLE_ACCOUNT_DB")
    server.default_username = os.environ.get("PEBBLE_DEFAULT_USER") or "test"
    server.telemetry = TelemetryLog(args.telemetry_dir, args.telemetry_db)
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

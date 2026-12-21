"""Optional loopback-only control API for the experimental local game server."""
import hmac
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class AdminHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Requests may contain an admin token or private chat text.
        pass

    def reply(self, status, payload):
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def authorized(self):
        host = self.headers.get("Host", "").split(":", 1)[0].lower()
        if self.headers.get("Origin") or host not in ("127.0.0.1", "localhost"):
            self.reply(403, {"error": "local non-browser client only"})
            return False
        supplied = self.headers.get("Authorization", "")
        if not supplied.isascii() or not hmac.compare_digest(supplied, "Bearer " + self.server.admin_token):
            self.reply(401, {"error": "unauthorized"})
            return False
        return True

    def do_GET(self):
        if not self.authorized():
            return
        if self.path == "/v1/status":
            return self.reply(200, self.server.game_status())
        if self.path in ("/v1/online", "/api/online"):
            if getattr(self.server, "game_online", None) is None:
                return self.reply(404, {"error": "not found"})
            return self.reply(200, self.server.game_online())
        if self.path == "/v1/hub/peek_page":
            if getattr(self.server, "game_hub_peek", None) is None:
                return self.reply(404, {"error": "not found"})
            return self.reply(200, self.server.game_hub_peek())
        if self.path == "/v1/admin/list":
            if getattr(self.server, "game_admin", None) is None:
                return self.reply(404, {"error": "not found"})
            return self.reply(200, self.server.game_admin("list"))
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        if not self.authorized():
            return
        if self.path in ("/v1/admin/grant", "/v1/admin/revoke"):
            if getattr(self.server, "game_admin", None) is None:
                return self.reply(404, {"error": "not found"})
            try:
                if self.headers.get("Transfer-Encoding"):
                    raise ValueError("unsupported encoding")
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 4096:
                    raise ValueError("invalid size")
                request = json.loads(self.rfile.read(size))
                if not isinstance(request, dict) or not isinstance(request.get("name"), str):
                    raise ValueError("invalid request")
            except (ValueError, TypeError):
                return self.reply(400, {"error": "invalid request"})
            action = "grant" if self.path.endswith("grant") else "revoke"
            answer = self.server.game_admin(action, request["name"])
            if answer is None:
                return self.reply(400, {"error": "invalid request"})
            return self.reply(200, answer)
        if self.path == "/v1/hub/peek_page":
            if getattr(self.server, "game_hub_peek", None) is None:
                return self.reply(404, {"error": "not found"})
            try:
                if self.headers.get("Transfer-Encoding"):
                    raise ValueError("unsupported encoding")
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 4096:
                    raise ValueError("invalid size")
                request = json.loads(self.rfile.read(size))
                if not isinstance(request, dict) or type(request.get("size")) is not int:
                    raise ValueError("invalid request")
            except (ValueError, TypeError):
                return self.reply(400, {"error": "invalid request"})
            answer = self.server.game_hub_peek(request["size"])
            if answer is None:
                return self.reply(400, {"error": "invalid request"})
            return self.reply(200, answer)
        if self.path != "/v1/chat":
            return self.reply(404, {"error": "not found"})
        try:
            if self.headers.get("Transfer-Encoding"):
                raise ValueError("unsupported encoding")
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError("invalid size")
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict):
                raise ValueError("invalid request")
            text = request.get("text")
            kind = request.get("kind", "notice")
            target = request.get("player")
            style = request.get("style", "plain")
            from_name = request.get("from_name", "")
            if not isinstance(style, str):
                raise ValueError("invalid request")
            style = style.strip().lower()
            if (not isinstance(text, str) or len(text) > 500
                    or (kind != "chat" and not text.strip())
                    or not isinstance(from_name, str) or len(from_name) > 24
                    or kind not in ("notice", "chat", "senderless")
                    or style not in ("plain", "gold", "pebble", "blue_cyan",
                                     "sunset", "emerald", "red_gold")
                    or (kind != "chat" and "style" in request)
                    or (target is not None and (not isinstance(target, str) or not target.strip()))
                    or (kind == "senderless" and target is None)):
                raise ValueError("invalid request")
            text.encode("utf-8")
        except (ValueError, TypeError, UnicodeError):
            return self.reply(400, {"error": "invalid request"})
        delivered = self.server.game_message(kind, text, target, style, from_name)
        self.reply(200, {"sent": delivered, "kind": kind,
                         "rendering_verified": False})


def start(port, token, game_status, game_message, game_online=None, game_hub_peek=None,
          game_admin=None):
    """Start the authenticated API; binding failures are fatal to startup."""
    if (not 1 <= port <= 65535 or not isinstance(token, str) or len(token) < 32
            or not token.isascii() or not all(33 <= ord(c) <= 126 for c in token)):
        raise ValueError("invalid local admin API configuration")
    server = ThreadingHTTPServer(("127.0.0.1", port), AdminHandler)
    server.daemon_threads = True
    server.admin_token = token
    server.game_status = game_status
    server.game_message = game_message
    server.game_online = game_online
    server.game_hub_peek = game_hub_peek
    server.game_admin = game_admin
    threading.Thread(target=server.serve_forever, name="pebble-admin-api", daemon=True).start()
    return server

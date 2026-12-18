"""Loopback website bridge for trying an older, unmodified Pebble client.

Update discovery is deliberately unavailable; selected official account APIs
are forwarded over HTTPS without logging request or response contents.
"""
import argparse
import http.client
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


FORWARDED = {
    "/api/game-login", "/api/device/start", "/api/device/poll",
    "/api/game-start", "/api/game-crash", "/api/game-report",
    "/api/online",
}
MAX_BODY = 1024 * 1024


class QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # Do not dump exceptions from account requests to stderr.
        pass


class LegacyWebBridge(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Account tickets, passwords and device codes must never enter logs.
        pass

    def reply(self, status, data, content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def error_json(self, status, message):
        self.reply(status, json.dumps({"error": message}).encode("utf-8"))

    def handle_api(self):
        host = self.headers.get("Host", "").lower()
        port = self.server.server_port
        if (host not in {f"127.0.0.1:{port}", f"localhost:{port}"}
                or self.headers.get("Origin") or self.headers.get("Referer")):
            return self.error_json(403, "local client only")
        try:
            parsed = urlsplit(self.path)
            if parsed.scheme or parsed.netloc or parsed.fragment or not parsed.path.startswith("/"):
                raise ValueError("invalid request target")
            if self.headers.get("Transfer-Encoding"):
                raise ValueError("unsupported request encoding")
            size = int(self.headers.get("Content-Length", "0"))
            if size < 0 or size > MAX_BODY:
                raise ValueError("invalid request size")
        except ValueError:
            return self.error_json(400, "invalid request")
        if parsed.path == "/api/latest":
            return self.error_json(404, "updates unavailable for this test client")
        if parsed.path not in FORWARDED:
            return self.error_json(404, "not found")
        body = self.rfile.read(size) if size else None
        headers = {name: self.headers[name] for name in
                   ("Accept", "Content-Type", "User-Agent", "Authorization") if name in self.headers}
        upstream = None
        try:
            upstream = self.server.upstream_factory()
            target = parsed.path + ("?" + parsed.query if parsed.query else "")
            upstream.request(self.command, target, body=body, headers=headers)
            response = upstream.getresponse()
            data = response.read(MAX_BODY + 1)
            if len(data) > MAX_BODY or 300 <= response.status < 400:
                return self.error_json(502, "official website response unavailable")
            self.reply(response.status, data, response.getheader("Content-Type") or "application/json")
        except (OSError, http.client.HTTPException, ValueError):
            self.error_json(502, "official website unavailable")
        finally:
            if upstream is not None:
                upstream.close()

    do_GET = handle_api
    do_POST = handle_api


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=28087)
    args = parser.parse_args()
    server = QuietServer(("127.0.0.1", args.port), LegacyWebBridge)
    server.upstream_factory = lambda: http.client.HTTPSConnection("pebbleworlds.com", timeout=10)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

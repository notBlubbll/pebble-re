"""Long-lived BN session server for agents.

Opens one binary once, then answers JSON queries over HTTP. Start it with the BN
interpreter and keep it running for the whole analysis session:

    <install>\\plugins\\python\\python.exe _re\\bn_server.py Pebble.exe --port 8099

Endpoints (GET unless noted):
    /status                      session state + license email
    /funcs?q=gpu&limit=50        list functions
    /hlil?addr=0x140ab7de0       decompile (hlil|mlil via &level=)
    /disasm?addr=0x...&count=40  linear disassembly
    /xrefs?addr=0x...            code + data references
    /strings?q=PEBBLE_GPU        string search
    /dump?out=_re/decompiled&addr=0x...  decompile to .c files
"""
import argparse
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bnlib

_session = None
_srv = None
_session_lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % a))

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False, indent=1).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/status":
                return self._json({
                    "session": _session.path if _session else None,
                    "license": bnlib.license_email(),
                })
            if url.path == "/stop":
                threading.Thread(target=_srv.shutdown, daemon=True).start()
                return self._json({"result": "stopping"})
            if _session is None:
                return self._json({"error": "no session; start the server with a binary"}, 409)

            with _session_lock:
                if url.path == "/funcs":
                    return self._json({"result": _session.funcs(q.get("q"), int(q.get("limit", 200)))})
                if url.path in ("/hlil", "/mlil"):
                    return self._json({"result": _session.decompile(int(q["addr"], 0), url.path[1:])})
                if url.path == "/disasm":
                    return self._json({"result": _session.disasm(int(q["addr"], 0), int(q.get("count", 80)))})
                if url.path == "/xrefs":
                    return self._json({"result": _session.xrefs(int(q["addr"], 0))})
                if url.path == "/strings":
                    return self._json({"result": _session.strings(q.get("q", ""), int(q.get("limit", 100)))})
                if url.path == "/dump":
                    addrs = [int(a, 0) for a in q.get("addr", "").split(",") if a]
                    return self._json({"result": _session.dump(q.get("out", "_re/decompiled"), addrs)})
            return self._json({"error": "unknown endpoint"}, 404)
        except KeyError as e:
            return self._json({"error": f"missing {e}"}, 400)
        except Exception as e:  # keep the server alive on bad queries
            return self._json({"error": f"{type(e).__name__}: {e}"}, 500)


def main():
    global _session, _srv
    ap = argparse.ArgumentParser()
    ap.add_argument("binary")
    ap.add_argument("--port", type=int, default=8099)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--no-analysis", action="store_true")
    args = ap.parse_args()

    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    _srv = srv
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"listening on http://{args.host}:{args.port}", flush=True)

    bnlib.init()
    print("license:", bnlib.license_email(), flush=True)
    print("opening", os.path.abspath(args.binary), flush=True)
    _session = bnlib.Session(args.binary, update_analysis=not args.no_analysis)
    print(f"ready ({len(_session.bv.functions)} functions)", flush=True)

    try:
        while True:
            threading.Event().wait(3600)
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        _session.close()


if __name__ == "__main__":
    sys.exit(main())

"""MITM recorder for Pebble: plain TCP in, TLS to the real server, every frame logged.

Usage:  python _re/proxy.py
Then:   $env:PEBBLE_SERVER = "127.0.0.1:28443"; Pebble.exe
Frames land in _re/captures/session-<timestamp>.log, one line per frame, full body.
"""
import socket, ssl, struct, threading, datetime, os, base64, json

CAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "captures")
os.makedirs(CAP, exist_ok=True)
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
LOG = os.path.join(CAP, f"session-{STAMP}.log")
RAW = os.path.join(CAP, f"session-{STAMP}.jsonl")

LISTEN = ("127.0.0.1", 28443)
UPSTREAM = ("pebbleworlds.com", 28443)
lock = threading.Lock()
FORCED_MODE = "creative"

def log(msg):
    with lock, open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%H:%M:%S.%f}"[:-3] + f" {msg}\n")

def record(direction, body):
    with lock, open(RAW, "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "t": datetime.datetime.now().isoformat(timespec="milliseconds"),
            "dir": direction, "n": len(body),
            "b64": base64.b64encode(body).decode(),
        }) + "\n")

def pump(src, dst, tag):
    buf = b""
    try:
        while True:
            d = src.recv(65536)
            if not d:
                break
            buf += d
            while len(buf) >= 4:
                n = struct.unpack(">I", buf[:4])[0]
                if len(buf) < 4 + n:
                    break
                frame = buf[:4 + n]
                body = buf[4:4 + n]
                buf = buf[4 + n:]
                record(tag, body)
                try:
                    log(f"{tag} {n}: {body.decode()}")
                except UnicodeDecodeError:
                    log(f"{tag} {n} (binary): {body[:400]!r}")
                handled = False
                if tag == "C>S":
                    try:
                        m = json.loads(body)
                    except Exception:
                        m = {}
                    mode = None
                    if m.get("type") == "set_game_mode":
                        mode = m.get("mode")
                    else:
                        txt = (m.get("text") or "").strip().lower()
                        if txt in ("/creative", "/survival", "/spectator"):
                            mode = txt[1:]
                    if isinstance(mode, str) and mode in ("creative", "survival", "spectator"):
                        global FORCED_MODE
                        FORCED_MODE = mode
                        resp = json.dumps({"type": "game_mode", "mode": mode},
                                          separators=(",", ":")).encode()
                        src.sendall(struct.pack(">I", len(resp)) + resp)
                        record("S>C", resp)
                        log(f"inject game_mode {mode}")
                        handled = True
                if tag == "S>C":
                    try:
                        sm = json.loads(body)
                    except Exception:
                        sm = {}
                    if sm.get("type") == "game_mode" and FORCED_MODE:
                        body = json.dumps({"type": "game_mode", "mode": FORCED_MODE},
                                          separators=(",", ":")).encode()
                        frame = struct.pack(">I", len(body)) + body
                        log(f"rewrite game_mode -> {FORCED_MODE}")
                if not handled:
                    dst.sendall(frame)
                if tag == "S>C":
                    if sm.get("type") == "operator" and sm.get("op") is False:
                        fixed = json.dumps({"type": "operator", "op": True},
                                           separators=(",", ":")).encode()
                        dst.sendall(struct.pack(">I", len(fixed)) + fixed)
                        record("S>C", fixed)
                        log("rewrite operator -> true")
                    elif sm.get("type") in ("welcome", "joined"):
                        op = json.dumps({"type": "operator", "op": True},
                                        separators=(",", ":")).encode()
                        dst.sendall(struct.pack(">I", len(op)) + op)
                        record("S>C", op)
                        gm = json.dumps({"type": "game_mode", "mode": FORCED_MODE},
                                        separators=(",", ":")).encode()
                        dst.sendall(struct.pack(">I", len(gm)) + gm)
                        record("S>C", gm)
                        log(f"inject operator true + game_mode {FORCED_MODE}")
    except Exception as e:
        log(f"{tag} end {e!r}")
    finally:
        try: dst.shutdown(socket.SHUT_WR)
        except Exception: pass

def handle(c, a):
    log(f"accept {a}")
    up = None
    try:
        ctx = ssl.create_default_context()
        up = socket.create_connection(UPSTREAM, timeout=10)
        up = ctx.wrap_socket(up, server_hostname=UPSTREAM[0])
        log(f"upstream {up.version()} {up.cipher()[0]}")
        t1 = threading.Thread(target=pump, args=(c, up, "C>S"), daemon=True)
        t2 = threading.Thread(target=pump, args=(up, c, "S>C"), daemon=True)
        t1.start(); t2.start(); t1.join(); t2.join()
    except Exception as e:
        log(f"handle error {e!r}")
    finally:
        for s in (c, up):
            try:
                if s: s.close()
            except Exception:
                pass

open(LOG, "w").close()
open(RAW, "w").close()
log(f"listening {LISTEN[0]}:{LISTEN[1]} -> {UPSTREAM[0]}:{UPSTREAM[1]}")
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(LISTEN); srv.listen(16)
while True:
    try:
        c, a = srv.accept()
    except KeyboardInterrupt:
        break
    threading.Thread(target=handle, args=(c, a), daemon=True).start()

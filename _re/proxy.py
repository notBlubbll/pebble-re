"""MITM recorder for Pebble: plain TCP in, TLS to the real server, every frame logged.

Usage:  python _re/proxy.py
Then:   $env:PEBBLE_SERVER = "127.0.0.1:28443"; Pebble.exe
Frames land in _re/captures/session-<timestamp>.log, one line per frame, full body.
Set PEBBLE_PROXY_TRANSPARENT=1 to record without modifying traffic.
Set PEBBLE_PROXY_OPERATOR=0 to disable operator injection only.
Set PEBBLE_PROXY_SUPPORTER=1 to give the local client a gold name/cape view.
Set PEBBLE_PROXY_PORT to choose a different loopback listener port.
Set PEBBLE_PROXY_GROUND_VIEW_FILTER=1 for the experimental visual drop filter;
it is disabled in transparent mode and does not change server ground state.
PEBBLE_PROXY_SPLIT_SPECTATOR=1 opts into requesting real server spectator mode.
The optional return mode is survival or creative; otherwise the proxy requires
an observed server mode. The optional private upstream must be loopback.
"""
import socket, ssl, struct, threading, datetime, os, base64, json, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mods.mitm.commands.v import SpectatorToggle, private_endpoint, TRIGGER_NONCE

try:
    from .ground_display_filter import GroundDisplayFilter
except ImportError:
    from ground_display_filter import GroundDisplayFilter

CAP = os.environ.get("PEBBLE_PROXY_CAPTURE_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "captures")
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
LOG = os.path.join(CAP, f"session-{STAMP}.log")
RAW = os.path.join(CAP, f"session-{STAMP}.jsonl")

LISTEN = ("127.0.0.1", int(os.environ.get("PEBBLE_PROXY_PORT", "28443")))
UPSTREAM = ("pebbleworlds.com", 28443)
lock = threading.Lock()
FORCED_MODE = "creative"
TRANSPARENT = os.environ.get("PEBBLE_PROXY_TRANSPARENT") == "1"
INJECT_OPERATOR = os.environ.get("PEBBLE_PROXY_OPERATOR", "1") != "0"
INJECT_SUPPORTER = os.environ.get("PEBBLE_PROXY_SUPPORTER") == "1"
GROUND_VIEW_FILTER = os.environ.get("PEBBLE_PROXY_GROUND_VIEW_FILTER") == "1"
GROUND_FILTER_CARRIED = os.environ.get("PEBBLE_PROXY_GROUND_FILTER_CARRIED") == "1"
SPLIT_SPECTATOR = os.environ.get("PEBBLE_PROXY_SPLIT_SPECTATOR") == "1"
VANISH_RETURN_MODE = os.environ.get("PEBBLE_PROXY_VANISH_RETURN_MODE", "")
PRIVATE_UPSTREAM = os.environ.get("PEBBLE_PROXY_PRIVATE_UPSTREAM", "")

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

def pump(src, dst, tag, ground_filter=None, spectator=None):
    buf = b""
    own_id = None
    def send_client(sock, data):
        if spectator is None:
            sock.sendall(data)
        else:
            spectator.send_client(sock, data)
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
                if not TRANSPARENT and tag == "C>S":
                    try:
                        m = json.loads(body)
                    except Exception:
                        m = {}
                    if ground_filter is not None:
                        ground_filter.observe_client(m)
                    mode = None
                    if m.get("type") == "set_game_mode":
                        mode = m.get("mode")
                    else:
                        txt = (m.get("text") or "").strip().lower()
                        if txt in ("/creative", "/survival", "/spectator"):
                            mode = txt[1:]
                        else:
                            parts = txt.split()
                            if len(parts) == 2 and parts[0] in ("/gamemode", "/gm"):
                                mode = {"0": "survival", "1": "creative", "2": "spectator"}.get(parts[1], parts[1])
                    is_toggle = (spectator is not None and (
                        (m.get("type") == "ping" and type(m.get("nonce")) is int
                         and m["nonce"] == TRIGGER_NONCE) or
                        (m.get("type") in ("chat", "channel_chat") and
                         isinstance(m.get("text"), str) and m["text"].strip().lower() == "/v")))
                    if is_toggle:
                        requested = spectator.toggle()
                        if requested is not None:
                            upstream = json.dumps({"type": "set_game_mode", "mode": requested},
                                                  separators=(",", ":")).encode()
                            dst.sendall(struct.pack(">I", len(upstream)) + upstream)
                            record("P>S", upstream)
                            log(f"split spectator: requested server {requested}; visibility not verified")
                            resp = json.dumps({"type": "game_mode", "mode": "creative"},
                                              separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(resp)) + resp)
                            record("S>C", resp)
                            message = f"Requested server {requested}; visibility and server acceptance are unverified."
                        else:
                            message = "Cannot request spectator: previous server mode is unknown."
                        notice = json.dumps({"type": "error", "message": message},
                                            separators=(",", ":")).encode()
                        send_client(src, struct.pack(">I", len(notice)) + notice)
                        record("S>C", notice)
                        handled = True
                    elif isinstance(mode, str) and mode in ("creative", "survival", "spectator"):
                        global FORCED_MODE
                        if spectator is None:
                            FORCED_MODE = mode
                        else:
                            spectator.set_local_mode(mode)
                        resp = json.dumps({"type": "game_mode", "mode": mode},
                                          separators=(",", ":")).encode()
                        send_client(src, struct.pack(">I", len(resp)) + resp)
                        record("S>C", resp)
                        log(f"inject game_mode {mode}")
                        handled = True
                if not TRANSPARENT and tag == "S>C":
                    try:
                        sm = json.loads(body)
                    except Exception:
                        sm = {}
                    if ground_filter is not None:
                        filtered = ground_filter.filter(sm)
                        if filtered is None:
                            handled = True
                        elif filtered is not sm:
                            body = json.dumps(filtered, separators=(",", ":")).encode()
                            frame = struct.pack(">I", len(body)) + body
                    if sm.get("type") == "welcome" and isinstance(sm.get("player"), dict):
                        own_id = sm["player"].get("id")
                    if INJECT_SUPPORTER and own_id and sm.get("type") in ("name_styles", "wearing"):
                        field, value = ("style", "gold") if sm["type"] == "name_styles" else ("cape", "gold")
                        players = sm.get("players")
                        if isinstance(players, list):
                            for player in players:
                                if isinstance(player, dict) and player.get("id") == own_id:
                                    player[field] = value
                            body = json.dumps(sm, separators=(",", ":")).encode()
                            frame = struct.pack(">I", len(body)) + body
                    local_mode = spectator.get_local_mode() if spectator is not None else FORCED_MODE
                    if sm.get("type") == "game_mode" and local_mode:
                        if spectator is not None:
                            spectator.observe(sm.get("mode"))
                            log(f"split spectator: upstream reported {sm.get('mode')!r}; visibility not verified")
                        body = json.dumps({"type": "game_mode", "mode": local_mode},
                                          separators=(",", ":")).encode()
                        frame = struct.pack(">I", len(body)) + body
                        log(f"rewrite game_mode -> {local_mode}")
                    elif sm.get("type") == "joined" and sm.get("editable") is not True:
                        sm["editable"] = True
                        body = json.dumps(sm, separators=(",", ":")).encode()
                        frame = struct.pack(">I", len(body)) + body
                        log("rewrite joined editable -> true")
                if not handled:
                    if tag == "S>C":
                        send_client(dst, frame)
                    else:
                        dst.sendall(frame)
                if not TRANSPARENT and tag == "S>C":
                    if INJECT_OPERATOR and sm.get("type") == "operator" and sm.get("op") is False:
                        fixed = json.dumps({"type": "operator", "op": True},
                                           separators=(",", ":")).encode()
                        send_client(dst, struct.pack(">I", len(fixed)) + fixed)
                        record("S>C", fixed)
                        log("rewrite operator -> true")
                    elif sm.get("type") in ("welcome", "joined"):
                        if INJECT_OPERATOR:
                            op = json.dumps({"type": "operator", "op": True},
                                            separators=(",", ":")).encode()
                            send_client(dst, struct.pack(">I", len(op)) + op)
                            record("S>C", op)
                        gm = json.dumps({"type": "game_mode", "mode": local_mode},
                                        separators=(",", ":")).encode()
                        send_client(dst, struct.pack(">I", len(gm)) + gm)
                        record("S>C", gm)
                        log(f"inject {'operator true + ' if INJECT_OPERATOR else ''}game_mode {local_mode}")
                        if INJECT_SUPPORTER and own_id and sm.get("type") == "welcome":
                            for item in ({"type": "name_styles", "players": [{"id": own_id, "style": "gold"}]},
                                         {"type": "wearing", "players": [{"id": own_id, "cape": "gold"}]}):
                                cosmetic = json.dumps(item, separators=(",", ":")).encode()
                                send_client(dst, struct.pack(">I", len(cosmetic)) + cosmetic)
                                record("S>C", cosmetic)
                            log("inject local supporter appearance")
    except Exception as e:
        log(f"{tag} end {e!r}")
    finally:
        if ground_filter is not None:
            log(f"ground view filter: suppressed={ground_filter.suppressed} tracking_limit_reached={ground_filter.disabled}")
        try: dst.shutdown(socket.SHUT_WR)
        except Exception: pass

def handle(c, a):
    log(f"accept {a}")
    up = None
    try:
        if SPLIT_SPECTATOR and PRIVATE_UPSTREAM:
            if TRANSPARENT:
                raise ValueError("split spectator requires a non-transparent private proxy")
            up = socket.create_connection(private_endpoint(PRIVATE_UPSTREAM), timeout=10)
            log("private loopback upstream (plain TCP)")
        else:
            ctx = ssl.create_default_context()
            up = socket.create_connection(UPSTREAM, timeout=10)
            up = ctx.wrap_socket(up, server_hostname=UPSTREAM[0])
            log(f"upstream {up.version()} {up.cipher()[0]}")
        up.settimeout(None)
        spectator = SpectatorToggle(VANISH_RETURN_MODE or None) if SPLIT_SPECTATOR and not TRANSPARENT else None
        ground_filter = GroundDisplayFilter(filter_carried=GROUND_FILTER_CARRIED) if GROUND_VIEW_FILTER and not TRANSPARENT else None
        t1 = threading.Thread(target=pump, args=(c, up, "C>S", ground_filter, spectator), daemon=True)
        t2 = threading.Thread(target=pump, args=(up, c, "S>C", ground_filter, spectator), daemon=True)
        t1.start(); t2.start(); t1.join(); t2.join()
    except Exception as e:
        log(f"handle error {e!r}")
    finally:
        for s in (c, up):
            try:
                if s: s.close()
            except Exception:
                pass

def main():
    if SPLIT_SPECTATOR:
        if TRANSPARENT:
            raise SystemExit("Split spectator cannot run in transparent mode")
        if VANISH_RETURN_MODE not in ("", "survival", "creative"):
            raise SystemExit("PEBBLE_PROXY_VANISH_RETURN_MODE must be survival or creative")
        if PRIVATE_UPSTREAM:
            try:
                private_endpoint(PRIVATE_UPSTREAM)
            except ValueError as exc:
                raise SystemExit(str(exc)) from exc
    os.makedirs(CAP, exist_ok=True)
    open(LOG, "w").close()
    open(RAW, "w").close()
    endpoint = PRIVATE_UPSTREAM if SPLIT_SPECTATOR and PRIVATE_UPSTREAM else f"{UPSTREAM[0]}:{UPSTREAM[1]}"
    log(f"listening {LISTEN[0]}:{LISTEN[1]} -> {endpoint} transparent={TRANSPARENT} inject_operator={INJECT_OPERATOR} inject_supporter={INJECT_SUPPORTER} ground_view_filter={GROUND_VIEW_FILTER and not TRANSPARENT} split_spectator={SPLIT_SPECTATOR}")
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(LISTEN); srv.listen(16)
    while True:
        try:
            c, a = srv.accept()
        except KeyboardInterrupt:
            break
        threading.Thread(target=handle, args=(c, a), daemon=True).start()


if __name__ == "__main__":
    main()

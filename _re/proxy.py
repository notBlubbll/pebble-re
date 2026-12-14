"""MITM recorder for Pebble: plain TCP in, TLS to the real server, every frame logged.

Usage:  python _re/proxy.py
Then:   $env:PEBBLE_SERVER = "127.0.0.1:28443"; Pebble.exe
Frames land in _re/captures/session-<timestamp>.log, one line per frame, full body.
Set PEBBLE_PROXY_TRANSPARENT=1 to record without modifying traffic.
Set PEBBLE_PROXY_OPERATOR=0 to disable operator injection only.
Set PEBBLE_PROXY_SUPPORTER=1 to give the local client a gold name/cape view.
Set PEBBLE_PROXY_PORT to choose a different loopback listener port.
Plain chat ".c" toggles the local view between creative and survival; it is
never forwarded, because the stock client eats every unknown slash command.
Chat "/g <item> [count]" (alias "/drop") is answered locally: the command text
is never forwarded, and unless PEBBLE_PROXY_DROP_UPSTREAM=0 the proxy sends one
synthetic drop_ground_item for it. Server acceptance is not guaranteed.
PEBBLE_PROXY_DROP_REPLY picks the local acknowledgement: styled (system chat),
error (red notice), self (echo as your own line) or all of them (default, for
comparing which one the client renders best).
PEBBLE_PROXY_DROP_PLAIN=1 also accepts the bare "g <id>" / "drop <id>" / "d <id>"
chat forms, because the stock client consumes every unknown slash command locally.
PEBBLE_PROXY_SPLIT_SPECTATOR=1 opts into requesting real server spectator mode.
The optional return mode is survival or creative; otherwise the proxy requires
an observed server mode. The optional private upstream must be loopback.
"""
import socket, ssl, struct, threading, datetime, os, base64, json, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mods.mitm.commands.v import SpectatorToggle, private_endpoint, TRIGGER_NONCE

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
SPLIT_SPECTATOR = os.environ.get("PEBBLE_PROXY_SPLIT_SPECTATOR") == "1"
VANISH_RETURN_MODE = os.environ.get("PEBBLE_PROXY_VANISH_RETURN_MODE", "")
PRIVATE_UPSTREAM = os.environ.get("PEBBLE_PROXY_PRIVATE_UPSTREAM", "")
DROP_UPSTREAM = os.environ.get("PEBBLE_PROXY_DROP_UPSTREAM", "1") != "0"

# "/g <item> [count]" and "/drop <item> [count]" are proxy-local commands.
DROP_MAX_ITEM = 65535
DROP_MAX_COUNT = 64
# Display names are only known for the ids listed here; anything else prints
# "item <id>". The mapping 1 -> stone is the operator's naming, not a static
# decode of the client catalogue (see docs/ITEMS.md: ids below 256 are runtime).
DROP_NAMES = {1: "stone", 256: "stick", 257: "coal", 258: "apple", 259: "bread",
              260: "raw porkchop", 261: "cooked porkchop"}
# A slash command never leaves the stock client, so a bare "g 1" is the only
# way to reach the proxy from an unpatched session. Off by default.
DROP_PLAIN = os.environ.get("PEBBLE_PROXY_DROP_PLAIN") == "1"
_drop_counter = [0]


def parse_drop_command(text):
    """Return (item_id, count) for "/g <id> [count]" or "/drop <id> [count]"."""
    if not isinstance(text, str):
        return None
    parts = text.strip().split()
    if len(parts) not in (2, 3):
        return None
    head = parts[0].lower()
    if head not in ("/g", "/drop", "/d") and not (DROP_PLAIN and head in ("g", "drop", "d")):
        return None
    try:
        item = int(parts[1])
        count = int(parts[2]) if len(parts) == 3 else 1
    except ValueError:
        return None
    if not (1 <= item <= DROP_MAX_ITEM) or not (1 <= count <= DROP_MAX_COUNT):
        return None
    return item, count


def next_drop_id():
    """A distinct u64 for each synthetic drop; server ids are opaque u64s."""
    _drop_counter[0] = (_drop_counter[0] + 1) & 0xFFFF
    return ((time.time_ns() & 0xFFFFFFFFFFFF0000) | _drop_counter[0]) & 0xFFFFFFFFFFFFFFFF


# styled: a server chat line (the emulator's join/leave shape)
# error:  the client's red notice line
# self:   a chat line attributed to the requesting player
DROP_REPLY = os.environ.get("PEBBLE_PROXY_DROP_REPLY", "all").strip().lower()
DROP_REPLY_MODES = ("styled", "error", "self")


def drop_replies(text, player, realm, look=None):
    """Return the acknowledgement shapes selected by PEBBLE_PROXY_DROP_REPLY."""
    modes = DROP_REPLY_MODES if DROP_REPLY == "all" else (DROP_REPLY,)
    replies = []
    for mode in modes:
        if mode == "styled":
            replies.append({"type": "styled_chat",
                            "from": {"id": "f" * 32, "name": "", "realm": realm},
                            "text": text, "global": False, "style": "plain"})
        elif mode == "error":
            replies.append({"type": "error", "message": text})
        elif mode == "self" and isinstance(player, dict) and player.get("id"):
            source = {"id": player["id"], "name": player.get("name", ""), "realm": realm}
            reply = {"type": "styled_chat", "from": source, "text": text, "global": False}
            if look is not None:
                reply["look"] = look
            replies.append(reply)
    return replies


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


def pump(src, dst, tag, spectator=None, session=None):
    buf = b""
    own_id = None
    last_pose = [0.0, 0.0, 0.0]
    last_realm = {"kind": "hall"}
    session = {} if session is None else session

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
                    # Track where and in which realm this client is, so a
                    # synthetic drop lands at the player's feet. The client
                    # streams pose_motion; a bare pose is rare (1 vs 1707 in a
                    # live connection), so tracking only "pose" pinned the
                    # anchor at the origin.
                    if (m.get("type") in ("pose", "pose_motion")
                            and isinstance(m.get("position"), list)
                            and len(m["position"]) == 3):
                        last_pose = list(m["position"])
                    elif m.get("type") == "join" and isinstance(m.get("realm"), dict):
                        last_realm = m["realm"]
                    drop = (parse_drop_command(m.get("text"))
                            if m.get("type") in ("chat", "channel_chat") else None)
                    if drop is not None:
                        item_id, count = drop
                        name = DROP_NAMES.get(item_id, f"item {item_id}")
                        realm = session.get("realm") or last_realm
                        if DROP_UPSTREAM:
                            item = {"id": next_drop_id(),
                                    "stack": {"id": item_id, "n": count},
                                    "p": list(last_pose), "v": [0.0, 0.0, 0.0],
                                    "delay": 0.3333333, "held": True}
                            upstream = json.dumps({"type": "drop_ground_item",
                                                   "realm": realm, "item": item},
                                                  separators=(",", ":")).encode()
                            dst.sendall(struct.pack(">I", len(upstream)) + upstream)
                            record("P>S", upstream)
                            log(f"drop: synthetic drop_ground_item id={item_id} n={count} "
                                f"at {last_pose}; server acceptance unverified")
                        text = f"Dropped {count}({name})"
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"drop reply {reply['type']}: {text}")
                        handled = True
                    mode = None
                    if m.get("type") == "set_game_mode":
                        mode = m.get("mode")
                    else:
                        txt = (m.get("text") or "").strip().lower()
                        # ".c" is plain chat, so it reaches the proxy where a
                        # slash command never would. Toggle the local view.
                        if txt == ".c":
                            current = spectator.get_local_mode() if spectator is not None else FORCED_MODE
                            mode = "survival" if current == "creative" else "creative"
                        elif txt in ("/creative", "/survival", "/spectator"):
                            mode = txt[1:]
                        else:
                            parts = txt.split()
                            if len(parts) == 2 and parts[0] in ("/gamemode", "/gm"):
                                mode = {"0": "survival", "1": "creative", "2": "spectator"}.get(parts[1], parts[1])
                    is_toggle = (spectator is not None and not handled and (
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
                    elif not handled and isinstance(mode, str) and mode in ("creative", "survival", "spectator"):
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
                    if sm.get("type") == "welcome" and isinstance(sm.get("player"), dict):
                        own_id = sm["player"].get("id")
                        session["player"] = {"id": sm["player"].get("id"),
                                             "name": sm["player"].get("name", "")}
                        if isinstance(sm["player"].get("realm"), dict):
                            session["realm"] = sm["player"]["realm"]
                    if sm.get("type") == "joined" and isinstance(sm.get("realm"), dict):
                        session["realm"] = sm["realm"]
                    if sm.get("type") == "styled_chat" and type(sm.get("look")) is int:
                        session["look"] = sm["look"]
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
        session = {}
        t1 = threading.Thread(target=pump, args=(c, up, "C>S", spectator, session), daemon=True)
        t2 = threading.Thread(target=pump, args=(up, c, "S>C", spectator, session), daemon=True)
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
    log(f"listening {LISTEN[0]}:{LISTEN[1]} -> {endpoint} transparent={TRANSPARENT} inject_operator={INJECT_OPERATOR} inject_supporter={INJECT_SUPPORTER} drop_upstream={DROP_UPSTREAM} split_spectator={SPLIT_SPECTATOR}")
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

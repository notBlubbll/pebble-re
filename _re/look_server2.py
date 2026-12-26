"""Minimal local Pebble server: enough of the protocol to get the client in-world.

Run:  python _re/server.py
Then: $env:PEBBLE_SERVER = "127.0.0.1:28443"; Pebble.exe
Every frame is logged to _re/captures/server-<ts>.log.
"""
import socket, json, struct, zlib, threading, datetime, os, secrets, random, base64, gzip

CAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "captures")
os.makedirs(CAP, exist_ok=True)
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
LOG = os.path.join(CAP, f"server-{STAMP}.log")
lock = threading.RLock()
CLIENTS = {}
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")
os.makedirs(STATE, exist_ok=True)
FIXED = "b1fa4218b9051db29b355a396563d9bd"
MODES = ("survival", "creative", "spectator")

def player_path():
    return os.path.join(STATE, "player.json")

def load_player():
    try:
        d = json.load(open(player_path(), encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def save_player(p):
    tmp = player_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(p, f)
    os.replace(tmp, player_path())


def progress_path():
    return os.path.join(STATE, f"progress-{FIXED}.json")

def load_progress():
    try:
        return json.load(open(progress_path(), encoding="utf-8"))
    except Exception:
        return None

def save_progress(pages, total):
    ordered = [pages[i] for i in range(total) if i in pages]
    tmp = progress_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(ordered, f)
    os.replace(tmp, progress_path())
    log(f"profile saved ({total} pages)")


def log(m):
    with lock, open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%H:%M:%S.%f}"[:-3] + f" {m}\n")

def send(sock, obj):
    body = json.dumps(obj, separators=(",", ":")).encode()
    sock.sendall(struct.pack(">I", len(body)) + body)
    log(f"S>C {len(body)}: {body.decode()[:300]}")

def recv_frames(sock):
    buf = b""
    while True:
        d = sock.recv(65536)
        if not d:
            return
        buf += d
        while len(buf) >= 4:
            n = struct.unpack(">I", buf[:4])[0]
            if len(buf) < 4 + n:
                break
            body = buf[4:4 + n]
            buf = buf[4 + n:]
            yield json.loads(body)

def broadcast(obj, skip=None):
    dead = []
    with lock:
        for cid, s in list(CLIENTS.items()):
            if s is skip:
                continue
            try:
                send(s, obj)
            except Exception:
                dead.append(cid)
        for cid in dead:
            CLIENTS.pop(cid, None)

def handle(c, addr):
    log(f"accept {addr}")
    state = {"id": FIXED, "name": "Player", "joined": False, "pages": {}, "realm": None}
    seed = 10090746429497901987
    try:
        for msg in recv_frames(c):
            t = msg.get("type")
            log(f"C>S {len(json.dumps(msg))}: {json.dumps(msg)[:300]}")
            realm = state.get("realm") or {"kind": "home", "owner": state["id"]}

            if t == "hello":
                state["name"] = msg.get("name") or "Player"
                CLIENTS[state["id"]] = c
                send(c, {"type": "welcome", "version": 4,
                         "player": {"id": state["id"], "name": state["name"], "realm": {"kind": "hall"}},
                         "reconnect": secrets.token_hex(32), "home_seed": seed,
                         "home_terrain": 8, "mirror": False})
                send(c, {"type": "friends", "players": []})
                send(c, {"type": "roster", "players": [
                    {"id": state["id"], "name": state["name"], "realm": realm}]})
                send(c, {"type": "poses", "players": []})
                send(c, {"type": "name_styles", "players": [{"id": state["id"], "style": "gold"}]})
                send(c, {"type": "wearing", "players": [{"id": state["id"], "cape": "gold"}]})
                send(c, {"type": "outfits", "players": []})
                send(c, {"type": "operator", "op": True})
            elif t == "join":
                join_realm(c, state, msg.get("realm") or realm)
            elif t == "peek_realm":
                r = msg.get("realm") or realm
                ent = REALMS.setdefault(realm_key(r), new_realm(r))
                page = {"seed": ent["seed"], "revision": ent["revision"],
                        "unchanged": False, "edits": []}
                if ent["terrain"] is not None:
                    page["terrain"] = ent["terrain"]
                send(c, {"type": "realm_peek", "request": msg.get("request"),
                         "realm": r, "page": page})
            elif t == "pose_motion":
                pos = msg.get("position")
                if isinstance(pos, list) and len(pos) == 3:
                    state["pos"] = pos
                    if state.get("want_portal"):
                        state["want_portal"] = False
                        send_portal(c, state, pos)
            elif t in ("portal_opened", "portal_lead", "portal_closed", "portal_stroke"):
                send(c, dict(msg, player=state["id"]))
            elif t == "ping":
                send(c, {"type": "pong", "nonce": msg.get("nonce")})
            elif t in ("get_block_snapshot", "get_blocks"):
                r = state.get("realm") or realm
                ent = REALMS.setdefault(realm_key(r), new_realm(r))
                send(c, {"type": "block_snapshot_cells", "realm": r,
                         "revision": ent["revision"], "cells": ent["cells"], "complete": True})
            elif t == "get_progress":
                saved = load_progress()
                for page in (saved if saved else PAGES):
                    send(c, dict(page, type="progress"))
            elif t == "get_signs":
                send(c, {"type": "signs", "realm": realm, "revision": 0, "entries": [], "next": None})
            elif t == "get_chests":
                send(c, {"type": "chests", "realm": realm, "entries": [], "next": None})
            elif t == "get_furnaces":
                send(c, {"type": "furnaces", "realm": realm, "furnaces": []})
            elif t == "get_vehicles":
                send(c, {"type": "vehicles", "realm": realm, "vehicles": [], "next": None})
            elif t == "get_ground_items":
                send(c, {"type": "ground_items", "realm": realm, "items": [], "next": None})
            elif t == "get_hung_pictures":
                send(c, {"type": "hung_pictures", "realm": realm, "revision": 0, "entries": [], "next": None})
            elif t == "get_player_heads":
                send(c, {"type": "player_heads", "realm": realm, "heads": [], "next": None})
            elif t == "get_bed_claims":
                send(c, {"type": "bed_claims", "realm": realm, "beds": [], "own": None})
            elif t == "get_realm_props":
                send(c, {"type": "realm_props", "realm": realm, "entries": []})
            elif t == "get_auction":
                send(c, {"type": "auction_board", "now": 0, "lots": [], "receipts": []})
            elif t == "get_paintings":
                send(c, {"type": "recent_paintings", "ids": []})
            elif t == "list_realms":
                send(c, {"type": "realms", "dimensions": []})
                send(c, {"type": "dimension_directory", "dimensions": []})
            elif t == "friends_page":
                send(c, {"type": "friends_page", "players": [], "first": True})
            elif t == "mob_roles":
                send(c, {"type": "mob_roles", "realm": realm, "authority": state["id"],
                         "peers": [state["id"]]})
            elif t == "clock":
                send(c, {"type": "clock", "realm": realm, "lead": True, "clock": None, "snap": True})
            elif t == "dungeon":
                send(c, {"type": "dungeon", "realm": realm, "by": "",
                         "msg": {"d": "shared", "on": True}})
            elif t == "shop_ask":
                send(c, {"type": "shop_state", "view": {"pebbles": 0, "products": []}})
            elif t == "chat":
                text = msg.get("text") or ""
                if text.startswith("/"):
                    parts = text[1:].split()
                    cmd = (parts[0].lower() if parts else "")
                    if cmd == "gamemode" and len(parts) > 1:
                        mode = {"0": "survival", "survival": "survival", "1": "creative",
                                "creative": "creative", "2": "spectator",
                                "spectator": "spectator"}.get(parts[1].lower())
                        if mode:
                            p = load_player()
                            p["mode"] = mode
                            save_player(p)
                            send(c, {"type": "game_mode", "mode": mode})
                    elif cmd == "tp" and len(parts) >= 4:
                        try:
                            pos = [float(parts[1]), float(parts[2]), float(parts[3])]
                        except ValueError:
                            pos = None
                        if pos:
                            send(c, {"type": "teleported", "target": pos})
                    elif cmd == "op":
                        send(c, {"type": "operator", "op": True})
                    elif cmd == "hall":
                        join_realm(c, state, {"kind": "hall"})
                    elif cmd == "home":
                        join_realm(c, state, {"kind": "home", "owner": FIXED})
                    continue
                if text.strip():
                    broadcast({"type": "styled_chat",
                               "from": {"id": state["id"], "name": state["name"], "realm": realm},
                               "text": text, "global": True})
            elif t == "set_game_mode":
                m = msg.get("mode")
                if not isinstance(m, str):
                    m = {0: "survival", 1: "creative", 2: "spectator"}.get(m, "survival")
                if m in MODES:
                    p = load_player()
                    p["mode"] = m
                    save_player(p)
                send(c, {"type": "game_mode", "mode": m})
            elif t in ("teleport_accept", "teleport_request"):
                pos = msg.get("pos") or msg.get("target")
                if isinstance(pos, list) and len(pos) == 3:
                    send(c, {"type": "teleported", "target": pos})
            elif t == "save_progress":
                idx = msg.get("index")
                total = msg.get("total")
                if isinstance(idx, int) and isinstance(total, int):
                    state["pages"][idx] = dict(msg, type="progress")
                    if len(state["pages"]) >= total:
                        save_progress(state["pages"], total)
                send(c, {"type": "progress_saved"})
            elif t == "publish_head_look":
                json.dump({"look": msg.get("look")},
                          open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "look_result.json"), "w"))
                log(f"GOT LOOK {msg.get('look')}")
            elif t in ("wearing", "get_player_head_look", "client_info",
                       "edit_blocks", "lookup_dimensions", "get_shared_books"):
                pass
            else:
                log(f"  (unhandled {t})")
    except Exception as e:
        log(f"err {e!r}")
    finally:
        CLIENTS.pop(state["id"], None)
        log("close")
        c.close()

PAGES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress_pages.json")))
CELLS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "snapshot_cells.txt")).read().strip()
EMPTY_CELLS = base64.b64encode(gzip.compress(b"")).decode()
REALMS = {}

def realm_key(r):
    k = r.get("kind") or "home"
    return k if k == "hall" else f"{k}:{r.get('owner') or r.get('key')}"

def new_realm(r):
    return {"revision": 0,
            "seed": 10090746429497901987 if r.get("kind") != "hall" else None,
            "terrain": 8 if r.get("kind") != "hall" else None,
            "cells": CELLS}

def join_realm(c, state, r):
    state["joined"] = True
    state["realm"] = r
    ent = REALMS.setdefault(realm_key(r), new_realm(r))
    ent["revision"] += 1
    if r.get("kind") == "hall":
        send(c, {"type": "joined", "realm": r, "seed": None,
                 "revision": ent["revision"], "editable": False})
    else:
        send(c, {"type": "joined", "realm": r, "seed": ent["seed"],
                 "terrain": ent["terrain"], "revision": ent["revision"],
                 "editable": True})
    send(c, {"type": "operator", "op": True})
    send(c, {"type": "game_mode", "mode": load_player().get("mode", "creative")})
    send(c, {"type": "block_snapshot_cells", "realm": r,
             "revision": ent["revision"], "cells": ent["cells"], "complete": True})
    for _ in range(4):
        send(c, {"type": "roster", "players": [
            {"id": state["id"], "name": state["name"], "realm": r},
            {"id": "a203d4c703e646001c05cfbd478b859a", "name": "Fake", "realm": r}]})
        send(c, {"type": "poses", "players": [
            {"id": "a203d4c703e646001c05cfbd478b859a", "position": [70.0, 65.0, 70.0], "yaw": 0.0}]})
        send(c, {"type": "outfits", "players": [
            {"id": "a203d4c703e646001c05cfbd478b859a",
             "outfit": {"armor": [{"id": 559}, {}, {}, {}], "look": 218212160}}]})
        send(c, {"type": "player_head_look", "owner": "a203d4c703e646001c05cfbd478b859a", "look": None})
        time.sleep(0.5)
    if r.get("kind") != "hall":
        pos = stored_pos()
        if pos:
            send_portal(c, state, pos)
        else:
            state["want_portal"] = True

def stored_pos():
    pages = PAGES + (load_progress() or [])
    for page in pages:
        try:
            raw = zlib.decompressobj(31).decompress(base64.b64decode(page.get("data", "")))
            loc = json.loads(raw).get("location") or {}
            loc = loc.get("feet") or loc.get("position")
            if isinstance(loc, list) and len(loc) == 3:
                return loc
        except Exception:
            continue
    return None

def send_portal(c, state, pos):
    ctr = [pos[0] + 4.0, pos[1] + 1.0, pos[2]]
    send(c, {"type": "portal_opened", "player": state["id"],
             "portal": {"id": 1, "tint": [196, 150, 255],
                        "shape": {"kind": "drawn", "center": ctr, "normal": [1, 0, 0],
                                  "up": [0, 1, 0], "width": 9, "rows": [511] * 16}},
             "fresh": False})
    send(c, {"type": "portal_lead", "player": state["id"], "id": 1,
             "lead": {"realm": {"kind": "hall"}, "open_both": True, "exit_open_both": False}})

open(LOG, "w").close()
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", 28443)); srv.listen(8)
log("listening")
while True:
    try:
        c, a = srv.accept()
    except KeyboardInterrupt:
        break
    threading.Thread(target=handle, args=(c, a), daemon=True).start()

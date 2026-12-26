"""Minimal local Pebble server: enough of the protocol to get the client in-world.

Run:  python _re/server.py
Then: $env:PEBBLE_SERVER = "127.0.0.1:28443"; Pebble.exe
Every frame is logged to _re/captures/server-<ts>.log.
"""
import socket, json, struct, zlib, threading, datetime, os, secrets, random, base64, gzip, math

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
PORT = int(os.environ.get("PEBBLE_PORT", "28443"))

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
    state = {"id": FIXED, "name": "Player", "joined": False, "pages": {}, "realm": None,
             "pos": None, "portal_id": 0, "want_portal": None}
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
            elif t in ("pose", "pose_motion"):
                pos = msg.get("position")
                if isinstance(pos, list) and len(pos) == 3:
                    state["pos"] = pos
                    state["motion"] = msg.get("motion") or state.get("motion") or 0
                    want = state.get("want_portal")
                    if want:
                        state["want_portal"] = None
                        send_portal(c, state, pos, at_player=(want == "command"))
                    exp_tick(c, state, pos)
            elif t == "portal_lead":
                # The client tells us it stepped into a portal (it sends the
                # exit shape).  It will follow up with `join` for the realm.
                log(f"  client entered portal {msg.get('id')}: {json.dumps(msg.get('lead'))[:160]}")
            elif t in ("portal_opened", "portal_closed", "portal_stroke"):
                # Client-side portal bookkeeping; the real server does not echo
                # these back (an echo makes the client see a duplicate portal).
                log(f"  portal event {t} id={msg.get('id') or (msg.get('portal') or {}).get('id')}")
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
                        # An unsolicited `joined` is ignored by the client: it
                        # only acts on `joined` while it has a join pending.
                        # So drive the client's own path - open a hall portal
                        # on the player and step them onto it; the client then
                        # sends `join` and we answer that normally.
                        if (state.get("realm") or {}).get("kind") != "hall":
                            pos = state.get("pos") or stored_pos()
                            if pos:
                                state["want_portal"] = None
                                send_portal(c, state, pos, at_player=True)
                            else:
                                state["want_portal"] = "command"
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
            elif t in ("wearing", "publish_head_look", "get_player_head_look", "client_info",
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
HALL_CELLS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "hall_cells.txt")).read().strip()
EMPTY_CELLS = base64.b64encode(gzip.compress(b"")).decode()
REALMS = {}

def realm_key(r):
    k = r.get("kind") or "home"
    return k if k == "hall" else f"{k}:{r.get('owner') or r.get('key')}"

def new_realm(r):
    hall = r.get("kind") == "hall"
    return {"revision": 1340 if hall else 0,
            "seed": None if hall else 10090746429497901987,
            "terrain": None if hall else 8,
            "cells": HALL_CELLS if hall else CELLS}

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
    if r.get("kind") != "hall":
        # Put a hall portal near the player once we know where they are (the
        # client streams `pose`/`pose_motion` continuously).  Three blocks
        # away so it is visible but not stepped into by accident.
        state["want_portal"] = "command"
    else:
        state["want_portal"] = None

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

def send_portal(c, state, pos, at_player=False):
    """Open a hall portal near `pos`.

    Uses the `stand` shape (the shape the real server/client use for the hall
    portal) instead of a fabricated `drawn` mask - no portal mesh to upload.
    When `at_player` is set the stand is placed on the player's own feet block,
    so the client is already inside the portal and enters it on the next tick,
    sending `join` for the hall.
    """
    bx, by, bz = int(math.floor(pos[0])), int(math.floor(pos[1])), int(math.floor(pos[2]))
    stand = [bx, by, bz] if at_player else [bx + 3, by, bz]
    pid = state.get("portal_id", 0) + 1
    state["portal_id"] = pid
    send(c, {"type": "portal_opened", "player": state["id"],
             "portal": {"id": pid, "tint": [196, 150, 255],
                        "shape": {"kind": "stand", "stands": [stand], "axis": 1}},
             "fresh": False})
    send(c, {"type": "portal_lead", "player": state["id"], "id": pid,
             "lead": {"realm": {"kind": "hall"}, "open_both": True,
                      "exit_open_both": False}})
    log(f"  opened hall portal {pid} at {stand} (at_player={at_player})")


def exp_tick(c, state, pos):
    n = state.get("poses", 0) + 1
    state["poses"] = n
    if (state.get("realm") or {}).get("kind") == "hall":
        return
    if n == 5:
        log("  EXPERIMENT A: drawn at player")
        send(c, {"type": "portal_opened", "player": state["id"],
                 "portal": {"id": 9001, "tint": [196, 150, 255],
                            "shape": {"kind": "drawn",
                                      "center": [pos[0], pos[1] + 1.0, pos[2]],
                                      "normal": [1, 0, 0], "up": [0, 1, 0],
                                      "width": 9, "rows": [63] + [511] * 15}},
                 "fresh": False})
        send(c, {"type": "portal_lead", "player": state["id"], "id": 9001,
                 "lead": {"realm": {"kind": "hall"}, "open_both": True,
                          "exit_open_both": False}})
    elif n == 55:
        log("  EXPERIMENT B: drawn horizontal below player")
        send(c, {"type": "portal_opened", "player": state["id"],
                 "portal": {"id": 9002, "tint": [196, 150, 255],
                            "shape": {"kind": "drawn",
                                      "center": [pos[0], pos[1] - 1.0, pos[2]],
                                      "normal": [0, 1, 0], "up": [1, 0, 0],
                                      "width": 9, "rows": [511] * 16}},
                 "fresh": False})
        send(c, {"type": "portal_lead", "player": state["id"], "id": 9002,
                 "lead": {"realm": {"kind": "hall"}, "open_both": True,
                          "exit_open_both": False}})
    elif n == 105:
        log("  EXPERIMENT C: stand axis 0 at player")
        send(c, {"type": "portal_opened", "player": state["id"],
                 "portal": {"id": 9003, "tint": [196, 150, 255],
                            "shape": {"kind": "stand",
                                      "stands": [[int(pos[0]), int(pos[1]), int(pos[2])]],
                                      "axis": 0}},
                 "fresh": False})
        send(c, {"type": "portal_lead", "player": state["id"], "id": 9003,
                 "lead": {"realm": {"kind": "hall"}, "open_both": True,
                          "exit_open_both": False}})
    elif n == 155:
        log("  EXPERIMENT D: poses_moving self correction")
        send(c, {"type": "poses_moving",
                 "players": [{"id": state["id"],
                              "position": [pos[0] + 2.0, pos[1], pos[2]],
                              "yaw": 0.0}],
                 "motions": [state.get("motion", 0)]})
    elif n == 205:
        log("  EXPERIMENT DONE")


open(LOG, "w").close()
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", PORT)); srv.listen(8)
log("listening")
while True:
    try:
        c, a = srv.accept()
    except KeyboardInterrupt:
        break
    threading.Thread(target=handle, args=(c, a), daemon=True).start()

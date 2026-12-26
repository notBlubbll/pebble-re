"""Scripted client for the local Pebble server: exercises the hall switch.

The real client switches realms only when *it* sent `join` (it does that when
walking into a portal); an unsolicited `joined` is dropped.  This script plays
the client: connect, join home, receive the hall portal, emulate stepping into
it by sending `join` for the hall, and confirm the server answers with
`joined` + the hall snapshot.
"""
import json
import socket
import struct
import sys
import time

HOST, PORT = "127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 28443
FIXED = "b1fa4218b9051db29b355a396563d9bd"
HOME = {"kind": "home", "owner": FIXED}

s = socket.create_connection((HOST, PORT), timeout=5)
s.settimeout(0.3)
buf = b""
seen = []


def send(obj):
    body = json.dumps(obj).encode()
    s.sendall(struct.pack(">I", len(body)) + body)


def pump(seconds=1.0):
    global buf
    end = time.time() + seconds
    while time.time() < end:
        try:
            d = s.recv(65536)
        except socket.timeout:
            continue
        if not d:
            break
        buf += d
        while len(buf) >= 4:
            n = struct.unpack(">I", buf[:4])[0]
            if len(buf) < 4 + n:
                break
            msg = json.loads(buf[4:4 + n])
            buf = buf[4 + n:]
            seen.append(msg)


def take(typ):
    for i, m in enumerate(seen):
        if m.get("type") == typ:
            return seen.pop(i)
    return None


def expect(typ, seconds=3.0):
    end = time.time() + seconds
    while time.time() < end:
        m = take(typ)
        if m:
            return m
        pump(0.25)
    raise SystemExit(f"FAIL: no {typ!r}; got {[m.get('type') for m in seen]}")


send({"type": "hello", "version": 4, "name": "T", "invite": None,
      "reconnect": "x", "build": 2026121204})
expect("welcome")
print("welcome ok")

send({"type": "join", "realm": HOME})
assert expect("joined")["realm"] == HOME, "home joined realm mismatch"
expect("block_snapshot_cells")
print("home join ok")

# Position report -> the server opens the walk-in hall portal.
send({"type": "pose_motion", "position": [10.0, 65.0, 20.0], "yaw": 0.0, "motion": 1})
opened = expect("portal_opened")
lead = expect("portal_lead")
assert opened["portal"]["shape"]["kind"] == "stand", opened
assert lead["lead"]["realm"] == {"kind": "hall"}, lead
print("walk-in hall portal ok:", opened["portal"]["shape"]["stands"], "id", opened["portal"]["id"])

# /hall opens a portal on the player and teleports them onto it.
send({"type": "chat", "text": "/hall"})
opened2 = expect("portal_opened")
lead2 = expect("portal_lead")
assert opened2["portal"]["shape"]["stands"][0] == [10, 65, 20], opened2
assert lead2["lead"]["realm"] == {"kind": "hall"}, lead2
assert lead2["lead"]["exit"]["stands"] == [[27, 65, 65]], lead2
print("/hall opened portal on the player:", opened2["portal"]["shape"]["stands"])

# Emulate the client entering the portal: it sends `join` for the hall.
send({"type": "join", "realm": {"kind": "hall"}})
j = expect("joined")
assert j["realm"] == {"kind": "hall"}, j
assert j["seed"] is None and j["editable"] is False, j
cells = expect("block_snapshot_cells")
assert cells["realm"] == {"kind": "hall"} and cells.get("cells"), "hall snapshot"
print("hall joined, snapshot pushed, revision", j["revision"])

# The client follows a successful switch with get_block_snapshot.
send({"type": "get_block_snapshot", "realm": {"kind": "hall"}})
cells2 = expect("block_snapshot_cells")
assert cells2["realm"] == {"kind": "hall"} and len(cells2["cells"]) > 100, cells2
print("hall snapshot on request ok,", len(cells2["cells"]), "bytes")

# Existing behaviour: chat, gamemode, /home.
send({"type": "chat", "text": "hello world"})
assert expect("styled_chat")["text"] == "hello world"
while take("game_mode"):  # drain the one queued by the last join
    pass
send({"type": "set_game_mode", "mode": "survival"})
assert expect("game_mode")["mode"] == "survival"
send({"type": "chat", "text": "/home"})
assert expect("joined")["realm"] == HOME
expect("block_snapshot_cells")
print("chat, gamemode, /home ok")
print("ALL OK")

"""Minimal local Pebble server: enough of the protocol to get the client in-world.

Run:  python _re/server.py
Then: $env:PEBBLE_SERVER = "127.0.0.1:28443"; Pebble.exe
Every frame is logged to _re/captures/server-<ts>.log.
"""
import socket, json, struct, zlib, binascii, threading, datetime, os, secrets, base64, gzip, time, hashlib, re, sqlite3, math, sys, random, bisect, shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mods.private_server.commands import test_realm as test_realm_mod, v as vanish_mod

try:
    from . import accounts, admin_api, book_dimensions, discord_webhook, friends, hub_portals, hub_snowman as hub_snowman_mod, painting_png
    from .block_names import RANGES as BLOCK_RANGES, lookup as lookup_block_name
    from .minecraft_import import _MC_BLOCKS
except ImportError:
    import accounts
    import admin_api
    import book_dimensions
    import discord_webhook
    import friends
    import hub_portals
    import hub_snowman as hub_snowman_mod
    import painting_png
    from block_names import RANGES as BLOCK_RANGES, lookup as lookup_block_name
    from minecraft_import import _MC_BLOCKS

CAP = os.environ.get("PEBBLE_CAPTURE_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "captures")
os.makedirs(CAP, exist_ok=True)
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
LOG = os.path.join(CAP, f"server-{STAMP}.log")
lock = threading.RLock()
CLIENTS = {}
SESSIONS = {}
TELEPORT_REQUESTS = {}
SIM_REALMS = {}
PENDING_LEAVES = {}
STATE = os.environ.get("PEBBLE_STATE_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")
os.makedirs(STATE, exist_ok=True)
FRIEND_STORE = friends.FriendStore(os.path.join(STATE, "friends.sqlite3"))
PAINTINGS_PATH = os.path.join(STATE, "paintings.json")


def _valid_painting_id(value):
    return (isinstance(value, list) and len(value) == 16
            and all(type(v) is int and 0 <= v <= 255 for v in value))


def _normalize_painting_realm(realm):
    if not isinstance(realm, dict):
        return {"kind": "hall"}
    kind = realm.get("kind")
    if kind == "hall":
        return {"kind": "hall"}
    if kind == "home" and isinstance(realm.get("owner"), str):
        return {"kind": "home", "owner": realm["owner"]}
    if kind == "dimension" and isinstance(realm.get("key"), str):
        return {"kind": "dimension", "key": realm["key"]}
    return {"kind": "hall"}


PAINTING_PALETTE_PREFIX = "zlib:"


def _encode_painting_palette(palette):
    raw = bytes(palette)
    return PAINTING_PALETTE_PREFIX + base64.b64encode(zlib.compress(raw, 9)).decode("ascii")


def _decode_painting_palette(palette):
    if isinstance(palette, str) and palette.startswith(PAINTING_PALETTE_PREFIX):
        raw = zlib.decompress(base64.b64decode(palette[len(PAINTING_PALETTE_PREFIX):]))
        return list(raw)
    return palette


def _valid_painting_draft(draft):
    if not isinstance(draft, dict):
        return False
    dims = draft.get("dimensions")
    palette = draft.get("palette")
    if not (isinstance(dims, list) and len(dims) == 2
            and all(type(v) is int and 1 <= v <= 16 for v in dims)):
        return False
    if not (isinstance(palette, list) and 0 < len(palette) <= 65536
            and all(type(v) is int and 0 <= v <= 255 for v in palette)):
        return False
    if "title" in draft and not isinstance(draft["title"], str):
        return False
    try:
        json.dumps(draft)
    except (TypeError, ValueError):
        return False
    return True


def load_paintings():
    try:
        with open(PAINTINGS_PATH, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    seen = set()
    if isinstance(raw, list):
        for p in raw:
            if not (isinstance(p, dict) and _valid_painting_id(p.get("id"))
                    and isinstance(p.get("author"), str)):
                continue
            draft = p.get("draft")
            if isinstance(draft, dict) and "palette" in draft:
                try:
                    palette = _decode_painting_palette(draft["palette"])
                except (ValueError, TypeError, zlib.error, binascii.Error):
                    continue
                if isinstance(palette, list) and palette is not draft["palette"]:
                    draft = dict(draft)
                    draft["palette"] = palette
            if not _valid_painting_draft(draft):
                continue
            key = bytes(p["id"]).hex()
            if key not in seen:
                seen.add(key)
                out.append({"id": p["id"], "author": p["author"], "draft": draft,
                            "realm": _normalize_painting_realm(p.get("realm"))})
    return out


PAINTINGS = load_paintings()
PAINTINGS_BY_ID = {bytes(p["id"]).hex(): p for p in PAINTINGS}


def save_paintings():
    encoded = []
    for p in PAINTINGS:
        draft = p["draft"]
        if isinstance(draft, dict) and isinstance(draft.get("palette"), list):
            draft = dict(draft)
            draft["palette"] = _encode_painting_palette(draft["palette"])
        encoded.append({"id": p["id"], "author": p["author"], "draft": draft,
                        "realm": _normalize_painting_realm(p.get("realm"))})
    tmp = PAINTINGS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(encoded, f, separators=(",", ":"))
    os.replace(tmp, PAINTINGS_PATH)


AUCTION_PATH = os.path.join(STATE, "auction.json")
AUCTION_MAX_LISTINGS = 8
AUCTION_MAX_HOURS = 168


def _valid_auction_id(value):
    return (isinstance(value, list) and len(value) == 16
            and all(type(v) is int and 0 <= v <= 255 for v in value))


def _normalize_auction_item(raw, allow_empty=False):
    if raw is None and allow_empty:
        return None
    if not isinstance(raw, dict):
        return None
    item_id, count = raw.get("id"), raw.get("n")
    if type(item_id) is not int or not 0 <= item_id <= 65535:
        return None
    if type(count) is not int or not 0 <= count <= 65535:
        return None
    if not allow_empty and count < 1:
        return None
    numbers = []
    for key, default in (("data", 0), ("trim", 0), ("mat", 0),
                         ("surface_style", 0)):
        value = raw.get(key, default)
        if type(value) is not int or not 0 <= value <= 2**32 - 1:
            return None
        numbers.append(value)
    armor = raw.get("armor_style")
    if armor is not None and (type(armor) is not int or armor < 0):
        return None
    cosmetic = raw.get("cosmetic")
    if cosmetic is not None and (type(cosmetic) is not int or cosmetic < 0):
        return None
    item = {"id": item_id, "n": count, "data": numbers[0],
            "trim": numbers[1], "mat": numbers[2], "armor_style": armor,
            "surface_style": numbers[3]}
    if cosmetic is not None:
        item["cosmetic"] = cosmetic
    return item


def load_auction():
    try:
        with open(AUCTION_PATH, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        raw = {}
    lots, receipts = [], []
    if isinstance(raw, dict):
        for entry in raw.get("lots", []) if isinstance(raw.get("lots"), list) else []:
            if not isinstance(entry, dict):
                continue
            item = _normalize_auction_item(entry.get("item"))
            price, ends = entry.get("price"), entry.get("ends")
            if (not _valid_auction_id(entry.get("id"))
                    or not isinstance(entry.get("seller_id"), str)
                    or not isinstance(entry.get("seller"), str)
                    or item is None or type(price) is not int or price < 1
                    or type(ends) is not int):
                continue
            order_id = entry.get("order_id")
            lots.append({"id": list(entry["id"]),
                         "order_id": list(order_id) if _valid_auction_id(order_id) else list(entry["id"]),
                         "seller_id": entry["seller_id"],
                         "seller": entry["seller"], "item": item,
                         "price": price, "ends": ends})
        for entry in raw.get("receipts", []) if isinstance(raw.get("receipts"), list) else []:
            if not isinstance(entry, dict):
                continue
            raw_item = entry.get("item")
            item = _normalize_auction_item(raw_item, allow_empty=True)
            coins = entry.get("coins", 0)
            if (not _valid_auction_id(entry.get("id"))
                    or not isinstance(entry.get("owner"), str)
                    or (raw_item is not None and item is None)
                    or type(coins) is not int or coins < 0):
                continue
            receipts.append({"id": list(entry["id"]),
                             "owner": entry["owner"], "item": item,
                             "coins": coins})
    return {"lots": lots, "receipts": receipts}


AUCTION = load_auction()


def save_auction():
    tmp = AUCTION_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(AUCTION, f, separators=(",", ":"))
    os.replace(tmp, AUCTION_PATH)


def expire_auction_lots(now):
    """Move ended listings into their seller's receipts (lock held)."""
    changed = False
    kept = []
    for lot in AUCTION["lots"]:
        if lot["ends"] <= now:
            AUCTION["receipts"].append({
                "id": list(lot["id"]), "owner": lot["seller_id"],
                "item": dict(lot["item"]) if lot["item"] is not None else None, "coins": 0})
            changed = True
        else:
            kept.append(lot)
    if changed:
        AUCTION["lots"] = kept
        save_auction()


def auction_board_for(ident):
    now = int(time.time())
    with lock:
        expire_auction_lots(now)
        lots = [{"id": list(lot["id"]), "seller": lot["seller"],
                 "item": dict(lot["item"]), "price": lot["price"],
                 "ends": lot["ends"], "mine": lot["seller_id"] == ident}
                for lot in AUCTION["lots"]]
        receipts = [{"id": list(receipt["id"]),
                     "item": dict(receipt["item"]) if receipt["item"] is not None else None,
                     "coins": receipt["coins"]}
                    for receipt in AUCTION["receipts"]
                    if receipt["owner"] == ident]
    return {"type": "auction_board", "now": now, "lots": lots,
            "receipts": receipts}


def broadcast_auction():
    with lock:
        targets = [(ident, CLIENTS.get(ident)) for ident, peer in SESSIONS.items()
                   if peer.get("joined")]
    for ident, sock in targets:
        if sock is None:
            continue
        try:
            send(sock, auction_board_for(ident))
        except OSError:
            pass


def auction_decline(c, order_id, reason):
    try:
        send(c, {"type": "auction_declined", "id": order_id, "reason": reason})
    except OSError:
        pass


def handle_auction_order(c, state, msg):
    order = msg.get("order")
    if not isinstance(order, dict):
        return
    order_id = order.get("id")
    if not _valid_auction_id(order_id):
        return
    action = order.get("action")
    if not isinstance(action, dict):
        auction_decline(c, order_id, "Invalid auction order.")
        return
    kind = action.get("action")
    now = int(time.time())
    result = None
    with lock:
        expire_auction_lots(now)
        if kind == "list":
            item = _normalize_auction_item(action.get("item"))
            price, hours = action.get("price"), action.get("hours")
            if (item is None or type(price) is not int or not 1 <= price <= 10**9
                    or type(hours) is not int or not 1 <= hours <= AUCTION_MAX_HOURS):
                result = ("decline", "Invalid listing.")
            elif any(lot.get("order_id") == order_id for lot in AUCTION["lots"]):
                result = ("board", None)
            else:
                mine = [lot for lot in AUCTION["lots"]
                        if lot["seller_id"] == state["id"]]
                if len(mine) >= AUCTION_MAX_LISTINGS:
                    result = ("decline",
                              f"You can have {AUCTION_MAX_LISTINGS} listings up at once.")
                else:
                    AUCTION["lots"].append({
                        "id": list(os.urandom(16)), "order_id": list(order_id),
                        "seller_id": state["id"],
                        "seller": state["name"], "item": item,
                        # The client renders remaining time as (ends - now) * 20 / 1000
                        # hours, so 50 seconds per listed hour matches the official
                        # server's board values.
                        "price": price, "ends": now + hours * 50})
                    AUCTION["receipts"].append({
                        "id": list(order_id), "owner": state["id"],
                        "item": None, "coins": 0})
                    save_auction()
                    result = ("board", None)
        elif kind == "buy":
            lot_id, price = action.get("lot"), action.get("price")
            if not _valid_auction_id(lot_id) or type(price) is not int or price < 1:
                result = ("decline", "Invalid purchase.")
            elif any(receipt["owner"] == state["id"]
                     and receipt["id"] == order_id
                     for receipt in AUCTION["receipts"]):
                result = ("board", None)
            else:
                lot = next((entry for entry in AUCTION["lots"]
                            if entry["id"] == lot_id), None)
                if lot is None:
                    result = ("decline", "That listing is no longer available.")
                elif lot["seller_id"] == state["id"]:
                    result = ("decline",
                              "That's yours. Take it down on the Sell page.")
                elif lot["price"] != price:
                    result = ("decline", "The price has changed.")
                else:
                    AUCTION["lots"].remove(lot)
                    AUCTION["receipts"].append({
                        "id": list(order_id), "owner": state["id"],
                        "item": dict(lot["item"]), "coins": 0})
                    AUCTION["receipts"].append({
                        "id": list(lot["id"]), "owner": lot["seller_id"],
                        "item": None,
                        "coins": lot["price"]})
                    save_auction()
                    result = ("board", None)
        elif kind == "cancel":
            lot_id = action.get("lot") if _valid_auction_id(action.get("lot")) else action.get("id")
            slot = action.get("slot")
            lot = None
            if _valid_auction_id(lot_id):
                lot = next((entry for entry in AUCTION["lots"]
                            if entry["id"] == lot_id
                            and entry["seller_id"] == state["id"]), None)
            elif type(slot) is int and slot >= 0:
                mine = [entry for entry in AUCTION["lots"]
                        if entry["seller_id"] == state["id"]]
                if slot < len(mine):
                    lot = mine[slot]
            if lot is None:
                if any(receipt["owner"] == state["id"]
                       and (receipt["id"] == order_id
                            or (_valid_auction_id(lot_id) and receipt["id"] == lot_id))
                       for receipt in AUCTION["receipts"]):
                    result = ("board", None)
                else:
                    result = ("decline", "That listing is no longer available.")
            else:
                AUCTION["lots"].remove(lot)
                AUCTION["receipts"].append({
                    "id": list(order_id), "owner": state["id"],
                    "item": dict(lot["item"]), "coins": 0})
                save_auction()
                result = ("board", None)
        else:
            result = ("decline", "Unknown auction action.")
    if result[0] == "decline":
        auction_decline(c, order_id, result[1])
    else:
        broadcast_auction()


def handle_auction_claimed(c, state, msg):
    raw_ids = msg.get("receipts")
    keys = set()
    if isinstance(raw_ids, list):
        for value in raw_ids:
            if _valid_auction_id(value):
                keys.add(bytes(value).hex())
    with lock:
        before = len(AUCTION["receipts"])
        AUCTION["receipts"] = [
            receipt for receipt in AUCTION["receipts"]
            if not (receipt["owner"] == state["id"]
                    and bytes(receipt["id"]).hex() in keys)]
        if len(AUCTION["receipts"]) != before:
            save_auction()
    try:
        send(c, auction_board_for(state["id"]))
    except OSError:
        pass


def wire_painting(painting):
    """Client-facing shared painting record (realm stays server/disk-only)."""
    return {"id": painting["id"], "author": painting["author"],
            "draft": painting["draft"]}


def notify_painting_discord(painting):
    """Best-effort PNG export of a newly published painting to the webhook."""
    webhook = globals().get("DISCORD_WEBHOOK")
    if not webhook or not getattr(webhook, "paintings", True):
        return
    try:
        png = painting_png.painting_to_fitted_png(painting, 512)
    except Exception as exc:
        log(f"  painting PNG export failed: {exc!r}")
        return
    draft = painting.get("draft") or {}
    title = str(draft.get("title") or "").strip()
    author = painting.get("author") or "Unknown"
    dims = draft.get("dimensions") or [0, 0]
    label = f'"{title}"' if title else "an untitled painting"
    try:
        size = f"{int(dims[0]) * 16}x{int(dims[1]) * 16}"
    except (TypeError, ValueError, IndexError):
        size = "?"
    filename = "painting-" + bytes(painting["id"]).hex()[:12] + ".png"
    thread_name = title or f"Untitled painting by {author}"
    webhook.submit_image(f"**{author}** published {label} ({size})",
                         filename, png, thread_name=thread_name)


def make_shared_painting(raw, state, realm=None):
    if not isinstance(raw, dict):
        return None
    if isinstance(raw.get("draft"), dict):
        draft = raw["draft"]
        author = raw.get("author")
        if not isinstance(author, str) or not author:
            author = state.get("name", "")
        pid = raw.get("id")
        if not _valid_painting_id(pid):
            pid = list(os.urandom(16))
    else:
        draft = raw
        author = state.get("name", "")
        pid = list(os.urandom(16))
    if not _valid_painting_draft(draft):
        return None
    return {"id": list(pid), "author": author, "draft": draft,
            "realm": _normalize_painting_realm(realm if realm is not None else state.get("realm"))}
# Legacy identity and seed belong to local state, not the public source tree.
# Missing configuration permits fresh worlds but must not silently regenerate
# an existing legacy world whose seed is unknown.
LEGACY_CONFIG = os.environ.get("PEBBLE_LEGACY_CONFIG", os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "private-legacy.json"))
try:
    with open(LEGACY_CONFIG, encoding="utf-8") as f:
        legacy_config = json.load(f)
except FileNotFoundError:
    legacy_config = {}
if not isinstance(legacy_config, dict):
    raise ValueError("invalid private legacy configuration")
FIXED = legacy_config.get("player_id", "00000000000000000000000000000002")
LEGACY_HOME_SEED = legacy_config.get("home_seed")
if (not isinstance(FIXED, str) or not re.fullmatch(r"[0-9a-f]{32}", FIXED)
        or (LEGACY_HOME_SEED is not None and
            (type(LEGACY_HOME_SEED) is not int or not 0 <= LEGACY_HOME_SEED < 2**64))):
    raise ValueError("invalid private legacy identity or seed")
SECOND_TEST_ID = "00000000000000000000000000000001"
MODES = ("survival", "creative", "spectator")
PORT = int(os.environ.get("PEBBLE_PORT", "28443"))
# Stock clients gate /tpa on a mirror capability byte (1207: client+0x3bc0,
# 1602: client+0x8568) OR inventory item 500 (Magic Mirror). The 1602 client
# sends PBFRTV\0\x03 and the +1 pong sets 0x8568, so this injection is mostly
# a 1207/fallback path; keep it for saved stock profiles and disable with
# PEBBLE_GUEST_MIRROR=0.
GUEST_MIRROR = os.environ.get("PEBBLE_GUEST_MIRROR", "1") == "1"
# welcome.mirror is advertised for protocol compatibility, but it does not set
# the client's /tpa capability byte.
SERVER_MIRROR = os.environ.get("PEBBLE_SERVER_MIRROR", "1") == "1"
# Answer get_shared_books with shared_book frames. OFF by default: a
# destination the 2103 client was not told about (or does not expect where it
# is) makes it drop the connection (2026-12-23). When ON the destination is
# announced with dimension_added before its first shared_book.
SHARED_BOOKS_ENABLED = os.environ.get("PEBBLE_SHARED_BOOKS", "0") == "1"
# Wire terrain version. The official server sends 33 for every realm in the
# Dec-18/Dec-20 captures (older captures used 8, 9, 2, 4, 5 and 6); 33 is the
# current version, so newly created Homes and dimensions use it. A world keeps
# the version it was generated with: pre-terrain Homes stay at 8.
# PEBBLE_WORLD_VERSION overrides it for NEW worlds: a 2001 client writes 39.
DEFAULT_TERRAIN = 33
_configured_terrain = os.environ.get("PEBBLE_WORLD_VERSION", "").strip()
if _configured_terrain:
    try:
        DEFAULT_TERRAIN = int(_configured_terrain)
    except ValueError:
        DEFAULT_TERRAIN = 33
if not 1 <= DEFAULT_TERRAIN <= 255:
    DEFAULT_TERRAIN = 33
LEGACY_TERRAIN = 8
# First client build that generates terrain version 39.
BUILD_2001 = 2026122001
# Build 2026122103. Its wire vocabulary is byte-for-byte the 2001 vocabulary
# (same 190 ServerMessage tags in the same order, same ClientMessage tags,
# same field tables, same save struct counts; see
# docs/builds/2103/protocol-formats-saves.md), so it needs no new frame
# shapes. This constant only selects the per-build logging/decision path.
BUILD_2103 = 2026122103


def wire_terrain(terrain, state):
    """Clamp a world version to what the session's client build can generate.

    A 1602 client only knows up to 33, so a world created by a 2001 client
    (39) must not be announced to it as 39. Unknown builds are left alone.
    """
    if terrain is None:
        return None
    build = (state or {}).get("build")
    if type(build) is int and build < BUILD_2001:
        return min(terrain, 33)
    return terrain


def wire_terrain_id(terrain, viewer_id):
    return wire_terrain(terrain, SESSIONS.get(viewer_id) if viewer_id else None)


# Build-2001 client vocabulary. This server has no feature behind most of
# these, and the 2001 reply shapes are only partly re-derived yet, so each
# frame gets an explicit, logged decision instead of the generic
# "(unhandled ...)" line:
#   notify     - a pure client notification; no reply is expected
#   request    - a request whose exact 2001 reply shape is not established;
#                never answered with a guessed frame (a malformed reply can
#                be fatal, an unanswered one is retried)
#   persisted  - a notification that changes world state we already store
NEW_2001_MESSAGES = {
    "operator": "request",
    "get_market": "request",
    "pantry_stock": "request",
    "fair_clay": "notify",
    "fetch_work": "request",
    "open_work": "request",
    "create_traveler": "request",
    "send_work": "request",
    "publish_work": "request",
    "fetch_painting": "request",
    "fetch_book": "request",
    "fetch_letter": "request",
    "reset_profile_scoped": "request",
    "get_homes": "request",
    "switch_home": "request",
    "make_home": "request",
    "mailbox": "request",
    "op_teleport_player": "request",
    "op_give": "request",
    "op_new_dimension": "request",
    "op_samples": "request",
    "op_heal": "request",
    "op_clear": "request",
    "op_where": "request",
    "op_summon": "request",
    "op_inv": "request",
    "op_inv_set": "request",
    "op_inv_show": "request",
    "player_lead": "notify",
    "portal_shot": "notify",
    "fish_cast": "request",
    "fish_hook": "request",
    "fish_reel": "request",
    "take_built_picture": "persisted",
    "edit_built_prop": "persisted",
    "break_realm_prop": "persisted",
    "hitch_creature": "notify",
    "dungeon_floor": "notify",
    # Not in the 40-type static list but sent by the live 2001 client.
    "block_motion": "notify",
}

# The 2001 `homes` reply payload (ServerMessage::Homes { list: List }).
# `list` is NOT a bare array: the 2001 client deserializes it as a serde
# struct named List with five required fields, matched by name in the
# 2001 binary's List deserializer sub_141045fb0 (its only caller is the
# Homes arm):
#   active: u32      - world id of the active home (the homes menu compares
#                      it with each entry's `world` to label a row "Active")
#   worlds: [Entry]  - the homes, Entry { world: u32,
#                      kind: "first" | "old" | "extra", locked: bool }
#   slots: u32       - home capacity ("Create" is offered while used < slots)
#   used: u32        - number of homes in use
#   test: bool       - in a test realm
# An empty JSON array fails with "invalid length 0, expected struct List
# with 5 elements" and the client drops the connection, gives up after its
# reconnects and shows "Lost connection to the server".
HOME_WORLD_ID = 1


def homes_list():
    """The `list` field of the `homes` frame for one Home per player.

    `world` is the opaque u32 token the client echoes back in
    `switch_home { world }`; our server maps it to the player's Home realm.
    """
    return {"active": HOME_WORLD_ID,
            "worlds": [{"world": HOME_WORLD_ID, "kind": "first", "locked": False}],
            "slots": 1, "used": 1, "test": False}
UNTAGGED_CHAT_MODE = os.environ.get("PEBBLE_UNTAGGED_CHAT", "world").strip().lower()
if UNTAGGED_CHAT_MODE not in ("world", "global", "error"):
    UNTAGGED_CHAT_MODE = "world"
NOTICE_TEST = os.environ.get("PEBBLE_NOTICE_TEST") == "1"
# Sync-fix isolation toggles: each can be disabled independently so a new
# client build can be tested with the corresponding server-side workaround
# isolated out. PEBBLE_SYNC_SIM remains the legacy master switch for mob/sim.
# Keep pickup sync fixes enabled by default: 1602 network sync is still flaky,
# so PBGRND +1 and take_ground_item partial/idempotent handling stay in as
# permanent improvements; set PEBBLE_SYNC_PICKUP=0 only for isolation tests.
SYNC_PICKUP = os.environ.get("PEBBLE_SYNC_PICKUP", "1") != "0"
SYNC_PITCH = os.environ.get("PEBBLE_SYNC_PITCH", "1") != "0"
SYNC_MOB = os.environ.get("PEBBLE_SYNC_MOB", "1") != "0"
SYNC_SIM = os.environ.get("PEBBLE_SYNC_SIM", "1") != "0" and SYNC_MOB
# Pose relay rates in Hz: the server keeps only the latest pose of each player
# and flushes a batched snapshot at the moving rate while a player moves and at
# the idle rate otherwise. 0 disables the throttle (every pose relayed, the old
# 20 Hz behaviour); 20 keeps the old cadence selectable.
def _pose_rate(name, default):
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"invalid {name}") from None
    if not math.isfinite(value) or not 0 <= value <= 60:
        raise ValueError(f"invalid {name}")
    return value

POSE_MOVING_HZ = _pose_rate("PEBBLE_POSE_MOVING_HZ", 5.0)
POSE_IDLE_HZ = _pose_rate("PEBBLE_POSE_IDLE_HZ", 1.0)
DAY_LOCK_DEFAULT = os.environ.get("PEBBLE_DAY_LOCK", "1") != "0"
DAY_TIME = 1000.0
DAY_LOCK_INTERVAL = 120.0
PVP_ENABLED = os.environ.get("PEBBLE_PVP", "1") != "0"
PRIVATE_VANISH = os.environ.get("PEBBLE_MOD_PRIVATE_VANISH") == "1"
TEST_REALM = os.environ.get("PEBBLE_MOD_TEST_REALM") == "1"
JOIN_NOTICE = os.environ.get("PEBBLE_JOIN_NOTICE", "lightgray").strip().lower()
JOIN_NOTICE_COLOR = os.environ.get("PEBBLE_JOIN_NOTICE_COLOR", "7").strip().lower()
if len(JOIN_NOTICE_COLOR) != 1 or JOIN_NOTICE_COLOR not in "0123456789abcdef":
    JOIN_NOTICE_COLOR = "7"
JOIN_NOTICE_DELAY = float(os.environ.get("PEBBLE_JOIN_NOTICE_DELAY", "3"))
if not math.isfinite(JOIN_NOTICE_DELAY) or not 0 <= JOIN_NOTICE_DELAY <= 600:
    raise ValueError("invalid join notice delay")
# Command replies (`.hub`, `.home`, `.seed`, `/tp`, WorldEdit, ...) are
# head-less local command lines by default: an error frame carrying the
# chat-notice marker, printed by the clientside mod like native output.
COMMAND_NOTICE = os.environ.get("PEBBLE_COMMAND_NOTICE", "local").strip().lower()
if COMMAND_NOTICE not in ("cheats", "styled", "error"):
    COMMAND_NOTICE = "local"
COMMAND_NOTICE_COLOR = os.environ.get("PEBBLE_COMMAND_NOTICE_COLOR", "7").strip().lower()
if len(COMMAND_NOTICE_COLOR) != 1 or COMMAND_NOTICE_COLOR not in "0123456789abcdef":
    COMMAND_NOTICE_COLOR = "7"
NOTICE_GRACE = float(os.environ.get("PEBBLE_NOTICE_GRACE_SECONDS", "5"))
if not math.isfinite(NOTICE_GRACE) or not 0 <= NOTICE_GRACE <= 600:
    raise ValueError("invalid server leave notice delay")
SERVER_GREETING = os.environ.get("PEBBLE_SERVER_GREETING", "1") != "0"
GREETING_COLOR = os.environ.get("PEBBLE_GREETING_COLOR", "1").strip().lower()
if len(GREETING_COLOR) != 1 or GREETING_COLOR not in "0123456789abcdef":
    GREETING_COLOR = "1"
GRADIENT_STYLES = {"pebble": 2, "blue_cyan": 3, "sunset": 4, "emerald": 5, "red_gold": 6}
STYLED_CHAT_STYLES = ("plain", "gold", *GRADIENT_STYLES)
GREETING_STYLE = os.environ.get("PEBBLE_GREETING_STYLE", "blue_cyan").strip().lower()
if GREETING_STYLE not in STYLED_CHAT_STYLES:
    GREETING_STYLE = "blue_cyan"
# Per-account greeting window (C# parity: greetingRepeatSeconds): a reconnect
# inside it gets no greeting, an account unseen for longer gets a new one.
GREETING_REPEAT = float(os.environ.get("PEBBLE_GREETING_REPEAT_SECONDS", "1800"))
if not math.isfinite(GREETING_REPEAT) or not 0 <= GREETING_REPEAT <= 86400:
    raise ValueError("invalid greeting repeat window")
GREETED_AT = {}
ACCOUNT_DB = os.environ.get("PEBBLE_ACCOUNT_DB")
HUB_PORTAL_INTERVAL = float(os.environ.get("PEBBLE_HUB_PORTAL_INTERVAL", str(hub_portals.DEFAULT_INTERVAL)))
# home_size on joined: parity with the official server, which always sends
# "streamed". Empty or "none" omits the field.
HOME_SIZE = os.environ.get("PEBBLE_HOME_SIZE", "streamed").strip().lower()
if HOME_SIZE in ("", "none"):
    HOME_SIZE = None
elif HOME_SIZE not in ("legacy", "wide", "streamed"):
    raise SystemExit("PEBBLE_HOME_SIZE must be legacy, wide, streamed, none or empty")
if not math.isfinite(HUB_PORTAL_INTERVAL) or HUB_PORTAL_INTERVAL < 0:
    raise ValueError("invalid hub portal interval")
HUB_PORTALS_ENABLED = HUB_PORTAL_INTERVAL > 0
HUB_ROTATION = None
HUB_DIMENSIONS = {}

def _home_portal_box(name, default):
    raw = os.environ.get(name, default)
    try:
        parts = [float(part) for part in str(raw).split(",")]
    except ValueError:
        raise SystemExit(f"{name} must be x,y,z")
    if len(parts) != 3 or not all(math.isfinite(part) for part in parts):
        raise SystemExit(f"{name} must be three finite numbers")
    return parts

# Feet-position box of the Hall Home portal. The 1602 client enters Home when
# the feet are inside the portal stand block at (64,65,64) (observed joins at
# ~64.5,65.5,64.5); the stand at (67,64,64) is another portal. Min is inclusive,
# max exclusive, so the defaults cover exactly that block.
HOME_PORTAL_MIN = _home_portal_box("PEBBLE_HOME_PORTAL_MIN", "64,65,64")
HOME_PORTAL_MAX = _home_portal_box("PEBBLE_HOME_PORTAL_MAX", "65,66,65")
if any(low >= high for low, high in zip(HOME_PORTAL_MIN, HOME_PORTAL_MAX)):
    raise SystemExit("PEBBLE_HOME_PORTAL_MIN must be below PEBBLE_HOME_PORTAL_MAX")

def in_home_portal(pos):
    if not isinstance(pos, list) or len(pos) < 3:
        return False
    try:
        return all(low <= pos[i] < high
                   for i, (low, high) in enumerate(zip(HOME_PORTAL_MIN, HOME_PORTAL_MAX)))
    except TypeError:
        return False
ADMIN_NAMES = {name.strip().casefold() for name in os.environ.get("PEBBLE_ADMIN_USERS", "").split(",") if name.strip()}
# Runtime operator grants from the admin API: in-memory only, forgotten on
# restart (the profile/env admin list is the durable source).
ADMIN_GRANTS = set()
PEBBLE_STYLE_NAMES = {name.strip().casefold() for name in os.environ.get("PEBBLE_PEBBLE_STYLE_USERS", "").split(",") if name.strip()}

def load_reference_capture():
    """Use only public world/shop records from an optional private recording.

    Never replay account credentials, profiles, player lists, or purchases.
    """
    path = os.environ.get("PEBBLE_REFERENCE_CAPTURE", os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "captures", "session-20261213-041729.jsonl"))
    dimensions, featured, books, products, observed = {}, [], {}, [], {}
    if not path or not os.path.isfile(path):
        return dimensions, featured, books, products
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                record = json.loads(line)
                if record.get("dir") != "S>C":
                    continue
                msg = json.loads(base64.b64decode(record["b64"]))
                t = msg.get("type")
                if t in ("dimension_directory", "dimension_entries"):
                    for info in msg.get("dimensions", []):
                        if isinstance(info, dict) and isinstance(info.get("key"), str):
                            dimensions[info["key"]] = info
                            if t == "dimension_directory" and info["key"] not in featured:
                                featured.append(info["key"])
                elif t == "shared_book":
                    book = msg.get("book", {})
                    dest = book.get("destination", {})
                    if isinstance(dest, dict) and isinstance(dest.get("key"), str):
                        dimensions.setdefault(dest["key"], dest)
                        books[dest["key"]] = book
                elif t == "shop_state" and not products:
                    products = msg.get("view", {}).get("products", [])
                elif t == "joined" and msg.get("realm", {}).get("kind") == "dimension":
                    key = msg["realm"].get("key")
                    if isinstance(key, str):
                        info = observed.setdefault(key, {})
                        for field in ("seed", "terrain"):
                            if field in msg:
                                info[field] = msg[field]
            except (ValueError, TypeError, KeyError):
                continue
    for key, fields in observed.items():
        dimensions.setdefault(key, {"key": key, "title": key}).update(fields)
    return dimensions, featured, books, products

REFERENCE_DIMENSIONS, FEATURED_DIMENSIONS, SHARED_BOOKS, SHOP_PRODUCTS = load_reference_capture()
if not SHOP_PRODUCTS:
    # Public product metadata; transaction and grant semantics are not yet known.
    SHOP_PRODUCTS = [
        {"id": ident, "name": name, "cost": cost, "item": item, "n": count,
         "bundle": False, "items": [item], "names": [name], "group": group, "new": seasonal}
        for ident, name, cost, item, count, group, seasonal in (
            ("santa_hat", "Santa Hat", 200, "cosmetic:santa_hat", 1, "Christmas", True),
            ("reindeer_antlers", "Reindeer Antlers", 200, "cosmetic:reindeer_antlers", 1, "Christmas", True),
            ("wizard_hat", "Wizard Hat", 150, "cosmetic:wizard_hat", 1, "Hats", False),
            ("snowman_hat", "Snowman Hat", 150, "cosmetic:snowman_hat", 1, "Snowman", False),
            ("christmas_bed", "Christmas Bed", 200, "item:christmas_bed", 1, "Christmas Blocks", True),
            ("christmas_tree", "Christmas Tree", 250, "item:christmas_tree", 1, "Christmas Blocks", True),
        )
    ]
def player_id(name):
    # Guest names are not authenticated; this is only for local test isolation.
    if name.casefold() == os.environ.get("PEBBLE_LEGACY_PLAYER", "OfflineTest").casefold():
        return FIXED
    if name.casefold() == "offlinetest2":
        return SECOND_TEST_ID
    return hashlib.sha256(("pebble-local-guest:" + name.casefold()).encode()).hexdigest()[:32]

def player_path(ident):
    return os.path.join(STATE, "player.json" if ident == FIXED else f"player-{ident}.json")

def is_new_player(ident):
    """True when this identity has no saved player, progress or home edits yet."""
    home_key = "home:" + ident
    return not (os.path.isfile(player_path(ident))
                or os.path.isfile(progress_path(ident))
                or os.path.isfile(edits_path(home_key))
                or os.path.isfile(legacy_edits_path(home_key)))

def load_player(ident):
    try:
        d = json.load(open(player_path(ident), encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def save_player(ident, p):
    tmp = player_path(ident) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(p, f)
    os.replace(tmp, player_path(ident))

# ---- supporter ("premium" / Ko-fi) ----------------------------------------
# Shapes proven from the 2103 client (docs/builds/2103/supporter-packets.md):
# `tier_cape.cape` is a TierCape enum with exactly two variants, `early_days`
# and `pebble` (serde variant table 0x142e2c8d0 - there is NO gold tier cape);
# `supporter_reward` is the frame that sets the client's supporter state
# (handler 0x1403dae4a -> [client+0xc952] = 1) which the kofi_reward tick
# (0x140407110) uses to apply the gold cape pigment and the reward items; the
# gold chat name is the `name_styles` style `gold` (NameStyle is
# plain/gold/pebble). `shop_grants` is NOT sent: the grant element is a
# ShopGrant the client resolves against the shop vocabulary, and a raw
# `{"item": ..., "n": ...}` grant makes the client drop and reconnect.
SUPPORTERS_PATH = os.path.join(STATE, "supporters.json")
# tier -> (tier cape or None, send supporter_reward)
SUPPORTER_TIERS = {
    "supporter": (None, True),
    "early_days": ("early_days", False),
    "pebble": ("pebble", False),
    "all": ("pebble", True),
}

def load_supporters():
    try:
        with open(SUPPORTERS_PATH, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}

def save_supporters(d):
    tmp = SUPPORTERS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, SUPPORTERS_PATH)

def persist_supporter(ident, record):
    with lock:
        all_records = load_supporters()
        if record is None:
            all_records.pop(ident, None)
        else:
            all_records[ident] = record
        save_supporters(all_records)

def send_supporter_frames(c, state, grants=True):
    """The supporter frames our server sends, from the per-account record.

    `tier_cape` is presentation (a TierCape enum value, re-sent on every join);
    `supporter_reward` sets the client's supporter state and is also re-sent on
    every join because a fresh client process starts with the flag clear.
    The `grants` argument is kept for callers; no `shop_grants` is sent.
    """
    record = state.get("supporter")
    if not isinstance(record, dict):
        return
    cape, reward = SUPPORTER_TIERS.get(record.get("tier"), SUPPORTER_TIERS["supporter"])
    cape = record.get("cape") if record.get("cape") in ("early_days", "pebble") else cape
    if cape:
        send(c, {"type": "tier_cape", "cape": cape})
    if reward:
        send(c, {"type": "supporter_reward"})

def grant_supporter(c, state, tier):
    if tier not in SUPPORTER_TIERS:
        tier = "supporter"
    cape, _reward = SUPPORTER_TIERS[tier]
    record = {"tier": tier, "cape": cape,
              "since": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    state["supporter"] = record
    send_supporter_frames(c, state, grants=True)
    broadcast_roster()

def revoke_supporter(state):
    state["supporter"] = None
    broadcast_roster()

def supporter_raw_command(c, state, parts, arg_text):
    """`.supporterraw <player> <json>` - debug: send one exact frame to a player.

    Admin-only; used to prove each supporter frame alone on a throwaway client.
    """
    if not is_admin(state):
        command_notice(c, state, "That command is admin-only.")
        return
    bits = arg_text.split(None, 1)
    if len(parts) < 3 or len(bits) < 2:
        command_notice(c, state, "use .supporterraw <player> <json frame>")
        return
    target_name, payload = parts[1], bits[1]
    try:
        frame = json.loads(payload)
    except ValueError as exc:
        command_notice(c, state, f"bad json: {exc}")
        return
    if not isinstance(frame, dict) or not frame.get("type"):
        command_notice(c, state, "frame needs a type")
        return
    with lock:
        target = next((s for s in SESSIONS.values()
                       if str(s.get("name", "")).casefold() == target_name.casefold()), None)
        conn = CLIENTS.get(target.get("id")) if target else None
    if target is None:
        command_notice(c, state, f"No player named {target_name}.")
        return
    if conn is None:
        command_notice(c, state, f"{target.get('name')} is not connected.")
        return
    send(conn, frame)
    command_notice(c, state, f"Sent {frame.get('type')} to {target.get('name')}.")


def supporter_command(c, state, parts, arg_text):
    if not is_admin(state):
        command_notice(c, state, "That command is admin-only.")
        return
    if len(parts) == 1 or (len(parts) >= 2 and parts[1] in ("list", "ls")):
        lines = []
        with lock:
            peers = {s.get("id"): s for s in SESSIONS.values()}
        for ident, record in sorted(load_supporters().items()):
            if not isinstance(record, dict):
                continue
            name = (peers.get(ident) or {}).get("name") or ident
            lines.append(f"{name}: {record.get('tier')} since {str(record.get('since'))[:10]}")
        command_notice(c, state, "\n".join(lines) if lines else "No supporters.")
        return
    revoke = parts[1] in ("off", "remove", "revoke") or (
        len(parts) >= 3 and parts[2] in ("off", "remove", "revoke"))
    if revoke:
        target_name = parts[2] if parts[1] in ("off", "remove", "revoke") else parts[1]
    else:
        target_name = parts[1]
    with lock:
        target = next((s for s in SESSIONS.values()
                       if str(s.get("name", "")).casefold() == target_name.casefold()), None)
    if target is None:
        command_notice(c, state, f"No player named {target_name}.")
        return
    if revoke:
        revoke_supporter(target)
        persist_supporter(target["id"], None)
        command_notice(c, state, f"Supporter off for {target['name']}.")
        return
    tier = parts[2] if len(parts) >= 3 else "supporter"
    if tier not in SUPPORTER_TIERS:
        command_notice(c, state, f"Unknown tier '{tier}'. Tiers: {', '.join(SUPPORTER_TIERS)}.")
        return
    grant_supporter(c, target, tier)
    persist_supporter(target["id"], target["supporter"])
    command_notice(c, state, f"Gave {tier} supporter to {target['name']}.")


# Last realm per account, kept in player.json (survives restarts) with an
# in-process cache so a realm bounce costs no file read.
LAST_REALM_CACHE = {}

def last_realm(ident):
    if not ident:
        return None
    with lock:
        if ident in LAST_REALM_CACHE:
            return LAST_REALM_CACHE[ident]
        value = load_player(ident).get("last_realm")
        value = value if isinstance(value, str) and value else None
        LAST_REALM_CACHE[ident] = value
        return value

def remember_last_realm(ident, realm):
    if not ident or not isinstance(realm, dict):
        return
    key = realm_key(realm)
    with lock:
        if LAST_REALM_CACHE.get(ident) == key:
            return
        LAST_REALM_CACHE[ident] = key
        record = load_player(ident)
        record["last_realm"] = key
        save_player(ident, record)

def valid_look(value):
    return type(value) is int and 0 <= value < 2**32

def look_path(ident):
    return os.path.join(STATE, f"look-{ident}.json")

def load_look(ident):
    try:
        with open(look_path(ident), encoding="utf-8") as f:
            value = json.load(f).get("look")
        return value if valid_look(value) else None
    except (OSError, ValueError, AttributeError):
        return None

def remember_look(state, value):
    """Cache only the connection's own reported appearance."""
    if not valid_look(value):
        return
    with lock:
        if state.get("look") == value:
            return
        state["look"] = value
        try:
            path = look_path(state["id"])
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"look": value}, f)
            os.replace(path + ".tmp", path)
        except OSError as exc:
            log(f"appearance save unavailable: {exc!r}")

def load_published_head_look(ident):
    try:
        with open(os.path.join(STATE, f"head-look-{ident}.json"), encoding="utf-8") as f:
            value = json.load(f).get("look")
        return value if valid_look(value) else None
    except (OSError, ValueError, AttributeError):
        return None

def publish_head_look(state, value):
    if not valid_look(value):
        return
    with lock:
        remember_look(state, value)
        state["published_head_look"] = value
        path = os.path.join(STATE, f"head-look-{state['id']}.json")
        try:
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"look": value}, f)
            os.replace(path + ".tmp", path)
        except OSError as exc:
            log(f"published head look save unavailable: {exc!r}")

def valid_outfit(outfit):
    """Accept the captured outfit fields before relaying to other clients."""
    if not isinstance(outfit, dict) or not valid_look(outfit.get("look")):
        return False
    if set(outfit) - {"look", "held", "armor", "shield", "shield_out", "back", "left"}:
        return False
    for field in ("left", "shield_out"):
        if field in outfit and type(outfit[field]) is not bool:
            return False
    def valid_item(item):
        return (isinstance(item, dict) and not set(item) - {"id", "mat", "trim", "data"}
                and all(type(v) is int and 0 <= v < (2**16 if k == "id" else 2**32)
                        for k, v in item.items()))
    for field in ("held", "shield", "back"):
        if field in outfit and not valid_item(outfit[field]):
            return False
    if "armor" in outfit:
        armor = outfit["armor"]
        if not isinstance(armor, list) or len(armor) != 4 or not all(valid_item(x) for x in armor):
            return False
    return True

CREATIVE_HOME_PREFIX = "flat-"
# Ground top matches the Hall's y=64 walking level; layers are (y, block id).
CREATIVE_HOME_GROUND = 64
CREATIVE_HOME_LAYERS = ((58, 9), (59, 1), (60, 1), (61, 1), (62, 3), (63, 3), (64, 4))
CREATIVE_HOME_CUSTOM = {
    "kind": "void", "id": "creative-flat", "weight": 0,
    "sky": "#9fc4ff", "fog": "#dfe8ff", "time": "noon", "day_speed": 0,
    "haze": 0, "structures": False, "trees": {"leaves": False},
}


def creative_home_key(ident):
    return CREATIVE_HOME_PREFIX + str(ident)


def creative_home_owner(key):
    if isinstance(key, str) and key.startswith(CREATIVE_HOME_PREFIX):
        owner = key[len(CREATIVE_HOME_PREFIX):]
        if re.fullmatch(r"[0-9a-f]{32}", owner):
            return owner
    return None


def is_creative_home_key(key):
    return creative_home_owner(key) is not None


def creative_home_seed(ident):
    digest = hashlib.sha256(("pebble-creative-home:" + ident).encode()).digest()
    return int.from_bytes(digest[:8], "little")


def creative_home_title(owner, viewer=None):
    if viewer == owner:
        return "Your Creative Home"
    with lock:
        peer = SESSIONS.get(owner)
        name = peer.get("name") if peer else None
    return f"{name}'s Creative Home" if name else "Creative Home"


def creative_home_info(owner, viewer=None):
    """DimensionInfo for one player's Creative Home (flat clientside world)."""
    return {"key": creative_home_key(owner),
            "title": creative_home_title(owner, viewer),
            "seed": creative_home_seed(owner), "terrain": 8,
            "custom": dict(CREATIVE_HOME_CUSTOM)}

def pending_home_seed_path(ident):
    return os.path.join(STATE, f"reset-seed-{ident}.json")


def take_pending_home_seed(ident):
    """Consume the fresh seed a profile reset left for the next login.

    The reset cannot simply write the player file: that would make
    is_new_player() treat the account as returning, while the official server
    hands a reset client the same fresh state a new account starts from."""
    path = pending_home_seed_path(ident)
    try:
        with open(path, encoding="utf-8") as f:
            seed = json.load(f).get("home_seed")
    except (OSError, ValueError, AttributeError):
        return None
    if type(seed) is not int or not 0 <= seed < 2**64:
        return None
    try:
        os.remove(path)
    except OSError:
        pass
    return seed


def home_seed(ident):
    """Persist a per-owner seed without changing existing legacy worlds."""
    if not isinstance(ident, str) or not re.fullmatch(r"[0-9a-f]{32}", ident):
        raise ValueError("invalid home owner")
    with lock:
        player = load_player(ident)
        seed = player.get("home_seed")
        if type(seed) is not int or not 0 <= seed < 2**64:
            pending = take_pending_home_seed(ident)
            if pending is not None:
                # A reset already generated the new world seed; use it instead
                # of the legacy seed of the profile that was just wiped. The
                # fresh Home also uses the current terrain version.
                player["home_seed"] = pending
                player["home_terrain"] = DEFAULT_TERRAIN
                save_player(ident, player)
                return pending
            # Existing profiles were created with the old global seed. Preserve
            # that terrain, rather than silently regenerating their worlds.
            home_key = "home:" + ident
            legacy = ((ident == FIXED and LEGACY_HOME_SEED is not None)
                      or os.path.isfile(progress_path(ident))
                      or os.path.isfile(player_path(ident))
                      or os.path.isfile(edits_path(home_key))
                      or os.path.isfile(legacy_edits_path(home_key)))
            if legacy and LEGACY_HOME_SEED is None:
                raise ValueError("legacy home seed unavailable; configure PEBBLE_LEGACY_CONFIG")
            seed = LEGACY_HOME_SEED if legacy else secrets.randbits(64)
            player["home_seed"] = seed
            # Record the terrain with the seed so a later default change never
            # regenerates an existing Home.
            player["home_terrain"] = LEGACY_TERRAIN if legacy else DEFAULT_TERRAIN
            save_player(ident, player)
        return seed

def home_terrain(ident):
    """Terrain version of the owner's Home; pre-terrain records keep 8."""
    home_seed(ident)
    with lock:
        terrain = load_player(ident).get("home_terrain")
    if type(terrain) is int and 0 <= terrain < 2**31:
        return terrain
    return LEGACY_TERRAIN

def leaderboard_path():
    return os.path.join(STATE, "leaderboard.json")

def leaderboard_rows(state, standing):
    """Persist only client-reported standings, without validating scores."""
    with lock:
        try:
            with open(leaderboard_path(), encoding="utf-8") as f:
                saved = json.load(f)
            if not isinstance(saved, dict):
                raise ValueError("invalid leaderboard")
        except FileNotFoundError:
            saved = {}
        if (isinstance(standing, dict)
                and all(type(standing.get(k)) is int and 0 <= standing[k] < 2**64
                        for k in ("worth", "worlds"))):
            saved[state["id"]] = {"name": state["name"],
                                  "standing": {k: standing[k] for k in ("worth", "worlds")}}
            tmp = leaderboard_path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(saved, f)
            os.replace(tmp, leaderboard_path())
        rows = []
        for ident, record in saved.items():
            if not isinstance(record, dict) or not isinstance(record.get("standing"), dict):
                continue
            score = record["standing"]
            if not all(type(score.get(k)) is int and 0 <= score[k] < 2**64
                       for k in ("worth", "worlds")):
                continue
            peer = SESSIONS.get(ident)
            look = peer.get("published_head_look") if peer else None
            if look is None:
                look = load_published_head_look(ident)
            rows.append({"id": ident, "name": record.get("name", "Player"),
                         "online": ident in CLIENTS, "standing": score,
                         "look": look if look is not None else 0})
        return sorted(rows, key=lambda row: (-row["standing"]["worth"], row["name"]))

def _safe_realm_name(value):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(value)).strip("_") or "realm"


def realm_dir_name(key):
    """Folder name under STATE for a realm key (hall, home:<owner>, dimension:<key>)."""
    if key == "hall":
        return "hall"
    if key.startswith("home:"):
        return "home_" + _safe_realm_name(key[5:])
    if key.startswith("dimension:"):
        return "realm_" + _safe_realm_name(key[10:])
    return "realm_" + _safe_realm_name(key)


def realm_state_dir(key):
    return os.path.join(STATE, realm_dir_name(key))


def edits_path(key):
    return os.path.join(realm_state_dir(key), "edits.json")


def legacy_edits_path(key):
    return os.path.join(STATE, "edits-" + key.replace(":", "_").replace("/", "_") + ".json")


def _edits_source_path(key):
    path = edits_path(key)
    if os.path.isfile(path):
        return path
    legacy = legacy_edits_path(key)
    return legacy if os.path.isfile(legacy) else path


def load_edits(key):
    try:
        with open(_edits_source_path(key), encoding="utf-8") as f:
            data = json.load(f)
        return data.get("edits", {}) if "edits" in data and "revision" in data else data
    except FileNotFoundError:
        return {}

def load_revision(key):
    try:
        with open(_edits_source_path(key), encoding="utf-8") as f:
            data = json.load(f)
        return data.get("revision", 0) if "edits" in data else 0
    except FileNotFoundError:
        return 0

def save_edits(key, ed, revision):
    path = edits_path(key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"revision": revision, "edits": ed}, f)
    os.replace(tmp, path)


def spawn_path(key):
    return os.path.join(realm_state_dir(key), "spawn.json")


def load_realm_spawn(key):
    try:
        with open(spawn_path(key), encoding="utf-8") as f:
            data = json.load(f)
        pos = data.get("position") if isinstance(data, dict) else None
        if (isinstance(pos, list) and len(pos) == 3
                and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                        and math.isfinite(v) for v in pos)):
            return [float(v) for v in pos]
    except (OSError, ValueError, TypeError):
        pass
    return None


def save_realm_spawn(key, pos):
    path = spawn_path(key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"position": [float(v) for v in pos]}, f)
    os.replace(tmp, path)


CHEST_BLOCK_IDS = {35, 37, 110, 237, 255}
GRAVESTONE_BLOCK_ID = 237
# The wire has no explosion marker: TNT and wand blasts arrive as an ordinary
# edit_blocks batch. A batch that only clears blocks and touches at least this
# many cells is treated as an explosion for chest protection.
EXPLOSION_MIN_EDITS = 3
EYE_HEIGHT = 1.62
CHEST_REACH = 6.0
CHEST_NEAREST = 4.0


def chests_path(key):
    return os.path.join(realm_state_dir(key), "chests.json")


def pos_key(pos):
    return ",".join(str(int(v)) for v in pos)


def parse_pos_key(key):
    return tuple(int(v) for v in key.split(","))


def _clean_chest_pos(value):
    if (not isinstance(value, list) or len(value) != 3
            or any(type(v) is not int for v in value)):
        raise ValueError("invalid chest position")
    x, y, z = value
    if not (0 <= x <= 65535 and 0 <= z <= 65535 and 0 <= y <= 255):
        raise ValueError("chest position out of range")
    return [x, y, z]


def _clean_chest_items(items):
    if not isinstance(items, list) or len(items) > 128:
        raise ValueError("invalid chest items")
    out = []
    seen = set()
    for raw in items:
        if not isinstance(raw, dict):
            raise ValueError("invalid chest item")
        slot = raw.get("slot")
        iid = raw.get("id")
        count = raw.get("n")
        if type(slot) is not int or not 0 <= slot <= 255 or slot in seen:
            raise ValueError("invalid chest slot")
        if type(iid) is not int or not 0 <= iid <= 65535:
            raise ValueError("invalid chest item id")
        if type(count) is not int or not 1 <= count <= 65535:
            raise ValueError("invalid chest item count")
        item = {"slot": slot, "id": iid, "n": count}
        if "data" in raw:
            data = raw["data"]
            if type(data) is not int or not 0 <= data < 2**32:
                raise ValueError("invalid chest item data")
            item["data"] = data
        # Client-rolled gear carries extra fields (trim, mat, origin, ...) that
        # the 1602 client round-trips through chest storage; keep them verbatim.
        for extra_key, extra_value in raw.items():
            if extra_key not in ("slot", "id", "n", "data"):
                item[extra_key] = extra_value
        seen.add(slot)
        out.append(item)
    out.sort(key=lambda item: item["slot"])
    return out


def _clean_chest_data(raw):
    cells = {}
    raw_cells = raw.get("cells") if isinstance(raw, dict) and isinstance(raw.get("cells"), dict) else {}
    for key, value in raw_cells.items():
        if not isinstance(value, dict):
            continue
        try:
            pos = _clean_chest_pos([int(v) for v in str(key).split(",")])
            items = _clean_chest_items(value.get("items") or [])
        except (ValueError, TypeError):
            continue
        pkey = pos_key(pos)
        owner = value.get("owner") if isinstance(value.get("owner"), str) else None
        box = value.get("box") if isinstance(value.get("box"), str) else pkey
        lock_info = value.get("lock")
        chest_lock = None
        if (isinstance(lock_info, dict)
                and isinstance(lock_info.get("id"), str)
                and re.fullmatch(r"[0-9a-f]{32}", lock_info["id"])):
            lock_name = lock_info.get("name")
            chest_lock = {"id": lock_info["id"],
                          "name": lock_name if isinstance(lock_name, str) else ""}
        cells[pkey] = {"items": items, "owner": owner, "grave": bool(value.get("grave")),
                       "box": box, "open": bool(value.get("open")), "lock": chest_lock}
    revision = raw.get("revision", 0) if isinstance(raw, dict) else 0
    if type(revision) is not int or revision < 0:
        revision = 0
    return {"revision": revision, "cells": cells}


def load_chest_data(key):
    try:
        with open(chests_path(key), encoding="utf-8") as f:
            return _clean_chest_data(json.load(f))
    except (OSError, ValueError, TypeError):
        return {"revision": 0, "cells": {}}


def save_chest_data(key, data):
    path = chests_path(key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"revision": data.get("revision", 0), "cells": data["cells"]}, f)
    os.replace(tmp, path)


def signs_path(key):
    return os.path.join(realm_state_dir(key), "signs.json")


def load_sign_data(key):
    try:
        with open(signs_path(key), encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError, TypeError):
        return {"revision": 0, "entries": {}}
    if not isinstance(raw, dict):
        return {"revision": 0, "entries": {}}
    revision = raw.get("revision", 0)
    if type(revision) is not int or revision < 0:
        revision = 0
    entries = {}
    raw_entries = raw.get("entries")
    if isinstance(raw_entries, dict):
        for value in raw_entries.values():
            if not isinstance(value, dict):
                continue
            pos = value.get("position")
            sign = value.get("sign")
            rev = value.get("revision")
            if (not isinstance(pos, list) or len(pos) != 3
                    or any(type(v) is not int for v in pos)
                    or type(rev) is not int or rev < 0
                    or not isinstance(sign, dict)):
                continue
            entries[pos_key(pos)] = {"position": list(pos), "revision": rev,
                                     "sign": sign}
    return {"revision": revision, "entries": entries}


def save_sign_data(key, data):
    path = signs_path(key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"revision": data.get("revision", 0), "entries": data["entries"]}, f)
    os.replace(tmp, path)


def chest_entries_wire(cells, only_keys=None, viewer_id=None):
    entries = []
    for pkey in sorted(cells, key=parse_pos_key):
        if only_keys is not None and pkey not in only_keys:
            continue
        cell = cells[pkey]
        if (viewer_id is not None and cell.get("grave")
                and isinstance(cell.get("owner"), str)
                and cell["owner"] != viewer_id):
            continue
        entries.append({"position": list(parse_pos_key(pkey)),
                        "filled": bool(cell.get("items")),
                        "open": bool(cell.get("open", False))})
    return entries


def chest_lock_of(cell):
    """Return the lock record ({id, name}) of a chest cell, or None."""
    lock_info = cell.get("lock") if isinstance(cell, dict) else None
    if isinstance(lock_info, dict) and isinstance(lock_info.get("id"), str):
        name = lock_info.get("name")
        return {"id": lock_info["id"], "name": name if isinstance(name, str) else ""}
    return None


def chest_box_members(cells, pkey):
    """Every chest cell of the multi-cell chest that contains pkey."""
    cell = cells.get(pkey)
    if not isinstance(cell, dict):
        return []
    box = cell.get("box") or pkey
    return [k for k, other in cells.items()
            if isinstance(other, dict) and (other.get("box") or k) == box]


def chest_box_lock(cells, pkey):
    for member in chest_box_members(cells, pkey):
        lock_info = chest_lock_of(cells[member])
        if lock_info is not None:
            return lock_info
    return None


def chest_box_locked_by_other(cells, pkey, state):
    """The box lock when this player may not touch the chest, else None."""
    lock_info = chest_box_lock(cells, pkey)
    if (lock_info is not None and lock_info["id"] != state["id"]
            and not is_admin(state)):
        return lock_info
    return None


def explosion_like_edits(edits):
    """Best-effort explosion detection: a bulk batch that only clears blocks.

    The wire carries no explosion marker (TNT and wand blasts send ordinary
    edit_blocks), so a batch that removes blocks and touches at least
    EXPLOSION_MIN_EDITS cells is treated as an explosion.
    """
    return (len(edits) >= EXPLOSION_MIN_EDITS
            and all(isinstance(e, dict) and e.get("state") == 0 for e in edits))


def broadcast_chests_changed(r, cells, only_keys=None, exclude=None):
    """Send chests_changed with per-viewer filtering for other players' graves."""
    with lock:
        targets = [(ident, CLIENTS.get(ident)) for ident, peer in SESSIONS.items()
                   if peer.get("joined") and peer.get("realm") == r
                   and ident in CLIENTS and ident != exclude]
    for ident, sock in targets:
        if sock is None:
            continue
        entries = chest_entries_wire(cells, only_keys, viewer_id=ident)
        if not entries and only_keys is not None:
            continue
        try:
            send(sock, {"type": "chests_changed", "realm": r, "entries": entries})
        except (OSError, KeyError):
            pass


def owned_grave_cells(r, key, ident, cells=None):
    if cells is None:
        cells = load_chest_data(key)["cells"]
    out = []
    for pkey, cell in cells.items():
        if cell.get("owner") != ident or not cell.get("grave"):
            continue
        pos = parse_pos_key(pkey)
        state = current_block_state(r, pos)
        if isinstance(state, int) and (state >> 6) == GRAVESTONE_BLOCK_ID:
            out.append(list(pos))
    out.sort()
    return out


GRAVE_OWNED_SENT = {}


def send_grave_owned(ident, r, key, cells=None, force=False):
    if not ident:
        return
    with lock:
        peer = SESSIONS.get(ident)
        peer_sock = CLIENTS.get(ident)
        if (not peer or not peer_sock or not peer.get("joined")
                or peer.get("realm") != r):
            return
        if cells is None:
            cells = owned_grave_cells(r, key, ident)
        # One frame per CHANGE: the client retries its edit batch until it is
        # acknowledged, and every retry used to resend the same cell list.
        sent_key = ident + "|" + key
        signature = repr(cells)
        if not force and GRAVE_OWNED_SENT.get(sent_key) == signature:
            return
        GRAVE_OWNED_SENT[sent_key] = signature
        try:
            send(peer_sock, {"type": "grave_owned", "realm": r, "cells": cells})
        except OSError:
            pass


def backfill_graves_from_progress():
    """Seed missing gravestone edits and chest cells from saved progress files."""
    try:
        names = sorted(os.listdir(STATE))
    except OSError:
        return
    for name in names:
        if not (name.startswith("progress-") and name.endswith(".json")):
            continue
        ident = name[len("progress-"):-len(".json")]
        if not re.fullmatch(r"[0-9a-f]{32}", ident):
            continue
        try:
            pages = load_progress(ident)
            if not pages:
                continue
            blob = b"".join(base64.b64decode(page["data"], validate=True) for page in pages)
            decoder = zlib.decompressobj(31)
            raw = decoder.decompress(blob, 64 * 1024 * 1024 + 1)
            if len(raw) > 64 * 1024 * 1024 or not decoder.eof:
                continue
            progress = json.loads(raw)
        except (OSError, ValueError, KeyError, TypeError, zlib.error):
            continue
        graves = progress.get("graves") if isinstance(progress, dict) else None
        if not isinstance(graves, list):
            continue
        inv = progress.get("inventory") if isinstance(progress, dict) else None
        containers = inv.get("containers") if isinstance(inv, dict) else None
        for grave in graves:
            if not isinstance(grave, dict):
                continue
            r = grave.get("realm")
            if not isinstance(r, dict) or r.get("kind") not in ("hall", "home", "dimension"):
                continue
            try:
                top = _clean_chest_pos(grave.get("position"))
            except (ValueError, TypeError):
                continue
            grave_state = grave.get("state")
            if type(grave_state) is not int or not 0 <= grave_state <= 65535:
                continue
            key = realm_key(r)
            top_key = pos_key(top)
            ed = load_edits(key)
            if edit_state(ed.get(top_key)) in (None, 0):
                ed[top_key] = grave_state
                save_edits(key, ed, load_revision(key) + 1)
            data = load_chest_data(key)
            cells = data["cells"]
            box = f"grave:{ident}:{top_key}"
            changed = False
            if top_key not in cells:
                items = []
                box_id = grave.get("box_id")
                container = None
                if isinstance(containers, dict) and box_id is not None:
                    container = containers.get(str(box_id))
                if isinstance(container, list):
                    for index, stack in enumerate(container):
                        if (not isinstance(stack, dict)
                                or type(stack.get("id")) is not int or stack["id"] <= 0
                                or type(stack.get("n")) is not int or stack["n"] <= 0):
                            continue
                        item = {"slot": index, "id": stack["id"], "n": stack["n"]}
                        data_val = stack.get("data")
                        if type(data_val) is int and data_val != 0:
                            item["data"] = data_val
                        items.append(item)
                cells[top_key] = {"items": items, "owner": ident, "grave": True,
                                  "box": box, "open": False}
                changed = True
            bottom = [top[0], top[1] - 1, top[2]]
            if bottom[1] >= 0:
                bottom_key = pos_key(bottom)
                if bottom_key not in cells:
                    cells[bottom_key] = {"items": [], "owner": ident, "grave": True,
                                         "box": box, "open": False}
                    changed = True
            if changed:
                data["revision"] = int(data.get("revision", 0)) + 1
                save_chest_data(key, data)


def migrate_realm_folders():
    """Move legacy flat edits-*.json files into STATE/<realm>/edits.json."""
    try:
        names = os.listdir(STATE)
    except OSError:
        return
    for name in names:
        if not (name.startswith("edits-") and name.endswith(".json")):
            continue
        raw = name[len("edits-"):-len(".json")]
        if raw == "hall":
            key = "hall"
        elif raw.startswith("home_"):
            key = "home:" + raw[5:]
        elif raw.startswith("dimension_"):
            key = "dimension:" + raw[10:]
        else:
            continue
        source = os.path.join(STATE, name)
        target = edits_path(key)
        if os.path.isfile(source) and not os.path.isfile(target):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            os.replace(source, target)


migrate_realm_folders()


def progress_path(ident, slot="normal"):
    suffix = "-creative" if slot == "creative" else ""
    return os.path.join(STATE, f"progress-{ident}{suffix}.json")

def load_progress(ident, slot="normal"):
    try:
        with open(progress_path(ident, slot), encoding="utf-8") as f:
            pages = json.load(f)
        if not isinstance(pages, list) or not pages:
            raise ValueError("invalid saved progress")
        return pages
    except FileNotFoundError:
        return None

def save_progress(ident, pages, total, slot="normal"):
    # Both directions split a *single* gzip stream into 7500-byte chunks.
    blob = b"".join(base64.b64decode(pages[i]["data"], validate=True) for i in range(total))
    decoder = zlib.decompressobj(31)
    data = decoder.decompress(blob, 64 * 1024 * 1024 + 1)
    if len(data) > 64 * 1024 * 1024 or not decoder.eof or decoder.unused_data:
        raise ValueError("invalid or oversized progress stream")
    if not isinstance(json.loads(data), dict):
        raise ValueError("progress must be a JSON object")
    chunks = [blob[i:i + 7500] for i in range(0, len(blob), 7500)]
    out = [{"type": "progress", "index": i, "total": len(chunks),
            "data": base64.b64encode(chunk).decode("ascii")}
           for i, chunk in enumerate(chunks)]
    tmp = progress_path(ident, slot) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f)
    os.replace(tmp, progress_path(ident, slot))
    log(f"profile saved ({len(out)} pages, {len(data)} bytes, slot {slot})")

# ---- personal works (2103 client put_work) ------------------------------
# The 2103 client uploads its library works with put_work
# {local, index, total, data}: local is the work id, data is a base64 piece of
# ONE gzip stream, concatenated in index order (the same chunking save_progress
# uses). The decoded JSON is a work page (e.g. {"what":"Book","title":...}).
# Every completed upload is acknowledged with the official work_ready frame
#   {"type":"work_ready","local":<local>,"work":[16 bytes],"hash":[32 bytes]}
# where hash is the SHA-256 of the decompressed JSON and work is the public id
# the client knows the work by. Captured on 2026-12-24 through a logging proxy:
# 81 uploads, 81 replies, each carrying that hash, nothing ever resent. The
# client keeps unacknowledged works in its upload queue, resends them every few
# seconds, and its work-upload step reports "pending" - a gate it checks before
# it builds its private Test world (/test). One acknowledgement is sent per
# completed record, new or an identical resend; a rejected or over-limit
# upload is not answered. The public id is derived from the account, the local
# id and the content hash (mirrors C# WorkPublicId), so a resend yields the
# same id and new content a new one.
WORK_MAX_CHUNKS = 256
WORK_MAX_CHUNK_CHARS = 512 * 1024
WORK_MAX_UPLOAD_CHARS = 4 * 1024 * 1024
WORK_MAX_DECODED = 8 * 1024 * 1024
WORK_MAX_PAYLOAD = 2 * 1024 * 1024
WORK_MAX_PER_PLAYER = 256


def works_path(ident):
    return os.path.join(STATE, f"works-{ident}.json")


def load_works(ident):
    try:
        with open(works_path(ident), encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not isinstance(data.get("works"), dict):
            raise ValueError("invalid works file")
        return data
    except FileNotFoundError:
        return {"works": {}}


def save_work(ident, work_id, payload):
    """Store one work; an identical resend keeps the revision.

    Returns (revision, changed, digest), or None when a new work would exceed
    the per-player limit (C# StoreWork returns null: the upload is dropped and
    not acknowledged)."""
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    with lock:
        data = load_works(ident)
        works = data["works"]
        key = str(work_id)
        record = works.get(key)
        if record is not None and record.get("hash") == digest:
            return record.get("revision", 0), False, digest
        if record is None and len(works) >= WORK_MAX_PER_PLAYER:
            return None
        revision = (record or {}).get("revision", 0) + 1
        works[key] = {"revision": revision, "hash": digest, "payload": payload}
        tmp = works_path(ident) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, works_path(ident))
        return revision, True, digest


def work_public_id(player_id, work_id, digest):
    """The 16-byte id the client will know a stored work by (C# WorkPublicId)."""
    return hashlib.sha256(
        f"znw-work:{player_id}:{work_id}:{digest}".encode("utf-8")).digest()[:16]


def work_ready_frame(player_id, work_id, digest):
    """The official acknowledgement of one stored work (captured 2026-12-24)."""
    return {"type": "work_ready", "local": work_id,
            "work": list(work_public_id(player_id, work_id, digest)),
            "hash": list(bytes.fromhex(digest))}


def handle_put_work(c, state, msg):
    ident = state.get("id")
    if not ident:
        return
    local = msg.get("local")
    index = msg.get("index")
    total = msg.get("total")
    data = msg.get("data")
    uploads = state.setdefault("work_uploads", {})
    if (type(local) is not int or local < 0 or type(index) is not int
            or type(total) is not int or not 0 < total <= WORK_MAX_CHUNKS
            or not 0 <= index < total or not isinstance(data, str)
            or len(data) > WORK_MAX_CHUNK_CHARS):
        if type(local) is int:
            uploads.pop(local, None)
        log(f"put_work rejected (malformed frame local={local} index={index} total={total})")
        return
    if index == 0:
        uploads[local] = {"total": total, "parts": {}, "chars": 0}
    upload = uploads.get(local)
    if upload is None or upload["total"] != total:
        uploads.pop(local, None)
        log(f"put_work rejected (out-of-order chunk work={local})")
        return
    if index in upload["parts"]:
        # The client resends whole records: an identical chunk is a retry,
        # a conflicting one is corruption.
        if upload["parts"][index] != data:
            uploads.pop(local, None)
            log(f"put_work rejected (conflicting chunk work={local} index={index})")
        return
    upload["parts"][index] = data
    upload["chars"] += len(data)
    if upload["chars"] > WORK_MAX_UPLOAD_CHARS:
        uploads.pop(local, None)
        log(f"put_work rejected (upload too large work={local})")
        return
    if len(upload["parts"]) < total:
        return
    uploads.pop(local, None)
    try:
        blob = b"".join(base64.b64decode(upload["parts"][i], validate=True)
                        for i in range(total))
        decoder = zlib.decompressobj(31)
        raw = decoder.decompress(blob, WORK_MAX_DECODED + 1)
        if len(raw) > WORK_MAX_DECODED or not decoder.eof or decoder.unused_data:
            raise ValueError("invalid or oversized work stream")
        text = raw.decode("utf-8")
        if len(text) > WORK_MAX_PAYLOAD:
            raise ValueError("work too large")
        if not isinstance(json.loads(text), (dict, list)):
            raise ValueError("work is not a JSON object or array")
        stored = save_work(ident, local, text)
        if stored is None:
            log(f"put_work dropped (work={local}): per-player work limit reached")
            return
        revision, changed, digest = stored
        log(f"put_work {'stored' if changed else 'unchanged'} work={local} "
            f"revision={revision} bytes={len(text)}")
        # One acknowledgement per completed record, new or an identical resend.
        send(c, work_ready_frame(ident, local, digest))
    except (ValueError, zlib.error, UnicodeDecodeError, binascii.Error) as exc:
        log(f"put_work rejected (work={local}): {exc!r}")


def reset_profile(ident):
    """Wipe one account's game profile; the account and other players survive.

    Captured official behaviour (docs/protocol/PROTOCOL.md, reset_profile):
    saved progress pages, player json, the home seed and the Home realm's
    world data are erased, while the account (id, name, login, admin flag)
    and dimension realms stay."""
    if not isinstance(ident, str) or not re.fullmatch(r"[0-9a-f]{32}", ident):
        raise ValueError("invalid reset owner")
    home = "home:" + ident
    seed = secrets.randbits(64)
    with lock:
        # Drop every cached view of the old Home before its files disappear,
        # or a later request would still be served the pre-reset realm.
        REALMS.pop(home, None)
        SIM_REALMS.pop(home, None)
        VEHICLES.pop(home, None)
        VEHICLE_SEQ.pop(home, None)
        GROUND_ITEMS.pop(home, None)
        GROUND_META.pop(home, None)
        PROPS.pop(home, None)
        PROPS_META.pop(home, None)
        HEADS.pop(home, None)
        HEADS_META.pop(home, None)
        LAST_REALM_CACHE.pop(ident, None)
        for path in (player_path(ident), progress_path(ident),
                     progress_path(ident, "creative"), clipboard_path(ident),
                     works_path(ident),
                     edits_path(home), legacy_edits_path(home),
                     props_path(home), heads_path(home)):
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
        try:
            shutil.rmtree(realm_state_dir(home))
        except FileNotFoundError:
            pass
        # The next login consumes this and starts a new Home world; keeping it
        # out of the player file leaves the account looking brand new.
        path = pending_home_seed_path(ident)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"home_seed": seed}, f)
        os.replace(tmp, path)
    log(f"profile reset for {ident} (new home seed {seed})")
    return seed


def progress_with_guest_mirror(pages):
    """Optionally offer a mirror on login, without modifying the saved file."""
    try:
        blob = b"".join(base64.b64decode(page["data"], validate=True) for page in pages)
        decoder = zlib.decompressobj(31)
        raw = decoder.decompress(blob, 64 * 1024 * 1024 + 1)
        if len(raw) > 64 * 1024 * 1024 or not decoder.eof or decoder.unused_data:
            raise ValueError("invalid progress stream")
        progress = json.loads(raw)
        inv = progress["inventory"]
        slots = inv["main"]
        if not isinstance(slots, list):
            raise ValueError("invalid main inventory")
        def has_mirror(obj):
            if isinstance(obj, dict):
                return (obj.get("id") == 500 and type(obj.get("n")) is int and obj["n"] > 0
                        or any(has_mirror(value) for value in obj.values()))
            return isinstance(obj, list) and any(has_mirror(value) for value in obj)
        if has_mirror(inv):
            return pages
        for i, slot in enumerate(slots):
            if isinstance(slot, dict) and slot.get("id") == 0 and slot.get("n") == 0:
                slots[i] = {"id": 500, "n": 1, "data": 0}
                break
        else:
            log("guest mirror skipped: no empty main inventory slot")
            return pages
        blob = gzip.compress(json.dumps(progress, separators=(",", ":")).encode("utf-8"))
        chunks = [blob[i:i + 7500] for i in range(0, len(blob), 7500)]
        return [{"type": "progress", "index": i, "total": len(chunks),
                 "data": base64.b64encode(chunk).decode("ascii")}
                for i, chunk in enumerate(chunks)]
    except (ValueError, TypeError, KeyError, AttributeError, zlib.error) as exc:
        log(f"guest mirror skipped: {exc!r}")
        return pages

def _set_hub_rotation(rotation):
    global HUB_ROTATION, HUB_DIMENSIONS
    HUB_ROTATION = rotation
    HUB_DIMENSIONS = hub_portals.dimension_lookup(rotation) if rotation else {}


def init_hub_portals():
    if not HUB_PORTALS_ENABLED:
        return
    slot = hub_portals.current_slot(HUB_PORTAL_INTERVAL)
    state = hub_portals.load_state(STATE)
    if (state and state.get("slot") == slot
            and state.get("interval") == HUB_PORTAL_INTERVAL):
        rotation = state
    else:
        rotation = hub_portals.generate_rotation(slot, STATE, state, HUB_PORTAL_INTERVAL)
        try:
            hub_portals.save_state(STATE, rotation)
        except OSError as exc:
            log(f"hub portal state save failed: {exc!r}")
    _set_hub_rotation(rotation)
    log(f"hub portals rotation {slot}: " + ", ".join(
        entry["info"]["title"] for entry in rotation["dimensions"]))


def progress_with_hub_portals(pages):
    """Apply the active Hall portal rotation to a saved progress page list."""
    if not HUB_ROTATION or not pages:
        return pages
    try:
        progress = hub_portals.decode_progress_pages(pages)
    except (ValueError, TypeError, KeyError, zlib.error):
        return pages
    book = progress.get("book") if isinstance(progress, dict) else None
    if not isinstance(book, dict) or not isinstance(book.get("list"), list):
        return pages
    hub_portals.apply_rotation(progress, HUB_ROTATION)
    return hub_portals.encode_progress_pages(progress)


def refresh_hub_portal_clients():
    """Make connected clients reconnect so get_progress loads new portals."""
    if not HUB_ROTATION:
        return 0
    with lock:
        targets = [(ident, CLIENTS.get(ident), peer) for ident, peer in SESSIONS.items()
                   if peer.get("joined") and ident in CLIENTS
                   and (peer.get("realm") or {}).get("kind") == "hall"
                   and not is_real_hall(peer.get("realm"))]
    refreshed = 0
    for ident, sock, peer in targets:
        if sock is None:
            continue
        peer["hub_refresh"] = True
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass
        refreshed += 1
    if refreshed:
        log(f"hub portals: refreshing {refreshed} client(s)")
    return refreshed


def reconnect_client(c, state, reason=""):
    """Close the client socket so it reconnects at once and reloads progress."""
    state["reconnect_pending"] = True
    try:
        c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
    except OSError:
        pass
    try:
        c.close()
    except OSError:
        pass
    log(f"reconnect: {state.get('name')} ({reason})")


def request_slot_swap(c, state, slot, pending_realm, notice):
    """Move the next connection to another progress slot, then reconnect.

    This session keeps its slot, so an in-flight save can never land in the
    other inventory; the swap is stored in the player record and takes effect
    on the reconnect. If a save batch is still uploading, wait for its ack
    before closing the socket.
    """
    ident = state["id"]
    with lock:
        player = load_player(ident)
        player["inventory_slot"] = slot
        player["pending_realm"] = pending_realm
        if slot == "creative" and not player.get("mode_before_creative"):
            player["mode_before_creative"] = (state.get("mode")
                                              or player.get("mode", "survival"))
        save_player(ident, player)
    command_notice(c, state, notice)
    if state.get("save_in_flight"):
        state["swap_after_save"] = True
    else:
        reconnect_client(c, state, f"slot {slot}")


def finish_save_batch(c, state):
    state["save_in_flight"] = False
    if state.pop("swap_after_save", False):
        reconnect_client(c, state, "slot swap after save")


def rotate_hub_portals(slot=None):
    if not HUB_PORTALS_ENABLED:
        return None
    if slot is None:
        slot = hub_portals.current_slot(HUB_PORTAL_INTERVAL)
    with lock:
        previous = HUB_ROTATION or hub_portals.load_state(STATE)
        if (previous and previous.get("slot") == slot
                and previous.get("interval") == HUB_PORTAL_INTERVAL):
            _set_hub_rotation(previous)
            return previous
        rotation = hub_portals.generate_rotation(slot, STATE, previous, HUB_PORTAL_INTERVAL)
        try:
            hub_portals.save_state(STATE, rotation)
        except OSError as exc:
            log(f"hub portal state save failed: {exc!r}")
        _set_hub_rotation(rotation)
    log(f"hub portals rotation {slot}: " + ", ".join(
        entry["info"]["title"] for entry in rotation["dimensions"]))
    refresh_hub_portal_clients()
    return rotation


def hub_portal_loop():
    while HUB_PORTALS_ENABLED:
        time.sleep(min(5.0, max(0.2, HUB_PORTAL_INTERVAL / 10.0)))
        try:
            slot = hub_portals.current_slot(HUB_PORTAL_INTERVAL)
            if HUB_ROTATION is None or slot != HUB_ROTATION.get("slot"):
                rotate_hub_portals(slot)
        except Exception as exc:
            log(f"hub portal loop error: {exc!r}")


def log(m):
    with lock, open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%H:%M:%S.%f}"[:-3] + f" {m}\n")

def log_frame(direction, obj, size, body=None):
    # Capture enough protocol detail for debugging without recording login or
    # reconnect credentials. The real proxy has its own private capture policy.
    if obj.get("type") in ("hello", "welcome") or (
            obj.get("type") == "switch_test_realm" and "data" in obj):
        obj = dict(obj)
        if obj.get("type") in ("hello", "welcome"):
            for key in ("invite", "reconnect", "token", "ticket", "password"):
                if obj.get(key) is not None:
                    obj[key] = "<redacted>"
        if obj.get("type") == "switch_test_realm" and "data" in obj:
            # Switch pages contain a private player snapshot, even when rejected.
            obj["data"] = "<redacted>"
        text = json.dumps(obj, separators=(",", ":"))
    elif body is not None:
        text = body.decode("utf-8", "replace")
    else:
        text = json.dumps(obj, separators=(",", ":"))
    log(f"{direction} {size}: {text[:300]}")

def send(sock, obj):
    body = json.dumps(obj, separators=(",", ":")).encode()
    with lock:
        sock.sendall(struct.pack(">I", len(body)) + body)
        log_frame("S>C", obj, len(body), body)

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
    with lock:
        for s in list(CLIENTS.values()):
            if s is skip:
                continue
            try:
                send(s, obj)
            except OSError:
                # The connection's handler owns cleanup of both CLIENTS and
                # SESSIONS; removing just CLIENTS here can leave ghost players.
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

def broadcast_roster():
    with lock:
        for ident, viewer in list(SESSIONS.items()):
            players = [{"id": s["id"], "name": s["name"],
                        "realm": s.get("realm") or {"kind": "hall"}}
                       for s in SESSIONS.values() if vanish_mod.visible_to(s, viewer, PRIVATE_VANISH)]
            styles = [{"id": p["id"],
                       "style": "pebble" if p["id"] == ident and not SESSIONS[p["id"]].get("supporter")
                       else "gold"}
                      for p in players]
            try:
                send(CLIENTS[ident], {"type": "roster", "players": players})
                send(CLIENTS[ident], {"type": "name_styles", "players": styles})
                send(CLIENTS[ident], {"type": "wearing", "players": [{"id": p["id"], "cape": "gold"} for p in players]})
            except (OSError, KeyError):
                pass

def send_outfit_snapshot(c, state):
    with lock:
        players = [{"id": ident, "outfit": peer["outfit"]}
                   for ident, peer in SESSIONS.items()
                   if ident != state["id"] and "outfit" in peer
                   and vanish_mod.visible_to(peer, state, PRIVATE_VANISH)]
        # Multiple outfits packets are observed on the official connection;
        # keep each comfortably below the client's 16 KiB frame limit.
        batch, size = [], 32
        for player in players:
            entry_size = len(json.dumps(player, separators=(",", ":")).encode()) + 1
            if batch and size + entry_size > 12000:
                send(c, {"type": "outfits", "players": batch})
                batch, size = [], 32
            batch.append(player)
            size += entry_size
        send(c, {"type": "outfits", "players": batch})

def relay_outfit(state):
    with lock:
        if not state.get("joined") or "outfit" not in state or vanish_mod.hidden(state, PRIVATE_VANISH):
            return
        packet = {"type": "outfits", "players": [{"id": state["id"], "outfit": state["outfit"]}]}
        for ident, peer in list(SESSIONS.items()):
            if ident != state["id"] and peer.get("joined"):
                try:
                    send(CLIENTS[ident], packet)
                except (OSError, KeyError):
                    pass

def is_admin(state):
    name = state.get("name", "").casefold()
    return name in ADMIN_NAMES or name in ADMIN_GRANTS

def name_style(state):
    return "pebble" if is_admin(state) or state.get("name", "").casefold() in PEBBLE_STYLE_NAMES else "gold"

# Client v4 record requests are encoded as ping nonces: ASCII "PB..." tag
# bytes with an odd version byte in the low byte. The official server answers
# with the next version (nonce + 1), which is what makes the client apply the
# record (ground flags, mob sync, motion, chat channel latch, ...). A few
# records are plain echoes / have no versioned reply.
PB_ECHO_NONCES = {
    0x5042484541520001,  # PBHEAR\0\x01 keepalive
    0x504250434C4B0001,  # PBPCLK\0\x01
    0x5042544553540003,  # PBTEST\0\x03 - echoed unless TestRealm is on (see pong_nonce)
    0x50424D5553450001,  # PBMUSE\0\x01
}
# PBTEST\0\x03: the client's sign-in question about its private Test world.
TEST_REALM_PROBE_NONCE = 0x5042544553540003
# Client `.s`/`/summon` sends this ping nonce after its local summon handler
# runs, so a follower can take over mob-sim authority with its new mob.
SUMMON_SYNC_NONCE = 0x53594E43  # "SYNC" ASCII


def pong_nonce(nonce):
    # At sign-in the client asks whether it may use its private Test world with
    # a ping tagged PBTEST\0\x03. Its owner check is on PBTEST\0\x04 - nonce+1,
    # the game's "yes" reply - and only that pong sets the byte /test is gated
    # on. The official server echoes the nonce for ordinary accounts (captured
    # 2026-12-24: 8 pings, 8 identical pongs), which leaves /test refused. With
    # TestRealm on every player may use /test, so the probe gets the +1 reply.
    # Mirrors C# PongNonce; the owner reply is not yet proven live.
    if TEST_REALM and nonce == TEST_REALM_PROBE_NONCE:
        return nonce + 1
    if (type(nonce) is int and 0 <= nonce < 2**64 and nonce & 1
            and nonce not in PB_ECHO_NONCES
            and nonce.to_bytes(8, "big").startswith(b"PB")):
        tag = nonce.to_bytes(8, "big")
        # Isolated sync fixes: leave the matching v3 record requests unanswered
        # (echoed unchanged) so the client does not enable that v4 record.
        if not SYNC_PICKUP and tag.startswith(b"PBGR"):
            return nonce
        if not SYNC_PITCH and tag.startswith(b"PBMOTN"):
            return nonce
        if not SYNC_MOB and tag.startswith(b"PBMOBS"):
            return nonce
        return nonce + 1
    return nonce


def normalized_yaw(value):
    try:
        yaw = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(yaw):
        return 0.0
    return yaw % math.tau


def pose_entry(peer):
    return {"id": peer["id"], "position": peer["pos"],
            "yaw": normalized_yaw(peer.get("yaw", 0.0))}


# Batched pose relay: clients send pose_motion at ~20 Hz; keep only the latest
# pose per player and flush a full snapshot at POSE_MOVING_HZ / POSE_IDLE_HZ.
# Joins, realm changes, teleports/respawns and the final resting pose go out
# immediately; the order is never inverted and `motions` stays paired.
POSE_RELAY = {}  # realm key -> {"pending", "next", "last", "pos": {id: (x,y,z)}}
POSE_TELEPORT_DISTANCE = 8.0
POSE_EPSILON = 0.0001


def _pose_interval(moving):
    hz = POSE_MOVING_HZ if moving else POSE_IDLE_HZ
    return 0.0 if hz <= 0 else 1.0 / hz


def _motion_active(motion):
    if motion is None:
        return False
    if isinstance(motion, (int, float)):
        return motion != 0
    if isinstance(motion, str):
        return motion not in ("", "0", "0.0")
    return True


def _send_pose_batch(key):
    """Send the latest pose snapshot to every peer in the realm (lock held)."""
    for ident, peer in list(SESSIONS.items()):
        if not peer.get("joined") or realm_key(peer.get("realm")) != key:
            continue
        if ident not in CLIENTS:
            continue
        players, motions = [], []
        for other in SESSIONS.values():
            if (not other.get("joined")
                    or realm_key(other.get("realm")) != key
                    or other.get("pos") is None):
                continue
            if not vanish_mod.visible_to(other, peer, PRIVATE_VANISH):
                continue
            players.append(pose_entry(other))
            other_motion = other.get("motion")
            motions.append(other_motion if other_motion is not None else 0)
        if not players:
            continue
        try:
            send(CLIENTS[ident], {"type": "poses_moving", "players": players,
                                  "motions": motions})
        except (OSError, KeyError):
            pass


def _remember_poses(relay, key):
    for ident, peer in SESSIONS.items():
        if (peer.get("joined") and realm_key(peer.get("realm")) == key
                and isinstance(peer.get("pos"), list)):
            relay["pos"][ident] = tuple(peer["pos"][:3])


def broadcast_pose(state, motion=None):
    with lock:
        if not state.get("joined") or state.get("pos") is None:
            return
        state["motion"] = motion
        realm = state.get("realm")
        key = realm_key(realm)
        relay = POSE_RELAY.setdefault(
            key, {"pending": False, "next": 0.0, "last": 0.0, "pos": {}})
        now = time.monotonic()
        if motion is None:
            # The final resting pose: relay it right away, as before.
            for ident, peer in list(SESSIONS.items()):
                if not peer.get("joined") or realm_key(peer.get("realm")) != key:
                    continue
                if ident == state["id"] or not vanish_mod.visible_to(
                        state, peer, PRIVATE_VANISH):
                    continue
                try:
                    send(CLIENTS[ident], {"type": "poses",
                                          "players": [pose_entry(state)]})
                except (OSError, KeyError):
                    pass
            relay["pending"] = False
            relay["last"] = now
            relay["next"] = now + _pose_interval(False)
            _remember_poses(relay, key)
        else:
            last = relay["pos"].get(state["id"])
            pos = state["pos"][:3]
            changed = (last is None
                       or any(abs(last[i] - pos[i]) > POSE_EPSILON for i in range(3)))
            jump = (last is not None
                    and sum((last[i] - pos[i]) ** 2 for i in range(3))
                    > POSE_TELEPORT_DISTANCE ** 2)
            interval = _pose_interval(changed or _motion_active(motion))
            if interval <= 0 or jump or relay["last"] == 0 or now >= relay["next"]:
                _send_pose_batch(key)
                _remember_poses(relay, key)
                relay["pending"] = False
                relay["last"] = now
                relay["next"] = now + interval
            else:
                relay["pending"] = True
                relay["next"] = min(relay["next"], now + interval)
        if realm is not None:
            push_watched_poses(realm)


def pose_relay_tick(now=None):
    """Flush the trailing edge of a movement burst (lock held per realm)."""
    now = time.monotonic() if now is None else now
    with lock:
        for key, relay in list(POSE_RELAY.items()):
            if not relay["pending"] or now < relay["next"]:
                continue
            _send_pose_batch(key)
            _remember_poses(relay, key)
            relay["pending"] = False
            relay["last"] = now
            relay["next"] = now + _pose_interval(False)


def pose_relay_loop():
    while True:
        try:
            pose_relay_tick()
        except Exception as exc:  # the loop must survive a bad frame
            log(f"pose relay loop error: {exc!r}")
        time.sleep(0.02)


def normalize_watch_realms(realms, state):
    """Validate a watch_realms list; None means the message is malformed."""
    if not isinstance(realms, list) or len(realms) > 64:
        return None
    watched = []
    for r in realms:
        if not isinstance(r, dict):
            return None
        kind = r.get("kind")
        if kind == "hall":
            entry = {"kind": "hall"}
        elif kind == "home":
            owner = r.get("owner") or state.get("id")
            if not isinstance(owner, str) or not re.fullmatch(r"[0-9a-f]{32}", owner):
                return None
            entry = {"kind": "home", "owner": owner}
        elif kind == "dimension":
            key = r.get("key")
            if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key):
                return None
            entry = {"kind": "dimension", "key": key}
        else:
            return None
        if entry not in watched:
            watched.append(entry)
    return watched


def watched_poses_packet(realm):
    players, motions = [], []
    for peer in SESSIONS.values():
        if not peer.get("joined") or peer.get("realm") != realm or peer.get("pos") is None:
            continue
        players.append(pose_entry(peer))
        motion = peer.get("motion")
        motions.append(motion if motion is not None else 0)
    return {"type": "watched_poses", "realm": realm, "players": players,
            "motions": motions}


def send_watched_poses(c, realm):
    with lock:
        send(c, watched_poses_packet(realm))


def push_watched_poses(realm):
    with lock:
        if not any(realm in (peer.get("watched_realms") or []) for peer in SESSIONS.values()):
            return
        packet = watched_poses_packet(realm)
        for ident, peer in list(SESSIONS.items()):
            if realm in (peer.get("watched_realms") or []):
                try:
                    send(CLIENTS[ident], packet)
                except (OSError, KeyError):
                    pass

def set_player_mode(c, state, mode, view=None):
    """Persist the requested local mode and update the optional visibility view.

    `view` is what this client is told to render; the server keeps `mode`. The
    vanished /v path uses it so the client stays in creative.
    """
    with lock:
        p = load_player(state["id"])
        previous = state.get("mode", "survival")
        p["mode"] = mode
        save_player(state["id"], p)
        state["mode"] = mode
        send(c, {"type": "game_mode", "mode": view or mode})
        if (previous == "spectator") != (mode == "spectator"):
            refresh_sim(state.get("realm"))
        if PRIVATE_VANISH and (previous == "spectator") != (mode == "spectator"):
            broadcast_roster()
            if mode != "spectator":
                relay_outfit(state)
                broadcast_pose(state)

def _cancel_notice_timer(state):
    timer = state.get("notice_timer")
    if timer is not None:
        timer.cancel()
    state["notice_timer"] = None


def reset_notice_window(state):
    """Wait for the client's first pose after joined before opening notices.

    Mirrors the proxy's notice window: a client still on the loading screen is
    not ready to receive presence lines, and after its first pose there is a
    JOIN_NOTICE_DELAY grace period during which notices are queued.
    """
    _cancel_notice_timer(state)
    state["awaiting_pose"] = True
    state["notice_ready"] = False
    state["notice_open"] = False
    state["notice_queue"] = []


def flush_notice_queue(state):
    with lock:
        state["notice_timer"] = None
        if not state.get("joined"):
            return
        state["notice_open"] = True
        pending = state.get("notice_queue") or []
        state["notice_queue"] = []
        c = CLIENTS.get(state.get("id"))
    if c is not None:
        for notice in pending:
            try:
                send(c, notice)
            except OSError:
                break


def arm_notice_window(state):
    with lock:
        if not state.get("joined") or not state.get("awaiting_pose"):
            return
        state["awaiting_pose"] = False
        state["notice_ready"] = True
        _cancel_notice_timer(state)
        if JOIN_NOTICE_DELAY > 0:
            state["notice_open"] = False
            timer = threading.Timer(JOIN_NOTICE_DELAY, flush_notice_queue,
                                    args=(state,))
            timer.daemon = True
            state["notice_timer"] = timer
            timer.start()
            return
        state["notice_open"] = True
    flush_notice_queue(state)


def deliver_notice(peer, notice):
    with lock:
        if not peer.get("joined"):
            return
        if not peer.get("notice_ready") or not peer.get("notice_open"):
            queue = peer.setdefault("notice_queue", [])
            if len(queue) < 64:
                queue.append(notice)
            return
        c = CLIENTS.get(peer.get("id"))
    if c is not None:
        try:
            send(c, notice)
        except OSError:
            pass


def notice_packet(text):
    if JOIN_NOTICE == "styled":
        return {"type": "styled_chat",
                "from": {"id": "f" * 32, "name": "", "realm": {"kind": "hall"}},
                "text": text, "global": True, "style": "plain"}
    if JOIN_NOTICE in ("green", "success"):
        color = "a"
    elif JOIN_NOTICE in ("lightgray", "gray", "grey", "local", "mod", "custom"):
        color = JOIN_NOTICE_COLOR
    else:
        return {"type": "error", "message": text}
    # Control-byte marker consumed by the clientside chat-notice mod, which
    # prints the text through the local chat printer with this color code.
    return {"type": "error", "message": "\x01\x02" + color + text}


def join_leave_notice(name, joined, action):
    """Colored `[+] Name joined ...` / `[-] Name left ...` notice text."""
    sign = "+" if joined else "-"
    sign_color = "a" if joined else "c"
    return f"\u00a78[\u00a7{sign_color}{sign}\u00a78] \u00a7f{name} \u00a77{action}"


def encode_styled_chat_style(style, from_name):
    """Map extra gradient style names to wire style pebble + a name sentinel."""
    style = style.strip().lower() if isinstance(style, str) else "plain"
    style_id = GRADIENT_STYLES.get(style)
    if style_id is not None and style_id != 2:
        return "pebble", "\ue000" + chr(0x30 + style_id) + from_name
    return style, from_name


def greeting_packets(state):
    """Custom-server chat greeting.

    The returning line uses native styled_chat style pebble so the client's
    real per-character gradient draws the whole text (empty text keeps it a
    clean gradient line without a channel icon or `>>` separator).  The
    optional PEBBLE_GREETING_STYLE selects another gradient palette."""
    if not SERVER_GREETING:
        return []
    prefix = "\x01\x02" + GREETING_COLOR
    packets = []
    if state.get("new_player"):
        packets.append({"type": "error", "message": prefix + "Welcome to our server!"})
    wire_style, greeting_name = encode_styled_chat_style(
        GREETING_STYLE, "Enjoy your time here :)")
    packets.append({
        "type": "styled_chat",
        "from": {"id": "f" * 32, "name": greeting_name,
                 "realm": {"kind": "hall"}},
        "text": "", "global": True, "style": wire_style})
    return packets


def announce_connection(state, joined):
    """Presence notice for clients already in the world.

    Notices are held until the recipient has sent its first pose and the
    per-client notice window is open, so they never land on the login/loading
    screen. Shapes: lightgray/green/local (clientside chat-notice mod with
    color code), error (plain error), styled (senderless >> line)."""
    if vanish_mod.hidden(state, PRIVATE_VANISH):
        return
    action = "joined" if joined else "left"
    text = f"{state['name']} {action} the server"
    webhook = globals().get("DISCORD_WEBHOOK")
    if webhook:
        webhook.submit_notice(f"**{state['name']}** {action} the server")
    if JOIN_NOTICE in ("join_leave", "native"):
        notice = {"type": "join_leave", "name": state["name"],
                  "joined": bool(joined),
                  "realm": state.get("realm") if isinstance(state.get("realm"), dict)
                           else {"kind": "hall"}}
    else:
        notice = notice_packet(
            join_leave_notice(state["name"], joined, f"{action} the server"))
    with lock:
        targets = [peer for ident, peer in SESSIONS.items()
                   if ident != state["id"] and peer.get("joined")]
    for peer in targets:
        deliver_notice(peer, notice)

GROUND_ITEMS = {}
GROUND_META = {}
GROUND_MAX_ITEMS = 2048
GROUND_MAX_PACKET = 12000
GROUND_TAKE_CACHE = 512
GROUND_ITEM_TTL = float(os.environ.get("PEBBLE_GROUND_TTL", "300"))
VEHICLES = {}
VEHICLE_SEQ = {}
PORTALS = {}
PORTALS_META = {}
PORTALS_MAX_ENTRIES = 4096
PROPS = {}
PROPS_META = {}
HEADS = {}
HEADS_META = {}
PROP_MAX_LENGTH = 65536
PROP_PAGE = 64
HEAD_PAGE = 64
PORTAL_MAX_BYTES = 65536


def vehicles_path(key):
    return os.path.join(realm_state_dir(key), "vehicles.json")


def load_vehicle_data(key):
    try:
        with open(vehicles_path(key), encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError, TypeError):
        return 0, {}
    if not isinstance(raw, dict):
        return 0, {}
    seq = raw.get("seq", 0)
    if type(seq) is not int or seq < 0:
        seq = 0
    raw_vehicles = raw.get("vehicles")
    store = {}
    if isinstance(raw_vehicles, dict):
        for vid, vehicle in raw_vehicles.items():
            if isinstance(vehicle, dict):
                store[str(vid)] = vehicle
    return seq, store


def save_vehicle_data(key, seq, store):
    path = vehicles_path(key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"seq": int(seq), "vehicles": store}, f)
    os.replace(tmp, path)


def vehicle_store(key):
    """Return the per-realm vehicle table, loading it from disk once."""
    if key not in VEHICLES:
        seq, store = load_vehicle_data(key)
        VEHICLES[key] = store
        VEHICLE_SEQ[key] = seq
    return VEHICLES[key]


def vehicle_entry(vehicle):
    """Wire form of a stored vehicle; the official server marks world vehicles held."""
    entry = dict(vehicle)
    entry.setdefault("held", True)
    return entry


def clear_vehicle_rider(r, ident):
    """Drop a leaving player from any vehicle rider field and notify the realm."""
    if not isinstance(r, dict) or not ident:
        return
    key = realm_key(r)
    changed = []
    with lock:
        store = vehicle_store(key)
        for vehicle in store.values():
            if isinstance(vehicle, dict) and vehicle.get("rider") == ident:
                vehicle.pop("rider", None)
                changed.append(vehicle_entry(vehicle))
        if changed:
            save_vehicle_data(key, VEHICLE_SEQ.get(key, 0), store)
    if changed:
        broadcast_realm(r, {"type": "vehicle_news", "realm": r,
                            "vehicles": changed, "gone": []})


def command_notice_packet(state, text):
    """Command reply packet in the configured shape.

    The default is a head-less local command line: an error frame carrying the
    chat-notice marker, which the clientside mod rewrites to a colored section
    and prints through the client's local chat printer (no sender, no head).
    """
    if COMMAND_NOTICE == "cheats":
        realm = state.get("realm") or {"kind": "hall"}
        return {"type": "styled_chat",
                "from": {"id": "f" * 32, "name": "CHEATS", "realm": realm},
                "text": text, "global": False, "style": "pebble"}
    if COMMAND_NOTICE == "styled":
        return {"type": "styled_chat",
                "from": {"id": "f" * 32, "name": "", "realm": {"kind": "hall"}},
                "text": text, "global": False, "style": "plain"}
    if COMMAND_NOTICE == "error":
        return {"type": "error", "message": text}
    # Control-byte marker consumed by the clientside chat-notice mod, which
    # prints the text through the local chat printer with this color code.
    return {"type": "error", "message": "\x01\x02" + COMMAND_NOTICE_COLOR + text}


def command_notice(c, state, text):
    try:
        send(c, command_notice_packet(state, text))
    except OSError:
        pass


def kill_all_mobs(c, state):
    """Ask every client in the current world to clear its local mob vector."""
    if not state.get("joined"):
        command_notice(c, state, "Join a world first.")
        return
    realm = state.get("realm") or {"kind": "hall"}
    with lock:
        sim = SIM_REALMS.get(realm_key(realm))
        if isinstance(sim, dict):
            sim["living"] = []
            sim["living_by"] = state.get("id")
            frame = sim.get("frame")
            if isinstance(frame, dict) and "mobs" in frame:
                frame = dict(frame)
                frame.pop("mobs", None)
                sim["frame"] = frame
    # chat-notice consumes 0x01 0x04 and sets client+0x420 (mob Vec len) to 0;
    # the authority's next mob_frame is then empty and syncs followers too.
    broadcast_realm(realm, {"type": "error", "message": "\x01\x04killall"})
    command_notice(c, state, "Killed all mobs.")


def format_clock_value(value):
    if isinstance(value, (int, float)) and float(value).is_integer():
        return str(int(value))
    return f"{float(value):.3f}".rstrip("0").rstrip(".")


def parse_time_command(text):
    """Parse local `.time` / `.day` / `.night` commands."""
    if not isinstance(text, str):
        return None
    parts = text.strip().split()
    if not parts:
        return None
    head = parts[0].lower()
    if head == ".day-on":
        return ("day_on", 1000.0) if len(parts) == 1 else None
    if head == ".day-off":
        return ("day_off", None) if len(parts) == 1 else None
    if head == ".day":
        return ("day", 1000.0) if len(parts) == 1 else None
    if head == ".night":
        return ("night", 13000.0) if len(parts) == 1 else None
    if head != ".time":
        return None
    if len(parts) == 1:
        return ("query", None)
    sub = parts[1].lower()
    if sub == "query" and len(parts) == 2:
        return ("query", None)
    names = {
        "day": 1000.0, "morning": 1000.0, "noon": 6000.0,
        "sunset": 12000.0, "evening": 12000.0, "night": 13000.0,
        "midnight": 18000.0, "dawn": 23000.0, "sunrise": 23000.0,
    }
    if sub in names and len(parts) == 2:
        return ("set", names[sub])
    usage = "Usage: /time set <day|noon|night|midnight|number>"
    if sub == "set":
        if len(parts) != 3:
            return ("error", usage)
        token = parts[2].lower()
        if token in names:
            return ("set", names[token])
        try:
            value = float(token)
        except ValueError:
            return ("error", usage)
        if not math.isfinite(value):
            return ("error", usage)
        return ("set", value)
    if sub == "add":
        if len(parts) != 3:
            return ("error", "Usage: /time add <number>")
        try:
            value = float(parts[2])
        except ValueError:
            return ("error", "Usage: /time add <number>")
        if not math.isfinite(value):
            return ("error", "Usage: /time add <number>")
        return ("add", value)
    return ("error", usage)


def day_target_time(current_time):
    day = math.floor(float(current_time) / 24000.0)
    return float(day) * 24000.0 + DAY_TIME


def send_clock(c, state, target_time=None, *, snap=True):
    """Send a day-locked clock frame to the client (worlds are lit by default)."""
    if target_time is None:
        target_time = state.get("clock_time", DAY_TIME)
    target_time = float(target_time)
    ticks = max(0, int(round(target_time * 3.0)))
    clock = {"time": target_time, "ticks": ticks, "sky": 0,
             "left": 0.0, "spell": False, "spell_left": 0.0}
    realm = state.get("realm") or {"kind": "hall"}
    packet = {"type": "clock", "realm": realm, "lead": False,
              "clock": clock, "snap": bool(snap)}
    try:
        send(c, packet)
    except OSError:
        return
    state["clock_time"] = target_time
    state["clock_ticks"] = ticks
    state["day_lock_last_sent"] = time.monotonic()


def day_lock_active(state):
    """Automatic day lock is off in the Hub and on elsewhere when enabled."""
    if not state.get("day_lock", DAY_LOCK_DEFAULT):
        return False
    return not is_hub(state.get("realm"))


def maybe_send_day_clock(c, state, force=False):
    if not day_lock_active(state):
        return
    now = time.monotonic()
    last = state.get("day_lock_last_sent", 0.0)
    if not force and isinstance(last, (int, float)) and now - last < DAY_LOCK_INTERVAL:
        return
    send_clock(c, state, state.get("day_lock_target_time", DAY_TIME), snap=True)


def handle_time_command(c, state, action, value):
    current = state.get("clock_time", DAY_TIME)
    if not isinstance(current, (int, float)):
        current = DAY_TIME
    current = float(current)
    if action == "error":
        command_notice(c, state, value)
        return
    if action == "query":
        day = math.floor(current / 24000.0)
        tod = current - day * 24000.0
        command_notice(c, state, f"Day {int(day)}, time {format_clock_value(tod)}.")
        return
    if action == "day_off":
        state["day_lock"] = False
        state.pop("day_lock_target_time", None)
        command_notice(c, state, "Day lock off.")
        return
    if action in ("day", "day_on"):
        target = day_target_time(current)
        state["day_lock"] = True
        state["day_lock_target_time"] = target
        text = "Day lock on." if action == "day_on" else f"Time set to {format_clock_value(target)}."
    elif action == "night":
        day = math.floor(current / 24000.0)
        target = day * 24000.0 + 13000.0
        state["day_lock"] = False
        state.pop("day_lock_target_time", None)
        text = f"Time set to {format_clock_value(target)}."
    elif action == "set":
        day = math.floor(current / 24000.0)
        target = day * 24000.0 + (float(value) % 24000.0)
        state["day_lock"] = False
        state.pop("day_lock_target_time", None)
        text = f"Time set to {format_clock_value(target)}."
    else:
        delta = min(24000000.0, max(0.0, float(value)))
        target = current + delta
        state["day_lock"] = False
        state.pop("day_lock_target_time", None)
        text = f"Added {format_clock_value(delta)} to the time."
    send_clock(c, state, target, snap=True)
    command_notice(c, state, text)


def _visible_blocks_edits(r, ident, edits, chest_cells):
    """Hide gravestones owned by someone else from one viewer."""
    visible = []
    for edit in edits:
        pos = edit["position"]
        state = edit["state"]
        if (state >> 6) == GRAVESTONE_BLOCK_ID:
            cell = chest_cells.get(pos_key(pos))
            owner = cell.get("owner") if isinstance(cell, dict) else None
            if isinstance(owner, str) and owner != ident:
                base_state, base_material = base_block_cell(r, pos)
                hidden = {"position": pos, "state": base_state}
                if base_material is not None:
                    hidden["material"] = base_material
                visible.append(hidden)
                continue
        visible.append(edit)
    return visible


def broadcast_blocks_changed(r, revision, by, edits, chest_cells, ack_edits=None):
    """Broadcast blocks_changed, hiding gravestones from non-owners.

    The client only clears its retried pending edit batch when a
    blocks_changed whose by is its own id echoes the exact edits it sent
    (same count, positions and states).  When the server corrected an
    edit (halfblock placement, denied grave break, hidden grave), send
    the sender that exact acknowledgement first and then the corrected
    world state with a non-matching by so the batch is confirmed.
    """
    with lock:
        targets = [(ident, CLIENTS.get(ident)) for ident in CLIENTS]
    # 2001 clients send an extra per-edit "o" (their previous state). It is a
    # client-side conflict token, not world state: the C# server never echoes
    # it, so drop it here too (serde would ignore it, but both servers must
    # render the same blocks_changed).
    edits = [{k: v for k, v in e.items() if k != "o"} for e in edits]
    if ack_edits is not None:
        ack_edits = [{k: v for k, v in e.items() if k != "o"} for e in ack_edits]
    rendered = {}
    for ident, sock in targets:
        if sock is None:
            continue
        visible = _visible_blocks_edits(r, ident, edits, chest_cells)
        messages = []
        if ack_edits is not None and ident == by:
            ack_sig = json.dumps(ack_edits, sort_keys=True)
            if ack_sig not in rendered:
                rendered[ack_sig] = {"type": "blocks_changed", "realm": r,
                                     "revision": revision, "by": by,
                                     "edits": ack_edits}
            messages.append(rendered[ack_sig])
            if visible != ack_edits:
                fix_sig = "fix:" + json.dumps(visible, sort_keys=True)
                if fix_sig not in rendered:
                    rendered[fix_sig] = {"type": "blocks_changed", "realm": r,
                                         "revision": revision, "by": "",
                                         "edits": visible}
                messages.append(rendered[fix_sig])
        else:
            sig = json.dumps(visible, sort_keys=True)
            if sig not in rendered:
                rendered[sig] = {"type": "blocks_changed", "realm": r,
                                 "revision": revision, "by": by, "edits": visible}
            messages.append(rendered[sig])
        try:
            for packet in messages:
                send(sock, packet)
        except OSError:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def broadcast_realm(realm, packet, exclude=None):
    with lock:
        for ident, peer in list(SESSIONS.items()):
            if not peer.get("joined") or realm_key(peer.get("realm")) != realm_key(realm):
                continue
            if ident == exclude:
                continue
            out = packet
            peer_realm = peer.get("realm")
            # The 1602 client matches realm fields against its joined realm:
            # a Hub client in the Hall alias must see {"kind":"hall"} even for
            # an edit made through the hidden dimension.
            if (peer_realm != realm and isinstance(packet, dict)
                    and "realm" in packet):
                out = dict(packet)
                out["realm"] = peer_realm
            try:
                send(CLIENTS[ident], out)
            except (OSError, KeyError):
                pass


def ground_path(key):
    return os.path.join(realm_state_dir(key), "ground.json")


def valid_ground_pos(value):
    return (isinstance(value, list) and len(value) == 3
            and all(finite_number(v) for v in value))


def _ground_wire_item(item):
    """Return a client-facing copy, matching the official default omission."""
    out = dict(item)
    out.pop("at", None)
    stack = out.get("stack")
    if isinstance(stack, dict):
        out["stack"] = dict(stack)
    pos = out.get("p")
    if isinstance(pos, list):
        out["p"] = list(pos)
    vel = out.get("v")
    if isinstance(vel, list):
        if all(finite_number(v) and float(v) == 0.0 for v in vel):
            out.pop("v", None)
        else:
            out["v"] = list(vel)
    if out.get("held") is False:
        out.pop("held", None)
    return out


def normalize_ground_item(raw):
    if not isinstance(raw, dict):
        return None
    gid = raw.get("id")
    if type(gid) is not int or not 0 <= gid < 2**64:
        return None
    stack = raw.get("stack")
    if not isinstance(stack, dict):
        return None
    sid, count = stack.get("id"), stack.get("n")
    if type(sid) is not int or not 0 <= sid <= 65535:
        return None
    if type(count) is not int or not 1 <= count <= 65535:
        return None
    pos = raw.get("p")
    if not valid_ground_pos(pos):
        return None
    vel = raw.get("v")
    if vel is not None and not valid_ground_pos(vel):
        return None
    delay = raw.get("delay", 0.0)
    if not finite_number(delay) or float(delay) < 0.0:
        return None
    if "held" in raw and type(raw.get("held")) is not bool:
        return None
    if "max" in raw and (type(raw.get("max")) is not int
                         or not 0 <= raw["max"] <= 65535):
        return None
    item = {"id": gid, "stack": dict(stack), "p": list(pos),
            "delay": float(delay)}
    if vel is not None:
        item["v"] = list(vel)
    if "held" in raw:
        item["held"] = raw["held"]
    if "max" in raw:
        item["max"] = raw["max"]
    if "carried" in raw:
        item["carried"] = raw["carried"]
    if "at" in raw:
        at = raw.get("at")
        if not finite_number(at) or float(at) < 0.0:
            return None
        item["at"] = float(at)
    try:
        if len(json.dumps(item, separators=(",", ":"))) > 65536:
            return None
    except (TypeError, ValueError, OverflowError):
        return None
    return item


def ground_state(key):
    """Load and return the mutable per-realm ground ledger (lock held)."""
    items = GROUND_ITEMS.setdefault(key, {})
    meta = GROUND_META.get(key)
    if meta is not None and meta.get("loaded"):
        return items, meta
    meta = {"loaded": True, "seq": 0, "taken": {}, "drop_seq": {}, "prune_at": 0.0}
    try:
        with open(ground_path(key), encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            seq = data.get("seq")
            if type(seq) is int and seq >= 0:
                meta["seq"] = seq
            saved = data.get("items")
            if isinstance(saved, list):
                for raw in saved[:GROUND_MAX_ITEMS]:
                    item = normalize_ground_item(raw)
                    if item is not None:
                        items[item["id"]] = item
    except (OSError, ValueError, TypeError):
        pass
    GROUND_META[key] = meta
    return items, meta


def save_ground(key):
    """Persist the per-realm ledger atomically (lock held)."""
    items, meta = ground_state(key)
    path = ground_path(key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    saved_items = []
    for item in items.values():
        saved = _ground_wire_item(item)
        if "at" in item:
            saved["at"] = item["at"]
        saved_items.append(saved)
    payload = {"seq": meta["seq"], "items": saved_items}
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"))
    os.replace(tmp, path)


def prune_ground_items(key):
    """Drop expired items (lock held); items without a timestamp are stale."""
    items, meta = ground_state(key)
    now = time.time()
    gone = []
    for gid in list(items):
        at = items[gid].get("at")
        if (type(at) not in (int, float) or not math.isfinite(at)
                or now - float(at) >= GROUND_ITEM_TTL):
            items.pop(gid, None)
            meta["drop_seq"].pop(gid, None)
            gone.append(gid)
    if gone:
        save_ground(key)
    return gone


def broadcast_ground_gone(realm, gone):
    if gone:
        broadcast_realm(realm, {"type": "ground_news", "realm": realm,
                                "items": [], "gone": list(gone)})


def maybe_prune_ground(realm):
    if not isinstance(realm, dict):
        return
    key = realm_key(realm)
    now = time.monotonic()
    with lock:
        meta = GROUND_META.get(key)
        if meta is None or not meta.get("loaded"):
            return
        if now - meta.get("prune_at", 0.0) < 1.0:
            return
        meta["prune_at"] = now
        gone = prune_ground_items(key)
    broadcast_ground_gone(realm, gone)


def portals_path(key):
    return os.path.join(realm_state_dir(key), "portals.json")


def _portal_json_size(value):
    try:
        return len(json.dumps(value, separators=(",", ":")))
    except (TypeError, ValueError, OverflowError):
        return None


def normalize_portal(portal):
    """Validate one client portal record (wire shape); returns it or None."""
    if not isinstance(portal, dict):
        return None
    pid = portal.get("id")
    if type(pid) is not int or not 0 <= pid < 2 ** 64:
        return None
    if not isinstance(portal.get("shape"), dict):
        return None
    size = _portal_json_size(portal)
    if size is None or size > PORTAL_MAX_BYTES:
        return None
    return portal


def normalize_portal_lead(lead):
    if not isinstance(lead, dict):
        return None
    realm = lead.get("realm")
    if not isinstance(realm, dict) or not isinstance(realm.get("kind"), str):
        return None
    size = _portal_json_size(lead)
    if size is None or size > PORTAL_MAX_BYTES:
        return None
    return lead


def normalize_portal_entry(raw):
    if not isinstance(raw, dict):
        return None
    owner = raw.get("owner")
    if not isinstance(owner, str) or not re.fullmatch(r"[0-9a-f]{32}", owner):
        return None
    portal = normalize_portal(raw.get("portal"))
    if portal is None:
        return None
    entry = {"owner": owner, "id": portal["id"], "portal": portal}
    lead = normalize_portal_lead(raw.get("lead"))
    if lead is not None:
        entry["lead"] = lead
    return entry


def portal_state(key):
    """Load and return the mutable per-realm placed-portal list (lock held)."""
    entries = PORTALS.setdefault(key, [])
    meta = PORTALS_META.get(key)
    if meta is not None and meta.get("loaded"):
        return entries
    meta = {"loaded": True}
    try:
        with open(portals_path(key), encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            for raw in data["entries"][:PORTALS_MAX_ENTRIES]:
                entry = normalize_portal_entry(raw)
                if entry is not None:
                    entries.append(entry)
    except (OSError, ValueError, TypeError):
        pass
    PORTALS_META[key] = meta
    return entries


def save_portals(key):
    """Persist the per-realm placed-portal list atomically (lock held)."""
    entries = portal_state(key)
    path = portals_path(key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"entries": entries}, f, separators=(",", ":"))
    os.replace(tmp, path)


def find_portal(entries, owner, pid):
    for entry in entries:
        if entry.get("owner") == owner and entry.get("id") == pid:
            return entry
    return None


def claim_portal(state, pid):
    claimed = state.get("claimed_portals")
    if claimed is None:
        claimed = state["claimed_portals"] = set()
    if len(claimed) < PORTALS_MAX_ENTRIES:
        claimed.add(pid)


def send_portal_snapshot(c, r, viewer_id):
    """Replay a realm's OTHER players' placed portals to a joining client.

    Official shape (captures): ``portal_opened`` with the owner in ``player``
    and ``fresh`` false, followed by ``portal_lead`` for portals with a lead.
    The official server never replays the joining client's own portals: across
    91 single-account captures and 563 joins there is no own-portal replay,
    while other players' portals are replayed 293 times. A client already has
    its own portals in its save and re-announces them after the join; echoing
    them back makes it close some of them.
    """
    key = realm_key(r)
    with lock:
        entries = [(entry["owner"], entry["id"], entry["portal"],
                    entry.get("lead")) for entry in portal_state(key)
                    if entry["owner"] != viewer_id]
    for owner, pid, portal, lead in entries:
        send(c, {"type": "portal_opened", "player": owner,
                 "portal": portal, "fresh": False})
        if lead is not None:
            send(c, {"type": "portal_lead", "player": owner,
                     "id": pid, "lead": lead})


def hubportal_front_cell(state, realm):
    """Floor-snapped cell 4 blocks ahead of the pose along its yaw."""
    pos = state.get("pos")
    yaw = state.get("yaw", 0.0)
    if (not (isinstance(pos, list) and len(pos) == 3)
            or not all(finite_number(v) for v in pos) or not finite_number(yaw)):
        return None
    x = math.floor(pos[0] - math.sin(yaw) * 4.0)
    z = math.floor(pos[2] - math.cos(yaw) * 4.0)
    feet = math.floor(pos[1])
    top = min(127 if is_hub(realm) else 255, feet + 3)
    for probe in range(top, max(-1, feet - 9), -1):
        if current_block_state(realm, (x, probe, z)):
            return [x, probe + 1, z]
    return [x, max(0, min(255, feet)), z]


def hubportal_command(c, state, arg_text):
    """`.hubportal [x y z]` (admin debug): open a portal to the Hub dimension.

    Creates the portal server-side (a background client cannot place a block
    by hand), echoes portal_opened/portal_lead to the caller and relays the
    lead to the other players exactly like a player-created portal.
    """
    if not is_admin(state):
        command_notice(c, state, "That command is admin-only.")
        return
    realm = state.get("realm")
    if not state.get("id") or not isinstance(realm, dict):
        command_notice(c, state, "Join a world first.")
        return
    parts = (arg_text or "").split()
    if len(parts) == 3:
        try:
            pos = [int(p) for p in parts]
        except ValueError:
            command_notice(c, state, "Use /hubportal [x y z].")
            return
    elif not parts:
        pos = hubportal_front_cell(state, realm)
        if pos is None:
            command_notice(c, state, "Position is not available yet.")
            return
    else:
        command_notice(c, state, "Use /hubportal [x y z].")
        return
    if not (0 <= pos[0] <= 65535 and 0 <= pos[2] <= 65535 and 0 <= pos[1] <= 255):
        command_notice(c, state, "Position is out of range.")
        return
    key = realm_key(realm)
    with lock:
        entries = portal_state(key)
        pid = (1 << 63) + sum(1 for e in entries if e.get("owner") == state["id"])
        while find_portal(entries, state["id"], pid) is not None:
            pid += 1
        portal = {"id": pid, "tint": [150, 150, 162],
                  "shape": {"kind": "stand", "stands": [list(pos)], "axis": 0}}
        lead = {"realm": {"kind": "dimension", "key": HUB_KEY},
                # The exit stand is where a visitor arrives and what the
                # preview peeks (the Hall's Home portal stand). Official shape:
                # {"realm":...,"exit":{"kind":"stand","stands":[[64,65,64]],
                #  "axis":1},"open_both":true,"exit_open_both":false}
                "exit": {"kind": "stand", "stands": [[64, 65, 64]], "axis": 1},
                "open_both": True, "exit_open_both": False}
        entry = find_portal(entries, state["id"], pid)
        if entry is None:
            entry = {"owner": state["id"], "id": pid, "portal": portal, "lead": lead}
            if len(entries) >= PORTALS_MAX_ENTRIES:
                entries.pop(0)
            entries.append(entry)
        else:
            entry["portal"] = portal
            entry["lead"] = lead
        save_portals(key)
        claim_portal(state, pid)
    send(c, {"type": "portal_opened", "player": state["id"],
             "portal": portal, "fresh": True})
    send(c, {"type": "portal_lead", "player": state["id"],
             "id": pid, "lead": lead})
    broadcast_realm(realm, {"type": "portal_lead", "player": state["id"],
                            "id": pid, "lead": lead}, exclude=state["id"])
    command_notice(c, state, f"Hub portal opened at {pos[0]}, {pos[1]}, {pos[2]}.")


def handle_portal_opened(c, state, msg):
    owner = state.get("id")
    realm = state.get("realm")
    if not owner or not isinstance(realm, dict):
        return
    portal = normalize_portal(msg.get("portal"))
    if portal is None:
        log(f"  invalid portal: "
            f"{json.dumps(msg.get('portal'), separators=(',', ':'))[:160]}")
        return
    pid = portal["id"]
    claim_portal(state, pid)
    fresh = msg.get("fresh") is True
    key = realm_key(realm)
    relay = False
    with lock:
        entries = portal_state(key)
        entry = find_portal(entries, owner, pid)
        if entry is not None:
            if entry.get("portal") != portal:
                entry["portal"] = portal
                save_portals(key)
                relay = True
        elif any(e.get("id") == pid and e.get("owner") != owner
                 and e.get("portal") == portal for e in entries):
            # The client echoes portals the server replayed on join; an
            # identical record under another owner is an acknowledgement, not
            # a second portal.
            pass
        else:
            if len(entries) >= PORTALS_MAX_ENTRIES:
                entries.pop(0)
            entries.append({"owner": owner, "id": pid, "portal": portal})
            save_portals(key)
            relay = True
    if relay:
        broadcast_realm(realm, {"type": "portal_opened", "player": owner,
                                "portal": portal, "fresh": fresh},
                        exclude=owner)


def handle_portal_lead(c, state, msg):
    owner = state.get("id")
    realm = state.get("realm")
    pid = msg.get("id")
    if not owner or not isinstance(realm, dict) or type(pid) is not int:
        return
    lead = normalize_portal_lead(msg.get("lead"))
    if lead is None:
        log(f"  invalid portal lead: "
            f"{json.dumps(msg.get('lead'), separators=(',', ':'))[:160]}")
        return
    key = realm_key(realm)
    relay = False
    with lock:
        entry = find_portal(portal_state(key), owner, pid)
        if entry is not None and entry.get("lead") != lead:
            entry["lead"] = lead
            save_portals(key)
            relay = True
    if relay:
        broadcast_realm(realm, {"type": "portal_lead", "player": owner,
                                "id": pid, "lead": lead}, exclude=owner)
    # A portal bound to a book dimension is the first place the server sees
    # that dimension when the book is thrown in: register it so the directory
    # lists it for everyone, before anyone has walked through.
    lead_realm = lead.get("realm") if isinstance(lead, dict) else None
    if isinstance(lead_realm, dict) and lead_realm.get("kind") == "dimension":
        dim_key = lead_realm.get("key")
        if isinstance(dim_key, str) and dim_key.startswith("book-") and not book_dimensions.is_valid_key(dim_key):
            log(f"  portal lead names invalid book dimension {dim_key}: ignored")
        elif isinstance(dim_key, str) and register_book_dimension(dim_key):
            announce_book_dimension(dim_key)


def handle_portal_closed(c, state, msg):
    owner = state.get("id")
    realm = state.get("realm")
    pid = msg.get("id")
    if not owner or not isinstance(realm, dict) or type(pid) is not int:
        return
    key = realm_key(realm)
    removed = False
    with lock:
        entries = portal_state(key)
        entry = find_portal(entries, owner, pid)
        if entry is not None:
            # A replayed portal the client rejects is closed before it ever
            # claims it; ignoring that closure keeps the portal durable.
            if pid in (state.get("claimed_portals") or set()):
                entries.remove(entry)
                save_portals(key)
                removed = True
            else:
                log(f"  keeping portal {pid} of {owner}: close before claim")
    if removed:
        broadcast_realm(realm, {"type": "portal_closed", "player": owner,
                                "id": pid}, exclude=owner)


# ---- realm props / player heads -------------------------------------------
#
# Captured shapes (docs/protocol/PROTOCOL.md):
#   edit_realm_prop C>S {realm, position, expected, prop, clear}
#   realm_prop_changed S>C {realm, by, position, prop, clear}  (also to the editor)
#   get_realm_props C>S {realm, after}, realm_props S>C {realm, entries, next}
#   get_player_heads C>S {realm, after}, player_heads S>C {realm, heads, next}
#   place_player_head C>S {realm, request, position, yaw, height, seal}
#   player_head_edit_rejected S>C {realm, request, reason}
# The head success frames were never captured; the shapes below mirror the
# C# server (RealmHead = placement fields + owner).

def props_path(key):
    return os.path.join(realm_state_dir(key), "props.json")


def heads_path(key):
    return os.path.join(realm_state_dir(key), "heads.json")


def _cell_position(value):
    """An integer block position the realm stores accept, or None."""
    if (isinstance(value, list) and len(value) == 3
            and all(type(v) is int and -1000000 <= v <= 1000000 for v in value)):
        return list(value)
    return None


def _save_realm_records(path, entries):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"entries": list(entries.values())}, f, separators=(",", ":"))
    os.replace(tmp, path)


def _load_realm_records(path, normalize):
    entries = {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError, TypeError):
        return entries
    raw = data.get("entries") if isinstance(data, dict) else None
    if isinstance(raw, list):
        for item in raw:
            entry = normalize(item)
            if entry is not None:
                entries[pos_key(entry["position"])] = entry
    return entries


def _normalize_prop_entry(raw):
    if not isinstance(raw, dict):
        return None
    position = _cell_position(raw.get("position"))
    prop = raw.get("prop")
    if position is None or not isinstance(prop, str) or len(prop) > PROP_MAX_LENGTH:
        return None
    revision = raw.get("revision")
    return {"position": position, "prop": prop,
            "revision": revision if type(revision) is int and revision >= 0 else 0}


def _normalize_head_entry(raw):
    if not isinstance(raw, dict):
        return None
    position = _cell_position(raw.get("position"))
    owner = raw.get("owner")
    yaw = raw.get("yaw")
    height = raw.get("height")
    seal = raw.get("seal")
    if (position is None or not isinstance(owner, str)
            or not re.fullmatch(r"[0-9a-f]{32}", owner)
            or type(yaw) is not int or not 0 <= yaw <= 255
            or type(height) is not int or not 0 <= height <= 255
            or (seal is not None and (not isinstance(seal, str) or len(seal) > 64))):
        return None
    return {"position": position, "owner": owner, "yaw": yaw,
            "height": height, "seal": seal}


def props_state(key):
    """Load the mutable per-realm prop map (lock held)."""
    entries = PROPS.setdefault(key, {})
    meta = PROPS_META.get(key)
    if meta is not None and meta.get("loaded"):
        return entries
    PROPS_META[key] = {"loaded": True}
    entries.update(_load_realm_records(props_path(key), _normalize_prop_entry))
    return entries


def heads_state(key):
    """Load the mutable per-realm placed-head map (lock held)."""
    entries = HEADS.setdefault(key, {})
    meta = HEADS_META.get(key)
    if meta is not None and meta.get("loaded"):
        return entries
    HEADS_META[key] = {"loaded": True}
    entries.update(_load_realm_records(heads_path(key), _normalize_head_entry))
    return entries


def _paged(entries, after, limit):
    ordered = sorted(entries.values(), key=lambda e: tuple(e["position"]))
    cursor = _cell_position(after)
    if cursor is not None:
        ordered = [e for e in ordered if tuple(e["position"]) > tuple(cursor)]
    page = ordered[:limit]
    return page, (page[-1]["position"] if len(ordered) > len(page) else None)


def realm_props_packet(r, after):
    page, nxt = _paged(props_state(realm_key(r)), after, PROP_PAGE)
    return {"type": "realm_props", "realm": r,
            "entries": [{"position": e["position"], "prop": e["prop"]} for e in page],
            "next": nxt}


def player_heads_packet(r, after):
    page, nxt = _paged(heads_state(realm_key(r)), after, HEAD_PAGE)
    return {"type": "player_heads", "realm": r,
            "heads": [dict(e) for e in page], "next": nxt}


def handle_edit_realm_prop(c, state, msg):
    realm = (msg.get("realm") if isinstance(msg.get("realm"), dict)
             else state.get("realm"))
    if not isinstance(realm, dict) or state.get("realm") is None or realm != state["realm"]:
        log(f"  realm prop edit ignored: player is in "
            f"{realm_key(state.get('realm') or {})}")
        return
    position = _cell_position(msg.get("position"))
    expected = msg.get("expected")
    clear = msg.get("clear") is True
    prop = msg.get("prop")
    if (position is None or type(expected) is not int or expected < 0
            or (not clear and (not isinstance(prop, str) or len(prop) > PROP_MAX_LENGTH))):
        log("  invalid realm prop edit ignored")
        return
    if not clear:
        try:
            if not isinstance(json.loads(prop), dict):
                raise ValueError
        except ValueError:
            log("  invalid realm prop edit ignored (prop is not a JSON object)")
            return
    if is_real_hall(realm):
        log("  realm prop edit in the real Hall ignored")
        return
    key = realm_key(realm)
    with lock:
        entries = props_state(key)
        existing = entries.get(pos_key(position))
        current = existing.get("revision", 0) if existing else 0
        # The 1602 client does not track prop revisions and sends expected 0;
        # treat 0 as "unknown" for an existing cell, like signs in the Hub.
        untracked = expected == 0 and existing is not None
        if not untracked and expected != current:
            if existing is not None:
                send(c, {"type": "realm_prop_changed", "realm": realm,
                         "by": state["id"], "position": position,
                         "prop": existing["prop"], "clear": False})
            return
        if clear:
            if existing is None:
                return
            entries.pop(pos_key(position), None)
            _save_realm_records(props_path(key), entries)
            packet = {"type": "realm_prop_changed", "realm": realm,
                      "by": state["id"], "position": position,
                      "prop": None, "clear": True}
        else:
            entries[pos_key(position)] = {"position": position, "prop": prop,
                                          "revision": current + 1}
            _save_realm_records(props_path(key), entries)
            packet = {"type": "realm_prop_changed", "realm": realm,
                      "by": state["id"], "position": position,
                      "prop": prop, "clear": False}
    # The official server echoes the change to the editor too.
    broadcast_realm(realm, packet)


def handle_place_player_head(c, state, msg):
    realm = (msg.get("realm") if isinstance(msg.get("realm"), dict)
             else (state.get("realm") or {"kind": "hall"}))
    request = msg.get("request")
    position = _cell_position(msg.get("position"))
    yaw = msg.get("yaw")
    height = msg.get("height")
    seal = msg.get("seal")

    def reject(reason):
        packet = {"type": "player_head_edit_rejected", "realm": realm}
        if type(request) is int:
            packet["request"] = request
        packet["reason"] = reason
        send(c, packet)

    # Captured official reason for a Hall placement.
    if realm.get("kind") == "hall":
        reject("Join an editable world before placing or taking a player head.")
        return
    if state.get("realm") is None or realm != state["realm"]:
        reject("Join an editable world before placing or taking a player head.")
        return
    if (type(request) is not int or not 0 <= request < 2**32 or position is None
            or type(yaw) is not int or not 0 <= yaw <= 255
            or type(height) is not int or not 0 <= height <= 255
            or (seal is not None and (not isinstance(seal, str) or len(seal) > 64))):
        # Captured official reason for an invalid Home placement.
        reject("Invalid player head placement.")
        return
    key = realm_key(realm)
    with lock:
        entries = heads_state(key)
        entry = entries.get(pos_key(position))
        refuse = entry is not None and entry.get("owner") != state["id"]
        if not refuse and entry is None:
            entry = {"position": position, "owner": state["id"], "yaw": yaw,
                     "height": height, "seal": seal}
            entries[pos_key(position)] = entry
            _save_realm_records(heads_path(key), entries)
    if refuse:
        reject("A player head is already placed there.")
        return
    if type(request) is not int:
        return
    send(c, {"type": "player_head_placed", "realm": realm, "request": request,
             "position": position, "owner": state["id"], "yaw": yaw,
             "height": height, "seal": seal, "head": dict(entry)})
    broadcast_realm(realm, {"type": "placed_player_head", "realm": realm,
                            "by": state["id"], "owner": state["id"],
                            "position": position, "yaw": yaw, "height": height,
                            "seal": seal, "head": dict(entry)},
                    exclude=state["id"])


def handle_take_player_head(c, state, msg):
    request = msg.get("request")
    position = msg.get("position")
    realm = (msg.get("realm") if isinstance(msg.get("realm"), dict)
             else (state.get("realm") or {"kind": "hall"}))
    if (type(request) is not int or not 0 <= request < 2**32
            or not isinstance(position, list) or len(position) != 3
            or not all(type(v) is int for v in position)
            or realm.get("kind") not in ("hall", "home", "dimension")):
        send(c, {"type": "error", "message": "Invalid player head request."})
        return
    if realm.get("kind") != "hall" and state.get("realm") == realm:
        key = realm_key(realm)
        with lock:
            entries = heads_state(key)
            entry = entries.pop(pos_key(position), None)
            if entry is not None:
                _save_realm_records(heads_path(key), entries)
        if entry is not None:
            send(c, {"type": "player_head_taken", "realm": realm,
                     "request": request, "position": position,
                     "owner": entry.get("owner"), "yaw": entry.get("yaw"),
                     "height": entry.get("height"), "seal": entry.get("seal"),
                     "head": entry})
            return
    reason = ("Join an editable world before placing or taking a player head."
              if realm.get("kind") == "hall" else "No player head is placed there.")
    send(c, {"type": "player_head_edit_rejected", "realm": realm,
             "request": request, "reason": reason})


def apply_ground_take(state, realm, key, request, gid, requested):
    """Apply one pickup claim (lock held); returns (mutated, news, taken)."""
    items, meta = ground_state(key)
    req_key = (state.get("id"), request) if type(request) is int else None
    if req_key is not None:
        cached = meta["taken"].get(req_key)
        if cached is not None and cached.get("id") == gid:
            return False, None, cached.get("packet")
    if type(gid) is not int:
        return False, None, None
    ground = items.get(gid)
    if ground is None:
        return False, None, None
    stack = ground.get("stack") or {}
    available = stack.get("n")
    if type(available) is not int or available <= 0:
        return False, None, None
    if type(requested) is not int or requested <= 0:
        take = available
    else:
        take = min(requested, available)
    taken_stack = dict(stack)
    taken_stack["n"] = take
    if take >= available:
        items.pop(gid, None)
        meta["drop_seq"].pop(gid, None)
        broadcast_packet = {"type": "ground_news", "realm": realm,
                            "items": [], "gone": [gid]}
    else:
        stack["n"] = available - take
        broadcast_packet = {"type": "ground_news", "realm": realm,
                            "items": [_ground_wire_item(ground)], "gone": []}
    meta["seq"] += 1
    seq = meta["seq"]
    taken_packet = {"type": "ground_taken", "realm": realm,
                    "request": request, "id": gid,
                    "stack": taken_stack, "seq": seq}
    if "carried" in ground:
        taken_packet["carried"] = ground["carried"]
    if req_key is not None:
        meta["taken"][req_key] = {"id": gid, "packet": taken_packet}
        while len(meta["taken"]) > GROUND_TAKE_CACHE:
            meta["taken"].pop(next(iter(meta["taken"])), None)
    save_ground(key)
    return True, broadcast_packet, taken_packet


def send_ground_snapshot(c, req_realm, after=None):
    key = realm_key(req_realm)
    with lock:
        items, _meta = ground_state(key)
        gone = prune_ground_items(key)
        ordered = sorted(items.values(), key=lambda it: it.get("id", 0))
    if type(after) is int:
        ordered = [it for it in ordered if it.get("id", 0) > after]
    batch, size, next_cursor = [], 160, None
    for ground in ordered:
        wire = _ground_wire_item(ground)
        entry_size = len(json.dumps(wire, separators=(",", ":")).encode()) + 1
        if batch and size + entry_size > GROUND_MAX_PACKET:
            next_cursor = batch[-1]["id"]
            break
        batch.append(wire)
        size += entry_size
    send(c, {"type": "ground_items", "realm": req_realm,
             "items": batch, "next": next_cursor})
    broadcast_ground_gone(req_realm, gone)


def spawn_ground_item(c, state, item_id, count):
    realm = state.get("realm") or {"kind": "hall"}
    key = realm_key(realm)
    position = state.get("pos")
    if not valid_ground_pos(position):
        position = load_realm_spawn(key)
    if not valid_ground_pos(position):
        position = (list(DEFAULT_HALL_SPAWN)
                    if (realm or {}).get("kind") == "hall" else [0.0, 64.0, 0.0])
    position = list(position)
    ground_id = int.from_bytes(os.urandom(8), "little")
    item = normalize_ground_item({
        "id": ground_id, "stack": {"id": item_id, "n": count},
        "p": position, "delay": 0.0})
    if item is None:
        command_notice(c, state, "invalid ground item")
        return
    item["at"] = time.time()
    with lock:
        items, meta = ground_state(key)
        meta["seq"] += 1
        seq = meta["seq"]
        meta["drop_seq"][ground_id] = seq
        items[ground_id] = item
        if len(items) > GROUND_MAX_ITEMS:
            oldest = next(iter(items))
            items.pop(oldest, None)
        save_ground(key)
        wire = _ground_wire_item(item)
    broadcast_realm(realm, {"type": "ground_dropped", "realm": realm,
                            "id": ground_id, "seq": seq})
    broadcast_realm(realm, {"type": "ground_news", "realm": realm,
                            "items": [wire], "gone": []})
    command_notice(c, state, f"dropped {count} item {item_id} at your feet")


# ---- book dimensions -------------------------------------------------
# A dimension created from a signed book is addressed as book-<16 hex> on the
# wire and r-<16 hex> in the client save; the 16 hex digits ARE the u64 seed
# (the client's DimensionInfo shows seed == key suffix). The client only treats
# such an id as a book dimension while its top 24 bits are the b3e62f tag:
# three 2103 checks compare (id >> 40) with 0xb3e62f (0x14074e52b,
# 0x14074fdeb, 0x141ac707c) - the same tag the Hub rotation seeds use
# (hub_portals.py:219). The server owns the dimension directory, so it also
# owns the title/author of every book dimension it knows about.
BOOK_DIMENSIONS = {}
BOOK_DIMENSIONS_PATH = os.path.join(STATE, "book_dimensions.json")


def book_seed(dim_key):
    """The u64 seed of a book-<hex> dimension key, or None."""
    return book_dimensions.seed_of(dim_key)


def load_book_dimensions():
    try:
        with open(BOOK_DIMENSIONS_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    for key, record in data.items():
        seed = book_seed(key)
        if seed is None or not book_dimensions.is_tagged(seed) or not isinstance(record, dict):
            log(f"book registry entry {key} ignored: not a tagged book key")
            continue
        if record.get("seed") != seed:
            log(f"book registry entry {key} ignored: registry seed {record.get('seed')!r} "
                f"!= key seed {seed:016x}")
            continue
        BOOK_DIMENSIONS[key] = record


def save_book_dimensions():
    tmp = BOOK_DIMENSIONS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(BOOK_DIMENSIONS, f, indent=1, sort_keys=True)
    os.replace(tmp, BOOK_DIMENSIONS_PATH)


def register_book_dimension(dim_key, title=None, author=None):
    """Remember a book dimension (key/seed/title/author); True when it is new.

    A key the client would not accept as a book dimension (no b3e62f tag) is
    never stored: it came from a stale save or a portal lead, not a real book.
    """
    if not book_dimensions.is_valid_key(dim_key):
        return False
    seed = book_seed(dim_key)
    record = BOOK_DIMENSIONS.get(dim_key)
    created = record is None
    if record is None:
        record = BOOK_DIMENSIONS[dim_key] = {"key": dim_key, "seed": seed,
                                             "title": None, "author": None}
    changed = created
    if title and record.get("title") != title:
        record["title"] = title
        changed = True
    if author and record.get("author") != author:
        record["author"] = author
        changed = True
    if changed:
        save_book_dimensions()
    return created


def book_record(dim_key):
    """The registry record of dim_key when key and seed are self-consistent.

    Cheap enough for the directory/title paths (no world lookup); the full
    wire rule including terrain is book_entry_defect().
    """
    record = BOOK_DIMENSIONS.get(dim_key)
    seed = book_seed(dim_key)
    if record is None or seed is None or not book_dimensions.is_tagged(seed):
        return None
    if record.get("seed") != seed:
        return None
    return record


def shared_book_record(dim_key):
    """A shared_book payload for a known book dimension (captured shape)."""
    record = BOOK_DIMENSIONS.get(dim_key) or {}
    title = record.get("title") or dim_key
    digest = hashlib.sha256(("pebble-book:" + dim_key).encode()).digest()
    return {"seal": list(digest[:16]),
            "destination": dimension_info({"kind": "dimension", "key": dim_key}),
            "author": record.get("author") or "Pebble",
            "pages": [title]}


def with_book_reference(frame, dim_key, state):
    """The shared_book `frame` as this session's client build decodes it.

    From build 2001 the client's ServerMessage::SharedBook has two required
    fields, `book` and `reference` (16 bytes); a frame without the reference
    is a decode error there and the client closes its connection (2026-12-23
    on a real 2103 client, 2026-12-25 on 2301). The reference is the seed as
    8 big-endian bytes, then the first 8 bytes of the seal digest - the same
    bytes as znw's BookDimensions.Reference.
    """
    build = (state or {}).get("build")
    seed = book_seed(dim_key) if type(dim_key) is str else None
    if type(build) is int and build >= BUILD_2001 and type(seed) is int:
        digest = hashlib.sha256(("pebble-book:" + dim_key).encode()).digest()
        frame = dict(frame, reference=list(seed.to_bytes(8, "big")) + list(digest[:8]))
    return frame




def book_entry_defect(dim_key):
    """Why the registry entry for dim_key may not be sent, or None.

    Computes the destination the way dimension_info would (seed/terrain) but
    through new_realm, so validating a junk entry never adds it to REALMS
    (and therefore never to the realm directory).
    """
    realm = {"kind": "dimension", "key": dim_key}
    ent = REALMS.get(realm_key(realm)) or new_realm(realm)
    destination = {"key": dim_key, "seed": ent["seed"], "terrain": ent["terrain"]}
    return book_dimensions.entry_defect(dim_key, BOOK_DIMENSIONS.get(dim_key), destination)


def servable_book_keys():
    """Registry keys safe to put on the wire, logging every skipped entry."""
    with lock:
        keys = sorted(BOOK_DIMENSIONS)
    servable = []
    for dim_key in keys:
        defect = book_entry_defect(dim_key)
        if defect:
            log(f"book {dim_key} not served: {defect}")
        else:
            servable.append(dim_key)
    return servable


def announce_book_dimension(dim_key):
    """Tell every connected client about a newly known book dimension."""
    if book_entry_defect(dim_key):
        return
    info = dimension_info({"kind": "dimension", "key": dim_key})
    with lock:
        for ident, peer in list(SESSIONS.items()):
            sock = CLIENTS.get(ident)
            if sock is not None and peer.get("joined"):
                send(sock, {"type": "dimension_added", "dimension": info})


def harvest_book_dimensions(pages):
    """Register the book dimensions named in an uploaded progress save.

    book.list entries are `{key: r-<hex>, name: <title>, seed, ...}` and
    book.lost entries carry `{dim: r-<hex>, author}`; both are client-side
    records the server never sees anywhere else.
    """
    try:
        progress = hub_portals.decode_progress_pages(list(pages))
    except (ValueError, TypeError, KeyError, zlib.error):
        return
    book = progress.get("book") if isinstance(progress, dict) else None
    if not isinstance(book, dict):
        return
    authors = {}
    lost = book.get("lost")
    for entry in (lost.get("list") if isinstance(lost, dict) else None) or []:
        if isinstance(entry, dict) and isinstance(entry.get("dim"), str):
            authors[hub_portals.dim_key_for_r_key(entry["dim"])] = entry.get("author")
    created = []
    for entry in book.get("list") or []:
        if not isinstance(entry, dict):
            continue
        dim_key = hub_portals.dim_key_for_r_key(entry.get("key"))
        title = entry.get("name") if isinstance(entry.get("name"), str) else None
        if register_book_dimension(dim_key, title, authors.get(dim_key)):
            created.append(dim_key)
    for dim_key in created:
        announce_book_dimension(dim_key)


def dimension_directory_keys():
    """The public dimension keys the client is shown (featured + known ones)."""
    return list(dict.fromkeys(FEATURED_DIMENSIONS +
                [key[10:] for key in REALMS if key.startswith("dimension:")
                 and not is_creative_home_key(key[10:])]))[:64]


def realm_catalog():
    """Return the dimension entries the local server exposes to the client."""
    return [dimension_info({"kind": "dimension", "key": key})
            for key in dimension_directory_keys()]


def send_realm_list(c, state=None):
    dimensions = realm_catalog()
    ident = state.get("id") if isinstance(state, dict) else None
    if isinstance(ident, str) and ident:
        # A Creative Home is private: only its owner sees it in the directory.
        dimensions = dimensions + [creative_home_info(ident, ident)]
    send(c, {"type": "realms", "dimensions": [d["key"] for d in dimensions]})
    send(c, {"type": "dimension_directory", "dimensions": dimensions})


def realm_info_text(state):
    realm = state.get("realm") or {"kind": "hall"}
    kind = realm.get("kind")
    if is_hub_dimension(realm):
        return "Realm: Hub (hidden dimension)"
    if is_real_hall(realm):
        return "Realm: the real Hall (official snapshot, read-only)"
    if kind == "hall":
        return "Realm: the Hall"
    if kind == "home":
        owner = realm.get("owner")
        if owner == state.get("id"):
            return "Realm: your home"
        with lock:
            peer = SESSIONS.get(owner) if isinstance(owner, str) else None
        if peer and peer.get("name"):
            return f"Realm: {peer['name']}'s home"
        if isinstance(owner, str) and owner:
            return f"Realm: home of {owner}"
        return "Realm: home"
    if kind == "dimension":
        key = realm.get("key")
        owner = creative_home_owner(key)
        if owner is not None:
            return f"Realm: {creative_home_title(owner, state.get('id'))} (flat)"
        info = ((HUB_DIMENSIONS.get(key) or REFERENCE_DIMENSIONS.get(key, {}))
                if isinstance(key, str) else {})
        title = info.get("title")
        if title and isinstance(key, str) and key:
            return f"Realm: {title} ({key})"
        if isinstance(key, str) and key:
            return f"Realm: dimension {key}"
        return "Realm: dimension"
    if isinstance(kind, str) and kind:
        return f"Realm: {kind}"
    return "Realm: unknown"


def current_seed_text(state):
    """Human-readable current realm seed for `.seed` / `/seed`."""
    realm = state.get("realm") or {"kind": "hall"}
    if is_hub_dimension(realm):
        return "Seed: none (the Hub has no terrain seed)."
    if realm.get("kind") == "hall":
        return "Seed: none (the Hall has no seed)."
    with lock:
        ent = REALMS.get(realm_key(realm))
        seed = ent.get("seed") if isinstance(ent, dict) else None
    if seed is None:
        try:
            seed = new_realm(realm).get("seed")
        except (OSError, ValueError):
            seed = None
    if seed is None:
        return "Seed: unknown (no seed received yet)."
    return f"Seed: {seed}"


WORLDEDIT_MAX_VOLUME = 262144
WORLDEDIT_MAX_UNDO = 32
WORLDEDIT_MAX_UNDO_CELLS = 1_000_000


def _normalize_block_key(name):
    name = name.strip().casefold()
    if ":" in name:
        name = name.split(":", 1)[1]
    return re.sub(r"[^a-z0-9]+", "_", name).strip("_")


def _build_block_states():
    states = {}
    for block_id in sorted(BLOCK_RANGES):
        for lo, _hi, display in BLOCK_RANGES[block_id]:
            key = _normalize_block_key(display)
            if key:
                state = (block_id << 6) | lo
                states.setdefault(key, state)
                states.setdefault(key.replace("_", ""), state)
    for name, (block_id, data) in _MC_BLOCKS.items():
        key = _normalize_block_key(name)
        if key:
            state = (block_id << 6) | data
            states.setdefault(key, state)
            states.setdefault(key.replace("_", ""), state)
    states.update({
        "grass": 4 << 6,
        "cobble": 2 << 6,
        "planks": 6 << 6,
        "log": 7 << 6,
        "crystal": 184 << 6,
        "crystal_block": 184 << 6,
        "wool": 96 << 6,
    })
    return states


BLOCK_STATE_NAMES = _build_block_states()


def parse_block_state(text):
    """Resolve a WorldEdit block argument to a packed Pebble state."""
    if not isinstance(text, str):
        return None
    raw = text.strip()
    if not raw:
        return None
    if re.fullmatch(r"\d+", raw):
        value = int(raw)
        return (value << 6) if 0 <= value < 1024 else None
    packed_match = re.fullmatch(r"(?:state|packed):(\d+)", raw, re.I)
    if packed_match:
        value = int(packed_match.group(1))
        return value if 0 <= value <= 65535 else None
    if re.fullmatch(r"\d+:\d+", raw):
        block_id, data = (int(part) for part in raw.split(":"))
        if 0 <= block_id < 1024 and 0 <= data < 64:
            return (block_id << 6) | data
        return None
    if re.fullmatch(r"0[xX][0-9a-fA-F]+", raw):
        value = int(raw, 16)
        return value if 0 <= value <= 65535 else None
    key = _normalize_block_key(raw)
    if not key:
        return None
    return BLOCK_STATE_NAMES.get(key)


def parse_block_source(text):
    """Resolve a //replace source to (block_id, data or None).

    A spec with a sub-value (`id:data`, `state:`, `packed:`, hex) matches that
    exact packed state; a name or bare id matches every sub-value of the id.
    """
    if not isinstance(text, str):
        return None
    raw = text.strip()
    state = parse_block_state(raw)
    if state is None:
        return None
    exact = (re.fullmatch(r"\d+:\d+", raw)
             or re.fullmatch(r"(?:state|packed):\d+", raw, re.I)
             or re.fullmatch(r"0[xX][0-9a-fA-F]+", raw))
    return state >> 6, (state & 63) if exact else None


def block_source_matches(state, source):
    """True when a packed cell state matches a //replace source."""
    block_id, data = source
    return state >> 6 == block_id and (data is None or state & 63 == data)


def parse_double_slash_command(text):
    """Map `//pos1`, `//pos2`, `//set ...`, `//replace ...`, `//copy ...`,
    `//paste ...` and `//undo ...` onto dot commands."""
    if not isinstance(text, str):
        return None
    stripped = text.strip()
    if not stripped.startswith("//"):
        return None
    body = stripped[2:]
    head = body.split(None, 1)[0].casefold() if body.split(None, 1) else ""
    if head in ("pos1", "pos2", "set", "replace", "copy", "paste", "undo"):
        return "." + body
    return None


def worldedit_bounds(realm):
    if (realm or {}).get("kind") == "hall":
        return (0, 127, 1, 127, 0, 127)
    return (0, 65535, 0, 255, 0, 65535)


def worldedit_player_block(state):
    """The player's floored feet block, or None when the pose is unknown."""
    pos = state.get("pos")
    if not (isinstance(pos, list) and len(pos) == 3):
        return None
    try:
        values = [float(v) for v in pos]
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(v) for v in values):
        return None
    return [math.floor(v) for v in values]


CLIPBOARD_VERSION = 1


def clipboard_path(ident):
    return os.path.join(STATE, f"clipboard-{ident}.json")


def load_clipboard(ident):
    """Read a player's WorldEdit clipboard, or None when absent/invalid.

    Format (the C# server stores the same JSON in dbo.kv_store):
      {"version": 1, "origin": [x, y, z], "min": [x, y, z],
       "size": [w, h, d], "cells": [[state, material|null, run], ...]}
    `origin` is the player's floored feet position at copy time, `min` the
    selection's minimum corner, and the runs cover the cuboid in x, y, z
    order (material is null when the cell has no material metadata).
    """
    if not isinstance(ident, str) or not ident:
        return None
    try:
        with open(clipboard_path(ident), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("version") != CLIPBOARD_VERSION:
        return None
    origin, corner, size = data.get("origin"), data.get("min"), data.get("size")
    for value in (origin, corner, size):
        if not (isinstance(value, list) and len(value) == 3
                and all(type(v) is int for v in value)):
            return None
    if any(v <= 0 for v in size):
        return None
    volume = size[0] * size[1] * size[2]
    runs = data.get("cells")
    if not isinstance(runs, list):
        return None
    cells = []
    total = 0
    for run in runs:
        if not (isinstance(run, list) and len(run) == 3):
            return None
        block_state, material, count = run
        if type(block_state) is not int or not 0 <= block_state <= 65535:
            return None
        if material is not None and (type(material) is not int
                                     or not 0 <= material <= 65535):
            return None
        if type(count) is not int or count <= 0:
            return None
        total += count
        cells.append((block_state, material, count))
    if total != volume:
        return None
    return {"origin": origin, "min": corner, "size": size, "cells": cells}


def save_clipboard(ident, clipboard):
    path = clipboard_path(ident)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(clipboard, f, separators=(",", ":"))
    os.replace(tmp, path)


def clipboard_cells(clipboard):
    """Yield (state, material, offset-from-origin) for every clipboard cell."""
    origin, corner = clipboard["origin"], clipboard["min"]
    width, height, depth = clipboard["size"]
    index = 0
    for block_state, material, count in clipboard["cells"]:
        for _ in range(count):
            dx, rest = divmod(index, height * depth)
            dy, dz = divmod(rest, depth)
            yield (block_state, material,
                   (corner[0] + dx - origin[0],
                    corner[1] + dy - origin[1],
                    corner[2] + dz - origin[2]))
            index += 1


def worldedit_copy(c, state, arg_text):
    """Copy the current selection into the player's persistent clipboard."""
    if not is_admin(state):
        command_notice(c, state, "WorldEdit is admin-only.")
        return
    origin = worldedit_player_block(state)
    if origin is None:
        command_notice(c, state, "Position is not available yet.")
        return
    realm = state.get("realm") or {"kind": "hall"}
    key = realm_key(realm)
    pos1, pos2 = state.get("we_pos1"), state.get("we_pos2")
    if not (isinstance(pos1, list) and len(pos1) == 3
            and isinstance(pos2, list) and len(pos2) == 3
            and state.get("we_realm") == key):
        command_notice(c, state, "Set both positions in this realm first with //pos1 and //pos2.")
        return
    xmin, xmax, ymin, ymax, zmin, zmax = worldedit_bounds(realm)
    lo = [max(min(pos1[0], pos2[0]), xmin), max(min(pos1[1], pos2[1]), ymin),
          max(min(pos1[2], pos2[2]), zmin)]
    hi = [min(max(pos1[0], pos2[0]), xmax), min(max(pos1[1], pos2[1]), ymax),
          min(max(pos1[2], pos2[2]), zmax)]
    if lo[0] > hi[0] or lo[1] > hi[1] or lo[2] > hi[2]:
        command_notice(c, state, "Selection is outside this realm.")
        return
    size = [hi[i] - lo[i] + 1 for i in range(3)]
    volume = size[0] * size[1] * size[2]
    if volume > WORLDEDIT_MAX_VOLUME:
        command_notice(c, state, f"Selection too large: {volume} blocks "
                                f"(max {WORLDEDIT_MAX_VOLUME}).")
        return
    runs = []
    with lock:
        ed = load_edits(key)
        for x in range(lo[0], hi[0] + 1):
            for y in range(lo[1], hi[1] + 1):
                for z in range(lo[2], hi[2] + 1):
                    k = pos_key((x, y, z))
                    if k in ed:
                        value = ed[k]
                        block_state, material = edit_state(value), edit_material(value)
                    else:
                        block_state, material = base_block_cell(realm, (x, y, z))
                    if block_state is None:
                        block_state = 0
                    if runs and runs[-1][0] == block_state and runs[-1][1] == material:
                        runs[-1][2] += 1
                    else:
                        runs.append([block_state, material, 1])
    save_clipboard(state["id"], {"version": CLIPBOARD_VERSION, "origin": origin,
                                 "min": lo, "size": size, "cells": runs})
    command_notice(c, state, f"Copied {volume} block(s) "
                             f"({size[0]}x{size[1]}x{size[2]}) to the clipboard.")


def worldedit_paste(c, state, arg_text):
    """Paste the player's clipboard (Minecraft `//paste [-a] [-o]`)."""
    if not is_admin(state):
        command_notice(c, state, "WorldEdit is admin-only.")
        return
    skip_air = False
    at_origin = False
    for token in (arg_text.split() if arg_text else []):
        if not token.startswith("-") or len(token) < 2:
            command_notice(c, state, "Use //paste [-a] [-o].")
            return
        for flag in token[1:].casefold():
            if flag == "a":
                skip_air = True
            elif flag == "o":
                at_origin = True
            else:
                command_notice(c, state, "Use //paste [-a] [-o].")
                return
    clipboard = load_clipboard(state.get("id"))
    if clipboard is None:
        command_notice(c, state, "Nothing to paste. Use //copy first.")
        return
    if at_origin:
        anchor = list(clipboard["origin"])
    else:
        anchor = worldedit_player_block(state)
        if anchor is None:
            command_notice(c, state, "Position is not available yet.")
            return
    realm = state.get("realm") or {"kind": "hall"}
    if is_real_hall(realm):
        command_notice(c, state, "The real Hall is read-only.")
        return
    key = realm_key(realm)
    xmin, xmax, ymin, ymax, zmin, zmax = worldedit_bounds(realm)
    volume = clipboard["size"][0] * clipboard["size"][1] * clipboard["size"][2]
    if volume > WORLDEDIT_MAX_VOLUME:
        command_notice(c, state, f"Selection too large: {volume} blocks "
                                f"(max {WORLDEDIT_MAX_VOLUME}).")
        return
    planned = []
    skipped = 0
    outside = 0
    for block_state, material, (dx, dy, dz) in clipboard_cells(clipboard):
        if skip_air and block_state == 0:
            skipped += 1
            continue
        x, y, z = anchor[0] + dx, anchor[1] + dy, anchor[2] + dz
        if not (xmin <= x <= xmax and ymin <= y <= ymax and zmin <= z <= zmax):
            outside += 1
            continue
        if realm.get("kind") == "hall" and ((block_state >> 6) == 9
                                            or (block_state >> 6) >= 304):
            block_id = block_state >> 6
            command_notice(c, state, f"Block id {block_id} is not allowed in the Hall "
                                    f"(bedrock/ids >=304 reset the client).")
            return
        planned.append((x, y, z, block_state, material))
    if not planned:
        if outside:
            command_notice(c, state, "Selection is outside this realm.")
        else:
            command_notice(c, state, "Pasted 0 block(s).")
        return
    edits = []
    undo_cells = []
    with lock:
        ent = realm_entry(realm)
        ed = load_edits(key)
        for x, y, z, block_state, material in planned:
            k = pos_key((x, y, z))
            had_edit = k in ed
            old_value = ed.get(k)
            if had_edit:
                old_state = edit_state(old_value)
                old_material = edit_material(old_value)
            else:
                old_state, old_material = base_block_cell(realm, (x, y, z))
            if old_state is None:
                old_state = 0
            undo_cells.append({
                "position": [x, y, z],
                "state": old_state,
                "material": old_material,
                "had_edit": had_edit,
                "old_edit": old_value,
            })
            ed[k] = stored_edit(block_state, material)
            edit = {"position": [x, y, z], "state": block_state}
            if material is not None:
                edit["material"] = material
            edits.append(edit)
        revision = ent["revision"] + 1
        save_edits(key, ed, revision)
        ent["revision"] = revision
        undo_stack = state.setdefault("we_undo", [])
        undo_stack.append({"realm": realm, "cells": undo_cells})
        while (len(undo_stack) > WORLDEDIT_MAX_UNDO
               or sum(len(entry["cells"]) for entry in undo_stack)
               > WORLDEDIT_MAX_UNDO_CELLS):
            undo_stack.pop(0)
    for i in range(0, len(edits), 160):
        broadcast_realm(realm, {"type": "blocks_changed", "realm": realm,
                                "revision": revision, "by": "",
                                "edits": edits[i:i + 160]})
    reply = f"Pasted {len(edits)} block(s)."
    if skip_air and skipped:
        reply = f"Pasted {len(edits)} block(s) (skipped {skipped} air)."
    command_notice(c, state, reply)


def worldedit_select(c, state, slot):
    if not is_admin(state):
        command_notice(c, state, "WorldEdit is admin-only.")
        return
    pos = state.get("pos")
    if not (isinstance(pos, list) and len(pos) == 3):
        command_notice(c, state, "Position is not available yet.")
        return
    try:
        values = [float(v) for v in pos]
    except (TypeError, ValueError):
        command_notice(c, state, "Position is not available yet.")
        return
    if not all(math.isfinite(v) for v in values):
        command_notice(c, state, "Position is not available yet.")
        return
    block = [math.floor(v) for v in values]
    state[f"we_pos{slot}"] = block
    state["we_realm"] = realm_key(state.get("realm") or {"kind": "hall"})
    command_notice(c, state, f"Position {slot} set to ({block[0]}, {block[1]}, {block[2]}).")


def worldedit_set(c, state, arg_text):
    if not is_admin(state):
        command_notice(c, state, "WorldEdit is admin-only.")
        return
    if is_real_hall(state.get("realm")):
        command_notice(c, state, "The real Hall is read-only.")
        return
    if not arg_text:
        command_notice(c, state, "Use //set <block>.")
        return
    block_state = parse_block_state(arg_text)
    if block_state is None:
        command_notice(c, state, f"Unknown block: {arg_text}")
        return
    realm = state.get("realm") or {"kind": "hall"}
    key = realm_key(realm)
    pos1, pos2 = state.get("we_pos1"), state.get("we_pos2")
    if not (isinstance(pos1, list) and len(pos1) == 3
            and isinstance(pos2, list) and len(pos2) == 3
            and state.get("we_realm") == key):
        command_notice(c, state, "Set both positions in this realm first with //pos1 and //pos2.")
        return
    block_id, data = block_state >> 6, block_state & 63
    if realm.get("kind") == "hall" and (block_id == 9 or block_id >= 304):
        command_notice(c, state, f"Block id {block_id} is not allowed in the Hall "
                               f"(bedrock/ids >=304 reset the client).")
        return
    xmin, xmax, ymin, ymax, zmin, zmax = worldedit_bounds(realm)
    lo = [max(min(pos1[0], pos2[0]), xmin), max(min(pos1[1], pos2[1]), ymin),
          max(min(pos1[2], pos2[2]), zmin)]
    hi = [min(max(pos1[0], pos2[0]), xmax), min(max(pos1[1], pos2[1]), ymax),
          min(max(pos1[2], pos2[2]), zmax)]
    if lo[0] > hi[0] or lo[1] > hi[1] or lo[2] > hi[2]:
        command_notice(c, state, "Selection is outside this realm.")
        return
    volume = (hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1) * (hi[2] - lo[2] + 1)
    if volume > WORLDEDIT_MAX_VOLUME:
        command_notice(c, state, f"Selection too large: {volume} blocks "
                               f"(max {WORLDEDIT_MAX_VOLUME}).")
        return
    edits = []
    undo_cells = []
    with lock:
        ent = realm_entry(realm)
        ed = load_edits(key)
        for x in range(lo[0], hi[0] + 1):
            for y in range(lo[1], hi[1] + 1):
                for z in range(lo[2], hi[2] + 1):
                    k = pos_key((x, y, z))
                    had_edit = k in ed
                    old_value = ed.get(k)
                    if had_edit:
                        old_state = edit_state(old_value)
                        old_material = edit_material(old_value)
                    else:
                        old_state, old_material = base_block_cell(realm, (x, y, z))
                    if old_state is None:
                        old_state = 0
                    undo_cells.append({
                        "position": [x, y, z],
                        "state": old_state,
                        "material": old_material,
                        "had_edit": had_edit,
                        "old_edit": old_value,
                    })
                    ed[k] = block_state
                    edits.append({"position": [x, y, z], "state": block_state})
        revision = ent["revision"] + 1
        save_edits(key, ed, revision)
        ent["revision"] = revision
        undo_stack = state.setdefault("we_undo", [])
        undo_stack.append({"realm": realm, "cells": undo_cells})
        while (len(undo_stack) > WORLDEDIT_MAX_UNDO
               or sum(len(entry["cells"]) for entry in undo_stack)
               > WORLDEDIT_MAX_UNDO_CELLS):
            undo_stack.pop(0)
    for i in range(0, len(edits), 160):
        # Empty `by` marks server-initiated world state; the client only
        # treats by == own id as an ack for a pending edit_blocks batch.
        broadcast_realm(realm, {"type": "blocks_changed", "realm": realm,
                                "revision": revision, "by": "",
                                "edits": edits[i:i + 160]})
    label = lookup_block_name(block_id, data) or arg_text
    command_notice(c, state, f"Set {len(edits)} block(s) to {label} ({block_state}).")


def worldedit_replace(c, state, arg_text):
    """Replace matching blocks inside the selection (Minecraft `//replace`)."""
    if not is_admin(state):
        command_notice(c, state, "WorldEdit is admin-only.")
        return
    args = arg_text.split() if arg_text else []
    if len(args) < 2:
        command_notice(c, state, "Use //replace <from> <to>.")
        return
    sources = []
    for chunk in args[:-1]:
        for part in chunk.split(","):
            if not part:
                continue
            source = parse_block_source(part)
            if source is None:
                command_notice(c, state, f"Unknown block: {part}")
                return
            sources.append(source)
    if not sources:
        command_notice(c, state, "Use //replace <from> <to>.")
        return
    dest_text = args[-1]
    block_state = parse_block_state(dest_text)
    if block_state is None:
        command_notice(c, state, f"Unknown block: {dest_text}")
        return
    realm = state.get("realm") or {"kind": "hall"}
    key = realm_key(realm)
    pos1, pos2 = state.get("we_pos1"), state.get("we_pos2")
    if not (isinstance(pos1, list) and len(pos1) == 3
            and isinstance(pos2, list) and len(pos2) == 3
            and state.get("we_realm") == key):
        command_notice(c, state, "Set both positions in this realm first with //pos1 and //pos2.")
        return
    block_id, data = block_state >> 6, block_state & 63
    if realm.get("kind") == "hall" and (block_id == 9 or block_id >= 304):
        command_notice(c, state, f"Block id {block_id} is not allowed in the Hall "
                               f"(bedrock/ids >=304 reset the client).")
        return
    xmin, xmax, ymin, ymax, zmin, zmax = worldedit_bounds(realm)
    lo = [max(min(pos1[0], pos2[0]), xmin), max(min(pos1[1], pos2[1]), ymin),
          max(min(pos1[2], pos2[2]), zmin)]
    hi = [min(max(pos1[0], pos2[0]), xmax), min(max(pos1[1], pos2[1]), ymax),
          min(max(pos1[2], pos2[2]), zmax)]
    if lo[0] > hi[0] or lo[1] > hi[1] or lo[2] > hi[2]:
        command_notice(c, state, "Selection is outside this realm.")
        return
    volume = (hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1) * (hi[2] - lo[2] + 1)
    if volume > WORLDEDIT_MAX_VOLUME:
        command_notice(c, state, f"Selection too large: {volume} blocks "
                               f"(max {WORLDEDIT_MAX_VOLUME}).")
        return
    edits = []
    undo_cells = []
    with lock:
        ed = load_edits(key)
        for x in range(lo[0], hi[0] + 1):
            for y in range(lo[1], hi[1] + 1):
                for z in range(lo[2], hi[2] + 1):
                    k = pos_key((x, y, z))
                    had_edit = k in ed
                    old_value = ed.get(k)
                    if had_edit:
                        old_state = edit_state(old_value)
                        old_material = edit_material(old_value)
                    else:
                        old_state, old_material = base_block_cell(realm, (x, y, z))
                    if old_state is None:
                        old_state = 0
                    if not any(block_source_matches(old_state, source)
                               for source in sources):
                        continue
                    undo_cells.append({
                        "position": [x, y, z],
                        "state": old_state,
                        "material": old_material,
                        "had_edit": had_edit,
                        "old_edit": old_value,
                    })
                    ed[k] = block_state
                    edits.append({"position": [x, y, z], "state": block_state})
        if edits:
            ent = realm_entry(realm)
            revision = ent["revision"] + 1
            save_edits(key, ed, revision)
            ent["revision"] = revision
            undo_stack = state.setdefault("we_undo", [])
            undo_stack.append({"realm": realm, "cells": undo_cells})
            while (len(undo_stack) > WORLDEDIT_MAX_UNDO
                   or sum(len(entry["cells"]) for entry in undo_stack)
                   > WORLDEDIT_MAX_UNDO_CELLS):
                undo_stack.pop(0)
    if not edits:
        command_notice(c, state, "No matching blocks in the selection.")
        return
    for i in range(0, len(edits), 160):
        broadcast_realm(realm, {"type": "blocks_changed", "realm": realm,
                                "revision": revision, "by": "",
                                "edits": edits[i:i + 160]})
    label = lookup_block_name(block_id, data) or dest_text
    command_notice(c, state,
                   f"Replaced {len(edits)} block(s) with {label} (state {block_state}).")


def worldedit_undo(c, state, arg_text):
    if not is_admin(state):
        command_notice(c, state, "WorldEdit is admin-only.")
        return
    count = 1
    if arg_text:
        try:
            count = int(arg_text.strip())
        except ValueError:
            count = 0
        if not 1 <= count <= 100:
            command_notice(c, state, "Use //undo [count].")
            return
    undo_stack = state.setdefault("we_undo", [])
    if not undo_stack:
        command_notice(c, state, "Nothing to undo.")
        return
    count = min(count, len(undo_stack))
    restored_total = 0
    for _ in range(count):
        entry = undo_stack.pop()
        realm = entry["realm"]
        key = realm_key(realm)
        restore_edits = []
        with lock:
            ent = realm_entry(realm)
            ed = load_edits(key)
            for cell in entry["cells"]:
                pos = cell["position"]
                k = pos_key(pos)
                if cell.get("had_edit"):
                    ed[k] = cell["old_edit"]
                else:
                    ed.pop(k, None)
                edit = {"position": list(pos), "state": cell["state"]}
                if cell.get("material") is not None:
                    edit["material"] = cell["material"]
                old_w = edit_w(cell.get("old_edit"))
                if old_w is not None:
                    edit["w"] = old_w
                restore_edits.append(edit)
            revision = ent["revision"] + 1
            save_edits(key, ed, revision)
            ent["revision"] = revision
        for i in range(0, len(restore_edits), 160):
            broadcast_realm(realm, {"type": "blocks_changed", "realm": realm,
                                    "revision": revision, "by": "",
                                    "edits": restore_edits[i:i + 160]})
        restored_total += len(restore_edits)
    command_notice(c, state,
                 f"Undid {count} edit(s) ({restored_total} block(s)).")


def resolve_local_realm(state, query):
    """Resolve `.realm`/`.dimension` argument to (realm, label, kind)."""
    if not isinstance(query, str) or not query:
        return None, None, None
    key_cf = query.casefold()
    if key_cf in ("flat", "creative", "creative home", "my creative home"):
        return ({"kind": "dimension", "key": creative_home_key(state["id"])},
                "Your Creative Home", "creative")
    if key_cf in ("hall", "the hall", "hallway"):
        return {"kind": "hall"}, "Hall", "hall"
    if key_cf in ("real hall", "the real hall", "official hall", "real-hall"):
        return REAL_HALL, "the real Hall", "hall"
    if key_cf in ("home", "my home"):
        return {"kind": "home", "owner": state["id"]}, "Home", "home"
    dimensions = dict(REFERENCE_DIMENSIONS)
    dimensions.update(HUB_DIMENSIONS)
    if isinstance(state.get("id"), str):
        dimensions[creative_home_key(state["id"])] = creative_home_info(
            state["id"], state["id"])
    for key in REALMS:
        if key.startswith("dimension:"):
            dim_key = key[10:]
            if is_creative_home_key(dim_key):
                continue
            dimensions.setdefault(dim_key, {"key": dim_key, "title": dim_key})
    match = None
    if query in dimensions:
        match = dimensions[query]
    else:
        exact = [d for d in dimensions.values()
                 if isinstance(d, dict)
                 and ((d.get("key") or "").casefold() == key_cf
                      or (d.get("title") or "").casefold() == key_cf)]
        if len(exact) == 1:
            match = exact[0]
        else:
            prefix = {d["key"]: d for d in dimensions.values()
                      if isinstance(d, dict) and d.get("key")
                      and ((d.get("key", "").casefold().startswith(key_cf))
                           or (d.get("title") or "").casefold().startswith(key_cf))}
            if len(prefix) == 1:
                match = next(iter(prefix.values()))
    if match is not None:
        return ({"kind": "dimension", "key": match["key"]},
                match.get("title") or match["key"], "dimension")
    with lock:
        peers = [peer for peer in SESSIONS.values()
                 if peer.get("joined") and isinstance(peer.get("name"), str)]
    target = next((peer for peer in peers
                   if peer["name"].casefold() == key_cf), None)
    if target is None:
        matches = [peer for peer in peers if peer["name"].casefold().startswith(key_cf)]
        if len(matches) == 1:
            target = matches[0]
    if target is not None and isinstance(target.get("realm"), dict):
        peer_realm = target["realm"]
        if not is_real_hall(peer_realm):
            peer_realm = dict(peer_realm)
        return peer_realm, target["name"], "player"
    return None, None, None


def online_peers():
    """Joined sessions with a real name, snapshot under the server lock."""
    with lock:
        return [peer for peer in SESSIONS.values()
                if peer.get("joined") and isinstance(peer.get("name"), str)]


def resolve_online_player(query):
    """Resolve a player by exact id, exact name, then unique prefix.

    Returns ``(target, matches)``: ``target`` is the resolved session or None;
    ``matches`` is the non-empty prefix match list when the query was ambiguous.
    """
    wanted = (query or "").lstrip("@").casefold()
    if not wanted:
        return None, []
    peers = online_peers()
    exact = [peer for peer in peers if (peer.get("id") or "").casefold() == wanted]
    if not exact:
        exact = [peer for peer in peers if peer["name"].casefold() == wanted]
    if len(exact) == 1:
        return exact[0], []
    matches = [peer for peer in peers if peer["name"].casefold().startswith(wanted)]
    if len(matches) == 1:
        return matches[0], []
    return None, matches


def world_label(realm):
    """Player-facing world label: never a Home owner, seed or coordinate."""
    if not isinstance(realm, dict):
        return "a world"
    if is_real_hall(realm):
        return "the Hall"
    kind = realm.get("kind")
    if kind == "hall":
        return "the Hub"
    if kind == "home":
        return "a private world"
    if kind == "dimension":
        if is_creative_home_key(realm.get("key") or ""):
            return "a private world"
        title = dimension_info(realm).get("title") or realm.get("key") or "unknown"
        return f"the public world {title}"
    return "a world"


def where_command(c, state, arg_text):
    """`.where [player]`: report the world a player (or you) is in."""
    if not arg_text:
        command_notice(c, state, f"You are in {world_label(state.get('realm'))}.")
        return
    target, matches = resolve_online_player(arg_text)
    if target is None:
        if matches:
            names = ", ".join(sorted(peer["name"] for peer in matches))
            command_notice(c, state, f"Several players match '{arg_text}': {names}.")
        else:
            command_notice(c, state, f"{arg_text} is not online.")
        return
    command_notice(c, state,
                   f"{target['name']} is in {world_label(target.get('realm'))}.")


def realm_list_lines(query="", state=None):
    dimensions = list(realm_catalog())
    ident = state.get("id") if isinstance(state, dict) else None
    if isinstance(ident, str) and ident:
        dimensions.append(creative_home_info(ident, ident))
    by_title = {}
    for entry in dimensions:
        title = (entry.get("title") or entry.get("key") or "").casefold()
        by_title[title] = by_title.get(title, 0) + 1
    lines = ["- Hall", "- The real Hall (official snapshot, read-only; /hall)",
             "- Your home"]
    for entry in dimensions:
        title = entry.get("title") or entry.get("key")
        key = entry.get("key")
        if key and by_title.get(title.casefold(), 0) > 1:
            lines.append(f"- {title} ({key})")
        elif title:
            lines.append(f"- {title}")
    query = query.casefold()
    if query:
        lines = [line for line in lines if query in line.casefold()]
        if not lines:
            return [f"No realms matching: {query}"]
        return [f"Realms matching '{query}':"] + lines
    return ["Realms (Hall, home, and generated dimensions):"] + lines


def _format_position(pos):
    return f"{float(pos[0]):.3f}, {float(pos[1]):.3f}, {float(pos[2]):.3f}"


def parse_tp_position(parts, state):
    """Parse `/tp <x> <y> <z>` with `~` relative coordinates."""
    if len(parts) < 4:
        return None
    base = state.get("pos")
    if not (isinstance(base, list) and len(base) == 3
            and all(isinstance(v, (int, float)) and math.isfinite(v) for v in base)):
        base = [0.0, 64.0, 0.0]
    result = []
    for index in range(3):
        token = parts[index + 1].strip()
        if not token:
            return None
        try:
            if token.startswith("~"):
                rest = token[1:]
                value = float(base[index]) + (float(rest) if rest else 0.0)
            else:
                value = float(token)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(value):
            return None
        result.append(value)
    return result


def teleport_player(c, state, pos):
    if not (isinstance(pos, list) and len(pos) == 3
            and all(isinstance(v, (int, float)) and math.isfinite(v) for v in pos)):
        command_notice(c, state, "Use /tp <x> <y> <z> (~ for here)")
        return False
    pos = [float(v) for v in pos]
    state["pos"] = pos
    send(c, {"type": "teleported", "target": pos})
    broadcast_pose(state)
    command_notice(c, state, f"Teleported to {_format_position(pos)}.")
    return True


def coordinate_token(token):
    """True when a `/tp` argument is meant as a coordinate, not a player name."""
    token = (token or "").strip()
    if not token:
        return False
    if token[0] in "~^":
        return True
    try:
        float(token)
    except ValueError:
        return False
    return True


def teleport_to_player(c, state, arg_text):
    """`.tp <player>`: move next to an online player in the SAME realm.

    The server owns every player's pose and realm, so the player form works on
    every client build (on 2001 the client has no stable remote-pose store).
    This never joins another realm and never moves the target.
    """
    name = (arg_text or "").strip()
    if len(name) >= 2 and name[0] in ("'", '"') and name[-1] == name[0]:
        name = name[1:-1].strip()
    target, matches = resolve_online_player(name)
    if target is None:
        if matches:
            names = ", ".join(sorted(peer["name"] for peer in matches))
            command_notice(c, state, f"Several players match '{name}': {names}.")
        else:
            command_notice(c, state, f"No player named {name}.")
        return
    if target["id"] == state["id"]:
        command_notice(c, state, "You cannot teleport to yourself.")
        return
    here = state.get("realm") or {"kind": "hall"}
    there = target.get("realm") or {"kind": "hall"}
    if realm_key(here) != realm_key(there):
        command_notice(c, state, f"{target['name']} is not in this world.")
        return
    if not state.get("client_join_confirmed"):
        # The server moved us here but the client has not rebuilt the world
        # yet; teleporting now lands inside the OLD world's blocks.
        command_notice(c, state, "Your client is still loading this world; wait a moment and try again.")
        return
    pos = target.get("pos")
    if not (isinstance(pos, list) and len(pos) == 3
            and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                    and math.isfinite(v) for v in pos)):
        command_notice(c, state, "Their position is not available yet.")
        return
    # Land exactly where the target stands: that cell is walkable by
    # definition, while an offset cell can be inside a wall or over a hole.
    dest = [float(pos[0]), float(pos[1]), float(pos[2])]
    state["pos"] = dest
    send(c, {"type": "teleported", "target": dest})
    broadcast_pose(state)
    command_notice(c, state, f"Teleported to {target['name']}.")


def tp_command(c, state, parts, arg_text=""):
    """Route `.tp`/`/tp`: coordinates when the first argument is one, else a player."""
    first = parts[1] if len(parts) > 1 else ""
    if first and not coordinate_token(first):
        teleport_to_player(c, state, arg_text or " ".join(parts[1:]).strip())
    else:
        teleport_player(c, state, parse_tp_position(parts, state))


def teleport_vertical(c, state, parts, direction):
    """`/up <n>` / `/down <n>`: vertical `/tp ~ ~±n ~` from the latest pose."""
    name = "/up" if direction > 0 else "/down"
    blocks = None
    if len(parts) == 2:
        try:
            blocks = int(parts[1])
        except (TypeError, ValueError):
            blocks = None
    if blocks is None or not 1 <= blocks <= 1024:
        command_notice(c, state, f"Use {name} <blocks> (1-1024).")
        return
    base = state.get("pos")
    if not (isinstance(base, list) and len(base) == 3
            and all(isinstance(v, (int, float)) and math.isfinite(v) for v in base)):
        command_notice(c, state, "Position is not available yet.")
        return
    teleport_player(c, state, [float(base[0]), float(base[1]) + direction * blocks,
                               float(base[2])])


def position_text(state):
    pos = state.get("pos")
    if not (isinstance(pos, list) and len(pos) == 3
            and all(isinstance(v, (int, float)) and math.isfinite(v) for v in pos)):
        return "Position is not available yet."
    return f"Position: {_format_position(pos)}"


def set_spawn_here(c, state):
    pos = state.get("pos")
    if not (isinstance(pos, list) and len(pos) == 3
            and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                    and math.isfinite(v) for v in pos)):
        command_notice(c, state, "Position is not available yet.")
        return
    key = realm_key(state.get("realm") or {"kind": "hall"})
    try:
        with lock:
            save_realm_spawn(key, pos)
    except OSError:
        command_notice(c, state, "Could not save spawn point.")
        return
    label = "Hall spawn" if key == "hall" else "Spawn point"
    command_notice(c, state, f"{label} set to {_format_position(pos)}.")


def flat_command(c, state, arg_text):
    """`/flat [player]`: enter your Creative Home, or visit another player's."""
    if not arg_text:
        owner, label = state["id"], "Your Creative Home"
    else:
        wanted = arg_text.lstrip("@").casefold()
        with lock:
            peers = [peer for peer in SESSIONS.values()
                     if peer.get("joined") and isinstance(peer.get("name"), str)]
        target = next((peer for peer in peers
                       if peer["name"].casefold() == wanted), None)
        if target is None:
            matches = [peer for peer in peers
                       if peer["name"].casefold().startswith(wanted)]
            if len(matches) == 1:
                target = matches[0]
        if target is None:
            command_notice(c, state, f"No online player named {arg_text}.")
            return
        if target["id"] == state["id"]:
            owner, label = state["id"], "Your Creative Home"
        else:
            owner, label = target["id"], f"{target['name']}'s Creative Home"
    realm = {"kind": "dimension", "key": creative_home_key(owner)}
    # The client may not have the private directory entry; hand it the metadata
    # before the join so it selects the flat/void generator instead of a default.
    send(c, {"type": "dimension_added",
             "dimension": dimension_info(realm, state.get("id"))})
    join_realm(c, state, realm, server_push=True)
    command_notice(c, state, f"Joining {label}")


def chest_look_target(state, cells):
    """First chest cell along the player's view ray (reach 6 blocks), or None."""
    pos = state.get("pos")
    if not (isinstance(pos, list) and len(pos) == 3
            and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                    and math.isfinite(v) for v in pos)):
        return None
    yaw = state.get("yaw")
    if (not isinstance(yaw, (int, float)) or isinstance(yaw, bool)
            or not math.isfinite(yaw)):
        yaw = 0.0
    pitch = 0.0
    motion = state.get("motion")
    if type(motion) is int:
        raw = (motion >> 16) & 0xFF
        pitch = math.radians(raw - 256 if raw >= 128 else raw)
    eye = [float(pos[0]), float(pos[1]) + EYE_HEIGHT, float(pos[2])]
    dx = -math.sin(yaw) * math.cos(pitch)
    dy = math.sin(pitch)
    dz = -math.cos(yaw) * math.cos(pitch)
    step = 0.05
    t = 0.0
    while t <= CHEST_REACH:
        pkey = pos_key([math.floor(eye[0] + dx * t),
                        math.floor(eye[1] + dy * t),
                        math.floor(eye[2] + dz * t)])
        if pkey in cells:
            return list(parse_pos_key(pkey))
        t += step
    return None


def chest_nearest(state, cells):
    """Nearest chest cell within 4 blocks of the player, or None."""
    pos = state.get("pos")
    if not (isinstance(pos, list) and len(pos) == 3
            and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                    and math.isfinite(v) for v in pos)):
        return None
    eye = [float(pos[0]), float(pos[1]) + EYE_HEIGHT, float(pos[2])]
    best = None
    for pkey in cells:
        cell_pos = parse_pos_key(pkey)
        center = [cell_pos[0] + 0.5, cell_pos[1] + 0.5, cell_pos[2] + 0.5]
        dist = math.dist(eye, center)
        if dist <= CHEST_NEAREST and (best is None or dist < best[0]):
            best = (dist, list(cell_pos))
    return best[1] if best is not None else None


def chest_lock_command(c, state, parts):
    """`/lock` / `/lock <x> <y> <z>`: toggle the lock of one whole chest."""
    realm = state.get("realm") or {"kind": "hall"}
    key = realm_key(realm)
    target = None
    if len(parts) == 4:
        try:
            target = _clean_chest_pos([int(v) for v in parts[1:]])
        except (ValueError, TypeError):
            command_notice(c, state, "Use /lock or /lock <x> <y> <z>.")
            return
    elif len(parts) != 1:
        command_notice(c, state, "Use /lock or /lock <x> <y> <z>.")
        return
    with lock:
        data = load_chest_data(key)
        cells = data["cells"]
        if target is not None:
            pkey = pos_key(target)
            if pkey not in cells:
                command_notice(c, state, "There is no chest at "
                               f"{target[0]}, {target[1]}, {target[2]}.")
                return
        else:
            hit = chest_look_target(state, cells) or chest_nearest(state, cells)
            if hit is None:
                command_notice(c, state, "Look at a chest (or stand within "
                               "4 blocks of one) to lock it.")
                return
            target = hit
            pkey = pos_key(target)
        members = chest_box_members(cells, pkey)
        lock_info = chest_box_lock(cells, pkey)
        if lock_info is not None:
            if lock_info["id"] != state["id"] and not is_admin(state):
                who = lock_info["name"] or "another player"
                command_notice(c, state, f"Only {who} or an admin can "
                               "unlock this chest.")
                return
            for member in members:
                cells[member]["lock"] = None
            data["revision"] = int(data.get("revision", 0)) + 1
            save_chest_data(key, data)
            command_notice(c, state, "Chest unlocked.")
            return
        if (realm.get("kind") == "home" and realm.get("owner") != state["id"]
                and not is_admin(state)):
            command_notice(c, state, "Only the Home owner can lock chests here.")
            return
        entry = {"id": state["id"], "name": state.get("name") or ""}
        for member in members:
            cells[member]["lock"] = dict(entry)
        data["revision"] = int(data.get("revision", 0)) + 1
        save_chest_data(key, data)
        command_notice(c, state, "Chest locked.")


def dot_command(c, state, text):
    """Local cheat commands. A dot-prefixed line never reaches world chat."""
    parts = text.split()
    head = parts[0].lower() if parts else ""
    raw = text.strip().split(None, 1)
    arg_text = raw[1].strip() if len(raw) == 2 else ""
    if arg_text[:1] in ("'", '"') and len(arg_text) >= 2 and arg_text[-1] == arg_text[0]:
        arg_text = arg_text[1:-1].strip()
    if head == ".c" and len(parts) == 1:
        current = state.get("mode", "survival")
        set_player_mode(c, state, "survival" if current == "creative" else "creative")
    elif head in (".gamemode", ".gm") and len(parts) == 2:
        mode = {"0": "survival", "1": "creative", "2": "spectator",
                "survival": "survival", "creative": "creative",
                "spectator": "spectator"}.get(parts[1].lower())
        if mode:
            set_player_mode(c, state, mode)
        else:
            command_notice(c, state, "Use /gamemode survival, creative, or spectator.")
    elif head in (".creative", ".survival", ".spectator") and len(parts) == 1:
        set_player_mode(c, state, head[1:])
    elif parse_time_command(text) is not None:
        action, value = parse_time_command(text)
        handle_time_command(c, state, action, value)
    elif head == ".seed" and len(parts) == 1:
        command_notice(c, state, current_seed_text(state))
    elif head in (".pos", ".coords") and len(parts) == 1:
        command_notice(c, state, position_text(state))
    elif head in (".setspawn", ".spawnpoint") and len(parts) == 1:
        set_spawn_here(c, state)
    elif head == ".tp":
        tp_command(c, state, parts, arg_text)
    elif head in (".up", ".down"):
        teleport_vertical(c, state, parts, 1 if head == ".up" else -1)
    elif head in (".tpa", ".tpahere"):
        if not arg_text:
            command_notice(c, state, f"Use {head} <player>")
        else:
            wanted = arg_text.lstrip("@").casefold()
            with lock:
                peers = [peer for peer in SESSIONS.values()
                         if peer.get("joined") and isinstance(peer.get("name"), str)]
            target = next((peer for peer in peers
                           if peer["name"].casefold() == wanted), None)
            if target is None:
                matches = [peer for peer in peers
                           if peer["name"].casefold().startswith(wanted)]
                if len(matches) == 1:
                    target = matches[0]
            if target is None:
                command_notice(c, state, f"No online player named {arg_text}.")
            elif target["id"] == state["id"]:
                command_notice(c, state, "You cannot teleport to yourself.")
            elif request_teleport(c, state, target["id"], here=head == ".tpahere"):
                command_notice(c, state, f"Teleport request sent to {target['name']}.")
    elif head in (".tpaccept", ".tpyes"):
        requester_id = None
        if arg_text:
            wanted = arg_text.lstrip("@").casefold()
            with lock:
                peers = [peer for peer in SESSIONS.values()
                         if peer.get("joined") and isinstance(peer.get("name"), str)]
            target = next((peer for peer in peers
                           if peer["name"].casefold() == wanted), None)
            if target is None:
                matches = [peer for peer in peers
                           if peer["name"].casefold().startswith(wanted)]
                if len(matches) == 1:
                    target = matches[0]
            if target is not None:
                requester_id = target["id"]
        else:
            now = time.monotonic()
            with lock:
                pending = [(_teleport_expiry(entry), req)
                           for (req, dest), entry in TELEPORT_REQUESTS.items()
                           if dest == state["id"] and _teleport_expiry(entry) > now]
            if pending:
                requester_id = max(pending)[1]
        if requester_id is None:
            command_notice(c, state, "No pending teleport request.")
        else:
            accept_teleport(c, state, requester_id)
    elif head in (".tpdeny", ".tpno"):
        requester_id = None
        with lock:
            now = time.monotonic()
            if arg_text:
                wanted = arg_text.lstrip("@").casefold()
                for (req, dest), entry in list(TELEPORT_REQUESTS.items()):
                    expiry = _teleport_expiry(entry)
                    if dest != state["id"] or expiry <= now:
                        continue
                    peer = SESSIONS.get(req)
                    if (peer and isinstance(peer.get("name"), str)
                            and peer["name"].casefold().startswith(wanted)):
                        requester_id = req
                        break
            else:
                pending = [(_teleport_expiry(entry), req)
                           for (req, dest), entry in TELEPORT_REQUESTS.items()
                           if dest == state["id"] and _teleport_expiry(entry) > now]
                if pending:
                    requester_id = max(pending)[1]
            if requester_id is not None:
                TELEPORT_REQUESTS.pop((requester_id, state["id"]), None)
        if requester_id is None:
            command_notice(c, state, "No pending teleport request.")
        else:
            requester = SESSIONS.get(requester_id)
            if requester is not None:
                try:
                    send(CLIENTS[requester_id], {"type": "error",
                                                 "message": f"{state['name']} denied the teleport request."})
                except (OSError, KeyError):
                    pass
            command_notice(c, state, "Teleport request denied.")
    elif head == ".speed":
        if not is_admin(state):
            command_notice(c, state, "Speed is admin-only.")
        elif len(parts) != 2 or parts[1] not in ("1", "2", "3", "4", "5"):
            command_notice(c, state, "Use /speed <1-5>.")
        else:
            command_notice(c, state, "Speed is handled by the clientside mod.")
    elif head == ".pos1" and len(parts) == 1:
        worldedit_select(c, state, 1)
    elif head == ".pos2" and len(parts) == 1:
        worldedit_select(c, state, 2)
    elif head == ".set":
        worldedit_set(c, state, arg_text)
    elif head == ".replace":
        worldedit_replace(c, state, arg_text)
    elif head == ".copy":
        worldedit_copy(c, state, arg_text)
    elif head == ".paste":
        worldedit_paste(c, state, arg_text)
    elif head == ".undo":
        worldedit_undo(c, state, arg_text)
    elif head in (".realm", ".dimension"):
        if not arg_text or arg_text.casefold() == "list":
            if arg_text.casefold() == "list":
                send_realm_list(c, state)
                for line in realm_list_lines(state=state):
                    command_notice(c, state, line)
            else:
                command_notice(c, state, realm_info_text(state))
        elif arg_text.casefold() == "random":
            dimensions = realm_catalog()
            current = (state.get("realm") or {}).get("key")
            candidates = [d for d in dimensions if d.get("key") != current] or dimensions
            if not candidates:
                command_notice(c, state, "No realms in the realm list yet.")
            else:
                entry = random.choice(candidates)
                join_realm(c, state, {"kind": "dimension", "key": entry["key"]}, server_push=True)
                command_notice(c, state, f"Joining {entry.get('title') or entry['key']}")
        else:
            target, label, kind = resolve_local_realm(state, arg_text)
            if target is None:
                command_notice(c, state, f"Unknown realm: {arg_text}")
            else:
                join_realm(c, state, target, server_push=True)
                suffix = "'s realm" if kind == "player" else ""
                command_notice(c, state, f"Joining {label}{suffix}")
    elif head == ".realms":
        send_realm_list(c, state)
        for line in realm_list_lines(arg_text, state):
            command_notice(c, state, line)
    elif head in (".go", ".goto", ".join"):
        if not arg_text:
            command_notice(c, state, "Use /go <realm name>")
        else:
            target, label, kind = resolve_local_realm(state, arg_text)
            if target is None:
                command_notice(c, state, f"Unknown realm: {arg_text}")
            else:
                join_realm(c, state, target, server_push=True)
                suffix = "'s realm" if kind == "player" else ""
                command_notice(c, state, f"Joining {label}{suffix}")
    elif head == ".where":
        where_command(c, state, arg_text)
    elif head == ".home" and len(parts) == 1:
        join_realm(c, state, {"kind": "home", "owner": state["id"]}, server_push=True)
        command_notice(c, state, "Joining Home")
    elif head == ".visit":
        if not arg_text:
            command_notice(c, state, "Use /visit <player>")
        else:
            wanted = arg_text.lstrip("@").casefold()
            with lock:
                peers = [peer for peer in SESSIONS.values()
                         if peer.get("joined") and isinstance(peer.get("name"), str)]
            target = next((peer for peer in peers
                           if peer["name"].casefold() == wanted), None)
            if target is None:
                matches = [peer for peer in peers
                           if peer["name"].casefold().startswith(wanted)]
                if len(matches) == 1:
                    target = matches[0]
            if target is None:
                command_notice(c, state, f"No online player named {arg_text}.")
            elif target["id"] == state["id"]:
                command_notice(c, state, "That is your own Home.")
            else:
                join_realm(c, state, {"kind": "home", "owner": target["id"]}, server_push=True)
                command_notice(c, state, f"Joining {target['name']}'s home")
    elif head == ".flat":
        flat_command(c, state, arg_text)
    elif head == ".random" and len(parts) == 1:
        dimensions = realm_catalog()
        current = (state.get("realm") or {}).get("key")
        candidates = [d for d in dimensions if d.get("key") != current] or dimensions
        if not candidates:
            command_notice(c, state, "No realms in the realm list yet.")
        else:
            entry = random.choice(candidates)
            join_realm(c, state, {"kind": "dimension", "key": entry["key"]}, server_push=True)
            command_notice(c, state, f"Joining {entry.get('title') or entry['key']}")
    elif head in (".global", ".world", ".friends"):
        if not arg_text:
            command_notice(c, state, f"Use {head} <message>")
        else:
            channel_chat(c, state, {"text": arg_text,
                                    "global": head == ".global",
                                    "friends": head == ".friends"},
                         discord_explicit=head == ".global")
    elif head == ".hub" and len(parts) == 1:
        # In OUR Hub the server owns the answer: from /edit this reloads the
        # read-only Hub (the joined frame carries editable:false), and in the
        # read-only Hub it is just a notice - no join, no reload.  Anywhere
        # else it is a normal Hub join.
        if is_hub(state.get("realm")) and not state.get("hub_editable"):
            command_notice(c, state, "Already in the Hub.")
        else:
            join_realm(c, state, {"kind": "hall"}, hub_editable=False, server_push=True)
            command_notice(c, state, "Joining the Hub")
    elif head == ".hubportal":
        hubportal_command(c, state, arg_text)
    elif head == ".edit" and len(parts) == 1:
        if not is_admin(state):
            command_notice(c, state, "Hub editing is admin-only.")
        else:
            join_realm(c, state, {"kind": "hall"}, hub_editable=True, server_push=True)
            command_notice(c, state, "Joining the Hub in edit mode")
    elif head == ".hall" and len(parts) == 1:
        join_realm(c, state, REAL_HALL, server_push=True)
        command_notice(c, state, "Joining the real Hall")
    elif head == ".hall":
        command_notice(c, state, "Use /hall")
    elif head == ".rejoin" and len(parts) == 1:
        rejoin_command(c, state)
    elif head in (".msg", ".message", ".tell", ".whisper", ".w", ".dm"):
        message_command(c, state, arg_text)
    elif head in (".r", ".reply"):
        reply_command(c, state, arg_text)
    elif head == ".killall" and len(parts) == 1:
        kill_all_mobs(c, state)
    elif head in (".d", ".drop") and len(parts) in (2, 3):
        try:
            item_id = int(parts[1])
            count = int(parts[2]) if len(parts) == 3 else 1
        except ValueError:
            command_notice(c, state, "use .d <item> [count]")
            return
        if not (1 <= item_id <= 65535 and 1 <= count <= 64):
            command_notice(c, state, "use .d <item> [count]")
            return
        spawn_ground_item(c, state, item_id, count)
    elif head in (".heads", ".head") and len(parts) == 1:
        command_notice(c, state, "sending head1..head5")
        send_head_tests(c, state)
    elif head in (".tests", ".test") and len(parts) == 1:
        command_notice(c, state, "sending test1..test15")
        send_notice_tests(c, state, reset=True)
    elif head in (".g", ".dupe"):
        command_notice(c, state, "inventory grants need the proxy; the local server can .d")
    elif head == ".supporter":
        supporter_command(c, state, parts, arg_text)
    elif head == ".potling":
        potling_command(c, state, parts, arg_text)
    elif head == ".supporterraw":
        supporter_raw_command(c, state, parts, arg_text)
    elif head == ".lock":
        chest_lock_command(c, state, parts)
    else:
        command_notice(c, state, f"unknown cheat command: {head}")


BATTERY_NEXT = [0]


def notice_test_frames(realm):
    """Verified non-fatal shapes only, labelled testN with the send time.

    Delivered and survived in a real client: styled variants, death_notice,
    friend_added. moderated, join_leave, friend_removed and the untested guessed
    types are excluded: moderated and supporter_chat are fatal.
    """
    stamp = time.strftime("%H:%M:%S")
    sid = "f" * 32
    fake = {"id": "c" * 32, "name": "CHEATS", "realm": realm}
    return [
        ("test1 styled local", {"type": "styled_chat", "from": {"id": sid, "name": "", "realm": realm},
                                "text": f"test1 styled senderless local {stamp}", "global": False, "style": "plain"}),
        ("test2 styled global", {"type": "styled_chat", "from": {"id": sid, "name": "", "realm": realm},
                                 "text": f"test2 styled senderless global {stamp}", "global": True, "style": "plain"}),
        ("test3 styled cheats pebble", {"type": "styled_chat", "from": {"id": sid, "name": "CHEATS", "realm": realm},
                                         "text": f"test3 styled CHEATS pebble {stamp}", "global": True, "style": "pebble"}),
        ("test4 styled gold", {"type": "styled_chat", "from": {"id": sid, "name": "GOLD", "realm": realm},
                               "text": f"test4 styled GOLD {stamp}", "global": True, "style": "gold"}),
        ("test5 death_notice", {"type": "death_notice", "victim": fake, "cause": f"test5 death_notice {stamp}"}),
        ("test6 friend_added", {"type": "friend_added", "player": fake}),
    ]


def send_notice_tests(c, state, reset=False):
    if reset:
        BATTERY_NEXT[0] = 0
    realm = state.get("realm") or {"kind": "hall"}
    frames = notice_test_frames(realm)
    start = BATTERY_NEXT[0]

    def run():
        for index in range(start, len(frames)):
            label, packet = frames[index]
            time.sleep(2.0)
            try:
                send(c, packet)
                BATTERY_NEXT[0] = index + 1
                log(f"notice test sent: {label}")
            except OSError:
                return
    threading.Thread(target=run, daemon=True).start()


def send_head_tests(c, state):
    """Senderless styled_chat with different sender ids, to find one without a head."""
    realm = state.get("realm") or {"kind": "hall"}
    variants = [
        ("head1 all-f", "f" * 32),
        ("head2 zero", "0" * 32),
        ("head3 empty", ""),
        ("head4 short", "0"),
        ("head5 own", state["id"]),
    ]

    def run():
        for text, ident in variants:
            time.sleep(1.5)
            packet = {"type": "styled_chat", "from": {"id": ident, "name": "", "realm": realm},
                      "text": text, "global": True, "style": "plain"}
            try:
                send(c, packet)
                log(f"head test sent: {text}")
            except OSError:
                return
    threading.Thread(target=run, daemon=True).start()


def schedule_leave(state):
    ident = state["id"]
    marker = object()
    def finish():
        with lock:
            pending = PENDING_LEAVES.get(ident)
            if pending is None or pending[0] is not marker:
                return
            PENDING_LEAVES.pop(ident, None)
            if ident not in CLIENTS:
                announce_connection(state, False)
    timer = threading.Timer(NOTICE_GRACE, finish)
    timer.daemon = True
    PENDING_LEAVES[ident] = (marker, timer)
    timer.start()



def announce_death(state, cause):
    if not isinstance(cause, str) or not re.fullmatch(r"[A-Za-z0-9_ -]{1,48}", cause):
        cause = "unknown causes"
    # The dying client prints its own "X was slain by Y." line from the kill it
    # simulated, so it is excluded below. The other clients in the realm get the
    # plain error line, the same headless shape the join notices use; a
    # death_notice (or a styled_chat copy) would add a second '>>' line.
    if cause in ("skeleton", "peeper", "skull"):
        text = f"{state['name']} was slain by {cause}"
    else:
        text = f"{state['name']} died ({cause})"
    if not vanish_mod.hidden(state, PRIVATE_VANISH):
        notice = {"type": "error", "message": text}
        with lock:
            for ident, peer in list(SESSIONS.items()):
                if (ident != state["id"] and peer.get("joined")
                        and peer.get("realm") == state.get("realm") and ident in CLIENTS):
                    try:
                        send(CLIENTS[ident], notice)
                    except (OSError, KeyError):
                        pass

def player_mode(state):
    mode = state.get("mode")
    if isinstance(mode, str) and mode:
        return mode
    if state.get("id"):
        mode = load_player(state["id"]).get("mode", "survival")
        if isinstance(mode, str) and mode:
            return mode
    return "survival"


def refresh_sim(realm, prefer=None):
    """Assign one local simulation authority per realm; never cross realms."""
    if not SYNC_SIM or not realm:
        return
    with lock:
        key = realm_key(realm)
        sim = SIM_REALMS.setdefault(key, {"leader": None, "clock": None})
        peers = [ident for ident, peer in SESSIONS.items()
                 if peer.get("joined") and realm_key(peer.get("realm")) == key and ident in CLIENTS]
        peers.sort()
        if is_hub(realm):
            # The Hub has no client authority: the server owns its shared state
            # (clock, potlings, snowman), so mob_roles never names a player and
            # every Hub client is an equal follower.
            sim["leader"] = None
            hub_clock = hub_clock_snapshot(key)
            for ident in peers:
                peer_realm = SESSIONS[ident].get("realm") or realm
                if realm_key(peer_realm) != key:
                    peer_realm = realm
                try:
                    send(CLIENTS[ident], {"type": "mob_roles", "realm": peer_realm,
                                          "authority": HUB_NO_AUTHORITY, "peers": peers})
                    send(CLIENTS[ident], {"type": "clock", "realm": peer_realm,
                                          "lead": False, "clock": dict(hub_clock), "snap": True})
                except (OSError, KeyError):
                    pass
            hub_potling_join(key)
            return
        previous = sim["leader"]
        # Spectator clients do not simulate mobs; prefer a non-spectator peer
        # as authority (earliest-connected wins among equals). `prefer` lets a
        # follower that just spawned a mob locally take over simulation.
        active = [ident for ident in peers if player_mode(SESSIONS[ident]) != "spectator"]
        pool = active or peers
        # A Hub join never demotes the parked clients: Hub creatures are owned
        # locally, so an authority change (even to/from a spectator) must not
        # drop them. Keep the previous leader while it is an active peer; a
        # spectator authority is replaced (it runs no potlings).
        if is_hub(realm) and previous in active:
            sim["leader"] = previous
        elif prefer and prefer in pool:
            sim["leader"] = prefer
        elif previous in pool:
            sim["leader"] = previous
        elif previous is None:
            sim["leader"] = pool[0] if pool else None
        else:
            # The old authority left this realm, disconnected or became a
            # spectator: pick a random remaining active peer as the new leader.
            sim["leader"] = random.choice(pool) if pool else None
        leader = sim["leader"]
        peers.sort()
        changed = previous != leader
        for ident in peers:
            try:
                send(CLIENTS[ident], {"type": "mob_roles", "realm": realm,
                                     "authority": leader, "peers": peers})
                if changed or ident != leader:
                    send(CLIENTS[ident], {"type": "clock", "realm": realm,
                                         "lead": ident == leader, "clock": sim["clock"], "snap": True})
            except (OSError, KeyError):
                pass
        # The potling cycle follows the authority: resend the current cycle
        # right after the lead clock so ids stay matchable across a handover.
        if changed and is_hub(realm):
            hub_potling_join(key)

def promote_sim_authority(state):
    """Make a follower that spawned a mob locally the realm's authority."""
    realm = state.get("realm")
    if not SYNC_SIM or not state.get("joined") or not realm or not state.get("id"):
        return
    # In the Hub every client owns its creatures: a join must never demote the
    # parked clients (a follower loses its locally owned mobs), and the
    # potlings do not depend on who is authority.
    if is_hub(realm):
        return
    with lock:
        sim = SIM_REALMS.setdefault(realm_key(realm), {"leader": None, "clock": None})
        if sim.get("leader") == state["id"]:
            return
    refresh_sim(realm, prefer=state["id"])


# ---------------------------------------------------------------------------
# Server-authored Hub clock (C# parity: Features/HubClock.cs).
#
# The Hub used to follow one player's client simulation. With no client
# authority the server runs the clock itself. Evidence: the dev log's Hall
# clock keeps `time` 18000.0 (fixed midnight, daylight speed 0), cycles `sky`
# 0/1/2 and counts `left`/`spell_left` down. The client's exact weather state
# machine is not reverse-engineered, so the phase lengths are modelled (a
# 300 s sky phase and a 140 s spell inside a 300 s cycle) to stay
# deterministic and identical on every client.
# ---------------------------------------------------------------------------
HUB_NO_AUTHORITY = ""
HUB_CLOCK = {}  # realm key -> elapsed seconds since the server clock epoch
HUB_CLOCK_TIME = 18000.0
HUB_CLOCK_SKY_PHASE = 300.0
HUB_CLOCK_SKY_COUNT = 3
HUB_CLOCK_SPELL_CYCLE = 300.0
HUB_CLOCK_SPELL_ON = 140.0


def hub_clock_snapshot(key, advance=0.0):
    elapsed = HUB_CLOCK.get(key, 0.0) + max(0.0, advance)
    HUB_CLOCK[key] = elapsed
    left = HUB_CLOCK_SKY_PHASE - elapsed % HUB_CLOCK_SKY_PHASE
    if left <= 1e-9 or left >= HUB_CLOCK_SKY_PHASE:
        left = HUB_CLOCK_SKY_PHASE
    sky = int(elapsed // HUB_CLOCK_SKY_PHASE) % HUB_CLOCK_SKY_COUNT
    spell_phase = elapsed % HUB_CLOCK_SPELL_CYCLE
    spell = spell_phase < HUB_CLOCK_SPELL_ON
    return {"time": HUB_CLOCK_TIME, "sky": sky, "left": round(left, 3),
            "spell": spell,
            "spell_left": round(HUB_CLOCK_SPELL_ON - spell_phase if spell else 0.0, 3)}


def hub_clock_tick(seconds):
    """Advance the Hub clock and push it to every Hub client (no authority)."""
    with lock:
        groups = {}
        for ident, peer in SESSIONS.items():
            if peer.get("joined") and is_hub(peer.get("realm")) and ident in CLIENTS:
                groups.setdefault(realm_key(peer.get("realm")), []).append(
                    (ident, peer.get("realm")))
        for key, members in groups.items():
            snapshot = hub_clock_snapshot(key, max(0.0, seconds))
            for ident, realm in members:
                try:
                    send(CLIENTS[ident], {"type": "clock", "realm": realm,
                                          "lead": False, "clock": dict(snapshot),
                                          "snap": False})
                except (OSError, KeyError):
                    pass


def hub_clock_loop():
    last = time.monotonic()
    while True:
        now = time.monotonic()
        try:
            hub_clock_tick(now - last)
        except Exception as exc:  # the loop must survive a bad frame
            log(f"hub clock loop error: {exc!r}")
        last = now
        time.sleep(2.0)


def finite_number(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False

def flatten_mob_notes(raw_notes):
    """Convert Frame.notes ([(player_id, [MobNote])]) to the server's flat list."""
    if not isinstance(raw_notes, list):
        return []
    notes = []
    for entry in raw_notes[:256]:
        if isinstance(entry, dict):
            notes.append(entry)
        elif (isinstance(entry, list) and len(entry) == 2
              and isinstance(entry[1], list)):
            for note in entry[1][:256]:
                if isinstance(note, dict):
                    notes.append(note)
        elif isinstance(entry, list) and all(isinstance(n, dict) for n in entry):
            notes.extend(entry[:256])
        if len(notes) >= 512:
            break
    notes = notes[:512]
    try:
        if len(json.dumps(notes, separators=(",", ":"))) > 65536:
            return []
    except (TypeError, ValueError, OverflowError):
        return []
    return notes


def relay_sim(state, msg):
    realm = state.get("realm")
    if not SYNC_SIM or not state.get("joined") or not realm:
        return
    # The Hub has no client authority: the server authors its clock and owns
    # its creatures, so a Hub client's clock/mob_frame is never relayed.
    # living_mobs still goes through store_living_mobs (the one-per-world rule).
    if is_hub(realm):
        return
    with lock:
        sim = SIM_REALMS.get(realm_key(realm))
        if not sim or sim.get("leader") != state["id"]:
            return
        if msg["type"] == "clock":
            clock = msg.get("clock")
            if (not isinstance(clock, dict) or len(json.dumps(clock)) > 2048
                    or not all(finite_number(clock.get(k))
                               for k in ("time", "left", "spell_left"))
                    or type(clock.get("sky")) is not int or not 0 <= clock["sky"] < 2**32
                    or type(clock.get("spell")) is not bool
                    or ("ticks" in clock and (type(clock["ticks"]) is not int or not 0 <= clock["ticks"] < 2**64))):
                return
            sim["clock"] = clock
            packet = {"type": "clock", "realm": realm, "lead": False, "clock": clock, "snap": False}
        else:
            frame = msg.get("frame")
            if not isinstance(frame, dict) or len(json.dumps(frame)) > 262144:
                return
            notes = flatten_mob_notes(frame.get("notes"))
            frame = {k: v for k, v in frame.items() if k != "notes"}
            # The Hub's shopkeepers (snowman/frog/goblin) are fixed,
            # client-placed NPCs. Relaying another client's folk/shops state
            # lets its simulation re-home them: on an authority handoff the
            # survivor applies the departed client's last frame and the
            # shopkeepers walk off their shop positions. The mob list IS
            # relayed: the Hub has one mob authority and its frame is the
            # shared creature state. `full` is read only by the folk applier
            # (a once-per-realm latch), so it is dropped together with folk:
            # arming that latch without the folk data it accompanies can only
            # confuse the follower. The mobs apply path ignores it.
            if is_hub(realm):
                for key in ("folk", "folk_gone", "shops", "full"):
                    frame.pop(key, None)
            if len(json.dumps(frame, separators=(",", ":"))) > 262144:
                return
            sim["frame"] = frame
            sim["notes"] = notes
            packet = {"type": "mob_frame", "realm": realm,
                      "frame": frame, "notes": notes}
        for ident, peer in list(SESSIONS.items()):
            if ident == state["id"] or not peer.get("joined"):
                continue
            if realm_key(peer.get("realm")) != realm_key(realm):
                continue
            out = packet
            if peer.get("realm") != realm:
                out = dict(packet)
                out["realm"] = peer.get("realm")
            try:
                send(CLIENTS[ident], out)
            except (OSError, KeyError):
                pass


def relay_shots(state, shots):
    realm = state.get("realm")
    if not SYNC_SIM or not state.get("joined") or not realm:
        return
    if (not isinstance(shots, list) or len(shots) > 256
            or len(json.dumps(shots, separators=(",", ":"))) > 16384):
        return
    packet = {"type": "shots", "realm": realm, "by": state["id"],
              "shots": shots}
    broadcast_realm(realm, packet, exclude=state["id"])


def store_living_mobs(state, msg):
    realm = state.get("realm")
    if not SYNC_SIM or not state.get("joined") or not realm:
        return
    lives = msg.get("lives")
    if (not isinstance(lives, list) or len(lives) > 512
            or len(json.dumps(lives, separators=(",", ":"))) > 65536):
        return
    with lock:
        sim = SIM_REALMS.setdefault(realm_key(realm),
                                    {"leader": None, "clock": None})
        if sim.get("living_by") != state["id"]:
            log(f"living_mobs from {state.get('name')} ({len(lives)} lives)")
        sim["living"] = lives
        sim["living_by"] = state["id"]


HUB_POTLING_ID_TAG = 0x70000000
HUB_POTLING_ID_MASK = 0xF00000F0


def is_hub_potling_id(value):
    """True for the deterministic ids the Hub cycle assigns (0x70000000 tag, ring 0..9)."""
    value &= 0xFFFFFFFF
    return (value & HUB_POTLING_ID_MASK) == HUB_POTLING_ID_TAG and (value & 0xF) <= 9


def relay_mob_hit(state, hit):
    realm = state.get("realm")
    if not SYNC_SIM or not state.get("joined") or not realm or not isinstance(hit, dict):
        return
    if (type(hit.get("i")) is not int or type(hit.get("damage")) is not int
            or not isinstance(hit.get("from"), list) or len(hit["from"]) != 3
            or not all(finite_number(v) for v in hit["from"])
            or len(json.dumps(hit)) > 2048):
        return
    packet = {"type": "mob_hit", "realm": realm, "by": state["id"], "hit": hit}
    if is_hub(realm):
        # Hub potlings are invulnerable (hub_potlings.immune): never relay a
        # hit that targets one.  Everything else goes to every other Hub
        # client, so reactions do not depend on the sim authority.
        if is_hub_potling_id(hit["i"]):
            return
        broadcast_realm(realm, packet, exclude=state["id"])
        return
    with lock:
        leader = SIM_REALMS.get(realm_key(realm), {}).get("leader")
        if leader and leader != state["id"]:
            try:
                send(CLIENTS[leader], packet)
            except (OSError, KeyError):
                pass

HUB_POTLING = {"cycle": 0, "realms": {}, "immediate": set()}


def hub_potling_cycle_message(cycle):
    """0x01 0x11 C<letter>#<cycle>: the Hub cycle marker (chat_notice slot)."""
    return ("\u0001\u0011C" + chr(ord("A") + abs(cycle) % 26)
            + "#" + format(abs(cycle) & 0x7FFFF, "08x"))


def hub_potling_kill_message(ids):
    """0x01 0x12 k<8 hex per id>: remove specific local mob record ids."""
    return "\u0001\u0012k" + "".join(format(int(m) & 0xFFFFFFFF, "08x") for m in ids)


def hub_potling_join(key):
    HUB_POTLING["immediate"].add(key)


def hub_potling_tick(now=None):
    """Send the current cycle to EVERY ready Hub client.

    The Hub has no mob authority any more: the cycle is idempotent and every
    client derives the same deterministic potling ids, so all of them run it.
    A join resends the current cycle so the ids stay matchable.
    """
    if not HUB_POTLINGS_ENABLED:
        return
    now = time.monotonic() if now is None else now
    with lock:
        groups = {}
        for ident, peer in SESSIONS.items():
            if not (peer.get("joined") and is_hub(peer.get("realm")) and ident in CLIENTS):
                continue
            groups.setdefault(realm_key(peer.get("realm")), []).append(ident)
        realms = HUB_POTLING["realms"]
        for key in list(realms):
            if key not in groups:
                realms.pop(key, None)
        HUB_POTLING["immediate"] &= set(groups)
        for key, idents in groups.items():
            # Hub creatures are server-owned and identical on every client: the
            # cycle marker goes to EVERY ready non-spectator client (the cycle
            # is idempotent and every client derives the same deterministic
            # ids), not to one authority. The spawner only paces the ticker.
            ready = [i for i in idents
                     if SESSIONS[i].get("client_info")
                     and SESSIONS[i].get("pos") is not None
                     and player_mode(SESSIONS[i]) != "spectator"]
            if not ready:
                continue
            spawner = ready[0]
            entry = realms.get(key)
            immediate = key in HUB_POTLING["immediate"]
            if entry is None:
                realms[key] = [now + 60.0, spawner]
            elif now >= entry[0]:
                HUB_POTLING["cycle"] += 1
                realms[key] = [now + 60.0, spawner]
            elif immediate or entry[1] != spawner:
                realms[key] = [entry[0], spawner]
            else:
                continue
            HUB_POTLING["immediate"].discard(key)
            cycle = HUB_POTLING["cycle"]
            message = hub_potling_cycle_message(cycle)
            sent = 0
            for ident in ready:
                try:
                    send(CLIENTS[ident], {"type": "error", "message": message})
                    sent += 1
                except (OSError, KeyError):
                    pass
            log(f"hub potling cycle {cycle} broadcast to {sent} client(s) in {key}")


def hub_potling_loop():
    while True:
        try:
            hub_potling_tick()
            potling_drain_carries()
        except Exception as exc:  # the loop must survive a bad frame
            log(f"hub potling loop error: {exc!r}")
        time.sleep(1.0)


# ---- potling travel (C# parity: GameServer.Potlings.cs) -------------------
# A player leaving OUR Hub through a door carries one potling along: the 2103
# client only moves mobs between realms on a player portal transit
# (.opencode-findings/2103/potling-travel-client.md), so the server models the
# carry.  Each account receives at most one potling per window (default 24 h),
# persisted in its player JSON.
POTLING_TRAVEL = {"window": float(os.environ.get("PEBBLE_POTLING_WINDOW_HOURS", "24")),
                  "carries": [], "grants": {}, "carry_seq": 0}
POTLING_SPAWN_MARKER = 0x16
HUB_POTLING_IDS = set()


def potling_spawn_message(mob_id, x, y, z):
    """0x01 0x16 S<id><x><y><z>: spawn one potling (1/64 block fixed point)."""
    def fixed(value):
        return format(int(round(float(value) * 64.0)) & 0xFFFFFFFF, "08x")
    return ("\u0001" + chr(POTLING_SPAWN_MARKER) + "S"
            + format(int(mob_id) & 0xFFFFFFFF, "08x")
            + fixed(x) + fixed(y) + fixed(z))


def potling_grant_at(ident):
    if ident in POTLING_TRAVEL["grants"]:
        return POTLING_TRAVEL["grants"][ident]
    value = load_player(ident).get("potling_granted_at")
    at = float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None
    POTLING_TRAVEL["grants"][ident] = at
    return at


def potling_set_grant(ident, at):
    POTLING_TRAVEL["grants"][ident] = at
    player = load_player(ident)
    if at is None:
        player.pop("potling_granted_at", None)
        player.pop("potling_granted_id", None)
    else:
        player["potling_granted_at"] = float(at)
    save_player(ident, player)


def potling_kill_born(key, except_id):
    """Kill the older portal-born potlings of a realm before a new one arrives."""
    with lock:
        living = (SIM_REALMS.get(key) or {}).get("living") or []
        realm = next((peer.get("realm") for ident, peer in SESSIONS.items()
                      if peer.get("joined") and realm_key(peer.get("realm")) == key
                      and ident in CLIENTS), None)
    kills = []
    for life in living:
        if not isinstance(life, dict) or life.get("kind") != 15:
            continue
        try:
            ident = int(life.get("id")) & 0xFFFFFFFF
        except (TypeError, ValueError):
            continue
        if ident != except_id and is_hub_potling_id(ident) and ident not in kills:
            kills.append(ident)
    if kills and realm:
        broadcast_realm(realm, {"type": "error", "message": hub_potling_kill_message(kills)})


def potling_deliver(key, mob_id, preferred=None):
    """Grant one potling to one account of a realm, or only notice the others."""
    now = time.time()
    window = POTLING_TRAVEL["window"] * 3600.0
    with lock:
        receivers = [ident for ident, peer in SESSIONS.items()
                     if peer.get("joined") and realm_key(peer.get("realm")) == key
                     and ident in CLIENTS and player_mode(peer) != "spectator"]
        realm = next((dict(SESSIONS[ident]["realm"]) for ident in receivers), None)
    if not receivers:
        log(f"potling {mob_id:08x} arrived in {key}: nobody there")
        return
    accounts = [(ident, potling_grant_at(ident)) for ident in receivers]
    eligible = [ident for ident, at in accounts if at is None or now - at >= window]
    if preferred in eligible:
        chosen = preferred
    elif eligible:
        chosen = sorted(((at if at is not None else 0.0, ident)
                         for ident, at in accounts if ident in eligible))[0][1]
    else:
        chosen = None
    if chosen is None:
        # Nobody may receive it: every account in the realm is inside its
        # window, so the potling hops back and only the notice is sent.
        for ident, _ in accounts:
            peer = SESSIONS.get(ident)
            if peer and ident in CLIENTS:
                command_notice(CLIENTS[ident], peer,
                               "A potling peeked through your portal but hopped back - "
                               "you already had one today.")
        log(f"potling {mob_id:08x} arrived in {key}: all receivers in window")
        return
    potling_set_grant(chosen, now)
    # The potling leaves the Hub copies (it travelled).
    broadcast_realm({"kind": "hall"},
                    {"type": "error", "message": hub_potling_kill_message([mob_id])})
    potling_kill_born(key, except_id=mob_id)
    HUB_POTLING_IDS.add(mob_id)
    peer = SESSIONS.get(chosen) or {}
    pos = peer.get("pos")
    if not (isinstance(pos, list) and len(pos) == 3
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in pos)):
        pos = [0.0, 65.0, 0.0]
    if realm is None:
        realm = {"kind": "dimension", "key": key.split(":", 1)[-1]}
    broadcast_realm(realm, {"type": "error",
                            "message": potling_spawn_message(mob_id, pos[0] + 1.5, pos[1], pos[2])})
    if chosen in CLIENTS:
        command_notice(CLIENTS[chosen], peer, "A potling hopped through your portal!")
    log(f"potling {mob_id:08x} travelled from the Hub to {chosen} in {key}")


def potling_drain_carries():
    """Deliver potlings carried by Hub -> world joins (outside the join lock)."""
    with lock:
        entries = POTLING_TRAVEL["carries"]
        POTLING_TRAVEL["carries"] = []
    for ident, key in entries:
        with lock:
            peer = SESSIONS.get(ident)
            if peer is None or not peer.get("joined") or realm_key(peer.get("realm")) != key:
                continue  # the player left: drop the carry
            if peer.get("pos") is None:
                # The arrival pose has not landed yet: keep it for a later tick.
                POTLING_TRAVEL["carries"].append((ident, key))
                continue
        now = time.time()
        if potling_grant_at(ident) is not None and now - potling_grant_at(ident) < POTLING_TRAVEL["window"] * 3600.0:
            command_notice(CLIENTS[ident], peer,
                           "A potling peeked through your portal but hopped back - "
                           "you already had one today.")
            continue
        cycle = max(HUB_POTLING["cycle"], 1)
        sequence = POTLING_TRAVEL["carry_seq"]
        POTLING_TRAVEL["carry_seq"] = sequence + 1
        mob_id = (HUB_POTLING_ID_TAG | ((cycle & 0x7FFFF) << 9)
                  | (((sequence // 10) & 1) << 8) | (sequence % 10))
        potling_deliver(key, mob_id, preferred=ident)


def potling_command(c, state, parts, arg_text):
    """`.potling <id> <portal>` (client report) and the admin list/reset."""
    if not HUB_POTLINGS_ENABLED:
        return
    if len(parts) >= 2 and parts[1] in ("list", "ls", "reset"):
        if state.get("name", "").casefold() not in ADMIN_NAMES:
            command_notice(c, state, "That command is admin-only.")
            return
        if parts[1] in ("list", "ls"):
            with lock:
                known = dict(POTLING_TRAVEL["grants"])
            lines = [f"{ident}: {time.strftime('%Y-%m-%d %H:%M', time.gmtime(at))} UTC"
                     for ident, at in known.items() if at is not None]
            command_notice(c, state, "\n".join(lines) if lines else "No potling grants.")
            return
        target_name = parts[2] if len(parts) >= 3 else ""
        with lock:
            target = next((ident for ident, peer in SESSIONS.items()
                           if (peer.get("name") or "").casefold() == target_name.casefold()), None)
        if target is None:
            command_notice(c, state, f"No online player named {target_name}.")
            return
        had = potling_grant_at(target) is not None
        potling_set_grant(target, None)
        command_notice(c, state, f"Potling window reset for {target_name}." if had
                       else f"{target_name} had no potling window.")
        return
    if len(parts) != 3:
        return
    try:
        mob_id = int(parts[1], 16) & 0xFFFFFFFF
        portal = int(parts[2])
    except ValueError:
        return
    if portal < 0 or portal >= 8 or not is_hub(state.get("realm")):
        return
    if not is_hub_potling_id(mob_id):
        return
    dims = (HUB_ROTATION or {}).get("dimensions") or []
    dimension = ((dims[portal] or {}).get("info") or {}).get("key") if portal < len(dims) else None
    if not dimension:
        return
    potling_deliver("dimension:" + dimension, mob_id)


# ---------------------------------------------------------------------------
# Server-steered Hub snowman (mixed prototype)
#
# The server walks ONE snowman actor on OUR Hub deck and every client applies
# the walk to its own copy through the chat-notice markers (protocol and the
# deterministic walk: _re/hub_snowman.py).  This loop is the Python parity of
# the C# server's HubSnowmanLoopAsync.
# ---------------------------------------------------------------------------
HUB_SNOWMAN = {"sim": None, "seed": hub_snowman_mod.DEFAULT_SEED}
HUB_SNOWMAN_ACTOR = hub_snowman_mod.ACTOR_ID
HUB_SNOWMAN_FLOOR = hub_snowman_mod.FLOOR_Y
HUB_SNOWMAN_TICK = hub_snowman_mod.TICK
HUB_SNOWMAN_RESEND = hub_snowman_mod.RESEND


def hub_snowman_tick(now=None, dt=HUB_SNOWMAN_TICK):
    """Tick the Hub snowman and send S/W markers to every client in OUR Hub."""
    if not HUB_SNOWMAN_ENABLED:
        return
    now = time.monotonic() if now is None else now
    with lock:
        clients = [(ident, peer) for ident, peer in SESSIONS.items()
                   if peer.get("joined") and is_hub(peer.get("realm"))
                   and ident in CLIENTS]
        idents = frozenset(ident for ident, _peer in clients)
        if HUB_SNOWMAN.get("seen") != idents:
            HUB_SNOWMAN["seen"] = idents
            log(f"hub snowman: {len(clients)} client(s) in the Hub")
        if not clients:
            return
        sim = HUB_SNOWMAN["sim"]
        if sim is None or not sim.cells:
            sim = HUB_SNOWMAN["sim"] = hub_snowman_mod.HubSnowmanSim(HUB_SNOWMAN["seed"])
            walkable = hub_snowman_mod.walkable_cells(_hall_raw(HALL_CELLS)[0])
            spawn = load_realm_spawn("hall") or DEFAULT_HALL_SPAWN
            sim.configure(walkable, hub_snowman_mod.start_cell(walkable, spawn))
        players = [(peer["pos"][0], peer["pos"][2]) for _ident, peer in clients
                   if isinstance(peer.get("pos"), list) and len(peer["pos"]) >= 3]
        sim.tick(dt, players)
        spawn = hub_snowman_mod.message(0x13, HUB_SNOWMAN_ACTOR,
                                        (sim.x, HUB_SNOWMAN_FLOOR, sim.z), sim.yaw)
        for ident, peer in clients:
            key = realm_key(peer.get("realm"))
            if (peer.get("hub_snowman_key") != key
                    or now - peer.get("hub_snowman_at", -1e9) >= HUB_SNOWMAN_RESEND):
                try:
                    send(CLIENTS[ident], {"type": "error", "message": spawn})
                except OSError:
                    continue
                peer["hub_snowman_key"] = key
                peer["hub_snowman_at"] = now
        waypoint = sim.take_waypoint()
        if waypoint is None:
            return
        walk = hub_snowman_mod.message(0x14, HUB_SNOWMAN_ACTOR,
                                       (waypoint[0] + 0.5, HUB_SNOWMAN_FLOOR,
                                        waypoint[1] + 0.5))
        for ident, _peer in clients:
            try:
                send(CLIENTS[ident], {"type": "error", "message": walk})
            except OSError:
                pass


def hub_snowman_loop():
    while True:
        try:
            hub_snowman_tick()
        except Exception as exc:  # the loop must survive a bad frame
            log(f"hub snowman loop error: {exc!r}")
        time.sleep(HUB_SNOWMAN_TICK)


def relay_player_hit(state, target_id, hit):
    """Same-realm PvP hit relay; client remains the damage authority."""
    if not PVP_ENABLED or not state.get("joined") or state.get("dead"):
        return
    if not isinstance(target_id, str) or not isinstance(hit, dict):
        return
    damage = hit.get("damage")
    origin = hit.get("from")
    if (type(damage) is not int or not 1 <= damage <= 100
            or not isinstance(origin, list) or len(origin) != 3
            or not all(finite_number(v) for v in origin)
            or len(json.dumps(hit)) > 2048):
        return
    clean_hit = {"damage": damage, "from": [float(v) for v in origin]}
    if "ranged" in hit:
        if type(hit["ranged"]) is not bool:
            return
        clean_hit["ranged"] = hit["ranged"]
    if "effect" in hit:
        effect = hit["effect"]
        if type(effect) is not int or not 0 <= effect < 2**32:
            return
        clean_hit["effect"] = effect
    with lock:
        target = SESSIONS.get(target_id)
        if (not target or target_id == state["id"] or not target.get("joined") or target.get("dead")
                or target.get("realm") != state.get("realm")):
            return
        try:
            send(CLIENTS[target_id], {"type": "player_hurt", "realm": target["realm"],
                                      "by": state["id"], "hit": clean_hit})
            # Remember who hit this player so a following death can be credited.
            target["last_attacker"] = state["id"]
        except (OSError, KeyError):
            pass


def credit_kill(state):
    """Tell the last attacker that this player died (player_slain: victim, by)."""
    attacker_id = state.get("last_attacker")
    if not PVP_ENABLED or not attacker_id or attacker_id == state["id"]:
        return
    with lock:
        attacker = SESSIONS.get(attacker_id)
        if not attacker or not attacker.get("joined"):
            return
        try:
            send(CLIENTS[attacker_id], {"type": "player_slain",
                                        "victim": player_info(state),
                                        "by": player_info(attacker)})
        except (OSError, KeyError):
            pass

VALID_CHANNELS = {"local", "global", "trade", "help", "friends", "staff"}

def canonical_channel(name):
    c = (name or "").strip().lower()
    if c == "world":
        return "local"
    return c

def is_valid_channel(name):
    if not isinstance(name, str) or not name.strip():
        return False
    c = name.strip().lower()
    return c == "world" or c in VALID_CHANNELS

def try_channel_command(c, state, text):
    text = (text or "").strip()
    if text.startswith("/"):
        text = "." + text[1:]
    if not text.startswith("."):
        return False
    parts = text[1:].split()
    cmd = parts[0].lower() if parts else ""
    # One-line speak: /<channel> <text> or .<channel> <text>
    if cmd in ("local", "global", "world", "friends", "trade", "help", "staff"):
        channel = canonical_channel(cmd)
        if channel == "staff" and not is_admin(state):
            command_notice(c, state, "That channel is admin-only.")
            return True
        if len(parts) < 2:
            command_notice(c, state, f"Usage: /{cmd} <text>")
            return True
        rest = text[1:].split(None, 1)
        msg_text = rest[1].strip() if len(rest) > 1 else ""
        state.setdefault("subscribed_channels", {"local", "global", "friends"})
        state["subscribed_channels"].add(channel)
        speak_channel(c, state, channel, msg_text, discord_explicit=(cmd == "global"))
        return True
    if cmd == "join":
        if len(parts) < 2:
            command_notice(c, state, "Usage: /join <channel>")
            return True
        if not is_valid_channel(parts[1]):
            command_notice(c, state, f"Unknown channel '{parts[1]}'. Use /channels.")
            return True
        ch = canonical_channel(parts[1])
        if ch == "staff" and not is_admin(state):
            command_notice(c, state, "That channel is admin-only.")
            return True
        state.setdefault("subscribed_channels", {"local", "global", "friends"})
        if ch in state["subscribed_channels"]:
            command_notice(c, state, f"Already in {ch}.")
            return True
        state["subscribed_channels"].add(ch)
        command_notice(c, state, f"Joined {ch}.")
        return True
    if cmd == "leave":
        if len(parts) < 2:
            command_notice(c, state, "Usage: /leave <channel>")
            return True
        if not is_valid_channel(parts[1]):
            command_notice(c, state, f"Unknown channel '{parts[1]}'. Use /channels.")
            return True
        ch = canonical_channel(parts[1])
        if ch == "staff" and not is_admin(state):
            command_notice(c, state, "That channel is admin-only.")
            return True
        state.setdefault("subscribed_channels", {"local", "global", "friends"})
        if ch not in state["subscribed_channels"]:
            command_notice(c, state, f"Not in {ch}.")
            return True
        state["subscribed_channels"].discard(ch)
        if state.get("speaking_channel") == ch:
            state["speaking_channel"] = "local"
        command_notice(c, state, f"Left {ch}.")
        return True
    if cmd in ("channel", "ch"):
        if len(parts) < 2:
            subs = ", ".join(sorted(state.get("subscribed_channels", set())))
            command_notice(c, state, f"Speaking: {state.get('speaking_channel', 'local')}; subscribed: {subs}.")
            return True
        if not is_valid_channel(parts[1]):
            command_notice(c, state, f"Unknown channel '{parts[1]}'. Use /channels.")
            return True
        ch = canonical_channel(parts[1])
        if ch == "staff" and not is_admin(state):
            command_notice(c, state, "That channel is admin-only.")
            return True
        state.setdefault("subscribed_channels", {"local", "global", "friends"})
        state["subscribed_channels"].add(ch)
        state["speaking_channel"] = ch
        command_notice(c, state, f"Speaking channel set to {ch}.")
        return True
    if cmd in ("channels", "chlist"):
        counts = []
        for ch in ("local", "global", "trade", "help", "friends", "staff"):
            if ch == "staff" and not is_admin(state):
                continue
            with lock:
                n = sum(1 for p in SESSIONS.values()
                        if p.get("joined") and ch in p.get("subscribed_channels", set()))
            counts.append(f"{ch} {n}")
        command_notice(c, state, "Channels: " + ", ".join(counts))
        return True
    return False

def try_feature_command(c, state, text):
    """Chat-channel commands in the form REAL clients send.

    The client's slash-prefix mod rewrites a typed `/x` to `.x` before the line
    leaves the client, so the dot form is the one players reach. Both prefixes
    are accepted so scripts and wire tests can send either. Mirrors the C#
    TryFeatureCommand; creative-mode commands are not implemented in Python.

    Returns True when the line was one of these commands (a notice counts as
    handled); False leaves it to the caller (dot_command, the slash handler).
    """
    text = (text or "").strip()
    if len(text) < 2 or text[0] not in (".", "/"):
        return False
    body = text[1:]
    parts = body.split()
    if not parts:
        return False
    cmd = parts[0].lower()
    rest = body.split(None, 1)
    arg_text = rest[1].strip() if len(rest) > 1 else ""
    slashed = "/" + body
    # One-line speak for the channels the dot dispatcher does not already serve
    # (.global / .world / .friends keep their existing handling in dot_command).
    if cmd in ("trade", "help", "staff", "local"):
        speak_channel(c, state, cmd, arg_text, discord_explicit=False)
        return True
    if cmd in ("channel", "channels", "chlist"):
        return try_channel_command(c, state, slashed)
    if cmd == "leave":
        return (len(parts) >= 2 and is_valid_channel(parts[1])
                and try_channel_command(c, state, slashed))
    if cmd == "join" and len(parts) >= 2 and is_valid_channel(parts[1]):
        # `.join <realm>` is the long-standing realm join; a known channel name
        # subscribes only when no realm of that name exists.
        realm, _, _ = resolve_local_realm(state, parts[1])
        if realm is None:
            return try_channel_command(c, state, slashed)
    return False

def speak_channel(c, state, channel, text, look=None, discord_explicit=False):
    channel = canonical_channel(channel)
    if channel not in VALID_CHANNELS:
        command_notice(c, state, f"Unknown channel '{channel}'. Use /channels.")
        return
    if channel == "staff" and not is_admin(state):
        command_notice(c, state, "That channel is admin-only.")
        return
    if not isinstance(text, str) or not text.strip():
        command_notice(c, state, f"Usage: /{channel} <text>")
        return
    if len(text) > 2000:
        send(c, {"type": "error", "message": "Invalid chat message."})
        return
    state.setdefault("subscribed_channels", {"local", "global", "friends"})
    state["subscribed_channels"].add(channel)
    if look is None:
        look = state.get("look")
        if look is None:
            look = state.get("published_head_look")
        if look is None:
            look = load_look(state["id"])
        if look is None:
            look = load_published_head_look(state["id"])
    if look is not None:
        remember_look(state, look)
    prefix = {"trade": "[Trade] ", "help": "[Help] ", "staff": "[Staff] "}.get(channel, "")
    styled_text = prefix + text
    friend_recipients = None
    if channel == "friends":
        if state.get("id") is None:
            command_notice(c, state, "Friends-only chat is unavailable.")
            return
        try:
            friend_recipients = {ident for ident, _ in FRIEND_STORE.friends(state["id"])}
        except (ValueError, sqlite3.Error, OSError):
            command_notice(c, state, "Friends-only chat is unavailable.")
            return
        friend_recipients.add(state["id"])
    with lock:
        for ident, peer in list(SESSIONS.items()):
            if not peer.get("joined"):
                continue
            if channel not in peer.get("subscribed_channels", set()):
                continue
            if channel == "local":
                allowed = peer.get("realm") == state.get("realm")
            elif channel == "friends":
                allowed = ident in (friend_recipients or set())
            else:
                allowed = True
            if not allowed:
                continue
            style = "pebble" if channel == "staff" else ("gold" if ident == state["id"] else "plain")
            packet = {"type": "styled_chat", "from": player_info(state),
                      "text": styled_text, "global": channel != "local",
                      "style": style}
            if channel == "friends":
                packet["friends"] = True
            if look is not None:
                packet["look"] = look
            try:
                send(CLIENTS[ident], packet)
            except (OSError, KeyError):
                pass
    if discord_explicit and channel == "global" and DISCORD_WEBHOOK:
        DISCORD_WEBHOOK.submit(state["name"], text)

def channel_chat(c, state, msg, discord_explicit=False):
    """Relay observed channel_chat frames; realm/friend routing is experimental."""
    text, globally, look = msg.get("text"), msg.get("global"), msg.get("look")
    friends = msg.get("friends", False)
    if (not state.get("joined") or not isinstance(text, str) or not text.strip()
            or len(text) > 2000 or type(globally) is not bool
            or type(friends) is not bool
            or (look is not None and not valid_look(look))):
        send(c, {"type": "error", "message": "Invalid chat message."})
        return
    if look is not None:
        remember_look(state, look)
    else:
        # Every observed official styled_chat carries `look` (2168/2169 in the
        # private captures), and the client falls back to a globe without it.
        # Prefer the look this client published, then anything already stored.
        look = state.get("look")
        if look is None:
            look = state.get("published_head_look")
        if look is None:
            look = load_look(state["id"])
        if look is None:
            look = load_published_head_look(state["id"])
    with lock:
        if friends:
            try:
                recipients = {ident for ident, _ in FRIEND_STORE.friends(state["id"])}
            except (ValueError, sqlite3.Error, OSError):
                send(c, {"type": "error", "message": "Friends-only chat is unavailable."})
                return
            recipients.add(state["id"])
        for ident, peer in list(SESSIONS.items()):
            allowed = ident in recipients if friends else (globally or peer.get("realm") == state.get("realm"))
            if peer.get("joined") and allowed:
                try:
                    # Send the normal styled_chat message so the client renders
                    # its real look/head portrait in front.  The style field is
                    # also a viewer discriminator for the styled-chat-format mod
                    # (gold=own line, plain=other player); the mod rewrites the
                    # entry text to the custom colored Name >> Text format.
                    packet = {"type": "styled_chat", "from": player_info(state),
                              "text": text, "global": globally,
                              "style": "gold" if ident == state["id"] else "plain"}
                    if friends:
                        packet["friends"] = True
                    if look is not None:
                        packet["look"] = look
                    send(CLIENTS[ident], packet)
                except (OSError, KeyError):
                    pass
    # Never forward ambiguous fallback chat, world chat, or friends chat.
    if discord_explicit and globally and not friends and DISCORD_WEBHOOK:
        DISCORD_WEBHOOK.submit(state["name"], text)

def player_info(state):
    return {"id": state["id"], "name": state["name"],
            "realm": state.get("realm") or {"kind": "hall"}}

def friend_list(state):
    """Include offline friends; their last realm is not yet persisted."""
    return [player_info(SESSIONS.get(ident) or {"id": ident, "name": name})
            for ident, name in FRIEND_STORE.friends(state["id"])][:64]

def send_friend_lists(state, page=False):
    try:
        players = friend_list(state)
        send(CLIENTS[state["id"]], {"type": "friends", "players": players})
        if page:
            send(CLIENTS[state["id"]], {"type": "friends_page", "players": players, "first": True})
    except (ValueError, sqlite3.Error, OSError, KeyError) as exc:
        log(f"friend list unavailable: {exc!r}")

def refresh_friend_presence(ident):
    """Push the current online friend list to affected connected friends."""
    try:
        for friend_id, _ in FRIEND_STORE.friends(ident):
            if friend_id in SESSIONS:
                send_friend_lists(SESSIONS[friend_id])
    except (ValueError, sqlite3.Error, OSError) as exc:
        log(f"friend presence unavailable: {exc!r}")

def handle_friend_action(c, state, msg):
    action, target = msg.get("type"), msg.get("player")
    with lock:
        try:
            other = FRIEND_STORE.find_id(target)
            if not other or target == state["id"]:
                raise ValueError("unknown player")
            other_state = SESSIONS.get(target)
            if action == "friend_invite":
                FRIEND_STORE.invite(state["id"], target)
                if other_state:
                    send(CLIENTS[target], {"type": "friend_invite", "from": player_info(state)})
            elif action == "friend_accept":
                FRIEND_STORE.accept(target, state["id"])
                # The requester's last realm is unknown if offline. The client
                # receives the standard hall fallback rather than private data.
                info = player_info(other_state or {"id": target, "name": other[1]})
                send(c, {"type": "friend_added", "player": info})
                if other_state:
                    send(CLIENTS[target], {"type": "friend_added", "player": player_info(state)})
            elif action == "friend_remove":
                if not FRIEND_STORE.remove(state["id"], target):
                    raise ValueError("friendship or request not found")
                send(c, {"type": "friend_removed", "player": target})
                if other_state:
                    send(CLIENTS[target], {"type": "friend_removed", "player": state["id"]})
        except (ValueError, sqlite3.Error, OSError, KeyError) as exc:
            log(f"friend action unavailable: {exc!r}")
            send(c, {"type": "error", "message": "Friend action unavailable."})

def admin_status():
    with lock:
        players = sorted((s["name"] for s in SESSIONS.values() if s.get("joined")),
                         key=str.casefold)
        return {"players": players, "online": len(players),
                "peek_page_size": HUB_PEEK_PAGE_CONFIG["size"]}


def admin_hub_peek(size=None):
    """Read or set the Hub peek page size at runtime (admin API)."""
    if size is not None:
        if (type(size) is not int or not 1 <= size <= 4096):
            return None
        HUB_PEEK_PAGE_CONFIG["size"] = size
    return {"peek_page_size": HUB_PEEK_PAGE_CONFIG["size"]}


def admin_admin(action, name=None):
    """Read, grant or revoke operator names at runtime (admin API)."""
    if action in ("grant", "revoke"):
        if not isinstance(name, str):
            return None
        name = name.strip()
        if not name or len(name) > 32 or not all(33 <= ord(ch) <= 126 for ch in name):
            return None
        folded = name.casefold()
        if action == "grant":
            ADMIN_GRANTS.add(folded)
        else:
            ADMIN_GRANTS.discard(folded)
        op = action == "grant" or folded in ADMIN_NAMES
        with lock:
            for ident, peer in SESSIONS.items():
                if peer.get("joined") and (peer.get("name") or "").casefold() == folded:
                    try:
                        send(CLIENTS[ident], {"type": "operator", "op": op})
                    except (OSError, KeyError):
                        pass
    return {"admins": sorted(ADMIN_NAMES | ADMIN_GRANTS),
            "granted": sorted(ADMIN_GRANTS)}


def admin_online():
    with lock:
        entries = []
        for s in SESSIONS.values():
            if not s.get("joined") or not isinstance(s.get("name"), str):
                continue
            entries.append({"name": s["name"],
                            "style": "pebble" if name_style(s) == "pebble" else "plain"})
        entries.sort(key=lambda entry: entry["name"].casefold())
    users = active = 0
    latest = None
    try:
        names = os.listdir(STATE)
        files = [name for name in names
                 if name == "player.json"
                 or (name.startswith("player-") and name.endswith(".json"))]
        users = active = len(files)
        if files:
            newest = max(files, key=lambda name: os.path.getmtime(os.path.join(STATE, name)))
            ident = (FIXED if newest == "player.json"
                     else newest[len("player-"):-len(".json")])
            with lock:
                peer = SESSIONS.get(ident)
                if peer and isinstance(peer.get("name"), str):
                    latest = {"name": peer["name"],
                              "style": "pebble" if name_style(peer) == "pebble" else "plain"}
    except OSError:
        pass
    return {"online": entries,
            "counts": {"online": len(entries), "guests": 0, "bots": 0},
            "users": users, "active": active, "latest": latest}

def admin_message(kind, text, target, style="plain", from_name=""):
    if kind == "notice":
        # Captured server error packet: senderless, but visually an error.
        packet = {"type": "error", "message": text}
    elif kind == "chat":
        wire_style, wire_from_name = encode_styled_chat_style(style, from_name)
        packet = {"type": "styled_chat",
                  "from": {"id": "ffffffffffffffffffffffffffffffff", "name": wire_from_name,
                           "realm": {"kind": "hall"}},
                  "text": text, "global": True, "style": wire_style}
    else:
        # Explicit experiment: missing `from` is not verified and may be
        # rejected or disconnect the targeted client. Never broadcast it.
        packet = {"type": "styled_chat", "text": text, "global": True, "style": "plain"}
    sent = 0
    with lock:
        for ident, peer in list(SESSIONS.items()):
            if not peer.get("joined") or (target is not None and peer["name"].casefold() != target.casefold()):
                continue
            try:
                send(CLIENTS[ident], packet)
                sent += 1
            except (OSError, KeyError):
                pass
    return sent

def _teleport_expiry(entry):
    return entry[0] if isinstance(entry, tuple) else entry


def request_teleport(c, state, target_id, here=False):
    with lock:
        now = time.monotonic()
        for key, entry in list(TELEPORT_REQUESTS.items()):
            if _teleport_expiry(entry) <= now:
                TELEPORT_REQUESTS.pop(key, None)
        target = SESSIONS.get(target_id) if isinstance(target_id, str) else None
        if not target or target_id == state["id"] or not target.get("joined") or not state.get("joined"):
            send(c, {"type": "error", "message": "Teleport target is unavailable."})
            return False
        key = (state["id"], target_id)
        if key in TELEPORT_REQUESTS:
            send(c, {"type": "error", "message": "there is already a pending teleport request"})
            return False
        TELEPORT_REQUESTS[key] = (now + 60, bool(here))
        try:
            send(CLIENTS[target_id], {"type": "teleport_request", "from": player_info(state)})
        except (OSError, KeyError):
            TELEPORT_REQUESTS.pop(key, None)
            send(c, {"type": "error", "message": "Teleport target is unavailable."})
            return False
        return True

def accept_teleport(c, state, requester_id):
    with lock:
        key = (requester_id, state["id"])
        entry = TELEPORT_REQUESTS.pop(key, None) if isinstance(requester_id, str) else None
        expiry = _teleport_expiry(entry) if entry is not None else None
        here = bool(entry[1]) if isinstance(entry, tuple) and len(entry) > 1 else False
        requester = SESSIONS.get(requester_id) if isinstance(requester_id, str) else None
        if not expiry or expiry <= time.monotonic() or not requester or not state.get("joined"):
            send(c, {"type": "error", "message": "Teleport request is no longer available."})
            return
        if here:
            if requester.get("pos") is None:
                send(c, {"type": "error", "message": "Their position is not available yet."})
                return
            try:
                if state.get("realm") != requester.get("realm"):
                    join_realm(c, state, requester["realm"])
                send(c, {"type": "poses", "players": [
                    {"id": requester["id"], "position": requester["pos"],
                     "yaw": normalized_yaw(requester.get("yaw", 0.0))}]})
                send(c, {"type": "teleported", "target": player_info(requester)})
            except (OSError, KeyError):
                send(c, {"type": "error", "message": "Requesting player is unavailable."})
            return
        if state.get("pos") is None:
            send(c, {"type": "error", "message": "Your position is not available yet."})
            return
        try:
            requester_socket = CLIENTS[requester_id]
            if requester.get("realm") != state["realm"]:
                join_realm(requester_socket, requester, state["realm"])
            send(requester_socket, {"type": "poses", "players": [
                {"id": state["id"], "position": state["pos"],
                 "yaw": normalized_yaw(state.get("yaw", 0.0))}]})
            send(requester_socket, {"type": "teleported", "target": player_info(state)})
        except (OSError, KeyError):
            send(c, {"type": "error", "message": "Requesting player is unavailable."})

# ---- server list record ----------------------------------------------------
# The 2103 Servers screen opens a short-lived anonymous connection and sends
# one ping whose nonce is "PBSTATS\x01". The real server answers with a
# ServerStatus record - {"players_7d":N,"dimensions":N,"blocks_mined":N}, no
# type field - and closes. This server keeps the numbers in its own state dir
# (there is no SQL here): accounts last seen in 7 days, the size of the
# dimension directory (what list_realms lists), and a cumulative counter of
# block breaks (cells that become air).
SERVER_STATUS_PROBE_NONCE = 0x5042535441545301
SERVER_STATUS_CACHE_SECONDS = 10.0
SERVER_STATUS_STATE_PATH = os.path.join(STATE, "server-status.json")
SERVER_STATUS_CACHE = {"at": 0.0, "value": None}


def _load_server_status_state():
    try:
        with open(SERVER_STATUS_STATE_PATH, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_server_status_state(record):
    try:
        os.makedirs(os.path.dirname(SERVER_STATUS_STATE_PATH), exist_ok=True)
        tmp = SERVER_STATUS_STATE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(record, f)
        os.replace(tmp, SERVER_STATUS_STATE_PATH)
    except OSError as exc:
        log(f"server status not saved: {exc!r}")


def note_player_seen(ident):
    """Remember when an account last logged in (this server's last_seen)."""
    if not ident:
        return
    with lock:
        record = _load_server_status_state()
        players = record.get("players")
        if not isinstance(players, dict):
            players = record["players"] = {}
        players[ident] = time.time()
        _save_server_status_state(record)


def _server_status_seed_blocks():
    """First-use seed: the state-0 edits already stored in the realm files."""
    total = 0
    try:
        names = os.listdir(STATE)
    except OSError:
        return 0
    for name in names:
        if not (name == "hall" or name.startswith("home_") or name.startswith("realm_")):
            continue
        try:
            with open(os.path.join(STATE, name, "edits.json"), encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        edits = (data.get("edits", {}) if isinstance(data, dict) and "edits" in data
                 and "revision" in data else data)
        if isinstance(edits, dict):
            total += sum(1 for value in edits.values() if edit_state(value) == 0)
    return total


def _server_status_blocks(record):
    value = record.get("blocks_mined")
    if type(value) is not int:
        value = _server_status_seed_blocks()
        record["blocks_mined"] = value
    return value


def add_blocks_mined(count):
    """Count block breaks: edit_blocks cells that became air in one frame."""
    if type(count) is not int or count <= 0:
        return
    with lock:
        record = _load_server_status_state()
        record["blocks_mined"] = _server_status_blocks(record) + count
        _save_server_status_state(record)


def _server_status_override(field):
    raw = os.environ.get("PEBBLE_SERVER_STATUS_" + field)
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _count_dimensions():
    """The size of the dimension directory the client is shown (list_realms)."""
    return len(dimension_directory_keys())


def server_status_record():
    """The captured ServerStatus reply, keys in the captured order."""
    overrides = {field: _server_status_override(field)
                 for field in ("PLAYERS_7D", "DIMENSIONS", "BLOCKS_MINED")}
    with lock:
        now = time.monotonic()
        cached = SERVER_STATUS_CACHE["value"]
        if (cached is not None and now - SERVER_STATUS_CACHE["at"] < SERVER_STATUS_CACHE_SECONDS
                and not any(value is not None for value in overrides.values())):
            return dict(cached)
        record = _load_server_status_state()
        players = record.get("players") if isinstance(record.get("players"), dict) else {}
        cutoff = time.time() - 7 * 24 * 3600
        seeded = "blocks_mined" not in record
        blocks = _server_status_blocks(record)
        if seeded:
            _save_server_status_state(record)
        value = {
            "players_7d": (overrides["PLAYERS_7D"] if overrides["PLAYERS_7D"] is not None
                           else sum(1 for seen in players.values()
                                    if isinstance(seen, (int, float)) and seen >= cutoff)),
            "dimensions": (overrides["DIMENSIONS"] if overrides["DIMENSIONS"] is not None
                           else _count_dimensions()),
            "blocks_mined": (overrides["BLOCKS_MINED"] if overrides["BLOCKS_MINED"] is not None
                             else blocks),
        }
        SERVER_STATUS_CACHE.update(at=now, value=dict(value))
        return value


def handle(c, addr):
    log(f"accept {addr}")
    state = {"id": None, "name": "Player", "joined": False, "pages": {}, "realm": None,
             "pos": None, "book_offset": 0, "day_lock": DAY_LOCK_DEFAULT,
             "clock_time": DAY_TIME, "day_lock_last_sent": 0.0,
             "watched_realms": [], "home_portal_armed": False}
    try:
        for msg in recv_frames(c):
            t = msg.get("type")
            log_frame("C>S", msg, len(json.dumps(msg)))
            if t == "ping" and state["id"] is None:
                # The 2001 client probes with an unauthenticated ping before
                # its hello. Answering "Log in first." and closing makes it
                # retry every ~5 s for minutes, so answer the pong and keep the
                # connection open. A ping after login keeps its existing
                # handler (summon sync, vanish).
                nonce = msg.get("nonce")
                if nonce == SERVER_STATUS_PROBE_NONCE:
                    # The 2103 Servers screen wants the server-list record,
                    # not a pong: exactly one frame, then close like the real
                    # server (the finally block closes the socket).
                    record = server_status_record()
                    log(f"stats probe players_7d={record['players_7d']} "
                        f"dimensions={record['dimensions']} "
                        f"blocks_mined={record['blocks_mined']}")
                    send(c, record)
                    return
                send(c, {"type": "pong", "nonce": pong_nonce(nonce)})
                continue
            if t != "hello" and state["id"] is None:
                send(c, {"type": "error", "message": "Log in first."})
                continue
            realm = state.get("realm") or {"kind": "home", "owner": state["id"]}
            if (is_real_hall(state.get("realm"))
                    and t not in ("join", "peek_realm")
                    and isinstance(msg.get("realm"), dict)
                    and msg["realm"].get("kind") == "hall"):
                # The client only knows {"kind":"hall"}; keep the real Hall's
                # private storage key for snapshots and per-realm stores. join
                # and peek_realm are the Hub portal and resolve to our Hub.
                msg["realm"] = state["realm"]

            if t == "hello":
                name = msg.get("name") or "Player"
                if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_]{3,24}", name):
                    send(c, {"type": "error", "message": "Invalid guest name."})
                    break
                ident = player_id(name)
                with lock:
                    if state["id"] is not None and state["id"] != ident:
                        send(c, {"type": "error", "message": "Guest name already in use."})
                        break
                    if ident in CLIENTS and CLIENTS[ident] is not c:
                        # A reconnect takes the account over from its stale
                        # connection (the client opens several attempts at once
                        # after a server close and otherwise loops on the
                        # duplicate-name error). A hello without a reconnect
                        # token is still rejected.
                        if not msg.get("reconnect"):
                            send(c, {"type": "error", "message": "Guest name already in use."})
                            break
                        stale = SESSIONS.pop(ident, None)
                        if stale is not None and stale.get("joined"):
                            clear_vehicle_rider(stale.get("realm"), ident)
                        old = CLIENTS.pop(ident, None)
                        if old is not None and old is not c:
                            try:
                                old.close()
                            except OSError:
                                pass
                    if ACCOUNT_DB:
                        try:
                            name, reconnect = accounts.exchange(ACCOUNT_DB, name, msg.get("invite"), msg.get("reconnect"))
                        except ValueError:
                            send(c, {"type": "error", "message": "Local account authentication failed."})
                            break
                        except (OSError, sqlite3.Error):
                            send(c, {"type": "error", "message": "Local account service unavailable."})
                            break
                    else:
                        reconnect = secrets.token_hex(32)
                    try:
                        FRIEND_STORE.register(ident, name)
                    except (ValueError, sqlite3.Error, OSError) as exc:
                        log(f"friend directory unavailable: {exc!r}")
                        # The directory must never prevent a valid account from
                        # logging in, particularly after rotating its ticket.
                    first_hello = state["id"] is None
                    pending = PENDING_LEAVES.pop(ident, None) if first_hello else None
                    if pending:
                        pending[1].cancel()
                    state["id"], state["name"] = ident, name
                    # Chat channel defaults: local + global on; trade/help off; staff for admins.
                    state["subscribed_channels"] = {"local", "global", "friends"}
                    if is_admin(state):
                        state["subscribed_channels"].add("staff")
                    state["speaking_channel"] = "global" if UNTAGGED_CHAT_MODE == "global" else "local"
                    build = msg.get("build")
                    state["build"] = build if type(build) is int else None
                    if first_hello:
                        state["new_player"] = is_new_player(ident)
                        state["look"] = load_look(ident)
                        record = load_player(ident)
                        # A fresh session starts in survival, the stock client's
                        # own default: the server sends no `game_mode` on
                        # hello/join and `joined` carries no mode, so the first
                        # `.c` must toggle survival -> creative. The persisted
                        # `record["mode"]` stays untouched for Creative Home
                        # bookkeeping (`mode_before_creative` etc.) and must not
                        # drive the initial session mode.
                        state["mode"] = "survival"
                        slot = record.get("inventory_slot")
                        state["inventory_slot"] = slot if slot in ("normal", "creative") else "normal"
                        pending_realm = record.get("pending_realm")
                        state["pending_realm"] = pending_realm if isinstance(pending_realm, dict) else None
                        state["mode_before_creative"] = record.get("mode_before_creative")
                        state["supporter"] = load_supporters().get(ident)
                        state["save_in_flight"] = False
                    CLIENTS[ident], SESSIONS[ident] = c, state
                    note_player_seen(ident)
                    # The official server always welcomes in the Hall (235 of
                    # 235 captured welcome frames, reconnects included): the
                    # client picks its realm itself in the join it sends. A
                    # fresh hello is moved to its remembered realm right after
                    # that first join, unless the join already named it - an
                    # in-world auto-reconnect joins the realm it stands in,
                    # which is the remembered one, so it stays where it lands.
                    # A pending realm from a slot swap is applied by
                    # join_realm on the first join, never in the welcome.
                    remembered = (welcome_realm(state)
                                  if first_hello and not isinstance(state.get("pending_realm"), dict)
                                  else None)
                    state["auto_realm"] = (remembered if isinstance(remembered, dict)
                                           and not is_hub(remembered) else None)
                    wr = {"kind": "hall"}
                    # Complete registration and the announcement atomically so
                    # a later connection cannot receive an earlier join notice
                    # (or any broadcast before its own welcome).
                    send(c, {"type": "welcome", "version": 4,
                             "player": {"id": state["id"], "name": state["name"],
                                        "realm": wr},
                             "reconnect": reconnect, "home_seed": home_seed(state["id"]),
                             "home_terrain": wire_terrain(home_terrain(state["id"]), state), "mirror": SERVER_MIRROR})
                    send_friend_lists(state, page=True)
                    try:
                        for requester_id, requester_name in FRIEND_STORE.incoming(ident)[:64]:
                            requester = SESSIONS.get(requester_id) or {"id": requester_id, "name": requester_name}
                            send(c, {"type": "friend_invite", "from": player_info(requester)})
                    except (ValueError, sqlite3.Error, OSError) as exc:
                        log(f"pending friend requests unavailable: {exc!r}")
                    refresh_friend_presence(ident)
                    broadcast_roster()
                    send(c, {"type": "poses", "players": []})
                    send_outfit_snapshot(c, state)
                    send(c, {"type": "operator", "op": is_admin(state)})
                    send_supporter_frames(c, state, grants=False)
                    if first_hello and not pending:
                        announce_connection(state, True)
            elif t == "join":
                target = msg.get("realm") or realm
                state["client_join_confirmed"] = True
                # Inside the Home portal the client announces the entry with a
                # join; keep home_portal_opened in front of it. Joins from
                # anywhere else stay accepted (/home, other portals).
                if (isinstance(target, dict) and target.get("kind") == "home"
                        and (target.get("owner") or state.get("id")) == state.get("id")
                        and is_hub(state.get("realm")) and state.get("joined")
                        and in_home_portal(state.get("pos"))):
                    open_hall_home_portal(c, state, target)
                else:
                    join_realm(c, state, target)
                # A sign-in from the menu/title is moved to its remembered
                # realm right after its first join. The first join is the
                # discriminator: an in-world auto-reconnect joins the realm it
                # stands in, which is the remembered one, so a join that
                # already named it is left exactly where it lands.
                auto = state.pop("auto_realm", None)
                if (isinstance(auto, dict) and state.get("joined")
                        and realm_key(state.get("realm")) != realm_key(auto)):
                    join_realm(c, state, auto, server_push=True)
                    command_notice(c, state, f"Joining {realm_label(state, auto)}")
            elif t == "peek_realm":
                r = msg.get("realm") or realm
                if isinstance(r, dict) and is_hub_dimension(r):
                    send_hub_dimension_peek(c, state, msg)
                    continue
                if isinstance(r, dict) and r.get("kind") == "hall":
                    send_hub_peek(c, state, msg)
                    continue
                try:
                    with lock:
                        ent = realm_entry(r)
                        after = msg.get("after")
                        cached = msg.get("cached")
                        # Official shape: `cached` is [seed, revision] from the
                        # last completed peek. When both still match, the reply
                        # is a single terminal page (`unchanged`: true, no
                        # edits, `next`: null); otherwise the client restarts
                        # the whole page sequence on every repeated peek while
                        # the portal is in view.
                        unchanged = (not (isinstance(after, list) and after)
                                     and ent["seed"] is not None
                                     and isinstance(cached, list) and len(cached) == 2
                                     and type(cached[0]) is int and type(cached[1]) is int
                                     and cached[0] == ent["seed"] and cached[1] == ent["revision"])
                        next_pos = None
                        if unchanged:
                            batch = []
                        else:
                            edits = snapshot_edits(r)
                            if isinstance(after, list):
                                edits = [edit for edit in edits if edit["position"] > after]
                            batch = edits[:64]
                            if len(edits) > len(batch):
                                next_pos = batch[-1]["position"]
                        page = {"seed": ent["seed"]}
                        if ent["terrain"] is not None:
                            page["terrain"] = wire_terrain(ent["terrain"], state)
                        page["revision"] = ent["revision"]
                        page["unchanged"] = unchanged
                        page["edits"] = batch
                        page["next"] = next_pos
                    # A peek is only a preview. From the Hall the client peeks
                    # Home whenever the player merely LOOKS at the Home portal,
                    # so the Hall peek must never open the portal or join Home;
                    # entry is triggered by the feet inside the portal volume
                    # (see maybe_enter_hall_home_portal).
                    if (r.get("kind") == "home"
                            and not (isinstance(after, list) and len(after) > 0)
                            and isinstance(msg.get("request"), int)):
                        # The client decodes home_portal_opened strictly, so the
                        # pose-triggered frame must echo a request id too.
                        state["home_peek_request"] = msg["request"]
                    if (not unchanged and r.get("kind") == "home"
                            and not (isinstance(after, list) and len(after) > 0)
                            and (state.get("realm") or {}).get("kind") != "hall"):
                        owner = r.get("owner") or state["id"]
                        peer = SESSIONS.get(owner) or {}
                        send(c, {"type": "home_portal_opened",
                                 "request": msg.get("request"),
                                 "owner": owner,
                                 "name": peer.get("name") or "Home",
                                 "seed": ent["seed"],
                                 "terrain": wire_terrain(ent["terrain"], state)})
                    send(c, {"type": "realm_peek", "request": msg.get("request"),
                             "realm": r, "page": page})
                except ValueError as exc:
                    log(f"realm peek unavailable: {exc!r}")
                    # Official failure shape (captured): realm_peek with
                    # page:null. A plain error frame is fatal to the client.
                    send(c, {"type": "realm_peek", "request": msg.get("request"),
                             "realm": r, "page": None})
            elif t == "mirror_glow":
                charge = msg.get("charge")
                if type(charge) is not int or not 0 <= charge <= 255:
                    continue
                state["mirror_charge"] = charge
                realm_now = state.get("realm") or {}
                if state.get("joined") and state.get("pos") is not None:
                    # The official 1602 server relays a charging player's glow
                    # to the other players in the realm, adding the sender's
                    # realm and feet position (captured S>C shape).
                    broadcast_realm(realm_now, {"type": "mirror_glow", "realm": realm_now,
                                                "feet": state["pos"], "charge": charge},
                                    exclude=state["id"])
                if (charge == 255
                        and not (realm_now.get("kind") == "home"
                                 and realm_now.get("owner") == state.get("id"))):
                    home = {"kind": "home", "owner": state.get("id")}
                    if realm_now != home:
                        join_realm(c, state, home)
            elif t in ("pose", "pose_motion"):
                pos = msg.get("position")
                motion = msg.get("motion") if t == "pose_motion" and SYNC_PITCH else None
                if t == "pose_motion" and SYNC_PITCH:
                    yaw = msg.get("yaw", 0.0)
                    try:
                        valid_yaw = type(yaw) in (int, float) and math.isfinite(yaw)
                    except OverflowError:
                        valid_yaw = False
                    if (type(motion) is not int or not 0 <= motion < 2**64
                            or not valid_yaw):
                        continue
                if isinstance(pos, list) and len(pos) == 3:
                    state["pos"] = pos
                    state["yaw"] = msg.get("yaw", 0.0)
                    arrival = state.pop("pending_arrival", None)
                    if (isinstance(arrival, list) and len(arrival) == 3):
                        # First pose after a redirected Home visit: the client
                        # is loaded, so a normal teleport lands it next to the
                        # owner.
                        state["pos"] = arrival
                        send(c, {"type": "teleported", "target": arrival})
                        pos = arrival
                    if is_hub(state.get("realm")):
                        hub_potling_join(realm_key(state.get("realm")))
                    if state.get("awaiting_pose"):
                        arm_notice_window(state)
                    broadcast_pose(state, motion)
                    maybe_send_day_clock(c, state)
                    maybe_prune_ground(state.get("realm"))
                    maybe_enter_hall_home_portal(c, state, pos)
            elif t == "portal_opened":
                # Placed stand/drawn portals are realm objects: persist them
                # per realm, relay them to the other players, and replay them
                # on join (official shapes from the captures). Never echo to
                # the sender - an echo makes the client see a duplicate.
                handle_portal_opened(c, state, msg)
            elif t == "portal_lead":
                # This describes a portal's destination, not a crossing event.
                handle_portal_lead(c, state, msg)
            elif t == "portal_closed":
                handle_portal_closed(c, state, msg)
            elif t == "portal_stroke":
                log(f"  portal stroke id={(msg.get('stroke') or {}).get('id')}")
            elif t == "ping":
                nonce = msg.get("nonce")
                if nonce == SUMMON_SYNC_NONCE:
                    # A follower ran a local /summon; let its local mob state win.
                    promote_sim_authority(state)
                    send(c, {"type": "pong", "nonce": pong_nonce(nonce)})
                elif PRIVATE_VANISH and vanish_mod.is_toggle_ping(msg):
                    # /v is a server-side spectator request: keep the client in
                    # creative, or it drops its own camera into spectator.
                    set_player_mode(c, state, vanish_mod.toggle_mode(state), view="creative")
                else:
                    send(c, {"type": "pong", "nonce": pong_nonce(nonce)})
            elif t == "get_homes":
                send(c, {"type": "homes", "list": homes_list()})
            elif t == "put_work":
                handle_put_work(c, state, msg)
            elif t in NEW_2001_MESSAGES:
                log(f"  2001 {NEW_2001_MESSAGES[t]}: {t} "
                    f"{json.dumps(msg, separators=(',', ':'))[:200]}")
            elif t in ("get_block_snapshot", "get_blocks"):
                r = msg.get("realm") or realm
                send_snapshot(c, r, state.get("id"))
                maybe_send_day_clock(c, state, force=True)
            elif t == "get_progress":
                saved = load_progress(state["id"], state.get("inventory_slot", "normal"))
                # The official server uses this sentinel for a first login;
                # let the client generate its own initial progress/inventory.
                pages = saved if saved else [{"type": "progress", "index": 0, "total": 0, "data": ""}]
                if saved:
                    pages = progress_with_hub_portals(pages)
                if GUEST_MIRROR and saved:
                    pages = progress_with_guest_mirror(pages)
                for page in pages:
                    send(c, dict(page, type="progress"))
            elif t == "get_signs":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                if r != state.get("realm"):
                    r = realm
                key = realm_key(r)
                with lock:
                    data = load_sign_data(key)
                    entries = sorted(data["entries"].values(),
                                     key=lambda e: tuple(e["position"]))
                    send(c, {"type": "signs", "realm": r,
                             "revision": data["revision"],
                             "entries": entries, "next": None})
            elif t == "edit_sign":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                if r != state.get("realm"):
                    r = realm
                if is_real_hall(r) or (is_hub(r) and not state.get("hub_editable")):
                    command_notice(c, state, "The real Hall is read-only."
                                   if is_real_hall(r)
                                   else "The Hub is read-only here; use /edit.")
                    pos = msg.get("position")
                    send(c, {"type": "sign_rejected", "realm": r,
                             "entry": {"position": pos if isinstance(pos, list) else [0, 0, 0],
                                       "revision": 0,
                                       "sign": msg.get("sign") if isinstance(msg.get("sign"), dict) else None},
                             "reason": "invalid"})
                    continue
                key = realm_key(r)
                pos = msg.get("position")
                has_sign = "sign" in msg
                sign = msg.get("sign")
                is_delete = has_sign and sign is None
                expected = msg.get("expected")
                with lock:
                    data = load_sign_data(key)
                    entries = data["entries"]
                    valid = (isinstance(pos, list) and len(pos) == 3
                             and all(type(v) is int for v in pos)
                             and (isinstance(sign, dict) or is_delete)
                             and type(expected) is int and expected >= 0)
                    if not valid:
                        entry = {"position": pos if isinstance(pos, list) else [0, 0, 0],
                                 "revision": 0,
                                 "sign": sign if isinstance(sign, dict) else None}
                        send(c, {"type": "sign_rejected", "realm": r,
                                 "entry": entry, "reason": "invalid"})
                    else:
                        pkey = pos_key(pos)
                        cur = entries.get(pkey)
                        cur_rev = cur.get("revision", 0) if isinstance(cur, dict) else 0
                        # OUR Hub: the 1602 client does not track per-sign revisions
                        # for Hall-kind realms and sends expected 0 for edits/deletes
                        # of existing signs. Treat 0 as "unknown revision" there (the
                        # Hub already grants sign permission to every player, so this
                        # is only the lost-update guard). A non-zero expected is still
                        # checked, and the real Hall never reaches this point.
                        untracked = (expected == 0 and isinstance(cur, dict)
                                     and (r.get("kind") == "hall" or is_hub_dimension(r))
                                     and not is_real_hall(r))
                        if expected != cur_rev and not untracked:
                            entry = cur if isinstance(cur, dict) else {
                                "position": list(pos), "revision": 0,
                                "sign": sign if isinstance(sign, dict) else None}
                            send(c, {"type": "sign_rejected", "realm": r,
                                     "entry": entry, "reason": "stale"})
                        elif is_delete and not isinstance(cur, dict):
                            entry = {"position": list(pos), "revision": 0, "sign": None}
                            send(c, {"type": "sign_rejected", "realm": r,
                                     "entry": entry, "reason": "stale"})
                        else:
                            new_rev = cur_rev + 1
                            if is_delete:
                                entries.pop(pkey, None)
                                entry = {"position": list(pos), "revision": new_rev,
                                         "sign": None}
                            else:
                                entry = {"position": list(pos), "revision": new_rev,
                                         "sign": sign}
                                entries[pkey] = entry
                            data["revision"] = int(data.get("revision", 0)) + 1
                            save_sign_data(key, data)
                            broadcast_realm(r, {
                                "type": "sign_changed", "realm": r,
                                "by": state["id"], "entry": entry})
            elif t == "get_chests":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                if r != state.get("realm"):
                    r = realm
                key = realm_key(r)
                with lock:
                    data = load_chest_data(key)
                    cells = data["cells"]
                    owned = owned_grave_cells(r, key, state["id"], cells)
                    GRAVE_OWNED_SENT[state["id"] + "|" + key] = repr(owned)
                    send(c, {"type": "grave_owned", "realm": r, "cells": owned})
                    send(c, {"type": "chests", "realm": r,
                             "entries": chest_entries_wire(cells, viewer_id=state["id"]),
                             "next": None})
                if r.get("kind") == "hall":
                    data = load_sign_data(key)
                    entries = sorted(data["entries"].values(),
                                     key=lambda e: tuple(e["position"]))
                    send(c, {"type": "signs", "realm": r,
                             "revision": data["revision"],
                             "entries": entries, "next": None})
            elif t == "open_chest":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                if r != state.get("realm"):
                    r = realm
                request = msg.get("request")
                try:
                    if type(request) is not int:
                        raise ValueError("invalid chest request")
                    raw_cells = msg.get("cells")
                    if not isinstance(raw_cells, list) or not 1 <= len(raw_cells) <= 32:
                        raise ValueError("invalid chest cells")
                    unique = {}
                    for p in raw_cells:
                        pos = _clean_chest_pos(p)
                        unique[pos_key(pos)] = pos
                    cells_list = [unique[k] for k in sorted(unique, key=parse_pos_key)]
                except (ValueError, TypeError):
                    log(f"  invalid open_chest: {json.dumps(msg, separators=(',', ':'))[:160]}")
                    continue
                key = realm_key(r)
                with lock:
                    data = load_chest_data(key)
                    stores = []
                    locked = []
                    notices = []
                    for pos in cells_list:
                        pkey = pos_key(pos)
                        cell = data["cells"].get(pkey)
                        refused = chest_box_locked_by_other(data["cells"], pkey, state)
                        if refused is not None:
                            locked.append(pkey)
                            stores.append({"position": pos, "items": []})
                            notices.append("This chest is locked by "
                                           f"{refused['name'] or 'another player'}.")
                        elif (isinstance(cell, dict) and cell.get("grave")
                                and isinstance(cell.get("owner"), str)
                                and cell["owner"] != state["id"]):
                            locked.append(pkey)
                            stores.append({"position": pos, "items": []})
                        else:
                            stores.append({"position": pos,
                                           "items": list(cell["items"]) if cell else None})
                    state["chest_open"] = {"request": request, "realm": r,
                                           "cells": [pos_key(pos) for pos in cells_list],
                                           "locked": locked, "parts": {}}
                    send(c, {"type": "chest_opened", "realm": r,
                             "request": request, "stores": stores})
                    for text in notices:
                        command_notice(c, state, text)
            elif t == "chest_part":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                request = msg.get("request")
                store = msg.get("store")
                session = state.get("chest_open")
                if (isinstance(session, dict) and session.get("request") == request
                        and session.get("realm") == r and isinstance(store, dict)):
                    try:
                        pos = _clean_chest_pos(store.get("position"))
                        items = _clean_chest_items(store.get("items") or [])
                    except (ValueError, TypeError):
                        continue
                    pkey = pos_key(pos)
                    if pkey in session.get("cells", []):
                        session.setdefault("parts", {})[pkey] = items
            elif t == "close_chest":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                request = msg.get("request")
                changed = msg.get("changed")
                session = state.pop("chest_open", None)
                if not (isinstance(session, dict) and session.get("request") == request
                        and session.get("realm") == r):
                    continue
                if changed is not True:
                    continue
                key = realm_key(r)
                with lock:
                    data = load_chest_data(key)
                    cells = data["cells"]
                    box = f"{state['id']}:{secrets.token_hex(6)}"
                    locked = set(session.get("locked") or [])
                    touched = []
                    for pkey in session.get("cells", []):
                        existing = cells.get(pkey)
                        part = session.get("parts", {}).get(pkey)
                        if (pkey in locked
                                or chest_box_locked_by_other(cells, pkey, state) is not None):
                            if existing is not None:
                                existing["open"] = False
                            touched.append(pkey)
                            continue
                        if existing is None:
                            cells[pkey] = {"items": part if part is not None else [],
                                           "owner": state["id"], "grave": True,
                                           "box": box, "open": False}
                        else:
                            if part is not None:
                                existing["items"] = part
                            if existing.get("owner") is None:
                                existing["owner"] = state["id"]
                            if existing.get("box") is None:
                                existing["box"] = box
                            existing["open"] = False
                        touched.append(pkey)
                    data["revision"] = int(data.get("revision", 0)) + 1
                    save_chest_data(key, data)
                    send(c, {"type": "chest_prepared", "realm": r, "request": request})
                    broadcast_chests_changed(r, cells, set(touched))
                    send(c, {"type": "chest_committed", "realm": r, "request": request})
            elif t == "open_live_chest":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                if r != state.get("realm"):
                    r = realm
                request = msg.get("request")
                try:
                    if type(request) is not int:
                        raise ValueError("invalid chest request")
                    raw_cells = msg.get("cells")
                    if not isinstance(raw_cells, list) or not 1 <= len(raw_cells) <= 32:
                        raise ValueError("invalid chest cells")
                    unique = {}
                    for p in raw_cells:
                        pos = _clean_chest_pos(p)
                        unique[pos_key(pos)] = pos
                    cells_list = [unique[k] for k in sorted(unique, key=parse_pos_key)]
                except (ValueError, TypeError):
                    log(f"  invalid open_live_chest: {json.dumps(msg, separators=(',', ':'))[:160]}")
                    continue
                key = realm_key(r)
                with lock:
                    data = load_chest_data(key)
                    cells = data["cells"]
                    stores = []
                    changed_entries = []
                    notices = []
                    dirty = False
                    for pos in cells_list:
                        pkey = pos_key(pos)
                        cell = cells.get(pkey)
                        refused = chest_box_locked_by_other(cells, pkey, state)
                        if refused is not None:
                            stores.append({"position": pos, "items": []})
                            notices.append("This chest is locked by "
                                           f"{refused['name'] or 'another player'}.")
                            continue
                        if (cell is not None and cell.get("grave")
                                and isinstance(cell.get("owner"), str)
                                and cell["owner"] != state["id"]):
                            stores.append({"position": pos, "items": []})
                            continue
                        known = cell is not None
                        changed = False
                        if cell is None:
                            cell = {"items": [], "owner": None, "grave": False,
                                    "box": f"chest:{pkey}", "open": True}
                            cells[pkey] = cell
                            dirty = True
                            changed = True
                        elif not cell.get("open"):
                            cell["open"] = True
                            dirty = True
                            changed = True
                        # null = the server has no record, so the client rolls
                        # loot and uploads it with seed_chest; [] = a known,
                        # currently empty chest (matches the official server).
                        stores.append({"position": pos,
                                       "items": list(cell["items"]) if known else None})
                        if changed:
                            changed_entries.append({"position": pos,
                                                    "filled": bool(cell["items"]),
                                                    "open": True})
                    if dirty:
                        data["revision"] = int(data.get("revision", 0)) + 1
                        save_chest_data(key, data)
                    state["live_chest"] = {"request": request, "realm": r, "key": key,
                                           "cells": [pos_key(pos) for pos in cells_list]}
                    send(c, {"type": "chest_opened", "realm": r,
                             "request": request, "stores": stores})
                    for text in notices:
                        command_notice(c, state, text)
                    if changed_entries:
                        # The opener already knows; the official server only
                        # tells the other players in the realm.
                        broadcast_chests_changed(
                            r, cells,
                            {pos_key(e["position"]) for e in changed_entries},
                            exclude=state["id"])
            elif t == "seed_chest":
                # C>S: the client rolled a chest's loot after chest_opened
                # answered items:null and uploads the stacks here. The official
                # server stores them and broadcasts chests_changed; it sends no
                # direct reply (captures session-20261220-105744.jsonl:86689,
                # :89690 -> chests_changed at :86702, :89704).
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                if r != state.get("realm"):
                    r = realm
                request = msg.get("request")
                store = msg.get("store")
                session = state.get("live_chest")
                if not (isinstance(session, dict) and session.get("request") == request
                        and session.get("realm") == r and isinstance(store, dict)):
                    continue
                try:
                    pos = _clean_chest_pos(store.get("position"))
                    items = _clean_chest_items(store.get("items") or [])
                except (ValueError, TypeError):
                    continue
                pkey = pos_key(pos)
                if pkey not in session.get("cells", []):
                    continue
                key = session.get("key") or realm_key(r)
                with lock:
                    data = load_chest_data(key)
                    cells = data["cells"]
                    cell = cells.get(pkey)
                    refused = chest_box_locked_by_other(cells, pkey, state)
                    if refused is not None:
                        command_notice(c, state, "This chest is locked by "
                                       f"{refused['name'] or 'another player'}.")
                        continue
                    if (cell is not None and cell.get("grave")
                            and isinstance(cell.get("owner"), str)
                            and cell["owner"] != state["id"]):
                        continue
                    if cell is None:
                        cell = {"items": [], "owner": None, "grave": False,
                                "box": f"chest:{pkey}", "open": True}
                        cells[pkey] = cell
                    cell["items"] = items
                    cell["open"] = True
                    data["revision"] = int(data.get("revision", 0)) + 1
                    save_chest_data(key, data)
                broadcast_chests_changed(r, data["cells"], {pkey})
            elif t == "edit_chest":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                if r != state.get("realm"):
                    r = realm
                edit = msg.get("edit")
                slot = msg.get("slot")
                try:
                    if type(edit) is not int or type(slot) is not int or not 0 <= slot <= 255:
                        raise ValueError("invalid chest edit")
                    pos = _clean_chest_pos(msg.get("position"))
                except (ValueError, TypeError):
                    continue
                key = realm_key(r)
                with lock:
                    data = load_chest_data(key)
                    cells = data["cells"]
                    pkey = pos_key(pos)
                    cell = cells.get(pkey)
                    if cell is None:
                        cell = {"items": [], "owner": None, "grave": False,
                                "box": f"chest:{pkey}", "open": False}
                        cells[pkey] = cell
                    refused = chest_box_locked_by_other(cells, pkey, state)
                    if refused is not None:
                        send(c, {"type": "chest_edited", "realm": r, "edit": edit, "kept": True})
                        command_notice(c, state, "This chest is locked by "
                                       f"{refused['name'] or 'another player'}.")
                        continue
                    if (cell.get("grave") and isinstance(cell.get("owner"), str)
                            and cell["owner"] != state["id"]):
                        send(c, {"type": "chest_edited", "realm": r, "edit": edit, "kept": True})
                        continue
                    before_filled = bool(cell["items"])
                    by_slot = {item["slot"]: item for item in cell["items"]}
                    item = msg.get("item")
                    if (isinstance(item, dict) and type(item.get("id")) is int
                            and item["id"] > 0 and type(item.get("n")) is int and item["n"] > 0):
                        try:
                            norm = _clean_chest_items([dict(item, slot=slot)])
                        except (ValueError, TypeError):
                            norm = None
                        if norm is not None:
                            by_slot[slot] = norm[0]
                    else:
                        by_slot.pop(slot, None)
                    cell["items"] = [by_slot[k] for k in sorted(by_slot)]
                    data["revision"] = int(data.get("revision", 0)) + 1
                    save_chest_data(key, data)
                    filled = bool(cell["items"])
                    entry = {"position": pos, "filled": filled,
                             "open": bool(cell.get("open"))}
                send(c, {"type": "chest_edited", "realm": r, "edit": edit, "kept": True})
                if filled != before_filled:
                    with lock:
                        data2 = load_chest_data(key)
                    broadcast_chests_changed(r, data2["cells"], {pos_key(pos)},
                                             exclude=state["id"])
            elif t == "shut_live_chest":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                session = state.pop("live_chest", None)
                if not (isinstance(session, dict) and session.get("realm") == r):
                    continue
                key = session.get("key") or realm_key(r)
                with lock:
                    data = load_chest_data(key)
                    cells = data["cells"]
                    entries = []
                    for pkey in session.get("cells", []):
                        cell = cells.get(pkey)
                        if cell and cell.get("open"):
                            cell["open"] = False
                            entries.append({"position": list(parse_pos_key(pkey)),
                                            "filled": bool(cell["items"]), "open": False})
                    if entries:
                        data["revision"] = int(data.get("revision", 0)) + 1
                        save_chest_data(key, data)
                if entries:
                    with lock:
                        data2 = load_chest_data(key)
                    broadcast_chests_changed(r, data2["cells"],
                                             {pos_key(list(parse_pos_key(pkey)))
                                              for pkey in session.get("cells", [])
                                              if data2["cells"].get(pkey)})
            elif t == "get_furnaces":
                send(c, {"type": "furnaces", "realm": realm, "furnaces": []})
            elif t == "get_vehicles":
                key = realm_key(realm)
                with lock:
                    vehicles = [vehicle_entry(v) for v in vehicle_store(key).values()]
                send(c, {"type": "vehicles", "realm": realm,
                         "vehicles": vehicles, "next": None})
            elif t in ("place_vehicle", "move_vehicle", "take_vehicle", "ride_vehicle"):
                # Vehicle state is simulated by the clients; the server keeps
                # the authoritative placement table and emits the official
                # ServerMessage vehicle shapes (VehiclePlaced / VehicleNews /
                # VehicleMoved / VehicleRide / VehicleTaken).
                packet_realm = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                key = realm_key(packet_realm)
                if t == "place_vehicle":
                    vehicle = msg.get("vehicle")
                    if (isinstance(vehicle, dict) and vehicle.get("id") is not None
                            and type(vehicle["id"]) in (int, str)
                            and isinstance(vehicle.get("state"), dict)
                            and len(json.dumps(vehicle, separators=(",", ":"))) <= 16384):
                        vid = vehicle["id"]
                        with lock:
                            store = vehicle_store(key)
                            store[str(vid)] = vehicle
                            seq = VEHICLE_SEQ.get(key, 0) + 1
                            VEHICLE_SEQ[key] = seq
                            save_vehicle_data(key, seq, store)
                        broadcast_realm(packet_realm, {
                            "type": "vehicle_placed", "realm": packet_realm,
                            "id": vid, "seq": seq})
                        broadcast_realm(packet_realm, {
                            "type": "vehicle_news", "realm": packet_realm,
                            "vehicles": [vehicle_entry(vehicle)], "gone": []})
                elif t == "move_vehicle":
                    vid = msg.get("id")
                    new_state = msg.get("state") if isinstance(msg.get("state"), dict) else None
                    if vid is not None:
                        with lock:
                            store = vehicle_store(key)
                            target = store.get(str(vid))
                            if isinstance(target, dict):
                                if new_state is None:
                                    new_state = dict(target.get("state") or {})
                                    for field in ("p", "yaw", "tilt", "along", "off_rail", "v"):
                                        if field in msg:
                                            new_state[field] = msg[field]
                                target["state"] = new_state
                                save_vehicle_data(key, VEHICLE_SEQ.get(key, 0), store)
                                moved = {"type": "vehicle_moved", "realm": packet_realm,
                                         "id": vid, "by": state["id"], "state": new_state}
                            else:
                                moved = None
                        if moved is not None and len(json.dumps(moved, separators=(",", ":"))) <= 16384:
                            broadcast_realm(packet_realm, moved)
                elif t == "ride_vehicle":
                    vid = msg.get("id")
                    on = msg.get("on")
                    ride_state = msg.get("state") if isinstance(msg.get("state"), dict) else None
                    if vid is not None:
                        with lock:
                            store = vehicle_store(key)
                            target = store.get(str(vid))
                            ok = isinstance(target, dict)
                            updated = None
                            if ok:
                                if ride_state is not None:
                                    target["state"] = ride_state
                                if on is True:
                                    target["rider"] = state["id"]
                                elif on is False:
                                    if target.get("rider") in (None, state["id"]):
                                        target.pop("rider", None)
                                    else:
                                        ok = False
                                else:
                                    ok = False
                                if ok:
                                    save_vehicle_data(key, VEHICLE_SEQ.get(key, 0), store)
                                    updated = target
                        if ok and on is False:
                            # The official server does not answer a dismount with
                            # vehicle_ride: it re-broadcasts the parked vehicle
                            # (held) and then releases network authority with a
                            # vehicle_moved state:null so the client keeps
                            # simulating the cart's momentum.
                            broadcast_realm(packet_realm, {
                                "type": "vehicle_news", "realm": packet_realm,
                                "vehicles": [vehicle_entry(updated)], "gone": []})
                            broadcast_realm(packet_realm, {
                                "type": "vehicle_moved", "realm": packet_realm,
                                "id": vid, "by": state["id"], "state": None})
                        else:
                            try:
                                send(c, {"type": "vehicle_ride", "realm": packet_realm,
                                         "id": vid, "ok": ok})
                            except OSError:
                                pass
                            if updated is not None:
                                broadcast_realm(packet_realm, {
                                    "type": "vehicle_news", "realm": packet_realm,
                                    "vehicles": [vehicle_entry(updated)], "gone": []})
                elif t == "take_vehicle":
                    vid = msg.get("id")
                    request = msg.get("request")
                    if vid is not None:
                        with lock:
                            store = vehicle_store(key)
                            target = store.pop(str(vid), None)
                            if isinstance(target, dict):
                                seq = VEHICLE_SEQ.get(key, 0) + 1
                                VEHICLE_SEQ[key] = seq
                                save_vehicle_data(key, seq, store)
                                state_obj = target.get("state")
                                stack = state_obj.get("stack") if isinstance(state_obj, dict) else None
                                if not isinstance(stack, dict):
                                    stack = {"id": 0, "n": 0, "data": 0}
                                taken = {"type": "vehicle_taken", "realm": packet_realm,
                                         "request": request, "id": vid,
                                         "stack": stack, "seq": seq}
                            else:
                                taken = None
                        if taken is not None:
                            broadcast_realm(packet_realm, {
                                "type": "vehicle_news", "realm": packet_realm,
                                "vehicles": [], "gone": [vid]})
                            try:
                                send(c, taken)
                            except OSError:
                                pass
            elif t == "get_ground_items":
                req_realm = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                send_ground_snapshot(c, req_realm, msg.get("after"))
            elif t == "get_hung_pictures":
                send(c, {"type": "hung_pictures", "realm": realm, "revision": 0, "entries": [], "next": None})
            elif t == "get_player_heads":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                send(c, player_heads_packet(r, msg.get("after")))
            elif t == "place_player_head":
                handle_place_player_head(c, state, msg)
            elif t == "get_bed_claims":
                send(c, {"type": "bed_claims", "realm": realm, "beds": [], "own": None})
            elif t == "get_realm_props":
                r = msg.get("realm") if isinstance(msg.get("realm"), dict) else realm
                send(c, realm_props_packet(r, msg.get("after")))
            elif t == "edit_realm_prop":
                handle_edit_realm_prop(c, state, msg)
            elif t == "get_auction":
                send(c, auction_board_for(state["id"]))
            elif t == "auction_order":
                handle_auction_order(c, state, msg)
            elif t == "auction_claimed":
                handle_auction_claimed(c, state, msg)
            elif t == "publish_painting":
                painting = make_shared_painting(msg.get("painting"), state)
                if painting is None:
                    send(c, {"type": "painting_rejected",
                             "reason": "invalid painting"})
                else:
                    key = bytes(painting["id"]).hex()
                    with lock:
                        previous = PAINTINGS_BY_ID.get(key)
                        if previous is not None:
                            PAINTINGS[:] = [p for p in PAINTINGS
                                            if bytes(p["id"]).hex() != key]
                        PAINTINGS.insert(0, painting)
                        PAINTINGS_BY_ID[key] = painting
                        changed = previous != painting
                        if changed:
                            try:
                                save_paintings()
                            except OSError as exc:
                                log(f"  painting save failed: {exc!r}")
                        recipients = [(ident, peer) for ident, peer in SESSIONS.items()
                                      if peer.get("joined")]
                    if changed:
                        notify_painting_discord(painting)
                    packet = {"type": "painting_shared",
                              "painting": wire_painting(painting)}
                    for ident, peer in recipients:
                        try:
                            send(CLIENTS[ident], packet)
                        except (OSError, KeyError):
                            pass
                    send(c, {"type": "recent_paintings",
                             "ids": [p["id"] for p in PAINTINGS[:9]]})
            elif t == "get_paintings":
                with lock:
                    snapshot = list(PAINTINGS)
                for painting in snapshot:
                    send(c, {"type": "painting_shared",
                             "painting": wire_painting(painting)})
                send(c, {"type": "recent_paintings",
                         "ids": [p["id"] for p in snapshot[:9]]})
            elif t == "list_realms":
                send_realm_list(c, state)
            elif t == "lookup_dimensions":
                dimensions = []
                current = realm_key(state.get("realm") or {})
                for key in msg.get("names", []):
                    if not isinstance(key, str):
                        continue
                    owner = creative_home_owner(key)
                    if (owner is not None and owner != state.get("id")
                            and current != realm_key({"kind": "dimension", "key": key})):
                        continue
                    dimensions.append(dimension_info({"kind": "dimension", "key": key},
                                                     state.get("id")))
                send(c, {"type": "dimension_entries", "request": msg.get("request"),
                         "dimensions": dimensions})
            elif t == "friends_page":
                with lock:
                    send_friend_lists(state, page=True)
            elif t in ("friend_invite", "friend_accept", "friend_remove"):
                handle_friend_action(c, state, msg)
            elif t == "mob_roles":
                if SYNC_SIM:
                    refresh_sim(realm)
                elif is_hub(realm):
                    send(c, {"type": "mob_roles", "realm": realm,
                             "authority": HUB_NO_AUTHORITY, "peers": [state["id"]]})
                else:
                    send(c, {"type": "mob_roles", "realm": realm, "authority": state["id"],
                             "peers": [state["id"]]})
            elif t == "clock":
                if SYNC_SIM:
                    relay_sim(state, msg)
                elif is_hub(realm):
                    send(c, {"type": "clock", "realm": realm, "lead": False,
                             "clock": hub_clock_snapshot(realm_key(realm)), "snap": True})
                elif day_lock_active(state):
                    send_clock(c, state, state.get("day_lock_target_time", DAY_TIME), snap=True)
                else:
                    send(c, {"type": "clock", "realm": realm, "lead": True, "clock": None, "snap": True})
            elif t == "mob_frame":
                relay_sim(state, msg)
            elif t == "mob_hit":
                relay_mob_hit(state, msg.get("hit"))
            elif t == "living_mobs":
                store_living_mobs(state, msg)
            elif t == "mob_fell":
                if SYNC_SIM and state.get("joined") and realm:
                    mob_id = msg.get("mob")
                    if type(mob_id) is int and 0 <= mob_id < 2**64:
                        with lock:
                            sim = SIM_REALMS.setdefault(realm_key(realm),
                                                        {"leader": None, "clock": None})
                            sim["last_fell"] = {"mob": mob_id,
                                                "p": msg.get("p"),
                                                "burnt": msg.get("burnt"),
                                                "killer": msg.get("killer")}
            elif t == "shots":
                relay_shots(state, msg.get("shots"))
            elif t == "player_hit":
                relay_player_hit(state, msg.get("target"), msg.get("hit"))
            elif t in ("drop_ground_item", "throw_ground_item", "mine_ground_item"):
                item = normalize_ground_item(msg.get("item"))
                if item is None:
                    log(f"  invalid ground item: {json.dumps(msg.get('item'))[:160]}")
                    continue
                key = realm_key(realm)
                gid = item["id"]
                with lock:
                    items, meta = ground_state(key)
                    existing = gid in items
                    if existing:
                        seq = meta["drop_seq"].get(gid)
                        if seq is None:
                            meta["seq"] += 1
                            seq = meta["seq"]
                            meta["drop_seq"][gid] = seq
                        wire = _ground_wire_item(items[gid])
                    else:
                        meta["seq"] += 1
                        seq = meta["seq"]
                        meta["drop_seq"][gid] = seq
                        item.setdefault("at", time.time())
                        items[gid] = item
                        if len(items) > GROUND_MAX_ITEMS:
                            items.pop(next(iter(items)), None)
                        save_ground(key)
                        wire = _ground_wire_item(item)
                broadcast_realm(realm, {"type": "ground_dropped", "realm": realm,
                                        "id": gid, "seq": seq})
                if existing:
                    send(c, {"type": "ground_news", "realm": realm,
                             "items": [wire], "gone": []})
                else:
                    broadcast_realm(realm, {"type": "ground_news", "realm": realm,
                                            "items": [wire], "gone": []})
            elif t == "settle_ground_item":
                gid = msg.get("id")
                pos = msg.get("p")
                key = realm_key(realm)
                settled = None
                if type(gid) is int and valid_ground_pos(pos):
                    with lock:
                        items, _meta = ground_state(key)
                        ground = items.get(gid)
                        if ground is not None:
                            ground["p"] = list(pos)
                            ground.pop("v", None)
                            save_ground(key)
                            settled = {"type": "ground_news", "realm": realm,
                                       "items": [_ground_wire_item(ground)], "gone": []}
                if settled is not None:
                    broadcast_realm(realm, settled)
            elif t == "release_ground_items":
                ids = msg.get("ids")
                if isinstance(ids, list):
                    key = realm_key(realm)
                    released = []
                    with lock:
                        items, _meta = ground_state(key)
                        for gid in ids[:1024]:
                            if type(gid) is not int:
                                continue
                            ground = items.get(gid)
                            if ground is not None and ground.get("held") is not False:
                                ground["held"] = False
                                released.append(_ground_wire_item(ground))
                        if released:
                            save_ground(key)
                    if released:
                        broadcast_realm(realm, {"type": "ground_news", "realm": realm,
                                                "items": released, "gone": []})
            elif t in ("portal_ground_item", "throw_ground_coins"):
                # 1602 client vocabulary additions whose authority/partial-take
                # semantics are not established yet; log them explicitly.
                log(f"  unhandled 1602 ground variant {t}: "
                    f"{json.dumps(msg, separators=(',', ':'))[:240]}")
            elif t in ("take_ground_item", "take_ground_items"):
                if not SYNC_PICKUP:
                    log(f"  pickup sync isolated; ignoring {t}: "
                        f"{json.dumps(msg, separators=(',', ':'))[:240]}")
                    continue
                key = realm_key(realm)
                if t == "take_ground_item":
                    claims = [(msg.get("request"), msg.get("id"), msg.get("n"))]
                else:
                    raw_claims = msg.get("claims")
                    claims = []
                    if isinstance(raw_claims, list):
                        for claim in raw_claims[:64]:
                            if (isinstance(claim, list) and len(claim) >= 3):
                                claims.append((claim[0], claim[1], claim[2]))
                for request, gid, requested in claims:
                    with lock:
                        mutated, broadcast_packet, taken_packet = apply_ground_take(
                            state, realm, key, request, gid, requested)
                    if taken_packet is None:
                        continue
                    if mutated:
                        broadcast_realm(realm, broadcast_packet)
                    send(c, dict(taken_packet))
            elif t == "died":
                if state.get("joined") and not state.get("dead"):
                    state["dead"] = True
                    credit_kill(state)
                    state.pop("last_attacker", None)
                    announce_death(state, msg.get("cause"))
            elif t == "respawned":
                state["dead"] = False
            elif t == "leaving":
                # Going back to the title screen: keep the realm for the next
                # sign-in before the socket closes.
                remember_last_realm(state.get("id"), state.get("realm"))
            elif t == "dungeon":
                send(c, {"type": "dungeon", "realm": realm, "by": "",
                         "msg": {"d": "shared", "on": True}})
            elif t == "shop_ask":
                if msg.get("act") != "Look":
                    log(f"  unsupported shop action: {msg.get('act')!r}")
                    send(c, {"type": "error", "message": "Shop transactions are not implemented locally yet."})
                send(c, {"type": "shop_state", "view": {
                    "pebbles": 0, "daily": {"streak": 0, "next": 1, "day": 1,
                                             "ready": False, "reward": 10},
                    "products": SHOP_PRODUCTS, "said": None, "claimed": None}})
            elif t == "leaderboard":
                try:
                    send(c, {"type": "leaderboard", "rows": leaderboard_rows(state, msg.get("standing"))})
                except (OSError, ValueError) as exc:
                    log(f"leaderboard unavailable: {exc!r}")
                    send(c, {"type": "error", "message": "Leaderboard is unavailable locally."})
            elif t == "get_shared_books":
                # OFF by default (PEBBLE_SHARED_BOOKS=1 enables): a shared_book
                # for a destination the client was not told about - or does not
                # expect where it is - drops the 2103 connection (2026-12-23).
                # When ON, serve the known book dimensions round-robin
                # (falling back to the reference capture's books when the
                # registry is empty) and announce each destination with
                # dimension_added before its first shared_book.
                if SHARED_BOOKS_ENABLED:
                    books = [shared_book_record(k) for k in servable_book_keys()]
                    if not books:
                        books = [b for k, b in SHARED_BOOKS.items()
                                 if not book_dimensions.entry_defect(
                                     k, {"seed": (b.get("destination") or {}).get("seed")},
                                     b.get("destination"))]
                    if books:
                        offset = state.get("book_offset", 0)
                        book = books[offset % len(books)]
                        state["book_offset"] = offset + 1
                        dim_key = (book.get("destination") or {}).get("key")
                        announced = state.setdefault("announced_book_dims", set())
                        if isinstance(dim_key, str) and dim_key not in announced:
                            announced.add(dim_key)
                            send(c, {"type": "dimension_added",
                                     "dimension": dimension_info({"kind": "dimension", "key": dim_key})})
                        send(c, with_book_reference({"type": "shared_book", "book": book},
                                                   dim_key, state))
            elif t == "about_dimension":
                info = dimension_info({"kind": "dimension", "key": msg.get("key", "")})
                record = book_record(info["key"]) or {}
                send(c, {"type": "dimension_about", "key": info["key"],
                         "about": "Local dimension: " + info["title"],
                         "by": record.get("author") or "Local server"})
            elif t == "tower_book":
                # The client asks the Book Tower for the record of the book it
                # carries, by seed, every ~10 s while it holds one. Answer with
                # the captured shared_book shape when the seed is a dimension
                # we know; otherwise stay silent (the request is retried).
                seed = msg.get("seed")
                key = f"book-{seed:016x}" if type(seed) is int and seed >= 0 else None
                if key and book_record(key) and not book_entry_defect(key):
                    send(c, with_book_reference({"type": "shared_book",
                                                "book": shared_book_record(key)}, key, state))
            elif t == "channel_chat":
                chat_text = msg.get("text")
                stripped = chat_text.strip() if isinstance(chat_text, str) else ""
                double_slash = parse_double_slash_command(chat_text)
                if double_slash is not None:
                    dot_command(c, state, double_slash)
                elif stripped.startswith("."):
                    # Real clients send commands with a dot (their slash-prefix
                    # mod rewrites `/x` to `.x`); accept both forms.
                    if not try_feature_command(c, state, stripped):
                        dot_command(c, state, stripped)
                elif stripped.lower() == "/seed":
                    command_notice(c, state, current_seed_text(state))
                elif stripped.startswith("/"):
                    slash_text = stripped
                    if (try_feature_command(c, state, slash_text)
                            or try_channel_command(c, state, slash_text)):
                        pass
                    else:
                        slash_parts = slash_text[1:].split()
                        slash_cmd = slash_parts[0].lower() if slash_parts else ""
                        if slash_cmd in ("pos", "coords") and len(slash_parts) == 1:
                            command_notice(c, state, position_text(state))
                        elif slash_cmd == "flat":
                            flat_command(c, state,
                                         slash_text.split(None, 1)[1] if len(slash_parts) > 1 else "")
                        elif slash_cmd in ("setspawn", "spawnpoint") and len(slash_parts) == 1:
                            set_spawn_here(c, state)
                        elif slash_cmd == "tp":
                            tp_command(c, state, slash_parts)
                        elif slash_cmd in ("up", "down"):
                            teleport_vertical(c, state, slash_parts, 1 if slash_cmd == "up" else -1)
                        elif slash_cmd in ("tpa", "tpahere", "tpaccept", "tpdeny"):
                            dot_command(c, state, "." + slash_text[1:])
                        elif slash_cmd == "killall" and len(slash_parts) == 1:
                            kill_all_mobs(c, state)
                        elif slash_cmd in ("undo", "rejoin", "msg", "message", "tell",
                                            "whisper", "w", "dm", "r", "reply"):
                            dot_command(c, state, "." + slash_text[1:])
                        elif parse_time_command("." + slash_text[1:]) is not None:
                            action, value = parse_time_command("." + slash_text[1:])
                            handle_time_command(c, state, action, value)
                        else:
                            channel_chat(c, state, msg, discord_explicit=True)
                else:
                    channel_chat(c, state, msg, discord_explicit=True)
            elif t == "chat":
                text = msg.get("text") or ""
                double_slash = parse_double_slash_command(text)
                if double_slash is not None:
                    dot_command(c, state, double_slash)
                    continue
                stripped = text.strip() if isinstance(text, str) else ""
                if stripped.startswith("."):
                    if not try_feature_command(c, state, stripped):
                        dot_command(c, state, stripped)
                    continue
                if stripped.startswith("/") and (
                        try_feature_command(c, state, stripped)
                        or try_channel_command(c, state, stripped)):
                    continue
                if text.startswith("/"):
                    parts = text[1:].split()
                    cmd = (parts[0].lower() if parts else "")
                    if cmd in ("global", "world", "friends") and len(parts) > 1:
                        # Explicit commands are unambiguous even for clients
                        # that send untagged chat. Do not infer a channel from
                        # ordinary text, since it may have been friends-only.
                        channel_chat(c, state, {"text": text[1:].split(None, 1)[1],
                                                "global": cmd == "global",
                                                "friends": cmd == "friends"},
                                     discord_explicit=cmd == "global")
                    elif cmd in ("time", "day", "night", "day-on", "day-off"):
                        action, value = parse_time_command("." + text[1:].strip())
                        handle_time_command(c, state, action, value)
                    elif cmd == "seed" and len(parts) == 1:
                        command_notice(c, state, current_seed_text(state))
                    elif cmd in ("pos", "coords") and len(parts) == 1:
                        command_notice(c, state, position_text(state))
                    elif cmd in ("setspawn", "spawnpoint") and len(parts) == 1:
                        set_spawn_here(c, state)
                    elif cmd == "tp":
                        tp_command(c, state, parts)
                    elif cmd in ("up", "down"):
                        teleport_vertical(c, state, parts, 1 if cmd == "up" else -1)
                    elif cmd in ("tpa", "tpahere", "tpaccept", "tpdeny"):
                        dot_command(c, state, "." + text[1:].strip())
                    elif cmd == "killall" and len(parts) == 1:
                        kill_all_mobs(c, state)
                    elif cmd in ("undo", "rejoin", "msg", "message", "tell",
                                 "whisper", "w", "dm", "r", "reply"):
                        dot_command(c, state, "." + text[1:].strip())
                    elif cmd in ("gamemode", "gm", "creative", "survival", "spectator"):
                        choice = cmd if cmd in MODES else (parts[1].lower() if len(parts) > 1 else "")
                        mode = {"0": "survival", "survival": "survival", "1": "creative",
                                "creative": "creative", "2": "spectator",
                                "spectator": "spectator"}.get(choice)
                        if mode:
                            set_player_mode(c, state, mode)
                        else:
                            send(c, {"type": "error", "message": "Use /gamemode survival, creative, or spectator."})
                    elif cmd == "v" and len(parts) == 1 and PRIVATE_VANISH:
                        set_player_mode(c, state, vanish_mod.toggle_mode(state), view="creative")
                    elif cmd == "op":
                        send(c, {"type": "operator", "op": is_admin(state)})
                    elif cmd == "hall":
                        join_realm(c, state, REAL_HALL, server_push=True)
                        command_notice(c, state, "Joining the real Hall")
                    elif cmd == "home":
                        join_realm(c, state, {"kind": "home", "owner": state["id"]}, server_push=True)
                    elif cmd == "flat":
                        flat_command(c, state,
                                     text[1:].split(None, 1)[1] if len(parts) > 1 else "")
                    elif cmd in ("visit", "go") and len(parts) == 2:
                        # Enter another player's Home realm. The server owns the
                        # join; the client's mirror check is only a local gate.
                        wanted = parts[1].lstrip("@").casefold()
                        with lock:
                            target = next((s for s in SESSIONS.values()
                                           if s.get("joined") and s.get("name", "").casefold() == wanted),
                                          None)
                            target_id = target.get("id") if target else None
                        if target_id is None:
                            send(c, {"type": "error",
                                     "message": f"No online player named {parts[1]}."})
                        elif target_id == state["id"]:
                            send(c, {"type": "error", "message": "That is your own Home."})
                        else:
                            join_realm(c, state, {"kind": "home", "owner": target_id}, server_push=True)
                    continue
                if text.strip():
                    if UNTAGGED_CHAT_MODE == "error":
                        send(c, {"type": "error", "message": "Chat channel unavailable; message not sent."})
                    else:
                        speak_channel(c, state, state.get("speaking_channel", "local"), text,
                                     discord_explicit=(state.get("speaking_channel") == "global"))
            elif t == "set_game_mode":
                m = msg.get("mode")
                if type(m) is int:
                    m = {0: "survival", 1: "creative", 2: "spectator"}.get(m)
                if m not in MODES:
                    send(c, {"type": "error", "message": "Use survival, creative, or spectator."})
                    continue
                set_player_mode(c, state, m)
            elif t == "creative_stack":
                # The client has already created the stack locally; this message
                # only asks the server to persist it. No reply type has been
                # verified, so stay silent instead of sending an error toast the
                # client would surface. Grants are NOT persisted here.
                log(f"  creative_stack ignored (not persisted): "
                    f"{json.dumps(msg, separators=(',', ':'))[:160]}")
            elif t == "switch_test_realm":
                # Pages are never interpreted, retained or saved. Without
                # PEBBLE_MOD_TEST_REALM the switch is refused; with it, the last
                # page of a batch earns one test_realm_changing so the client
                # runs its own local scenario.
                reply = test_realm_mod.handle_pages(state, msg, TEST_REALM)
                if reply is not None:
                    send(c, reply)
            elif t == "teleport_request":
                request_teleport(c, state, msg.get("player"))
            elif t == "teleport_accept":
                accept_teleport(c, state, msg.get("player"))
            elif t == "save_progress":
                idx = msg.get("index")
                total = msg.get("total")
                if (type(idx) is not int or type(total) is not int or not 0 < total <= 1000
                        or not 0 <= idx < total or not isinstance(msg.get("data"), str)):
                    state["pages"] = {}
                    state["page_total"] = None
                    send(c, {"type": "error", "message": "Invalid progress page"})
                    finish_save_batch(c, state)
                    continue
                if idx == 0:
                    state["pages"] = {}
                    state["page_total"] = total
                if state.get("page_total") != total:
                    state["pages"] = {}
                    state["page_total"] = None
                    send(c, {"type": "error", "message": "Incomplete progress save"})
                    finish_save_batch(c, state)
                    continue
                state["pages"][idx] = msg
                state["save_in_flight"] = True
                if len(state["pages"]) == total:
                    try:
                        with lock:
                            save_progress(state["id"], state["pages"], total,
                                          state.get("inventory_slot", "normal"))
                    except (ValueError, OSError, KeyError, zlib.error) as exc:
                        log(f"progress save rejected: {exc!r}")
                        send(c, {"type": "error", "message": "Could not save progress"})
                    else:
                        send(c, {"type": "progress_saved"})
                        try:
                            harvest_book_dimensions(state["pages"].values())
                        except (OSError, ValueError, TypeError, KeyError) as exc:
                            log(f"book dimensions: {exc!r}")
                    finally:
                        state["pages"] = {}
                        state["page_total"] = None
                        finish_save_batch(c, state)
            elif t == "reset_profile":
                # Captured official flow: {"type":"reset_profile",
                # "confirmation":"RESET"} wipes the game profile, answers
                # {"type":"profile_reset"} and drops the connection; the
                # reconnect token stays valid, so the client logs straight
                # back in. profile_reset_rejected exists in the client enum
                # but its exact shape was never captured, so an invalid
                # confirmation is only logged (never a fatal frame).
                if msg.get("confirmation") != "RESET":
                    log(f"  reset_profile ignored: invalid confirmation from {state['id']}")
                    continue
                try:
                    reset_profile(state["id"])
                except (OSError, ValueError) as exc:
                    log(f"  profile reset failed for {state['id']}: {exc!r}")
                    continue
                state["pages"] = {}
                state["page_total"] = None
                send(c, {"type": "profile_reset"})
                break

            elif t == "edit_blocks":
                r = msg.get("realm") or state.get("realm") or realm
                key = realm_key(r)
                edits = msg.get("edits")
                read_only = is_real_hall(state.get("realm")) or (
                    is_hub(state.get("realm")) and not state.get("hub_editable"))
                if read_only and isinstance(edits, list) and edits:
                    try:
                        for edit in edits:
                            encode_cell(edit)
                    except (ValueError, KeyError, TypeError, struct.error):
                        send(c, {"type": "error", "message": "Could not save block edits"})
                        continue
                    with lock:
                        ent = realm_entry(state["realm"])
                        corrected = []
                        for edit in edits:
                            prev, material = current_block_cell(state["realm"], tuple(edit["position"]))
                            restored = {"position": list(edit["position"]),
                                        "state": prev if isinstance(prev, int) else 0}
                            if material is not None:
                                restored["material"] = material
                            corrected.append(restored)
                        broadcast_blocks_changed(state["realm"], ent["revision"],
                                                 state["id"], corrected, {},
                                                 ack_edits=edits)
                    command_notice(c, state, "The real Hall is read-only."
                                   if is_real_hall(state.get("realm"))
                                   else "The Hub is read-only here; use /edit.")
                    continue
                try:
                    if r != state.get("realm") or not isinstance(edits, list) or not edits:
                        raise ValueError("realm not editable or empty edit batch")
                    for edit in edits:
                        encode_cell(edit)
                    dropped = [e for e in edits if e["position"][1] == 0]
                    if dropped:
                        # A y=0 cell in an overlay resets the 1602 client
                        # (live: a Home join dropped after the first snapshot
                        # page), so never apply, store or broadcast them.
                        edits = [e for e in edits if e["position"][1] != 0]
                        log(f"dropped {len(dropped)} y=0 cell(s)")
                        if not edits:
                            continue
                    with lock:
                        ent = realm_entry(r)
                        ed = load_edits(key)
                        chest_data = load_chest_data(key)
                        chest_cells = chest_data["cells"]
                        explosion = explosion_like_edits(edits)
                        corrected = []
                        broken = []
                        refusals = []
                        stale_previous = 0
                        mined = 0
                        for edit in edits:
                            pos = list(edit["position"])
                            new_state = edit["state"]
                            prev, prev_material = current_block_cell(r, tuple(pos))
                            expected = edit.get("o")
                            if (type(expected) is int and isinstance(prev, int)
                                    and expected != prev):
                                # 2001 sends the previous state as "o"; the
                                # official server can use it for conflict
                                # detection. We only record the mismatch for
                                # now (see docs/protocol/PROTOCOL.md).
                                stale_previous += 1
                            prev_edit = {"position": pos,
                                         "state": prev if isinstance(prev, int) else 0}
                            if prev_material is not None:
                                prev_edit["material"] = prev_material
                            cell = chest_cells.get(pos_key(pos))
                            refused = chest_box_locked_by_other(chest_cells, pos_key(pos), state)
                            if refused is not None and new_state != prev:
                                # Only the locking player (or an admin) may
                                # change a locked chest; echo the old state so
                                # the client restores it.
                                corrected.append(prev_edit)
                                refusals.append("This chest is locked by "
                                                f"{refused['name'] or 'another player'}.")
                                continue
                            if explosion and cell is not None and new_state != prev:
                                # TNT/wand blasts are bulk air edits; a chest
                                # must survive them like the client protects
                                # other chest types.
                                corrected.append(prev_edit)
                                refusals.append("Chests cannot be destroyed by explosions.")
                                continue
                            if (isinstance(prev, int) and (prev >> 6) == GRAVESTONE_BLOCK_ID
                                    and new_state != prev):
                                owner = cell.get("owner") if isinstance(cell, dict) else None
                                if isinstance(owner, str) and owner != state["id"]:
                                    # Non-owners cannot break or replace someone else's
                                    # gravestone; send the previous state back so the
                                    # breaker's client restores the block.
                                    corrected.append(prev_edit)
                                    continue
                            if new_state == 0 and isinstance(prev, int) and prev != 0:
                                broken.append((pos, prev))
                            prev_shape = ((prev & 63) >> 3) if isinstance(prev, int) else 0
                            new_shape = (new_state & 63) >> 3
                            if (prev_shape != 0 and new_shape == 0 and new_state != 0
                                    and isinstance(prev, int)
                                    and (prev >> 6) != GRAVESTONE_BLOCK_ID):
                                above = (pos[0], pos[1] + 1, pos[2])
                                if ((r.get("kind") == "hall" and 1 <= above[1] <= 127)
                                        or (r.get("kind") != "hall" and 0 <= above[1] <= 255)):
                                    above_state = current_block_state(r, above)
                                    if above_state in (None, 0):
                                        corrected.append(prev_edit)
                                        above_edit = dict(edit)
                                        above_edit["position"] = list(above)
                                        corrected.append(above_edit)
                                        continue
                            corrected.append(edit)
                            # A break is a cell becoming air. The client repeats
                            # its edits after a reconnect; air sent again for a
                            # cell that is already air is not another break.
                            if edit["state"] == 0 and prev != 0:
                                mined += 1
                        if stale_previous:
                            log(f"{stale_previous} edit(s) carried a stale 'o' "
                                "(client previous state)")
                        for edit in corrected:
                            ed[pos_key(edit["position"])] = stored_edit(
                                edit["state"], edit.get("material"), edit.get("w"))
                        revision = ent["revision"] + 1
                        save_edits(key, ed, revision)
                        ent["revision"] = revision
                        add_blocks_mined(mined)
                        broadcast_blocks_changed(r, revision, state["id"], corrected,
                                                  chest_cells, ack_edits=edits)
                        for bpos, bstate in broken:
                            broadcast_realm(r, {"type": "block_damage", "realm": r,
                                                "at": bpos, "state": bstate,
                                                "damage": 1.0, "breaker": state["id"]})
                        # Keep the per-realm chest ledger in step with gravestone
                        # and chest block edits, and notify grave owners.
                        chest_dirty = False
                        removed_boxes = set()
                        removed_cells = {}
                        affected_owners = set()
                        for edit in corrected:
                            pos = list(edit["position"])
                            pkey = pos_key(pos)
                            block_id = edit_state(edit["state"]) >> 6
                            cell = chest_cells.get(pkey)
                            if cell is not None and block_id not in CHEST_BLOCK_IDS:
                                removed_boxes.add(cell.get("box") or pkey)
                            if block_id == GRAVESTONE_BLOCK_ID:
                                if cell is not None:
                                    if cell.get("owner"):
                                        affected_owners.add(cell["owner"])
                                    if not cell.get("grave"):
                                        cell["grave"] = True
                                        chest_dirty = True
                                else:
                                    below = chest_cells.get(pos_key([pos[0], pos[1] - 1, pos[2]]))
                                    if below is not None and below.get("grave") and below.get("owner"):
                                        chest_cells[pkey] = {
                                            "items": [], "owner": below["owner"], "grave": True,
                                            "box": below.get("box") or pkey, "open": False}
                                        affected_owners.add(below["owner"])
                                        chest_dirty = True
                        if removed_boxes:
                            for pkey in list(chest_cells):
                                cell = chest_cells[pkey]
                                if (cell.get("box") or pkey) in removed_boxes:
                                    if cell.get("owner"):
                                        affected_owners.add(cell["owner"])
                                    removed_cells[pkey] = {
                                        "items": [],
                                        "owner": cell.get("owner"),
                                        "grave": bool(cell.get("grave")),
                                        "box": cell.get("box") or pkey,
                                        "open": False}
                                    del chest_cells[pkey]
                                    chest_dirty = True
                        if chest_dirty:
                            chest_data["revision"] = int(chest_data.get("revision", 0)) + 1
                            save_chest_data(key, chest_data)
                        if removed_cells:
                            broadcast_chests_changed(r, removed_cells,
                                                     set(removed_cells))
                        for owner in affected_owners:
                            send_grave_owned(owner, r, key)
                        for text in dict.fromkeys(refusals):
                            command_notice(c, state, text)
                except (ValueError, KeyError, TypeError, struct.error, OSError) as exc:
                    log(f"block edit rejected: {exc!r}")
                    send(c, {"type": "error", "message": "Could not save block edits"})
            elif t == "block_damage":
                at = msg.get("at")
                bstate = msg.get("state")
                amount = msg.get("amount")
                if (isinstance(at, list) and len(at) == 3
                        and all(type(v) is int for v in at)
                        and type(bstate) is int and 0 <= bstate <= 65535
                        and finite_number(amount) and 0.0 <= float(amount) <= 1.0):
                    broadcast_realm(realm, {"type": "block_damage", "realm": realm,
                                            "at": at, "state": bstate,
                                            "damage": float(amount),
                                            "breaker": state["id"]},
                                    exclude=state["id"])
            elif t == "publish_head_look":
                publish_head_look(state, msg.get("look"))
            elif t == "get_player_head_look":
                owner = msg.get("owner")
                if not isinstance(owner, str) or not re.fullmatch(r"[0-9a-f]{32}", owner):
                    send(c, {"type": "error", "message": "Invalid player head owner."})
                    continue
                with lock:
                    peer = SESSIONS.get(owner)
                    if peer is not None and "published_head_look" in peer:
                        look = peer["published_head_look"]
                    else:
                        look = load_published_head_look(owner)
                    send(c, {"type": "player_head_look", "owner": owner, "look": look})
            elif t == "outfit":
                outfit = msg.get("outfit")
                if valid_outfit(outfit):
                    with lock:
                        state["outfit"] = outfit
                        remember_look(state, outfit["look"])
                        relay_outfit(state)
            elif t == "client_info":
                state["client_info"] = True
            elif t == "wearing":
                pass
            elif t == "watch_realms":
                watched = normalize_watch_realms(msg.get("realms"), state)
                if watched is None:
                    send(c, {"type": "error", "message": "Invalid realm watch list."})
                    continue
                state["watched_realms"] = watched
                for r in watched:
                    send_watched_poses(c, r)
            elif t == "take_player_head":
                handle_take_player_head(c, state, msg)
            elif t in ("milestone", "milestone_detail", "vitals"):
                # One-way state reports: the official captures contain no
                # server reply of these names and they carry no request id.
                log(f"ignored {t} from {state['id']}: notification, no reply expected")
            else:
                if (state.get("build") or 0) >= BUILD_2103:
                    # No 2103 type is known beyond the 2001 vocabulary; log the
                    # type instead of ever answering an unknown frame with a
                    # guessed shape (a malformed reply can drop the client).
                    log(f"  2103 {t} {json.dumps(msg, separators=(',', ':'))[:200]}")
                else:
                    log(f"  (unhandled {t})")
    except _RejoinKick:
        # Match the C# reconnect (AbortWithReset): the client resumes on a
        # reset socket, not a graceful FIN.
        state["abort_conn"] = True
    except Exception as e:
        if not state.get("hub_refresh"):
            log(f"err {e!r}")
    finally:
        with lock:
            if CLIENTS.get(state["id"]) is c:
                _cancel_notice_timer(state)
                state["notice_queue"] = []
                CLIENTS.pop(state["id"], None)
                SESSIONS.pop(state["id"], None)
                if state.get("joined"):
                    clear_vehicle_rider(state.get("realm"), state["id"])
                refresh_friend_presence(state["id"])
                for key in list(TELEPORT_REQUESTS):
                    if state["id"] in key:
                        TELEPORT_REQUESTS.pop(key, None)
                broadcast_roster()
                remember_last_realm(state.get("id"), state.get("realm"))
                schedule_leave(state)
                refresh_sim(state.get("realm"))
        if state.pop("abort_conn", False):
            try:
                c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            except OSError:
                pass
        log("close")
        c.close()

CELLS = open(os.environ.get("PEBBLE_HOME_CELLS", os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "snapshot_cells.txt"))).read().strip()
HALL_CELLS = open(os.environ.get("PEBBLE_HALL_CELLS", os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "hall_cells.txt"))).read().strip()


def _real_hall_path():
    """Captured official Hall overlay: explicit setting, else the default capture."""
    explicit = os.environ.get("PEBBLE_REAL_HALL_CELLS")
    if explicit is not None:
        # An explicitly empty setting disables the overlay entirely.
        return explicit or None
    default = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hall_cells.txt")
    return default if os.path.isfile(default) else None


_REAL_HALL_PATH = _real_hall_path()
# The official Hall is a client-side base template plus this small edit
# overlay. Never fall back to our Hub map: without a capture the overlay is
# empty and the client renders its baked-in Hall.
REAL_HALL_CELLS = (open(_REAL_HALL_PATH).read().strip()
                   if _REAL_HALL_PATH else "")
EMPTY_CELLS = base64.b64encode(gzip.compress(b"")).decode()
REALMS = {}
DEFAULT_HALL_SPAWN = [70.7053, 65.0, 64.4698]
REAL_HALL_KEY = "real-hall"
# The Hub's hidden dimension key. It shares the Hub's world record (the
# "hall" storage key) so /hub, /edit and old Hall portals see one map.
HUB_KEY = "zhub"
HUB_SEED = 0


def _hub_peek_page_size():
    try:
        value = int(os.environ.get("PEBBLE_HUB_PEEK_PAGE", "64"))
    except ValueError:
        return 64
    return value if 1 <= value <= 4096 else 64


HUB_PEEK_PAGE = _hub_peek_page_size()
# Runtime override for the peek page size, set through the admin API
# (GET/POST /v1/hub/peek_page) so it can be probed without a restart.
HUB_PEEK_PAGE_CONFIG = {"size": HUB_PEEK_PAGE}
# Server side of the hub_potlings clientside mod (matches the znw profile
# switch). Off by default; the parity tests enable it explicitly.
HUB_POTLINGS_ENABLED = os.environ.get("PEBBLE_HUB_POTLINGS", "0") != "0"
# Server side of the server-steered Hub snowman (the C# dev profile enables it
# by default; the Python emulator keeps it off unless a test asks for it).
HUB_SNOWMAN_ENABLED = os.environ.get("PEBBLE_HUB_SNOWMAN", "0") != "0"
HUB_SNOWMAN_SEED = os.environ.get("PEBBLE_HUB_SNOWMAN_SEED")
# Experimental: answer a join naming the zhub dimension with the Hall-kind
# joined shape (the client then renders its Hall base). Off by default.
HUB_PORTAL_ENTRY_JOINS_HALL = os.environ.get("PEBBLE_HUB_PORTAL_ENTRY_JOINS_HALL", "0") != "0"


class HallRealm(dict):
    """Hall realm reference carrying a private storage key.

    The key is an attribute, not an item, so frames still serialize exactly
    ``{"kind": "hall"}`` and the client renders its built-in Hall.
    """

    def __init__(self, key=None):
        super().__init__(kind="hall")
        self.key = key

    def __eq__(self, other):
        return (dict.__eq__(self, other) is True
                and getattr(other, "key", None) == self.key)

    def __ne__(self, other):
        return not self.__eq__(other)


REAL_HALL = HallRealm(REAL_HALL_KEY)


def is_real_hall(r):
    return isinstance(r, HallRealm) and r.key is not None


HUB_PREVIEW_CACHE = {}


def _hub_preview_cells(limit=64):
    """Hub cells around the arrival point, without merging the whole map."""
    spawn = tuple(load_realm_spawn("hall") or DEFAULT_HALL_SPAWN)
    cached = HUB_PREVIEW_CACHE.get(spawn)
    if cached is not None:
        return cached[:limit]
    raw, fast = _hall_raw(HALL_CELLS)
    picked = []
    if fast:
        for x, z, y, state in struct.iter_unpack("<HHBH", raw):
            dx, dy, dz = x - spawn[0], y - spawn[1], z - spawn[2]
            if -32 <= dx <= 32 and -32 <= dy <= 32 and -32 <= dz <= 32:
                picked.append((dx * dx + dy * dy + dz * dz, x, y, z, state))
        picked.sort()
    cells = [{"position": [x, y, z], "state": state}
             for _dist, x, y, z, state in picked]
    if not cells:
        try:
            cells = snapshot_edits({"kind": "hall"})
        except ValueError:
            # Undecodable legacy snapshot: still answer the preview with an
            # empty terminating page instead of dropping the connection.
            cells = []
    HUB_PREVIEW_CACHE[spawn] = cells
    return cells[:limit]


def send_hub_peek(c, state, msg):
    """Bounded peek of our Hub for Hub portals.

    The Hub is a 675k-cell server-side map; paging it 64 cells at a time would
    never finish, so the portal preview gets one page around the arrival point
    and the full structure streams when the player joins. The real Hall is only
    reachable through the explicit ``.hall`` command, never through a peek.
    """
    with lock:
        ent = realm_entry({"kind": "hall"})
        page = {"seed": ent["seed"], "revision": ent["revision"],
                "unchanged": False, "edits": _hub_preview_cells(), "next": None}
    send(c, {"type": "realm_peek", "request": msg.get("request"),
             "realm": {"kind": "hall"}, "page": page})


HUB_PEEK_ORDER = {}


def _hub_peek_order(revision, centre):
    """Nearest-first merged Hub cells around the arrival/exit point, per revision."""
    centre = tuple(centre)
    cached = HUB_PEEK_ORDER.get("entry")
    if cached is not None and cached[0] == revision and cached[1] == centre:
        return cached[2]
    edits = snapshot_edits({"kind": "dimension", "key": HUB_KEY})

    def sort_key(edit):
        x, y, z = edit["position"]
        return ((x - centre[0]) ** 2 + (y - centre[1]) ** 2 + (z - centre[2]) ** 2,
                x, y, z)

    order = sorted(edits, key=sort_key)
    HUB_PEEK_ORDER["entry"] = (revision, centre, order)
    return order


def hub_peek_centre(msg):
    """The lead's exit stand when the request carries one, else the Hub spawn."""
    exit_shape = msg.get("exit")
    if isinstance(exit_shape, dict):
        stands = exit_shape.get("stands")
        if (isinstance(stands, list) and stands
                and isinstance(stands[0], list) and len(stands[0]) == 3
                and all(type(v) is int for v in stands[0])):
            return stands[0]
    spawn = load_realm_spawn("hall")
    return list(spawn) if isinstance(spawn, list) and len(spawn) == 3 else list(DEFAULT_HALL_SPAWN)


def send_hub_dimension_peek(c, state, msg):
    """Paged peek of the Hub dimension: our merged map, nearest-first.

    ``next`` is an opaque cursor ``[offset, -1, -1]``; a real position from an
    older cursor is still honoured as "resume after this cell". The page size
    is PEBBLE_HUB_PEEK_PAGE (default 64, the official page size).
    """
    with lock:
        r = {"kind": "dimension", "key": HUB_KEY}
        ent = realm_entry(r)
        revision = ent["revision"]
        after = msg.get("after")
        cached = msg.get("cached")
        unchanged = (not (isinstance(after, list) and after)
                     and isinstance(cached, list) and len(cached) == 2
                     and type(cached[0]) is int and type(cached[1]) is int
                     and cached[0] == HUB_SEED and cached[1] == revision)
        edits = []
        next_pos = None
        if not unchanged:
            order = _hub_peek_order(revision, hub_peek_centre(msg))
            offset = 0
            if (isinstance(after, list) and len(after) == 3
                    and all(type(v) is int for v in after)):
                if after[1] == -1 and after[2] == -1:
                    offset = max(0, after[0])
                else:
                    for i, edit in enumerate(order):
                        if edit["position"] == after:
                            offset = i + 1
                            break
            batch = order[offset:offset + HUB_PEEK_PAGE_CONFIG["size"]]
            edits = [dict(edit) for edit in batch]
            if batch and offset + len(batch) < len(order):
                next_pos = [offset + len(batch), -1, -1]
        terrain = ent["terrain"] if ent["terrain"] is not None else DEFAULT_TERRAIN
        page = {"seed": HUB_SEED, "terrain": wire_terrain(terrain, state),
                "revision": revision, "unchanged": unchanged,
                "edits": edits, "next": next_pos}
    send(c, {"type": "realm_peek", "request": msg.get("request"),
             "realm": {"kind": "dimension", "key": HUB_KEY}, "page": page})


def realm_key(r):
    k = (r or {}).get("kind") or "home"
    if k == "hall":
        return "hall" if getattr(r, "key", None) is None else f"hall:{r.key}"
    # The Hub dimension is the same world record as the Hub Hall alias.
    if k == "dimension" and r.get("key") == HUB_KEY:
        return "hall"
    return f"{k}:{r.get('owner') or r.get('key')}"

def new_realm(r):
    # The hidden Hub dimension shares the Hall entry (realm_key maps it to
    # "hall"): it must be built from the Hub cells, never as an empty world.
    hall = r.get("kind") == "hall" or is_hub_dimension(r)
    seed = LEGACY_HOME_SEED if LEGACY_HOME_SEED is not None else 0
    if r.get("kind") == "home":
        seed = home_seed(r.get("owner"))
    if r.get("kind") == "dimension":
        try:
            key = r.get("key", "")
            if key.startswith("book-") and len(key) == 21:
                seed = int(key[5:], 16)
        except ValueError:
            pass
    info = ((HUB_DIMENSIONS.get(r.get("key")) or REFERENCE_DIMENSIONS.get(r.get("key"), {}))
            if r.get("kind") == "dimension" else {})
    if r.get("kind") == "dimension" and is_creative_home_key(r.get("key")):
        info = {"seed": creative_home_seed(creative_home_owner(r["key"])),
                "terrain": 8}
    seed = info.get("seed", seed)
    if hall:
        terrain = None
    elif r.get("kind") == "home":
        terrain = home_terrain(r.get("owner"))
    else:
        terrain = info.get("terrain", DEFAULT_TERRAIN)
    return {"revision": max(1342, load_revision(realm_key(r))) if hall else load_revision(realm_key(r)),
            "seed": None if hall else seed,
            "terrain": terrain,
            "cells": ((REAL_HALL_CELLS if is_real_hall(r) else HALL_CELLS) if hall
                      else (CELLS if r == {"kind": "home", "owner": FIXED} else ""))}


def realm_entry(r):
    """The REALMS entry for r, created once.

    new_realm() reads the realm's state files (revision from edits.json), so
    REALMS.setdefault(key, new_realm(r)) paid that read on EVERY call even
    when the entry was already there - the dimension directory alone did it
    once per dimension.
    """
    key = realm_key(r)
    ent = REALMS.get(key)
    if ent is None:
        ent = REALMS[key] = new_realm(r)
    return ent

def dimension_info(r, viewer_id=None):
    key = r["key"]
    if is_creative_home_key(key):
        ent = realm_entry(r)
        info = creative_home_info(creative_home_owner(key), viewer_id)
        info.update({"seed": ent["seed"], "terrain": wire_terrain_id(ent["terrain"], viewer_id)})
        return info
    ent = realm_entry(r)
    info = dict(REFERENCE_DIMENSIONS.get(r["key"], {}))
    if r["key"] in HUB_DIMENSIONS:
        info.update(HUB_DIMENSIONS[r["key"]])
    info.update({"key": r["key"], "title": info.get("title", r["key"]),
                 "seed": ent["seed"], "terrain": wire_terrain_id(ent["terrain"], viewer_id)})
    record = book_record(r["key"])
    if record and record.get("title"):
        info["title"] = record["title"]
    return info

def edit_state(value):
    """Return the packed block state from a stored edit value."""
    if isinstance(value, dict):
        value = value.get("state")
    return value if type(value) is int else None


def edit_material(value):
    """Return the optional material metadata (u16) from a stored edit value."""
    if isinstance(value, dict):
        material = value.get("material")
        if type(material) is int and 0 <= material <= 65535:
            return material
    return None


def edit_w(value):
    """Return the optional w flag from a stored edit value."""
    if isinstance(value, dict) and isinstance(value.get("w"), bool):
        return value["w"]
    return None


def stored_edit(state, material=None, w=None):
    """Store ordinary edits as bare ints; keep metadata only when present."""
    if material is None and w is None:
        return int(state)
    out = {"state": int(state)}
    if material is not None:
        out["material"] = int(material)
    if w is not None:
        out["w"] = bool(w)
    return out


def encode_cell(edit):
    pos = edit["position"]
    state = edit["state"]
    material = edit.get("material")
    w = edit.get("w")
    if (not isinstance(pos, list) or len(pos) != 3 or any(type(v) is not int for v in pos)
            or type(state) is not int
            or (material is not None and (type(material) is not int or not 0 <= material <= 65535))
            or (w is not None and type(w) is not bool)):
        raise ValueError("unsupported block edit")
    x, y, z = pos
    if not (0 <= x <= 65535 and 0 <= z <= 65535 and 0 <= y <= 255 and 0 <= state <= 65535):
        raise ValueError("block edit out of range")
    if material is not None:
        if y > 127:
            raise ValueError("extended block edit y out of range")
        # Extended cells carry the material u16 after state and set y's high bit.
        return struct.pack("<HHBH", x, z, y | 0x80, state) + struct.pack("<H", material)
    # Captured ordinary cells: x:u16, z:u16, y:u8, state:u16 (little endian).
    return struct.pack("<HHBH", x, z, y, state)


def current_block_cell(r, pos):
    """Return (state, material) at pos, or (None, None) when unknown."""
    key = realm_key(r)
    k = ",".join(str(int(v)) for v in pos)
    ed = load_edits(key)
    if k in ed:
        value = ed[k]
        return edit_state(value), edit_material(value)
    if (r or {}).get("kind") == "hall" or is_hub_dimension(r):
        _raw, decodable, ordered, _raw_mod = _hall_base(hall_base_cells(r))
        if decodable:
            i = bisect.bisect_left(ordered, tuple(pos), key=lambda item: item[0])
            if i < len(ordered) and ordered[i][0] == tuple(pos):
                state, extra = ordered[i][1]
                return state, extra
            return 0, None
    return None, None


def current_block_state(r, pos):
    """Return the current packed block state at pos, or None if unknown."""
    return current_block_cell(r, pos)[0]


def base_block_cell(r, pos):
    """Return (state, material) of the pre-edit base cell, or (0, None)."""
    key = realm_key(r)
    if (r or {}).get("kind") == "hall" or is_hub_dimension(r):
        _raw, decodable, ordered, _raw_mod = _hall_base(hall_base_cells(r))
        if decodable:
            i = bisect.bisect_left(ordered, tuple(pos), key=lambda item: item[0])
            if i < len(ordered) and ordered[i][0] == tuple(pos):
                state, extra = ordered[i][1]
                return state, extra
        return 0, None
    ent = REALMS.get(key)
    if isinstance(ent, dict) and ent.get("cells"):
        try:
            cells = decode_snapshot_cells(base64.b64decode(ent["cells"]))
            if tuple(pos) in cells:
                return cells[tuple(pos)]
        except (ValueError, binascii.Error):
            pass
    return 0, None


def base_block_state(r, pos):
    """Return the base (pre-edit) block state at pos, or 0 when absent."""
    return base_block_cell(r, pos)[0]


def hidden_grave_positions(r, viewer_id, chest_cells=None):
    """Positions of gravestones in r that belong to someone other than viewer."""
    if not isinstance(viewer_id, str):
        return set()
    key = realm_key(r)
    if chest_cells is None:
        chest_cells = load_chest_data(key)["cells"]
    hidden = set()
    for pkey, cell in chest_cells.items():
        if (isinstance(cell, dict) and cell.get("grave")
                and isinstance(cell.get("owner"), str)
                and cell["owner"] != viewer_id):
            hidden.add(pkey)
    return hidden


def snapshot_edits(r, viewer_id=None):
    ent = realm_entry(r)
    raw = base64.b64decode(ent["cells"])
    cells = decode_snapshot_cells(raw)
    hidden = hidden_grave_positions(r, viewer_id) if viewer_id else set()
    for key, value in load_edits(realm_key(r)).items():
        state = edit_state(value)
        material = edit_material(value)
        if state is None:
            continue
        if key in hidden and (state >> 6) == GRAVESTONE_BLOCK_ID:
            continue
        pos = tuple(int(v) for v in key.split(","))
        if pos[1] == 0 and not ((r or {}).get("kind") == "hall" or is_hub_dimension(r)):
            # Old stored y=0 rows are never served outside the Hall; the
            # client resets its connection on a y=0 overlay cell.
            continue
        edit = {"position": list(pos), "state": state}
        if material is not None:
            edit["material"] = material
        encode_cell(edit)
        cells[pos] = (state, material)
    out = []
    for pos, (state, extra) in sorted(cells.items()):
        if pos[1] == 0 and not ((r or {}).get("kind") == "hall" or is_hub_dimension(r)):
            continue
        edit = {"position": list(pos), "state": state}
        if extra is not None:
            edit["material"] = extra
        out.append(edit)
    return out

def decode_snapshot_cells(raw):
    """Decode ordinary and extended snapshot cells into {(x,y,z): (state, extra)}."""
    cells = {}
    offset = 0
    while offset < len(raw):
        if offset + 7 > len(raw):
            raise ValueError("truncated snapshot cell")
        x, z, y_raw, state = struct.unpack_from("<HHBH", raw, offset)
        offset += 7
        extra = None
        y = y_raw
        if y_raw & 0x80:
            y = y_raw & 0x7f
            if offset + 2 > len(raw):
                raise ValueError("truncated extended snapshot cell")
            extra = struct.unpack_from("<H", raw, offset)[0]
            offset += 2
        cells[(x, y, z)] = (state, extra)
    return cells

def encode_snapshot_cells(cells):
    """Encode sorted (x,y,z) cells, preserving extended-cell extras."""
    raw = bytearray()
    for (x, y, z), (state, extra) in cells:
        if extra is None:
            raw += struct.pack("<HHBH", x, z, y, state)
        else:
            raw += struct.pack("<HHBH", x, z, y | 0x80, state)
            raw += struct.pack("<H", extra)
    return bytes(raw)

SNAPSHOT_CACHE = {}
HALL_BASE_CACHE = {}
# 1024 ordinary cells = 7,168 raw bytes -> 9,558 base64 chars; the complete
# JSON frame stays comfortably below the client's 16 KiB frame cap.
SNAPSHOT_PAGE_CELLS = 1024


def hall_base_cells(r):
    """Base Hall snapshot for a realm: the real Hall or our customized Hub."""
    return REAL_HALL_CELLS if is_real_hall(r) else HALL_CELLS


def _hall_raw(cells=None):
    cells = HALL_CELLS if cells is None else cells
    cached = HALL_BASE_CACHE.get(("raw", cells))
    if cached is not None:
        return cached
    raw = base64.b64decode(cells)
    fast = len(raw) % 7 == 0
    if fast:
        prev = None
        for x, z, y, state in struct.iter_unpack("<HHBH", raw):
            if y & 0x80:
                fast = False
                break
            pos = (x, y, z)
            if prev is not None and pos <= prev:
                fast = False
                break
            prev = pos
    HALL_BASE_CACHE[("raw", cells)] = (raw, fast)
    return raw, fast


def _hall_base(cells=None):
    cells = HALL_CELLS if cells is None else cells
    cached = HALL_BASE_CACHE.get(("base", cells))
    if cached is not None:
        return cached
    raw, _fast = _hall_raw(cells)
    try:
        decoded = decode_snapshot_cells(raw)
    except ValueError:
        decoded = None
    ordered = sorted(decoded.items()) if decoded is not None else None
    result = (raw, decoded is not None, ordered, len(raw) % 7)
    HALL_BASE_CACHE[("base", cells)] = result
    return result


def _build_hall_fast_chunks(raw, edit_map):
    count = len(raw) // 7
    if not edit_map:
        return [raw[i * 7:min(count, i + SNAPSHOT_PAGE_CELLS) * 7]
                for i in range(0, count, SNAPSHOT_PAGE_CELLS)] or [b""]
    items = sorted(edit_map.items())
    out = bytearray()
    base_idx = 0
    for pos, state in items:
        lo, hi = 0, count
        while lo < hi:
            mid = (lo + hi) // 2
            x, z, y, _state = struct.unpack_from("<HHBH", raw, mid * 7)
            if (x, y, z) < pos:
                lo = mid + 1
            else:
                hi = mid
        idx = lo
        if idx > base_idx:
            out += raw[base_idx * 7:idx * 7]
            base_idx = idx
        replaced = False
        if idx < count:
            x, z, y, _state = struct.unpack_from("<HHBH", raw, idx * 7)
            if (x, y, z) == pos:
                out += struct.pack("<HHBH", pos[0], pos[2], pos[1], state)
                base_idx = idx + 1
                replaced = True
        if not replaced:
            out += struct.pack("<HHBH", pos[0], pos[2], pos[1], state)
    out += raw[base_idx * 7:]
    step = SNAPSHOT_PAGE_CELLS * 7
    return [bytes(out[i:i + step]) for i in range(0, len(out), step)] or [b""]


def _build_snapshot_chunks(r, revision, viewer_id=None):
    key = realm_key(r)
    hidden = hidden_grave_positions(r, viewer_id) if viewer_id else set()
    if r.get("kind") == "hall" or is_hub_dimension(r):
        base_cells = hall_base_cells(r)
        edit_map = {}
        has_material = False
        for pos_key, value in ({} if is_real_hall(r) else load_edits(key)).items():
            state = edit_state(value)
            if state is None:
                continue
            if pos_key in hidden and (state >> 6) == GRAVESTONE_BLOCK_ID:
                continue
            edit_map[tuple(int(v) for v in pos_key.split(","))] = value
            if edit_material(value) is not None:
                has_material = True
        raw, fast = _hall_raw(base_cells)
        if fast and not has_material:
            ordinary = {pos: edit_state(value) for pos, value in edit_map.items()}
            chunks = _build_hall_fast_chunks(raw, ordinary)
        else:
            raw, decodable, base_ordered, raw_mod = _hall_base(base_cells)
            if not decodable:
                # Keep malformed/legacy fixture bytes byte-for-byte.
                chunks = [raw]
                if edit_map:
                    edits = []
                    for pos, value in sorted(edit_map.items()):
                        edit = {"position": list(pos), "state": edit_state(value)}
                        material = edit_material(value)
                        if material is not None:
                            edit["material"] = material
                        edits.append(edit)
                    chunks += [b"".join(encode_cell(e) for e in edits[i:i + SNAPSHOT_PAGE_CELLS])
                               for i in range(0, len(edits), SNAPSHOT_PAGE_CELLS)]
            elif not edit_map and raw_mod != 0:
                # Official extended-cell Hall snapshot: preserve bytes unchanged.
                chunks = [raw]
            else:
                if edit_map:
                    cells = dict(base_ordered)
                    for pos, value in edit_map.items():
                        cells[pos] = (edit_state(value), edit_material(value))
                    ordered = sorted(cells.items())
                else:
                    ordered = base_ordered
                # The client requires snapshot cells sorted by x/y/z and a page
                # must stay below the 16 KiB frame cap.
                chunks = [encode_snapshot_cells(ordered[i:i + SNAPSHOT_PAGE_CELLS])
                          for i in range(0, len(ordered), SNAPSHOT_PAGE_CELLS)] or [b""]
    else:
        edits = snapshot_edits(r, viewer_id)
        chunks = [b"".join(encode_cell(e) for e in edits[i:i + SNAPSHOT_PAGE_CELLS])
                  for i in range(0, len(edits), SNAPSHOT_PAGE_CELLS)] or [b""]
    return chunks


def send_snapshot(c, r, viewer_id=None):
    key = realm_key(r)
    with lock:
        ent = realm_entry(r)
        revision = ent["revision"]
        cache_key = key
        if viewer_id and hidden_grave_positions(r, viewer_id):
            cache_key = (key, revision, viewer_id)
        cached = SNAPSHOT_CACHE.get(cache_key)
        if cached is not None and cached[0] == revision:
            chunks = cached[1]
        else:
            chunks = _build_snapshot_chunks(r, revision, viewer_id)
            SNAPSHOT_CACHE[cache_key] = (revision, chunks)
        # Send the whole snapshot under the connection lock so peer broadcasts
        # (poses/outfits/clock) cannot interleave frames between snapshot pages;
        # the real client resets on interleaved large multi-page snapshots.
        for i, chunk in enumerate(chunks):
            send(c, {"type": "block_snapshot_cells", "realm": r, "revision": revision,
                     "cells": base64.b64encode(chunk).decode("ascii"),
                     "complete": i == len(chunks) - 1})
        try:
            send_ground_snapshot(c, r)
        except OSError:
            pass

def is_hub(r):
    """Our Hub: the Hall we own, or its hidden joinable dimension."""
    if not isinstance(r, dict):
        return False
    if r.get("kind") == "hall":
        return not is_real_hall(r)
    return is_hub_dimension(r)


def is_hub_dimension(r):
    return (isinstance(r, dict) and r.get("kind") == "dimension"
            and r.get("key") == HUB_KEY)


def open_hall_home_portal(c, state, home=None):
    """Open the Hall Home portal and join Home (the entry transition)."""
    home = home or {"kind": "home", "owner": state["id"]}
    if state.get("realm") == home:
        return
    with lock:
        ent = realm_entry(home)
    send(c, {"type": "home_portal_opened", "owner": home.get("owner") or state["id"],
             "request": state.get("home_peek_request", 0),
             "name": state.get("name") or "Home",
             "seed": ent["seed"], "terrain": wire_terrain(ent["terrain"], state)})
    join_realm(c, state, home)


def maybe_enter_hall_home_portal(c, state, pos):
    """Enter Home only when the feet are inside the Home portal block volume.

    Looking at the portal or standing in an adjacent block never enters. The
    trigger re-arms after leaving the volume, so the portal exit you arrive on
    when returning to the Hall cannot bounce you straight back into Home.
    """
    if (not state.get("joined") or not state.get("id")
            or not is_hub(state.get("realm"))):
        return
    if not in_home_portal(pos):
        state["home_portal_armed"] = True
        return
    if not state.get("home_portal_armed"):
        return
    state["home_portal_armed"] = False
    open_hall_home_portal(c, state)


def parse_realm_key(key):
    """Inverse of realm_key(). The Hub alias and its hidden dimension both
    fold to "hall", so a remembered Hub always restores read-only."""
    if not isinstance(key, str) or not key:
        return None
    if key == "hall":
        return {"kind": "hall"}
    kind, _, rest = key.partition(":")
    if not rest:
        return None
    if kind == "hall":
        return HallRealm(rest)
    if kind == "home":
        return {"kind": "home", "owner": rest}
    if kind == "dimension":
        return {"kind": "dimension", "key": rest}
    return None


def resolve_remembered_realm(ident):
    """The account's remembered realm, or None when it no longer resolves."""
    r = parse_realm_key(last_realm(ident))
    if r is None:
        return None
    if is_hub(r):
        return {"kind": "hall"}
    if r.get("kind") == "home":
        owner = r.get("owner")
        if owner == ident:
            return r
        exists = bool(owner) and (
            os.path.isfile(player_path(owner))
            or os.path.isdir(realm_state_dir("home:" + owner))
            or ("home:" + owner) in REALMS)
        return r if exists else None
    if r.get("kind") == "dimension":
        key = r.get("key") or ""
        if is_creative_home_key(key):
            return r if creative_home_owner(key) == ident else None
        known = (key in HUB_DIMENSIONS or key in REFERENCE_DIMENSIONS
                 or key in FEATURED_DIMENSIONS or ("dimension:" + key) in REALMS)
        return r if known else None
    return r if is_real_hall(r) else None


def welcome_realm(state):
    """The realm a fresh sign-in is moved to after its first join. Never the
    realm named in `welcome`: that is always the Hall (the official server's
    235 of 235 captured welcome frames, reconnects included), and the client
    chooses its realm itself in the join it sends."""
    pending = state.get("pending_realm")
    if isinstance(pending, dict):
        return pending
    return resolve_remembered_realm(state.get("id")) or {"kind": "hall"}


def realm_label(state, r):
    if is_hub(r):
        return "Hub"
    if is_real_hall(r):
        return "real Hall"
    if r.get("kind") == "hall":
        return "Hall"
    if r.get("kind") == "home":
        return "Home"
    key = r.get("key") or ""
    if is_creative_home_key(key):
        return "Creative Home"
    return "dimension " + key


class _RejoinKick(Exception):
    """Close the connection so the client reconnects and re-joins its realm."""


def rejoin_command(c, state):
    """Kick the connection; the client reconnects into its remembered realm.

    The 2103 client's death screen and stuck state are client-side: a fresh
    `joined` on the same connection does not clear the death screen (verified
    in game), and chat cannot be sent while dead. The client reconnects by
    itself after a server close - the same shape reset_profile uses.
    """
    r = state.get("realm")
    if not state.get("joined") or not isinstance(r, dict):
        command_notice(c, state, "Join a realm first.")
        return
    was_dead = bool(state.get("dead"))
    state["dead"] = False
    state.pop("last_attacker", None)
    command_notice(c, state, f"Rejoining {realm_label(state, r)}")
    remember_last_realm(state.get("id"), r)
    if was_dead:
        raise _RejoinKick()
    join_realm(c, state, r, force=True)


def deliver_private_message(c, state, target, text):
    """One line for each of the two involved sessions, nobody else."""
    target_c = CLIENTS.get(target.get("id"))
    command_notice(c, state, f"you -> {target.get('name')}: {text}")
    if target_c is not None:
        command_notice(target_c, target, f"{state.get('name')} -> you: {text}")
    # Both sides can /r the other: a reply continues the conversation.
    target["last_messenger"] = state.get("id")
    state["last_messenger"] = target.get("id")


def message_command(c, state, arg_text):
    split = (arg_text or "").split(None, 1)
    if len(split) < 2 or not split[1].strip():
        command_notice(c, state, "Use /msg <player> <message>")
        return
    wanted, text = split[0].lstrip("@"), split[1].strip()
    with lock:
        peers = [p for p in SESSIONS.values()
                 if isinstance(p.get("id"), str) and isinstance(p.get("name"), str) and p["name"]]
    target = next((p for p in peers if p["name"].casefold() == wanted.casefold()), None)
    if target is None:
        matches = [p for p in peers if p["name"].casefold().startswith(wanted.casefold())]
        if len(matches) == 1:
            target = matches[0]
        elif len(matches) > 1:
            names = ", ".join(p["name"] for p in matches)
            command_notice(c, state, f"Several players match '{wanted}': {names}.")
            return
    if target is None:
        command_notice(c, state, f"{wanted} is not online")
        return
    if target["id"] == state["id"]:
        command_notice(c, state, "You cannot message yourself.")
        return
    deliver_private_message(c, state, target, text)


def reply_command(c, state, text):
    text = (text or "").strip()
    if not text:
        command_notice(c, state, "Use /r <message>")
        return
    with lock:
        target = SESSIONS.get(state.get("last_messenger"))
    if target is None:
        command_notice(c, state, "No one to reply to.")
        return
    deliver_private_message(c, state, target, text)


def join_realm(c, state, r, hub_editable=None, server_push=False, force=False):
    with lock:
        portal_entry = is_hub_dimension(r)
        if portal_entry and HUB_PORTAL_ENTRY_JOINS_HALL:
            r = {"kind": "hall"}
        previous = state.get("realm") if state.get("joined") else None
        previous_hub_editable = state.get("hub_editable", False)
        if hub_editable is not None and is_hub(r):
            state["hub_editable"] = bool(hub_editable)
        elif portal_entry:
            state["hub_editable"] = False
        elif not is_hub(r):
            state["hub_editable"] = False
        was_creative = (isinstance(previous, dict)
                        and is_creative_home_key(previous.get("key")))
        now_creative = is_creative_home_key((r or {}).get("key"))
        redirected = False
        pending = state.get("pending_realm")
        if isinstance(pending, dict):
            redirected = True
            # The reconnect that swapped the progress slot asked for a realm;
            # the client's own join (from the loaded save location) is only a
            # hint, so redirect the first join to the remembered destination.
            state.pop("pending_realm", None)
            if pending != r:
                r = pending
                now_creative = is_creative_home_key(r.get("key"))
            player = load_player(state["id"])
            if player.pop("pending_realm", None) is not None:
                save_player(state["id"], player)
        if redirected and isinstance(r, dict) and r.get("kind") == "home":
            # The client restores its own last position, which belongs to the
            # old world. Move it next to the owner on its first pose in the new
            # one instead of dropping it into unknown terrain.
            state["pending_arrival"] = None
            for ident, peer in list(SESSIONS.items()):
                if ident == state.get("id") or not peer.get("joined"):
                    continue
                if realm_key(peer.get("realm")) != realm_key(r):
                    continue
                pos = peer.get("pos")
                if (isinstance(pos, list) and len(pos) == 3
                        and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                and math.isfinite(v) for v in pos)):
                    state["pending_arrival"] = [float(v) for v in pos]
                    break
        if is_hub_dimension(r):
            if HUB_PORTAL_ENTRY_JOINS_HALL:
                r = {"kind": "hall"}
            state["hub_editable"] = False
        slot = state.get("inventory_slot", "normal")
        if now_creative and slot != "creative":
            request_slot_swap(c, state, "creative", r,
                              "Joining your Creative Home - reconnecting to swap inventory.")
            return
        if not now_creative and slot == "creative":
            request_slot_swap(c, state, "normal", r,
                              "Leaving your Creative Home - reconnecting to restore inventory.")
            return
        # force is /rejoin: an intentional re-entry of the SAME realm.
        if (not force and state.get("joined") and previous is not None and previous == r
                and not (is_hub(r)
                         and previous_hub_editable != state.get("hub_editable"))):
            # The 1602 client repeats its join right after a realm transition.
            # The official server answers the duplicate with nothing, so do
            # not replay the join payload (roster, joined, portals, clock).
            log(f"duplicate join ignored: {state.get('name')} already in {realm_key(r)}")
            return
        # The 2103 client keys its world rebuild on the realm KIND it is in: a
        # server-pushed joined that only changes the key of the SAME kind
        # (Home -> another Home) is applied to the OLD generated terrain. The
        # client does rebuild on a join IT sends, so route the switch through a
        # reconnect and redirect that join with pending_realm.
        if (server_push and previous is not None and previous != r
                and isinstance(previous, dict) and isinstance(r, dict)
                and previous.get("kind") == "home" and r.get("kind") == "home"):
            if state.get("id"):
                player = load_player(state["id"])
                player["pending_realm"] = r
                save_player(state["id"], player)
            state["pending_realm"] = r
            log(f"realm switch {realm_key(previous)} -> {realm_key(r)} "
                f"for {state.get('name')}: reconnect so the client rebuilds")
            reconnect_client(c, state, f"realm switch to {realm_key(r)}")
            return
        started = time.perf_counter()
        state["joined"] = True
        state["realm"] = r
        remember_last_realm(state.get("id"), r)
        # Leaving OUR Hub through a door carries one potling along (the 2103
        # client only moves mobs between realms on a player transit).  The
        # potling loop drains it outside this lock: the grant writes the
        # account file.
        if (HUB_POTLINGS_ENABLED and state.get("id") and isinstance(previous, dict)
                and is_hub(previous) and not is_hub(r)
                and isinstance(r, dict) and r.get("kind") in ("dimension", "home")):
            with lock:
                POTLING_TRAVEL["carries"].append((state["id"], realm_key(r)))
        # A join the client sent is confirmed by definition; a pushed one is not
        # until the client asks for the realm itself.
        state["client_join_confirmed"] = (not server_push) or redirected
        # Entering the Hall always starts disarmed: the arrival point may be the
        # Home portal exit itself, and only leaving the volume re-arms it.
        if isinstance(r, dict) and r.get("kind") == "hall":
            state["home_portal_armed"] = False
        if force or previous != r:
            state["pos"] = None
            # Portal claims are per realm; a rejoin re-announces them.
            state["claimed_portals"] = set()
            if previous is not None:
                clear_vehicle_rider(previous, state["id"])
        broadcast_roster()
        ent = realm_entry(r)
        if isinstance(r, dict) and r.get("kind") == "dimension":
            register_book_dimension(r.get("key"))
        reset_notice_window(state)
        if not state.get("greeted"):
            # One greeting decision per session; the account window spans
            # reconnects (a reconnect builds a new session).
            state["greeted"] = True
            now = time.time()
            last = GREETED_AT.get(state.get("id"))
            if last is None or now - last >= GREETING_REPEAT:
                GREETED_AT[state.get("id")] = now
                for packet in greeting_packets(state):
                    deliver_notice(state, packet)
        home_size = {"home_size": HOME_SIZE} if HOME_SIZE else {}
        if is_hub_dimension(r):
            # The hidden Hub dimension: same world record as the Hall alias,
            # but the dimension wire shape. /hub is read-only, /edit is the
            # admin-editable view.
            terrain = ent["terrain"] if ent["terrain"] is not None else DEFAULT_TERRAIN
            send(c, {"type": "joined", "realm": r, "seed": HUB_SEED,
                     "terrain": wire_terrain(terrain, state),
                     "revision": ent["revision"],
                     "editable": bool(state.get("hub_editable")), **home_size})
            # No `teleported` after the join: the 2103 client closes the
            # connection on an unsolicited bare-target teleport (the real Hall
            # documented the same). Landing is client-side (the /hub snap) or
            # would need the official handshake, which the captures do not
            # prove.
        elif r.get("kind") == "hall":
            real = is_real_hall(r)
            send(c, {"type": "joined", "realm": r, "seed": None,
                     "revision": ent["revision"],
                     "editable": (not real) and bool(state.get("hub_editable")),
                     **home_size})
        else:
            send(c, {"type": "joined", "realm": r, "seed": ent["seed"],
                     "terrain": wire_terrain(ent["terrain"], state), "revision": ent["revision"],
                     "editable": not is_hub_dimension(r), **home_size})
        if r.get("kind") == "hall" or is_hub_dimension(r):
            # The 1602 client does not send get_signs in the Hall, so push the
            # current sign snapshot proactively (Home/Dimension still request it).
            key = realm_key(r)
            data = load_sign_data(key)
            entries = sorted(data["entries"].values(),
                             key=lambda e: tuple(e["position"]))
            send(c, {"type": "signs", "realm": r,
                     "revision": data["revision"],
                     "entries": entries, "next": None})
        # Placed portals are restored right after the join, like the official
        # server does, so a portal outlives the client save that placed it.
        # Only on an actual realm entry: the client sends a redundant `join`
        # right after walking through a portal, and the official server does
        # not replay twice for one entry.
        if force or previous != r:
            send_portal_snapshot(c, r, state["id"])
        send(c, {"type": "operator", "op": is_admin(state)})
        send_supporter_frames(c, state, grants=True)
        # Joining an ordinary world must not enforce a game mode; a Creative
        # Home switches to creative on entry and restores the previous mode on
        # leave (the client keeps its own mode otherwise).
        if now_creative and not was_creative:
            if not state.get("mode_before_creative"):
                state["mode_before_creative"] = (state.get("mode")
                                                 or load_player(state["id"]).get("mode", "survival"))
                player = load_player(state["id"])
                player["mode_before_creative"] = state["mode_before_creative"]
                save_player(state["id"], player)
            set_player_mode(c, state, "creative")
        elif not now_creative and state.get("mode_before_creative"):
            set_player_mode(c, state, state.pop("mode_before_creative"))
            player = load_player(state["id"])
            player.pop("mode_before_creative", None)
            save_player(state["id"], player)
        maybe_send_day_clock(c, state, force=True)
        send_outfit_snapshot(c, state)
        relay_outfit(state)
        refresh_friend_presence(state["id"])
        if previous != r:
            refresh_sim(previous)
        refresh_sim(r)
        log(f"join {realm_key(r)} for {state.get('name')} in {(time.perf_counter() - started) * 1000:.1f} ms")

backfill_graves_from_progress()
load_book_dimensions()
open(LOG, "w").close()
init_hub_portals()
if HUB_PORTALS_ENABLED:
    threading.Thread(target=hub_portal_loop, daemon=True).start()
if HUB_POTLINGS_ENABLED:
    threading.Thread(target=hub_potling_loop, daemon=True).start()
if SYNC_SIM:
    threading.Thread(target=hub_clock_loop, daemon=True).start()
threading.Thread(target=pose_relay_loop, daemon=True).start()
if HUB_SNOWMAN_SEED:
    try:
        HUB_SNOWMAN["seed"] = int(HUB_SNOWMAN_SEED, 0) & hub_snowman_mod.MASK64
    except ValueError:
        log(f"ignoring bad PEBBLE_HUB_SNOWMAN_SEED {HUB_SNOWMAN_SEED!r}")
if HUB_SNOWMAN_ENABLED:
    log(f"hub snowman loop started (seed {HUB_SNOWMAN['seed']:#018x})")
    threading.Thread(target=hub_snowman_loop, daemon=True).start()
DISCORD_WEBHOOK = discord_webhook.load(os.path.join(STATE, "discord-webhook.json"), log)
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", PORT)); srv.listen(8)
if os.environ.get("PEBBLE_ADMIN_API_PORT"):
    with open(os.environ["PEBBLE_ADMIN_API_TOKEN_FILE"], encoding="utf-8") as f:
        token = f.read().strip()
    admin_api.start(int(os.environ["PEBBLE_ADMIN_API_PORT"]), token,
                    admin_status, admin_message, admin_online, admin_hub_peek,
                    admin_admin)
log("listening")
while True:
    try:
        c, a = srv.accept()
    except KeyboardInterrupt:
        break
    threading.Thread(target=handle, args=(c, a), daemon=True).start()

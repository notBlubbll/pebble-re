"""Pebble Proxy: MITM recorder for Pebble, plain TCP in, TLS to the real server, every frame logged.

Usage:  python _re/proxy.py
Then:   $env:PEBBLE_SERVER = "127.0.0.1:28443"; Pebble.exe
Frames land in _re/captures/session-<timestamp>.log, one line per frame, full body.
Set PEBBLE_PROXY_TRANSPARENT=1 to record without modifying traffic.
Set PEBBLE_PROXY_OPERATOR=0 to disable operator injection only.
Set PEBBLE_PROXY_SUPPORTER=1 to give the local client a gold name/cape view.
Set PEBBLE_PROXY_PORT to choose a different loopback listener port.
Plain chat ".c" toggles the local view between creative and survival; it is
never forwarded, because the stock client eats every unknown slash command.
Cheat chat: ".give <item> [count]" (alias ".g") asks the server for a
creative_stack, ".d" drops the item three blocks ahead, ".s <mob|id>" is
spawned client-side by the summon hook (item entities like ".s item <item>"
fall back to the proxy),
".ct [item[:data] [count]
[interval]]" spawns 1 synthetic ground item every 100 ms (or the given
count/interval) while filtering their server echoes from this client, and
".dupe [count]" repeats the item in your selected save slot. Items accept
"<id>[:<data>]" (for example "212:34" for Mintfrost) or a known item name. All
are consumed locally; server acceptance is not guaranteed. Replies are
attributed to a fake player named CHEATS.
PEBBLE_PROXY_DROP_REPLY picks the local acknowledgement: styled (system chat),
error (red notice), self (echo as your own line) or all of them (default, for
comparing which one the client renders best).
PEBBLE_PROXY_DROP_PLAIN=1 also accepts the bare "g <id>" / "d <id>" / "drop <id>"
forms, because the stock client consumes every unknown slash command locally.
PEBBLE_PROXY_SPLIT_SPECTATOR=1 opts into requesting real server spectator mode.
The optional return mode is survival or creative; otherwise the proxy requires
an observed server mode. The optional private upstream must be loopback.
"""
import socket, ssl, struct, threading, datetime, os, base64, json, sys, time, math, zlib, gzip, random

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mods.mitm.commands.v import SpectatorToggle, private_endpoint, TRIGGER_NONCE

CAP = os.environ.get("PEBBLE_PROXY_CAPTURE_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "captures")
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
LOG = os.path.join(CAP, f"session-{STAMP}.log")
RAW = os.path.join(CAP, f"session-{STAMP}.jsonl")

LISTEN = ("127.0.0.1", int(os.environ.get("PEBBLE_PROXY_PORT", "28443")))
UPSTREAM = ("pebbleworlds.com", 28443)
lock = threading.Lock()
# A fresh session starts in survival (the stock client's default), so the
# first `.c` enters creative and the second toggles back to survival.
FORCED_MODE = "survival"
TRANSPARENT = os.environ.get("PEBBLE_PROXY_TRANSPARENT") == "1"
INJECT_OPERATOR = os.environ.get("PEBBLE_PROXY_OPERATOR", "1") != "0"
INJECT_SUPPORTER = os.environ.get("PEBBLE_PROXY_SUPPORTER") == "1"
DAY_LOCK_INTERVAL = 120.0
# Synthetic `lookup_dimensions` request ids start above the range the client
# uses for its own lookup requests, so responses cannot be confused.
DIMENSION_LOOKUP_REQUEST_BASE = 1_000_000
SPLIT_SPECTATOR = os.environ.get("PEBBLE_PROXY_SPLIT_SPECTATOR") == "1"
# Join/leave notice shape: "styled" (the '>>' line), "supporter" (experiment) or
# "off" (forward the server's join_leave untouched).
JOIN_NOTICE = os.environ.get("PEBBLE_PROXY_JOIN_NOTICE", "error").strip().lower()
NOTICE_DELAY = float(os.environ.get("PEBBLE_PROXY_NOTICE_DELAY", "30"))
VANISH_RETURN_MODE = os.environ.get("PEBBLE_PROXY_VANISH_RETURN_MODE", "")
PRIVATE_UPSTREAM = os.environ.get("PEBBLE_PROXY_PRIVATE_UPSTREAM", "")
DROP_UPSTREAM = os.environ.get("PEBBLE_PROXY_DROP_UPSTREAM", "1") != "0"
# Owner warning: poll the public website online list and warn locally when the
# configured account name (default "pebble") appears in it.
OWNER_WARNING_ENABLED = os.environ.get("PEBBLE_PROXY_OWNER_WARNING", "1") != "0"
OWNER_WARNING_URL = os.environ.get(
    "PEBBLE_PROXY_OWNER_WARNING_URL", "https://pebbleworlds.com/api/online")
OWNER_WARNING_INTERVAL = float(
    os.environ.get("PEBBLE_PROXY_OWNER_WARNING_INTERVAL", "300"))
OWNER_WARNING_TIMEOUT = float(
    os.environ.get("PEBBLE_PROXY_OWNER_WARNING_TIMEOUT", "10"))
OWNER_WARNING_NAME = os.environ.get("PEBBLE_PROXY_OWNER_NAME", "pebble")

# "/give <item> [count]" (alias "/g") and "/drop <item> [count]" are
# proxy-local commands.
DROP_MAX_ITEM = 65535
DROP_MAX_COUNT = 64
# Names come from the reverse-engineered catalogue in docs/src/items/ITEMS.md; the
# generated table lives in _re/item_names.py. Ids the doc does not cover fall
# back to "item <id>" (the catalogue below 256 is built at runtime).
try:
    from item_names import ALL as DROP_NAMES
except ImportError:  # pragma: no cover - only if the generated table is missing
    DROP_NAMES = {1: "Stone"}
try:
    from _re.item_max_stack import MAX_STACK as ITEM_MAX_STACK
except ImportError:  # script run directly from _re/
    try:
        from item_max_stack import MAX_STACK as ITEM_MAX_STACK
    except ImportError:  # pragma: no cover
        ITEM_MAX_STACK = {}
try:
    from _re.block_names import lookup as lookup_block_name
except ImportError:  # script run directly from _re/
    try:
        from block_names import lookup as lookup_block_name
    except ImportError:  # pragma: no cover
        lookup_block_name = None
try:
    from _re.hub_template import HubTemplate, TemplateError
except ImportError:  # script run directly from _re/
    try:
        from hub_template import HubTemplate, TemplateError
    except ImportError:  # pragma: no cover
        HubTemplate = TemplateError = None
DROP_AHEAD = 3.0
# The cheat replies carry the "pebble" style on the message itself; the sender
# uses the system id, so the client draws no head.
CHEATS_STYLE = "pebble"
CHEATS_ID = "c" * 32
# Text prefix for the local acknowledgements. Defaults to "<username> cheats: ",
# which needs the player name from welcome; falls back to "CHEATS: ".
REPLY_PREFIX = os.environ.get("PEBBLE_PROXY_DROP_PREFIX", "")
# The server refuses stack grants outside the live creative inventory table
# (docs/mods/COMMANDS.md: the 26 ids the 1207 client allows at 0x141f2f214).
LIVE_CREATIVE_IDS = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 10, 35, 36, 41, 42, 45,
                               50, 55, 56, 57, 89, 91, 96, 105, 106, 107, 108, 206})
# A slash command never leaves the stock client, so a bare "g 1" is the only
# way to reach the proxy from an unpatched session. Off by default.
DROP_PLAIN = os.environ.get("PEBBLE_PROXY_DROP_PLAIN") == "1"
# Prepending a page to the hall snapshot resets the client connection, so
# the all-blocks area is delivered as blocks_changed instead (default).
HALL_SNAPSHOT = os.environ.get("PEBBLE_PROXY_HALL_SNAPSHOT") == "1"
# The synthetic blocks_changed burst is also opt-in until its timing is
# verified: it fired on the first pose after a hall join, which can be
# before the world finished loading (and could leak into a home join).
HALL_TEST = os.environ.get("PEBBLE_PROXY_HALL_TEST") == "1"
# Local editable Hall override template (see _re/hub_template.py and
# _re/minecraft_import.py). Empty disables the feature (used by unit tests).
HUB_TEMPLATE_FILE = os.environ.get("PEBBLE_PROXY_HUB_TEMPLATE") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "hub_template.json")
HUB_TEMPLATE_LOCK = threading.Lock()
# When the official server kicks or drops the connection while we are in a
# world, swallow the kick and keep serving the client from cache: answer pings
# and saves locally and replay the last keepalive frames so it stays in-game.
GHOST_KEEPALIVE = os.environ.get("PEBBLE_PROXY_GHOST", "1") != "0"
GHOST_INTERVAL = float(os.environ.get("PEBBLE_PROXY_GHOST_INTERVAL", "0.25"))
RECONNECT_INTERVAL = float(os.environ.get("PEBBLE_PROXY_RECONNECT", "10"))
# Full local saves waiting to be injected into the next login `progress` batch
# (used by `.clone` / `.setslot`, which reconnect the local client so it applies
# the save).
PENDING_CLONE_SAVES = {}
_drop_counter = [0]


GIVE_HEADS = (".give", "/give", ".g", "/g", "give", "g")  # /give main, /g alias
DROP_HEADS = (".d", ".drop", "/d", "/drop", "d", "drop")  # drop_ground_item: into the world
SUMMON_HEADS = (".s", "/s", ".summon", "/summon")  # /summon item mirror, server-side
# `.ct`: spawn N synthetic ground items every interval, kept server-side but
# hidden from this client by filtering their ground_news/ground_dropped frames.
CT_COUNT = int(os.environ.get("PEBBLE_PROXY_CT_COUNT", "1"))
CT_INTERVAL = float(os.environ.get("PEBBLE_PROXY_CT_INTERVAL", "0.1"))
CT_IDS_FILE = os.path.join(CAP, "ct_ids.txt")
try:
    with open(CT_IDS_FILE, encoding="ascii") as _ct_file:
        CT_IDS = {int(line.strip()) for line in _ct_file if line.strip().isdigit()}
except OSError:
    CT_IDS = set()
PAINTINGS_FILE = os.environ.get("PEBBLE_PROXY_PAINTINGS") or os.path.join(CAP, "paintings.jsonl")
IGNORED_FILE = os.environ.get("PEBBLE_PROXY_IGNORED") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mods", "ignored-users.json")
PAINTINGS_SEEN = set()
try:
    with open(PAINTINGS_FILE, encoding="utf-8") as _paint_file:
        for _paint_line in _paint_file:
            try:
                _entry = json.loads(_paint_line)
                _painting = _entry.get("painting") if isinstance(_entry, dict) else None
                _pid = _painting.get("id") if isinstance(_painting, dict) else None
                if (isinstance(_pid, list) and len(_pid) == 16
                        and all(type(v) is int and 0 <= v <= 255 for v in _pid)):
                    PAINTINGS_SEEN.add(bytes(_pid).hex())
            except (ValueError, TypeError):
                pass
except OSError:
    pass


def record_painting(painting):
    """Persist a painting_shared record once, keyed by its 16-byte id."""
    if not PAINTINGS_FILE or not isinstance(painting, dict):
        return False
    pid = painting.get("id")
    if not (isinstance(pid, list) and len(pid) == 16
            and all(type(v) is int and 0 <= v <= 255 for v in pid)):
        return False
    key = bytes(pid).hex()
    if key in PAINTINGS_SEEN:
        return False
    PAINTINGS_SEEN.add(key)
    entry = {"recorded": time.strftime("%Y-%m-%dT%H:%M:%S"), "painting": painting}
    try:
        with open(PAINTINGS_FILE, "a", encoding="utf-8") as out:
            out.write(json.dumps(entry, separators=(",", ":")) + "\n")
    except OSError:
        PAINTINGS_SEEN.discard(key)
        return False
    return True


def test_area_cells(spawn, yaw):
    """One block per id (1..328) laid 20 units behind the spawn.

    Records are the ordinary 7-byte cells (x:u16, z:u16, y:u8, state:u16) the
    client already parses; state = block_id << 6 keeps data 0.
    """
    if not (isinstance(spawn, (list, tuple)) and len(spawn) == 3):
        return b""
    base_x = int(round(float(spawn[0]) + math.sin(yaw) * 20.0))
    base_z = int(round(float(spawn[2]) + math.cos(yaw) * 20.0))
    base_y = int(math.floor(float(spawn[1]))) - 1
    if not (0 <= base_y <= 255):
        return b""
    out = bytearray()
    for index, block_id in enumerate(range(1, 329)):
        x = base_x + index % 32
        z = base_z + index // 32
        if not (0 <= x <= 65535 and 0 <= z <= 65535):
            continue
        out += struct.pack("<HHBH", x, z, base_y, (block_id << 6) & 0xFFFF)
    return bytes(out)


def test_area_edits(spawn, yaw):
    """blocks_changed edits for one block per id (1..328), 20 behind the spawn."""
    if not (isinstance(spawn, (list, tuple)) and len(spawn) == 3):
        return []
    base_x = int(round(float(spawn[0]) + math.sin(yaw) * 20.0))
    base_z = int(round(float(spawn[2]) + math.cos(yaw) * 20.0))
    base_y = int(math.floor(float(spawn[1]))) - 1
    if not (0 <= base_y <= 255):
        return []
    edits = []
    for index, block_id in enumerate(range(1, 329)):
        x = base_x + index % 32
        z = base_z + index // 32
        if 0 <= x <= 65535 and 0 <= z <= 65535:
            edits.append({"position": [x, base_y, z],
                          "state": (block_id << 6) & 0xFFFF})
    return edits


def item_max_stack(item_id):
    """Max stack size the 1207 client uses for an item id (default 64)."""
    if type(item_id) is not int:
        return 64
    return int(ITEM_MAX_STACK.get(item_id, 64))


def parse_tp_command(text, origin):
    """Return (x, y, z) for `.tp`, with `~`/`~n` relative to the last pose."""
    if not isinstance(text, str):
        return None
    parts = text.strip().split()
    if len(parts) != 4 or parts[0].lower() not in (".tp", "/tp"):
        return None
    out = []
    for index, token in enumerate(parts[1:]):
        base = float(origin[index]) if isinstance(origin, (list, tuple)) and len(origin) == 3 else 0.0
        if token.startswith("~"):
            try:
                out.append(base + (float(token[1:]) if len(token) > 1 else 0.0))
            except ValueError:
                return None
        else:
            try:
                out.append(float(token))
            except ValueError:
                return None
    return tuple(out)


def parse_tpa_command(text):
    """Parse `.tpa <player>`, `.tpaccept [player]`, `.tpdeny [player]`."""
    if not isinstance(text, str):
        return None
    stripped = text.strip()
    if not stripped:
        return None
    parts = stripped.split(None, 1)
    head = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""
    if len(arg) >= 2 and arg[0] == arg[-1] and arg[0] in "\"'":
        arg = arg[1:-1].strip()
    if head in (".tpa", "/tpa"):
        return ("tpa", arg or None)
    if head in (".tpaccept", "/tpaccept"):
        return ("tpaccept", arg or None)
    if head in (".tpdeny", "/tpdeny"):
        return ("tpdeny", arg or None)
    return None


def resolve_player_query(session, query):
    """Resolve a player name, id, or unique prefix from the session cache."""
    if not isinstance(query, str) or not query:
        return None
    known = session.get("players_by_name") or {}
    key_cf = query.casefold()
    target = known.get(key_cf)
    if not isinstance(target, dict) or not isinstance(target.get("id"), str):
        matches = {entry["id"]: entry for key, entry in known.items()
                   if key.startswith(key_cf) and isinstance(entry, dict)
                   and isinstance(entry.get("id"), str)}
        target = next(iter(matches.values())) if len(matches) == 1 else None
    return target if isinstance(target, dict) and isinstance(target.get("id"), str) else None


def format_clock_value(value):
    """Format a clock number without a trailing .0."""
    if isinstance(value, (int, float)) and float(value).is_integer():
        return str(int(value))
    return f"{float(value):.3f}".rstrip("0").rstrip(".")


def parse_time_command(text):
    """Parse `.time` / `.day` / `.night` commands."""
    if not isinstance(text, str):
        return None
    parts = text.strip().split()
    if not parts:
        return None
    head = parts[0].lower()
    if head in (".day-on", "/day-on"):
        return ("day_on", 1000.0) if len(parts) == 1 else None
    if head in (".day-off", "/day-off"):
        return ("day_off", None) if len(parts) == 1 else None
    if head in (".day", "/day"):
        return ("day", 1000.0) if len(parts) == 1 else None
    if head in (".night", "/night"):
        return ("night", 13000.0) if len(parts) == 1 else None
    if head not in (".time", "/time"):
        return None
    if len(parts) == 1:
        return ("query", None)
    sub = parts[1].lower()
    if sub == "query" and len(parts) == 2:
        return ("query", None)
    usage_set = "Usage: /time set <day|noon|night|midnight|number>"
    if sub == "set":
        if len(parts) != 3:
            return ("error", usage_set)
        names = {
            "day": 1000.0, "morning": 1000.0,
            "noon": 6000.0,
            "sunset": 12000.0, "evening": 12000.0,
            "night": 13000.0,
            "midnight": 18000.0,
            "dawn": 23000.0, "sunrise": 23000.0,
        }
        token = parts[2].lower()
        if token in names:
            return ("set", names[token])
        try:
            value = float(token)
        except ValueError:
            return ("error", usage_set)
        if not math.isfinite(value):
            return ("error", usage_set)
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
    return ("error", usage_set)


def update_clock_sample(session, clock):
    """Record the latest clock time/ticks and estimate the realm's ticks->time slope."""
    if not isinstance(clock, dict):
        return
    time_value = clock.get("time")
    ticks_value = clock.get("ticks")
    if not isinstance(time_value, (int, float)):
        return
    time_value = float(time_value)
    if type(ticks_value) is int:
        prev_time = session.get("clock_sample_time")
        prev_ticks = session.get("clock_sample_ticks")
        if (isinstance(prev_time, (int, float)) and type(prev_ticks) is int):
            dt = time_value - float(prev_time)
            dk = ticks_value - prev_ticks
            if dk != 0 and abs(dt) > 1e-6:
                slope = dt / dk
                if 0.0001 < slope < 100.0:
                    session["clock_slope"] = slope
        session["clock_sample_ticks"] = ticks_value
        session["clock_ticks"] = ticks_value
    session["clock_sample_time"] = time_value
    session["clock_time"] = time_value


def clock_ticks_for_time(session, target_time):
    """Convert an absolute world time to the client's realm tick counter."""
    slope = session.get("clock_slope")
    if not isinstance(slope, (int, float)) or not (0.0001 < slope < 100.0):
        slope = 1.0 / 3.0
    base_time = session.get("clock_time")
    base_ticks = session.get("clock_ticks")
    if isinstance(base_time, (int, float)) and type(base_ticks) is int:
        ticks = base_ticks + (float(target_time) - float(base_time)) / slope
    else:
        ticks = float(target_time) / slope
    return max(0, int(round(ticks)))


def day_target_time(current_time):
    """Return the current day's daytime timestamp (same day count, 1000)."""
    day = math.floor(float(current_time) / 24000.0)
    return float(day) * 24000.0 + 1000.0


def day_lock_in_hall(session):
    """Automatic day lock is disabled in the Hall/hub realm."""
    realm = session.get("realm")
    if not isinstance(realm, dict):
        realm = session.get("clock_realm")
    return isinstance(realm, dict) and realm.get("kind") == "hall"


def select_pending_teleport(session, query=None):
    """Return (requester_id, from_entry) for a pending incoming /tpa."""
    pending = session.get("teleport_requests")
    if not isinstance(pending, dict) or not pending:
        return None, None
    if not query:
        requester_id = next(reversed(pending))
        return requester_id, pending[requester_id]
    key_cf = query.casefold()
    exact = [(pid, entry) for pid, entry in pending.items()
             if pid.casefold() == key_cf
             or (isinstance(entry, dict)
                 and isinstance(entry.get("name"), str)
                 and entry["name"].casefold() == key_cf)]
    if len(exact) == 1:
        return exact[0]
    prefix = [(pid, entry) for pid, entry in pending.items()
              if pid.casefold().startswith(key_cf)
              or (isinstance(entry, dict)
                  and isinstance(entry.get("name"), str)
                  and entry["name"].casefold().startswith(key_cf))]
    if len(prefix) == 1:
        return prefix[0]
    return None, None


# Namespaced shop grants (client parser at 0x1411ce270). Each entry maps to
# (item_id, data, extra stack fields, display-name override).
GRANT_SPECS = {
    "cape:snowfall": (297, 0, {"mat": 3}, "Snowfall Cape"),
    "cosmetic:santa_hat": (632, 0, {}, None),
    "cosmetic:reindeer_antlers": (633, 0, {}, None),
    "cosmetic:christmas_jumper": (634, 0, {}, None),
    "cosmetic:elf_boots": (635, 0, {}, None),
    "cosmetic:candy_cane_pickaxe": (636, 0, {}, None),
    "cosmetic:snow_body": (642, 0, {}, None),
    "cosmetic:snow_boots": (643, 0, {}, None),
    "cosmetic:snow_head": (641, 0, {}, None),
    "cosmetic:snowman_hat": (639, 0, {}, None),
    "cosmetic:snowman_scarf": (640, 0, {}, None),
    "cosmetic:wizard_hat": (638, 0, {}, None),
    "item:candy_cane": (215, 0, {}, None),
    "item:christmas_bed": (644, 0, {}, None),
    "item:christmas_tree": (645, 0, {}, None),
    "item:present": (229, 0, {}, None),
}


def grant_extra(token):
    """Return the extra stack fields/name override for a namespaced grant."""
    if not isinstance(token, str):
        return {}, None
    spec = GRANT_SPECS.get(token.casefold())
    if spec is None:
        return {}, None
    return dict(spec[2]), spec[3]


def parse_item_spec(token):
    """Return (item_id, data) for '<id>[:<data>]', a name, or a grant token."""
    if not isinstance(token, str) or not token:
        return None
    grant = GRANT_SPECS.get(token.casefold())
    if grant is not None:
        return grant[0], grant[1]
    item_part, sep, data_part = token.partition(":")
    if sep:
        try:
            data = int(data_part, 10)
        except ValueError:
            return None
        if not (0 <= data <= 65535):
            return None
    else:
        data = 0
    try:
        item_id = int(item_part, 10)
    except ValueError:
        key = item_part.casefold()
        matches = {iid for iid, name in DROP_NAMES.items()
                   if name.casefold() == key
                   or name.casefold().replace(" ", "_") == key}
        if len(matches) != 1:
            return None
        item_id = next(iter(matches))
    if not (1 <= item_id <= DROP_MAX_ITEM):
        return None
    return item_id, data


def load_ignored_users(path=None):
    """Read case-folded usernames from ignored-users.json (missing/bad = empty)."""
    path = IGNORED_FILE if path is None else path
    if not path:
        return set()
    try:
        with open(path, encoding="utf-8") as source:
            data = json.load(source)
    except (OSError, ValueError):
        return set()
    if isinstance(data, dict):
        data = data.get("ignored")
    if not isinstance(data, list):
        return set()
    return {name.strip().casefold() for name in data
            if isinstance(name, str) and name.strip()}


def save_ignored_users():
    """Persist the current ignored usernames to IGNORED_FILE."""
    if not IGNORED_FILE:
        return False
    try:
        with open(IGNORED_FILE, "w", encoding="utf-8") as out:
            json.dump({"ignored": sorted(IGNORED_USERS)}, out, indent=2)
            out.write("\n")
        return True
    except OSError:
        return False


IGNORED_USERS = load_ignored_users()


def parse_ignore_command(text):
    """Parse `.ignore [name|list|remove name]` / `.unignore <name>`."""
    if not isinstance(text, str):
        return None
    parts = text.strip().split()
    if not parts:
        return None
    head = parts[0].lower()
    if head in (".ignore", "/ignore"):
        if len(parts) == 1:
            return ("list", None)
        if len(parts) == 2:
            return ("list", None) if parts[1].lower() == "list" else ("add", parts[1])
        if len(parts) == 3 and parts[1].lower() in ("remove", "off", "del", "delete"):
            return ("remove", parts[2])
        return None
    if head in (".unignore", "/unignore"):
        return ("remove", parts[1]) if len(parts) == 2 else None
    return None


def is_ignored_chat(message):
    """True when a server chat frame is from an ignored username/id."""
    if not isinstance(message, dict) or message.get("type") not in (
            "styled_chat", "supporter_chat"):
        return False
    sender = message.get("from")
    if not isinstance(sender, dict):
        return False
    for field in ("name", "id"):
        value = sender.get(field)
        if isinstance(value, str) and value.casefold() in IGNORED_USERS:
            return True
    return False


def local_server_command(text):
    """Head of a dot command handled by our local emulator, or None.

    Mirrors the command names in `_re/server.py:dot_command` (and the time
    helpers): these only make sense against our own server, so the proxy
    answers them locally instead of letting them reach an official server.
    """
    if not isinstance(text, str):
        return None
    stripped = text.strip()
    if not stripped.startswith("."):
        return None
    head = stripped.split(None, 1)[0].lower()
    local = (
        ".pos1", ".pos2", ".set", ".replace", ".undo", ".lock", ".flat",
        ".up", ".down", ".setspawn", ".spawnpoint", ".visit", ".realms",
        ".hall", ".killall", ".heads", ".head", ".tests", ".test",
        ".global", ".world", ".friends",
    )
    return head if head in local else None


def decode_save_pages(pages, total):
    """Decode one complete save_progress batch into its JSON object."""
    if not pages or not total:
        return None
    try:
        blob = b"".join(base64.b64decode(pages[i], validate=True) for i in range(total))
        save = json.loads(gzip.decompress(blob))
    except (KeyError, ValueError, OSError, EOFError, zlib.error, json.JSONDecodeError):
        return None
    return save if isinstance(save, dict) else None


def canonical_slot(slot):
    """Map a slot name or 1-based numeric alias to its canonical name."""
    aliases = {
        "1": "head", "head": "head", "helmet": "head",
        "2": "chest", "chest": "chest", "body": "chest", "chestplate": "chest",
        "3": "legs", "legs": "legs", "leggings": "legs",
        "4": "feet", "feet": "feet", "boots": "feet",
        "5": "hand", "hand": "hand", "held": "hand",
        "6": "ring", "ring": "ring",
        "7": "shield", "shield": "shield",
        "8": "cape", "cape": "cape",
        "9": "lantern", "lantern": "lantern",
        "10": "backpack", "backpack": "backpack",
        "11": "quiver", "quiver": "quiver",
        "12": "cart", "cart": "cart",
        "13": "pouch", "pouch": "pouch",
    }
    return aliases.get(str(slot).strip().casefold())


def set_inventory_slot(inventory, slot, item_id=0, data=0, clear=False):
    """Set one equipment slot in a saved Inventory to a single stack.

    Supported slots: head/helmet (1), chest/body/chestplate (2), legs/leggings
    (3), feet/boots (4), hand/held (5, the selected main slot), and the
    single-item fields ring (6), shield (7), cape (8), lantern (9), backpack
    (10), quiver (11), cart (12), pouch (13). Returns the canonical slot name,
    or None for an unknown slot or a missing selected main slot.
    """
    if not isinstance(inventory, dict):
        return None
    key = canonical_slot(slot)
    if key is None:
        return None
    if clear:
        stack = {"id": 0, "n": 0, "data": 0}
    else:
        stack = {"id": int(item_id), "n": 1, "data": int(data)}
    armor_index = {"head": 0, "chest": 1, "legs": 2, "feet": 3}
    if key in armor_index:
        armor = inventory.get("armor")
        if not isinstance(armor, list):
            armor = []
        armor = list(armor)
        while len(armor) < 4:
            armor.append({"id": 0, "n": 0, "data": 0})
        armor[armor_index[key]] = stack
        inventory["armor"] = armor
        return key
    if key == "hand":
        main = inventory.get("main")
        selected = inventory.get("sel")
        if (not isinstance(main, list) or not isinstance(selected, int)
                or not 0 <= selected < len(main)):
            return None
        main[selected] = stack
        return key
    inventory[key] = stack
    return key


def armor_from_outfit(outfit):
    """Copy the four outfit armor entries into saved-stack records."""
    if not isinstance(outfit, dict):
        return None
    armor = outfit.get("armor")
    if not isinstance(armor, list):
        armor = []
    slots = []
    for index in range(4):
        source = armor[index] if index < len(armor) and isinstance(armor[index], dict) else {}
        item_id = source.get("id")
        if type(item_id) is not int or item_id <= 0:
            slots.append({"id": 0, "n": 0, "data": 0})
            continue
        stack = {"id": item_id, "n": 1, "data": source.get("data", 0)}
        for key, value in source.items():
            if key not in ("id", "n"):
                stack[key] = value
        slots.append(stack)
    return slots


def encode_progress_frames(save, chunk_size=7500):
    """Turn a save JSON object into gzipped/base64 progress page frames."""
    blob = gzip.compress(json.dumps(save, separators=(",", ":")).encode("utf-8"))
    chunks = [blob[i:i + chunk_size] for i in range(0, len(blob), chunk_size)] or [b""]
    frames = []
    for index, chunk in enumerate(chunks):
        msg = {"type": "progress", "index": index, "total": len(chunks),
               "data": base64.b64encode(chunk).decode("ascii")}
        frames.append(json.dumps(msg, separators=(",", ":")).encode())
    return frames


def parse_cheat_command(text):
    """Return (action, item_id, count, data, extra) for .give/.g and .d commands."""
    if not isinstance(text, str):
        return None
    parts = text.strip().split()
    if len(parts) not in (2, 3):
        return None
    head = parts[0].lower()
    if head in GIVE_HEADS:
        action = "give"
    elif head in DROP_HEADS:
        action = "drop"
    else:
        return None
    # Bare g/d/drop are ordinary chat words; only dot and slash forms are safe
    # to swallow unconditionally.
    if not head.startswith((".", "/")) and not DROP_PLAIN:
        return None
    spec = parse_item_spec(parts[1])
    if spec is None:
        return None
    try:
        count = int(parts[2]) if len(parts) == 3 else 1
    except ValueError:
        return None
    item, data = spec
    if not (1 <= count <= DROP_MAX_COUNT):
        return None
    extra, _label = grant_extra(parts[1])
    return action, item, count, data, extra


def parse_summon_command(text, origin):
    """Return (item_id, count, data, spot) for `.s` mirroring /summon item.

    Syntax follows the client: `<item> [count] [x y z]`, with an optional
    `item` keyword so `.s item 212:34 3` works too. Coordinates are block
    coordinates and are centered like the client's handler (x+0.5, y+0.1,
    z+0.5); `~` is relative to `origin`. Without coordinates spot is None and
    the caller places the drop in front of the player.
    """
    if not isinstance(text, str):
        return None
    parts = text.strip().split()
    if not parts or parts[0].lower() not in SUMMON_HEADS:
        return None
    rest = parts[1:]
    if rest and rest[0].lower() == "item":
        rest = rest[1:]
    if not rest:
        return None
    spec = parse_item_spec(rest[0])
    if spec is None:
        return None
    item_id, data = spec
    count = 1
    index = 1
    if index < len(rest):
        try:
            count = int(rest[index], 10)
            index += 1
        except ValueError:
            pass
    count = max(1, min(count, 4096))
    spot = None
    if index < len(rest):
        if len(rest) - index != 3:
            return None
        coords = []
        for axis, token in enumerate(rest[index:]):
            base = (float(origin[axis])
                    if isinstance(origin, (list, tuple)) and len(origin) == 3 else 0.0)
            if token.startswith("~"):
                try:
                    coords.append(base + (float(token[1:]) if len(token) > 1 else 0.0))
                except ValueError:
                    return None
            else:
                try:
                    coords.append(float(token))
                except ValueError:
                    return None
        spot = (coords[0] + 0.5, coords[1] + 0.1, coords[2] + 0.5)
    return item_id, count, data, spot


def parse_block_spot(tokens, origin):
    """Parse block-coordinate tokens into a centered spawn point (x+0.5, y+0.1, z+0.5)."""
    if not isinstance(tokens, (list, tuple)) or len(tokens) != 3:
        return None
    coords = []
    for axis, token in enumerate(tokens):
        base = (float(origin[axis])
                if isinstance(origin, (list, tuple)) and len(origin) == 3 else 0.0)
        try:
            if token.startswith("~"):
                coords.append(base + (float(token[1:]) if len(token) > 1 else 0.0))
            else:
                coords.append(float(token))
        except ValueError:
            return None
    return (coords[0] + 0.5, coords[1] + 0.1, coords[2] + 0.5)


def parse_ct_command(text, origin=None):
    """Parse `.ct` / `/ct` (toggle, off, or `<item>[:data] [count] [interval] [x y z]`)."""
    if not isinstance(text, str):
        return None
    parts = text.strip().split()
    if not parts or parts[0].lower() not in (".ct", "/ct"):
        return None
    if len(parts) == 1:
        return ("toggle",)
    word = parts[1].lower()
    if word in ("off", "stop"):
        return ("off",)
    if word == "on":
        return ("toggle",)
    spec = parse_item_spec(parts[1])
    if spec is None:
        return None
    item_id, data = spec
    rest = parts[2:]
    if rest and rest[0].lower() == "at":
        rest = rest[1:]
    count = CT_COUNT
    interval = CT_INTERVAL
    spot = None
    if len(rest) in (3, 4, 5):
        # Trailing three tokens are coordinates; 0-2 leading tokens are count/interval.
        coord_tokens = rest[-3:]
        prefix = rest[:-3]
        spot = parse_block_spot(coord_tokens, origin)
        if spot is None:
            return None
        if len(prefix) == 1:
            try:
                count = int(prefix[0], 10)
            except ValueError:
                try:
                    interval = float(prefix[0])
                except ValueError:
                    return None
        elif len(prefix) == 2:
            try:
                count = int(prefix[0], 10)
                interval = float(prefix[1])
            except ValueError:
                return None
    elif len(rest) in (1, 2):
        try:
            count = int(rest[0], 10)
            if len(rest) == 2:
                interval = float(rest[1])
        except ValueError:
            return None
    elif rest:
        return None
    if not (1 <= count <= 1024) or not (0.05 <= interval <= 3600):
        return None
    return ("start", item_id, count, data, interval, spot)


def make_stack(item_id, count, data=0, extra=None):
    """Build a SavedStack-like dict, keeping nonzero data and extra metadata."""
    stack = {"id": item_id, "n": count}
    if data:
        stack["data"] = data
    if isinstance(extra, dict):
        for key, value in extra.items():
            if key not in ("id", "n") and value is not None:
                stack[key] = value
    return stack


def item_label(item_id, data=0, extra=None):
    """Display name for an item/block id (+ optional data) from our tables."""
    if item_id == 297 and isinstance(extra, dict) and extra.get("mat") == 3:
        return "Snowfall Cape"
    name = DROP_NAMES.get(item_id)
    if name is not None:
        return name
    if lookup_block_name is not None:
        name = lookup_block_name(item_id, data)
        if name:
            return name
        if data:
            base = lookup_block_name(item_id, 0)
            if base:
                return f"{base}:{data}"
    return f"item {item_id}"


def realm_info_text(realm, player=None, dimensions=None, known=None):
    """Human-readable description of the realm the local player is in."""
    if not isinstance(realm, dict):
        return "Realm: unknown"
    kind = realm.get("kind")
    if kind == "hall":
        return "Realm: the Hall"
    if kind == "home":
        owner = realm.get("owner")
        own_id = player.get("id") if isinstance(player, dict) else None
        if isinstance(owner, str) and own_id and owner == own_id:
            return "Realm: your home"
        name = None
        if isinstance(owner, str) and isinstance(known, dict):
            entry = known.get(owner.casefold())
            if isinstance(entry, dict) and isinstance(entry.get("name"), str):
                name = entry["name"]
        if name:
            return f"Realm: {name}'s home"
        if isinstance(owner, str) and owner:
            return f"Realm: home of {owner}"
        return "Realm: home"
    if kind == "dimension":
        key = realm.get("key")
        title = None
        if isinstance(key, str) and isinstance(dimensions, dict):
            entry = dimensions.get(key)
            if isinstance(entry, dict) and isinstance(entry.get("title"), str):
                title = entry["title"]
        if title and isinstance(key, str) and key:
            return f"Realm: {title} ({key})"
        if isinstance(key, str) and key:
            return f"Realm: dimension {key}"
        return "Realm: dimension"
    if isinstance(kind, str) and kind:
        return f"Realm: {kind}"
    return "Realm: unknown"


def current_seed_text(session):
    """Human-readable current world seed for `/seed`."""
    if not isinstance(session, dict):
        return "Seed: unknown (not in a world)."
    realm = session.get("realm")
    if not isinstance(realm, dict):
        return "Seed: unknown (not in a world)."
    kind = realm.get("kind")
    if kind == "hall":
        return "Seed: none (the Hall has no seed)."
    seed = session.get("world_seed")
    terrain = session.get("world_terrain")
    if kind == "home":
        if seed is None:
            seed = session.get("home_seed")
        if terrain is None:
            terrain = session.get("home_terrain")
    elif kind == "dimension":
        key = realm.get("key")
        info = None
        if isinstance(key, str):
            info = (session.get("dimension_seeds") or {}).get(key)
        if isinstance(info, dict):
            if seed is None:
                seed = info.get("seed")
            if terrain is None:
                terrain = info.get("terrain")
    if seed is None:
        return "Seed: unknown (no seed received yet)."
    return f"Seed: {seed}"


def resolve_realm_query(session, query):
    """Resolve a .go/.goto/.realm argument to (realm, label, kind).

    Shared by /go, /goto, /realm and /dimension: accepts hall/home, a cached
    dimension key or title/unique prefix, or a known player's current realm.
    """
    if not isinstance(query, str) or not query:
        return None, None, None
    key_cf = query.casefold()
    own_id = (session.get("player") or {}).get("id")
    if key_cf in ("hall", "the hall", "hallway"):
        return {"kind": "hall"}, "Hall", "hall"
    if key_cf in ("home", "my home") and own_id:
        return {"kind": "home", "owner": own_id}, "Home", "home"
    dims = session.get("dimensions") or {}
    match = None
    if query in dims:
        match = dims[query]
    else:
        exact = [d for d in dims.values()
                 if isinstance(d, dict)
                 and (d.get("key", "").casefold() == key_cf
                      or (d.get("title") or "").casefold() == key_cf)]
        if len(exact) == 1:
            match = exact[0]
        else:
            prefix = {d["key"]: d for d in dims.values()
                      if isinstance(d, dict) and d.get("key")
                      and ((d.get("key", "").casefold().startswith(key_cf))
                           or (d.get("title") or "").casefold().startswith(key_cf))}
            if len(prefix) == 1:
                match = next(iter(prefix.values()))
    if match is not None:
        return ({"kind": "dimension", "key": match["key"]},
                match.get("title") or match["key"], "dimension")
    known = session.get("players_by_name") or {}
    target = known.get(key_cf)
    if target is None:
        matches = {e["id"]: e for k, e in known.items()
                   if k.startswith(key_cf)
                   and isinstance(e, dict) and e.get("name")}
        target = next(iter(matches.values())) if len(matches) == 1 else None
    if target is not None and isinstance(target.get("realm"), dict):
        return target["realm"], target.get("name") or query, "player"
    return None, None, None


def join_leave_text(message, own_id=None):
    """Mirror the 1207 client's native join_leave wording with colored [+]/[-]."""
    name = message.get("name")
    if not isinstance(name, str) or not name:
        return None
    joined = bool(message.get("joined"))
    sign = "+" if joined else "-"
    sign_color = "a" if joined else "c"
    prefix = f"\u00a78[\u00a7{sign_color}{sign}\u00a78] \u00a7f{name} \u00a77"
    if joined and message.get("first"):
        return prefix + "joined for the first time!"
    verb = "joined" if joined else "left"
    realm = message.get("realm")
    if not isinstance(realm, dict):
        return prefix + f"{verb} the server"
    kind = realm.get("kind")
    if kind == "hall":
        where = "the Hall"
    elif kind == "home" and own_id and realm.get("owner") == own_id:
        where = "your world"
    else:
        where = "this world"
    return prefix + f"{verb} {where}"


def held_stack_from_save(save, preferred_id=None):
    """Return the held stack from a decoded save, preferring the live outfit id.

    save_progress only arrives periodically and its `sel` can lag a hotbar
    scroll, while the client sends an `outfit` frame with the live held id on
    every selection change. When preferred_id is known, match that id in the
    main inventory; otherwise fall back to the saved selected slot.
    """
    inventory = save.get("inventory") if isinstance(save, dict) else None
    main = inventory.get("main") if isinstance(inventory, dict) else None
    if not isinstance(main, list):
        return None
    selected = inventory.get("sel")
    if isinstance(preferred_id, int):
        if preferred_id <= 0:
            return None
        order = [i for i, slot in enumerate(main)
                 if isinstance(slot, dict) and slot.get("id") == preferred_id]
        if not order and isinstance(selected, int) and 0 <= selected < len(main):
            order = [selected]
    else:
        order = ([selected] if isinstance(selected, int) and 0 <= selected < len(main)
                 else [])
    order += [i for i in range(len(main)) if i not in order]
    for index in order:
        slot = main[index]
        if isinstance(slot, dict) and isinstance(slot.get("id"), int) and slot.get("id") > 0:
            return slot
    return None


def held_item(pages, total, preferred_id=None):
    """Return the selected inventory slot from a complete save_progress batch.

    The client publishes its whole save (gzipped JSON) on every save; the batch
    is only decoded when .dupe is used, so normal proxy traffic stays cheap.
    """
    if not pages or not total:
        return None
    try:
        blob = b"".join(base64.b64decode(pages[i], validate=True) for i in range(total))
        save = json.loads(zlib.decompress(blob, 31))
    except (KeyError, ValueError, zlib.error, json.JSONDecodeError):
        return None
    return held_stack_from_save(save, preferred_id)


def parse_hub_template_command(text):
    """Parse `/hub-template` / `.hub-template` subcommands."""
    if not isinstance(text, str):
        return None
    parts = text.strip().split(None, 1)
    if not parts or parts[0].lower() not in (
            ".hub-template", "/hub-template", ".hub_template", "/hub_template"):
        return None
    if len(parts) == 1 or not parts[1].strip():
        return ("status", "")
    sub = parts[1].strip().split(None, 1)
    action = sub[0].lower()
    arg = sub[1].strip() if len(sub) > 1 else ""
    if action in ("copy",):
        action = "snapshot"
    if action not in ("status", "on", "off", "new", "snapshot", "load",
                      "save", "reload", "clear", "path"):
        return ("unknown", action)
    if len(arg) >= 2 and arg[0] == arg[-1] and arg[0] in "\"'":
        arg = arg[1:-1].strip()
    return (action, arg)


def resolve_hub_template_path(arg):
    """Resolve a template path relative to the repository root."""
    text = os.path.expanduser(str(arg))
    if os.path.isabs(text):
        return text
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, text)


def hub_template_load(path=None):
    """Load a HubTemplate file, returning None if it does not exist."""
    if HubTemplate is None:
        raise ValueError("hub_template module is unavailable")
    target = HUB_TEMPLATE_FILE if path is None else path
    if not target:
        return None
    try:
        return HubTemplate.load_if_exists(target)
    except Exception as exc:
        raise ValueError(str(exc)) from exc


def hub_template_active(path=None):
    """Return the enabled HubTemplate, or None when absent/disabled/invalid."""
    target = HUB_TEMPLATE_FILE if path is None else path
    if not target:
        return None
    try:
        template = hub_template_load(target)
    except ValueError:
        return None
    return template if template is not None and template.enabled else None


def parse_dupe_command(text):
    """Return the repeat count for ".dupe [count]" / "/dupe [count]"."""
    if not isinstance(text, str):
        return None
    parts = text.strip().split()
    if not parts or parts[0].lower() not in (".dupe", "/dupe") or len(parts) > 2:
        return None
    try:
        count = int(parts[1]) if len(parts) == 2 else 1
    except ValueError:
        return None
    return count if 1 <= count <= DROP_MAX_COUNT else None


def next_drop_id():
    """A distinct u64 for each synthetic drop; server ids are opaque u64s."""
    _drop_counter[0] = (_drop_counter[0] + 1) & 0xFFFF
    return ((time.time_ns() & 0xFFFFFFFFFFFF0000) | _drop_counter[0]) & 0xFFFFFFFFFFFFFFFF


# styled: a server chat line (the emulator's join/leave shape)
# error:  the client's red notice line
# self:   a chat line attributed to the requesting player
# cheats: a playerless chat line whose name is CHEATS (default)
DROP_REPLY = os.environ.get("PEBBLE_PROXY_DROP_REPLY", "cheats").strip().lower()
DROP_REPLY_MODES = ("notice", "cheats", "styled", "error", "self")


def drop_replies(text, player, realm, look=None):
    """Return the acknowledgement shapes selected by PEBBLE_PROXY_DROP_REPLY."""
    name = player.get("name") if isinstance(player, dict) else None
    prefix = REPLY_PREFIX or (f"{name} cheats: " if name else "CHEATS: ")
    labelled = f"{prefix}{text}"
    modes = DROP_REPLY_MODES if DROP_REPLY == "all" else (DROP_REPLY,)
    replies = []
    for mode in modes:
        if mode == "notice":
            # The client's transient notice line, neither chat nor an error
            # (an error is treated as fatal by the client).
            replies.append({"type": "death_notice",
                            "victim": {"id": CHEATS_ID, "name": "CHEATS", "realm": realm},
                            "cause": labelled})
        elif mode == "cheats":
            # The sender display name is CHEATS with the pebble style; the text
            # is left raw so it is not doubled up with a prefix.
            replies.append({"type": "styled_chat",
                            "from": {"id": "f" * 32, "name": "CHEATS", "realm": realm},
                            "text": text, "global": False, "style": CHEATS_STYLE})
        elif mode == "styled":
            replies.append({"type": "styled_chat",
                            "from": {"id": "f" * 32, "name": "", "realm": realm},
                            "text": labelled, "global": False, "style": "plain"})
        elif mode == "error":
            replies.append({"type": "error", "message": labelled})
        elif mode == "self" and isinstance(player, dict) and player.get("id"):
            source = {"id": player["id"], "name": player.get("name", ""), "realm": realm}
            reply = {"type": "styled_chat", "from": source, "text": labelled, "global": False}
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


def fetch_online_json(url=None, timeout=None):
    """Fetch the public website /api/online JSON document."""
    import urllib.request
    target = url or OWNER_WARNING_URL
    if timeout is None:
        timeout = OWNER_WARNING_TIMEOUT
    request = urllib.request.Request(
        target, headers={"User-Agent": "pebble-re-proxy/1"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read(1024 * 1024)
    return json.loads(raw.decode("utf-8"))


def owner_online_names(payload, owner="pebble"):
    """Return online names matching `owner` (case-insensitive) in /api/online."""
    online = payload.get("online") if isinstance(payload, dict) else None
    if not isinstance(online, list):
        return []
    target = str(owner).casefold()
    matches = []
    for entry in online:
        name = entry.get("name") if isinstance(entry, dict) else entry
        if isinstance(name, str) and name.casefold() == target:
            matches.append(name)
    return matches


def owner_warning_packet(payload, owner="pebble"):
    """Build the local client warning packet when the owner is online."""
    names = owner_online_names(payload, owner)
    if not names:
        return None
    return {"type": "error",
            "message": f"Owner warning: {names[0]} is online!"}


def send_local_packet(session, client_sock, packet):
    """Send a proxy-generated S>C frame to the client under the write lock."""
    data = json.dumps(packet, separators=(",", ":")).encode()
    frame = struct.pack(">I", len(data)) + data
    sock = (session.get("client_out") if isinstance(session, dict) else None) or client_sock
    write_lock = (session.setdefault("client_write_lock", threading.Lock())
                  if isinstance(session, dict) else threading.Lock())
    try:
        with write_lock:
            sock.sendall(frame)
    except OSError:
        if isinstance(session, dict):
            session["client_gone"] = True
        return False
    record("S>C", data)
    return True


def start_owner_warning_poller(session, client_sock):
    """Poll /api/online in the background and warn locally when owner is on."""
    if not OWNER_WARNING_ENABLED or OWNER_WARNING_INTERVAL <= 0:
        return None
    stop = session.setdefault("owner_warning_stop", threading.Event())

    def loop():
        while not stop.is_set() and not session.get("client_gone"):
            try:
                payload = fetch_online_json()
                packet = owner_warning_packet(payload, OWNER_WARNING_NAME)
                if packet is not None and send_local_packet(session, client_sock, packet):
                    log(f"owner warning: {packet['message']}")
            except Exception as exc:
                log(f"owner warning poll failed: {exc!r}")
            if stop.wait(OWNER_WARNING_INTERVAL):
                break

    thread = threading.Thread(target=loop, daemon=True,
                              name="pebble-owner-warning")
    thread.start()
    return thread


def pump(src, dst, tag, spectator=None, session=None):
    global FORCED_MODE
    buf = b""
    own_id = None
    last_pose = [0.0, 0.0, 0.0]
    last_yaw = 0.0
    last_drop = None
    save_pages, save_total = {}, None
    last_realm = {"kind": "hall"}
    session = {} if session is None else session

    client_write_lock = session.setdefault("client_write_lock", threading.Lock())

    def send_client(sock, data):
        with client_write_lock:
            if spectator is None:
                sock.sendall(data)
            else:
                spectator.send_client(sock, data)

    # In the C>S pump the client socket is src; in the S>C pump it is dst.
    client_sock = src if tag == "C>S" else dst
    if tag == "S>C":
        session["notice_client"] = dst
        session["client_out"] = dst
    keepalive_frames = session.setdefault("keepalive_frames", {})

    def flush_notices():
        # A kick drops us back to the title screen; the timer must not push
        # queued notices there. Keep them for the next join instead.
        if not session.get("ingame"):
            return
        session["notice_open"] = True
        pending = session.pop("notice_queue", [])
        for queued in pending:
            try:
                send_client(session.get("notice_client") or client_sock, queued)
            except OSError:
                break

    def arm_notice_window():
        # Only once the client is actually moving in the world (the joined frame
        # arrives while the loading screen is still up).
        session["joined_at"] = time.time()
        session["awaiting_pose"] = False
        previous = session.pop("notice_timer", None)
        if previous is not None:
            previous.cancel()
        session["notice_open"] = NOTICE_DELAY <= 0
        if NOTICE_DELAY > 0:
            timer = threading.Timer(NOTICE_DELAY, flush_notices)
            timer.daemon = True
            session["notice_timer"] = timer
            timer.start()
        else:
            flush_notices()

    def leave_world():
        session["ingame"] = False
        session["awaiting_pose"] = False
        session["joined_at"] = None
        session["notice_open"] = False
        session["notice_queue"] = []
        timer = session.pop("notice_timer", None)
        if timer is not None:
            timer.cancel()

    def send_to_client(data):
        sock = session.get("client_out") or (src if tag == "C>S" else dst)
        try:
            send_client(sock, data)
            return True
        except OSError:
            session["client_gone"] = True
            return False

    def send_packet_to_client(packet):
        data = json.dumps(packet, separators=(",", ":")).encode()
        if send_to_client(struct.pack(">I", len(data)) + data):
            record("S>C", data)
            return True
        return False

    def push_hub_template_snapshot(template, realm, revision=None):
        rev = max(int(session.get("hall_revision") or 0),
                  int(template.revision or 0)) if revision is None else int(revision)
        pages = template.snapshot_pages(realm, revision=rev)
        for page in pages:
            send_packet_to_client(page)
        session["hall_template_snapshot_sent"] = True
        session["hall_template_revision"] = rev
        return len(pages), rev

    upstream_write_lock = session.setdefault("upstream_write_lock", threading.Lock())

    def send_upstream(data):
        if session.get("ghost"):
            return False
        sock = session.get("upstream_sock") or dst
        try:
            with upstream_write_lock:
                sock.sendall(data)
            return True
        except Exception as exc:
            log(f"{tag} upstream write failed {exc!r}")
            session["ghost"] = True
            session["ghost_reason"] = f"upstream write failed: {exc!r}"
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            return False

    if tag == "C>S":
        session["ct_send"] = send_upstream

    def request_dimension_lookup(query, command_kind):
        """Ask the server for an uncached dimension title and join on reply."""
        pending = session.setdefault("pending_dimension_lookups", {})
        now = time.monotonic()
        for stale_id, stale in list(pending.items()):
            if (isinstance(stale, dict)
                    and now - float(stale.get("at") or 0.0) > 30.0):
                pending.pop(stale_id, None)
        request_id = int(session.get("next_dimension_lookup_request")
                         or DIMENSION_LOOKUP_REQUEST_BASE)
        session["next_dimension_lookup_request"] = request_id + 1
        pending[request_id] = {"query": query, "command": command_kind,
                               "at": now}
        lookup = {"type": "lookup_dimensions", "request": request_id,
                  "names": [query.casefold()]}
        payload = json.dumps(lookup, separators=(",", ":")).encode()
        if not send_upstream(struct.pack(">I", len(payload)) + payload):
            pending.pop(request_id, None)
            return None
        record("P>S", payload)
        log(f"dimension lookup {request_id}: {query!r} for {command_kind}")
        return request_id

    def enter_ghost(reason):
        if not session.get("ghost"):
            session["ghost"] = True
            session["ghost_reason"] = reason
            log(f"ghost keepalive: {reason}")

    def run_ghost_loop():
        enter_ghost("upstream unavailable")
        log("keepalive loop active; client stays in-game")
        for nonce in session.pop("pending_pings", []):
            pong = json.dumps({"type": "pong", "nonce": nonce},
                              separators=(",", ":")).encode()
            if send_to_client(struct.pack(">I", len(pong)) + pong):
                record("S>C", pong)
        tick = 0
        other_every = max(1, int(1.0 / max(GHOST_INTERVAL, 0.01)))
        while not session.get("client_gone") and session.get("ghost"):
            if (RECONNECT_INTERVAL > 0
                    and time.monotonic() >= session.get("reconnect_next", 0.0)):
                session["reconnect_next"] = time.monotonic() + RECONNECT_INTERVAL
                factory = session.get("reconnect_upstream")
                new_src = None
                if factory is not None:
                    try:
                        new_src = factory()
                    except Exception as exc:
                        log(f"upstream reconnect failed: {exc!r}")
                if new_src is not None:
                    try:
                        new_src.settimeout(None)
                    except Exception:
                        pass
                    hello = dict(session.get("hello") or {
                        "type": "hello", "version": 4,
                        "name": (session.get("player") or {}).get("name", ""),
                        "invite": None,
                        "reconnect": session.get("reconnect_token"),
                        "build": 2026121207,
                    })
                    hello["type"] = "hello"
                    if session.get("reconnect_token"):
                        hello["invite"] = None
                        hello["reconnect"] = session["reconnect_token"]
                    payload = json.dumps(hello, separators=(",", ":")).encode()
                    try:
                        with upstream_write_lock:
                            new_src.sendall(struct.pack(">I", len(payload)) + payload)
                    except Exception as exc:
                        log(f"upstream reconnect hello failed: {exc!r}")
                        try:
                            new_src.close()
                        except Exception:
                            pass
                        new_src = None
                    if new_src is not None:
                        record("P>S", payload)
                        session["upstream_sock"] = new_src
                        session["reconnecting"] = True
                        session["reconnect_join_sent"] = False
                        session["reconnect_fallback"] = False
                        session["reconnect_next"] = time.monotonic() + RECONNECT_INTERVAL
                        log("upstream reconnect: sent hello, waiting for welcome")
                        return new_src
            frames = []
            pose_frame = keepalive_frames.get("poses_moving") or keepalive_frames.get("poses")
            if pose_frame is None and session.get("player") and session.get("last_pose"):
                msg = {"type": "poses_moving",
                       "players": [{"id": session["player"].get("id"),
                                    "position": list(session["last_pose"]),
                                    "yaw": session.get("last_yaw", 0.0)}],
                       "motions": []}
                pose_frame = json.dumps(msg, separators=(",", ":")).encode()
            if pose_frame is not None:
                frames.append(pose_frame)
            if tick % other_every == 0:
                for kind, cached in list(keepalive_frames.items()):
                    if kind not in ("poses_moving", "poses") and cached is not None:
                        frames.append(cached)
            for cached in frames:
                if not send_to_client(struct.pack(">I", len(cached)) + cached):
                    return None
                record("S>C", cached)
            tick += 1
            time.sleep(GHOST_INTERVAL)
        return None
    try:
        while True:
            try:
                d = src.recv(65536)
            except Exception as exc:
                log(f"{tag} recv end {exc!r}")
                if tag == "C>S":
                    session["client_gone"] = True
                elif (GHOST_KEEPALIVE and session.get("ingame")
                      and not session.get("client_gone")):
                    enter_ghost(f"upstream recv failed: {exc!r}")
                    session["reconnecting"] = False
                    try:
                        src.close()
                    except Exception:
                        pass
                    new_src = run_ghost_loop()
                    if new_src is not None:
                        src = new_src
                        buf = b""
                        continue
                break
            if not d:
                if tag == "C>S":
                    session["client_gone"] = True
                elif (GHOST_KEEPALIVE and session.get("ingame")
                      and not session.get("client_gone")):
                    enter_ghost("upstream closed")
                    session["reconnecting"] = False
                    try:
                        src.close()
                    except Exception:
                        pass
                    new_src = run_ghost_loop()
                    if new_src is not None:
                        src = new_src
                        buf = b""
                        continue
                break
            buf += d
            while len(buf) >= 4:
                n = struct.unpack(">I", buf[:4])[0]
                if len(buf) < 4 + n:
                    break
                frame = buf[:4 + n]
                body = buf[4:4 + n]
                buf = buf[4 + n:]
                dropped_save = (not TRANSPARENT and tag == "C>S"
                                and (session.get("ghost") or session.get("save_rejected"))
                                and b'"save_progress"' in body[:80])
                if not dropped_save:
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
                    # Local editable Hall template: answer snapshot requests with
                    # the template (still forwarding the request upstream so the
                    # official snapshot can be cached for /hub-template off), and
                    # apply Hall edits to the template instead of upstream.
                    if (m.get("type") in ("get_block_snapshot", "get_blocks")
                            and isinstance(m.get("realm"), dict)
                            and m["realm"].get("kind") == "hall"):
                        template = hub_template_active()
                        if template is not None:
                            revision = max(int(session.get("hall_revision") or 0),
                                           int(template.revision or 0))
                            pages = template.snapshot_pages(m["realm"], revision=revision)
                            session["hall_template_snapshot_sent"] = True
                            session["hall_template_revision"] = revision
                            for page in pages:
                                send_packet_to_client(page)
                            log(f"hub template: sent {len(pages)} snapshot page(s), "
                                f"{len(template.cells)} cells, rev {revision}")
                    if (m.get("type") == "edit_blocks"
                            and isinstance(m.get("realm"), dict)
                            and m["realm"].get("kind") == "hall"
                            and hub_template_active() is not None):
                        edits = m.get("edits")
                        try:
                            if not isinstance(edits, list) or not edits:
                                raise ValueError("empty edit batch")
                            with HUB_TEMPLATE_LOCK:
                                template = hub_template_active()
                                if template is None:
                                    raise ValueError("template disabled")
                                joined_rev = int(session.get("hall_revision") or 0)
                                if template.revision < joined_rev:
                                    template.revision = joined_rev
                                applied = template.apply_edits(edits)
                                template.save(HUB_TEMPLATE_FILE)
                            revision = template.revision
                            session["hall_revision"] = revision
                            packet = {"type": "blocks_changed",
                                      "realm": m["realm"],
                                      "revision": revision,
                                      "by": (session.get("player") or {}).get("id", ""),
                                      "edits": applied}
                            send_packet_to_client(packet)
                            log(f"hub template edit: {len(applied)} cell(s), rev {revision}")
                        except Exception as exc:
                            log(f"hub template edit failed: {exc!r}")
                            send_packet_to_client({"type": "error",
                                                   "message": "Could not save hub template edit."})
                        handled = True
                    if m.get("type") == "clock" and isinstance(m.get("clock"), dict):
                        clock = m["clock"]
                        if isinstance(clock.get("time"), (int, float)):
                            session["clock"] = dict(clock)
                            update_clock_sample(session, clock)
                            if (session.get("day_lock") and not day_lock_in_hall(session)
                                    and not isinstance(session.get("day_lock_target_time"),
                                                       (int, float))):
                                target_time = day_target_time(clock["time"])
                                session["day_lock_target_time"] = target_time
                                session["day_lock_target_ticks"] = clock_ticks_for_time(
                                    session, target_time)
                    if m.get("type") == "hello":
                        session["hello"] = dict(m)
                    elif m.get("type") == "join" and isinstance(m.get("realm"), dict):
                        session["last_join"] = dict(m)
                    if ((session.get("ghost") or session.get("save_rejected"))
                            and m.get("type") == "save_progress"):
                        # The upstream refused this session's checkpoint (or is
                        # gone in ghost mode); the client still autosaves every
                        # ~12s. Keep the whole multi-megabyte save local and ack
                        # the batch when its last page arrives.
                        handled = True
                        idx, total = m.get("index"), m.get("total")
                        if not session.get("save_drop_logged"):
                            session["save_drop_logged"] = True
                            log("dropping save_progress locally (checkpoint rejected / ghost)")
                        if (type(idx) is int and type(total) is int and total > 0
                                and idx == total - 1):
                            ack = json.dumps({"type": "progress_saved"},
                                             separators=(",", ":")).encode()
                            send_to_client(struct.pack(">I", len(ack)) + ack)
                            record("S>C", ack)
                    if (m.get("type") == "ping" and type(m.get("nonce")) is int):
                        if session.get("ghost"):
                            pong = json.dumps({"type": "pong", "nonce": m["nonce"]},
                                              separators=(",", ":")).encode()
                            send_to_client(struct.pack(">I", len(pong)) + pong)
                            record("S>C", pong)
                            handled = True
                        else:
                            pending = session.setdefault("pending_pings", [])
                            pending.append(m["nonce"])
                            if len(pending) > 32:
                                del pending[:-32]
                    if session.get("ghost") and m.get("type") in ("leaving", "title"):
                        session["client_gone"] = True
                        leave_world()
                        try:
                            src.shutdown(socket.SHUT_RDWR)
                        except Exception:
                            pass
                        handled = True
                    # Track where and in which realm this client is, so a
                    # synthetic drop lands at the player's feet. The client
                    # streams pose_motion; a bare pose is rare (1 vs 1707 in a
                    # live connection), so tracking only "pose" pinned the
                    # anchor at the origin.
                    if (m.get("type") in ("pose", "pose_motion")
                            and isinstance(m.get("position"), list)
                            and len(m["position"]) == 3):
                        last_pose = list(m["position"])
                        session["last_pose"] = last_pose
                        if session.get("awaiting_pose"):
                            arm_notice_window()
                        if session.get("hall_pending"):
                            session["hall_spawn"] = list(m["position"])
                            session["hall_spawn_yaw"] = float(m.get("yaw") or 0.0)
                            session["hall_pending"] = False
                            if (HALL_TEST and not session.get("hall_edits_sent")
                                    and (session.get("realm") or {}).get("kind") == "hall"
                                    and hub_template_active() is None):
                                edits = test_area_edits(session["hall_spawn"],
                                                        session["hall_spawn_yaw"])
                                realm = session.get("hall_realm") or {"kind": "hall"}
                                revision = int(session.get("hall_revision") or 0)
                                for start in range(0, len(edits), 100):
                                    packet = {"type": "blocks_changed", "realm": realm,
                                              "revision": revision + start // 100 + 1,
                                              "by": (session.get("player") or {}).get("id", ""),
                                              "edits": edits[start:start + 100]}
                                    data = json.dumps(packet, separators=(",", ":")).encode()
                                    send_client(src, struct.pack(">I", len(data)) + data)
                                    record("S>C", data)
                                session["hall_edits_sent"] = True
                                log(f"hall test area: {len(edits)} blocks, "
                                    f"spawn {session['hall_spawn']}")
                        if isinstance(m.get("yaw"), (int, float)):
                            last_yaw = float(m["yaw"])
                            session["last_yaw"] = last_yaw
                    elif m.get("type") == "join" and isinstance(m.get("realm"), dict):
                        last_realm = m["realm"]
                        session["ingame"] = True
                    elif m.get("type") in ("leaving", "title"):
                        leave_world()
                    if m.get("type") == "publish_head_look" and type(m.get("look")) is int:
                        session["look"] = m["look"]
                    if m.get("type") == "outfit":
                        outfit = m.get("outfit")
                        held = outfit.get("held") if isinstance(outfit, dict) else None
                        if isinstance(held, dict) and isinstance(held.get("id"), int):
                            session["held_outfit_id"] = held["id"]
                        else:
                            session["held_outfit_id"] = 0
                    if m.get("type") == "save_progress":
                        idx, total = m.get("index"), m.get("total")
                        if (isinstance(idx, int) and isinstance(total, int)
                                and 0 <= idx < total <= 1000):
                            if idx == 0:
                                save_pages, save_total = {}, total
                            if save_total == total:
                                save_pages[idx] = m.get("data")
                    if (m.get("type") in ("drop_ground_item", "throw_ground_item")
                            and isinstance(m.get("item"), dict)):
                        # The only place the serialized carried record exists.
                        last_drop = m
                    dupe = (parse_dupe_command(m.get("text"))
                            if m.get("type") in ("chat", "channel_chat") else None)
                    if dupe is not None:
                        realm = session.get("realm") or last_realm
                        held = held_item(save_pages, save_total,
                                         session.get("held_outfit_id"))
                        if held is not None:
                            item_id = held.get("id")
                            count = held.get("n") if type(held.get("n")) is int else 1
                            held_data = held.get("data") if type(held.get("data")) is int else 0
                            name = item_label(item_id, held_data)
                            # Never ask creative_stack for a dupe: the live creative
                            # table only accepts 26 ids, so anything else is refused
                            # with "That stack is unavailable in live creative mode."
                            # Instead drop exact copies of the held stack, keeping
                            # every saved field (data, mat, trim, surface_style,
                            # origin, cosmetic, ...) and the original count.
                            stack = {"id": item_id, "n": count}
                            for key, value in held.items():
                                if key not in ("id", "n"):
                                    stack[key] = value
                            max_stack = item_max_stack(item_id)
                            for _ in range(dupe):
                                item = {"id": next_drop_id(),
                                        "stack": dict(stack),
                                        "p": list(last_pose), "v": [0.0, 0.0, 0.0],
                                        "delay": 1.6, "held": True}
                                if max_stack > 1:
                                    item["max"] = max_stack
                                upstream = json.dumps({"type": "throw_ground_item",
                                                       "realm": realm, "item": item},
                                                      separators=(",", ":")).encode()
                                send_upstream(struct.pack(">I", len(upstream)) + upstream)
                                record("P>S", upstream)
                            text = f"Duped {dupe} {name}"
                            log(f"dupe: dropped x{dupe} exact stack {stack} at {last_pose}")
                        elif last_drop is not None:
                            base = last_drop.get("item") or {}
                            stack = base.get("stack") or {}
                            stack_data = stack.get("data") if type(stack.get("data")) is int else 0
                            name = item_label(stack.get("id"), stack_data)
                            for _ in range(dupe):
                                item = dict(base)
                                item["id"] = next_drop_id()
                                stack = item.get("stack") or {}
                                max_stack = item_max_stack(stack.get("id"))
                                if max_stack > 1:
                                    item["max"] = max_stack
                                elif "max" in item:
                                    del item["max"]
                                upstream = json.dumps({"type": "throw_ground_item",
                                                       "realm": realm, "item": item},
                                                      separators=(",", ":")).encode()
                                send_upstream(struct.pack(">I", len(upstream)) + upstream)
                                record("P>S", upstream)
                            text = f"Duped {dupe} {name}"
                            log(f"dupe: no save yet, replayed the last drop x{dupe}; "
                                f"server acceptance unverified")
                        else:
                            text = "Dupe: no held item found yet."
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"cheat reply {reply['type']}: {text}")
                        handled = True
                    id_command = (not handled and m.get("type") in ("chat", "channel_chat")
                                  and isinstance(m.get("text"), str)
                                  and m["text"].strip().lower() in (".id", "/id"))
                    if id_command:
                        realm = session.get("realm") or last_realm
                        save = decode_save_pages(save_pages, save_total)
                        inventory = save.get("inventory") if isinstance(save, dict) else None
                        slot = (held_stack_from_save(save, session.get("held_outfit_id"))
                                if save is not None and isinstance(inventory, dict)
                                else None)
                        if save is None or not isinstance(inventory, dict):
                            text = "No complete save data received yet."
                        elif (not isinstance(slot, dict)
                              or not isinstance(slot.get("id"), int)
                              or slot.get("id") <= 0):
                            text = "Held: empty"
                        else:
                            item_id = slot["id"]
                            item_data = (slot.get("data")
                                         if type(slot.get("data")) is int else 0)
                            count = slot.get("n") if type(slot.get("n")) is int else 1
                            name = item_label(item_id, item_data)
                            text = (f"Held: {name} "
                                    f"(id {item_id}, meta {item_data}, count {count})")
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"cheat reply {reply['type']}: {text}")
                        handled = True
                    cheat = (parse_cheat_command(m.get("text"))
                             if not handled and m.get("type") in ("chat", "channel_chat") else None)
                    if cheat is not None:
                        action, item_id, count, item_data, item_extra = cheat
                        name = item_label(item_id, item_data, item_extra)
                        realm = session.get("realm") or last_realm
                        if action == "give":
                            refused_ids = session.get("give_refused_ids") or set()
                            if (item_data != 0 or bool(item_extra)
                                    or (item_id < 256 and item_id not in LIVE_CREATIVE_IDS)
                                    or item_id in refused_ids):
                                # The client whitelist is only a local gate: the
                                # server can still reject an id (and may reject
                                # ids that are not in the 26-id table anyway).
                                # Drop at the player's feet for known-refused ids
                                # and for data-bearing stacks, which creative_stack
                                # cannot carry.
                                if DROP_UPSTREAM:
                                    max_stack = item_max_stack(item_id)
                                    count = min(count, max_stack)
                                    item = {"id": next_drop_id(),
                                            "stack": make_stack(item_id, count, item_data,
                                                                item_extra),
                                            "p": list(last_pose), "v": [0.0, 0.0, 0.0],
                                            "delay": 1.6, "held": True}
                                    if max_stack > 1:
                                        item["max"] = max_stack
                                    upstream = json.dumps({"type": "throw_ground_item",
                                                           "realm": realm, "item": item},
                                                          separators=(",", ":")).encode()
                                    send_upstream(struct.pack(">I", len(upstream)) + upstream)
                                    record("P>S", upstream)
                                    log(f"give fallback: {item_id} data={item_data} dropped at "
                                        f"{last_pose} instead (cached={item_id in refused_ids})")
                                text = f"Dropped {count} {name} at your feet (give refused)"
                            else:
                                if DROP_UPSTREAM:
                                    upstream = json.dumps({"type": "creative_stack",
                                                           "item": item_id, "count": count},
                                                          separators=(",", ":")).encode()
                                    send_upstream(struct.pack(">I", len(upstream)) + upstream)
                                    record("P>S", upstream)
                                    # Remember this synthetic request so a server
                                    # "unavailable in live creative mode" error can
                                    # be converted into a real drop at the feet.
                                    pending = session.setdefault("pending_gives", [])
                                    now = time.monotonic()
                                    pending[:] = [entry for entry in pending
                                                  if now - entry.get("at", 0.0) <= 5.0]
                                    pending.append({
                                        "item": item_id, "count": count, "data": item_data,
                                        "extra": dict(item_extra) if item_extra else {},
                                        "realm": dict(realm) if isinstance(realm, dict) else realm,
                                        "pose": list(last_pose), "at": now,
                                        "player": dict(session.get("player") or {}),
                                        "look": session.get("look"),
                                    })
                                    log(f"give: synthetic creative_stack item={item_id} n={count}; "
                                        f"server acceptance unverified")
                                text = f"Gave {count} {name}"
                        else:
                            if DROP_UPSTREAM:
                                # Three blocks in front. Measured convention from
                                # the captures: forward = (-sin yaw, -cos yaw).
                                spot = [last_pose[0] - DROP_AHEAD * math.sin(last_yaw),
                                        last_pose[1],
                                        last_pose[2] - DROP_AHEAD * math.cos(last_yaw)]
                                max_stack = item_max_stack(item_id)
                                count = min(count, max_stack)
                                item = {"id": next_drop_id(),
                                        "stack": make_stack(item_id, count, item_data,
                                                            item_extra),
                                        "p": spot, "v": [0.0, 0.0, 0.0],
                                        "delay": 1.6, "held": True}
                                if max_stack > 1:
                                    item["max"] = max_stack
                                upstream = json.dumps({"type": "throw_ground_item",
                                                       "realm": realm, "item": item},
                                                      separators=(",", ":")).encode()
                                send_upstream(struct.pack(">I", len(upstream)) + upstream)
                                record("P>S", upstream)
                                log(f"drop: synthetic throw_ground_item id={item_id} n={count} "
                                    f"data={item_data} at {[round(v, 2) for v in spot]} "
                                    f"(3 ahead of {last_pose}, yaw {round(last_yaw, 2)}); "
                                    f"server acceptance unverified")
                            text = f"Dropped {count} {name}"
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"cheat reply {reply['type']}: {text}")
                        handled = True
                    summon = (parse_summon_command(m.get("text"), last_pose)
                              if not handled and m.get("type") in ("chat", "channel_chat")
                              else None)
                    if summon is not None:
                        item_id, count, item_data, spot = summon
                        realm = session.get("realm") or last_realm
                        if spot is None:
                            # Mirror the client's default: three blocks ahead.
                            spot = [last_pose[0] - DROP_AHEAD * math.sin(last_yaw),
                                    last_pose[1],
                                    last_pose[2] - DROP_AHEAD * math.cos(last_yaw)]
                        else:
                            spot = list(spot)
                        name = item_label(item_id, item_data)
                        if DROP_UPSTREAM:
                            max_stack = item_max_stack(item_id)
                            remaining = count
                            while remaining > 0:
                                stack_count = min(remaining, max_stack)
                                remaining -= stack_count
                                item = {"id": next_drop_id(),
                                        "stack": make_stack(item_id, stack_count, item_data),
                                        "p": spot, "v": [0.0, 0.0, 0.0],
                                        "delay": 1.6, "held": True}
                                if max_stack > 1:
                                    item["max"] = max_stack
                                upstream = json.dumps({"type": "throw_ground_item",
                                                       "realm": realm, "item": item},
                                                      separators=(",", ":")).encode()
                                send_upstream(struct.pack(">I", len(upstream)) + upstream)
                                record("P>S", upstream)
                                log(f"summon: synthetic throw_ground_item id={item_id} "
                                    f"n={stack_count} data={item_data} "
                                    f"at {[round(v, 2) for v in spot]}; "
                                    f"server acceptance unverified")
                        text = f"Dropped {count} x {name}"
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"cheat reply {reply['type']}: {text}")
                        handled = True
                    ct = (parse_ct_command(m.get("text"), last_pose)
                          if not handled and m.get("type") in ("chat", "channel_chat")
                          else None)
                    if ct is not None:
                        realm = session.get("realm") or last_realm
                        if ct[0] == "off" or (ct[0] == "toggle" and session.get("ct_running")):
                            previous = session.pop("ct_stop_event", None)
                            if previous is not None:
                                previous.set()
                            thread = session.pop("ct_thread", None)
                            if thread is not None and thread is not threading.current_thread():
                                thread.join(timeout=0.5)
                            session["ct_running"] = False
                            session.pop("ct_config", None)
                            text = ".ct: stopped"
                        else:
                            if ct[0] == "start":
                                _, ct_item, ct_count, ct_data, ct_interval, ct_spot = ct
                            else:
                                held = held_item(save_pages, save_total,
                                                 session.get("held_outfit_id"))
                                if (isinstance(held, dict)
                                        and isinstance(held.get("id"), int)
                                        and held.get("id") > 0):
                                    ct_item = held["id"]
                                    ct_data = held.get("data") if type(held.get("data")) is int else 0
                                else:
                                    ct_item, ct_data = 1, 0
                                ct_count, ct_interval, ct_spot = CT_COUNT, CT_INTERVAL, None
                            previous = session.pop("ct_stop_event", None)
                            if previous is not None:
                                previous.set()
                            event = threading.Event()
                            session["ct_stop_event"] = event
                            session["ct_running"] = True
                            session["ct_config"] = {"item": ct_item, "count": ct_count,
                                                    "data": ct_data, "interval": ct_interval,
                                                    "spot": list(ct_spot) if ct_spot else None}

                            def ct_loop(ct_item=ct_item, ct_count=ct_count,
                                        ct_data=ct_data, ct_interval=ct_interval,
                                        ct_spot=ct_spot, event=event):
                                while (not event.is_set() and not session.get("client_gone")
                                       and not session.get("ct_stop")):
                                    pose = (list(ct_spot) if ct_spot is not None
                                            else list(session.get("last_pose") or [0.0, 0.0, 0.0]))
                                    realm_now = session.get("realm") or {"kind": "hall"}
                                    max_stack = item_max_stack(ct_item)
                                    batch_ids = []
                                    for _ in range(ct_count):
                                        if (event.is_set() or session.get("client_gone")
                                                or session.get("ct_stop")):
                                            break
                                        gid = next_drop_id()
                                        CT_IDS.add(gid)
                                        batch_ids.append(gid)
                                        item = {"id": gid,
                                                "stack": make_stack(ct_item, 1, ct_data),
                                                "p": list(pose), "v": [0.0, 0.0, 0.0],
                                                "delay": 1.6, "held": True}
                                        if max_stack > 1:
                                            item["max"] = max_stack
                                        payload = json.dumps({"type": "throw_ground_item",
                                                              "realm": realm_now, "item": item},
                                                             separators=(",", ":")).encode()
                                        sender = session.get("ct_send")
                                        if sender is None or not sender(
                                                struct.pack(">I", len(payload)) + payload):
                                            break
                                        record("P>S", payload)
                                    if CT_IDS_FILE and batch_ids:
                                        try:
                                            with open(CT_IDS_FILE, "a", encoding="ascii") as out:
                                                out.write("".join(f"{gid}\n" for gid in batch_ids))
                                        except OSError:
                                            pass
                                    if event.wait(ct_interval):
                                        break
                                if session.get("ct_stop_event") is event:
                                    session["ct_running"] = False

                            thread = threading.Thread(target=ct_loop, daemon=True)
                            session["ct_thread"] = thread
                            thread.start()
                            label = item_label(ct_item, ct_data)
                            where = (f" at ({ct_spot[0]:.1f}, {ct_spot[1]:.1f}, {ct_spot[2]:.1f})"
                                     if ct_spot else "")
                            text = (f".ct: {ct_count} x {label} every {ct_interval:g}s"
                                    f"{where} (client-side hidden)")
                            log(f".ct started: {ct_count} x item {ct_item} data={ct_data} "
                                f"every {ct_interval}s{where}; client-side hidden")
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"cheat reply {reply['type']}: {text}")
                        handled = True
                    reconnect_cmd = (not handled
                                     and m.get("type") in ("chat", "channel_chat")
                                     and isinstance(m.get("text"), str)
                                     and m["text"].strip().lower()
                                     in (".reconnect", "/reconnect", ".rc"))
                    if reconnect_cmd:
                        realm = session.get("realm") or last_realm
                        session["reconnect_next"] = 0.0
                        if session.get("ingame"):
                            enter_ghost("manual reconnect")
                            session["reconnecting"] = False
                            sock = session.get("upstream_sock") or dst
                            try:
                                sock.shutdown(socket.SHUT_RDWR)
                            except Exception:
                                pass
                        text = "Reconnecting..."
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"cheat reply {reply['type']}: {text}")
                        handled = True
                    mode = None
                    if m.get("type") == "set_game_mode":
                        mode = m.get("mode")
                    else:
                        txt = (m.get("text") or "").strip().lower()
                        # ".c" is plain chat, so it reaches the proxy where a
                        # slash command never would. Toggle the local view.
                        if txt in (".c", "/c"):
                            current = spectator.get_local_mode() if spectator is not None else FORCED_MODE
                            mode = "survival" if current == "creative" else "creative"
                        elif txt in ("/creative", "/survival", "/spectator",
                                     ".creative", ".survival", ".spectator"):
                            mode = txt.lstrip("./")
                        else:
                            parts = txt.split()
                            if len(parts) == 2 and parts[0] in ("/gamemode", "/gm",
                                                               ".gamemode", ".gm"):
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
                            send_upstream(struct.pack(">I", len(upstream)) + upstream)
                            record("P>S", upstream)
                            log(f"split spectator: requested server {requested}; visibility not verified")
                            resp = json.dumps({"type": "game_mode", "mode": "creative"},
                                              separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(resp)) + resp)
                            record("S>C", resp)
                            message = f"Requested server {requested}; visibility and server acceptance are unverified."
                        else:
                            message = "Cannot request spectator: previous server mode is unknown."
                        notice = json.dumps({"type": "styled_chat",
                                             "from": {"id": "f" * 32, "name": "CHEATS",
                                                      "realm": {"kind": "hall"}},
                                             "text": message, "global": False,
                                             "style": CHEATS_STYLE},
                                            separators=(",", ":")).encode()
                        send_client(src, struct.pack(">I", len(notice)) + notice)
                        record("S>C", notice)
                        handled = True
                    elif not handled and isinstance(mode, str) and mode in ("creative", "survival", "spectator"):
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
                    tpa_cmd = (parse_tpa_command(m.get("text"))
                               if not handled and m.get("type") in ("chat", "channel_chat")
                               else None)
                    if tpa_cmd is not None:
                        action, target_query = tpa_cmd
                        realm = session.get("realm") or last_realm
                        if action == "tpa":
                            if not target_query:
                                text = "Use /tpa <player>."
                            else:
                                target = resolve_player_query(session, target_query)
                                if target is None:
                                    text = f"Unknown player: {target_query}"
                                else:
                                    upstream = json.dumps(
                                        {"type": "teleport_request", "player": target["id"]},
                                        separators=(",", ":")).encode()
                                    send_upstream(struct.pack(">I", len(upstream)) + upstream)
                                    record("P>S", upstream)
                                    target_name = target.get("name") or target_query
                                    text = f"Teleport request sent to {target_name}."
                                    log(f".tpa -> teleport_request {target_name} ({target['id']})")
                        else:
                            requester_id, requester = select_pending_teleport(
                                session, target_query)
                            if requester_id is None or not isinstance(requester, dict):
                                text = (f"No pending teleport request from {target_query}."
                                        if target_query else "No pending teleport request.")
                            else:
                                pending = session.get("teleport_requests") or {}
                                pending.pop(requester_id, None)
                                requester_name = requester.get("name") or requester_id
                                if action == "tpaccept":
                                    upstream = json.dumps(
                                        {"type": "teleport_accept", "player": requester_id},
                                        separators=(",", ":")).encode()
                                    send_upstream(struct.pack(">I", len(upstream)) + upstream)
                                    record("P>S", upstream)
                                    text = f"Accepted teleport request from {requester_name}."
                                    log(f".tpaccept -> teleport_accept {requester_name} ({requester_id})")
                                else:
                                    text = f"Denied teleport request from {requester_name}."
                                    log(f".tpdeny -> {requester_name} ({requester_id})")
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                        handled = True
                    if (not handled and m.get("type") in ("chat", "channel_chat")
                            and isinstance(m.get("text"), str)
                            and m["text"].strip().lower().startswith((".tp", "/tp"))):
                        spot = parse_tp_command(m["text"], last_pose)
                        if spot is not None:
                            x, y, z = spot
                            target = {"id": (session.get("player") or {}).get("id"),
                                      "position": [x, y, z], "yaw": last_yaw}
                            for packet in ({"type": "poses", "players": [target]},
                                           {"type": "poses_moving", "players": [target],
                                            "motions": []}):
                                data = json.dumps(packet, separators=(",", ":")).encode()
                                send_client(src, struct.pack(">I", len(data)) + data)
                                record("S>C", data)
                            realm = session.get("realm") or last_realm
                            for reply in drop_replies(f"Teleported to {x:.1f} {y:.1f} {z:.1f}",
                                                      session.get("player"), realm,
                                                      session.get("look")):
                                data = json.dumps(reply, separators=(",", ":")).encode()
                                send_client(src, struct.pack(">I", len(data)) + data)
                                record("S>C", data)
                            log(f".tp -> {x:.2f} {y:.2f} {z:.2f}")
                        else:
                            for reply in drop_replies("Use .tp <x> <y> <z> (~ for here)",
                                                      session.get("player"),
                                                      session.get("realm") or last_realm,
                                                      session.get("look")):
                                data = json.dumps(reply, separators=(",", ":")).encode()
                                send_client(src, struct.pack(">I", len(data)) + data)
                                record("S>C", data)
                        handled = True
                    time_cmd = (parse_time_command(m.get("text"))
                                if not handled and m.get("type") in ("chat", "channel_chat")
                                else None)
                    if time_cmd is not None:
                        action, value = time_cmd
                        realm = session.get("realm") or last_realm
                        current = session.get("clock_time")
                        if not isinstance(current, (int, float)):
                            current = (session.get("server_clock_time", 0.0)
                                       + float(session.get("clock_offset") or 0.0))
                        current = float(current)
                        if action == "error":
                            text = value
                        elif action == "query":
                            day = math.floor(current / 24000.0)
                            tod = current - day * 24000.0
                            text = f"Day {int(day)}, time {format_clock_value(tod)}."
                        elif action == "day_off":
                            session["day_lock"] = False
                            session.pop("day_lock_target_time", None)
                            session.pop("day_lock_target_ticks", None)
                            current_ticks = session.get("clock_ticks")
                            if not isinstance(current_ticks, int):
                                current_ticks = clock_ticks_for_time(session, current)
                            raw = session.get("server_clock_time")
                            raw_ticks = session.get("server_clock_ticks")
                            if (not session.get("clock_lead")
                                    and isinstance(raw, (int, float))
                                    and isinstance(raw_ticks, int)):
                                session["clock_offset"] = current - float(raw)
                                session["clock_tick_offset"] = int(current_ticks) - int(raw_ticks)
                            elif session.get("clock_lead"):
                                session["clock_offset"] = 0.0
                                session["clock_tick_offset"] = 0
                            text = "Day lock off."
                            log(f"time command day_off: current={current:.2f} "
                                f"ticks={current_ticks}")
                        else:
                            if action in ("day", "day_on"):
                                target = day_target_time(current)
                                text = (f"Time set to {format_clock_value(target)}."
                                        if action == "day" else "Day lock on.")
                                session["day_lock"] = True
                            elif action == "night":
                                day = math.floor(current / 24000.0)
                                target = day * 24000.0 + 13000.0
                                text = f"Time set to {format_clock_value(target)}."
                                session["day_lock"] = False
                            elif action == "set":
                                day = math.floor(current / 24000.0)
                                target = day * 24000.0 + (value % 24000.0)
                                text = f"Time set to {format_clock_value(target)}."
                                session["day_lock"] = False
                            else:
                                delta = min(24000000.0, max(0.0, value))
                                target = current + delta
                                text = f"Added {format_clock_value(delta)} to the time."
                                session["day_lock"] = False
                            if action not in ("day", "day_on"):
                                session.pop("day_lock_target_time", None)
                                session.pop("day_lock_target_ticks", None)
                            target_ticks = clock_ticks_for_time(session, target)
                            if action in ("day", "day_on"):
                                session["day_lock_target_time"] = target
                                session["day_lock_target_ticks"] = target_ticks
                            raw = session.get("server_clock_time")
                            if not isinstance(raw, (int, float)):
                                raw = current - float(session.get("clock_offset") or 0.0)
                            raw_ticks = session.get("server_clock_ticks")
                            if not isinstance(raw_ticks, int):
                                base_ticks = session.get("clock_ticks")
                                raw_ticks = base_ticks if isinstance(base_ticks, int) else 0
                            if session.get("clock_lead"):
                                # Leader realms send their own clock upstream; keep
                                # server-frame rewrites off to avoid double-shifting.
                                session["clock_offset"] = 0.0
                                session["clock_tick_offset"] = 0
                            else:
                                session["clock_offset"] = target - float(raw)
                                session["clock_tick_offset"] = target_ticks - int(raw_ticks)
                            session["clock_time"] = target
                            session["clock_ticks"] = target_ticks
                            clock = dict(session.get("clock") or {
                                "time": target, "sky": 0, "left": 0.0,
                                "spell": False, "spell_left": 0.0})
                            clock["time"] = target
                            clock["ticks"] = target_ticks
                            session["clock"] = clock
                            packet = {
                                "type": "clock",
                                "realm": session.get("clock_realm") or realm,
                                "lead": bool(session.get("clock_lead", False)),
                                "clock": clock,
                                "snap": True,
                            }
                            data = json.dumps(packet, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            session["day_lock_last_sent"] = time.monotonic()
                            log(f"time command {action}: target={target:.2f} "
                                f"ticks={target_ticks} "
                                f"offset={session['clock_offset']:+.2f} "
                                f"day_lock={bool(session.get('day_lock'))}")
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                        handled = True
                    seed_cmd = (not handled and m.get("type") in ("chat", "channel_chat")
                                and isinstance(m.get("text"), str)
                                and m["text"].strip().lower() in (".seed", "/seed"))
                    if seed_cmd:
                        realm = session.get("realm") or last_realm
                        text = current_seed_text(session)
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            send_packet_to_client(reply)
                        log(f"seed command: {text}")
                        handled = True
                    hub_template_cmd = (parse_hub_template_command(m.get("text"))
                                        if not handled and m.get("type") in ("chat", "channel_chat")
                                        else None)
                    if hub_template_cmd is not None:
                        action, arg = hub_template_cmd
                        realm = session.get("realm") or last_realm
                        in_hall = isinstance(realm, dict) and realm.get("kind") == "hall"
                        template_path = HUB_TEMPLATE_FILE
                        reply_text = None
                        pushed_template = None
                        try:
                            if not template_path:
                                raise ValueError("template file path is empty/disabled")
                            if action == "status":
                                template = hub_template_load(template_path)
                                if template is None:
                                    reply_text = ("Hub template: none "
                                                  "(use /hub-template new, snapshot or load <file>).")
                                else:
                                    bounds = template.bounds()
                                    state = "on" if template.enabled else "off"
                                    reply_text = (f"Hub template: {template.name} [{state}], "
                                                  f"{len(template.cells)} cells, bounds {bounds}, "
                                                  f"hide_props={template.hide_props}, file {template_path}")
                            elif action == "path":
                                reply_text = f"Hub template file: {template_path}"
                            elif action == "on":
                                template = hub_template_load(template_path)
                                if template is None:
                                    raise ValueError("no template file; use /hub-template new or load <file>")
                                template.enabled = True
                                template.save(template_path)
                                reply_text = (f"Hub template on: {template.name}, "
                                              f"{len(template.cells)} cells.")
                                if in_hall:
                                    pushed_template = template
                            elif action == "off":
                                template = hub_template_load(template_path)
                                if template is not None:
                                    template.enabled = False
                                    template.save(template_path)
                                reply_text = "Hub template off."
                                if in_hall:
                                    frames = session.get("hall_upstream_snapshot_frames") or []
                                    if frames:
                                        for frame in frames:
                                            send_packet_to_client(frame)
                                        session["hall_template_snapshot_sent"] = False
                                        reply_text = "Hub template off; restored cached official Hall snapshot."
                                    else:
                                        request = {"type": "get_block_snapshot", "realm": realm}
                                        payload = json.dumps(request, separators=(",", ":")).encode()
                                        send_upstream(struct.pack(">I", len(payload)) + payload)
                                        record("P>S", payload)
                                        reply_text = "Hub template off; requested official Hall snapshot."
                            elif action == "new":
                                template = HubTemplate([], name=arg or "hub-template",
                                                       enabled=True, revision=1, hide_props=True)
                                template.save(template_path)
                                reply_text = (f"Created empty hub template {template.name}; "
                                              "edit it in the Hall and changes save locally.")
                                if in_hall:
                                    pushed_template = template
                            elif action == "snapshot":
                                raw = session.get("hall_upstream_snapshot_raw")
                                if not raw:
                                    raise ValueError("no official Hall snapshot captured yet; join /hub first")
                                revision = max(1, int(session.get("hall_revision") or 0))
                                template = HubTemplate.from_snapshot_bytes(
                                    raw, name=arg or "hub-template", enabled=True,
                                    revision=revision, hide_props=True,
                                    source={"kind": "hall-snapshot",
                                            "revision": revision})
                                template.save(template_path)
                                reply_text = (f"Saved Hall snapshot as hub template "
                                              f"({len(template.cells)} cells).")
                                if in_hall:
                                    pushed_template = template
                            elif action == "load":
                                if not arg:
                                    raise ValueError("use /hub-template load <file>")
                                source_path = resolve_hub_template_path(arg)
                                template = HubTemplate.load(source_path)
                                template.enabled = True
                                template.save(template_path)
                                reply_text = (f"Loaded hub template {template.name} "
                                              f"({len(template.cells)} cells).")
                                if in_hall:
                                    pushed_template = template
                            elif action == "reload":
                                template = hub_template_load(template_path)
                                if template is None:
                                    raise ValueError("no template file to reload")
                                reply_text = (f"Reloaded hub template {template.name} "
                                              f"({len(template.cells)} cells).")
                                if in_hall and template.enabled:
                                    pushed_template = template
                            elif action == "save":
                                template = hub_template_load(template_path)
                                if template is None:
                                    raise ValueError("no template file to save")
                                template.save(template_path)
                                reply_text = f"Saved hub template ({len(template.cells)} cells)."
                            elif action == "clear":
                                template = hub_template_load(template_path)
                                if template is None:
                                    template = HubTemplate([], name="hub-template")
                                template.cells.clear()
                                template.extras.clear()
                                template.enabled = True
                                template.revision += 1
                                template.save(template_path)
                                reply_text = "Cleared hub template cells."
                                if in_hall:
                                    pushed_template = template
                            else:
                                reply_text = ("Use /hub-template [status|on|off|new [name]|"
                                              "snapshot [name]|load <file>|reload|save|clear|path].")
                            if pushed_template is not None:
                                pages, rev = push_hub_template_snapshot(pushed_template, realm)
                                reply_text = (reply_text or "") + \
                                    f" Pushed {pages} snapshot page(s), rev {rev}."
                                log(f"hub template {action}: pushed {pages} page(s), "
                                    f"{len(pushed_template.cells)} cells, rev {rev}")
                            log(f"hub template command {action} {arg!r}: {reply_text}")
                        except Exception as exc:
                            reply_text = f"Hub template error: {exc}"
                            log(f"hub template command {action} failed: {exc!r}")
                        for reply in drop_replies(reply_text or "Hub template.",
                                                  session.get("player"), realm,
                                                  session.get("look")):
                            send_packet_to_client(reply)
                        handled = True
                    go_command = None
                    if (not handled and m.get("type") in ("chat", "channel_chat")
                            and isinstance(m.get("text"), str)):
                        raw_go = m["text"].strip()
                        low_go = raw_go.lower()
                        if low_go in (".hub", "/hub"):
                            go_command = "hall"
                        elif low_go in (".home", "/home"):
                            go_command = "home"
                        elif low_go in (".go", "/go", ".goto", "/goto", ".join", "/join"):
                            go_command = ""
                        elif low_go.startswith((".go ", "/go ", ".goto ", "/goto ",
                                                 ".join ", "/join ")):
                            go_command = raw_go.split(None, 1)[1].strip()
                            if (len(go_command) >= 2 and go_command[0] == go_command[-1]
                                    and go_command[0] in "\"'"):
                                go_command = go_command[1:-1].strip()
                    if go_command is not None:
                        realm = session.get("realm") or last_realm
                        target_realm = None
                        label = None
                        text = None
                        if not go_command:
                            text = "Use .go <realm name>"
                        else:
                            target_realm, label, _kind = resolve_realm_query(
                                session, go_command)
                        if target_realm is None:
                            if go_command:
                                if request_dimension_lookup(go_command, "go") is None:
                                    text = f"Unknown realm: {go_command}"
                        else:
                            join = {"type": "join", "realm": target_realm}
                            upstream = json.dumps(join, separators=(",", ":")).encode()
                            send_upstream(struct.pack(">I", len(upstream)) + upstream)
                            record("P>S", upstream)
                            text = f"Joining {label}"
                            log(f".go {go_command!r} -> join {target_realm} ({label})")
                        if text is not None:
                            for reply in drop_replies(text, session.get("player"), realm,
                                                      session.get("look")):
                                data = json.dumps(reply, separators=(",", ":")).encode()
                                send_client(src, struct.pack(">I", len(data)) + data)
                                record("S>C", data)
                                log(f"cheat reply {reply['type']}: {text}")
                        handled = True
                    realm_command = None
                    if (not handled and m.get("type") in ("chat", "channel_chat")
                            and isinstance(m.get("text"), str)):
                        realm_parts = m["text"].strip().split(None, 1)
                        if realm_parts and realm_parts[0].lower() in (
                                ".realm", "/realm", ".dimension", "/dimension"):
                            realm_command = realm_parts[1].strip() if len(realm_parts) == 2 else ""
                            if (len(realm_command) >= 2
                                    and realm_command[0] == realm_command[-1]
                                    and realm_command[0] in "\"'"):
                                realm_command = realm_command[1:-1].strip()
                    if realm_command is not None:
                        realm = session.get("realm") or last_realm
                        text = None
                        if not realm_command:
                            text = realm_info_text(realm, session.get("player"),
                                                   session.get("dimensions"),
                                                   session.get("players_by_name"))
                        else:
                            target_realm, label, kind = resolve_realm_query(
                                session, realm_command)
                            if target_realm is None:
                                if request_dimension_lookup(realm_command, "realm") is None:
                                    text = f"Unknown player: {realm_command}"
                            else:
                                join = {"type": "join", "realm": target_realm}
                                upstream = json.dumps(join, separators=(",", ":")).encode()
                                send_upstream(struct.pack(">I", len(upstream)) + upstream)
                                record("P>S", upstream)
                                if kind == "player":
                                    text = f"Joining {label}'s realm"
                                else:
                                    text = f"Joining {label}"
                                log(f".realm {label} -> join {target_realm}")
                        if text is not None:
                            for reply in drop_replies(text, session.get("player"), realm,
                                                      session.get("look")):
                                data = json.dumps(reply, separators=(",", ":")).encode()
                                send_client(src, struct.pack(">I", len(data)) + data)
                                record("S>C", data)
                                log(f"cheat reply {reply['type']}: {text}")
                        handled = True
                    random_cmd = (not handled and m.get("type") in ("chat", "channel_chat")
                                  and isinstance(m.get("text"), str)
                                  and m["text"].strip().lower() in (".random", "/random"))
                    if random_cmd:
                        realm = session.get("realm") or last_realm
                        keys = [key for key in (session.get("realm_list") or [])
                                if isinstance(key, str) and key]
                        current_key = (realm.get("key")
                                       if isinstance(realm, dict)
                                       and realm.get("kind") == "dimension" else None)
                        candidates = [key for key in keys if key != current_key] or keys
                        if not candidates:
                            text = "No realms in the realm list yet."
                        else:
                            key = random.choice(candidates)
                            dims = session.get("dimensions") or {}
                            entry = dims.get(key) if isinstance(dims, dict) else None
                            label = (entry.get("title")
                                     if isinstance(entry, dict) and entry.get("title")
                                     else key)
                            target_realm = {"kind": "dimension", "key": key}
                            join = {"type": "join", "realm": target_realm}
                            upstream = json.dumps(join, separators=(",", ":")).encode()
                            send_upstream(struct.pack(">I", len(upstream)) + upstream)
                            record("P>S", upstream)
                            text = f"Joining {label}"
                            log(f".random picked {key} ({label}) -> join {target_realm}")
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"cheat reply {reply['type']}: {text}")
                        handled = True
                    ignore_cmd = (parse_ignore_command(m.get("text"))
                                  if not handled and m.get("type") in ("chat", "channel_chat")
                                  else None)
                    if ignore_cmd is not None:
                        realm = session.get("realm") or last_realm
                        action, target = ignore_cmd
                        if action == "list":
                            if IGNORED_USERS:
                                text = "Ignored users: " + ", ".join(sorted(IGNORED_USERS))
                            else:
                                text = "Ignored users: none"
                        elif action == "add":
                            key = target.casefold()
                            if key in IGNORED_USERS:
                                text = f"Already ignoring {target}"
                            else:
                                IGNORED_USERS.add(key)
                                saved = save_ignored_users()
                                text = f"Ignoring {target} (chat text will show as <blocked>)"
                                if not saved:
                                    text += " [could not save ignored-users.json]"
                                log(f".ignore add {key!r} saved={saved}")
                        else:
                            key = target.casefold()
                            if key not in IGNORED_USERS:
                                text = f"Not ignoring {target}"
                            else:
                                IGNORED_USERS.discard(key)
                                saved = save_ignored_users()
                                text = f"No longer ignoring {target}"
                                if not saved:
                                    text += " [could not save ignored-users.json]"
                                log(f".ignore remove {key!r} saved={saved}")
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"cheat reply {reply['type']}: {text}")
                        handled = True
                    clone_parts = (m["text"].strip().split(None, 1)
                                   if not handled and m.get("type") in ("chat", "channel_chat")
                                   and isinstance(m.get("text"), str) else None)
                    if (clone_parts and clone_parts[0].lower() in (".clone", "/clone")):
                        realm = session.get("realm") or last_realm
                        query = clone_parts[1].strip() if len(clone_parts) == 2 else ""
                        if not query:
                            text = "Use .clone <player>"
                        else:
                            known = session.get("players_by_name") or {}
                            key = query.casefold()
                            target = known.get(key)
                            if target is None:
                                matches = {entry["id"]: entry for name_key, entry in known.items()
                                           if name_key.startswith(key)
                                           and isinstance(entry, dict) and entry.get("name")}
                                target = next(iter(matches.values())) if len(matches) == 1 else None
                            if not isinstance(target, dict) or not isinstance(target.get("id"), str):
                                text = f"Unknown player: {query}"
                            else:
                                label = target.get("name") or query
                                outfit = (session.get("outfits_by_id") or {}).get(target["id"])
                                armor = armor_from_outfit(outfit)
                                if armor is None:
                                    text = f"No outfit seen for {label} yet."
                                else:
                                    save = decode_save_pages(save_pages, save_total)
                                    if save is None or not isinstance(save.get("inventory"), dict):
                                        text = "No complete save data received yet."
                                    else:
                                        save["inventory"]["armor"] = armor
                                        own = session.get("player") or {}
                                        own_id = own.get("id")
                                        if not isinstance(own_id, str) or not own_id:
                                            text = "No player id received yet."
                                        else:
                                            PENDING_CLONE_SAVES[own_id] = save
                                            text = f"Cloning {label}'s armor (reconnecting...)"
                                            log(f".clone {label}: queued save armor={armor}; "
                                                f"forcing local client reconnect")
                                            # Mid-session `progress` frames are ignored by
                                            # the 1207 client; reconnect so the next login
                                            # progress batch carries the cloned armor.
                                            session["clone_reconnect"] = True
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"cheat reply {reply['type']}: {text}")
                        if session.pop("clone_reconnect", False):
                            session["client_gone"] = True
                            time.sleep(0.1)
                            old_up = session.get("upstream_sock")
                            for sock in (src, old_up):
                                try:
                                    if sock:
                                        sock.shutdown(socket.SHUT_RDWR)
                                except Exception:
                                    pass
                        handled = True
                    setslot_parts = (m["text"].strip().split(None, 2)
                                     if not handled and m.get("type") in ("chat", "channel_chat")
                                     and isinstance(m.get("text"), str) else None)
                    if (setslot_parts and setslot_parts[0].lower() in (".setslot", "/setslot")):
                        realm = session.get("realm") or last_realm
                        if len(setslot_parts) != 3:
                            text = "Use .setslot <slot> <item|clear>"
                        else:
                            slot_token, item_token = setslot_parts[1], setslot_parts[2].strip()
                            clear = item_token.casefold() in ("clear", "none", "empty", "off")
                            item_id, data = 0, 0
                            spec = None if clear else parse_item_spec(item_token)
                            if not clear and spec is None:
                                text = f"Unknown item: {item_token}"
                            else:
                                if spec is not None:
                                    item_id, data = spec
                                save = decode_save_pages(save_pages, save_total)
                                if save is None or not isinstance(save.get("inventory"), dict):
                                    text = "No complete save data received yet."
                                else:
                                    canonical = set_inventory_slot(
                                        save["inventory"], slot_token, item_id, data, clear)
                                    if canonical is None:
                                        text = (f"Unknown slot: {slot_token}"
                                                if canonical_slot(slot_token) is None
                                                else "No selected main slot.")
                                    else:
                                        own = session.get("player") or {}
                                        own_id = own.get("id")
                                        if not isinstance(own_id, str) or not own_id:
                                            text = "No player id received yet."
                                        else:
                                            PENDING_CLONE_SAVES[own_id] = save
                                            if clear:
                                                text = (f"Cleared {canonical} slot "
                                                        "(reconnecting...)")
                                            else:
                                                label = item_label(item_id, data)
                                                suffix = f":{data}" if data else ""
                                                text = (f"Set {canonical} slot to {label} "
                                                        f"({item_id}{suffix}) (reconnecting...)")
                                            log(f".setslot {canonical}: queued save "
                                                f"item={item_id}:{data} clear={clear}; "
                                                "forcing local client reconnect")
                                            session["clone_reconnect"] = True
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            log(f"cheat reply {reply['type']}: {text}")
                        if session.pop("clone_reconnect", False):
                            session["client_gone"] = True
                            time.sleep(0.1)
                            old_up = session.get("upstream_sock")
                            for sock in (src, old_up):
                                try:
                                    if sock:
                                        sock.shutdown(socket.SHUT_RDWR)
                                except Exception:
                                    pass
                        handled = True
                    help_cmd = (not handled and m.get("type") in ("chat", "channel_chat")
                                and isinstance(m.get("text"), str)
                                and m["text"].strip().lower() in (".help", "/help"))
                    if help_cmd:
                        realm = session.get("realm") or last_realm
                        lines = (
                            "Commands: /give <item> [count] (/g alias), /d|/drop <item> [count], /id, "
                            "/s <mob|id>, /ct, /dupe [count], /setslot <1-13|slot> <item|clear>",
                            "World/player: /go|/goto|/join <realm|player>, /hub, /home, "
                            "/realm|/dimension [realm|player], /random, /seed, /hub-template "
                            "[status|on|off|new|snapshot|load|reload|save|clear|path], "
                            "/spawn, /tp <x> <y> <z>, "
                            "/tpa <player>, /tpaccept [player], /tpdeny [player], "
                            "/time set <day|noon|night|midnight|number>, /time add <n>, "
                            "/day, /day-on, /day-off, /night, /fly, /speed <1-5>, "
                            "/c, /creative, /survival, "
                            "/spectator, /godmode (/god alias), /heal, /gold <n>",
                            "Other: /ignore <user>, /unignore <user>, /clone <player>, "
                            "/reconnect, /help. Vanilla commands: //<command>",
                        )
                        for line in lines:
                            for reply in drop_replies(line, session.get("player"), realm,
                                                      session.get("look")):
                                data = json.dumps(reply, separators=(",", ":")).encode()
                                send_client(src, struct.pack(">I", len(data)) + data)
                                record("S>C", data)
                        log(f"help: {len(lines)} lines")
                        handled = True
                    speed_cmd = (not handled and m.get("type") in ("chat", "channel_chat")
                                 and isinstance(m.get("text"), str)
                                 and m["text"].strip().split(None, 1)[0].lower()
                                 in (".speed", "/speed"))
                    if speed_cmd:
                        realm = session.get("realm") or last_realm
                        text = "Use /speed <1-5>."
                        for reply in drop_replies(text, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                        log(f"cheat reply: {text}")
                        handled = True
                    # Fail closed: dot and single-slash chat lines are our
                    # namespace, so they must never reach the server even when
                    # they do not parse. `//` belongs to the server's WorldEdit
                    # and is forwarded verbatim.
                    if (not handled and m.get("type") in ("chat", "channel_chat")
                            and isinstance(m.get("text"), str)
                            and m["text"].strip().startswith((".", "/"))
                            and not m["text"].strip().startswith("//")):
                        realm = session.get("realm") or last_realm
                        local = local_server_command(m["text"])
                        hint = (f"{local} is a local-server command." if local
                                else ("Unknown cheat command: /give <item>[:data] [count] (/g alias), "
                                      "/d /drop <item>[:data] [count], "
                                      "/id, /s <mob|id>, /ct, /dupe [count], /go|/goto|/join <realm>, /hub, "
                                      "/home, /realm|/dimension [realm|player], /random, /seed, /hub-template, "
                                      "/tpa <player>, /tpaccept, /tpdeny, "
                                      "/time set|add, /day, /day-on, /day-off, /night, "
                                      "/setslot <1-13|slot> <item|clear>, "
                                      "/ignore <user>, /unignore <user>, /clone <player>, "
                                      "/reconnect, /c, /creative, /survival, /fly, /speed, "
                                      "/godmode (/god alias), /heal, /spawn, /gold, /help"))
                        for reply in drop_replies(hint, session.get("player"), realm,
                                                  session.get("look")):
                            data = json.dumps(reply, separators=(",", ":")).encode()
                            send_client(src, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                        log(f"swallowed dot/slash command: {m['text'].strip()[:40]}")
                        handled = True
                if not TRANSPARENT and tag == "S>C":
                    try:
                        sm = json.loads(body)
                    except Exception:
                        sm = {}
                    if sm.get("type") == "painting_shared" \
                            and isinstance(sm.get("painting"), dict):
                        if record_painting(sm["painting"]):
                            draft = sm["painting"].get("draft")
                            title = draft.get("title", "") if isinstance(draft, dict) else ""
                            log(f"recorded painting: {title!r} by "
                                f"{sm['painting'].get('author', '')}")
                    if is_ignored_chat(sm):
                        sender = sm.get("from") or {}
                        label = sender.get("name") or sender.get("id") or "?"
                        if sm.get("text") != "<blocked>":
                            sm["text"] = "<blocked>"
                            body = json.dumps(sm, separators=(",", ":")).encode()
                            frame = struct.pack(">I", len(body)) + body
                            log(f"block chat from ignored {label!r} -> <blocked>")
                    if CT_IDS and sm.get("type") in ("ground_news", "ground_items",
                                                      "ground_dropped"):
                        ct_ids = set(CT_IDS)
                        if sm.get("type") == "ground_dropped":
                            if sm.get("id") in ct_ids:
                                handled = True
                                log(f"hide .ct ground_dropped {sm.get('id')}")
                        else:
                            changed = False
                            items = sm.get("items")
                            if isinstance(items, list):
                                kept = [item for item in items
                                        if not (isinstance(item, dict)
                                                and item.get("id") in ct_ids)]
                                if len(kept) != len(items):
                                    sm["items"] = kept
                                    changed = True
                            if sm.get("type") == "ground_news":
                                gone = sm.get("gone")
                                if isinstance(gone, list):
                                    kept_gone = [gid for gid in gone if gid not in ct_ids]
                                    if len(kept_gone) != len(gone):
                                        sm["gone"] = kept_gone
                                        changed = True
                            if changed:
                                if (sm.get("type") == "ground_news"
                                        and not sm.get("items") and not sm.get("gone")):
                                    handled = True
                                    log("hide .ct ground_news")
                                else:
                                    body = json.dumps(sm, separators=(",", ":")).encode()
                                    frame = struct.pack(">I", len(body)) + body
                                    log(f"filter .ct ground items: {sm.get('type')}")
                    if sm.get("type") in ("dimension_directory", "dimension_entries") \
                            and isinstance(sm.get("dimensions"), list):
                        dims = session.setdefault("dimensions", {})
                        if sm.get("type") == "dimension_directory":
                            keys = [entry.get("key") for entry in sm["dimensions"]
                                    if isinstance(entry, dict)
                                    and isinstance(entry.get("key"), str)
                                    and entry.get("key")]
                            if not session.get("realm_list"):
                                session["realm_list"] = keys
                        for entry in sm["dimensions"]:
                            if isinstance(entry, dict) and isinstance(entry.get("key"), str):
                                title = entry.get("title") if isinstance(entry.get("title"), str) else ""
                                dims[entry["key"]] = {"key": entry["key"], "title": title}
                                if entry.get("seed") is not None:
                                    session.setdefault("dimension_seeds", {})[entry["key"]] = {
                                        "seed": entry.get("seed"),
                                        "terrain": entry.get("terrain")}
                    elif sm.get("type") == "dimension_added" \
                            and isinstance(sm.get("dimension"), dict):
                        entry = sm["dimension"]
                        if isinstance(entry.get("key"), str):
                            title = entry.get("title") if isinstance(entry.get("title"), str) else ""
                            session.setdefault("dimensions", {})[entry["key"]] = {
                                "key": entry["key"], "title": title}
                            if entry.get("seed") is not None:
                                session.setdefault("dimension_seeds", {})[entry["key"]] = {
                                    "seed": entry.get("seed"),
                                    "terrain": entry.get("terrain")}
                    elif sm.get("type") == "realms" and isinstance(sm.get("dimensions"), list):
                        dims = session.setdefault("dimensions", {})
                        session["realm_list"] = [
                            key for key in sm["dimensions"]
                            if isinstance(key, str) and key]
                        for key in session["realm_list"]:
                            if key not in dims:
                                dims[key] = {"key": key, "title": ""}
                    if sm.get("type") == "dimension_entries":
                        pending_lookups = session.get("pending_dimension_lookups")
                        request_id = sm.get("request")
                        if (isinstance(pending_lookups, dict)
                                and type(request_id) is int):
                            lookup = pending_lookups.pop(request_id, None)
                            if isinstance(lookup, dict):
                                handled = True
                                query = lookup.get("query")
                                command_kind = lookup.get("command") or "realm"
                                target_realm, label, kind = resolve_realm_query(
                                    session, query)
                                if target_realm is None:
                                    if command_kind == "go":
                                        text = f"Unknown realm: {query}"
                                    else:
                                        text = f"Unknown player: {query}"
                                else:
                                    join = {"type": "join", "realm": target_realm}
                                    upstream = json.dumps(
                                        join, separators=(",", ":")).encode()
                                    send_upstream(struct.pack(">I", len(upstream)) + upstream)
                                    record("P>S", upstream)
                                    if command_kind == "realm" and kind == "player":
                                        text = f"Joining {label}'s realm"
                                    else:
                                        text = f"Joining {label}"
                                    log(f".{command_kind} {query!r} -> join "
                                        f"{target_realm} ({label})")
                                realm = session.get("realm") or last_realm
                                for reply in drop_replies(
                                        text, session.get("player"), realm,
                                        session.get("look")):
                                    send_packet_to_client(reply)
                                    log(f"cheat reply {reply['type']}: {text}")
                    if sm.get("type") in ("roster", "friends", "friends_page") \
                            and isinstance(sm.get("players"), list):
                        known = session.setdefault("players_by_name", {})
                        for player in sm["players"]:
                            if (isinstance(player, dict) and isinstance(player.get("id"), str)
                                    and isinstance(player.get("name"), str)):
                                entry = {"id": player["id"], "name": player["name"],
                                         "realm": player.get("realm")}
                                known[player["name"].casefold()] = entry
                                known[player["id"].casefold()] = entry
                    if sm.get("type") == "teleport_request" and isinstance(sm.get("from"), dict):
                        sender = sm["from"]
                        if isinstance(sender.get("id"), str):
                            entry = {"id": sender["id"],
                                     "name": sender.get("name") or sender["id"],
                                     "realm": sender.get("realm")}
                            pending = session.setdefault("teleport_requests", {})
                            pending.pop(sender["id"], None)
                            pending[sender["id"]] = entry
                            if isinstance(sender.get("name"), str):
                                known = session.setdefault("players_by_name", {})
                                known[sender["name"].casefold()] = entry
                                known[sender["id"].casefold()] = entry
                    if sm.get("type") == "outfits" and isinstance(sm.get("players"), list):
                        outfits = session.setdefault("outfits_by_id", {})
                        for entry in sm["players"]:
                            if (isinstance(entry, dict) and isinstance(entry.get("id"), str)
                                    and isinstance(entry.get("outfit"), dict)):
                                outfits[entry["id"]] = entry["outfit"]
                    if sm.get("type") == "clock":
                        session["clock_realm"] = sm.get("realm")
                        session["clock_lead"] = bool(sm.get("lead"))
                    if sm.get("type") == "clock" and isinstance(sm.get("clock"), dict):
                        raw_clock = dict(sm["clock"])
                        raw_time = raw_clock.get("time")
                        raw_ticks = raw_clock.get("ticks")
                        if isinstance(raw_time, (int, float)):
                            session["server_clock_time"] = float(raw_time)
                        if type(raw_ticks) is int:
                            session["server_clock_ticks"] = raw_ticks
                        update_clock_sample(session, raw_clock)
                        clock = raw_clock
                        changed = False
                        if (session.get("day_lock") and not day_lock_in_hall(session)
                                and isinstance(raw_time, (int, float))
                                and type(raw_ticks) is int):
                            target_time = session.get("day_lock_target_time")
                            if not isinstance(target_time, (int, float)):
                                target_time = day_target_time(raw_time)
                                session["day_lock_target_time"] = target_time
                            target_ticks = clock_ticks_for_time(session, target_time)
                            clock = dict(raw_clock)
                            clock["time"] = float(target_time)
                            clock["ticks"] = target_ticks
                            session["day_lock_target_ticks"] = target_ticks
                            if not session.get("clock_lead"):
                                session["clock_offset"] = float(target_time) - float(raw_time)
                                session["clock_tick_offset"] = target_ticks - raw_ticks
                            changed = True
                            session["day_lock_last_sent"] = time.monotonic()
                        else:
                            offset = float(session.get("clock_offset") or 0.0)
                            tick_offset = session.get("clock_tick_offset") or 0
                            if isinstance(raw_time, (int, float)) and offset:
                                clock = dict(raw_clock)
                                clock["time"] = float(raw_time) + offset
                                changed = True
                            if type(raw_ticks) is int and tick_offset:
                                if not changed:
                                    clock = dict(raw_clock)
                                clock["ticks"] = raw_ticks + int(tick_offset)
                                changed = True
                        if changed:
                            sm["clock"] = clock
                            body = json.dumps(sm, separators=(",", ":")).encode()
                            frame = struct.pack(">I", len(body)) + body
                            log(f"rewrite clock: {raw_time} -> {clock.get('time')} "
                                f"ticks {raw_ticks} -> {clock.get('ticks')} "
                                f"day_lock={bool(session.get('day_lock'))}")
                        session["clock"] = dict(clock)
                        if isinstance(clock.get("time"), (int, float)):
                            session["clock_time"] = float(clock["time"])
                        if type(clock.get("ticks")) is int:
                            session["clock_ticks"] = clock["ticks"]
                        session["clock_realm"] = sm.get("realm")
                        session["clock_lead"] = bool(sm.get("lead"))
                    if sm.get("type") == "pong" and type(sm.get("nonce")) is int:
                        pending = session.get("pending_pings") or []
                        if sm["nonce"] in pending:
                            pending.remove(sm["nonce"])
                    if sm.get("type") in ("poses_moving", "poses", "outfits", "wearing",
                                          "name_styles", "realm_props", "operator", "game_mode"):
                        keepalive_frames[sm["type"]] = body
                    if sm.get("type") == "joined" and isinstance(sm.get("realm"), dict) \
                            and sm["realm"].get("kind") != "hall":
                        session["hall_pending"] = False
                    if (sm.get("type") == "joined" and isinstance(sm.get("realm"), dict)
                            and sm["realm"].get("kind") == "hall"):
                        session["hall_spawn"] = None
                        session["hall_spawn_yaw"] = 0.0
                        session["hall_pending"] = True
                        session["hall_test_injected"] = False
                        session["hall_edits_sent"] = False
                        session["hall_realm"] = dict(sm["realm"])
                        session["hall_revision"] = int(sm.get("revision") or 0)
                        session["hall_template_snapshot_sent"] = False
                        session["hall_upstream_snapshot_partial"] = []
                        session["hall_upstream_snapshot_partial_frames"] = []
                    if (sm.get("type") == "block_snapshot_cells"
                            and isinstance(sm.get("realm"), dict)
                            and sm["realm"].get("kind") == "hall"):
                        try:
                            raw_cell = base64.b64decode(sm.get("cells") or "", validate=True)
                        except Exception:
                            raw_cell = b""
                        partial = session.setdefault("hall_upstream_snapshot_partial", [])
                        partial_frames = session.setdefault(
                            "hall_upstream_snapshot_partial_frames", [])
                        partial.append(raw_cell)
                        partial_frames.append(dict(sm))
                        if sm.get("complete"):
                            session["hall_upstream_snapshot_raw"] = b"".join(partial)
                            session["hall_upstream_snapshot_frames"] = list(partial_frames)
                            session["hall_upstream_snapshot_partial"] = []
                            session["hall_upstream_snapshot_partial_frames"] = []
                        template = hub_template_active()
                        if template is not None:
                            if not session.get("hall_template_snapshot_sent"):
                                revision = max(int(session.get("hall_revision") or 0),
                                               int(template.revision or 0))
                                session["hall_template_snapshot_sent"] = True
                                for page in template.snapshot_pages(sm["realm"], revision=revision):
                                    data = json.dumps(page, separators=(",", ":")).encode()
                                    send_client(dst, struct.pack(">I", len(data)) + data)
                                    record("S>C", data)
                                log(f"hub template: sent snapshot on upstream trigger "
                                    f"({len(template.cells)} cells)")
                            handled = True
                            log(f"hub template: suppressed upstream hall snapshot "
                                f"(complete={bool(sm.get('complete'))})")
                    if (sm.get("type") == "blocks_changed"
                            and isinstance(sm.get("realm"), dict)
                            and sm["realm"].get("kind") == "hall"
                            and hub_template_active() is not None):
                        handled = True
                        log("hub template: suppressed upstream hall blocks_changed")
                    if (sm.get("type") == "blocks_rejected"
                            and isinstance(sm.get("realm"), dict)
                            and sm["realm"].get("kind") == "hall"
                            and hub_template_active() is not None):
                        handled = True
                        log("hub template: suppressed upstream hall blocks_rejected")
                    if (sm.get("type") == "realm_props"
                            and isinstance(sm.get("realm"), dict)
                            and sm["realm"].get("kind") == "hall"):
                        template = hub_template_active()
                        if template is not None and template.hide_props:
                            handled = True
                            log("hub template: suppressed upstream hall realm_props")
                    if (HALL_SNAPSHOT
                            and sm.get("type") == "block_snapshot_cells"
                            and isinstance(sm.get("realm"), dict)
                            and sm["realm"].get("kind") == "hall"
                            and hub_template_active() is None
                            and not session.get("hall_test_injected")):
                        spawn = session.get("hall_spawn") or last_pose
                        yaw = session.get("hall_spawn_yaw", last_yaw)
                        cells = test_area_cells(spawn, yaw)
                        if cells:
                            extra = {"type": "block_snapshot_cells",
                                     "realm": sm["realm"],
                                     "revision": sm.get("revision", 0),
                                     "cells": base64.b64encode(cells).decode("ascii"),
                                     "complete": False}
                            data = json.dumps(extra, separators=(",", ":")).encode()
                            send_client(dst, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            session["hall_test_injected"] = True
                            log(f"hall test area: {len(cells) // 7} blocks, "
                                f"spawn {spawn} yaw {yaw:.2f}")
                    if sm.get("type") == "progress_rejected":
                        # The play profile's checkpoint is not accepted upstream.
                        # Answer with progress_saved and keep every subsequent
                        # autosave local (dropped + acked in the C>S pump).
                        session["save_rejected"] = True
                        ack = {"type": "progress_saved"}
                        data = json.dumps(ack, separators=(",", ":")).encode()
                        send_client(dst, struct.pack(">I", len(data)) + data)
                        record("S>C", data)
                        if not session.get("save_notice_sent"):
                            session["save_notice_sent"] = True
                            notice = {"type": "error",
                                      "message": "Save rejected by the server; progress is local only."}
                            ndata = json.dumps(notice, separators=(",", ":")).encode()
                            send_client(dst, struct.pack(">I", len(ndata)) + ndata)
                            record("S>C", ndata)
                        log(f"rewrite progress_rejected -> progress_saved: {sm.get('reason')!r}")
                        handled = True
                    if (sm.get("type") == "join_leave"
                            and sm.get("joined") and sm.get("first")
                            and isinstance(sm.get("name"), str) and sm["name"]):
                        joining = sm["name"].strip()
                        own = session.get("player") or {}
                        own_name = own.get("name")
                        if (joining and session.get("ingame")
                                and not (isinstance(own_name, str)
                                         and own_name.casefold() == joining.casefold())):
                            welcomed = session.setdefault("welcomed_first_joins", set())
                            key = joining.casefold()
                            if key not in welcomed:
                                welcomed.add(key)
                                chat = {"type": "channel_chat",
                                        "text": f"Welcome, {joining}!",
                                        "global": True}
                                if type(session.get("look")) is int:
                                    chat["look"] = session["look"]
                                payload = json.dumps(chat, separators=(",", ":")).encode()
                                send_upstream(struct.pack(">I", len(payload)) + payload)
                                record("P>S", payload)
                                log(f"first-join welcome: {joining!r}")
                    if (JOIN_NOTICE != "off" and sm.get("type") == "join_leave"
                            and isinstance(sm.get("name"), str) and sm["name"]):
                        own = session.get("player") or {}
                        # The official server often sends the same presence event
                        # twice: first without `realm` ("left the server") and a
                        # millisecond later with the realm ("left the Hall").
                        # Collapse that pair so the client prints one line.
                        key = (sm["name"].casefold(), bool(sm.get("joined")))
                        now = time.monotonic()
                        seen = session.setdefault("join_leave_seen", {})
                        previous = seen.get(key)
                        if previous is not None and now - previous < 1.0:
                            log(f"drop duplicate join_leave for {sm['name']} "
                                f"joined={bool(sm.get('joined'))}")
                            continue
                        if len(seen) > 128:
                            for old_key, stamp in list(seen.items()):
                                if now - stamp > 60:
                                    del seen[old_key]
                        seen[key] = now
                        text = join_leave_text(sm, own.get("id"))
                        if JOIN_NOTICE == "supporter":
                            # Unverified shape: supporter_chat is only known by name
                            # from the protocol type table.
                            sm = {"type": "supporter_chat",
                                  "from": {"id": "f" * 32, "name": "",
                                           "realm": {"kind": "hall"}},
                                  "text": text, "global": True}
                        elif JOIN_NOTICE == "error":
                            # The client prints error.message as a plain chat line:
                            # no head, no sender, no '>>'. Safe in-game, which is
                            # the only state a join notice is ever received in.
                            sm = {"type": "error", "message": text}
                        else:
                            sm = {"type": "styled_chat",
                                  "from": {"id": "f" * 32, "name": "",
                                           "realm": {"kind": "hall"}},
                                  "text": text, "global": True, "style": "plain"}
                        body = json.dumps(sm, separators=(",", ":")).encode()
                        frame = struct.pack(">I", len(body)) + body
                        if session.get("joined_at") is None:
                            # Not in a world (title screen / still joining): drop it
                            # for good, never queue it for later.
                            handled = True
                            log(f"drop join_leave while not in-game: {text}")
                        elif not session.get("notice_open"):
                            session.setdefault("notice_queue", []).append(frame)
                            handled = True
                            log(f"queue join_leave -> {sm['type']}: {text}")
                        else:
                            log(f"rewrite join_leave -> {sm['type']}: {text}")
                    if sm.get("type") == "death_notice" and isinstance(sm.get("victim"), dict):
                        victim = sm["victim"]
                        cause = sm.get("cause") if isinstance(sm.get("cause"), str) else "unknown causes"
                        name = victim.get("name") if isinstance(victim.get("name"), str) else "Player"
                        text = (f"{name} was slain by {cause}"
                                if cause in ("skeleton", "peeper", "skull")
                                else f"{name} died ({cause})")
                        own = session.get("player") or {}
                        if own.get("id") and victim.get("id") == own.get("id"):
                            # The dying client prints its own line from the kill it
                            # simulated; a second notice would mirror it.
                            handled = True
                            log("drop death_notice for the victim")
                        else:
                            sm = {"type": "error", "message": text}
                            body = json.dumps(sm, separators=(",", ":")).encode()
                            frame = struct.pack(">I", len(body)) + body
                            if session.get("joined_at") is None:
                                handled = True
                                log(f"drop death_notice while not in-game: {text}")
                            elif not session.get("notice_open"):
                                session.setdefault("notice_queue", []).append(frame)
                                handled = True
                                log(f"queue death_notice -> error: {text}")
                            else:
                                log(f"rewrite death_notice -> error: {text}")
                    if sm.get("type") == "welcome" and isinstance(sm.get("player"), dict):
                        session["welcome_body"] = bytes(body)
                        own_id = sm["player"].get("id")
                        session["player"] = {"id": sm["player"].get("id"),
                                             "name": sm["player"].get("name", "")}
                        if isinstance(sm["player"].get("realm"), dict):
                            session["realm"] = sm["player"]["realm"]
                        if sm.get("home_seed") is not None:
                            session["home_seed"] = sm.get("home_seed")
                        if isinstance(sm.get("home_terrain"), int):
                            session["home_terrain"] = sm["home_terrain"]
                        if isinstance(sm.get("reconnect"), str):
                            session["reconnect_token"] = sm["reconnect"]
                        if session.get("reconnecting"):
                            join = session.get("last_join") or {
                                "type": "join",
                                "realm": session.get("realm") or {"kind": "hall"}}
                            payload = json.dumps(join, separators=(",", ":")).encode()
                            try:
                                with upstream_write_lock:
                                    src.sendall(struct.pack(">I", len(payload)) + payload)
                                record("P>S", payload)
                                session["reconnect_join_sent"] = True
                                log(f"reconnect: replaying join {join.get('realm')}")
                            except Exception as exc:
                                log(f"reconnect join write failed: {exc!r}")
                    if sm.get("type") == "error" and session.get("reconnecting"):
                        message = sm.get("message")
                        if (session.get("reconnect_join_sent")
                                and not session.get("reconnect_fallback")):
                            session["reconnect_fallback"] = True
                            fallback = {"type": "join", "realm": {"kind": "hall"}}
                            session["last_join"] = fallback
                            payload = json.dumps(fallback, separators=(",", ":")).encode()
                            try:
                                with upstream_write_lock:
                                    src.sendall(struct.pack(">I", len(payload)) + payload)
                                record("P>S", payload)
                                log(f"reconnect join rejected ({message!r}); falling back to hall")
                            except Exception as exc:
                                log(f"reconnect fallback join write failed: {exc!r}")
                        else:
                            log(f"reconnect rejected ({message!r}); retrying")
                            session["reconnecting"] = False
                            session["reconnect_next"] = 0.0
                            handled = True
                            try:
                                src.shutdown(socket.SHUT_RDWR)
                            except Exception:
                                pass
                    if sm.get("type") == "joined" and isinstance(sm.get("realm"), dict):
                        session["realm"] = sm["realm"]
                        session["world_seed"] = sm.get("seed")
                        session["world_terrain"] = sm.get("terrain")
                        session["clock_offset"] = 0.0
                        session["clock_tick_offset"] = 0
                        session["clock_slope"] = None
                        session["clock_ticks"] = None
                        session["clock_sample_time"] = None
                        session["clock_sample_ticks"] = None
                        if session.get("day_lock"):
                            session.pop("day_lock_target_time", None)
                            session.pop("day_lock_target_ticks", None)
                            session["day_lock_last_sent"] = None
                        session["ingame"] = True
                        session["joined_at"] = None
                        session["notice_open"] = False
                        session["awaiting_pose"] = True
                        previous = session.pop("notice_timer", None)
                        if previous is not None:
                            previous.cancel()
                        if session.get("reconnecting"):
                            session["reconnecting"] = False
                            session["reconnect_join_sent"] = False
                            session["reconnect_fallback"] = False
                            session["ghost"] = False
                            session.pop("reconnect_next", None)
                            handled = True
                            log("upstream reconnected; relay resumed")
                            for reply in drop_replies("Reconnected!",
                                                      session.get("player"),
                                                      session.get("realm"),
                                                      session.get("look")):
                                data = json.dumps(reply, separators=(",", ":")).encode()
                                if send_to_client(struct.pack(">I", len(data)) + data):
                                    record("S>C", data)
                                    log(f"cheat reply {reply['type']}: Reconnected!")
                    elif sm.get("type") in ("leaving", "moderated"):
                        if (GHOST_KEEPALIVE and session.get("ingame")
                                and not session.get("client_gone")):
                            enter_ghost(f"suppressed server {sm.get('type')}")
                            try:
                                src.shutdown(socket.SHUT_RDWR)
                            except Exception:
                                pass
                            handled = True
                        else:
                            leave_world()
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
                    # A synthetic .g creative_stack that the live server rejects:
                    # suppress the raw error, drop the requested stack at the
                    # player's feet, and remember the item id so later .g calls
                    # take the direct drop path without a rejected request.
                    if (not handled and not session.get("reconnecting")
                            and sm.get("type") == "error"
                            and isinstance(sm.get("message"), str)
                            and "unavailable in live creative mode" in sm["message"]):
                        pending_gives = session.get("pending_gives") or []
                        now = time.monotonic()
                        while pending_gives and now - pending_gives[0].get("at", 0.0) > 5.0:
                            pending_gives.pop(0)
                        if pending_gives:
                            pending_give = pending_gives.pop(0)
                            item_id = pending_give.get("item")
                            item_data = pending_give.get("data", 0)
                            item_extra = pending_give.get("extra") or {}
                            count = pending_give.get("count", 1)
                            name = item_label(item_id, item_data, item_extra)
                            realm = pending_give.get("realm") or session.get("realm") or last_realm
                            pose = list(pending_give.get("pose") or [0.0, 0.0, 0.0])
                            refused_ids = session.setdefault("give_refused_ids", set())
                            if isinstance(item_id, int):
                                refused_ids.add(item_id)
                            max_stack = item_max_stack(item_id)
                            count = min(count, max_stack)
                            if DROP_UPSTREAM:
                                item = {"id": next_drop_id(),
                                        "stack": make_stack(item_id, count, item_data,
                                                            item_extra),
                                        "p": pose, "v": [0.0, 0.0, 0.0],
                                        "delay": 1.6, "held": True}
                                if max_stack > 1:
                                    item["max"] = max_stack
                                upstream = json.dumps({"type": "throw_ground_item",
                                                       "realm": realm, "item": item},
                                                      separators=(",", ":")).encode()
                                try:
                                    with upstream_write_lock:
                                        src.sendall(struct.pack(">I", len(upstream)) + upstream)
                                    record("P>S", upstream)
                                    log(f"give fallback: server refused item={item_id}; "
                                        f"dropped at {pose} instead")
                                except Exception as exc:
                                    log(f"give fallback drop send failed: {exc!r}")
                            text = f"Dropped {count} {name} at your feet (give refused)"
                            for reply in drop_replies(text,
                                                      pending_give.get("player") or session.get("player"),
                                                      realm, session.get("look")):
                                data = json.dumps(reply, separators=(",", ":")).encode()
                                send_client(dst, struct.pack(">I", len(data)) + data)
                                record("S>C", data)
                                log(f"cheat reply {reply['type']}: {text}")
                            handled = True
                    if session.get("reconnecting"):
                        handled = True
                    if (not TRANSPARENT and tag == "S>C" and not handled
                            and sm.get("type") == "progress"):
                        own = session.get("player") or {}
                        own_id = own.get("id")
                        if isinstance(own_id, str) and own_id in PENDING_CLONE_SAVES:
                            idx, total = sm.get("index"), sm.get("total")
                            if type(idx) is int and type(total) is int and total > 0 \
                                    and 0 <= idx < total:
                                state = session.setdefault(
                                    "login_progress", {"total": total, "pages": set()})
                                if state["total"] != total:
                                    state["total"] = total
                                    state["pages"] = set()
                                state["pages"].add(idx)
                                handled = True
                                if len(state["pages"]) == total:
                                    pending_save = PENDING_CLONE_SAVES.pop(own_id, None)
                                    session.pop("login_progress", None)
                                    frames = (encode_progress_frames(pending_save)
                                              if pending_save is not None else [])
                                    for progress_frame in frames:
                                        send_client(dst, struct.pack(">I", len(progress_frame))
                                                    + progress_frame)
                                        record("S>C", progress_frame)
                                    log(f"clone: applied pending save for "
                                        f"{own.get('name') or own_id} in "
                                        f"{len(frames)} progress page(s)")
                if not handled:
                    if tag == "S>C":
                        send_client(dst, frame)
                    else:
                        send_upstream(frame)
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
                            log("inject operator true")
                        if INJECT_SUPPORTER and own_id and sm.get("type") == "welcome":
                            for item in ({"type": "name_styles", "players": [{"id": own_id, "style": "gold"}]},
                                         {"type": "wearing", "players": [{"id": own_id, "cape": "gold"}]}):
                                cosmetic = json.dumps(item, separators=(",", ":")).encode()
                                send_client(dst, struct.pack(">I", len(cosmetic)) + cosmetic)
                                record("S>C", cosmetic)
                            log("inject local supporter appearance")
                    if (not TRANSPARENT and tag == "S>C"
                            and session.get("day_lock") and not day_lock_in_hall(session)
                            and session.get("ingame")
                            and isinstance(session.get("day_lock_target_time"), (int, float))
                            and isinstance(session.get("clock_realm"), dict)):
                        now = time.monotonic()
                        last_sent = session.get("day_lock_last_sent")
                        if (not isinstance(last_sent, (int, float))
                                or now - last_sent >= DAY_LOCK_INTERVAL):
                            target_time = float(session["day_lock_target_time"])
                            target_ticks = clock_ticks_for_time(session, target_time)
                            clock = dict(session.get("clock") or {
                                "time": target_time, "sky": 0, "left": 0.0,
                                "spell": False, "spell_left": 0.0})
                            clock["time"] = target_time
                            clock["ticks"] = target_ticks
                            session["day_lock_target_ticks"] = target_ticks
                            packet = {
                                "type": "clock",
                                "realm": session.get("clock_realm"),
                                "lead": bool(session.get("clock_lead", False)),
                                "clock": clock,
                                "snap": True,
                            }
                            data = json.dumps(packet, separators=(",", ":")).encode()
                            send_client(dst, struct.pack(">I", len(data)) + data)
                            record("S>C", data)
                            session["clock"] = clock
                            session["clock_time"] = target_time
                            session["clock_ticks"] = target_ticks
                            session["day_lock_last_sent"] = now
                    if (session.get("ghost") and not session.get("reconnecting")
                            and tag == "S>C"):
                        session["reconnecting"] = False
                        try:
                            src.close()
                        except Exception:
                            pass
                        new_src = run_ghost_loop()
                        if new_src is not None:
                            src = new_src
                            buf = b""
                            break
                        return
    except Exception as e:
        log(f"{tag} end {e!r}")
    finally:
        if tag == "C>S":
            session["ct_stop"] = True
            event = session.pop("ct_stop_event", None)
            if event is not None:
                event.set()
        try: dst.shutdown(socket.SHUT_WR)
        except Exception: pass


def connect_upstream():
    """Open a fresh upstream connection (TLS to the official server by default)."""
    if SPLIT_SPECTATOR and PRIVATE_UPSTREAM:
        return socket.create_connection(private_endpoint(PRIVATE_UPSTREAM), timeout=10)
    ctx = ssl.create_default_context()
    up = socket.create_connection(UPSTREAM, timeout=10)
    up = ctx.wrap_socket(up, server_hostname=UPSTREAM[0])
    up.settimeout(None)
    return up


def handle(c, a):
    log(f"accept {a}")
    up = None
    session = {}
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
        session = {"upstream_sock": up, "reconnect_upstream": connect_upstream,
                   "day_lock": True}
        t1 = threading.Thread(target=pump, args=(c, up, "C>S", spectator, session), daemon=True)
        t2 = threading.Thread(target=pump, args=(up, c, "S>C", spectator, session), daemon=True)
        t1.start(); t2.start()
        if not TRANSPARENT:
            start_owner_warning_poller(session, c)
        t1.join(); t2.join()
    except Exception as e:
        log(f"handle error {e!r}")
    finally:
        stop = session.get("owner_warning_stop")
        if stop is not None:
            stop.set()
        for s in (c, up, session.get("upstream_sock")):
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

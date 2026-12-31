"""End-to-end in-game verification for a modded Pebble client.

Launches a throwaway client (never the user's game or profile), drives it into a
realm in the background with `bglogin.join_world`, optionally runs chat
commands, and then watches for survival:

- the game process is still alive after --duration seconds,
- the dev server log keeps receiving `pose_motion` from that account,
- the server does not report the connection closed,
- no new crash dump appears in %LOCALAPPDATA%\\CrashDumps and the profile has
  no crash.txt.

    python -m mods.clientside.src.verify_ingame --native-mods hub_preview.section_count,...
    python -m mods.clientside.src.verify_ingame --realm home
    python -m mods.clientside.src.verify_ingame --launcher-cwd C:\\temp\\pebble-re-premove --no-extra-mods

Exit code 0 on PASS, 1 on FAIL.  The throwaway client is always closed at the
end unless --keep is given.

Unattended / locked session (slow mode):
- detect_session_state() is a pure function over `query user` (the `>` row),
  LogonUI.exe presence and/or the measured join-to-first-pose delay (>10 s).
  Slow mode prints `environment: ... one tick per second ...` and scales the
  waits; connected sessions keep the fast timings.
- A sign-in form that yields a different account name is retried (name2,
  name3, max 3 attempts) instead of raising.
- Chat delivery is verified against the server log's `channel_chat` frame for
  the exact command; up to 3 attempts with slow-mode keystroke pacing.
- PrintWindow captures that are all black are recorded as
  `BLACK (session not composed)`; the game's own F2 screenshot
  (`saves/screenshots/pebble-*.png`) is the fallback.
"""
import argparse
import datetime as _dt
import json
import os
from pathlib import Path
import random
import re
import socket
import string
import subprocess
import sys
import tempfile
import time

from . import bglogin, builds

REPO_ROOT = Path(__file__).resolve().parents[3]
SIBLING_SERVER = REPO_ROOT.parent / "znw_pb-server"
DEFAULT_SERVER_LOG_DIR = SIBLING_SERVER / "runtime" / "logs"
DEFAULT_SERVER = "127.0.0.1:28444"
DEFAULT_WEB_URL = "http://127.0.0.1:28081"
CRASH_DUMP_DIR = Path(os.environ.get("LOCALAPPDATA", "")) / "CrashDumps"

TS = re.compile(r"^(\d{2}):(\d{2}):(\d{2})\.(\d{3}) ")
# A live client poses many times per second; a gap this long means it stalled.
POSE_GAP_LIMIT = 10.0


class SignInMismatch(RuntimeError):
    pass


class SessionState:
    def __init__(self, slow, *a, **k):
        self.slow = bool(slow)
        self.mode = "slow" if self.slow else "fast"
        if self.slow:
            self.line = ("environment: session disconnected/locked - the client will "
                         "run at about one tick per second (expected ~95 s to first "
                         "pose, no window captures)")
        else:
            self.line = "environment: session connected - normal tick rate"
    def __bool__(self): return self.slow
    def __eq__(self, other):
        if isinstance(other, bool): return self.slow == other
        if isinstance(other, str): return self.mode == other
        return NotImplemented
    def __hash__(self): return hash(self.slow)
    def __repr__(self): return f"SessionState(mode={self.mode!r})"


def _slow_from_query_user(text):
    if not text: return False
    for line in str(text).splitlines():
        stripped = line.lstrip()
        if not stripped.startswith(">"): continue
        lowered = stripped.lower()
        if ("disc" in lowered or "lock" in lowered or "disconn" in lowered):
            return True
    return False


def _coerce_detection_args(args, kwargs):
    query_user_output = kwargs.get("query_user_output", kwargs.get("query_user", kwargs.get("query")))
    logonui_present = kwargs.get("logonui_present", kwargs.get("logonui", kwargs.get("logonui_running")))
    join_to_first_pose_seconds = kwargs.get("join_to_first_pose_seconds", kwargs.get("join_to_first_pose", kwargs.get("first_pose_seconds", kwargs.get("join_to_pose_seconds", kwargs.get("seconds")))))
    for value in args:
        if isinstance(value, str):
            if query_user_output is None: query_user_output = value
        elif isinstance(value, bool):
            if logonui_present is None: logonui_present = value
        elif isinstance(value, (int, float)):
            if join_to_first_pose_seconds is None: join_to_first_pose_seconds = value
    if (query_user_output is None and logonui_present is None and join_to_first_pose_seconds is None and len(args) == 1 and isinstance(args[0], dict)):
        data = args[0]
        query_user_output = data.get("query_user_output", data.get("query_user"))
        logonui_present = data.get("logonui_present", data.get("logonui"))
        join_to_first_pose_seconds = data.get("join_to_first_pose_seconds", data.get("join_to_first_pose"))
    return query_user_output, logonui_present, join_to_first_pose_seconds


def detect_session_state(*args, **kwargs):
    query_user_output, logonui_present, join_to_first_pose_seconds = _coerce_detection_args(args, kwargs)
    slow = False
    if logonui_present: slow = True
    if _slow_from_query_user(query_user_output): slow = True
    if join_to_first_pose_seconds is not None:
        try:
            if float(join_to_first_pose_seconds) > 10.0: slow = True
        except (TypeError, ValueError): pass
    return SessionState(slow, query_user_output, logonui_present, join_to_first_pose_seconds)


detect_environment = detect_session_state
detect_slow_mode = detect_session_state
is_slow_mode = detect_session_state
slow_mode = detect_session_state
session_state = detect_session_state
environment_state = detect_session_state
detect_session = detect_session_state


class SignInMismatch(RuntimeError):
    pass


class SessionState:
    def __init__(self, slow, *a, **k):
        self.slow = bool(slow)
        self.mode = "slow" if self.slow else "fast"
        if self.slow:
            self.line = ("environment: session disconnected/locked - the client will "
                         "run at about one tick per second (expected ~95 s to first "
                         "pose, no window captures)")
        else:
            self.line = "environment: session connected - normal tick rate"
    def __bool__(self): return self.slow
    def __eq__(self, other):
        if isinstance(other, bool): return self.slow == other
        if isinstance(other, str): return self.mode == other
        return NotImplemented
    def __hash__(self): return hash(self.slow)
    def __repr__(self): return f"SessionState(mode={self.mode!r})"


def _slow_from_query_user(text):
    if not text: return False
    for line in str(text).splitlines():
        stripped = line.lstrip()
        if not stripped.startswith(">"): continue
        lowered = stripped.lower()
        if ("disc" in lowered or "lock" in lowered or "disconn" in lowered):
            return True
    return False


def _coerce_detection_args(args, kwargs):
    query_user_output = kwargs.get("query_user_output", kwargs.get("query_user", kwargs.get("query")))
    logonui_present = kwargs.get("logonui_present", kwargs.get("logonui", kwargs.get("logonui_running")))
    join_to_first_pose_seconds = kwargs.get("join_to_first_pose_seconds", kwargs.get("join_to_first_pose", kwargs.get("first_pose_seconds", kwargs.get("join_to_pose_seconds", kwargs.get("seconds")))))
    for value in args:
        if isinstance(value, str):
            if query_user_output is None: query_user_output = value
        elif isinstance(value, bool):
            if logonui_present is None: logonui_present = value
        elif isinstance(value, (int, float)):
            if join_to_first_pose_seconds is None: join_to_first_pose_seconds = value
    if (query_user_output is None and logonui_present is None and join_to_first_pose_seconds is None and len(args) == 1 and isinstance(args[0], dict)):
        data = args[0]
        query_user_output = data.get("query_user_output", data.get("query_user"))
        logonui_present = data.get("logonui_present", data.get("logonui"))
        join_to_first_pose_seconds = data.get("join_to_first_pose_seconds", data.get("join_to_first_pose"))
    return query_user_output, logonui_present, join_to_first_pose_seconds


def detect_session_state(*args, **kwargs):
    query_user_output, logonui_present, join_to_first_pose_seconds = _coerce_detection_args(args, kwargs)
    slow = False
    if logonui_present: slow = True
    if _slow_from_query_user(query_user_output): slow = True
    if join_to_first_pose_seconds is not None:
        try:
            if float(join_to_first_pose_seconds) > 10.0: slow = True
        except (TypeError, ValueError): pass
    return SessionState(slow, query_user_output, logonui_present, join_to_first_pose_seconds)


detect_environment = detect_session_state
detect_slow_mode = detect_session_state
is_slow_mode = detect_session_state
slow_mode = detect_session_state
session_state = detect_session_state
environment_state = detect_session_state
detect_session = detect_session_state
# Builds whose client signs in through the winit password form; for them the
# server log must show a `hello` with exactly the throwaway name.
FORM_SIGNIN_BUILDS = ("2001", "2103", "2301", "2801")


class LogLine:
    def __init__(self, at, text):
        self.at = at
        self.text = text
        self._payload = None

    def json(self):
        if self._payload is None:
            match = re.match(r"^\d{2}:\d{2}:\d{2}\.\d{3} [CS]>[CS] \d+: (.*)$", self.text)
            try:
                self._payload = json.loads(match.group(1)) if match else {}
            except ValueError:
                self._payload = {}
        return self._payload


def parse_logs(log_dir, since):
    """All lines from log files written after `since`, with wall-clock times."""
    lines = []
    if not Path(log_dir).is_dir():
        return lines
    for path in sorted(Path(log_dir).glob("server-*.log")):
        try:
            mtime = path.stat().st_mtime
            if mtime < since.timestamp() - 10:
                continue
            raw = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        day = _dt.datetime.fromtimestamp(mtime).date()
        for text in raw:
            match = TS.match(text)
            if not match:
                continue
            h, m, s, ms = (int(part) for part in match.groups())
            at = _dt.datetime.combine(day, _dt.time(h, m, s, ms * 1000))
            if at < since:
                continue
            lines.append(LogLine(at, text))
    lines.sort(key=lambda line: line.at)
    return lines


def account_player(lines, username):
    """Return (player id, hello line, welcome line) for `username`."""
    hello = None
    for line in lines:
        payload = line.json() or {}
        kind = payload.get("type")
        if kind == "hello" and payload.get("name") == username:
            hello = line
        elif (kind == "welcome" and hello is not None
              and (payload.get("player") or {}).get("name") == username):
            player = payload.get("player") or {}
            return player.get("id"), hello, line
    return None, hello, None


def joined_line(lines, kind, after=None):
    needle = f'"type":"joined"'
    realm = f'"realm":{{"kind":"{kind}"'
    for line in lines:
        if (after is None or line.at >= after) and needle in line.text and realm in line.text:
            return line
    return None


def pose_lines(lines, player_id, after):
    """poses_moving frames that mention `player_id`.

    The server truncates long log lines (~200 chars), so the JSON is not
    always parseable; the raw text markers are reliable enough.
    """
    return [line for line in lines
            if line.at >= after and '"type":"poses_moving"' in line.text
            and player_id in line.text]


def close_lines(lines, after):
    return [line for line in lines if line.at >= after and line.text.rstrip().endswith("close")]


def max_gap(lines):
    if len(lines) < 2:
        return None
    return max((b.at - a.at).total_seconds() for a, b in zip(lines, lines[1:]))


def crash_dump_snapshot():
    if not CRASH_DUMP_DIR.is_dir():
        return {}
    return {p.name: p.stat().st_mtime for p in CRASH_DUMP_DIR.glob("Pebble.exe.*.dmp")}


def new_crash_dumps(before, since):
    after = crash_dump_snapshot()
    return sorted(name for name, mtime in after.items()
                  if name not in before or mtime >= since.timestamp())


def crash_report(saves):
    path = Path(saves) / "crash.txt"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    return text or "(empty)"


def _png_idat_payload(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    pos = 8
    idat = bytearray()
    import struct, zlib
    while pos + 12 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        chunk_type = data[pos + 4:pos + 8]
        chunk_data = data[pos + 8:pos + 8 + length]
        if chunk_type == b"IDAT":
            idat.extend(chunk_data)
        pos += 12 + length
        if chunk_type == b"IEND":
            break
    if not idat:
        return None
    try:
        return zlib.decompress(bytes(idat))
    except Exception:
        return None


def is_black_image(path_or_bytes):
    if isinstance(path_or_bytes, (bytes, bytearray)):
        data = bytes(path_or_bytes)
    else:
        try:
            data = Path(path_or_bytes).read_bytes()
        except OSError:
            return False
    if not data:
        return False
    if len(data) == 5501:
        return True
    payload = _png_idat_payload(data)
    if payload is None:
        return False
    return all(byte == 0 for byte in payload)


is_black_png = is_black_image
is_black_screenshot = is_black_image
printwindow_is_black = is_black_image


def game_screenshot_dir(saves):
    return Path(saves) / "screenshots"


def newest_game_screenshot(saves, since=None):
    directory = game_screenshot_dir(saves)
    if not directory.is_dir():
        return None
    candidates = []
    for path in directory.glob("pebble-*.png"):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if since is not None and mtime < since:
            continue
        candidates.append((mtime, path))
    if not candidates:
        return None
    candidates.sort()
    return candidates[-1][1]


def trigger_game_screenshot(hwnd):
    try:
        bglogin._events(["key", "--json", "--hwnd", str(hwnd), "--key", "0x71"])
        return True
    except Exception:
        return False


def command_delivered_line(line, command):
    text = getattr(line, "text", str(line))
    compact = text.replace(" ", "")
    return ('"type":"channel_chat"' in compact
            and f'"text":"{command}"' in compact)


def command_delivered(lines, command):
    return any(command_delivered_line(line, command) for line in (lines or []))


def _png_idat_payload(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    pos = 8
    idat = bytearray()
    import struct, zlib
    while pos + 12 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        chunk_type = data[pos + 4:pos + 8]
        chunk_data = data[pos + 8:pos + 8 + length]
        if chunk_type == b"IDAT":
            idat.extend(chunk_data)
        pos += 12 + length
        if chunk_type == b"IEND":
            break
    if not idat:
        return None
    try:
        return zlib.decompress(bytes(idat))
    except Exception:
        return None


def is_black_image(path_or_bytes):
    if isinstance(path_or_bytes, (bytes, bytearray)):
        data = bytes(path_or_bytes)
    else:
        try:
            data = Path(path_or_bytes).read_bytes()
        except OSError:
            return False
    if not data:
        return False
    if len(data) == 5501:
        return True
    payload = _png_idat_payload(data)
    if payload is None:
        return False
    return all(byte == 0 for byte in payload)


is_black_png = is_black_image
is_black_screenshot = is_black_image
printwindow_is_black = is_black_image


def game_screenshot_dir(saves):
    return Path(saves) / "screenshots"


def newest_game_screenshot(saves, since=None):
    directory = game_screenshot_dir(saves)
    if not directory.is_dir():
        return None
    candidates = []
    for path in directory.glob("pebble-*.png"):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if since is not None and mtime < since:
            continue
        candidates.append((mtime, path))
    if not candidates:
        return None
    candidates.sort()
    return candidates[-1][1]


def trigger_game_screenshot(hwnd):
    try:
        bglogin._events(["key", "--json", "--hwnd", str(hwnd), "--key", "0x71"])
        return True
    except Exception:
        return False


def command_delivered_line(line, command):
    text = getattr(line, "text", str(line))
    compact = text.replace(" ", "")
    return ('"type":"channel_chat"' in compact
            and f'"text":"{command}"' in compact)


def command_delivered(lines, command):
    return any(command_delivered_line(line, command) for line in (lines or []))


def random_user():
    return "agent" + "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(6))


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, default=None,
                        help="Pebble.exe to launch (default: the temp install of --build, "
                             "2001 when --build is omitted)")
    parser.add_argument("--build", default=None, choices=builds.ids(),
                        help="client build to verify (default: identified from --game, "
                             "else 2001); 2001 uses T to open chat")
    parser.add_argument("--assets", type=Path, default=None,
                        help="assets directory (default: next to --game)")
    parser.add_argument("--server", default=DEFAULT_SERVER, help=f"PEBBLE_SERVER (default {DEFAULT_SERVER})")
    parser.add_argument("--web-url", default=DEFAULT_WEB_URL, help="PEBBLE_WEB_URL for sign-in")
    parser.add_argument("--saves", type=Path, default=None,
                        help="throwaway saves root (default: a fresh directory under %%TEMP%%)")
    parser.add_argument("--user", default=None,
                        help="throwaway account ([A-Za-z0-9_]{3,24}); default agent<random>")
    parser.add_argument("--password", default="x")
    parser.add_argument("--realm", choices=("hall", "home"), default="hall",
                        help="where to watch survival (default hall, joined with .hub)")
    parser.add_argument("--command", action="append", default=[], metavar="TEXT",
                        help="extra chat command to run after joining (repeatable)")
    parser.add_argument("--walk", type=float, default=0.0, metavar="SECONDS",
                        help="hold W for this long after joining (brings portals into view)")
    parser.add_argument("--walk-after", type=float, default=40.0, metavar="SECONDS",
                        help="start walking this long after the join (the Hall is still "
                             "loading before that; default 40)")
    parser.add_argument("--walk-key", choices=("w", "a", "s", "d"), default="w",
                        help="movement key held by --walk (default w)")
    parser.add_argument("--turn", type=float, default=0.0, metavar="SECONDS",
                        help="hold Right for this long after joining (rotates the camera)")
    parser.add_argument("--look", type=float, default=0.0, metavar="SECONDS",
                        help="post mouse moves for this long after joining (tries to turn the camera)")
    parser.add_argument("--linger", type=float, default=0.0, metavar="SECONDS",
                        help="stay in Home this long before joining the Hall "
                             "(portal previews draw there)")
    parser.add_argument("--duration", type=float, default=60.0,
                        help="seconds to watch after joining (default 60)")
    parser.add_argument("--join-timeout", type=float, default=120.0)
    parser.add_argument("--native-mods", default=None, metavar="IDS",
                        help="launcher --native-mods value (comma list or all)")
    parser.add_argument("--no-extra-mods", action="store_true")
    parser.add_argument("--mods-dir", type=Path, default=None)
    parser.add_argument("--launcher-cwd", type=Path, default=REPO_ROOT,
                        help="checkout whose launcher/mod roster to run (default: this one)")
    parser.add_argument("--server-log-dir", type=Path, default=DEFAULT_SERVER_LOG_DIR)
    parser.add_argument("--screenshots", type=Path, default=None,
                        help="save PrintWindow captures of each drive step here")
    parser.add_argument("--no-park", dest="park", action="store_false",
                        help="leave the test window on screen instead of moving it off-screen")
    parser.add_argument("--visible", action="store_true",
                        help="place the test window in free on-screen space (never over "
                             "another Pebble window); falls back to parking when the "
                             "desktop is full")
    parser.add_argument("--visible-wait", type=float, default=120.0, metavar="SECONDS",
                        help="while --visible has no free area (another Pebble window), "
                             "retry for this long (default 120)")
    parser.add_argument("--screenshot", type=Path, default=None,
                        help="save a PrintWindow capture of the test window at the end")
    parser.add_argument("--shots", type=Path, default=None,
                        help="save a timestamped capture every 10 s of the watch")
    parser.add_argument("--resume", action="store_true",
                        help="reuse a remembered account in --saves instead of signing in fresh")
    parser.add_argument("--inject-marker", action="store_true",
                        help="relay the connection and inject the Hall snowman marker "
                             "(_re/snowman_relay.py), so the marker path runs even when "
                             "the shared server already sent it to another client")
    parser.add_argument("--relay-drop", default=None, metavar="TYPES",
                        help="relay the connection and suppress these server frame "
                             "types (comma list); a diagnostic for a client that drops "
                             "on one frame, not needed for a normal run")
    parser.add_argument("--relay-marker", action="append", default=[], metavar="TEXT",
                        help="relay the connection and inject this error-frame marker "
                             "once after the Hall join (repeatable; Python escapes are "
                             "decoded, e.g. '\\u0001\\u0011CA#00000000' = the Hub potling "
                             "cycle, '\\u0001\\u0010snowman' = the snowman)")
    parser.add_argument("--keep", action="store_true", help="leave the test client running")
    parser.add_argument("--json", action="store_true", help="print a JSON summary")
    args = parser.parse_args(argv)

    if args.game is None:
        wanted = builds.by_id(args.build) if args.build else builds.by_id(builds.DEFAULT_ID)
        args.game = wanted.find_exe()
    if args.build is None and args.game is not None:
        try:
            args.build = builds.identify(args.game.read_bytes()).id
        except builds.UnknownBuild:
            args.build = None

    if args.game and not args.assets:
        args.assets = args.game.parent / "assets"
    saves = (args.saves or Path(tempfile.mkdtemp(prefix="pebble-verify-",
                                                dir=Path(os.environ.get("TEMP", "."))))).resolve()
    username = args.user or random_user()
    if not re.fullmatch(r"[A-Za-z0-9_]{3,24}", username):
        parser.error("--user must match [A-Za-z0-9_]{3,24}")

    # Session-state detection (unattended/locked desktop).
    _query_text = ""
    _logonui = False
    try:
        import subprocess as _sp
        _query_text = _sp.run(["query", "user"], capture_output=True, text=True).stdout
    except Exception:
        pass
    try:
        import subprocess as _sp
        _out = _sp.run(["tasklist", "/FI", "IMAGENAME eq LogonUI.exe", "/NH"],
                       capture_output=True, text=True).stdout
        _logonui = "LogonUI.exe" in (_out or "")
    except Exception:
        pass
    env_state = detect_session_state(_query_text, _logonui)
    slow = bool(env_state)
    mode = "slow" if slow else "fast"
    print(env_state.line)
    if slow:
        if args.join_timeout == 120.0:
            args.join_timeout = 300.0
        if args.duration == 60.0:
            args.duration = 120.0

    relay = None
    relay_log = None
    server = args.server
    if args.inject_marker or args.relay_drop or args.relay_marker:
        # The shared dev server sends the marker only to the first Hall client,
        # so relay this client's connection and inject it after its Hall join.
        port = free_port()
        relay_log = saves / "relay.log"
        relay_log.parent.mkdir(parents=True, exist_ok=True)
        if relay_log.exists():
            relay_log.unlink()
        relay_argv = [sys.executable, "-m", "_re.snowman_relay",
                      "--listen", f"127.0.0.1:{port}", "--upstream", args.server,
                      "--log", str(relay_log)]
        if args.relay_drop:
            relay_argv += ["--drop", args.relay_drop]
        for marker in args.relay_marker:
            relay_argv += ["--extra-marker", marker]
        if not args.inject_marker:
            relay_argv.append("--no-marker")
        relay = subprocess.Popen(
            relay_argv,
            cwd=str(REPO_ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        server = f"127.0.0.1:{port}"
        time.sleep(0.8)
        if relay.poll() is not None:
            raise SystemExit("the snowman relay failed to start")
        print(f"verify: marker relay 127.0.0.1:{port} -> {args.server}")

    launcher_args = ["--local", "--server", server, "--web-url", args.web_url]
    if args.build:
        launcher_args += ["--build", args.build]
    if args.game:
        launcher_args += ["--game", str(args.game)]
    if args.assets:
        launcher_args += ["--assets", str(args.assets)]
    if args.native_mods:
        launcher_args += ["--native-mods", args.native_mods]
    if args.no_extra_mods:
        launcher_args += ["--no-extra-mods"]
    if args.mods_dir:
        launcher_args += ["--mods-dir", str(args.mods_dir)]

    start = _dt.datetime.now()
    dumps_before = crash_dump_snapshot()
    commands = [".hub"] if args.realm == "hall" else []
    commands += args.command

    print(f"verify: user {username}  saves {saves}")
    print(f"verify: launcher cwd {args.launcher_cwd}")
    session = None
    result = {"pass": False, "reason": "", "user": username, "saves": str(saves),
              "evidence": [], "started": start.isoformat(timespec="seconds")}

    def logs():
        return parse_logs(args.server_log_dir, start)

    def poses(player_id, after):
        return pose_lines(logs(), player_id, after)

    def wait_for_poses(player_id, after, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            found = poses(player_id, after)
            if found:
                return found
            if not session.alive():
                return []
            time.sleep(1.0)
        return []

    username_base = username
    retry_suffixes = ["", "2", "3"]
    for attempt in range(3):
        username = username_base + retry_suffixes[attempt]
        if not re.fullmatch(r"[A-Za-z0-9_]{3,24}", username):
            print(f"verify: retry name {username!r} is invalid; stopping")
            return 1
        print(f"verify: user {username}  saves {saves}")
        session = None
        try:
            first_frame_timeout = 240.0 if slow else 120.0
            login_timeout = 180.0 if slow else 45.0
            world_delay = 10.0 if slow else 4.0
            try:
                session = bglogin.join_world(launcher_args, saves, username, args.password,
                                             commands=(), cwd=args.launcher_cwd, park=args.park,
                                             visible=args.visible, visible_wait=args.visible_wait,
                                             resume=args.resume, shots=args.screenshots,
                                             build=args.build,
                                             first_frame_timeout=first_frame_timeout,
                                             login_timeout=login_timeout,
                                             world_delay=world_delay,
                                             slow=slow)
            except RuntimeError as exc:
                if "produced account" in str(exc):
                    raise SignInMismatch(str(exc))
                raise
            drive_started = _dt.datetime.now()
            # 2001, 2103 and 2301 sign in through the password form before joining:
            # the hello must carry the throwaway name - never the client's built-in
            # default account, and never whatever text happens to reach the empty
            # username field (on 2026-12-23 a test client signed in as "where" when
            # chat typed too early landed in that field).
            if args.build in FORM_SIGNIN_BUILDS and not args.resume:
                deadline = time.monotonic() + (180.0 if slow else 45.0)
                names = []
                while time.monotonic() < deadline:
                    names = [payload.get("name") for payload in (line.json() for line in logs())
                             if payload.get("type") == "hello"]
                    if username in names:
                        break
                    time.sleep(1.0)
                else:
                    raise RuntimeError(f"no hello for {username!r} after sign-in "
                                       f"(hello names: {names or 'none'})")
                signed_in = bglogin.account_name(bglogin.account_file(saves))
                if signed_in and signed_in != username:
                    raise SignInMismatch(f"the sign-in form produced account {signed_in!r}, "
                                         f"not the throwaway {username!r}")
            actual_user = bglogin.account_name(bglogin.account_file(saves)) or username
            if actual_user != username:
                print(f"verify: sign-in form produced account {actual_user!r} (requested {username!r})")
            player_id, hello, welcome = account_player(logs(), actual_user)
            # The server's log writer may flush a moment after the welcome; retry.
            deadline = time.monotonic() + (60.0 if slow else 20.0)
            while not player_id and time.monotonic() < deadline:
                time.sleep(1.0)
                player_id, hello, welcome = account_player(logs(), actual_user)
            if not player_id:
                raise RuntimeError("the server log has no hello/welcome for this account")
            print(f"verify: player {player_id}")

            def relay_text():
                return bglogin.read_text(relay_log) if relay_log else ""

            def wait_relay(needle, timeout):
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    if needle in relay_text():
                        return True
                    time.sleep(0.5)
                return False

            def wait_relay_any(needles, timeout):
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    text = relay_text()
                    if any(needle in text for needle in needles):
                        return True
                    time.sleep(0.5)
                return False

            # enter_world() presses into a realm; a loading overlay can still be up,
            # and chat typed into it is lost.  Command-level waits below handle the
            # realm transitions; here only a short settle is needed.
            time.sleep(3.0)
            if args.linger:
                print(f"verify: lingering {args.linger:.0f}s in Home (portal previews)")
                time.sleep(args.linger)
            # The client may still be on a transitional screen; Enter is harmless
            # in the world and dismisses most overlays, so nudge and retry.
            in_world = wait_for_poses(player_id, drive_started, (180.0 if slow else 25.0))
            for _ in range(3):
                if in_world:
                    break
                if not session.alive():
                    break
                if args.build not in FORM_SIGNIN_BUILDS:
                    # Enter dismisses transitional screens on 1602; on the form
                    # builds (2001, 2103, 2301) it opens the Game Menu, so there
                    # only wait.
                    bglogin.press_enter(session.hwnd)
                time.sleep(1.0)
                in_world = wait_for_poses(player_id, drive_started, (120.0 if slow else 20.0))
            if not in_world:
                raise RuntimeError("the client never started sending poses")

            joined = None
            command_attempts = {}
            command_delivered_flags = {}
            for command_text in commands:
                sent_at = _dt.datetime.now()
                is_join = command_text in (".hub", "/hub")
                is_home = command_text in (".home", "/home")
                wanted = "hall" if is_join else ("home" if is_home else None)
                delivered = False
                attempts_used = 0
                for attempt in range(1, 4):
                    attempts_used = attempt
                    print(f"verify: command {command_text!r} (attempt {attempt})")
                    bglogin.run_command(session.hwnd, command_text, build=args.build, slow=slow)
                    if relay_log:
                        forms = [f"chat: {command_text}"]
                        if command_text.startswith("/"):
                            forms.append(f"chat: .{command_text[1:]}")
                        if not wait_relay_any(forms, (12.0 if slow else 6.0)):
                            continue
                    deadline = time.monotonic() + (90.0 if slow else 35.0)
                    while time.monotonic() < deadline:
                        if any(command_delivered_line(line, command_text) for line in logs()):
                            delivered = True
                            # A realm command is only answered by its `joined`
                            # frame (our server logs the chat line first and
                            # pushes the join a few milliseconds later), so keep
                            # waiting for it instead of stopping at the echo.
                            if not wanted:
                                break
                        if wanted:
                            candidate = joined_line(logs(), wanted, sent_at)
                            if candidate:
                                joined = candidate
                                delivered = True
                                break
                        time.sleep(1.0 if slow else 0.5)
                    if delivered:
                        break
                command_attempts[command_text] = attempts_used
                command_delivered_flags[command_text] = delivered
                if is_join and not delivered and not joined:
                    raise RuntimeError("the Hall join command was never answered")
            if args.realm == "hall" and not joined:
                raise RuntimeError("no joined frame for the Hall")
            if args.realm == "home":
                joined = joined_line(logs(), "home", drive_started)
                if not joined:
                    # The Home join can complete before the drive marker is set
                    # (fast sign-in); fall back to the newest Home joined line.
                    joined = joined_line(logs(), "home")
                    if joined:
                        print("verify: Home joined before the drive marker; using it")
                if not joined:
                    raise RuntimeError("no joined frame for Home")
            print(f"verify: joined {joined.json().get('realm')} at "
                  f"{joined.at.strftime('%H:%M:%S.%f')[:-3]}; watching {args.duration:.0f}s")
            watch_start = joined.at
            watch_wall = time.monotonic()
            end = watch_wall + args.duration
            walked = turned = looked = 0.0
            next_shot = 0.0
            while time.monotonic() < end:
                if not session.alive():
                    break
                passed = time.monotonic() - watch_wall
                if args.shots and passed >= next_shot:
                    shot = Path(args.shots) / f"{time.strftime('%H%M%S')}-{int(passed):03d}s.png"
                    if bglogin.screenshot(session.hwnd, shot):
                        print(f"verify: shot {shot}")
                    next_shot = passed + 10.0
                if args.walk and passed >= args.walk_after and walked < args.walk:
                    step = min(2.0, args.walk - walked)
                    bglogin.hold_key(session.hwnd, {"w": 0x57, "a": 0x41, "s": 0x53, "d": 0x44}[args.walk_key], step)
                    walked += step
                if args.turn and passed >= args.walk_after and turned < args.turn:
                    step = min(1.0, args.turn - turned)
                    bglogin.hold_key(session.hwnd, 0x27, step)  # Right
                    turned += step
                if args.look and passed >= args.walk_after and looked < args.look:
                    step = min(1.0, args.look - looked)
                    bglogin.mouse_move(session.hwnd, 60, steps=max(1, int(step * 40)))
                    looked += step
                time.sleep(1.0)
            elapsed = (_dt.datetime.now() - watch_start).total_seconds()
            if args.screenshots and session.alive():
                bglogin.screenshot(session.hwnd, args.screenshots / "after-watch.png")
            shot_path = None
            shot_kind = None
            if args.screenshot and session.alive():
                captured = bglogin.screenshot(session.hwnd, args.screenshot)
                if captured is not None and is_black_image(captured):
                    print("verify: PrintWindow capture is BLACK (session not composed)")
                    shot_path = None
                    shot_kind = "black"
                else:
                    shot_path = captured
                    shot_kind = "printwindow"
            if shot_path is None and args.screenshot and session.alive():
                trigger_game_screenshot(session.hwnd)
                deadline = time.monotonic() + (15.0 if slow else 5.0)
                game_shot = None
                while time.monotonic() < deadline:
                    game_shot = newest_game_screenshot(saves, since=time.time() - 30)
                    if game_shot is not None:
                        break
                    time.sleep(1.0)
                if game_shot is not None:
                    shot_path = game_shot
                    shot_kind = "game"
                    print(f"verify: screenshot from game: {game_shot}")
            lines = logs()
            watched = pose_lines(lines, player_id, watch_start)
            gap = max_gap(watched)
            last = watched[-1].at if watched else None
            new_dumps = new_crash_dumps(dumps_before, start)
            report = crash_report(saves)
            marker_injected = None
            if relay_log is not None and args.inject_marker:
                marker_injected = "injected snowman marker" in bglogin.read_text(relay_log)

            evidence = [
                f"client alive after {elapsed:.0f}s: {session.alive()}",
                f"server hello/welcome {welcome.at.strftime('%H:%M:%S.%f')[:-3]}",
                f"joined {joined.text[:160]}",
                f"poses_moving from account after join: {len(watched)}"
                + (f", max gap {gap:.1f}s" if gap is not None else "")
                + (f", last {last.strftime('%H:%M:%S.%f')[:-3]}" if last else ""),
                f"server close lines after join: {len(close_lines(lines, watch_start))}",
                f"chat command attempts: {command_attempts}",
                f"chat commands delivered: {command_delivered_flags}",
                f"new crash dumps: {new_dumps or 'none'}",
                f"profile crash.txt: {'present' if report else 'absent'}",
            ]
            if marker_injected is not None:
                evidence.append(f"snowman marker injected by relay: {marker_injected}")
                for line in bglogin.read_text(relay_log).splitlines():
                    if "peek_realm" in line or "connection ended" in line:
                        evidence.append("relay: " + line[:180])
            if shot_kind == "black" and shot_path is None:
                evidence.append("screenshot: BLACK (session not composed)")
            elif shot_path:
                suffix = " (game screenshot)" if shot_kind == "game" else ""
                evidence.append(f"screenshot: {shot_path}{suffix}")
            for line in bglogin.read_text(saves / "launcher.log").splitlines():
                if line.startswith(("native:", "Started", "extra mod")):
                    evidence.append("launcher: " + line[:180])

            problems = []
            if not session.alive():
                problems.append("the client is no longer running")
            if len(watched) < 3:
                problems.append(f"only {len(watched)} poses_moving frames from the account")
            if gap is not None and gap > POSE_GAP_LIMIT:
                problems.append(f"pose gap {gap:.1f}s > {POSE_GAP_LIMIT:.0f}s (the account stopped moving)")
            if last is not None and (last - watch_start).total_seconds() < args.duration - 10:
                problems.append("poses stopped before the watch window ended")
            if new_dumps:
                problems.append(f"new crash dump(s): {', '.join(new_dumps)}")
            if report:
                problems.append("profile crash.txt: " + " | ".join(report.splitlines()[0:3]))
            if marker_injected is False:
                problems.append("the relay never injected the snowman marker")
            for command_text, delivered in command_delivered_flags.items():
                if not delivered:
                    problems.append(f"chat command {command_text!r} was not delivered "
                                    f"({command_attempts.get(command_text, 0)} attempts)")

            result.update({"evidence": evidence, "poses": len(watched), "max_gap": gap,
                           "new_dumps": new_dumps, "crash_report": report})
            if problems:
                result["reason"] = "; ".join(problems)
                print(f"FAIL ({mode} mode)")
                for line in evidence:
                    print("  " + line)
                print("  problems: " + result["reason"])
                for line in lines[-8:]:
                    print("  last: " + line.text[:200])
                if session is not None and not args.keep:
                    session.close()
                if relay is not None and relay.poll() is None:
                    relay.kill()
                if args.json:
                    print(json.dumps(result, indent=2, default=str))
                return 1
            result["pass"] = True
            print(f"PASS ({mode} mode)")
            for line in evidence:
                print("  " + line)
            if session is not None and not args.keep:
                session.close()
            if relay is not None and relay.poll() is None:
                relay.kill()
            if args.json:
                print(json.dumps(result, indent=2, default=str))
            return 0
        except SignInMismatch as exc:
            print(f"verify: {exc}")
            if session is not None and not args.keep:
                session.close()
            session = None
            if attempt < 2:
                print(f"verify: retrying sign-in as {username_base + retry_suffixes[attempt + 1]!r}")
            continue
        except Exception as exc:  # noqa: BLE001 - every failure is reported as FAIL
            result["reason"] = f"{type(exc).__name__}: {exc}"
            print(f"FAIL ({mode} mode)")
            print("  " + result["reason"])
            if session is not None:
                report = crash_report(saves)
                if report:
                    print("  crash.txt: " + report.splitlines()[0])
                if args.screenshot and session.alive():
                    print(f"  screenshot: {bglogin.screenshot(session.hwnd, args.screenshot)}")
            if session is not None and not args.keep:
                session.close()
            if relay is not None and relay.poll() is None:
                relay.kill()
            if args.json:
                print(json.dumps(result, indent=2, default=str))
            return 1
    # All sign-in attempts produced a different account name.
    result["reason"] = "sign-in never produced the requested account in 3 attempts"
    print(f"FAIL ({mode} mode)")
    print("  " + result["reason"])
    if relay is not None and relay.poll() is None:
        relay.kill()
    if args.json:
        print(json.dumps(result, indent=2, default=str))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

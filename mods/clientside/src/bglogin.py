"""Drive a Pebble client into a world in the background: no focus, no foreground.

`autologin.py` presses keys through `keybd_event`, which types into whatever
window is foreground and therefore refuses to run from an agent shell that
cannot bring the game window forward.  This driver instead posts the window
messages a focused window would receive (`WM_KEYDOWN` / `WM_CHAR` /
`WM_KEYUP`) straight to the top-level HWND with `PostMessageW`.  The winit
client processes them without ever being active, so the user's desktop and
their own game are never touched.

It is deliberately conservative:

- it only targets a visible top-level window whose title contains --title;
- when several match it narrows by --pid, then by exact title match;
- it refuses to guess between several equally good windows;
- it never sends a key to a window it did not select.

The launcher starts the game as a child of the launcher process, so --pid may
be the launcher pid: the driver resolves the Pebble child itself.

    python -m mods.clientside.src.bglogin --dry-run
    python -m mods.clientside.src.bglogin --pid 1234 --user agent1 --password x --command .hub
    python -m mods.clientside.src.bglogin --launch --saves %TEMP%\\throwaway --user agent1

The Python API `join_world(...)` is what `verify_ingame.py` uses.
"""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

VK_BACK = 0x08
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_TAB = 0x09

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102
MAPVK_VK_TO_VSC = 0

REPO_ROOT = Path(__file__).resolve().parents[3]

user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True) if os.name == "nt" else None
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True) if os.name == "nt" else None


# ---------------------------------------------------------------- windows ---

def find_windows(title, pid=None, visible_only=True):
    """Return [(hwnd, title, pid, visible)] for top-level windows matching `title`."""
    if user32 is None:
        return []
    matches = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _lparam):
        if visible_only and not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if not length:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        if title.lower() in buffer.value.lower():
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if pid is None or owner.value == pid:
                matches.append((hwnd, buffer.value, owner.value,
                                bool(user32.IsWindowVisible(hwnd))))
        return True

    user32.EnumWindows(visit, 0)
    return matches


def child_pids(pid):
    """All descendant pids of `pid` (empty when psutil is unavailable)."""
    try:
        import psutil
        return [child.pid for child in psutil.Process(pid).children(recursive=True)]
    except Exception:
        return []


def choose(matches, hwnd=None, first=False, title=None, pid=None):
    """Pick one window, narrowing by hwnd, pid and exact title in that order."""
    candidates = list(matches)
    if hwnd is not None:
        for match in candidates:
            if match[0] == hwnd:
                return match
        raise SystemExit(f"window {hwnd:#x} is not one of the matching windows")
    if pid is not None:
        by_pid = [m for m in candidates if m[2] == pid]
        if by_pid:
            candidates = by_pid
        else:
            raise SystemExit(f"no matching window belongs to pid {pid}")
    if not candidates:
        raise SystemExit("no matching window found; is the game running?")
    if title:
        exact = [m for m in candidates if m[1].strip().casefold() == title.strip().casefold()]
        if len(exact) == 1:
            return exact[0]
    if len(candidates) > 1 and not first:
        listing = "\n".join(f"  {m[0]:#x}  pid {m[2]}  {m[1]}" for m in candidates)
        raise SystemExit("several windows match; pass --pid, --hwnd or --first:\n" + listing)
    return candidates[0]


def wait_window(pid, title="Pebble", timeout=60.0, exact=False):
    """Wait for a window of `pid` or of one of its descendants; return the match.

    The client first shows a "Loading Pebble…" window and only later the real
    "Pebble" window (with a different HWND), so an exact title match wins over
    a substring match and `exact` can refuse the loading window entirely.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        matches = []
        for candidate in [pid] + child_pids(pid):
            matches.extend(find_windows(title, candidate))
        if exact:
            matches = [m for m in matches
                       if m[1].strip().casefold() == title.strip().casefold()]
        if matches:
            exact_matches = [m for m in matches
                             if m[1].strip().casefold() == title.strip().casefold()]
            return (exact_matches or matches)[0]
        time.sleep(0.5)
    return None


# ------------------------------------------------------------------ input ---

def _post(hwnd, message, wparam, lparam):
    return bool(user32.PostMessageW(hwnd, message, wparam, lparam))


def post_key(hwnd, vk, char=None, shift=False):
    """Post one key down/up (and the matching WM_CHAR) to `hwnd`.

    `char` is the text code point; when None the key produces no character
    (e.g. Enter is usually sent with char=0x0d by callers that need it).
    """
    if user32 is None:
        raise OSError("window automation is only available on Windows")
    scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC)
    down = 1 | (scan << 16)
    up = down | (1 << 30) | (1 << 31)
    if shift:
        shift_scan = user32.MapVirtualKeyW(VK_SHIFT, MAPVK_VK_TO_VSC)
        _post(hwnd, WM_KEYDOWN, VK_SHIFT, 1 | (shift_scan << 16))
    ok = _post(hwnd, WM_KEYDOWN, vk, down)
    if char is not None:
        _post(hwnd, WM_CHAR, char, down)
    _post(hwnd, WM_KEYUP, vk, up)
    if shift:
        shift_scan = user32.MapVirtualKeyW(VK_SHIFT, MAPVK_VK_TO_VSC)
        _post(hwnd, WM_KEYUP, VK_SHIFT, 1 | (shift_scan << 16) | (1 << 30) | (1 << 31))
    return ok


def type_text(hwnd, text, interval=0.04):
    """Post `text` as WM_CHAR keystrokes (with their WM_KEYDOWN/UP pairs)."""
    for ch in text:
        code = ord(ch)
        if code > 0x7F:
            raise ValueError(f"only ASCII text is supported, got {ch!r}")
        state = user32.VkKeyScanW(code)
        if state == -1:
            raise ValueError(f"no virtual key for {ch!r}")
        vk = state & 0xFF
        shift = bool((state >> 8) & 1)
        post_key(hwnd, vk, char=code, shift=shift)
        time.sleep(interval)


def clear_input(hwnd, count=64, interval=0.02):
    """Erase the focused text field (the chat compose remembers old text)."""
    for _ in range(count):
        post_key(hwnd, VK_BACK)
        time.sleep(interval)


def press_enter(hwnd):
    return post_key(hwnd, VK_RETURN, char=0x0D)


def press_tab(hwnd):
    return post_key(hwnd, VK_TAB)


def screenshot(hwnd, path):
    """Save a PrintWindow capture of `hwnd` to `path` (works without focus).

    Returns the path, or None when Pillow is unavailable or the window has no
    size any more (a crashed client).
    """
    try:
        from PIL import Image
    except ImportError:
        return None
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top
    if width <= 0 or height <= 0:
        return None
    hdc = user32.GetWindowDC(hwnd)
    memdc = gdi32.CreateCompatibleDC(hdc)
    bitmap = gdi32.CreateCompatibleBitmap(hdc, width, height)
    gdi32.SelectObject(memdc, bitmap)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                    ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]

    info = BITMAPINFOHEADER()
    info.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    info.biWidth, info.biHeight = width, -height
    info.biPlanes, info.biBitCount = 1, 32
    buffer = ctypes.create_string_buffer(width * height * 4)
    user32.PrintWindow(hwnd, memdc, 2)  # PW_RENDERFULLCONTENT
    gdi32.GetDIBits(memdc, bitmap, 0, height, buffer, ctypes.byref(info), 0)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(memdc)
    user32.ReleaseDC(hwnd, hdc)
    image = Image.frombuffer("RGBA", (width, height), buffer.raw, "raw", "BGRA", 0, 1)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(path)
    return path


def window_rect(hwnd):
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect.left, rect.top, rect.right, rect.bottom


def work_area():
    rect = wintypes.RECT()
    user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)
    return rect.left, rect.top, rect.right, rect.bottom


def _intersection(a, b):
    left, top = max(a[0], b[0]), max(a[1], b[1])
    right, bottom = min(a[2], b[2]), min(a[3], b[3])
    if left >= right or top >= bottom:
        return None
    return (left, top, right, bottom)


def _subtract(area, cut):
    """The parts of rectangle `area` not covered by `cut` (up to four rects)."""
    overlap = _intersection(area, cut)
    if overlap is None:
        return [area]
    left, top, right, bottom = area
    oleft, otop, oright, obottom = overlap
    parts = []
    if top < otop:
        parts.append((left, top, right, otop))
    if obottom < bottom:
        parts.append((left, obottom, right, bottom))
    if left < oleft:
        parts.append((left, top, oleft, bottom))
    if oright < right:
        parts.append((oright, top, right, bottom))
    return parts


def _area(rect):
    return max(0, rect[2] - rect[0]) * max(0, rect[3] - rect[1])


def _fit_size(current, available, minimum):
    """Shrink `current` to fit `available`, preferring 16:9, never below `minimum`."""
    width, height = current
    avail_width, avail_height = available
    min_width, min_height = minimum
    if width <= avail_width and height <= avail_height:
        return width, height
    height = min(avail_height, max(avail_width * 9 // 16, min_height))
    width = min(avail_width, max(height * 16 // 9, min_width))
    height = min(avail_height, width * 9 // 16)
    return width, height


def place_visible(hwnd, min_width=960, min_height=540, margin=8, wait=0.0,
                  interval=3.0, log=print):
    """Place `hwnd` in free on-screen space without activating it.

    The free area is the work area minus every other visible Pebble window
    (the user's game is immovable).  A fresh client window can be larger than
    the work area on small screens, so it is resized to the largest 16:9 size
    that fits (never below min_width x min_height).  When another Pebble window
    blocks the free space the search is retried for up to `wait` seconds.
    Returns the chosen (x, y, w, h), or None.
    """
    if user32 is None:
        return None
    left, top, right, bottom = window_rect(hwnd)
    current_width, current_height = right - left, bottom - top
    deadline = time.monotonic() + max(wait, 0.0)
    while True:
        areas = [work_area()]
        for other, title, _pid, visible in find_windows("Pebble"):
            if other == hwnd or not visible:
                continue
            if title.strip().casefold() != "pebble":
                # A substring match can be an unrelated window (e.g. a Discord
                # channel called "Pebble Fancord"); only the game blocks space.
                continue
            cut = window_rect(other)
            areas = [part for area in areas for part in _subtract(area, cut)]
        usable = []
        for area in areas:
            inset = (area[0] + margin, area[1] + margin,
                     area[2] - margin, area[3] - margin)
            if inset[2] - inset[0] >= min_width and inset[3] - inset[1] >= min_height:
                usable.append(inset)
        if usable:
            best = max(usable, key=_area)
            avail_width, avail_height = best[2] - best[0], best[3] - best[1]
            width, height = _fit_size((current_width, current_height),
                                      (avail_width, avail_height),
                                      (min_width, min_height))
            SWP_NOZORDER = 0x0004
            SWP_NOACTIVATE = 0x0010
            SWP_ASYNCWINDOWPOS = 0x4000
            if not user32.SetWindowPos(hwnd, 0, best[0], best[1], width, height,
                                       SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS):
                return None
            return best[0], best[1], width, height
        if time.monotonic() >= deadline:
            return None
        log(f"visible: no free area yet, retrying in {interval:.0f}s")
        time.sleep(interval)


def park_window(hwnd, x=-4000, y=0):
    """Move the window off-screen without activating it.

    Agents run on the user's desktop; a stray game window is otherwise easy to
    close by accident (and impossible to miss).  The client keeps rendering
    while parked, it is just not visible.
    """
    if user32 is None:
        return False
    SWP_NOSIZE = 0x0001
    SWP_NOZORDER = 0x0004
    SWP_NOACTIVATE = 0x0010
    return bool(user32.SetWindowPos(hwnd, 0, x, y, 0, 0,
                                    SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE))


# ------------------------------------------------------------------ state ---

def read_text(path, limit=200_000):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def first_frame_shown(saves):
    """True once the client's startup log says the first frame was presented."""
    return "first frame shown" in read_text(Path(saves) / "startup.txt")


def account_file(saves):
    """The remembered account file, if the client has signed in before."""
    files = sorted((Path(saves) / "multiplayer").glob("account-*.json"))
    return files[0] if files else None


def account_name(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("name")
    except (OSError, ValueError):
        return None


def wait_until(predicate, timeout, what="condition", interval=0.25):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(interval)
    raise TimeoutError(f"timed out after {timeout:.0f}s waiting for {what}")


def seed_settings(saves):
    """Make a throwaway profile skip the multiplayer notice.

    Existing settings keep every key; only the notice flag is forced on.
    A fresh profile gets a minimal file, which the client fills with defaults.
    """
    path = Path(saves) / "settings.json"
    data = {}
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            data = {}
    data["skip_multiplayer_notice"] = True
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


# -------------------------------------------------------------- the drive ---

class Session:
    """A client launched (or adopted) by `join_world`."""

    def __init__(self, proc, game_pid, hwnd, saves, username):
        self.proc = proc
        self.game_pid = game_pid
        self.hwnd = hwnd
        self.saves = Path(saves)
        self.username = username

    def alive(self):
        try:
            import psutil
            return psutil.pid_exists(self.game_pid) and psutil.Process(self.game_pid).is_running()
        except Exception:
            return False

    def close(self):
        """Close only the client this session started (and its launcher)."""
        for pid in (self.game_pid, self.proc.pid if self.proc else None):
            if not pid:
                continue
            try:
                import psutil
                process = psutil.Process(pid)
                for child in process.children(recursive=True):
                    child.kill()
                process.kill()
            except Exception:
                pass


def skips_notice(saves):
    try:
        data = json.loads((Path(saves) / "settings.json").read_text(encoding="utf-8"))
        return bool(data.get("skip_multiplayer_notice"))
    except (OSError, ValueError):
        return False


def login(hwnd, saves, username, password, timeout=45.0, shots=None, log=print):
    """Drive the main menu + sign-in screens for a throwaway profile.

    A saves root that already has an account file resumes the remembered
    account, so only the menu is pressed.  Otherwise the username/password
    form is filled in.
    """
    remembered = account_file(saves)
    press_enter(hwnd)          # Play
    time.sleep(2.5)
    if remembered:
        log(f"login: remembered account {account_name(remembered) or '?'}")
        return
    if not skips_notice(saves):
        # The multiplayer notice appears before the sign-in form; its
        # default button is Continue.
        press_enter(hwnd)
        time.sleep(1.5)
    if shots:
        screenshot(hwnd, Path(shots) / "login-form.png")
    log(f"login: typing username {username!r}")
    type_text(hwnd, username)
    press_enter(hwnd)
    time.sleep(0.8)
    type_text(hwnd, password)
    if shots:
        screenshot(hwnd, Path(shots) / "password-filled.png")
    press_enter(hwnd)
    wait_until(lambda: account_file(saves), timeout,
               "the account file written after sign-in")
    log(f"login: signed in as {account_name(account_file(saves)) or username}")


def enter_world(hwnd, delay=4.0):
    """Press through 'Play as <name>' and the realm select screen.

    The centre portal is the player's Home; `run_command(".hub")` then joins
    the Hall through the server's own command, exactly like a player.
    """
    press_enter(hwnd)          # Play as <name>
    time.sleep(delay)
    press_enter(hwnd)          # join the centre (Home) portal
    time.sleep(delay)


def hold_key(hwnd, vk, seconds, interval=0.03):
    """Hold a key down for `seconds`, repeating WM_KEYDOWN like key auto-repeat.

    The client clears pressed keys when it loses focus, so a single keydown
    would be forgotten; repeats keep re-registering the key without focus.
    """
    if user32 is None:
        raise OSError("window automation is only available on Windows")
    scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC)
    down = 1 | (scan << 16)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        _post(hwnd, WM_KEYDOWN, vk, down)
        time.sleep(min(interval, max(0.0, deadline - time.monotonic())))
    _post(hwnd, WM_KEYUP, vk, down | (1 << 30) | (1 << 31))


def mouse_move(hwnd, dx, dy=0, steps=20, interval=0.01):
    """Post relative-style mouse moves (WM_MOUSEMOVE) to `hwnd`.

    The client may ignore them without focus, but when it accepts them this
    turns the camera without ever taking the pointer.
    """
    if user32 is None:
        raise OSError("window automation is only available on Windows")
    x = y = 0
    for _ in range(steps):
        x += dx
        y += dy
        _post(hwnd, 0x0200, 0, ((y & 0xFFFF) << 16) | (x & 0xFFFF))
        time.sleep(interval)


def run_command(hwnd, text, settle=1.0):
    """Open chat, replace any remembered compose text, send `text`."""
    press_enter(hwnd)          # open chat
    time.sleep(0.6)
    clear_input(hwnd)
    type_text(hwnd, text)
    time.sleep(0.3)
    press_enter(hwnd)          # send
    time.sleep(settle)


def join_world(launcher_args, saves, username, password="x", commands=(),
               game_pid=None, hwnd=None, first_frame_timeout=120.0,
               login_timeout=45.0, world_delay=4.0, cwd=None, env=None,
               window_title="Pebble", park=False, visible=False, visible_wait=0.0,
               resume=False, shots=None, log=print):
    """Launch the modded client and drive it into a world, without focus.

    `launcher_args` are passed to `mods.clientside.src.launcher` in `cwd`
    (default: this checkout).  --saves is always forced to `saves` so the run
    can never touch the user's profile.  Unless `resume` is set, remembered
    accounts in `saves` are removed first so the sign-in form is always driven
    (a remembered reconnect token is useless after a server restart).
    Returns a `Session`; the caller owns closing it.
    """
    saves = Path(saves).resolve()
    saves.mkdir(parents=True, exist_ok=True)
    seed_settings(saves)
    if not resume:
        for path in (saves / "multiplayer").glob("account-*.json"):
            path.unlink()
    if hwnd is None:
        # A reused saves root still has the previous run's startup.txt; remove
        # it so "first frame shown" really refers to this launch.
        try:
            (saves / "startup.txt").unlink()
        except FileNotFoundError:
            pass
    cwd = Path(cwd or REPO_ROOT)
    args = [a for a in launcher_args if a != "--saves"]
    # Drop a --saves value that may follow the flag.
    cleaned = []
    skip = False
    for arg in args:
        if skip:
            skip = False
            continue
        if arg == "--saves":
            skip = True
            continue
        cleaned.append(arg)
    args = cleaned + ["--saves", str(saves)]
    if "--launch" not in args:
        args.insert(0, "--launch")
    command = [sys.executable, "-m", "mods.clientside.src.launcher", *args]
    log("launch: " + " ".join(command))
    child_env = dict(os.environ)
    child_env["PYTHONUNBUFFERED"] = "1"  # keep the launcher's report readable while it runs
    child_env.update(env or {})
    proc = subprocess.Popen(command, cwd=str(cwd), env=child_env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    launcher_log = saves / "launcher.log"
    import threading

    def _tee(stream, path):
        try:
            with open(path, "w", encoding="utf-8", errors="replace") as out:
                for line in stream:
                    out.write(line)
                    out.flush()
        except (OSError, ValueError):
            pass

    threading.Thread(target=_tee, args=(proc.stdout, launcher_log), daemon=True).start()
    try:
        if hwnd is None:
            # The first window is "Loading Pebble…"; the real one appears with
            # the first frame, so wait for that before resolving the HWND.
            wait_until(lambda: first_frame_shown(saves), first_frame_timeout,
                       "the first rendered frame (startup.txt)")
            found = wait_window(game_pid or proc.pid, window_title, timeout=60, exact=True)
            if not found:
                raise TimeoutError("the game window never appeared")
            hwnd, _title, game_pid, _visible = found
        else:
            wait_until(lambda: first_frame_shown(saves), first_frame_timeout,
                       "the first rendered frame (startup.txt)")
        log(f"client: hwnd {hwnd:#x} pid {game_pid}")
        placed = None
        if visible:
            placed = place_visible(hwnd, wait=visible_wait, log=log)
            log(f"client: on-screen placement: {placed or 'none (no free area)'}")
        if placed is None:
            if park:
                log(f"client: parked off-screen: {park_window(hwnd)}")
            elif visible:
                raise TimeoutError("no free on-screen area for the test window")
        login(hwnd, saves, username, password, timeout=login_timeout, shots=shots, log=log)
        enter_world(hwnd, delay=world_delay)
        if shots:
            screenshot(hwnd, Path(shots) / "world.png")
        for command_text in commands:
            log(f"command: {command_text!r}")
            run_command(hwnd, command_text)
            if shots:
                screenshot(hwnd, Path(shots) / ("command-" + re.sub(r"\W+", "_", command_text) + ".png"))
        return Session(proc, game_pid, hwnd, saves, username)
    except BaseException:
        if shots and hwnd:
            screenshot(hwnd, Path(shots) / "failure.png")
        # Never leave a test window behind when the drive fails.
        Session(proc, game_pid or 0, hwnd or 0, saves, username).close()
        raise


# -------------------------------------------------------------------- cli ---

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--title", default="Pebble", help="window title substring")
    parser.add_argument("--pid", type=int, default=None,
                        help="launcher or game pid; descendants are searched too")
    parser.add_argument("--hwnd", type=lambda v: int(v, 0), default=None)
    parser.add_argument("--first", action="store_true", help="take the first match")
    parser.add_argument("--user", default=None,
                        help="throwaway account name ([A-Za-z0-9_]{3,24}); skips the login form "
                             "when the saves root already remembers an account")
    parser.add_argument("--password", default="x")
    parser.add_argument("--command", action="append", default=[], metavar="TEXT",
                        help="chat command to send after joining (repeatable)")
    parser.add_argument("--saves", type=Path, default=None,
                        help="throwaway saves root (required for --launch)")
    parser.add_argument("--launch", action="store_true", help="start the client first")
    parser.add_argument("--resume", action="store_true",
                        help="reuse a remembered account in --saves instead of signing in fresh")
    parser.add_argument("--launcher-args", default="",
                        help="extra launcher arguments for --launch, e.g. '--local --native-mods all'")
    parser.add_argument("--wait", type=float, default=120.0,
                        help="seconds to wait for the window / first frame")
    parser.add_argument("--dry-run", action="store_true", help="report the target, press nothing")
    args = parser.parse_args(argv)

    if args.launch:
        if not args.saves:
            parser.error("--launch needs --saves (a throwaway saves root)")
        import shlex
        session = join_world(shlex.split(args.launcher_args), args.saves,
                             args.user or "agent1", args.password,
                             commands=args.command, first_frame_timeout=args.wait,
                             resume=args.resume)
        print(f"joined: pid {session.game_pid} hwnd {session.hwnd:#x}")
        return 0

    matches = find_windows(args.title)
    if not matches and args.pid is not None:
        found = wait_window(args.pid, args.title, args.wait)
        matches = [found] if found else []
    handle, name, pid, _visible = choose(matches, args.hwnd, args.first,
                                        args.title, args.pid)
    print(f"target {handle:#x} pid {pid} {name!r}")
    if args.dry_run:
        print("would drive the menu" + (f" and sign in as {args.user}" if args.user else ""))
        return 0
    if args.user and args.saves:
        login(handle, args.saves, args.user, args.password)
    elif args.user:
        parser.error("--user needs --saves (or --launch)")
    for command_text in args.command:
        run_command(handle, command_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

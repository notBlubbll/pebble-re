"""Press Play on the Pebble main menu so a launch ends up in-game unattended.

The client already resumes the last account on its own (a cached reconnect
token plus PEBBLE_BROWSER_LOGIN=0), so the only manual step left is the menu.
There is no environment variable or setting for that: the PEBBLE_* list has
PEBBLE_GREETER, PEBBLE_BROWSER_LOGIN and PEBBLE_NO_BROWSER, none of which skip
the menu. This drives the window instead of patching the game.

It is deliberately conservative:

- it targets a visible top-level window whose title contains --title;
- when several match it narrows by --pid, then by an exact title match;
- it still refuses to guess between several equally good windows;
- it foregrounds the window before sending anything;
- it sends at most --presses keystrokes, --interval apart.

    python -m mods.clientside.src.autologin --dry-run
    python -m mods.clientside.src.autologin --pid 1234 --presses 2
    python -m mods.clientside.src.autologin --launch path\\to\\Pebble.exe --wait 25
"""
import argparse
import ctypes
import json
from ctypes import wintypes
import os
import subprocess
import time

VK_RETURN = 0x0D
KEYEVENTF_KEYUP = 0x0002
SW_RESTORE = 9

# Observed in both the user and isolated 2801 profiles on the local preset.
LOCAL_ACCOUNT = "account-adc1afadb1a27a544223e2503529573f07e077d7c65f79fbe3e5e71f0142590a.json"


def require_local_account(saves, username=None):
    """Only resume a matching saved identity. The game owns the credential."""
    try:
        account = json.loads((saves / "multiplayer" / LOCAL_ACCOUNT).read_bytes())
    except (OSError, ValueError):
        account = None
    if not (isinstance(account, dict) and isinstance(account.get("name"), str)
            and account["name"].strip() and (username is None or account["name"] == username)
            and isinstance(account.get("token"), str) and account["token"].strip()):
        raise ValueError("No matching saved local session. Sign in once in this --saves profile.") from None
    return account["name"]

user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True) if os.name == "nt" else None


def focus(hwnd):
    """Bring `hwnd` to the foreground, working around the foreground lock.

    A process that did not receive the last input event is refused by
    SetForegroundWindow, which is exactly the case for a launcher. Attaching to
    the foreground thread's input queue lifts that restriction.
    """
    user32.ShowWindow(hwnd, SW_RESTORE)
    if user32.GetForegroundWindow() == hwnd:
        return True
    target = user32.GetWindowThreadProcessId(hwnd, None)
    current = kernel32.GetCurrentThreadId()
    attached = False
    try:
        if current != target:
            attached = bool(user32.AttachThreadInput(current, target, True))
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(current, target, False)
    return user32.GetForegroundWindow() == hwnd


def press(hwnd, vk=VK_RETURN):
    """Foreground `hwnd` and send one key down/up.

    Refuses to send anything unless the window is confirmed foreground, so a
    failed focus can never type into whatever window the user is using.
    """
    if user32 is None:
        raise OSError("window automation is only available on Windows")
    if not focus(hwnd):
        raise OSError(f"could not bring window {hwnd:#x} to the foreground")
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)


def find_windows(title, visible_only=True):
    """Return [(hwnd, title, pid)] for top-level windows whose title contains `title`."""
    if user32 is None:
        return []
    matches = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _lparam):
        if visible_only and not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length:
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            if title.lower() in buffer.value.lower():
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                matches.append((hwnd, buffer.value, pid.value))
        return True

    user32.EnumWindows(visit, 0)
    return matches


def choose(matches, hwnd=None, first=False, title=None, pid=None):
    """Pick one window, narrowing by pid first and exact title second.

    Several Pebble clients can run at once and all are titled exactly "Pebble",
    so the pid of the process we started is the only reliable discriminator.
    """
    candidates = list(matches)
    if hwnd is not None:
        for match in candidates:
            if match[0] == hwnd:
                return match
        raise SystemExit(f"window {hwnd:#x} is not one of the matching windows")
    if pid is not None:
        by_pid = [m for m in candidates if len(m) > 2 and m[2] == pid]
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
        listing = "\n".join(f"  {m[0]:#x}  pid {m[2] if len(m) > 2 else '?'}  {m[1]}" for m in candidates)
        raise SystemExit("several windows match; pass --pid, --hwnd or --first:\n" + listing)
    return candidates[0]


def connected(pid, port):
    """True when `pid` holds an established TCP connection to 127.0.0.1:port."""
    try:
        import psutil
        process = psutil.Process(pid)
        for conn in process.net_connections(kind="tcp"):
            if (conn.status == "ESTABLISHED" and conn.raddr
                    and conn.raddr.port == port and conn.raddr.ip in ("127.0.0.1", "::1")):
                return True
    except Exception:
        return None
    return False


def press_until_joined(handle, pid, presses, interval, port, timeout):
    """Press Enter, checking after each press whether the game joined.

    The menu takes two or three confirmations (Play, account, Join) and an exact
    count is brittle, so the loop stops as soon as the socket exists.
    """
    deadline = time.monotonic() + timeout
    sent = 0
    while sent < presses and time.monotonic() < deadline:
        press(handle)
        sent += 1
        print(f"pressed Enter ({sent}/{presses})")
        time.sleep(interval)
        state = connected(pid, port)
        if state:
            print(f"joined: pid {pid} is connected to port {port} after {sent} press(es)")
            return sent
        if state is None:
            print("psutil is unavailable; cannot confirm the join, stopping the loop")
            return sent
    print(f"gave up after {sent} press(es); not connected to port {port}")
    return sent


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--title", default="Pebble", help="window title substring")
    parser.add_argument("--pid", type=int, default=None, help="only this process's windows")
    parser.add_argument("--hwnd", type=lambda v: int(v, 0), default=None,
                        help="exact window handle, e.g. 0x1a2b3c")
    parser.add_argument("--first", action="store_true", help="take the first match")
    parser.add_argument("--presses", type=int, default=4, help="maximum Enter presses")
    parser.add_argument("--interval", type=float, default=2.0, help="seconds between presses")
    parser.add_argument("--delay", type=float, default=0.0, help="seconds to wait before the first press")
    parser.add_argument("--launch", default=None, help="start this executable first")
    parser.add_argument("--wait", type=float, default=30.0, help="seconds to wait for the window")
    parser.add_argument("--until-join", type=int, default=None, metavar="PORT",
                        help="stop pressing once the game is connected to this local port")
    parser.add_argument("--join-timeout", type=float, default=60.0,
                        help="seconds to keep trying for --until-join (default 60)")
    parser.add_argument("--dry-run", action="store_true", help="report the target, press nothing")
    args = parser.parse_args(argv)

    if args.presses < 0 or args.interval < 0 or args.delay < 0:
        parser.error("presses and delays must not be negative")

    child = None
    if args.launch:
        if not os.path.isfile(args.launch):
            parser.exit(1, f"not an executable: {args.launch}\n")
        if not args.dry_run:
            child = subprocess.Popen([args.launch])
            args.pid = child.pid
            print(f"started {os.path.basename(args.launch)} pid {child.pid}")

    deadline = time.monotonic() + max(args.wait, 0)
    matches = []
    while True:
        matches = find_windows(args.title)
        if matches or time.monotonic() >= deadline:
            break
        time.sleep(0.5)

    handle, name, *_ = choose(matches, args.hwnd, args.first, args.title, args.pid)
    print(f"target {handle:#x} {name!r}")
    if args.dry_run:
        print(f"would press Enter {args.presses} time(s), {args.interval}s apart")
        return 0

    if args.delay:
        time.sleep(args.delay)
    if args.until_join:
        press_until_joined(handle, args.pid, args.presses, args.interval,
                           args.until_join, args.join_timeout)
        return 0
    for index in range(args.presses):
        press(handle)
        print(f"pressed Enter ({index + 1}/{args.presses})")
        if index + 1 < args.presses:
            time.sleep(args.interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

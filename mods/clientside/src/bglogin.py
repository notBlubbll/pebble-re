"""Thin Python shim over the Rust ``bglogin`` tool (background driver).

The driver itself is Rust now and lives in znw_pb-server:
``mods/bglogin/native/`` (one folder per mod, next to this mod's server-owned
siblings).  This module only

- finds the crate through the extra-mod roots (``PEBBLE_EXTRA_MODS`` > the
  sibling ``../znw_pb-server/mods`` > the ``mods/znw`` submodule),
- builds it with ``cargo build --release`` when the binary is missing or stale
  (a hash of the crate sources is stamped next to the binary),
- wraps the binary's subcommands in the small API ``verify_ingame.py`` uses.

The Rust tool keeps every safety rule of the old Python driver: it never
activates or foregrounds a window, never sends global input, and only posts
messages to the one HWND it selected (refusing ambiguous windows).

    python -m mods.clientside.src.bglogin --launch --saves %TEMP%\\throwaway --user znwtest1
    python -m mods.clientside.src.bglogin --pid 1234 --dry-run
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time

REPO_ROOT = Path(__file__).resolve().parents[3]
CRATE_REL = Path("bglogin") / "native"
BINARY_REL = Path("target") / "release" / "bglogin.exe"
STAMP_REL = Path("target") / "release" / ".bglogin-source-hash"
ENV = "PEBBLE_EXTRA_MODS"
ZNW_DIR = "znw_pb-server"


# ------------------------------------------------------------- discovery ---

def extra_mod_roots(environ=None, repo_root=None):
    """Extra-mod roots in precedence order (the same roots native mods use)."""
    repo = Path(repo_root or REPO_ROOT)
    build_pbmod = None
    if repo == REPO_ROOT:
        try:
            from . import build_pbmod
        except ImportError:
            build_pbmod = None
    sources = getattr(build_pbmod, "extra_mod_sources", None)
    if sources is not None:
        return [Path(root) for root, _origin, _entries in sources(environ)]
    env = os.environ if environ is None else environ
    roots = []
    if ENV in env:
        raw = env[ENV]
        if not raw.strip():
            return []
        roots = [Path(part) for part in raw.split(os.pathsep) if part.strip()]
    else:
        roots.append(repo.parent / ZNW_DIR / "mods")
    roots.append(repo / "mods" / "znw" / "mods")
    return roots


def find_crate(environ=None, repo_root=REPO_ROOT):
    """The bglogin crate directory under the first extra-mod root that has it."""
    for root in extra_mod_roots(environ, repo_root):
        candidate = root / CRATE_REL
        if (candidate / "Cargo.toml").is_file():
            return candidate
    return None


def source_files(crate):
    crate = Path(crate)
    files = [crate / "Cargo.toml"]
    if (crate / "Cargo.lock").is_file():
        files.append(crate / "Cargo.lock")
    files.extend(sorted((crate / "src").rglob("*.rs")))
    return [path for path in files if path.is_file()]


def source_hash(crate):
    """SHA-256 over the crate sources (relative names + bytes)."""
    crate = Path(crate)
    digest = hashlib.sha256()
    for path in source_files(crate):
        digest.update(path.relative_to(crate).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def binary_path(crate):
    return Path(crate) / BINARY_REL


def needs_build(crate):
    """True when the binary is missing or was built from other sources."""
    binary = binary_path(crate)
    if not binary.is_file():
        return True
    stamp = Path(crate) / STAMP_REL
    if not stamp.is_file():
        return True
    return stamp.read_text(encoding="utf-8").strip() != source_hash(crate)


def cargo_path():
    found = shutil.which("cargo")
    if found:
        return found
    candidate = Path.home() / ".cargo" / "bin" / ("cargo.exe" if os.name == "nt" else "cargo")
    return str(candidate) if candidate.is_file() else None


def ensure_bglogin(environ=None, repo_root=REPO_ROOT):
    """Find, build when stale, and return the path of the Rust binary."""
    crate = find_crate(environ, repo_root)
    if crate is None:
        roots = ", ".join(str(root) for root in extra_mod_roots(environ)) or "(none)"
        raise RuntimeError(
            "bglogin source not found under the extra-mod roots "
            f"({roots}); expected <root>/bglogin/native/Cargo.toml")
    if needs_build(crate):
        cargo = cargo_path()
        if not cargo:
            raise RuntimeError(
                "cargo not found: install rustup (https://rustup.rs) or build "
                f"{crate} manually with `cargo build --release`")
        print(f"bglogin: building {crate} (cargo build --release)", file=sys.stderr)
        command = [cargo, "build", "--release"]
        if (Path(crate) / "Cargo.lock").is_file():
            command.append("--locked")
        result = subprocess.run(command, cwd=str(crate))
        if result.returncode != 0:
            raise RuntimeError(f"cargo build --release failed in {crate}")
        binary = binary_path(crate)
        if not binary.is_file():
            raise RuntimeError(f"cargo build produced no {binary}")
        (Path(crate) / STAMP_REL).write_text(source_hash(crate), encoding="utf-8")
    return binary_path(crate)


# ------------------------------------------------------------- the tool ---

def _numbers(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    return repr(float(value))


def join_argv(launcher_args, saves, username, password="x", commands=(), game_pid=None,
              hwnd=None, first_frame_timeout=120.0, login_timeout=45.0, world_delay=4.0,
              cwd=None, env=None, window_title="Pebble", park=False, visible=False,
              visible_wait=0.0, resume=False, shots=None, python=None, build=None,
              slow=False):
    """The `bglogin join` argument list for one drive (pure, testable)."""
    argv = ["join", "--json",
            "--saves", str(saves), "--user", username, "--password", password,
            "--cwd", str(cwd or REPO_ROOT), "--python", python or sys.executable,
            "--title", window_title,
            "--wait", _numbers(first_frame_timeout),
            "--login-timeout", _numbers(login_timeout),
            "--world-delay", _numbers(world_delay),
            "--park" if park else "--no-park"]
    if build:
        argv += ["--build", str(build)]
    if slow:
        argv.append("--slow")
    if visible:
        argv += ["--visible", "--visible-wait", _numbers(visible_wait)]
    if resume:
        argv.append("--resume")
    if shots:
        argv += ["--shots", str(shots)]
    if hwnd is not None:
        argv += ["--hwnd", str(hwnd)]
    if game_pid is not None:
        argv += ["--game-pid", str(game_pid)]
    for arg in launcher_args:
        argv += ["--launcher-arg", str(arg)]
    for text in commands:
        argv += ["--command", str(text)]
    for key, value in (env or {}).items():
        argv += ["--env", f"{key}={value}"]
    return argv


def _parse_events(stdout):
    events = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            events.append({"event": "text", "text": line})
            continue
        events.append(event if isinstance(event, dict) else {"event": "value", "value": event})
    return events


def _error_text(events, proc, argv):
    for event in reversed(events):
        if event.get("event") == "error" and event.get("error"):
            return event["error"]
        if event.get("event") == "log" and event.get("message"):
            return event["message"]
    return (f"bglogin {' '.join(str(arg) for arg in argv)} failed with exit code "
            f"{proc.returncode}: {(proc.stderr or '').strip()}")


def _events(argv, environ=None):
    """Run one subcommand, return its JSON events, raise on failure."""
    binary = ensure_bglogin(environ)
    proc = subprocess.run([str(binary), *[str(arg) for arg in argv]],
                          capture_output=True, text=True)
    events = _parse_events(proc.stdout)
    if proc.returncode != 0:
        raise RuntimeError(_error_text(events, proc, argv))
    return events


def _last(events, key, default=None):
    for event in reversed(events):
        if key in event:
            return event[key]
    return default


def read_text(path, limit=200_000):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def account_file(saves):
    """The remembered account file, if the client has signed in before."""
    file = _last(_events(["account", "--json", "--saves", str(saves)]), "file")
    return Path(file) if file else None


def account_name(path):
    if not path:
        return None
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("name")
    except (OSError, ValueError):
        return None


class Session:
    """A client launched (or adopted) by `join_world`."""

    def __init__(self, hwnd, game_pid, launcher_pid, saves, username):
        self.hwnd = hwnd
        self.game_pid = game_pid
        self.launcher_pid = launcher_pid
        self.saves = Path(saves)
        self.username = username

    def alive(self):
        if not self.game_pid:
            return False
        try:
            return bool(_last(_events(["status", "--json", "--pid", str(self.game_pid)]), "alive"))
        except (RuntimeError, OSError):
            return False

    def close(self):
        """Close only the client this session started (and its launcher)."""
        if not self.game_pid and not self.launcher_pid:
            return
        try:
            _events(["close", "--json", "--pid", str(self.game_pid),
                     "--launcher-pid", str(self.launcher_pid)])
        except (RuntimeError, OSError):
            pass


def join_world(launcher_args, saves, username, password="x", commands=(), game_pid=None,
               hwnd=None, first_frame_timeout=120.0, login_timeout=45.0, world_delay=4.0,
               cwd=None, env=None, window_title="Pebble", park=False, visible=False,
               visible_wait=0.0, resume=False, shots=None, log=print, build=None,
               slow=False):
    """Launch the modded client and drive it into a world, without focus.

    Returns a `Session`; the caller owns closing it.
    """
    argv = join_argv(launcher_args, saves, username, password, commands=commands,
                     game_pid=game_pid, hwnd=hwnd, first_frame_timeout=first_frame_timeout,
                     login_timeout=login_timeout, world_delay=world_delay, cwd=cwd, env=env,
                     window_title=window_title, park=park, visible=visible,
                     visible_wait=visible_wait, resume=resume, shots=shots, build=build,
                     slow=slow)
    binary = ensure_bglogin()
    events_path = Path(saves) / "bglogin-events.jsonl"
    final = None
    error = None
    # A pipe would never reach EOF: the launched game inherits the write end
    # from the tool and outlives it.  A file has no such lifetime, and the
    # tool's process handle still tells us when the drive is over.
    with open(events_path, "w", encoding="utf-8") as stream:
        proc = subprocess.Popen([str(binary), *argv], stdout=stream,
                                stderr=subprocess.STDOUT)
        timeout = float(first_frame_timeout) + float(login_timeout) + 300.0
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            partial = _parse_events(events_path.read_text(encoding="utf-8", errors="replace"))
            client = next((event for event in reversed(partial)
                           if event.get("event") == "client" and event.get("pid")), None)
            if client:
                try:
                    _events(["close", "--json", "--pid", str(client["pid"])])
                except (RuntimeError, OSError):
                    pass
            raise RuntimeError(f"bglogin join timed out after {timeout:.0f}s") from None
    for line in events_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            log(line)
            continue
        if not isinstance(event, dict):
            log(str(event))
        elif "event" not in event and {"hwnd", "pid", "launcher_pid"} <= set(event):
            final = event
        elif event.get("event") == "log":
            log(event.get("message", ""))
        elif event.get("event") == "launch":
            log("launch: " + " ".join(event.get("command") or []))
        elif event.get("event") == "client":
            log(f"client: hwnd {event.get('hwnd', 0):#x} pid {event.get('pid')}")
        elif event.get("event") == "shot":
            log(f"shot {event.get('path')}")
        elif event.get("event") == "command":
            log(f"command: {event.get('text')!r}")
        elif event.get("event") == "error":
            error = event.get("error") or error
    if code != 0 or final is None:
        raise RuntimeError(error or f"bglogin join failed (exit code {code})")
    return Session(final["hwnd"], final["pid"], final["launcher_pid"], saves, username)


def press_enter(hwnd):
    _events(["key", "--json", "--hwnd", str(hwnd), "--enter"])


def press_tab(hwnd):
    _events(["key", "--json", "--hwnd", str(hwnd), "--tab"])


def press_back(hwnd):
    _events(["key", "--json", "--hwnd", str(hwnd), "--back"])


def run_command(hwnd, text, settle=1.0, build=None, slow=False):
    """Open chat, replace any remembered compose text, send `text`.

    Build 2001 opens chat with T (Enter is the Game Menu in the world).
    """
    argv = ["command", "--json", "--hwnd", str(hwnd), "--text", text,
            "--settle", _numbers(settle)]
    if build:
        argv += ["--build", str(build)]
    if slow:
        argv.append("--slow")
    _events(argv)


def hold_key(hwnd, vk, seconds, interval=0.03):
    _events(["hold", "--json", "--hwnd", str(hwnd), "--key", str(vk),
             "--seconds", _numbers(seconds), "--interval", _numbers(interval)])


def mouse_move(hwnd, dx, dy=0, steps=20, interval=0.01):
    _events(["mouse", "--json", "--hwnd", str(hwnd), "--dx", str(dx),
             "--dy", str(dy), "--steps", str(steps), "--interval", _numbers(interval)])


def click(hwnd, x=None, y=None, right=False):
    """Post a click at the window centre (or at client ``x``/``y``).

    Uses posted ``WM_LBUTTONDOWN``/``WM_LBUTTONUP`` messages (``WM_RBUTTON*``
    with ``right=True``): the window is never focused and the pointer never
    moves.
    """
    argv = ["click", "--json", "--hwnd", str(hwnd)]
    if x is not None:
        argv += ["--x", str(x)]
    if y is not None:
        argv += ["--y", str(y)]
    if right:
        argv += ["--right"]
    _events(argv)


def drag(hwnd, x0=None, y0=None, x1=None, y1=None, dx=0, dy=0, steps=24, interval=0.01,
         right=False):
    """Post a left-button drag at client coordinates (no cursor, no focus).

    From ``(x0, y0)`` (default: the window centre) to ``(x1, y1)``, or by
    ``dx``/``dy`` when no end point is given: ``WM_MOUSEMOVE`` to the start,
    ``WM_LBUTTONDOWN``, ``steps`` moves carrying ``MK_LBUTTON``, then
    ``WM_LBUTTONUP``.
    """
    argv = ["drag", "--json", "--hwnd", str(hwnd)]
    for name, value in (("x0", x0), ("y0", y0), ("x1", x1), ("y1", y1)):
        if value is not None:
            argv += [f"--{name}", str(value)]
    if x1 is None and y1 is None:
        argv += ["--dx", str(dx), "--dy", str(dy)]
    argv += ["--steps", str(steps), "--interval", _numbers(interval)]
    if right:
        argv += ["--right"]
    _events(argv)


def screenshot(hwnd, path):
    """Save a PrintWindow capture of `hwnd` to `path` (works without focus)."""
    try:
        _events(["shot", "--json", "--hwnd", str(hwnd), "--out", str(path)])
    except (RuntimeError, OSError):
        return None
    return Path(path) if Path(path).is_file() else None


# ------------------------------------------------------------------ cli ---

def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--title", default="Pebble", help="window title substring")
    parser.add_argument("--pid", type=int, default=None,
                        help="launcher or game pid; descendants are searched too")
    parser.add_argument("--hwnd", type=lambda value: int(value, 0), default=None)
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
        session = join_world(shlex.split(args.launcher_args), args.saves,
                             args.user or "agent1", args.password,
                             commands=args.command, first_frame_timeout=args.wait,
                             resume=args.resume)
        print(f"joined: pid {session.game_pid} hwnd {session.hwnd:#x}")
        return 0

    find_args = ["find", "--json", "--title", args.title, "--wait", _numbers(args.wait)]
    if args.pid is not None:
        find_args += ["--pid", str(args.pid)]
    if args.hwnd is not None:
        find_args += ["--hwnd", hex(args.hwnd)]
    if args.first:
        find_args.append("--first")
    target = _events(find_args)[-1]
    print(f"target {target['hwnd']:#x} pid {target['pid']} {target['title']!r}")
    if args.dry_run:
        print("would drive the menu" + (f" and sign in as {args.user}" if args.user else ""))
        return 0
    if args.user and args.saves:
        _events(["login", "--json", "--hwnd", str(target["hwnd"]), "--saves", str(args.saves),
                 "--user", args.user, "--password", args.password])
    elif args.user:
        parser.error("--user needs --saves (or --launch)")
    for text in args.command:
        run_command(target["hwnd"], text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

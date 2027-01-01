"""Launch Pebble with the built-in Python clientside patches.

The installed game file is only ever read. `--launch` defaults to memory mode:
it starts a pristine Pebble suspended, applies the built-in Python patch
definitions to that child's mapped image with ASLR-safe RVAs, and resumes it.
`--copy` is the optional on-disk mode: it writes `<first-mod>-<modset hash>.exe`
into a cache directory and reuses it only when the cached hash matches.
Custom `.pbmod` manifests can still be supplied with `--mod` / `--mods-dir`.

    python -m mods.clientside.src.launcher --list
    python -m mods.clientside.src.launcher --dry-run
    python -m mods.clientside.src.launcher --launch --local
    python -m mods.clientside.src.launcher --launch --proxy
    python -m mods.clientside.src.launcher --launch --copy

No file on disk is modified in memory mode and no code is injected from another
process; only the suspended child's own mapped image is patched.
"""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

from . import builds, caves, memory_patch, native_mods, pbmod, world_size_1602

BUILD = str(builds.by_id(builds.DEFAULT_ID).number)


def _installed_root():
    build = builds.by_id(builds.DEFAULT_ID)
    exe = build.find_exe()
    return exe.parent if exe else build.installed_root()

_INSTALLED = _installed_root()
DEFAULT_ASSETS = _INSTALLED / "assets"
DEFAULT_GAME = _INSTALLED / "Pebble.exe"
DEFAULT_CACHE = Path(os.environ.get("TEMP", ".")) / "opencode" / "pbmod-cache"
REPO_ROOT = Path(__file__).resolve().parents[3]
LOCAL_EMULATOR_PORT = "28444"
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")


def worldedit_routing_for(args):
    """Resolve --worldedit-routing: explicit choice, else by launch preset."""
    choice = getattr(args, "worldedit_routing", "auto")
    if choice in ("local", "server"):
        return choice
    if getattr(args, "local", False):
        return "local"
    if getattr(args, "proxy", False):
        return "server"
    server = args.server or os.environ.get("PEBBLE_SERVER") or ""
    host, sep, port = server.rpartition(":")
    if (sep and port == LOCAL_EMULATOR_PORT
            and host.strip("[]") in LOOPBACK_HOSTS):
        return "local"
    return "server"


def discover(explicit, directory):
    paths = [Path(p) for p in explicit]
    if directory:
        paths.extend(sorted(Path(directory).glob("*.pbmod")))
    if not paths:
        raise SystemExit("No mods: pass --mod FILE or --mods-dir DIR")
    return paths


def load_mods(args, source, on_skip=None):
    from . import build_pbmod
    if args.mod or args.mods_dir:
        mods = [pbmod.load(p) for p in discover(args.mod, args.mods_dir)]
    else:
        if source is None:
            raise SystemExit(f"Game executable not found: {args.game}")
        mods = build_pbmod.default_mods(
            source, getattr(args, "worldedit_routing", "local"),
            extra_mods=not getattr(args, "no_extra_mods", False),
            build=getattr(args, "build", None), on_skip=on_skip)
    if getattr(args, "archived", False):
        if source is None:
            raise SystemExit(f"Game executable not found: {args.game}")
        mods = mods + build_pbmod.archived_mods(source, build=getattr(args, "build", None))
    return mods


def print_extra_sources(mods):
    """Print each loaded extra mod with its origin (and the submodule hint)."""
    from . import build_pbmod
    for mod in mods:
        if "origin" in mod:
            print(f"extra mod {mod.get('module', mod['name'])} {mod['version']} "
                  f"from {mod['origin']}")
    hint = build_pbmod.submodule_hint()
    if hint:
        print(hint)


def build(game, mods, cache):
    """Return the path of the patched executable, creating it if needed."""
    source = game.read_bytes()
    patched, report = pbmod.apply_mods(source, mods)
    if len(patched) > len(source):
        patched = pbmod.make_copy_loadable(patched)
    # The key must cover the patch bytes, not just the names: editing a mod
    # without bumping its version must still produce a different output file,
    # otherwise the never-overwrite guard blocks the rebuild.
    modset = hashlib.sha256(b"".join(
        m["target_sha256"].encode() + m["name"].encode() + m["version"].encode()
        + b"".join((p.get("va") or p["offset"]).to_bytes(8, "little") + p["patch"]
                   for p in m["patches"])
        for m in mods)).hexdigest()[:10]
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / f"{mods[0]['name']}-{modset}.exe"
    digest = hashlib.sha256(patched).hexdigest()
    if target.exists():
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{target} exists with different contents; refusing to overwrite it")
        return target, report, True
    with target.open("xb") as out:
        out.write(patched)
    return target, report, False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, default=None,
                        help=f"unmodified Pebble.exe (default: the {BUILD} install at {DEFAULT_GAME}, "
                             "or the temp install of --build); its build is identified by SHA-256")
    parser.add_argument("--build", default=None, choices=builds.ids(),
                        help="target build id (default: identify --game by its SHA-256, "
                             "else 2001); 2001 enables its settings schema, turns off "
                             "the vendor startup diagnostics and opens chat with T")
    parser.add_argument("--mod", action="append", default=[], metavar="FILE.pbmod",
                        help="optional .pbmod package (repeatable); default: built-in Python mods")
    parser.add_argument("--mods-dir", type=Path, default=None,
                        help="optional directory of *.pbmod packages instead of built-in mods")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--saves", type=Path, default=None, help="PEBBLE_SAVES for the launched copy")
    parser.add_argument("--assets", type=Path, default=None,
                        help="assets directory (default: next to --game)")
    parser.add_argument("--server", default=None, help="PEBBLE_SERVER, e.g. 127.0.0.1:28444")
    parser.add_argument("--server-name", default=None, help="PEBBLE_SERVER_NAME shown on the title screen")
    parser.add_argument("--web-url", default=None, help="PEBBLE_WEB_URL for the login endpoint")
    parser.add_argument("--local", action="store_true",
                        help="preset: local emulator 127.0.0.1:28444 + web 28081 + _re/local-profile saves")
    parser.add_argument("--proxy", action="store_true",
                        help="preset: local proxy 127.0.0.1:28443 + official website")
    parser.add_argument("--worldedit-routing", "--worledit-routing",
                        choices=("auto", "local", "server"), default="auto",
                        help="how `//` lines are handled: local routes WorldEdit "
                             "`//pos1`, `//set`, `//undo`, `//replace` to our "
                             "emulator's dot commands, server leaves them untouched "
                             "for the server's own WorldEdit, auto picks by preset "
                             "(default: auto)")
    parser.add_argument("--launch", action="store_true", help="start the patched client")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--memory", action="store_true",
                      help="patch the suspended process's memory (default for --launch)")
    mode.add_argument("--copy", action="store_true",
                      help="optional on-disk patched-copy mode instead of memory patches")
    parser.add_argument("--login-as", metavar="NAME",
                        help="resume a matching saved 2801 account on the local preset without taking focus")
    parser.add_argument("--autologin", action="store_true",
                        help="resume the saved session on local 2801; automate the menu on older builds")
    parser.add_argument("--autologin-presses", type=int, default=4,
                        help="maximum Enter presses (default 4)")
    parser.add_argument("--autologin-title", default="Pebble",
                        help="window title substring for the automation (default Pebble)")
    parser.add_argument("--dry-run", action="store_true", help="verify everything, write nothing")
    parser.add_argument("--list", action="store_true", help="show the patches in each mod")
    parser.add_argument("--archived", action="store_true",
                        help="also load archived mods (not in the default roster)")
    parser.add_argument("--no-extra-mods", action="store_true",
                        help="skip extra mods (znw_pb-server mods/ (mods/znw submodule) and PEBBLE_EXTRA_MODS)")
    parser.add_argument("--world-size", type=int, default=None, metavar="BLOCKS",
                        help="experimental opt-in: set the world chunk-grid width "
                             f"({world_size_1602.MIN_BLOCKS}..{world_size_1602.MAX_BLOCKS} "
                             "blocks, multiple of 16) so the horizontal wrap moves; "
                             "not part of the default roster")
    parser.add_argument("--native-mods", default=None, metavar="IDS",
                        help="experimental opt-in: compiled Rust native mods "
                             "(comma list of hook ids, or 'all'; env "
                             f"{native_mods.ENV}). Default off: the historical "
                             "byte-patch roster is used unchanged, except for "
                             "hooks a mod declares native-by-default.")
    parser.add_argument("--no-native", action="store_true",
                        help="disable every native hook, including the ones "
                             "enabled by default for a mod; the Python stubs "
                             "are used (ignores --native-mods and "
                             f"{native_mods.ENV})")
    parser.add_argument("--layout", choices=("streamed", "normal", "none"), default="streamed",
                        help="PEBBLE_LAYOUT for the launched client: streamed (default, "
                             "2496-block wrap), normal (1248-block wrap) or none (leave it "
                             "unset)")
    parser.add_argument("--no-telemetry", action="store_true",
                        help="set PEBBLE_NO_DIAGNOSTICS=1: the client sends no startup "
                             "diagnostics, game-start, crash or report records at all "
                             "(without it, --local lets the loopback web listener catch "
                             "them; 2001 always opts out)")
    parser.add_argument("--reset-gpu", action="store_true",
                        help="2001 only: set PEBBLE_RESET_GPU=1 so a stuck gpu.lock / "
                             "gpu-attempts.txt retry state is cleared on this launch")
    parser.add_argument("--browser-login", action="store_true",
                        help="set PEBBLE_BROWSER_LOGIN=1: the client uses the browser "
                             "device-code sign-in instead of the password form")
    args = parser.parse_args(argv)
    if args.game is None or args.assets is None:
        target = builds.by_id(args.build) if args.build else builds.by_id(builds.DEFAULT_ID)
        if args.game is None:
            args.game = target.find_exe() or DEFAULT_GAME
        if args.assets is None:
            args.assets = (args.game.parent / "assets" if args.game.is_file()
                           else DEFAULT_ASSETS)
    if args.local and args.proxy:
        parser.error("choose either --local or --proxy")
    if args.no_native and args.native_mods is not None:
        parser.error("--no-native and --native-mods are mutually exclusive")
    saves_given = args.saves is not None
    if args.local:
        args.server = args.server or "127.0.0.1:28444"
        args.server_name = args.server_name or "Pebble custom"
        args.web_url = args.web_url or "http://127.0.0.1:28081"
        if args.saves is None:
            args.saves = REPO_ROOT / "_re" / "local-profile"
    if args.proxy:
        args.server = args.server or "127.0.0.1:28443"
        args.server_name = args.server_name or "Pebble proxy"
        args.web_url = args.web_url or "https://pebbleworlds.com"
    args.worldedit_routing = worldedit_routing_for(args)
    if not (args.launch or args.copy or args.list or args.dry_run):
        args.list = True
    source = args.game.read_bytes() if args.game.is_file() else None
    target_build = builds.resolve(args.build, source)
    resume_name = None
    if args.login_as is not None or (args.autologin and args.local and target_build.id == "2801"):
        if (not args.local or not args.launch or args.browser_login or args.no_native or args.copy or target_build.id != "2801"
                or args.server != "127.0.0.1:28444" or args.web_url != "http://127.0.0.1:28081"):
            parser.error("--login-as requires --launch --local on 2801 with the default local endpoints")
        from . import autologin
        try:
            resume_name = autologin.require_local_account(args.saves, args.login_as)
        except ValueError as exc:
            parser.error(str(exc))
        args.autologin = False
    if args.local and not saves_given and target_build.id != builds.DEFAULT_ID:
        # The default build is the user's own game (its normal saves root is
        # fine).  A non-default client can sign in with its built-in default
        # account, so it only ever runs against a throwaway saves root.
        parser.error(f"--local with build {target_build.id} needs an explicit --saves: "
                     "the client can sign in with its built-in default account, "
                     "so only a throwaway saves root is safe")
    skipped = []

    def report_skip(name, build_id):
        skipped.append(name)
        print(f"skipped {name}: no table for build {build_id}")

    if args.dry_run:
        print(f"Build {target_build.id} ({target_build.number}) from {args.game}")
    mods = load_mods(args, source, on_skip=report_skip)
    if args.world_size is not None:
        if source is None:
            raise SystemExit(f"Game executable not found: {args.game}")
        mods = mods + [world_size_1602.make_mod(source, args.world_size)]
    requested = native_mods.resolve_requested(args.native_mods, no_native=args.no_native,
                                              build=target_build, mods=mods)
    if resume_name:
        requested = list(dict.fromkeys([*requested, "session_resume.title",
                                        "session_resume.server", "session_resume.play"]))
    native_hooks = native_mods.select(requested, build=target_build)
    if native_hooks:
        mods = native_mods.filter_mods(mods, native_mods.excluded_patches(native_hooks))
    if native_hooks and args.copy:
        parser.error("--native-mods needs memory mode (--launch without --copy)")
    if args.list:
        for mod in mods:
            origin = f"[{mod['origin']}] " if "origin" in mod else ""
            print(f"{origin}{mod['name']} {mod['version']}  target build {mod['target_build']}")
            if mod["description"]:
                print(f"  {mod['description']}")
            for patch in mod["patches"]:
                location = (f"{patch['va']:#x}" if "va" in patch
                            else f"off {patch.get('offset', 0):#x}")
                print(f"  {patch['name']:32} {location:16}  "
                      f"{patch['original'].hex()} -> {patch['patch'].hex()}")
        for hook in native_hooks:
            print(f"native {hook['id']}  hook {hook['hook_va']}  -> "
                  f"{hook['trampoline_export']}  [{hook.get('source', '?')}]")
        return 0

    if args.dry_run:
        if source is None:
            raise SystemExit(f"Game executable not found: {args.game}")
        _patched, report = pbmod.apply_mods(source, mods, allow_mapped=not args.copy)
        if native_hooks:
            # Before anything is started: each hook's `original` must be the
            # bytes at its site in this build (after the byte patches).
            native_mods.verify_sites(_patched, mods, native_hooks)
        line = f"Verified {len(report)} patches from {len(mods)} mod(s)"
        if skipped:
            line += f", skipped {len(skipped)}"
        print(line)
        if not args.no_extra_mods:
            print_extra_sources(mods)
        print(f"WorldEdit routing: {args.worldedit_routing}")
        verified, proposed = caves.audit_status(target_build.id)
        cave_line = (f"caves {target_build.id}: {len(verified)} runtime-verified, "
                     f"{len(proposed)} proposed")
        if proposed:
            cave_line += f" ({', '.join(proposed)})"
        print(cave_line)
        if native_hooks:
            print(f"native: {len(native_hooks)} hooks from "
                  f"{len({hook['mod'] for hook in native_hooks})} mods; "
                  f"byte patches: {len(report)}")
            for hook in native_hooks:
                omitted = ", ".join(f"{mod}/{patch}"
                                    for mod, patch in hook["exclude_patches"])
                print(f"native hook {hook['id']} at {hook['hook_va']} -> "
                      f"{hook['trampoline_export']} (omits: {omitted or 'none'}) "
                      f"[{hook.get('source', '?')}]")
            if any(hook["id"].endswith(".immune") for hook in native_hooks):
                print("native actor-hit hook active (immune hook -> pebble_native.dll)")
        print("Nothing written; no game process started.")
        return 0

    target = args.game
    report = []
    if args.copy:
        if source is None:
            raise SystemExit(f"Game executable not found: {args.game}")
        target, report, reused = build(args.game, mods, args.cache)
        print(f"{'Reused' if reused else 'Created'} {target} ({len(report)} patches, "
              f"{sum(len(p['patch']) for m in mods for p in m['patches'])} bytes changed)")
        if not args.launch:
            return 0

    if args.launch and args.saves:
        Path(args.saves).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.pop("PEBBLE_RESUME_NAME", None)
    if resume_name:
        env["PEBBLE_RESUME_NAME"] = resume_name
    env["PEBBLE_ASSETS"] = str(args.assets)
    env["PEBBLE_HANDED_OFF"] = "1"  # keep the updater from handing off to the installed build
    env["PEBBLE_BROWSER_LOGIN"] = "1" if args.browser_login else "0"
    if args.no_telemetry:
        env["PEBBLE_NO_DIAGNOSTICS"] = "1"
    elif args.local and target_build.id != "2001":
        # In --local mode PEBBLE_WEB_URL points at our own web listener, so the
        # startup diagnostics / game-start / crash / report records are caught
        # locally (never the vendor); drop an inherited opt-out so they are.
        env.pop("PEBBLE_NO_DIAGNOSTICS", None)
    elif target_build.id == "2001":
        # 2001 keeps its historical opt-out (its diagnostics path was never
        # verified against our listener).
        env["PEBBLE_NO_DIAGNOSTICS"] = "1"
    if target_build.id == "2001":
        # The 2001 client also writes gpu.lock and gpu-attempts.txt into the
        # saves root.
        if args.reset_gpu:
            env["PEBBLE_RESET_GPU"] = "1"
    for key, value in (("PEBBLE_SERVER", args.server), ("PEBBLE_SERVER_NAME", args.server_name),
                       ("PEBBLE_WEB_URL", args.web_url),
                       ("PEBBLE_SAVES", str(args.saves) if args.saves else None)):
        if value:
            env[key] = value
    # The layout selector (0x14171f4e0) reads PEBBLE_LAYOUT; streamed forces the
    # 156-chunk/2496-block mode 3 whatever the client's legacy flag is.
    if args.layout == "none":
        env.pop("PEBBLE_LAYOUT", None)
    else:
        env["PEBBLE_LAYOUT"] = args.layout
    # A hidden parent passes SW_HIDE down through STARTUPINFO, so the game's
    # window starts hidden and can never be focused - which is why pressing did
    # nothing. Force a normal show state for the child.
    startup = None
    if os.name == "nt":
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 1  # SW_SHOWNORMAL
    if args.launch and not args.copy:
        if os.name != "nt":
            raise SystemExit("memory patching is Windows-only; use --copy")
        if source is None:
            raise SystemExit(f"Game executable not found: {args.game}")
        _patched, report = pbmod.apply_mods(source, mods, allow_mapped=True)
        if native_hooks:
            # Fail here, on the file, rather than inside the suspended process.
            native_mods.verify_sites(_patched, mods, native_hooks)
        plan = native_mods.prepare(native_hooks) if native_hooks else None
        game = memory_patch.launch_patched(
            args.game, mods, env, cwd=args.game.parent, startupinfo=startup,
            native=plan)
        print(f"Started {args.game.name} pid {game.pid} "
              f"(memory: {len(report)} patches from {len(mods)} mod(s))")
        native_report = getattr(game, "native_report", None)
        if plan and native_report:
            print(f"native: injected {Path(plan['dll']).name} at "
                  f"{native_report['dll_base']:#x} "
                  f"({len(native_report['hooks'])} hook(s), "
                  f"thunk page {native_report['thunk_base']:#x})")
            for hook in native_report["hooks"]:
                sled = (f" -> sled {hook['sled_va']:#x}"
                        if hook.get("sled_va") else "")
                print(f"native: hook {hook['id']} at {hook['hook_va']:#x} -> thunk "
                      f"{hook['thunk_va']:#x} -> trampoline {hook['trampoline_va']:#x}{sled}")
    elif args.launch:
        game = subprocess.Popen([str(target)], cwd=str(target.parent), env=env,
                                startupinfo=startup)
        print(f"Started {target.name} pid {game.pid}")
    else:
        return 0
    if args.autologin:
        if target_build.id == "2001":
            print("autologin: build 2001 has no title-menu sign-in to press; use "
                  "`bglogin join --build 2001` (the form is driven there)", file=sys.stderr)
        else:
            # The menu has no skip flag, so drive the window we just started. Targeting
            # the pid matters: several clients can run and all are titled "Pebble".
            import threading
            from . import autologin
            threading.Thread(target=autologin.main, daemon=True, kwargs={"argv": [
                "--title", args.autologin_title,
                "--pid", str(game.pid),
                "--presses", str(args.autologin_presses),
                "--until-join", env.get("PEBBLE_SERVER", "").rsplit(":", 1)[-1] or "28443",
            ]}).start()
    return game.wait()


if __name__ == "__main__":
    raise SystemExit(main())

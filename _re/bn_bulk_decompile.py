"""Robust, resumable full-function decompilation of a Binary Ninja target.

Runs headless BN (via bnlib), analyses the binary once, saves the analysis
database, then decompiles every function to its own file.  The job can be
killed at any moment and simply re-run: finished functions are skipped, the
database is reused, and a function that hangs or crashes the process is
recorded in a stuck-list so the rest of the job can continue.

Run with the BN interpreter (system Python only works for --help):

    "<BN_PY>" _re\\bn_bulk_decompile.py

What it writes (all gitignored):

    _re/decompiled/current/<name>__<addr>.c   one HLIL dump per function
    _re/decompiled/current/_decompilation-meta.json
                                             build hash / level / timestamps
    _re/decompiled/current/_failures.txt      functions that raised (retried on
                                             the next run)
    _re/decompiled/current/_stuck.txt         functions skipped after a hang or
                                             hard crash (see --retry-stuck)
    _re/decompiled/current/_current.marker    live progress marker; a leftover
                                             marker marks that function stuck
    _re/decompiled/current/_run.lock         concurrency guard
    _re/binaries/Pebble-<sha256>.bndb         BN analysis database

Resume semantics: files are written atomically (<file>.c.part -> os.replace),
so any existing .c file is complete.  A re-run skips complete files and
re-queues everything else.  The database is saved right after analysis and
reused on every later run.

Exit codes:
    0  run completed, nothing failed
    1  run completed, but some functions failed or remain stuck
    2  usage / hash mismatch / output-directory ownership problem
    3  Binary Ninja failed to initialise (license/bootstrap)
    4  a function exceeded --func-timeout and was recorded as stuck
    5  database could not be opened or saved
    130 interrupted (Ctrl+C); progress is resumable

Examples:
    # full run (rerun the same command after any interruption)
    "<BN_PY>" _re\\bn_bulk_decompile.py

    # small verification subset
    "<BN_PY>" _re\\bn_bulk_decompile.py --limit 5

    # retry functions recorded as stuck
    "<BN_PY>" _re\\bn_bulk_decompile.py --retry-stuck

    # rebuild the database from the binary (keeps the old one aside)
    "<BN_PY>" _re\\bn_bulk_decompile.py --reanalyze
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import sys
import threading
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bnlib  # noqa: E402  (needs HERE on sys.path)

SCRIPT_VERSION = 1
CURRENT_SHA256 = "7749e10c25cd3f271e0388af6e32d9b91c95db97cbbcf4f077e4b72f370a7dca"
DEFAULT_BINARY = os.path.join(REPO, "Pebble.exe")
DEFAULT_OUT = os.path.join(HERE, "decompiled", "current")
DEFAULT_DB_DIR = os.path.join(HERE, "binaries")

META_FILE = "_decompilation-meta.json"
FAILURES_FILE = "_failures.txt"
STUCK_FILE = "_stuck.txt"
MARKER_FILE = "_current.marker"
LOCK_FILE = "_run.lock"

EXIT_OK = 0
EXIT_PARTIAL = 1
EXIT_USAGE = 2
EXIT_BN = 3
EXIT_STUCK = 4
EXIT_DB = 5


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def die(msg, code):
    sys.stderr.write(msg.rstrip() + "\n")
    sys.stderr.flush()
    raise SystemExit(code)


def fmt_dur(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h{m:02d}m{s:02d}s" if h else f"{m}m{s:02d}s"


def sha256_file(path, chunk=1 << 20):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def target_path(out_dir, name, addr):
    """Same naming convention as the existing _re/decompiled dumps."""
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in name)
    safe = safe[:120].rstrip("._") or "sub"
    return os.path.join(out_dir, f"{safe}__{addr:x}.c")


def atomic_write(path, text):
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def decompile_one(func, level):
    il = func.hlil if level == "hlil" else func.mlil
    if il is None:
        raise RuntimeError(f"no {level.upper()} available")
    text = str(il)
    if not text.strip():
        raise RuntimeError(f"empty {level.upper()}")
    return text


# --------------------------------------------------------------------------
# stuck list / marker / lock / meta
# --------------------------------------------------------------------------
def read_stuck(path):
    entries = {}
    if not os.path.exists(path):
        return entries
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                entries[int(line.split()[0], 16)] = line
            except ValueError:
                continue
    return entries


def write_stuck(path, entries):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# functions skipped by bn_bulk_decompile.py; remove a line to retry it\n")
        for addr in sorted(entries):
            fh.write(entries[addr] + "\n")
    os.replace(tmp, path)


def write_marker(path, addr, name):
    tmp = path + ".tmp"
    payload = {
        "addr": f"0x{addr:x}",
        "name": name,
        "pid": os.getpid(),
        "ts": time.time(),
    }
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def clear_marker(path):
    for candidate in (path, path + ".tmp"):
        try:
            os.remove(candidate)
        except OSError:
            pass


def absorb_marker(marker_path, stuck_path, stuck, record):
    """A marker left behind means the previous run died inside that function."""
    if not os.path.exists(marker_path):
        return
    addr = name = None
    try:
        with open(marker_path, encoding="utf-8", errors="replace") as fh:
            info = json.load(fh)
        addr = int(str(info.get("addr")), 16)
        name = str(info.get("name", "?"))
    except Exception:
        pass
    os.remove(marker_path)
    if addr is not None and record:
        stuck[addr] = f"0x{addr:x}\t{name}\t(crashed or was killed mid-decompile)"
        write_stuck(stuck_path, stuck)
        log(f"leftover marker: {name} @ {addr:#x} assumed crashed -> recorded in {STUCK_FILE} "
            f"(use --retry-stuck to attempt it again)")


def pid_alive(pid):
    pid = int(pid)
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    k32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = k32.OpenProcess(0x1000, 0, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        code = ctypes.c_uint32()
        if k32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return code.value == 259  # STILL_ACTIVE
        return True
    finally:
        k32.CloseHandle(handle)


def acquire_lock(path, force):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                info = json.load(fh)
        except Exception:
            info = {}
        pid = info.get("pid")
        if pid and pid_alive(pid) and not force:
            die(f"another run appears to be active (pid {pid}, lock {path}); "
                f"pass --force-lock to override", EXIT_USAGE)
        log(f"taking over stale lock{f' from pid {pid}' if pid else ''}")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"pid": os.getpid(), "started": time.time(), "script": SCRIPT_VERSION}, fh)


def release_lock(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            info = json.load(fh)
        if info.get("pid") == os.getpid():
            os.remove(path)
    except OSError:
        pass
    except Exception:
        pass


def check_meta(out_dir, binary, sha, level, force):
    path = os.path.join(out_dir, META_FILE)
    meta = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                meta = json.load(fh)
        except Exception:
            meta = {}
    prev_sha = meta.get("sha256")
    prev_level = meta.get("level", "hlil")
    if not force:
        if prev_sha and sha and prev_sha != sha:
            die(f"output directory belongs to a different build:\n"
                f"  {out_dir}\n"
                f"  recorded sha256: {prev_sha}\n"
                f"  current  sha256: {sha}\n"
                f"move the directory aside (or pass --force to mix the outputs)", EXIT_USAGE)
        if prev_sha and prev_level != level:
            die(f"output directory was produced with IL level {prev_level!r}, "
                f"this run uses {level!r}; move it aside or pass --force", EXIT_USAGE)
    if not meta:
        existing = [n for n in os.listdir(out_dir) if n.endswith(".c")]
        if existing and not force:
            die(f"{out_dir} already contains {len(existing)} .c files but no {META_FILE}; "
                f"pass --force to adopt them", EXIT_USAGE)
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    new_meta = {
        "binary": binary,
        "sha256": sha,
        "level": level,
        "script_version": SCRIPT_VERSION,
        "created": meta.get("created", now),
        "updated": now,
    }
    atomic_write(path, json.dumps(new_meta, indent=1) + "\n")
    return new_meta


# --------------------------------------------------------------------------
# per-function watchdog
# --------------------------------------------------------------------------
class FunctionWatchdog(threading.Thread):
    """Kills the process if one function decompile runs longer than `timeout`.

    BN decompilation runs in C and cannot be interrupted from Python, so the
    only safe escape is os._exit(); the stuck function is recorded first and
    the job resumes past it on the next run.
    """

    def __init__(self, timeout, on_stuck):
        super().__init__(daemon=True, name="bn-func-watchdog")
        self.timeout = timeout
        self.on_stuck = on_stuck
        self._addr = None
        self._name = None
        self._last = None
        self._stop = threading.Event()

    def touch(self, addr, name):
        self._addr, self._name, self._last = addr, name, time.time()

    def pause(self):
        self._last = None

    def stop(self):
        self._stop.set()

    def run(self):
        while not self._stop.wait(1.0):
            last = self._last
            if last is not None and time.time() - last > self.timeout:
                self._last = None
                self.on_stuck(self._addr, self._name)
                return


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def parse_args(argv=None):
    bn_py = bnlib.BN_PY
    ap = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Resumable full-function decompilation with headless Binary Ninja.",
        epilog=(
            "examples:\n"
            f'  "{bn_py}" _re\\bn_bulk_decompile.py\n'
            f'  "{bn_py}" _re\\bn_bulk_decompile.py --limit 5\n'
            f'  "{bn_py}" _re\\bn_bulk_decompile.py --retry-stuck\n'
            f'  "{bn_py}" _re\\bn_bulk_decompile.py --reanalyze\n'
        ),
    )
    ap.add_argument("--binary", default=DEFAULT_BINARY, help="target binary (default: repo Pebble.exe)")
    ap.add_argument("--sha256", default=CURRENT_SHA256,
                    help="expected SHA256 (default: the known current build; pass '' to disable)")
    ap.add_argument("--allow-mismatch", action="store_true", help="decompile even if the hash differs")
    ap.add_argument("--out", default=DEFAULT_OUT, help="output directory (default: _re/decompiled/current)")
    ap.add_argument("--db", default=None, help="database path (default: _re/binaries/Pebble-<sha256>.bndb)")
    ap.add_argument("--level", choices=["hlil", "mlil"], default="hlil", help="IL level to dump (default: hlil)")
    ap.add_argument("--limit", type=int, default=None, help="decompile at most N queued functions (verification)")
    ap.add_argument("--func-timeout", type=int, default=900,
                    help="seconds before a single function is declared stuck and the run exits (0 disables, default 900)")
    ap.add_argument("--analysis-timeout", type=int, default=1800,
                    help="seconds allowed for BN auto-analysis (default 1800)")
    ap.add_argument("--progress", type=int, default=25, help="log a progress line every N functions (default 25)")
    ap.add_argument("--retry-stuck", action="store_true", help="also attempt functions listed in _stuck.txt")
    ap.add_argument("--reanalyze", action="store_true",
                    help="ignore an existing database and re-analyse the binary (old db is kept aside)")
    ap.add_argument("--no-save-db", action="store_true", help="do not write the analysis database")
    ap.add_argument("--force", action="store_true", help="ignore output-directory ownership checks")
    ap.add_argument("--force-lock", action="store_true", help="take over a lock held by a live process")
    ap.add_argument("--debug", action="store_true", help="print full tracebacks for failed functions")
    args = ap.parse_args(argv)
    if args.limit is not None and args.limit <= 0:
        ap.error("--limit must be positive")
    if args.progress <= 0:
        ap.error("--progress must be positive")
    if args.func_timeout < 0:
        ap.error("--func-timeout must be >= 0")
    return args


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main(argv=None):
    args = parse_args(argv)
    binary = os.path.abspath(args.binary)
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    # ---- identify the build ---------------------------------------------
    actual = sha256_file(binary) if os.path.exists(binary) else None
    if actual is not None:
        if args.sha256 and actual != args.sha256.lower() and not args.allow_mismatch:
            log(f"binary  : {binary}")
            log(f"expected: {args.sha256.lower()}")
            log(f"actual  : {actual}")
            die("target hash mismatch; pass --allow-mismatch to decompile anyway", EXIT_USAGE)
    elif not args.db:
        die(f"binary not found and no --db given: {binary}", EXIT_USAGE)
    else:
        log(f"warning: binary not found ({binary}); resuming from database only")

    ident = actual or (args.sha256.lower() if args.sha256 else None)
    if args.db:
        db = os.path.abspath(args.db)
    elif ident:
        db = os.path.join(DEFAULT_DB_DIR, f"Pebble-{ident}.bndb")
    else:
        die("cannot derive a database path; pass --db", EXIT_USAGE)
    os.makedirs(os.path.dirname(db) or ".", exist_ok=True)

    log(f"target  : {binary}")
    log(f"sha256  : {actual or '(binary missing, unverified)'}")
    log(f"database: {db}")
    log(f"output  : {out_dir}  ({args.level.upper()})")

    lock_path = os.path.join(out_dir, LOCK_FILE)
    marker_path = os.path.join(out_dir, MARKER_FILE)
    stuck_path = os.path.join(out_dir, STUCK_FILE)
    acquire_lock(lock_path, args.force_lock)
    sess = None
    try:
        # ---- crash/hang bookkeeping from earlier runs -------------------
        stuck = read_stuck(stuck_path)
        absorb_marker(marker_path, stuck_path, stuck, record=not args.retry_stuck)
        for name in os.listdir(out_dir):
            if name.endswith(".c.part") or name == MARKER_FILE + ".tmp":
                try:
                    os.remove(os.path.join(out_dir, name))
                except OSError:
                    pass
        check_meta(out_dir, binary, actual, args.level, args.force)

        # ---- BN session ------------------------------------------------
        try:
            bnlib.init()
        except Exception as exc:
            die(f"Binary Ninja failed to initialise: {exc}\n"
                f"hint: run  \"{sys.executable}\" _re\\bn.py status", EXIT_BN)

        if os.path.exists(db) and not args.reanalyze:
            log(f"opening existing database (resume): {db}")
            try:
                sess = bnlib.Session(db, update_analysis=False)
            except Exception as exc:
                die(f"could not open database {db}: {exc}\n"
                    f"hint: rerun with --reanalyze to rebuild it from the binary", EXIT_DB)
        else:
            if not os.path.exists(binary):
                die(f"binary not found: {binary}", EXIT_USAGE)
            if args.reanalyze and os.path.exists(db):
                old = db + ".old-" + time.strftime("%Y%m%d-%H%M%S")
                os.replace(db, old)
                log(f"kept previous database as {old}")
            log(f"opening binary: {binary}")
            sess = bnlib.Session(binary, update_analysis=False)
            t0 = time.time()
            log(f"analysing (timeout {args.analysis_timeout}s) ...")
            sess._run_analysis(timeout=args.analysis_timeout)
            spent = time.time() - t0
            log(f"analysis finished in {fmt_dur(spent)}")
            if spent >= args.analysis_timeout * 0.99:
                log("warning: analysis timeout reached; the database may be incomplete")
            if args.no_save_db:
                log("--no-save-db: database not written")
            else:
                log(f"saving database -> {db}")
                t0 = time.time()
                try:
                    ok = sess.bv.save(db)
                except Exception as exc:
                    die(f"database save failed: {exc}", EXIT_DB)
                if not ok or not os.path.exists(db) or os.path.getsize(db) == 0:
                    die(f"database save failed (bv.save returned {ok!r})", EXIT_DB)
                log(f"database saved ({os.path.getsize(db) / 1e6:.1f} MB, {fmt_dur(time.time() - t0)})")

        # ---- queue -----------------------------------------------------
        funcs = sorted(sess.bv.functions, key=lambda f: f.start)
        total = len(funcs)
        todo = []
        skipped_done = 0
        skipped_stuck = 0
        for func in funcs:
            path = target_path(out_dir, func.name, func.start)
            if os.path.exists(path) and os.path.getsize(path) > 0:
                skipped_done += 1
                continue
            if func.start in stuck and not args.retry_stuck:
                skipped_stuck += 1
                continue
            todo.append(func)
        if args.limit is not None:
            todo = todo[: args.limit]
        log(f"{total} functions in database; {skipped_done} already decompiled; "
            f"{skipped_stuck} stuck-skipped; {len(todo)} queued this run")

        # ---- decompile -------------------------------------------------
        watchdog = None
        if args.func_timeout:
            def on_stuck(addr, name):
                stuck[addr] = f"0x{addr:x}\t{name}\t(timeout after {args.func_timeout}s)"
                write_stuck(stuck_path, stuck)
                clear_marker(marker_path)
                log(f"STUCK: {name} @ {addr:#x} exceeded {args.func_timeout}s; "
                    f"recorded in {STUCK_FILE} and exiting")
                sys.stdout.flush()
                sys.stderr.flush()
                os._exit(EXIT_STUCK)

            watchdog = FunctionWatchdog(args.func_timeout, on_stuck)
            watchdog.start()

        written = failed = attempted = 0
        failures_path = os.path.join(out_dir, FAILURES_FILE)
        run_start = time.time()
        try:
            for idx, func in enumerate(todo, 1):
                addr = func.start
                attempted += 1
                write_marker(marker_path, addr, func.name)
                if watchdog:
                    watchdog.touch(addr, func.name)
                t0 = time.time()
                try:
                    text = decompile_one(func, args.level)
                    atomic_write(target_path(out_dir, func.name, addr),
                                 f"// {func.name} @ {addr:#x}  ({binary})\n{text}\n")
                    written += 1
                    if addr in stuck:
                        del stuck[addr]
                        write_stuck(stuck_path, stuck)
                except Exception as exc:
                    failed += 1
                    with open(failures_path, "a", encoding="utf-8") as fh:
                        fh.write(f"0x{addr:x}\t{func.name}\t{type(exc).__name__}: {exc}\n")
                    log(f"FAIL {func.name} @ {addr:#x}: {type(exc).__name__}: {exc}")
                    if args.debug:
                        traceback.print_exc()
                finally:
                    if watchdog:
                        watchdog.pause()
                    clear_marker(marker_path)
                if idx % args.progress == 0 or idx == len(todo):
                    log(f"[{idx}/{len(todo)}] {func.name} @ {addr:#x} "
                        f"last={time.time() - t0:.1f}s written={written} failed={failed} "
                        f"elapsed={fmt_dur(time.time() - run_start)}")
        except KeyboardInterrupt:
            log("interrupted; finished functions are on disk and the run will resume")
            return 130
        finally:
            if watchdog:
                watchdog.stop()

        elapsed = time.time() - run_start
        log("---- summary ----")
        log(f"functions in database : {total}")
        log(f"already decompiled    : {skipped_done}")
        log(f"stuck (skipped)       : {skipped_stuck}")
        log(f"attempted this run    : {attempted}")
        log(f"written this run      : {written}")
        log(f"failed this run       : {failed}")
        log(f"elapsed               : {fmt_dur(elapsed)}")
        log(f"output                : {out_dir}")
        if failed:
            log(f"see {failures_path}; rerun to retry failed functions")
        return EXIT_PARTIAL if (failed or skipped_stuck) else EXIT_OK
    finally:
        clear_marker(marker_path)
        if sess is not None:
            try:
                sess.close()
            except Exception:
                pass
        release_lock(lock_path)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Headless Ghidra queries against the build-2001 Pebble database.

The database lives in ``_re/ghidra_proj`` (gitignored; one program,
``Pebble-2001.exe``).  Every subcommand runs ONE ``analyzeHeadless`` invocation
with ``-noanalysis`` against the existing project, so a query costs a JVM start
(~15-25 s) plus the script itself and never re-analyzes the binary.

Project location defaults to ``<repo>/_re/ghidra_proj``; override with
``--project-dir`` or the ``PEBBLE_GHIDRA_PROJECT`` environment variable.

Examples::

    python _re/ghidra.py decompile 0x140462620
    python _re/ghidra.py decompile 0x1403F6350 --out _re/decompiled/2001/dispatcher.c
    python _re/ghidra.py xrefs 0x1400793BA
    python _re/ghidra.py xrefs-str "some string"
    python _re/ghidra.py funcs-like "command"

Subcommands write to the shared Ghidra project, which only one process may
open at a time, so this tool serialises concurrent calls with a lock file
inside the project directory.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECT_NAME = "Pebble-2001"
PROGRAM_NAME = "Pebble-2001.exe"
SCRIPTS_DIR = REPO_ROOT / "_re" / "scripts"
DEFAULT_PROJECT = REPO_ROOT / "_re" / "ghidra_proj"
HEADLESS_TIMEOUT = int(os.environ.get("PEBBLE_GHIDRA_TIMEOUT", "900"))
LOCK_TIMEOUT = int(os.environ.get("PEBBLE_GHIDRA_LOCK_TIMEOUT", "1800"))


def find_headless() -> Path:
    """Locate analyzeHeadless(.bat) from GHIDRA_HOME, PATH or a scoop install."""
    candidates: list[Path] = []
    home = os.environ.get("GHIDRA_HOME")
    if home:
        candidates += [Path(home) / "support" / "analyzeHeadless.bat",
                       Path(home) / "support" / "analyzeHeadless"]
    for name in ("analyzeHeadless.bat", "analyzeHeadless"):
        found = shutil.which(name)
        if found:
            candidates.append(Path(found))
    user = Path(os.environ.get("USERPROFILE", str(Path.home())))
    candidates += [
        user / "scoop" / "apps" / "ghidra" / "current" / "support" / "analyzeHeadless.bat",
        Path(r"C:\Program Files\ghidra") / "support" / "analyzeHeadless.bat",
    ]
    for c in candidates:
        if c.is_file():
            return c
    sys.exit("ghidra.py: cannot find analyzeHeadless; set GHIDRA_HOME or put it on PATH")


def parse_addr(text: str) -> int:
    """Accept 0x1403F6350, 1403f6350 or 1403F6350 (hex VAs, image base 0x140000000)."""
    t = text.strip()
    if t.lower().startswith("0x"):
        t = t[2:]
    try:
        return int(t, 16)
    except ValueError:
        sys.exit(f"ghidra.py: not a hex address: {text!r}")


def acquire_lock(project_dir: Path):
    """Serialise access to the single-user Ghidra project (advisory file lock)."""
    project_dir.mkdir(parents=True, exist_ok=True)
    lock_path = project_dir / ".query.lock"
    fh = open(lock_path, "a+b")
    deadline = time.time() + LOCK_TIMEOUT
    warned = False
    while True:
        try:
            if os.name == "nt":
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fh
        except OSError:
            if time.time() > deadline:
                fh.close()
                sys.exit(f"ghidra.py: project lock busy for {LOCK_TIMEOUT}s ({lock_path})")
            if not warned:
                print(f"waiting for project lock {lock_path} ...", file=sys.stderr)
                warned = True
            time.sleep(2)


def run_headless(project_dir: Path, script: str, script_args: list[str]) -> tuple[int, str]:
    headless = find_headless()
    cmd = [
        str(headless),
        str(project_dir),
        PROJECT_NAME,
        "-process", PROGRAM_NAME,
        "-noanalysis",
        "-readOnly",
        "-scriptPath", str(SCRIPTS_DIR),
        "-postScript", script,
        *script_args,
    ]
    env = os.environ.copy()
    env.setdefault("GHIDRA_HEADLESS_MAXMEM", "4G")
    try:
        if os.name == "nt":
            proc = subprocess.run(
                subprocess.list2cmdline(cmd),
                shell=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=HEADLESS_TIMEOUT,
                env=env,
                cwd=str(REPO_ROOT),
                stdin=subprocess.DEVNULL,
            )
        else:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=HEADLESS_TIMEOUT,
                env=env,
                cwd=str(REPO_ROOT),
                stdin=subprocess.DEVNULL,
            )
    except subprocess.TimeoutExpired:
        sys.exit(f"ghidra.py: analyzeHeadless timed out after {HEADLESS_TIMEOUT}s "
                 f"(raise PEBBLE_GHIDRA_TIMEOUT)")
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def script_lines(output: str, script: str) -> list[str]:
    """Pull the lines a Ghidra script printed out of the headless log."""
    out: list[str] = []
    marker = script + ">"
    for raw in output.splitlines():
        line = raw.rstrip()
        if marker in line:
            payload = line.split(marker, 1)[1].strip()
            if payload.endswith("(GhidraScript)"):
                payload = payload[: -len("(GhidraScript)")].rstrip()
            out.append(payload)
    return out


def fail(script: str, output: str, lines: list[str], rc: int) -> None:
    for line in lines:
        print(line)
    tail = output.splitlines()[-30:]
    print(f"ghidra.py: {script} failed (analyzeHeadless exit {rc}); log tail:", file=sys.stderr)
    print("\n".join(tail), file=sys.stderr)
    sys.exit(1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Headless Ghidra queries against the build-2001 Pebble database "
                    "(one analyzeHeadless run per query, -noanalysis).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Examples::", 1)[1] if "Examples::" in __doc__ else None,
    )
    parser.add_argument("--project-dir", type=Path,
                        default=Path(os.environ.get("PEBBLE_GHIDRA_PROJECT", DEFAULT_PROJECT)),
                        help=f"Ghidra project directory (default: {DEFAULT_PROJECT})")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_dec = sub.add_parser("decompile", help="decompile the function containing an address")
    p_dec.add_argument("addr", help="hex VA, e.g. 0x140462620")
    p_dec.add_argument("--out", type=Path, help="exact output file")
    p_dec.add_argument("--out-dir", type=Path, default=None,
                       help="output directory (default: <project>/../decompiled/2001)")

    p_x = sub.add_parser("xrefs", help="references to an address")
    p_x.add_argument("addr", help="hex VA, e.g. 0x1400793BA")

    p_s = sub.add_parser("xrefs-str", help="references to a string")
    p_s.add_argument("text", help="string text (UTF-8)")

    p_f = sub.add_parser("funcs-like", help="functions whose name matches a regex")
    p_f.add_argument("regex", help="case-insensitive regex, e.g. 'command'")

    args = parser.parse_args(argv)
    project_dir: Path = args.project_dir.resolve()
    if not project_dir.is_dir():
        sys.exit(f"ghidra.py: no Ghidra project at {project_dir} "
                 f"(build it first; see docs/tooling/RETOOLS.md)")

    lock = acquire_lock(project_dir)
    try:
        if args.cmd == "decompile":
            addr = parse_addr(args.addr)
            out_dir = args.out_dir or (project_dir.parent / "decompiled" / "2001")
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = str(args.out) if args.out else ""
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
            rc, output = run_headless(
                project_dir, "ExportDecomp.java",
                [f"0x{addr:x}", str(out_dir), out_file],
            )
            lines = script_lines(output, "ExportDecomp.java")
            wrote = [l[len("WROTE "):] for l in lines if l.startswith("WROTE ")]
            if rc != 0 or not wrote:
                fail("ExportDecomp.java", output, lines, rc)
            for line in lines:
                print(line)
            return 0

        if args.cmd == "xrefs":
            addr = parse_addr(args.addr)
            rc, output = run_headless(project_dir, "Xrefs.java", [f"0x{addr:x}"])
            lines = script_lines(output, "Xrefs.java")
            if rc != 0 or not any(l.startswith("TOTAL ") for l in lines):
                fail("Xrefs.java", output, lines, rc)
            print("\n".join(lines))
            return 0

        if args.cmd == "xrefs-str":
            rc, output = run_headless(project_dir, "XrefsStr.java", [args.text])
            lines = script_lines(output, "XrefsStr.java")
            if rc != 0 or not lines:
                fail("XrefsStr.java", output, lines, rc)
            print("\n".join(lines))
            return 0

        if args.cmd == "funcs-like":
            rc, output = run_headless(project_dir, "FuncsLike.java", [args.regex])
            lines = script_lines(output, "FuncsLike.java")
            if rc != 0 or not any(l.startswith("TOTAL ") for l in lines):
                fail("FuncsLike.java", output, lines, rc)
            print("\n".join(lines))
            return 0
    finally:
        lock.close()
    return 1


if __name__ == "__main__":
    sys.exit(main())

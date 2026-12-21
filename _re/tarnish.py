#!/usr/bin/env python3
"""Thin wrapper around the Tarnish CLI (Rust-aware decompiler) for our builds.

Tarnish is a Rust/Go-aware decompiler built on Ghidra's decompiler engine:
https://github.com/RMS-Studios/Tarnish.  The precompiled Windows release is
installed outside the repo (next to ``tools/angr-venv``); this wrapper only adds
build selection, the ``TARNISH_NO_UPDATE_CHECK=1`` environment and default
output paths so port agents can call it without repeating boilerplate.

Install (already on this machine):
    C:\\Users\\User\\Desktop\\EXPERIMENTS\\PEBBLE\\tools\\tarnish\\Tarnish-98d14a9-windows-x64

Commands (run from the repo root; ``--build`` defaults to 2103)::

    python _re/tarnish.py info --build 2103
    python _re/tarnish.py funcs --build 2103 --all -f "src/commands.rs"
    python _re/tarnish.py decompile --build 2103 0x1400788f0
    python _re/tarnish.py decompile --build 2001 0x140079310 --out _re/decompiled/2001/tarnish/chat_submit.c
    python _re/tarnish.py traits --build 2001 -f Iterator

    # any other binary:
    python _re/tarnish.py info --exe C:\\path\\to\\other.exe

Cost: every subcommand is one fresh ``tarnish.exe`` process that reloads and
analyses the whole ~55 MB binary - there is no server or project file to reuse.
Measured on the 2103 exe (8 GB free RAM): ~3.3 s ``info``, ~4.1 s ``funcs``
(default), ~6.5 s ``funcs --all``, ~8 s for one ``decompile``.  ``traits`` scales
with the number of vtables and is slower.  So batch what you can (``funcs -f``
to locate candidates) instead of decompiling many functions in a loop.

``decompile`` writes to ``_re/decompiled/<build>/tarnish/<name>__<addr>.c`` by
default (the same ``name__addr`` convention as the Ghidra dumps) and prints the
path; ``--out`` overrides the file.  ``info``/``funcs``/``traits`` print to
stdout.

Environment:
    PEBBLE_TARNISH     tarnish.exe or its install directory
    PEBBLE_2001_EXE    build-2001 Pebble.exe
    PEBBLE_2103_EXE    build-2103 Pebble.exe
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_TARNISH = Path(r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\tarnish")
DECOMPILED = REPO_ROOT / "_re" / "decompiled"

EXES = {
    "2001": Path(os.environ.get(
        "PEBBLE_2001_EXE",
        r"C:\Users\User\AppData\Local\Temp\opencode\Pebble-2001\Pebble\Pebble.exe")),
    "2103": Path(os.environ.get(
        "PEBBLE_2103_EXE",
        r"C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe")),
}

HEADER_RE = re.compile(r"^//\s+(\S+)\s+@\s+(0x[0-9a-fA-F]+)\s*$", re.MULTILINE)


def find_tarnish() -> Path:
    """Locate tarnish.exe from PEBBLE_TARNISH or the tools install."""
    env = os.environ.get("PEBBLE_TARNISH")
    candidates: list[Path] = []
    if env:
        p = Path(env)
        candidates += [p, p / "tarnish.exe"]
    candidates += [TOOLS_TARNISH / "tarnish.exe"]
    if TOOLS_TARNISH.is_dir():
        candidates += sorted(TOOLS_TARNISH.glob("Tarnish-*/tarnish.exe"), reverse=True)
    for c in candidates:
        if c.is_file():
            return c
    sys.exit("tarnish.py: cannot find tarnish.exe; set PEBBLE_TARNISH to it or its "
             f"install directory (looked under {TOOLS_TARNISH})")


def resolve_exe(build: str) -> Path:
    exe = EXES[build]
    if not exe.is_file():
        sys.exit(f"tarnish.py: no Pebble.exe for build {build} at {exe} "
                 f"(set PEBBLE_{build}_EXE)")
    return exe


def parse_addr(text: str) -> int:
    """Accept 0x140079310 or 140079310 (hex VAs, image base 0x140000000)."""
    t = text.strip()
    if t.lower().startswith("0x"):
        t = t[2:]
    try:
        return int(t, 16)
    except ValueError:
        sys.exit(f"tarnish.py: not a hex address: {text!r}")


def parse_header(output: str) -> tuple[str, int] | None:
    """(name, address) from Tarnish's ``// sub_140079310 @ 0x140079310`` header."""
    m = HEADER_RE.search(output)
    if not m:
        return None
    return m.group(1), int(m.group(2), 16)


def default_out(build: str, function: str, output: str) -> Path:
    """``_re/decompiled/<build>/tarnish/<name>__<addr>.c`` from the output header."""
    header = parse_header(output)
    if header:
        name, addr = header
    else:
        try:
            addr = parse_addr(function)
        except SystemExit:
            addr = 0
        name = re.sub(r"[^A-Za-z0-9_.-]+", "_", function) or "func"
    return DECOMPILED / build / "tarnish" / f"{name}__0x{addr:x}.c"


def run(tarnish: Path, args: list[str], timeout: int) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["TARNISH_NO_UPDATE_CHECK"] = "1"  # github.com is hijacked on this machine
    try:
        return subprocess.run(
            [str(tarnish), *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, env=env, cwd=str(tarnish.parent),
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        sys.exit(f"tarnish.py: tarnish.exe timed out after {timeout}s (raise --timeout)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Tarnish CLI wrapper (build selection, update-check off, "
                    "default decompile output dir).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Commands (run from", 1)[1] if "Commands (run from" in __doc__ else None,
    )
    # Options are accepted before and after the subcommand (agents write both).
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--build", choices=sorted(EXES), default=argparse.SUPPRESS,
                        help="which extracted Pebble build (default: 2103)")
    common.add_argument("--exe", type=Path, default=argparse.SUPPRESS,
                        help="explicit binary, overrides --build")
    common.add_argument("--timeout", type=int, default=argparse.SUPPRESS,
                        help="per-call timeout in seconds")
    parser.add_argument("--build", choices=sorted(EXES), default="2103",
                        help="which extracted Pebble build (default: 2103)")
    parser.add_argument("--exe", type=Path, help="explicit binary, overrides --build")
    parser.add_argument("--timeout", type=int, default=1800, help="per-call timeout in seconds")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("info", parents=[common],
                   help="format, architecture, sections, detected language, rustc")

    p_funcs = sub.add_parser("funcs", parents=[common], help="list functions")
    p_funcs.add_argument("-f", "--filter", help="only functions whose name contains this text")
    p_funcs.add_argument("--all", action="store_true", help="include unnamed functions (sub_XXXX)")

    p_dec = sub.add_parser("decompile", parents=[common],
                           help="decompile one function by name or 0x address")
    p_dec.add_argument("function", help="address (0x140079310) or name/substring")
    p_dec.add_argument("--out", type=Path, help="exact output file")
    p_dec.add_argument("--out-dir", type=Path, help="output directory (default: _re/decompiled/<build>/tarnish)")
    p_dec.add_argument("--raw", action="store_true", help="raw engine output, no Rust/Go rewriting")

    p_traits = sub.add_parser("traits", parents=[common],
                             help="list dyn traits: method slots, types, vtables")
    p_traits.add_argument("-f", "--filter", help="only traits whose name contains this text")

    args = parser.parse_args(argv)

    if args.exe:
        exe = args.exe
        if not exe.is_file():
            sys.exit(f"tarnish.py: no such binary: {exe}")
    else:
        exe = resolve_exe(args.build)

    tarnish = find_tarnish()
    if args.cmd == "info":
        cli = ["info", str(exe)]
    elif args.cmd == "funcs":
        cli = ["funcs", str(exe)]
        if args.filter:
            cli += ["-f", args.filter]
        if args.all:
            cli.append("--all")
    elif args.cmd == "traits":
        cli = ["traits", str(exe)]
        if args.filter:
            cli += ["-f", args.filter]
    elif args.cmd == "decompile":
        cli = ["decompile", str(exe), args.function]
        if args.raw:
            cli.append("--raw")
    else:  # pragma: no cover - argparse enforces this
        return 1

    started = time.perf_counter()
    proc = run(tarnish, cli, args.timeout)
    elapsed = time.perf_counter() - started
    print(f"[tarnish] {args.cmd} {exe.name} in {elapsed:.1f} s", file=sys.stderr)

    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.stderr.write(proc.stdout)
        return proc.returncode

    output = proc.stdout
    if args.cmd == "decompile":
        out = args.out
        if out is None:
            if args.out_dir is not None:
                header = parse_header(output)
                base = (f"{header[0]}__0x{header[1]:x}.c" if header
                        else re.sub(r"[^A-Za-z0-9_.-]+", "_", args.function) + ".c")
                out = args.out_dir / base
            else:
                out = default_out(args.build if not args.exe else "custom", args.function, output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(output, encoding="utf-8")
        print(out)
        print(f"[tarnish] {len(output.splitlines())} lines -> {out}", file=sys.stderr)
    else:
        sys.stdout.write(output)
        if proc.stderr.strip():
            sys.stderr.write(proc.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Dump Binary Ninja HLIL per first-party Rust module and assemble pseudocode files.

Reads `_re/rust_module_map.json` (function VA -> source file) and, for a set of
modules, fetches HLIL from a running `_re/bn_server.py` session (default
http://127.0.0.1:8101), caches the raw HLIL per function under
`_re/decompiled/rust/.cache/`, and writes one pseudocode file per source file,
mirroring the real source tree (`_re/decompiled/rust/` is the root):

    _re/decompiled/rust/src/<module path>.rs.c   first-party game modules
    _re/decompiled/rust/vendor/<path>.rs.c       third-party/build-script output

`INDEX.md` stays at `_re/decompiled/rust/INDEX.md` and links each module with a
path relative to that root (e.g. `src/dims/cache.rs.c`).

The output tree is derived data and is not checked in: it is regenerated for
each client build (see `docs/tooling/UPDATING.md`).  `check` reports "not
generated for this build" instead of failing when the tree is absent.

Each file starts with a module header (counts, address range, panic lines) and
then every function in address order, preceded by a banner with its address,
size, panic lines, attribution basis and call-graph degree.

Usage (from the repo root):

    python _re/rust_decompile_modules.py plan          # old flat name -> new path
    python _re/rust_decompile_modules.py check         # verify every dumped file maps
    python _re/rust_decompile_modules.py dump --modules src/world.rs,src/terrain.rs
    python _re/rust_decompile_modules.py index
    python _re/rust_decompile_modules.py oxidizer --modules src/world.rs --count 3
"""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
import time
import urllib.parse
import urllib.request

MODULE_MAP_JSON = os.path.join("_re", "rust_module_map.json")
OUT_DIR = os.path.join("_re", "decompiled", "rust")
CACHE_DIR = os.path.join(OUT_DIR, ".cache")
SUMMARY_JSON = os.path.join(CACHE_DIR, "summary.json")
ANGR_PY = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\angr-venv\Scripts\python.exe"
PINNED_EXE = os.environ.get(
    "PEBBLE_EXE",
    r"C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe")
CALL_RE = re.compile(r"\bsub_([0-9a-fA-F]+)\b")


# --------------------------------------------------------------------------- #
# module map
# --------------------------------------------------------------------------- #
def load_modules(path: str = MODULE_MAP_JSON) -> dict[str, list[tuple[int, dict]]]:
    """file -> [(va, record)] sorted by VA."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    out: dict[str, list[tuple[int, dict]]] = {}
    for va_s, rec in data["functions"].items():
        out.setdefault(rec["file"], []).append((int(va_s, 0), rec))
    for file in out:
        out[file].sort()
    return out


def module_filename(file: str) -> str:
    """Relative output path for a source file, mirroring the real source tree.

    First-party game modules keep their `src/` root; every other path (cargo
    registry, rustc, build-script `OUT_DIR` such as `/tmp/.../wgl_extra_bindings.rs`)
    is third-party and goes under `vendor/`. `.c` is appended to the real name.
    """
    path = file.replace("\\", "/").lstrip("/")
    path = posixpath.normpath(path)
    if path.startswith(".."):
        raise ValueError(f"source path escapes the tree root: {file!r}")
    if path.startswith("src/"):
        return path + ".c"
    return "vendor/" + path + ".c"


def module_path(file: str) -> str:
    """Absolute output path for a source file."""
    return os.path.join(OUT_DIR, *module_filename(file).split("/"))


def flat_filename(file: str) -> str:
    """Pre-tree layout: the whole path in one name with `__` separators."""
    return file.replace("/", "__") + ".c"


# --------------------------------------------------------------------------- #
# BN HTTP client
# --------------------------------------------------------------------------- #
class BnClient:
    def __init__(self, port: int = 8101, host: str = "127.0.0.1", timeout: float = 900):
        self.base = f"http://{host}:{port}"
        self.timeout = timeout

    def _get(self, path: str, **params) -> dict:
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        with urllib.request.urlopen(url, timeout=self.timeout) as resp:
            payload = json.load(resp)
        if "error" in payload:
            raise RuntimeError(payload["error"])
        return payload

    def status(self) -> dict:
        return self._get("/status")

    def dump(self, addrs: list[int], out_dir: str) -> list[str]:
        return self._get("/dump", addr=",".join(f"0x{a:x}" for a in addrs),
                         out=out_dir)["result"]


def cached_path(va: int) -> str:
    hits = [f for f in os.listdir(CACHE_DIR) if f.endswith(f"__{va:x}.c")] \
        if os.path.isdir(CACHE_DIR) else []
    return os.path.join(CACHE_DIR, hits[0]) if hits else ""


def fetch_batch(client: BnClient, addrs: list[int], batch: int = 32,
                time_budget: float = 420) -> tuple[list[int], list[int]]:
    """Ensure every address is cached; return (failed, remaining) addresses."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    todo = [a for a in addrs if not cached_path(a)]
    failed: list[int] = []
    t_start = time.time()
    i = 0
    for i in range(0, len(todo), batch):
        if time.time() - t_start > time_budget:
            return failed, todo[i:]
        chunk = todo[i:i + batch]
        t0 = time.time()
        try:
            client.dump(chunk, os.path.abspath(CACHE_DIR))
        except Exception as e:  # retry one by one so a single bad function is isolated
            print(f"  batch failed ({e}); retrying {len(chunk)} individually", flush=True)
            for a in chunk:
                try:
                    client.dump([a], os.path.abspath(CACHE_DIR))
                except Exception as e2:
                    failed.append(a)
                    print(f"  0x{a:x}: {e2}", flush=True)
        print(f"  batch {i // batch + 1}: {len(chunk)} funcs in {time.time() - t0:.0f}s"
              f" ({len(todo) - i - len(chunk)} left)", flush=True)
    # a function BN does not define is skipped silently by the server
    missing = {a for a in addrs if not cached_path(a)}
    return sorted(set(failed) | missing), []


# --------------------------------------------------------------------------- #
# assembly
# --------------------------------------------------------------------------- #
def read_cache(va: int) -> str:
    path = cached_path(va)
    if not path:
        return "// (decompile failed: not in cache)\n"
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    # drop the leading "// <name> @ <addr>  (<binary>)" line the server writes
    lines = text.splitlines()
    if lines and lines[0].startswith("// ") and " @ 0x" in lines[0]:
        lines = lines[1:]
    return "\n".join(lines).rstrip() + "\n"


def call_graph() -> tuple[dict[int, set], dict[int, set]]:
    """callees/callers observed in every cached HLIL body (the dumped corpus)."""
    callees: dict[int, set] = {}
    callers: dict[int, set] = {}
    if not os.path.isdir(CACHE_DIR):
        return callees, callers
    for name in os.listdir(CACHE_DIR):
        m = re.search(r"__([0-9a-f]+)\.c$", name)
        if not m:
            continue
        va = int(m.group(1), 16)
        text = read_cache(va)
        targets = {int(t, 16) for t in CALL_RE.findall(text)}
        callees[va] = targets
        for t in targets:
            callers.setdefault(t, set()).add(va)
    return callees, callers


def fmt_lines(lines: list[int], limit: int = 12) -> str:
    if not lines:
        return "(no panic sites)"
    shown = ",".join(str(x) for x in lines[:limit])
    return shown + (f",... (+{len(lines) - limit})" if len(lines) > limit else "")


def assemble(file: str, entries: list[tuple[int, dict]],
             callees: dict[int, set], callers: dict[int, set]) -> dict:
    os.makedirs(OUT_DIR, exist_ok=True)
    labelled = sum(1 for _, r in entries if r["basis"] == "panic")
    inferred = len(entries) - labelled
    lo, hi = entries[0][0], max(int(r["va_end"], 16) for _, r in entries)
    panic_lines = sorted({ln for _, r in entries if r["basis"] == "panic"
                          for ln in r["lines"]})
    failures = 0
    parts = [
        "// " + "=" * 74,
        f"// Rust module: {file}",
        f"// functions: {len(entries)}   panic-labelled: {labelled}   address-inferred: {inferred}",
        f"// address range: 0x{lo:x} - 0x{hi:x}",
        f"// panic lines: {fmt_lines(panic_lines, limit=40)}",
        "// generated by _re/rust_decompile_modules.py from _re/rust_module_map.json",
        "// " + "=" * 74,
        "",
    ]
    for va, rec in entries:
        end = int(rec["va_end"], 16)
        basis = "panic-labelled" if rec["basis"] == "panic" else "address-inferred"
        lines = fmt_lines(rec["lines"]) if rec["basis"] == "panic" else "(inferred by address)"
        body = read_cache(va)
        if body.startswith("// (decompile failed"):
            failures += 1
        parts += [
            f"// ===== sub_{va:x}  (end 0x{end:x}, {end - va} bytes)  {file}:{lines}"
            f"  [{basis}]  callers={len(callers.get(va, ()))} callees={len(callees.get(va, ()))}",
            body,
            "",
        ]
    path = module_path(file)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    text = "\n".join(parts)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return {"file": file, "path": path, "functions": len(entries), "panic": labelled,
            "address": inferred, "lo": f"0x{lo:x}", "hi": f"0x{hi:x}",
            "bytes": len(text.encode("utf-8")), "failures": failures,
            "oxidizer_clearer": []}


def load_summary() -> dict:
    if os.path.isfile(SUMMARY_JSON):
        with open(SUMMARY_JSON, encoding="utf-8") as fh:
            return json.load(fh)
    return {"modules": {}}


def save_summary(summary: dict) -> None:
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(SUMMARY_JSON, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1)
        fh.write("\n")


def write_index(summary: dict) -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    mods = summary["modules"]
    rows = sorted(mods.values(), key=lambda m: -m["functions"])
    total_funcs = sum(m["functions"] for m in rows)
    total_bytes = sum(m["bytes"] for m in rows)
    total_fail = sum(m["failures"] for m in rows)
    lines = [
        "# Decompiled Rust modules - index",
        "",
        "Generated by `_re/rust_decompile_modules.py` (Binary Ninja HLIL) from",
        "`_re/rust_module_map.json`. One file per source file, mirroring the real",
        "source tree under `_re/decompiled/rust/` (`src/...` for game modules,",
        "`vendor/...` for third-party/build-script output). Links are relative to",
        "this file.",
        "",
        f"- modules: **{len(rows)}**",
        f"- functions: **{total_funcs}**",
        f"- output: **{total_bytes / 1e6:.1f} MB**",
        f"- decompile failures: **{total_fail}**",
        "",
        "| module | functions | panic | address | address range | output | failures | oxidizer clearer |",
        "|---|---:|---:|---:|---|---:|---:|---|",
    ]
    for m in rows:
        ox = ", ".join(m.get("oxidizer_clearer") or []) or "-"
        link = urllib.parse.quote(module_filename(m["file"]))
        lines.append(f"| [`{m['file']}`]({link}) | {m['functions']} | {m['panic']} | {m['address']} "
                     f"| {m['lo']}-{m['hi']} | {m['bytes'] / 1024:.0f} KB | {m['failures']} | {ox} |")
    lines += [
        "",
        "`panic` = attributed by a referenced panic `Location` static; `address` =",
        "inferred from a contiguous run of same-file functions (see",
        "`_re/rust_module_map.py`). `oxidizer clearer` names the functions whose",
        "Oxidizer output was judged clearer than HLIL.",
        "",
    ]
    with open(os.path.join(OUT_DIR, "INDEX.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


# --------------------------------------------------------------------------- #
# commands
# --------------------------------------------------------------------------- #
def cmd_plan(args) -> int:
    mods = load_modules()
    order = args.modules.split(",") if args.modules else sorted(mods)
    shown = 0
    for file in order:
        old = flat_filename(file)
        new = module_filename(file)
        if not args.all and not (os.path.isfile(os.path.join(OUT_DIR, old))
                                 or os.path.isfile(module_path(file))):
            continue
        shown += 1
        print(f"{old} -> {new}  ({len(mods.get(file, []))} funcs)")
    print(f"{shown} module(s)")
    if shown == 0 and not args.all:
        print("no pseudocode generated for this build; "
              "`plan --all` lists the full module mapping")
    return 0


def cmd_check(args) -> int:
    """Verify the output tree against the module map (no Binary Ninja needed)."""
    mods = load_modules()
    if not os.path.isdir(OUT_DIR):
        print("check: not generated for this build "
              f"({OUT_DIR} is absent); run `dump` after opening the new exe")
        return 0
    problems: list[str] = []
    expected: dict[str, str] = {}
    for file in mods:
        rel = module_filename(file)
        if rel in expected:
            problems.append(f"duplicate output path {rel}: {expected[rel]} and {file}")
        expected[rel] = file
    existing: list[str] = []
    for dirpath, dirnames, filenames in os.walk(OUT_DIR):
        dirnames[:] = sorted(d for d in dirnames if d != ".cache")
        for name in sorted(filenames):
            if name.endswith(".c"):
                existing.append(os.path.relpath(os.path.join(dirpath, name), OUT_DIR)
                                .replace(os.sep, "/"))
    for rel in existing:
        if rel not in expected:
            problems.append(f"orphan output file: {rel}")
        elif not os.path.isfile(module_path(expected[rel])):
            problems.append(f"missing output file: {rel}")
    for file in mods:
        old = flat_filename(file)
        if os.path.isfile(os.path.join(OUT_DIR, old)):
            problems.append(f"flat file still present: {old} (should be {module_filename(file)})")
    print(f"check: {len(existing)} output files, {len(expected)} source paths in the map")
    if not existing:
        print("check: not generated for this build (no pseudocode files); run `dump`")
        return 0
    for problem in problems:
        print("  " + problem)
    return 1 if problems else 0


def cmd_dump(args) -> int:
    mods = load_modules()
    files = args.modules.split(",")
    client = BnClient(args.port)
    print("bn:", client.status(), flush=True)
    summary = load_summary()
    t_cmd = time.time()
    to_assemble: list[str] = []
    for file in files:
        entries = mods.get(file)
        if not entries:
            print(f"{file}: not in the module map", file=sys.stderr)
            continue
        path = module_path(file)
        fresh = sum(1 for va, _ in entries if not cached_path(va))
        if fresh == 0 and os.path.isfile(path):
            continue  # already dumped and assembled
        left = args.budget - (time.time() - t_cmd)
        if left <= 0:
            print("  budget reached - rerun to continue", flush=True)
            break
        print(f"{file}: {len(entries)} functions ({fresh} to fetch)", flush=True)
        failed, remaining = fetch_batch(client, [va for va, _ in entries],
                                        time_budget=left)
        if remaining:
            print(f"  {len(remaining)} functions left - rerun the same command", flush=True)
            continue
        summary.setdefault("failed", {})[file] = [f"0x{a:x}" for a in failed]
        to_assemble.append(file)
    if to_assemble:
        callees, callers = call_graph()
        for file in to_assemble:
            rec = assemble(file, mods[file], callees, callers)
            rec["failed_addrs"] = summary.get("failed", {}).get(file, [])
            summary["modules"][file] = rec
            print(f"  -> {rec['path']}  {rec['bytes'] / 1024:.0f} KB  failures={rec['failures']}",
                  flush=True)
        save_summary(summary)
    write_index(summary)
    return 0


def cmd_index(args) -> int:
    summary = load_summary()
    write_index(summary)
    print(f"wrote {os.path.join(OUT_DIR, 'INDEX.md')}")
    return 0


def cmd_oxidizer(args) -> int:
    """Append Oxidizer output for N not-yet-done functions per module after their HLIL."""
    mods = load_modules()
    summary = load_summary()
    t_start = time.time()
    for file in args.modules.split(","):
        entries = mods.get(file, [])
        if not entries:
            continue
        path = module_path(file)
        done = set()
        if os.path.isfile(path):
            with open(path, encoding="utf-8", errors="replace") as fh:
                done = {int(m, 16) for m in re.findall(r"// ---- Oxidizer \(angr\) 0x([0-9a-f]+)", fh.read())}
        picked = [(va, r) for va, r in entries if r["basis"] == "panic" and va not in done]
        picked = picked[:args.count]
        for va, _ in picked:
            if time.time() - t_start > args.budget:
                print("  budget reached - rerun to continue", flush=True)
                break
            t0 = time.time()
            proc = os.popen(
                f'"{ANGR_PY}" _re\\angr_tool.py rust-decompile --exe "{PINNED_EXE}" '
                f"--addr 0x{va:x} --timeout {args.timeout}")
            text = proc.read()
            rc = proc.close()
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(f"// ---- Oxidizer (angr) 0x{va:x}  rc={rc}  {time.time() - t0:.0f}s ----\n")
                fh.write("/*\n" + text[:40000] + "\n*/\n")
            print(f"  oxidizer 0x{va:x}: rc={rc} {time.time() - t0:.0f}s", flush=True)
    write_index(summary)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--modules", default="")
    p.add_argument("--all", action="store_true",
                   help="show every source file in the map, not just dumped ones")
    p.set_defaults(handler=cmd_plan)
    p = sub.add_parser("check")
    p.set_defaults(handler=cmd_check)
    p = sub.add_parser("dump")
    p.add_argument("--modules", required=True)
    p.add_argument("--port", type=int, default=8101)
    p.add_argument("--budget", type=float, default=420,
                   help="seconds of new HLIL to fetch before returning (default 420)")
    p.set_defaults(handler=cmd_dump)
    p = sub.add_parser("index")
    p.set_defaults(handler=cmd_index)
    p = sub.add_parser("oxidizer")
    p.add_argument("--modules", required=True)
    p.add_argument("--count", type=int, default=3)
    p.add_argument("--timeout", type=float, default=180.0)
    p.add_argument("--budget", type=float, default=420,
                   help="seconds of Oxidizer runs before returning (default 420)")
    p.set_defaults(handler=cmd_oxidizer)
    args = ap.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())

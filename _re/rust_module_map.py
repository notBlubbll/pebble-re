#!/usr/bin/env python3
"""Extend the panic-site module map to unlabelled functions by address runs.

`rust_panic_map.py` labels 6 665 of 49 595 `.pdata` functions with the source
file of a referenced `core::panic::Location` static. A Rust release build emits
the functions of one module contiguously (roughly in source order), so most of
the remaining functions can be attributed by address:

1. per first-party source file, take its labelled functions sorted by VA;
2. split them into CONTIGUOUS RUNS - a run breaks as soon as a function
   labelled with a different file appears between two of them;
3. attribute every unlabelled `.pdata` function whose whole body lies inside a
   run to that run's file, marked `basis: "address"` (inferred, not proven by
   a panic site).

Functions outside every run stay unknown. A function labelled in several
files (inlining) is assigned to the file with the most referenced sites.

Usage (from the repo root):

    python _re/rust_module_map.py                  # write _re/rust_module_map.json
    python _re/rust_module_map.py --print-table    # also print per-module counts
"""
from __future__ import annotations

import argparse
import bisect
import json
import os
import sys

from rust_panic_map import (
    MAP_JSON,
    ToolError,
    check_binary,
    classify_source,
    parse_pdata,
    resolve_binary,
    section_data,
    sha256_file,
)

MODULE_MAP_JSON = os.path.join("_re", "rust_module_map.json")


# --------------------------------------------------------------------------- #
# attribution
# --------------------------------------------------------------------------- #
def primary_file(locations: list[dict]) -> tuple[str | None, list[int]]:
    """File with the most referenced panic sites, and its sorted distinct lines.

    Ties break on the earliest line, then the path, so the result is stable.
    """
    by_file: dict[str, list[int]] = {}
    for loc in locations:
        by_file.setdefault(loc["file"], []).append(loc["line"])
    if not by_file:
        return None, []
    file = sorted(by_file, key=lambda f: (-len(by_file[f]), min(by_file[f]), f))[0]
    return file, sorted(set(by_file[file]))


def build_runs(labelled: list[tuple[int, int, str]],
               first_party_only: bool = True) -> list[tuple[str, int, int]]:
    """Contiguous address runs per source file.

    `labelled` is (va, end, file) for every labelled function. Walking in VA
    order, consecutive entries of the same file extend the current run; any
    other file closes it. Returns sorted (file, start_va, end_va) triples.
    """
    runs: list[tuple[str, int, int]] = []
    cur: list | None = None  # [file, start, end]
    for va, end, file in sorted(labelled):
        if first_party_only and classify_source(file) != "first-party":
            if cur:
                runs.append(tuple(cur))
                cur = None
            continue
        if cur and cur[0] == file:
            cur[2] = max(cur[2], end)
        else:
            if cur:
                runs.append(tuple(cur))
            cur = [file, va, end]
    if cur:
        runs.append(tuple(cur))
    return sorted(runs, key=lambda r: r[1])


def attribute(entries: list[tuple[int, int]], labelled_starts: set[int],
              runs: list[tuple[str, int, int]]) -> dict[int, str]:
    """Attribute unlabelled functions strictly inside a run to the run's file."""
    starts = [r[1] for r in runs]
    out: dict[int, str] = {}
    for begin, end in entries:
        if begin in labelled_starts:
            continue
        idx = bisect.bisect_right(starts, begin) - 1
        if idx < 0:
            continue
        file, run_start, run_end = runs[idx]
        if run_start <= begin and end <= run_end:
            out[begin] = file
    return out


def build_module_map(source_map: dict, entries: list[tuple[int, int]],
                     binary: dict | None = None) -> dict:
    """Full attribution: labelled functions plus address-inferred ones."""
    labelled: list[tuple[int, int, str]] = []
    info: dict[int, dict] = {}
    for va_s, rec in source_map["functions"].items():
        va, end = int(va_s, 0), int(rec["end"], 0)
        file, lines = primary_file(rec.get("locations", []))
        if file is None:
            continue
        labelled.append((va, end, file))
        info[va] = {"file": file, "lines": lines, "basis": "panic",
                    "va_end": end, "size": end - va}

    runs = build_runs(labelled)
    inferred = attribute(entries, {va for va, _, _ in labelled}, runs)
    end_of = dict(entries)
    for va, file in inferred.items():
        end = end_of[va]
        info[va] = {"file": file, "lines": [], "basis": "address",
                    "va_end": end, "size": end - va}

    per_file: dict[str, dict] = {}
    for rec in info.values():
        slot = per_file.setdefault(rec["file"], {"panic": 0, "address": 0})
        slot[rec["basis"]] += 1
    modules = {f: slot for f, slot in per_file.items()
               if classify_source(f) == "first-party"}

    functions = {f"0x{va:x}": {**rec, "va_end": f"0x{rec['va_end']:x}"}
                 for va, rec in sorted(info.items())}
    return {
        "binary": binary or {},
        "stats": {
            "pdata_functions": len(entries),
            "labelled_functions": len(labelled),
            "inferred_functions": len(inferred),
            "attributed_functions": len(info),
            "coverage": f"{len(labelled)} labelled -> {len(info)} of {len(entries)}"
                        f" (+{len(inferred)} inferred by address)",
            "first_party_modules": len(modules),
            "runs": len(runs),
        },
        "modules": dict(sorted(modules.items(),
                               key=lambda kv: -(kv[1]["panic"] + kv[1]["address"]))),
        "functions": functions,
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def print_table(result: dict, top: int = 40) -> None:
    mods = result["modules"]
    print(f"{'module':<42}{'panic':>7}{'address':>9}{'total':>7}")
    for file, slot in list(mods.items())[:top]:
        total = slot["panic"] + slot["address"]
        print(f"{file:<42}{slot['panic']:>7}{slot['address']:>9}{total:>7}")
    if len(mods) > top:
        print(f"... {len(mods) - top} more modules")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=None, help="target PE (default: pinned 1602 build)")
    ap.add_argument("--build", default=None,
                    help="registry build id (e.g. 2301): sets --exe and the "
                         "build-suffixed default input/output paths")
    ap.add_argument("--allow-mismatch", action="store_true")
    ap.add_argument("--source-map", default=MAP_JSON)
    ap.add_argument("--out", default=MODULE_MAP_JSON)
    ap.add_argument("--print-table", action="store_true")
    args = ap.parse_args(argv)
    if args.build:
        repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if repo not in sys.path:
            sys.path.insert(0, repo)
        from mods.clientside.src import builds
        build = builds.by_id(args.build)
        if args.exe is None:
            exe = build.find_exe()
            if exe is None:
                print(f"error: build {build.id} exe not found", file=sys.stderr)
                return 1
            args.exe = str(exe)
        if args.source_map == MAP_JSON:
            args.source_map = os.path.join("_re", f"rust_source_map_{build.id}.json")
        if args.out == MODULE_MAP_JSON:
            args.out = os.path.join("_re", f"rust_module_map_{build.id}.json")
        args.allow_mismatch = True
    try:
        exe = resolve_binary(args.exe)
        pe = check_binary(exe, args.allow_mismatch)
        sections = section_data(pe)
        entries = parse_pdata(pe, sections)
        with open(args.source_map, encoding="utf-8") as fh:
            source_map = json.load(fh)
        result = build_module_map(
            source_map, entries,
            {"path": os.path.abspath(exe), "sha256": sha256_file(exe)},
        )
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1, sort_keys=False)
            fh.write("\n")
    except ToolError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"wrote {args.out}")
    print(result["stats"]["coverage"])
    if args.print_table:
        print_table(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

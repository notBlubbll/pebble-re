#!/usr/bin/env python3
"""Recover Rust source-file/line/column metadata from panic `Location` statics.

A release Rust binary contains no debug info, but every `panic!`/index/unwrap site
embeds a `core::panic::Location { file: &'static str, line: u32, col: u32 }`
static. `file` is a pointer+length pair into read-only data, so the static is a
24-byte record `[ptr: u64][len: u64][line: u32][col: u32]`. Finding those records
gives an exact (source file, line, column) label for the code that references
them - a module map of the game, without any decompilation.

This script also maps each `Location` to the function that references it, using
the x64 PE exception directory (`.pdata` RUNTIME_FUNCTION entries) for exact
function bounds and a capstone pass over each function body for `lea reg,
[rip+disp32]` references.

Usage (from the repo root):

    python _re/rust_panic_map.py                 # write _re/rust_source_map.json + .md
    python _re/rust_panic_map.py --no-refs       # Location statics only (fast)
    python _re/rust_panic_map.py --print-table   # also print the first-party table

The 1602 client is pinned by SHA-256; pass --allow-mismatch for another build.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import os
import re
import struct
import sys
import zlib

IMAGE_BASE = 0x140000000
EXPECTED_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
DEFAULT_EXE = r"C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe"
FALLBACK_EXE = r"C:\Users\User\AppData\Local\Temp\opencode\fake_local\Programs\Pebble\Pebble.exe"

MAP_JSON = os.path.join("_re", "rust_source_map.json")
MAP_MD = os.path.join("_re", "rust_source_map.md")

# Characters that can appear in a Rust source path as embedded by rustc.
_PATH_CHARS = frozenset(
    b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./\\-+@:~$"
)

# crate-version directory, e.g. `fastrand-2.5.0/` or `serde_json-1.0.140/`
VERSION_DIR_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])([A-Za-z_][A-Za-z0-9_-]*)-"
    r"(\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.+-]+)?)/"
)
RUSTC_HASH_RE = re.compile(r"/rustc/([0-9a-f]{16,40})/")
REGISTRY_RE = re.compile(r"index\.crates\.io-([0-9a-f]{16})")
RIP_DISP_RE = re.compile(r"rip\s*([+-])\s*0x([0-9a-f]+)")


class ToolError(Exception):
    """Expected, user-facing failure."""


# --------------------------------------------------------------------------- #
# binary checks
# --------------------------------------------------------------------------- #
def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_binary(path: str | None) -> str:
    """Return the first existing candidate: explicit path, pinned build, fallback."""
    for cand in (path, DEFAULT_EXE, FALLBACK_EXE):
        if cand and os.path.isfile(cand):
            return cand
    raise ToolError(
        f"binary not found (tried {path!r}, {DEFAULT_EXE!r}, {FALLBACK_EXE!r})"
    )


def check_binary(path: str, allow_mismatch: bool) -> "pefile.PE":
    import pefile

    pe = pefile.PE(path, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    if base != IMAGE_BASE:
        raise ToolError(f"unsupported image base 0x{base:x} (expected 0x{IMAGE_BASE:x})")
    digest = sha256_file(path)
    if digest != EXPECTED_SHA256 and not allow_mismatch:
        raise ToolError(
            f"binary hash mismatch for {path}\n  expected {EXPECTED_SHA256}\n  got      {digest}\n"
            "  use --allow-mismatch for another build (addresses may not match the docs)"
        )
    return pe


def section_data(pe) -> dict:
    """name -> (va, bytes) for every section with file data."""
    out = {}
    for sec in pe.sections:
        name = sec.Name.rstrip(b"\0").decode("latin1")
        out[name] = (pe.OPTIONAL_HEADER.ImageBase + sec.VirtualAddress, sec.get_data())
    return out


# --------------------------------------------------------------------------- #
# source-path strings and `Location` statics
# --------------------------------------------------------------------------- #
def is_source_path(raw: bytes) -> bool:
    """True if `raw` looks like a Rust source file path (`.../x.rs`)."""
    if not (4 <= len(raw) <= 512):
        return False
    if not raw.endswith(b".rs"):
        return False
    if b"/" not in raw and b"\\" not in raw:
        return False
    for ch in raw:
        if ch < 0x20 or ch > 0x7E or ch in (0x22, 0x27, 0x00):  # control, quotes
            return False
    return True


def expand_path_left(blob: bytes, end: int) -> int:
    """Walk left from `end` over path characters; return the start offset."""
    lo = end
    while lo > 0 and blob[lo - 1] in _PATH_CHARS:
        lo -= 1
    return lo


def scan_source_strings(blob: bytes, va: int) -> list[dict]:
    """Heuristic scan of a data blob for `.rs` paths (used for crate evidence).

    Literals are packed back-to-back, so a match may include a neighbouring
    literal's tail; the authoritative strings come from the Location statics.
    """
    out = []
    idx = blob.find(b".rs")
    while idx != -1:
        end = idx + 3
        lo = expand_path_left(blob, idx)
        raw = blob[lo:end]
        if is_source_path(raw):
            out.append({"va": f"0x{va + lo:x}", "text": raw.decode("latin1")})
        idx = blob.find(b".rs", end)
    return out


def scan_locations(blob: bytes, blob_va: int, str_blob: bytes, str_va: int,
                   base: int) -> list[dict]:
    """Find `[ptr][len][line][col]` Location records in one data blob.

    Pointers are accepted in both forms: image-base VA (what the linker writes)
    and image-base-relative RVA (in case a build stored the unrelocated form).
    """
    out = []
    str_end = str_va + len(str_blob)
    for off in range(0, len(blob) - 23, 8):
        ptr, length = struct.unpack_from("<QQ", blob, off)
        form = None
        target = None
        if str_va <= ptr < str_end:
            form, target = "va", ptr
        elif str_va - base <= ptr + base < str_end:
            form, target = "rva", ptr + base
        if form is None or not (4 <= length <= 512):
            continue
        raw = str_blob[target - str_va: target - str_va + length]
        if not is_source_path(raw):
            continue
        line, col = struct.unpack_from("<II", blob, off + 16)
        if not (1 <= line < 100000 and 1 <= col < 1000):
            continue
        out.append({
            "static": blob_va + off,
            "file": raw.decode("latin1"),
            "line": line,
            "col": col,
            "ptr": target,
            "length": length,
            "form": form,
        })
    return out


def collect_locations(sections: dict, base: int) -> list[dict]:
    """All Location statics in non-executable data sections (.rdata, .data)."""
    str_va, str_blob = sections[".rdata"]
    locs = []
    for name in (".rdata", ".data"):
        if name not in sections:
            continue
        va, blob = sections[name]
        locs.extend(scan_locations(blob, va, str_blob, str_va, base))
    # deterministic order; keep duplicates (distinct statics for the same site
    # can exist after identical-code folding) but sort by address
    locs.sort(key=lambda d: d["static"])
    return locs


# --------------------------------------------------------------------------- #
# .pdata function bounds
# --------------------------------------------------------------------------- #
def parse_pdata_bytes(data: bytes, text_va: int, text_end: int) -> list[tuple[int, int]]:
    """Parse RUNTIME_FUNCTION entries (begin, end), keep valid .text ranges."""
    out = []
    for off in range(0, len(data) - 11, 12):
        begin, end = struct.unpack_from("<II", data, off)
        begin += text_va
        end += text_va
        if begin < end and text_va <= begin < text_end and end <= text_end:
            out.append((begin, end))
    out.sort()
    return out


def parse_pdata(pe, sections: dict) -> list[tuple[int, int]]:
    if ".pdata" not in sections:
        raise ToolError("no .pdata section - cannot recover function bounds")
    text_va, text = sections[".text"]
    _, pdata = sections[".pdata"]
    return parse_pdata_bytes(pdata, text_va, text_va + len(text))


def function_at(entries: list[tuple[int, int]], begins: list[int], addr: int):
    idx = bisect.bisect_right(begins, addr) - 1
    if idx >= 0 and entries[idx][0] <= addr < entries[idx][1]:
        return entries[idx][0]
    return None


# --------------------------------------------------------------------------- #
# code references
# --------------------------------------------------------------------------- #
def parse_rip_disp(op_str: str):
    """Displacement of `[rip + 0x..]` / `[rip - 0x..]`, or None."""
    m = RIP_DISP_RE.search(op_str)
    if not m:
        return None
    disp = int(m.group(2), 16)
    return -disp if m.group(1) == "-" else disp


def find_refs(sections: dict, entries: list[tuple[int, int]],
              location_vas: set[int]) -> dict[int, list[tuple[int, str]]]:
    """rip-relative references to Location statics, keyed by target VA.

    Decoding restarts at every .pdata function start, so a data blob inside
    .text cannot desynchronise the whole sweep.
    """
    import capstone

    text_va, text = sections[".text"]
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False
    refs: dict[int, list[tuple[int, str]]] = {}
    for begin, end in entries:
        code = text[begin - text_va: end - text_va]
        for insn in md.disasm(code, begin):
            if "rip" not in insn.op_str:
                continue
            disp = parse_rip_disp(insn.op_str)
            if disp is None:
                continue
            target = insn.address + insn.size + disp
            if target in location_vas:
                refs.setdefault(target, []).append((insn.address, insn.mnemonic))
    return refs


def find_absolute_refs(sections: dict, location_vas: set[int]) -> dict[int, list[int]]:
    """`movabs reg, imm64` style references (raw 8-byte VA scan in .text)."""
    text_va, text = sections[".text"]
    out: dict[int, list[int]] = {}
    for va in location_vas:
        needle = struct.pack("<Q", va)
        idx = text.find(needle)
        while idx != -1:
            out.setdefault(va, []).append(text_va + idx)
            idx = text.find(needle, idx + 1)
    return out


# --------------------------------------------------------------------------- #
# naming and classification
# --------------------------------------------------------------------------- #
def short_source(file: str) -> str:
    """Drop registry/rustc prefixes: keep `crate-1.2.3/src/..` or `library/..`."""
    p = file.replace("\\", "/")
    m = re.search(r"/registry/(?:src/)?(?:index\.crates\.io-)?[0-9a-f]{16}/(.+)$", p)
    if m:
        p = m.group(1)
    m = RUSTC_HASH_RE.search(p)
    if m:
        p = p[m.end():]
        if "/library/" in "/" + p:
            p = p[p.index("library/"):]
    return p.lstrip("/")


def format_location_name(file: str, line: int) -> str:
    """`src/loadbar.rs` + 246 -> `src_loadbar_rs_246`; long paths get a hash."""
    base = re.sub(r"[^A-Za-z0-9]+", "_", short_source(file)).strip("_")
    if len(base) > 56:
        digest = zlib.crc32(file.encode("utf-8")) & 0xFFFFFFFF
        base = base[:47] + f"_{digest:08x}"
    return f"{base}_{line}"


def classify_source(file: str) -> str:
    """first-party | crate | std | rustc-build."""
    p = file.replace("\\", "/")
    if RUSTC_HASH_RE.search(p) or "/library/" in p or p.startswith("library/"):
        return "std"
    if "registry/src/" in p or "/.cargo/" in p or VERSION_DIR_RE.search(p):
        return "crate"
    return "first-party"


def extract_crates(paths: list[str]) -> list[dict]:
    """Third-party crate names + versions from versioned source directories."""
    found: dict[tuple[str, str], str] = {}
    for path in paths:
        p = path.replace("\\", "/")
        for m in VERSION_DIR_RE.finditer(p):
            name, version = m.group(1), m.group(2)
            if name.startswith("index.crates.io"):
                continue
            found.setdefault((name, version), path)
    return [
        {"name": n, "version": v, "evidence": found[(n, v)]}
        for n, v in sorted(found)
    ]


def rustc_commit(paths: list[str]) -> str | None:
    for path in paths:
        m = RUSTC_HASH_RE.search(path.replace("\\", "/"))
        if m:
            return m.group(1)
    return None


def registry_hash(paths: list[str]) -> str | None:
    for path in paths:
        m = REGISTRY_RE.search(path.replace("\\", "/"))
        if m:
            return m.group(1)
    return None


# --------------------------------------------------------------------------- #
# map assembly
# --------------------------------------------------------------------------- #
def build_map(sections: dict, entries: list[tuple[int, int]],
              locations: list[dict], refs: dict[int, list[tuple[int, str]]],
              abs_refs: dict[int, list[int]] | None = None,
              binary: dict | None = None) -> dict:
    begins = [b for b, _ in entries]
    end_of = dict(entries)
    loc_by_static = {d["static"]: d for d in locations}

    # group references by containing function
    per_func: dict[int, dict[tuple[str, int, int], dict]] = {}
    ref_count = 0
    for static_va, hits in refs.items():
        loc = loc_by_static[static_va]
        for insn_va, mnemonic in hits:
            func_va = function_at(entries, begins, insn_va)
            if func_va is None:
                continue
            ref_count += 1
            key = (loc["file"], loc["line"], loc["col"])
            slot = per_func.setdefault(func_va, {})
            if key not in slot:
                slot[key] = {
                    "file": loc["file"], "line": loc["line"], "col": loc["col"],
                    "at": insn_va, "static": static_va, "insn": mnemonic,
                }
    for static_va, addrs in (abs_refs or {}).items():
        loc = loc_by_static[static_va]
        for insn_va in addrs:
            func_va = function_at(entries, begins, insn_va)
            if func_va is None:
                continue
            ref_count += 1
            key = (loc["file"], loc["line"], loc["col"])
            per_func.setdefault(func_va, {}).setdefault(key, {
                "file": loc["file"], "line": loc["line"], "col": loc["col"],
                "at": insn_va, "static": static_va, "insn": "imm",
            })

    # name functions; disambiguate collisions in VA order. Prefer a first-party
    # location for the name, then a crate, then std.
    kind_rank = {"first-party": 0, "crate": 1, "std": 2}
    used: dict[str, int] = {}
    functions = {}
    for func_va in sorted(per_func):
        locs = sorted(per_func[func_va].values(),
                      key=lambda d: (kind_rank.get(classify_source(d["file"]), 3),
                                     d["file"], d["line"], d["col"]))
        name = format_location_name(locs[0]["file"], locs[0]["line"])
        if name in used:
            used[name] += 1
            name = f"{name}_{used[name]}"
        else:
            used[name] = 1
        functions[f"0x{func_va:x}"] = {
            "va": f"0x{func_va:x}",
            "end": f"0x{end_of.get(func_va, 0):x}",
            "name": name,
            "locations": [
                {"file": d["file"], "line": d["line"], "col": d["col"],
                 "at": f"0x{d['at']:x}", "static": f"0x{d['static']:x}"}
                for d in locs
            ],
        }

    # per-source-file summary over locations (not functions) and functions
    files: dict[str, dict] = {}
    for loc in locations:
        entry = files.setdefault(loc["file"], {"kind": classify_source(loc["file"]),
                                               "locations": 0, "functions": 0})
        entry["locations"] += 1
    seen_func_file: set[tuple[int, str]] = set()
    for func_va, info in functions.items():
        for loc in info["locations"]:
            key = (int(func_va, 16), loc["file"])
            if key not in seen_func_file:
                seen_func_file.add(key)
                files[loc["file"]]["functions"] += 1

    all_paths = sorted({loc["file"] for loc in locations})
    crates = extract_crates(all_paths)
    commit = rustc_commit(all_paths)
    reg = registry_hash(all_paths)
    std_paths = sorted(p for p in all_paths if classify_source(p) == "std")

    unique_sites = {(loc["file"], loc["line"], loc["col"]) for loc in locations}
    result = {
        "binary": binary or {},
        "stats": {
            "location_statics": len(locations),
            "unique_panic_sites": len(unique_sites),
            "labelled_functions": len(functions),
            "code_refs": ref_count,
            "source_files": len(files),
            "first_party_files": sum(1 for f in files.values() if f["kind"] == "first-party"),
            "crate_files": sum(1 for f in files.values() if f["kind"] == "crate"),
            "std_files": sum(1 for f in files.values() if f["kind"] == "std"),
            "pdata_functions": len(entries),
        },
        "rustc": {
            "commit": commit,
            "registry_hash": reg,
            "std_source_files": len(std_paths),
        },
        "crates": crates,
        "functions": functions,
        "source_files": dict(sorted(files.items())),
    }
    return result


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #
def render_markdown(result: dict, top: int = 40) -> str:
    stats = result["stats"]
    lines = [
        "# Rust source map (generated by `_re/rust_panic_map.py`)",
        "",
        f"- binary: `{result['binary'].get('path', '?')}`",
        f"- sha256: `{result['binary'].get('sha256', '?')}`",
        f"- Location statics: **{stats['location_statics']}** "
        f"({stats['unique_panic_sites']} unique panic sites)",
        f"- labelled functions: **{stats['labelled_functions']}** "
        f"of {stats['pdata_functions']} .pdata functions",
        f"- rustc commit: `{result['rustc']['commit']}`",
        "",
        f"## First-party source files (top {top} by labelled functions)",
        "",
        "| source file | functions | panic sites |",
        "|---|---:|---:|",
    ]
    first = [(f, e) for f, e in result["source_files"].items() if e["kind"] == "first-party"]
    first.sort(key=lambda kv: (-kv[1]["functions"], -kv[1]["locations"], kv[0]))
    for file, entry in first[:top]:
        lines.append(f"| `{file}` | {entry['functions']} | {entry['locations']} |")
    lines += ["", "## Third-party crates", "", "| crate | version | evidence |", "|---|---|---|"]
    for crate in result["crates"]:
        ev = crate["evidence"].replace("|", "\\|")
        lines.append(f"| {crate['name']} | {crate['version']} | `{ev}` |")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=None, help=f"target PE (default: {DEFAULT_EXE})")
    ap.add_argument("--build", default=None,
                    help="registry build id (e.g. 2301): sets --exe and the "
                         "build-suffixed default output paths")
    ap.add_argument("--allow-mismatch", action="store_true")
    ap.add_argument("--out", default=MAP_JSON)
    ap.add_argument("--md-out", default=MAP_MD)
    ap.add_argument("--no-refs", action="store_true",
                    help="skip the .text reference pass (Location statics only)")
    ap.add_argument("--no-abs-refs", action="store_true",
                    help="skip the raw 8-byte absolute-reference scan")
    ap.add_argument("--print-table", action="store_true")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--pretty", action="store_true", help="indented JSON (larger)")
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
                print(f"[rust_panic_map] ERROR: build {build.id} exe not found",
                      file=sys.stderr)
                return 2
            args.exe = str(exe)
        if args.out == MAP_JSON:
            args.out = os.path.join("_re", f"rust_source_map_{build.id}.json")
        if args.md_out == MAP_MD:
            args.md_out = os.path.join("_re", f"rust_source_map_{build.id}.md")
        # another build's exe never matches the pinned hash by design
        args.allow_mismatch = True

    try:
        path = resolve_binary(args.exe)
        pe = check_binary(path, args.allow_mismatch)
    except ToolError as exc:
        print(f"[rust_panic_map] ERROR: {exc}", file=sys.stderr)
        return 2

    sections = section_data(pe)
    if ".rdata" not in sections or ".text" not in sections:
        print("[rust_panic_map] ERROR: expected .rdata and .text sections", file=sys.stderr)
        return 2

    print(f"[rust_panic_map] {path}")
    locations = collect_locations(sections, pe.OPTIONAL_HEADER.ImageBase)
    print(f"[rust_panic_map] Location statics: {len(locations)}")
    entries = parse_pdata(pe, sections)
    print(f"[rust_panic_map] .pdata functions: {len(entries)}")

    refs: dict[int, list[tuple[int, str]]] = {}
    abs_refs: dict[int, list[int]] = {}
    if not args.no_refs and locations:
        vas = {loc["static"] for loc in locations}
        refs = find_refs(sections, entries, vas)
        print(f"[rust_panic_map] Location statics with code refs: {len(refs)}")
        if not args.no_abs_refs:
            abs_refs = find_absolute_refs(sections, vas - set(refs))
            if abs_refs:
                print(f"[rust_panic_map] extra absolute refs: {len(abs_refs)}")

    binary = {"path": path, "sha256": sha256_file(path),
              "image_base": f"0x{pe.OPTIONAL_HEADER.ImageBase:x}"}
    result = build_map(sections, entries, locations, refs, abs_refs, binary)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        if args.pretty:
            json.dump(result, fh, indent=1, sort_keys=True)
        else:
            json.dump(result, fh, sort_keys=True, separators=(",", ":"))
        fh.write("\n")
    md = render_markdown(result, args.top)
    with open(args.md_out, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"[rust_panic_map] wrote {args.out} ({os.path.getsize(args.out)} bytes)")
    print(f"[rust_panic_map] wrote {args.md_out}")
    if args.print_table:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())

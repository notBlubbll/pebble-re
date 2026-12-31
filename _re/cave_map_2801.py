#!/usr/bin/env python3
"""Derive and verify the 2801 cave map (static, PE-level).

A cave family in ``mods/clientside/src/caves.py`` is a range of bytes the mod
plan overwrites.  The rules a cave must satisfy are:

* the range is mapped by the exe (file-backed bytes, a mapped zero tail or
  ``.bss``) and reads zero in the pristine image;
* no base relocation targets it (width-aware: a DIR64 entry covers 8 bytes, a
  HIGHLOW entry 4, ...);
* no pointer-sized (8-byte) value anywhere in the image file points into it;
* it is not covered by a ``.pdata`` function range;
* no two cave families of one build overlap, and each slot fits its family.

This tool reads those facts straight from the PE (a section table, the base
relocation directory, the ``.pdata`` directory and the image bytes) so any
agent can re-run the derivation for a new build.

Commands
--------

    python _re/cave_map_2801.py sections [--exe PATH]
        The PE section table with each section's spare space
        (VA + VirtualSize .. raw end .. page end).

    python _re/cave_map_2801.py runs [--exe PATH] [--section .rdata]
                                     [--min 0x100]
        Every zero run (>= --min bytes) in the mapped image of the selected
        sections, with 24 bytes of left/right context and the run's VA range.

    python _re/cave_map_2801.py search [--from 2301] [--exe PATH]
                                       [--families a,b]
        For every family of the source build's cave map: the zero run around
        it in the source exe, then the left/right context bytes searched in the
        target exe to locate the same slack.  Prints the candidate target VAs
        (and any section-spare mapping).

    python _re/cave_map_2801.py check [--build 2801] [--exe PATH]
        Checks every family of ``caves.CAVES[build]`` against the exe:
        mapped, zero, relocs, ptr, pdata, slot fit, and prints the family
        table with the counts.  Exit code 1 when any check fails.

    python _re/cave_map_2801.py report [--build 2801] [--exe PATH]
        Renders the Markdown family table (same columns as
        docs/builds/2301/caves.md).

    python _re/cave_map_2801.py neighbours [--build 2801] [--exe PATH]
        For every family in the map: the zero run, 16 bytes before and after
        the family and the printable strings around the run (the evidence used
        to recognise the same slack as the previous build).

The exe defaults to the build's ``builds.find_exe()`` path; pass ``--exe`` to
point at the working copy under ``%TEMP%\\opencode\\Pebble-<build>`` (the
updater copy and the working copy have the same SHA-256).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

#: Width in bytes of each IMAGE_REL_BASED_* type (the bytes the loader writes).
RELOC_WIDTH = {
    0: 0,    # IMAGE_REL_BASED_ABSOLUTE (padding)
    1: 2,    # HIGH
    2: 2,    # LOW
    3: 4,    # HIGHLOW
    4: 2,    # HIGHADJ
    5: 4,    # MIPS_JMPADDR / ARM_MOV32 / RISCV_HIGH20
    6: 4,    # reserved
    7: 4,    # THUMB_MOV32 / RISCV_LOW12I
    8: 4,    # RISCV_LOW12S
    9: 4,    # MIPS_JMPADDR16
    10: 8,   # DIR64
}
PTR_WIDTH = 8


class Image:
    """A PE file with the pieces the cave rules need."""

    def __init__(self, path):
        import pefile
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.size_of_image = self.pe.OPTIONAL_HEADER.SizeOfImage
        self.size_of_headers = self.pe.OPTIONAL_HEADER.SizeOfHeaders
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            self.sections.append({
                "name": name,
                "va": s.VirtualAddress,
                "vs": s.Misc_VirtualSize,
                "raw": s.SizeOfRawData,
                "ptr": s.PointerToRawData,
                "mapped": (max(s.Misc_VirtualSize, s.SizeOfRawData) + 0xFFF) & ~0xFFF,
            })
        self.by_name = {s["name"]: s for s in self.sections}
        self.relocs = self._parse_relocs()
        self.pdata = self._parse_pdata()
        self._ptr_views = None

    # -- PE structures -------------------------------------------------- #
    def _parse_relocs(self):
        """[(rva, type, width)] from the base relocation directory."""
        dirs = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY
        reloc = dirs[5]
        start, size = reloc.VirtualAddress, reloc.Size
        if not start or not size:
            return []
        offset = self.rva_to_offset(start)
        blob = self.data[offset:offset + size]
        out = []
        pos = 0
        while pos + 8 <= len(blob):
            page_rva, block_size = (
                int.from_bytes(blob[pos:pos + 4], "little"),
                int.from_bytes(blob[pos + 4:pos + 8], "little"),
            )
            if block_size < 8:
                break
            for i in range(pos + 8, pos + block_size, 2):
                if i + 2 > len(blob):
                    break
                entry = int.from_bytes(blob[i:i + 2], "little")
                kind = entry >> 12
                target = page_rva + (entry & 0xFFF)
                width = RELOC_WIDTH.get(kind, 0)
                if kind != 0 and width:
                    out.append((target, kind, width))
            pos += block_size
        return out

    def _parse_pdata(self):
        """[(begin_rva, end_rva)] from the exception directory (.pdata)."""
        dirs = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY
        pdata = dirs[3]
        start, size = pdata.VirtualAddress, pdata.Size
        if not start or not size:
            return []
        offset = self.rva_to_offset(start)
        blob = self.data[offset:offset + size]
        out = []
        for pos in range(0, len(blob) - 11, 12):
            begin, end, _unwind = (
                int.from_bytes(blob[pos:pos + 4], "little"),
                int.from_bytes(blob[pos + 4:pos + 8], "little"),
                int.from_bytes(blob[pos + 8:pos + 12], "little"),
            )
            if begin < end:
                out.append((begin, end))
        return out

    # -- address translation ------------------------------------------- #
    def rva_to_offset(self, rva):
        if rva < self.size_of_headers:
            return rva
        for s in self.sections:
            if s["va"] <= rva < s["va"] + s["raw"]:
                return s["ptr"] + (rva - s["va"])
        return None

    def offset_to_rva(self, offset):
        for s in self.sections:
            if s["ptr"] <= offset < s["ptr"] + s["raw"]:
                return s["va"] + (offset - s["ptr"])
        if offset < self.size_of_headers:
            return offset
        return None
    def rva_to_va(self, rva):
        return self.base + rva

    def section_of_rva(self, rva):
        for s in self.sections:
            if s["va"] <= rva < s["va"] + max(s["mapped"], 1):
                return s
        return None

    def mapped_bytes(self, section):
        """Section bytes up to the page-aligned mapped end (zero filled tail)."""
        raw = self.data[section["ptr"]:section["ptr"] + section["raw"]]
        return raw + bytes(section["mapped"] - len(raw))

    def read_rva(self, rva, size):
        """Mapped bytes at rva (zero for the tail; None when unmapped)."""
        if rva < self.size_of_headers:
            blob = self.data[:self.size_of_headers]
            return blob[rva:rva + size] + bytes(max(0, rva + size - len(blob)))
        sec = self.section_of_rva(rva)
        if sec is None:
            return None
        blob = self.mapped_bytes(sec)
        offset = rva - sec["va"]
        if offset + size > len(blob):
            return None
        return blob[offset:offset + size]

    # -- rules ---------------------------------------------------------- #
    def zero_run(self, rva):
        """(start_rva, end_rva) of the zero run containing rva in its section."""
        if rva < self.size_of_headers:
            blob = self.data[:self.size_of_headers]
            offset = rva
            if offset >= len(blob) or blob[offset] != 0:
                return None
            lo = offset
            while lo > 0 and blob[lo - 1] == 0:
                lo -= 1
            hi = offset
            while hi < len(blob) and blob[hi] == 0:
                hi += 1
            return lo, hi
        sec = self.section_of_rva(rva)
        if sec is None:
            return None
        blob = self.mapped_bytes(sec)
        offset = rva - sec["va"]
        if offset >= len(blob) or blob[offset] != 0:
            return None
        lo = offset
        while lo > 0 and blob[lo - 1] == 0:
            lo -= 1
        hi = offset
        while hi < len(blob) and blob[hi] == 0:
            hi += 1
        return sec["va"] + lo, sec["va"] + hi

    def zero_runs(self, section_name, min_size):
        sec = self.by_name[section_name]
        blob = self.mapped_bytes(sec)
        out = []
        i, n = 0, len(blob)
        while i < n:
            if blob[i] == 0:
                j = i
                while j < n and blob[j] == 0:
                    j += 1
                if j - i >= min_size:
                    out.append((sec["va"] + i, sec["va"] + j))
                i = j
            else:
                i += 1
        return out

    def relocs_in(self, lo, hi):
        """Base relocation entries whose written bytes overlap [lo, hi)."""
        return [r for r in self.relocs
                if r[0] < hi and r[0] + r[2] > lo]

    def pdata_in(self, lo, hi):
        """.pdata function ranges overlapping [lo, hi)."""
        return [p for p in self.pdata if p[0] < hi and p[1] > lo]

    def _ptr_arrays(self):
        if self._ptr_views is None:
            import numpy as np
            data = self.data
            views = []
            for shift in range(PTR_WIDTH):
                count = (len(data) - shift) // PTR_WIDTH
                if count <= 0:
                    continue
                arr = np.frombuffer(data, dtype="<u8", count=count, offset=shift)
                views.append((shift, arr))
            self._ptr_views = views
        return self._ptr_views

    def ptrs_in(self, lo, hi, limit=None):
        """[(va, value)] for every 8-byte window of the image file whose
        value is a VA inside [lo, hi).  Scans every byte offset (all 8
        alignments), so it is not limited to aligned data.

        Returns (count, first ``limit`` matches as (location_va, value)).
        """
        import numpy as np
        lower, upper = lo, hi
        total = 0
        hits = []
        for shift, arr in self._ptr_arrays():
            mask = (arr >= lower) & (arr < upper)
            if not mask.any():
                continue
            idx = np.nonzero(mask)[0]
            total += int(idx.size)
            if limit is not None and len(hits) < limit:
                for i in idx[:limit - len(hits)]:
                    file_off = shift + int(i) * PTR_WIDTH
                    rva = self.offset_to_rva(file_off)
                    loc = self.base + rva if rva is not None else None
                    hits.append((loc, int(arr[i])))
        return total, hits

    def check_range(self, va, size, section_name=None, with_ptrs=True):
        """Apply the cave rules to [va, va+size).

        Returns a dict: section, mapped, file_backed_zero, relocs, pdata,
        ptr (count), ptr_hits, problems (list of strings).
        """
        lo, hi = va, va + size
        problems = []
        rva = va - self.base
        rva_end = rva + size
        result = {
            "section": None, "mapped": False, "file_backed_zero": None,
            "relocs": None, "pdata": None, "ptr": None, "ptr_hits": [],
            "problems": problems, "zero_run": None,
        }
        if section_name == ".headers":
            if rva_end > self.size_of_headers:
                problems.append(f"beyond SizeOfHeaders {self.size_of_headers:#x}")
            else:
                result["section"] = ".headers"
                result["mapped"] = True
                blob = self.read_rva(rva, size)
                result["file_backed_zero"] = (blob == bytes(size))
        else:
            sec = self.section_of_rva(rva)
            if sec is None:
                problems.append("start not mapped")
                return result
            if section_name and sec["name"] != section_name:
                problems.append(f"section is {sec['name']}, expected {section_name}")
            result["section"] = sec["name"]
            if rva_end > sec["va"] + sec["mapped"]:
                problems.append("ends beyond mapped section end "
                                f"{self.base + sec['va'] + sec['mapped']:#x}")
            else:
                result["mapped"] = True
            if sec["name"] == ".bss":
                result["file_backed_zero"] = True
            else:
                blob = self.read_rva(rva, size)
                if blob is None:
                    result["file_backed_zero"] = False
                    problems.append("not mapped")
                else:
                    result["file_backed_zero"] = blob == bytes(size)
        if result["mapped"] and not result["file_backed_zero"]:
            problems.append("non-zero bytes in the pristine image")
        run = self.zero_run(rva)
        if run is not None:
            result["zero_run"] = (self.base + run[0], self.base + run[1])
        if run is not None and run[0] <= rva and rva_end <= run[1]:
            result["zero_run_contains"] = True
        else:
            result["zero_run_contains"] = False
        relocs = self.relocs_in(rva, rva_end)
        result["relocs"] = len(relocs)
        if relocs:
            problems.append(f"{len(relocs)} base relocation(s) overlap "
                            f"(first at {self.base + relocs[0][0]:#x})")
        pdata = self.pdata_in(rva, rva_end)
        result["pdata"] = len(pdata)
        if pdata:
            problems.append(f"{len(pdata)} .pdata range(s) overlap")
        if with_ptrs:
            count, hits = self.ptrs_in(lo, hi, limit=5)
            result["ptr"] = count
            result["ptr_hits"] = hits
            if count:
                problems.append(f"{count} pointer-sized value(s) point into it")
        return result


# --------------------------------------------------------------------------- #
# helpers for the commands
# --------------------------------------------------------------------------- #
def default_exe(build_id):
    from mods.clientside.src import builds
    exe = builds.by_id(build_id).find_exe()
    if exe is None:
        raise SystemExit(f"no Pebble.exe for build {build_id} found")
    return exe


def find_bytes(data, needle):
    out = []
    if not needle:
        return out
    i = data.find(needle)
    while i != -1:
        out.append(i)
        i = data.find(needle, i + 1)
    return out


def context_candidates(img, rva_lo, rva_hi, widths=(64, 48, 32, 24, 16, 12, 8)):
    """(left, right) candidate byte strings around a zero run, longest first.

    The left context ends at the run start (the bytes right before the zeros);
    the right context begins at the run end.  Only non-trivial (non-all-zero)
    contexts are returned.
    """
    out = []
    for w in widths:
        left = img.read_rva(rva_lo - w, w) if rva_lo >= w else None
        right = img.read_rva(rva_hi, w)
        if left is not None and left.strip(b"\0"):
            out.append(("left", left))
        if right is not None and right.strip(b"\0"):
            out.append(("right", right))
    return out


def cmd_sections(args):
    img = Image(args.exe)
    print(f"{img.path}  base {img.base:#x}  SizeOfImage {img.size_of_image:#x}  "
          f"SizeOfHeaders {img.size_of_headers:#x}")
    header_start = img.size_of_headers
    while header_start > 0 and img.data[header_start - 1] == 0:
        header_start -= 1
    print(f"| Section | VA | VirtualSize | RawSize | spare (VS..raw) | spare (VS..page) |")
    print(f"|---|---:|---:|---:|---:|---:|")
    print(f"| .headers | - | - | - | - | {img.size_of_headers - header_start:#x} "
          f"(zero from {img.base + header_start:#x}) |")
    for s in img.sections:
        vs_end = s["va"] + s["vs"]
        raw_end = s["va"] + s["raw"]
        mapped_end = s["va"] + s["mapped"]
        print(f"| {s['name']} | {img.base + s['va']:#x} | {s['vs']:#x} | "
              f"{s['raw']:#x} | {max(0, raw_end - vs_end):#x} | "
              f"{max(0, mapped_end - vs_end):#x} |")
    return 0


def cmd_runs(args):
    img = Image(args.exe)
    names = [args.section] if args.section else [s["name"] for s in img.sections]
    for name in names:
        if name == ".headers":
            continue
        runs = img.zero_runs(name, args.min)
        if not runs:
            continue
        print(f"== {name} (VA {img.base + img.by_name[name]['va']:#x}, "
              f"mapped end {img.base + img.by_name[name]['va'] + img.by_name[name]['mapped']:#x})")
        for lo, hi in runs:
            left = img.read_rva(lo - 24, 24) if lo >= 24 else None
            right = img.read_rva(hi, 24)
            print(f"  [{img.base + lo:#x}, {img.base + hi:#x}) len={hi - lo:#x}")
            print(f"      left={left!r}")
            print(f"      right={right!r}")
    return 0


def cmd_search(args):
    from mods.clientside.src import caves
    src = Image(args.source_exe or default_exe(args.source))
    dst = Image(args.exe)
    selected = caves.CAVES[args.source]
    names = list(selected)
    if args.families:
        wanted = set(args.families.split(","))
        names = [n for n in names if n in wanted]
    print(f"source {args.source}: {src.path}")
    print(f"target {args.exe}: {dst.path}")
    for name in names:
        cave = selected[name]
        rva = cave.va - src.base
        run = src.zero_run(rva)
        if run is None:
            print(f"== {name}: source VA {cave.va:#x} is not zero")
            continue
        lo, hi = run
        print(f"== {name}: src family {cave.va:#x} size {cave.size:#x} "
              f"section {cave.section}; src zero run "
              f"[{src.base + lo:#x}, {src.base + hi:#x}) len={hi - lo:#x}")
        found = False
        for side, blob in context_candidates(src, lo, hi):
            hits = find_bytes(dst.data, blob)
            if len(hits) == 1:
                off = hits[0]
                rva_hit = dst.offset_to_rva(off)
                va_hit = dst.base + rva_hit if rva_hit is not None else None
                sec = dst.section_of_rva(rva_hit) if rva_hit is not None else None
                sec_name = sec["name"] if sec else (
                    ".headers" if rva_hit < dst.size_of_headers else None)
                print(f"   {side} ctx {len(blob)}B UNIQUE at file {off:#x} rva "
                      f"{rva_hit:#x} va {va_hit:#x} sec {sec_name}")
                print(f"      ctx={blob!r}")
                found = True
                break
            elif hits:
                locs = []
                for off in hits:
                    r = dst.offset_to_rva(off)
                    locs.append(f"{dst.base + r:#x}" if r is not None else f"file {off:#x}")
                print(f"   {side} ctx {len(blob)}B -> {len(hits)} hits: {', '.join(locs)}")
                print(f"      ctx={blob!r}")
                found = True
                break
            else:
                print(f"   {side} ctx {len(blob)}B no hit {blob!r}")
        if not found:
            print("   no context hit")
    return 0


def cmd_check(args):
    from mods.clientside.src import caves
    img = Image(args.exe)
    entries = caves.for_build(args.build)
    if not entries:
        print(f"build {args.build} has no cave map")
        return 1
    failures = 0
    ordered = sorted(entries.values(), key=lambda c: c.va)
    for first, second in zip(ordered, ordered[1:]):
        if first.va + first.size > second.va:
            print(f"OVERLAP: {first.name} {first.va:#x}+{first.size:#x} "
                  f"overlaps {second.name} {second.va:#x}")
            failures += 1
    print(f"{img.path}")
    print(f"| family | VA | size | section | zero run | file zero | relocs | ptr | pdata | slots | verdict |")
    print(f"|---|---:|---:|---|---:|---|---:|---:|---:|---:|---|")
    for name, cave in entries.items():
        res = img.check_range(cave.va, cave.size, cave.section)
        slots_ok = all(s.offset >= 0 and s.offset + s.size <= cave.size
                        for s in cave.slots)
        if not slots_ok:
            res["problems"].append("slot outside family")
        run = res.get("zero_run")
        run_txt = "-" if not run else (
            f"[{run[0]:#x},{run[1]:#x}) {run[1] - run[0]:#x}")
        verdict = "OK" if not res["problems"] else "; ".join(res["problems"])
        if res["problems"]:
            failures += 1
        print(f"| `{name}` | {cave.va:#x} | {cave.size:#x} | {cave.section} | "
              f"{run_txt} | {res['file_backed_zero']} | {res['relocs']} | "
              f"{res['ptr']} | {res['pdata']} | {'ok' if slots_ok else 'BAD'} | "
              f"{verdict} |")
    print(f"{failures} failure(s)")
    return 1 if failures else 0


def cmd_neighbours(args):
    from mods.clientside.src import caves
    img = Image(args.exe)
    entries = caves.for_build(args.build)
    for name, cave in entries.items():
        rva = cave.va - img.base
        run = img.zero_run(rva)
        run_txt = "-" if run is None else (
            f"[{img.base + run[0]:#x},{img.base + run[1]:#x}) len {run[1] - run[0]:#x}")
        left = img.read_rva(rva - 16, 16) if rva >= 16 else b""
        right = img.read_rva(rva + cave.size, 16) or b""
        print(f"== {name} {cave.va:#x} size {cave.size:#x} zero run {run_txt}")
        print(f"   left16 ={left.hex()}")
        print(f"   right16={right.hex()}")
        if run is not None:
            pre = img.read_rva(run[0] - 16, 16) if run[0] >= 16 else b""
            post = img.read_rva(run[1], 16) or b""
            print(f"   run-16  ={pre.hex()} {pre!r}")
            print(f"   run+16  ={post.hex()} {post!r}")
    return 0


def cmd_report(args):
    from mods.clientside.src import caves
    img = Image(args.exe)
    entries = caves.for_build(args.build)
    print(f"| family | {args.build} VA | size | section | zero run | relocs | ptr | hosts |")
    print(f"|---|---:|---:|---|---:|---:|---:|---|")
    for name, cave in entries.items():
        res = img.check_range(cave.va, cave.size, cave.section)
        run = res.get("zero_run")
        run_txt = "-" if not run else f"{run[1] - run[0]:#x}"
        hosts = ", ".join(sorted({s.mod for s in cave.slots})) or "-"
        print(f"| `{name}` | {cave.va:#x} | {cave.size:#x} | {cave.section} | "
              f"{run_txt} | {res['relocs']} | {res['ptr']} | {hosts} |")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    def add_exe(p, default_build=None):
        p.add_argument("--exe", default=None,
                       help="Pebble.exe path (default: the build's find_exe())")
        if default_build:
            p.add_argument("--build", default=default_build,
                           help=f"build id (default: {default_build})")

    p = sub.add_parser("sections", help="PE section table and spares")
    p.add_argument("--exe", default=None)
    p.set_defaults(func=cmd_sections)

    p = sub.add_parser("runs", help="list zero runs")
    p.add_argument("--exe", default=None)
    p.add_argument("--section", default=None)
    p.add_argument("--min", type=lambda v: int(v, 0), default=0x100)
    p.set_defaults(func=cmd_runs)

    p = sub.add_parser("search", help="locate 2301 families in another exe")
    p.add_argument("--source", default="2301")
    p.add_argument("--source-exe", default=None)
    p.add_argument("--exe", default=None)
    p.add_argument("--families", default=None)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("check", help="check caves.py families against an exe")
    p.add_argument("--build", default="2801")
    p.add_argument("--exe", default=None)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("report", help="render the family markdown table")
    p.add_argument("--build", default="2801")
    p.add_argument("--exe", default=None)
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("neighbours", help="zero run and context around each family")
    p.add_argument("--build", default="2801")
    p.add_argument("--exe", default=None)
    p.set_defaults(func=cmd_neighbours)

    args = parser.parse_args(argv)
    if getattr(args, "exe", None) is None and hasattr(args, "func"):
        build_id = getattr(args, "build", None) or getattr(args, "source", None) or "2801"
        args.exe = default_exe(build_id)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

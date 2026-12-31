"""Derive the client-struct displacement migration map between two Pebble builds.

    python -m _re.offset_drift OLD.exe NEW.exe --json _re/offset_drift_2301.json \
        --md docs/builds/2301/offsets.md

Method
------
1. Read every ``.pdata`` function range from both images.
2. Disassemble each function with capstone and build a *shape signature*: the
   instruction mnemonics plus each operand string with every hex literal
   replaced by ``0x#`` (so displacement, branch and immediate changes do not
   affect the signature).  A signature that is unique in both images pairs the
   two functions.
3. For every matched pair, align instruction by instruction (the signature
   proves the instruction count and the mnemonic/shape sequence) and compare
   the ``[reg + disp]`` memory operands of the same base register.
4. Aggregate ``old displacement -> {new displacement: support}`` over all
   pairs.  A displacement with only ``new == old`` is unchanged.

This is evidence of how the *same function* uses the struct, not a delta: a
field can move by one amount in one block and another in the next, so the map
is consulted per displacement, never applied as a single shift.

Only per-function disassembly is done - never a whole-section sweep.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re

import capstone
import pefile

IMAGE_BASE = 0x140000000
_MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
_MD.detail = False
_HEX = re.compile(r"0x[0-9a-f]+")
_BRACKET = re.compile(r"\[([^\]]+)\]")
_BASE_DISP = re.compile(r"^([a-z0-9]+)(?: [+-] [a-z0-9]+\*[0-9]+)?([+-]) (0x[0-9a-f]+)$")


def _functions(path):
    pe = pefile.PE(path, fast_load=True)
    pe.parse_data_directories(
        directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]])
    ranges = []
    for entry in getattr(pe, "DIRECTORY_ENTRY_EXCEPTION", []):
        begin = entry.struct.BeginAddress
        end = entry.struct.EndAddress
        if end > begin:
            ranges.append((IMAGE_BASE + begin, IMAGE_BASE + end))
    ranges.sort()
    return pe, ranges


def _instructions(pe, start, end):
    return _MD.disasm(pe.get_data(start - IMAGE_BASE, end - start), start)


def _shape(op_str):
    return _HEX.sub("0x#", op_str)


def _signature(pe, start, end):
    digest = hashlib.blake2b(digest_size=16)
    count = 0
    for insn in _instructions(pe, start, end):
        digest.update(f"{insn.mnemonic} {_shape(insn.op_str)}\n".encode())
        count += 1
    return digest.hexdigest(), count


def _displacements(op_str):
    """``[(base register, signed displacement)]`` of one instruction."""
    found = []
    for bracket in _BRACKET.findall(op_str):
        for part in bracket.split(" + "):
            m = _BASE_DISP.match(part) or _BASE_DISP.match(part)
            if m:
                base, sign, disp = m.groups()
                if base == "rip":
                    continue
                value = int(disp, 16)
                found.append((base, -value if sign == "-" else value))
    # a bracket like "rax + 0x10" is one part; handle the simple form too
    for bracket in _BRACKET.findall(op_str):
        m = re.match(r"^([a-z0-9]+) \+ (0x[0-9a-f]+)$", bracket)
        if m and m.group(1) != "rip" and (m.group(1), int(m.group(2), 16)) not in found:
            found.append((m.group(1), int(m.group(2), 16)))
        m = re.match(r"^([a-z0-9]+) - (0x[0-9a-f]+)$", bracket)
        if m and m.group(1) != "rip" and (m.group(1), -int(m.group(2), 16)) not in found:
            found.append((m.group(1), -int(m.group(2), 16)))
    return found


def build_map(old_path, new_path, min_instructions=5, max_evidence=4,
              min_unchanged_support=3):
    old_pe, old_ranges = _functions(old_path)
    new_pe, new_ranges = _functions(new_path)
    old_sigs = collections.defaultdict(list)
    for start, end in old_ranges:
        sig, count = _signature(old_pe, start, end)
        if count >= min_instructions:
            old_sigs[sig].append((start, end, count))
    new_sigs = collections.defaultdict(list)
    for start, end in new_ranges:
        sig, count = _signature(new_pe, start, end)
        if count >= min_instructions:
            new_sigs[sig].append((start, end, count))

    pairs = []
    for sig, olds in old_sigs.items():
        news = new_sigs.get(sig)
        if news and len(olds) == 1 and len(news) == 1:
            pairs.append((olds[0], news[0]))

    moves = collections.defaultdict(collections.Counter)
    unchanged = collections.Counter()
    evidence = collections.defaultdict(dict)
    compared = 0
    for (old_start, old_end, count), (new_start, new_end, _new_count) in pairs:
        old_ins = list(_instructions(old_pe, old_start, old_end))
        new_ins = list(_instructions(new_pe, new_start, new_end))
        if len(old_ins) != len(new_ins):
            continue
        for x, y in zip(old_ins, new_ins):
            compared += 1
            if x.mnemonic != y.mnemonic:
                continue
            dx = _displacements(x.op_str)
            dy = _displacements(y.op_str)
            if len(dx) != len(dy):
                continue
            for (rx, vx), (ry, vy) in zip(dx, dy):
                if rx != ry:
                    continue
                if vx == vy:
                    unchanged[vx] += 1
                else:
                    moves[vx][vy] += 1
                    slot = evidence[vx].setdefault(
                        vy, {"support": 0, "examples": []})
                    slot["support"] += 1
                    if len(slot["examples"]) < max_evidence:
                        slot["examples"].append({
                            "function": [f"0x{old_start:x}", f"0x{new_start:x}"],
                            "old_at": f"0x{x.address:x}",
                            "new_at": f"0x{y.address:x}",
                            "old": f"{x.mnemonic} {x.op_str}",
                            "new": f"{y.mnemonic} {y.op_str}",
                        })
    result = {
        "old": str(old_path),
        "new": str(new_path),
        "coverage": {
            # The registry id of each exe (``None`` when the SHA-256 is not
            # registered), so the report never names the wrong builds.
            "old_build": build_label(old_path),
            "new_build": build_label(new_path),
            "old_functions": len(old_ranges),
            "new_functions": len(new_ranges),
            "matched_pairs": len(pairs),
            "instructions_compared": compared,
            "distinct_old_displacements": len(set(moves) | set(unchanged)),
        },
        "moves": {f"0x{old:x}": {f"0x{new:x}": support
                                for new, support in sorted(counter.items())}
                  for old, counter in sorted(moves.items())},
        # A displacement seen once carries little evidence; keep the ones with
        # support so the map stays reviewable (moves are all kept).
        "unchanged": {f"0x{disp:x}": support
                      for disp, support in sorted(unchanged.items())
                      if support >= min_unchanged_support},
        "evidence": {f"0x{old:x}": {f"0x{new:x}": slot
                                    for new, slot in sorted(rows.items())}
                     for old, rows in sorted(evidence.items())},
    }
    return result


def build_label(path):
    """The registry id of this exe (``mods.clientside/src/builds.py``), else None.

    The report headings name the two builds through this, so a run against a
    new pair of exes is never published under the 2103/2301 titles.
    """
    try:
        from mods.clientside.src import builds
        with open(path, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        return builds.by_sha256(digest).id
    except Exception:  # not registered, or the repo is not importable
        return None


def verdict(result, value):
    """What the map says about one old-build displacement.

    Both halves are reported: a small displacement can stay put in one struct
    and move in another, so "unchanged" and "moved" together mean ambiguous -
    the constant then has to be checked at its own instruction.
    """
    key = f"0x{value:x}"
    parts = []
    if key in result["unchanged"]:
        parts.append(f"unchanged ({result['unchanged'][key]} sites)")
    moved = result["moves"].get(key)
    if moved:
        parts.append("moved: " + ", ".join(f"{new} ({n})"
                                           for new, n in moved.items()))
    return "; ".join(parts) or "not covered"


def render_markdown(result):
    coverage = result["coverage"]
    # Falls back to the historical titles when a JSON predates the labels.
    old_build = coverage.get("old_build") or "2103"
    new_build = coverage.get("new_build") or "2301"
    lines = [
        f"# {new_build} displacement migration map ({old_build} -> {new_build})",
        "",
        f"Generated by `python -m _re.offset_drift` from the {old_build} and "
        f"{new_build} exes",
        "(pefile + capstone, per-function disassembly, never a whole-section sweep).",
        "",
        "Method: `.pdata` function ranges -> a shape signature (mnemonics + operand",
        "strings with every hex literal replaced) -> unique signature pairs ->",
        "instruction-by-instruction alignment -> `[reg + disp]` migration counts.",
        "",
        "## Coverage",
        "",
        f"- functions: {coverage['old_functions']} ({old_build}) / "
        f"{coverage['new_functions']} ({new_build})",
        f"- unique-signature matched pairs: **{coverage['matched_pairs']}**",
        f"- instructions compared: **{coverage['instructions_compared']}**",
        f"- distinct old displacements seen: {coverage['distinct_old_displacements']}",
        "",
        "A pair is only used when its signature is unique in both images, so the",
        "map is high-confidence but not exhaustive: an offset that no matched",
        "function touches is `not covered` and must be found another way.",
        "",
        "## Moves",
        "",
        f"| {old_build} disp | {new_build} disp | sites | example |",
        "|---:|---:|---:|---|",
    ]
    for old, rows in sorted(result["moves"].items(), key=lambda kv: -sum(kv[1].values())):
        for new, support in sorted(rows.items(), key=lambda kv: -kv[1]):
            slot = result["evidence"][old][new]
            example = slot["examples"][0]
            lines.append(
                f"| {old} | {new} | {support} | `{example['old']}` at "
                f"{example['old_at']} -> `{example['new']}` at {example['new_at']} "
                f"(fn {example['function'][0]} / {example['function'][1]}) |")
    lines += [
        "",
        "## Unchanged",
        "",
        "| disp | sites |",
        "|---:|---:|",
    ]
    for disp, support in sorted(result["unchanged"].items(),
                                key=lambda kv: -kv[1]):
        lines.append(f"| {disp} | {support} |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("old", nargs="?", default=None,
                        help="the pinned (old build) Pebble.exe; omit with --from-json")
    parser.add_argument("new", nargs="?", default=None,
                        help="the target (new build) Pebble.exe; omit with --from-json")
    parser.add_argument("--json", help="write the machine-readable map here")
    parser.add_argument("--md", help="write the markdown report here")
    parser.add_argument("--min-instructions", type=int, default=5)
    parser.add_argument("--lookup", action="append", default=[],
                        help="report the verdict for one displacement (0x...)")
    parser.add_argument("--from-json", default=None,
                        help="re-render --md / run --lookup from a map already built "
                             "(no disassembly); the old/new arguments become optional")
    args = parser.parse_args(argv)
    if args.from_json:
        with open(args.from_json, "r", encoding="utf-8") as handle:
            result = json.load(handle)
    else:
        if not args.old or not args.new:
            parser.error("old and new exe are required unless --from-json is given")
        result = build_map(args.old, args.new, args.min_instructions)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(result, handle, indent=1, sort_keys=True)
            handle.write("\n")
    if args.md:
        with open(args.md, "w", encoding="utf-8") as handle:
            handle.write(render_markdown(result))
    coverage = result["coverage"]
    print(f"matched pairs {coverage['matched_pairs']} ; instructions "
          f"{coverage['instructions_compared']} ; displacements "
          f"{coverage['distinct_old_displacements']}")
    for value in args.lookup:
        print(f"{value}: {verdict(result, int(value, 0))}")


if __name__ == "__main__":
    main()

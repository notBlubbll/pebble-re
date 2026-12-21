"""Cross references in a PE without a whole-section disassembly.

    python -m _re.xrefs_rip <exe> <va> [<va> ...] [--json] [--limit N]

For every target VA this prints, sorted by kind and address:

* ``call`` / ``jmp`` - direct ``call``/``jmp``/``jcc`` instructions whose rel32 resolves to
  the target (the static callers of a function), with the ``.pdata`` function they sit in;
* ``rip`` - instructions with a RIP-relative operand that resolves to the target
  (``lea rcx, [rip + 0x..]``, ``mov rax, [rip + 0x..]``, ...);
* ``ptr64`` / ``rva32`` - 8-byte absolute pointers to the target and 4-byte image-relative
  references (target - ImageBase) in non-executable sections.

Each candidate is decoded from the start of its ``.pdata`` function, so instruction
boundaries are exact, and kept only when the decoded instruction really refers to the
target. Only the 4-byte displacement fields are scanned (numpy when available, else a
plain int32 array): about 3 s and 600 MB of peak commit for the 52 MB Pebble.exe. Do NOT
replace this with a capstone ``Cs.disasm`` sweep over the whole ``.text``: with
``detail = True`` the generator keeps every instruction object alive (observed 18.9 GB
private for one such scan on 2026-12-21, twice in one morning).
"""
from __future__ import annotations

import argparse
import array
import bisect
import json
import struct
import sys

try:
    import numpy
except ImportError:  # pragma: no cover - optional speed-up
    numpy = None

try:
    import capstone
    import capstone.x86
except ImportError:  # pragma: no cover - decoding is optional for the raw scan
    capstone = None

try:
    import pefile
except ImportError:  # pragma: no cover - only needed by scan()
    pefile = None

EXECUTABLE = 0x20000000
#: bytes that may follow a RIP-relative displacement before the end of the instruction
TRAILING = (0, 1, 4)
MAX_FUNCTION = 0x10000
KIND_ORDER = ("call", "jmp", "rip", "ptr64", "rva32")


def riprel_hits(raw, va, wanted):
    """Return sorted ``[(offset, target)]`` for int32 fields of ``raw`` resolving to a wanted VA.

    A little-endian int32 at byte offset ``i`` of a section mapped at ``va`` is a candidate
    when ``va + i + 4 + trailing + value`` equals a target for a ``trailing`` in
    ``TRAILING``: a RIP-relative displacement (RIP is the end of the instruction, so an
    immediate of 0, 1 or 4 bytes may follow) or a ``call``/``jmp`` rel32. ``wanted`` maps
    ``target - va - 4`` to ``target``.
    """
    out = []
    n = len(raw)
    if numpy is not None and wanted:
        keys = sorted(wanted)
        # one int64 buffer per alignment, updated in place: peak memory stays near the section size
        offsets = numpy.arange(0, 4 * ((n + 3) // 4), 4, dtype=numpy.int64)
        for a in range(4):
            count = (n - a) // 4
            if count <= 0:
                continue
            values = numpy.frombuffer(raw, dtype=numpy.int32, count=count, offset=a).astype(numpy.int64)
            values += offsets[:count]
            values += a
            for trailing in TRAILING:
                hit = numpy.zeros(count, dtype=bool)
                for key in keys:
                    hit |= values == key - trailing
                for k in numpy.nonzero(hit)[0]:
                    out.append((a + 4 * int(k), wanted[int(values[k]) + trailing]))
        out.sort()
        return out
    for a in range(4):
        count = (n - a) // 4
        if count <= 0:
            continue
        values = array.array("i")
        values.frombytes(raw[a:a + 4 * count])
        for k, value in enumerate(values):
            v = value + a + 4 * k
            for trailing in TRAILING:
                target = wanted.get(v + trailing)
                if target is not None:
                    out.append((a + 4 * k, target))
    out.sort()
    return out


def load_functions(data, sections):
    """Sorted ``[(begin_rva, end_rva)]`` from the ``.pdata`` run-time function table."""
    funcs = []
    for name, _va, ptr, size, _code in sections:
        if name != ".pdata":
            continue
        for k in range(size // 12):
            begin, end, _unwind = struct.unpack_from("<III", data, ptr + 12 * k)
            if begin < end:
                funcs.append((begin, end))
        break
    funcs.sort()
    return funcs


def reference_kind(ins, target):
    """``"call"``, ``"jmp"``, ``"rip"`` or ``None``: how the detailed ``ins`` refers to ``target``."""
    if ins is None or capstone is None:
        return None
    x86 = capstone.x86
    is_call = ins.group(capstone.CS_GRP_CALL)
    is_jump = ins.group(capstone.CS_GRP_JUMP)
    for op in ins.operands:
        if op.type == x86.X86_OP_MEM:
            if (op.mem.base == x86.X86_REG_RIP and op.mem.index == 0
                    and ins.address + ins.size + op.mem.disp == target):
                return "rip"
        elif op.type == x86.X86_OP_IMM and op.imm == target and (is_call or is_jump):
            return "call" if is_call else "jmp"
    return None


def enclosing_instruction(raw, sec_va, off, funcs, begins, image_base, target=None):
    """Return the detailed capstone instruction whose 4-byte field at ``off`` refers to ``target``.

    ``raw`` is the section mapped at ``sec_va``; ``funcs``/``begins`` come from
    ``load_functions``. Decoding starts at the ``.pdata`` function containing the offset
    (exact boundaries); when that does not yield a reference, the up to 11 bytes before
    the offset are tried as instruction starts, longest first. With ``target`` given only an
    instruction that really refers to it is returned; raw coincidences give ``None``.
    """
    if capstone is None:
        return None
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    detailed = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    detailed.detail = True
    sec_rva = sec_va - image_base
    rva = sec_rva + off
    field_va = sec_va + off

    def reference_from(start):
        chunk = bytes(raw[start:min(len(raw), start + MAX_FUNCTION)])
        for ins in md.disasm(chunk, sec_va + start):
            if ins.address > field_va:
                return None
            if ins.address + ins.size < field_va + 4:
                continue
            found = next(detailed.disasm(bytes(raw[ins.address - sec_va:ins.address + ins.size - sec_va]),
                                         ins.address, count=1), None)
            if found is None:
                return None
            return found if target is None or reference_kind(found, target) is not None else None
        return None

    i = bisect.bisect_right(begins, rva) - 1
    if i >= 0 and funcs[i][0] <= rva < funcs[i][1]:
        found = reference_from(funcs[i][0] - sec_rva)
        if found is not None:
            return found
    for start in range(max(0, off - 11), off + 1):
        found = reference_from(start)
        if found is not None:
            return found
    return None


def _section_of(sections, file_off):
    for sec in sections:
        if sec[2] <= file_off < sec[2] + sec[3]:
            return sec
    return None


def scan(exe, targets):
    """Return ``{target: [{"kind", "va", "section", "insn", "func"}, ...]}`` for one PE."""
    if pefile is None:
        raise SystemExit("pefile is required: pip install pefile")
    with open(exe, "rb") as handle:
        data = handle.read()
    pe = pefile.PE(exe, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    view = memoryview(data)
    sections = [(s.Name.rstrip(b"\0").decode("latin-1"), base + s.VirtualAddress,
                 s.PointerToRawData, s.SizeOfRawData, bool(s.Characteristics & EXECUTABLE))
                for s in pe.sections]
    funcs = load_functions(data, sections)
    begins = [begin for begin, _end in funcs]
    results = {target: [] for target in targets}
    for name, va, ptr, size, is_code in sections:
        if not is_code or not size:
            continue
        raw = view[ptr:ptr + size]
        wanted = {target - va - 4: target for target in targets}
        for off, target in riprel_hits(raw, va, wanted):
            if off < 4:
                continue
            ins = enclosing_instruction(raw, va, off, funcs, begins, base, target)
            if ins is None:
                continue
            rva = ins.address - base
            i = bisect.bisect_right(begins, rva) - 1
            func = base + funcs[i][0] if i >= 0 and funcs[i][0] <= rva < funcs[i][1] else None
            results[target].append({"kind": reference_kind(ins, target), "va": ins.address,
                                    "section": name, "insn": "%s %s" % (ins.mnemonic, ins.op_str),
                                    "func": func})
    for target in targets:
        patterns = [("ptr64", struct.pack("<Q", target))]
        rva = target - base
        if 0 <= rva < 1 << 32:
            patterns.append(("rva32", struct.pack("<I", rva)))
        for kind, pattern in patterns:
            start = 0
            while True:
                i = data.find(pattern, start)
                if i < 0:
                    break
                start = i + 1
                sec = _section_of(sections, i)
                if sec is None or sec[4]:
                    continue
                results[target].append({"kind": kind, "va": sec[1] + (i - sec[2]),
                                        "section": sec[0], "insn": "", "func": None})
    for rows in results.values():
        rows.sort(key=lambda row: (KIND_ORDER.index(row["kind"]), row["va"]))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description="Bounded cross references in a PE (no section-wide disassembly).")
    ap.add_argument("exe", help="PE file (preferred-base VAs as in the decompilers)")
    ap.add_argument("va", nargs="+", type=lambda text: int(text, 0), help="target VA(s)")
    ap.add_argument("--json", action="store_true", help="print the full result as JSON")
    ap.add_argument("--limit", type=int, default=200, help="lines per target before truncating (default 200)")
    args = ap.parse_args(argv)
    results = scan(args.exe, args.va)
    if args.json:
        print(json.dumps({"%#x" % target: rows for target, rows in results.items()}, indent=1))
        return 0
    for target in args.va:
        rows = results[target]
        print("== %#x  (%d reference%s)" % (target, len(rows), "" if len(rows) == 1 else "s"))
        for row in rows[:max(0, args.limit)]:
            if row["insn"]:
                where_in = "in %#x" % row["func"] if row["func"] else "(no .pdata function)"
                print("  %-4s %#x  %-48s %s" % (row["kind"], row["va"], row["insn"], where_in))
            else:
                print("  %-4s %#x  (%s)" % (row["kind"], row["va"], row["section"]))
        if len(rows) > args.limit:
            print("  ... %d more (raise --limit or use --json)" % (len(rows) - args.limit))
        if not rows:
            print("  (no references)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

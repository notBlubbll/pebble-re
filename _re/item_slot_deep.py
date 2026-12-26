"""Read-only 1207 equipment-string xref scanner; no live client is used.

The xrefs are candidates from a byte-pattern scan and must be confirmed by
disassembly. Runtime-function ranges come from the PE exception directory.
"""
import bisect
import os
import re
import struct
import sys

import item_catalog


NEEDLES = (
    b"Armor, head",
    b"Only arrows go in a quiver",
    b"This trim needs a different equipment slot",
    b"ghost_helmet",
    b"Backpack or quiver",
)


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: python _re/item_slot_deep.py <2026121207 exe> [xref addresses...]")
    with open(sys.argv[1], "rb") as f:
        data = f.read()
    if not item_catalog.check_build(data):
        raise SystemExit("wrong client hash")
    base, sections = item_catalog.pe_sections(data)
    text = item_catalog.section(sections, ".text")
    pdata = item_catalog.section(sections, ".pdata")
    refs = {}
    for needle in NEEDLES:
        off = data.find(needle)
        matches = [base + va + off - raw for _, va, _, raw, size in sections
                   if raw <= off < raw + size]
        if len(matches) != 1:
            raise ValueError("string not found uniquely in a PE section: " + repr(needle))
        refs[matches[0]] = needle.decode("ascii")

    records = []
    for p in range(pdata[3], pdata[3] + pdata[4] - 11, 12):
        start, end, _unwind = struct.unpack_from("<III", data, p)
        if start and end > start:
            records.append((base + start, base + end))
    records.sort()
    starts = [start for start, _end in records]
    textdata = data[text[3]:text[3] + text[4]]
    if len(sys.argv) > 2:
        if item_catalog.capstone is None:
            raise SystemExit("capstone is required for disassembly")
        md = item_catalog.capstone.Cs(item_catalog.capstone.CS_ARCH_X86, item_catalog.capstone.CS_MODE_64)
        md.skipdata = True
        for arg in sys.argv[2:]:
            target = int(arg, 0)
            index = bisect.bisect_right(starts, target) - 1
            if index < 0 or target >= records[index][1]:
                print("no function for %#x" % target)
                continue
            start, end = records[index]
            off = item_catalog.va_to_off(base, sections, start)
            ins = md.disasm(data[off:off + end - start], start)
            print("xref %#x in %#x..%#x" % (target, start, end))
            for x in ins:
                if target - 100 <= x.address <= target + 100:
                    print("  %#x  %-8s %s" % (x.address, x.mnemonic, x.op_str))
        return
    # Candidate LEAs with a RIP-relative ModRM (REX + 8D + mod=00, rm=101).
    hits = {address: [] for address in refs}
    for m in re.finditer(rb"[\x40-\x4f]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]", textdata):
        i = m.start()
        if i + 7 > len(textdata):
            continue
        va = base + text[1] + i
        target = va + 7 + struct.unpack_from("<i", textdata, i + 3)[0]
        nearby = [address for address in refs if abs(target - address) <= 96]
        if not nearby:
            continue
        index = bisect.bisect_right(starts, va) - 1
        function = records[index] if index >= 0 and va < records[index][1] else None
        for address in nearby:
            hits[address].append((va, function, target - address))
    for target, needle in refs.items():
        print("%s @ %#x" % (needle, target))
        for address, function, delta in hits[target]:
            print("  candidate xref %#x target%+d function %s"
                  % (address, delta, function and tuple(map(hex, function))))


if __name__ == "__main__":
    main()

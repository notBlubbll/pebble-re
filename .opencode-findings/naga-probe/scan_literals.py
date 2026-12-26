"""Inspect candidate embedded WGSL pointer/length pairs; do not print source."""

import argparse
import hashlib
import re
import struct

import pefile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("exe")
    args = parser.parse_args()
    with open(args.exe, "rb") as f:
        data = f.read()
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    print("sha256", hashlib.sha256(data).hexdigest())
    sections = [s for s in pe.sections if s.SizeOfRawData]
    text_sections = [s for s in sections if s.Characteristics & 0x20000000]
    source_sections = [s for s in sections if not s.Characteristics & 0x20000000]
    anchors = list(re.finditer(rb"@(vertex|fragment|compute)\b", data))
    print("textual anchors", len(anchors))
    results = []
    for section in source_sections:
        raw = section.PointerToRawData
        end = min(raw + section.SizeOfRawData, len(data))
        for offset in range(raw, end - 15, 8):
            ptr, length = struct.unpack_from("<QQ", data, offset)
            if not 256 <= length <= 1_000_000 or ptr < base:
                continue
            rva = ptr - base
            source = next((s for s in source_sections if s.VirtualAddress <= rva
                           and rva + length <= s.VirtualAddress + s.SizeOfRawData), None)
            if source is None:
                continue
            first = source.PointerToRawData + rva - source.VirtualAddress
            last = first + length
            contained = [m for m in anchors if first <= m.start() < last]
            if not contained:
                continue
            blob = data[first:last]
            bad = sum(c < 32 and c not in (9, 10, 13) or c == 127 for c in blob)
            results.append((offset, ptr, length, first, bad,
                            [(m.group(1).decode(), hex(m.start())) for m in contained]))
    for offset, ptr, length, first, bad, contained in results:
        print(f"pair_off={offset:#x} ptr_va={ptr:#x} length={length} "
              f"source_off={first:#x} bad_control_bytes={bad} anchors={contained}")
    print("candidates", len(results), "executable_sections", len(text_sections))


if __name__ == "__main__":
    main()

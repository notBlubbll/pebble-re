"""Scan .text for RIP-relative references to a target VA (LEA/MOV/CMP etc.)."""
import struct
import sys
sys.path.insert(0, r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re")
from peoff import PE

pe = PE(r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe")
text = next(s for s in pe.sections if s[0] == ".text")
name, tva, tvs, trp, trs = text

# opcode prefixes that can carry a RIP-relative operand: 48/4C/49/44/... REX + opcode
# we look for any ModRM with mod=00, rm=101 after a REX prefix
cands = []


def scan(target_va):
    hits = []
    d = pe.data
    for p in range(trp, trp + trs - 8):
        b0 = d[p]
        if b0 not in (0x48, 0x4C, 0x49, 0x44, 0x40, 0x4D):
            continue
        b1 = d[p + 1]
        if b1 not in (0x8D, 0x8B, 0x89, 0x8A, 0x39, 0x3B, 0xC7):
            continue
        modrm = d[p + 2]
        if modrm & 0xC7 != 0x05:
            continue
        disp = struct.unpack_from("<i", d, p + 3)[0]
        end_rva = (p + 7 - trp) + tva
        if end_rva + disp == target_va - pe.image_base:
            hits.append((p + 3, hex(p), hex(pe.off2va(p))))
    return hits


if __name__ == "__main__":
    for a in sys.argv[1:]:
        target = int(a, 0)
        hs = scan(target)
        print(hex(target), "hits:", len(hs))
        for h in hs:
            print("   disp@", hex(h[0]), "insn@file", h[1], "va", h[2])

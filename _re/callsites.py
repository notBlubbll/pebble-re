"""Find call sites (E8 rel32) of a target VA in .text by raw byte scan."""
import struct
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re")
from peoff import PE
import capstone

pe = PE(r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe")
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
text = next(s for s in pe.sections if s[0] == ".text")
name, tva, tvs, trp, trs = text
d = pe.data

if __name__ == "__main__":
    targets = [int(a, 0) for a in sys.argv[1:]]
    for target in targets:
        hits = []
        for p in range(trp, trp + trs - 5):
            if d[p] != 0xE8:
                continue
            rel = struct.unpack_from("<i", d, p + 1)[0]
            end_rva = (p + 5 - trp) + tva
            if end_rva + rel == target - pe.image_base:
                hits.append(p)
        print(hex(target), "call sites:", [hex(pe.off2va(h)) for h in hits])

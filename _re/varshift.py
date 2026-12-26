"""Find `shl/shr reg, cl` sites (variable shifts) in .text."""
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re")
from peoff import PE

pe = PE(r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe")
text = next(s for s in pe.sections if s[0] == ".text")
name, tva, tvs, trp, trs = text
d = pe.data
hits = []
for p in range(trp, trp + trs - 3):
    # REX.W optional; D3 /4 = shl r/m32, cl ; D3 /5 = shr
    if d[p] == 0xD3:
        modrm = d[p + 1]
        if modrm & 0xC0 == 0xC0 and (modrm >> 3) & 7 in (4, 5):
            hits.append(p)
print('variable shift count:', len(hits))
for h in hits[:60]:
    print(hex(pe.off2va(h)))

"""Find binary occurrences of candidate Appearance byte vectors and their refs."""
import struct
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re")
from peoff import PE

pe = PE(r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe")
cands = {
    "settings_now": bytes([1, 2, 2, 3, 4, 3, 4, 2, 4, 0, 4, 0, 0]),
    "zeros13": bytes(13),
    "ones13": bytes([1] * 13),
    "zeros12": bytes(12),
    "ones12": bytes([1] * 12),
}
for name, pat in cands.items():
    hits = []
    off = 0
    while True:
        i = pe.data.find(pat, off)
        if i < 0:
            break
        hits.append(i)
        off = i + 1
        if len(hits) > 20:
            break
    print(name, pat.hex(), "hits:", [hex(h) for h in hits[:20]])
    for h in hits[:20]:
        va = pe.off2va(h)
        print("   file", hex(h), "va", hex(va) if va else None)

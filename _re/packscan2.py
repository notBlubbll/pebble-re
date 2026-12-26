"""Find functions that read many consecutive byte fields (Appearance is 13 bytes)."""
import re
import struct
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re")
from peoff import PE
import capstone

pe = PE(r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe")
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
pdata = {s[0]: s for s in pe.sections}[".pdata"]

entries = []
for i in range(0, pdata[4], 12):
    start, end, unwind = struct.unpack_from("<III", pe.data, pdata[3] + i)
    if start:
        entries.append((start, end))

pat = re.compile(r"byte ptr \[(\w+)(?: \+ (0x[0-9a-f]+))?\]")
hits = []
for start, end in entries:
    if end <= start or end - start > 0x2000:
        continue
    off = pe.va2off(start + pe.image_base)
    if off is None:
        continue
    code = pe.data[off:off + (end - start)]
    loads = set()
    shifts = 0
    try:
        for i in md.disasm(code, start + pe.image_base):
            if i.mnemonic == "movzx":
                m = pat.search(i.op_str)
                if m and "byte" in i.op_str:
                    o = int(m.group(2), 16) if m.group(2) else 0
                    if o <= 0x40:
                        loads.add((m.group(1), o))
            elif i.mnemonic in ("shl", "shr"):
                shifts += 1
    except capstone.CsError:
        continue
    offsets = {o for _, o in loads}
    if len(offsets) >= 9:
        hits.append((len(offsets), hex(start + pe.image_base), end - start, shifts, sorted(offsets)))

hits.sort(reverse=True)
for h in hits[:40]:
    print(h)

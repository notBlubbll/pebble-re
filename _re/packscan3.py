"""Find functions with many small-mask ANDs and small shifts (bitfield pack/unpack)."""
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

res = []
for start, end in entries:
    if end <= start or end - start > 0x1800:
        continue
    off = pe.va2off(start + pe.image_base)
    if off is None:
        continue
    code = pe.data[off:off + (end - start)]
    ands = []
    shifts = []
    try:
        for i in md.disasm(code, start + pe.image_base):
            m = i.mnemonic
            if m == "and" and i.op_str.startswith("e") and ", 0x" in i.op_str:
                try:
                    ands.append(int(i.op_str.split(", ")[1], 0))
                except Exception:
                    pass
            elif m in ("shl", "shr") and i.op_str.startswith("e") and ", 0x" in i.op_str:
                try:
                    shifts.append(int(i.op_str.split(", ")[1], 0))
                except Exception:
                    pass
    except capstone.CsError:
        continue
    small_and = [a for a in ands if a in (1, 3, 7, 0xf, 0x1f)]
    small_sh = [s for s in shifts if s <= 24]
    if len(small_and) >= 6 and len(small_sh) >= 6:
        res.append((len(small_and) + len(small_sh), hex(start + pe.image_base), end - start,
                    small_and, small_sh))

res.sort(reverse=True)
for r in res[:25]:
    print(r)

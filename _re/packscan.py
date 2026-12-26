"""Score functions by bit-packing shape: shifts/masks + byte loads."""
import struct
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re")
from peoff import PE
import capstone

pe = PE(r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe")
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = False

secs = {s[0]: s for s in pe.sections}
pdata = secs[".pdata"]
entries = []
for i in range(0, pdata[4], 12):
    start, end, unwind = struct.unpack_from("<III", pe.data, pdata[3] + i)
    if start:
        entries.append((start, end))

print("funcs", len(entries), file=sys.stderr)

results = []
for start, end in entries:
    if end <= start or end - start > 0x3000:
        continue
    off = pe.va2off(start + pe.image_base)
    if off is None:
        continue
    code = pe.data[off:off + (end - start)]
    n_shift = n_and = n_movzx = n_or = n_mul = 0
    shifts = []
    try:
        for i in md.disasm(code, start + pe.image_base):
            m = i.mnemonic
            if m in ("shl", "shr", "sar") and "0x" in i.op_str:
                n_shift += 1
                try:
                    shifts.append(int(i.op_str.split(", ")[1], 0))
                except Exception:
                    pass
            elif m == "and" and "0x" in i.op_str:
                n_and += 1
            elif m == "movzx" and "byte ptr" in i.op_str:
                n_movzx += 1
            elif m == "or":
                n_or += 1
            elif m == "imul" or m == "mul":
                n_mul += 1
    except capstone.CsError:
        continue
    score = n_shift * 2 + n_and + n_movzx + n_or + n_mul * 2
    if n_shift >= 6 and n_movzx >= 4:
        results.append((score, hex(start + pe.image_base), n_shift, shifts, n_and, n_movzx, n_or, n_mul))

results.sort(reverse=True)
for r in results[:40]:
    print(r)

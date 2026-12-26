import struct
d = open(r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe', 'rb').read()
BASE = 0x140000000
RDATA_RVA, RDATA_SIZE, RDATA_RAW = 0x1eff000, 0x5a3390, 0x1efd600
rlo, rhi = BASE + RDATA_RVA, BASE + RDATA_RVA + RDATA_SIZE

def off(va): return va - BASE - 0x1a00

def entry_ok(va):
    o = off(va)
    if o < 0 or o + 16 > len(d): return False
    p, ln = struct.unpack_from('<QI', d, o)
    return rlo <= p < rhi and 1 <= ln <= 64

anchor = 0x142157c88
if not entry_ok(anchor):
    print("anchor not ok")
    raise SystemExit
lo = anchor
while entry_ok(lo - 16):
    lo -= 16
hi = anchor
while entry_ok(hi + 16):
    hi += 16
print("table range", hex(lo), hex(hi + 16), "entries", (hi + 16 - lo)//16)
# show first/last entries' strings
for va in (lo, lo + 16, hi):
    o = off(va)
    p, ln = struct.unpack_from('<QI', d, o)
    print(hex(va), hex(p), ln, d[off(p):off(p) + ln])

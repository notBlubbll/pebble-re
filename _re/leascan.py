import struct, sys

PATH = r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe'
d = open(PATH, 'rb').read()
TEXT_RVA, TEXT_SIZE, TEXT_RAW = 0x1000, 0x1e65cf0, 0x400
BASE = 0x140000000

targets = [int(x, 16) for x in sys.argv[1:]]
tset = set(targets)
modrm = {0x05, 0x0d, 0x15, 0x1d, 0x25, 0x2d, 0x35, 0x3d}
end = TEXT_RAW + TEXT_SIZE
hits = {t: [] for t in targets}
i = TEXT_RAW
while i < end - 7:
    b0 = d[i]
    if 0x48 <= b0 <= 0x4f and d[i + 1] == 0x8d and d[i + 2] in modrm:
        disp = struct.unpack_from('<i', d, i + 3)[0]
        start_va = BASE + TEXT_RVA + (i - TEXT_RAW)
        tgt = start_va + 7 + disp
        if tgt in tset:
            hits[tgt].append(start_va)
        i += 7
        continue
    i += 1

for t in targets:
    print(hex(t), [hex(h) for h in hits[t]])

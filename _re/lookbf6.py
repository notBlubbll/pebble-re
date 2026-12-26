import re, glob, os, itertools
base = r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures'
vals = set()
for fn in glob.glob(os.path.join(base, '*.log')):
    for line in open(fn, encoding='utf-8', errors='replace'):
        for m in re.finditer(r'"look":(\d+)', line):
            vals.add(int(m.group(1)))
vals = sorted(vals)
print("samples", len(vals))

# bit frequency
freq = [0]*32
for v in vals:
    for i in range(32):
        if v >> i & 1:
            freq[i] += 1
print("bit1-freq (bit0..31):")
print(" ".join("%2d" % f for f in freq))

# fields with plausible maxima (LSB-first offsets 0..31)
names = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
mx    = [3, 3, 3, 6, 5, 6, 9, 5, 4, 3, 3, 1, 3]

def maxat(off, w):
    m = 0
    for v in vals:
        x = (v >> off) & ((1 << w) - 1)
        if x > m: m = x
    return m

sols = []
def dfs(i, off, usedmax, acc):
    if i == len(names):
        sols.append((off, tuple(acc)))
        return
    if off >= 32: return
    for w in range(1, 6):
        if off + w > 32: break
        m = maxat(off, w)
        if m > mx[i]: continue
        acc.append((names[i], off, w, m))
        dfs(i+1, off+w, usedmax, acc)
        acc.pop()

dfs(0, 0, [], [])
print("sols", len(sols))
for off, s in sols[:40]:
    print("end=%d" % off, " ".join("%s@%d/%d(max%d)" % x for x in s))

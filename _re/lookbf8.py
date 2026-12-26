import re, glob, os
base = r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures'
vals = set()
for fn in glob.glob(os.path.join(base, '*.log')):
    for line in open(fn, encoding='utf-8', errors='replace'):
        for m in re.finditer(r'"look":(\d+)', line):
            vals.add(int(m.group(1)))
vals = sorted(vals)
names = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
mx    = [3, 3, 3, 6, 5, 6, 9, 5, 4, 3, 3, 1, 3]
MAXW = 5
cache = {}
def maxat(off, w):
    k = (off, w)
    if k in cache: return cache[k]
    m = 0; mask = (1 << w) - 1
    for v in vals:
        x = (v >> off) & mask
        if x > m: m = x
    cache[k] = m
    return m

sols = []
def dfs(i, off, acc):
    if i == len(names):
        if off == 32: sols.append(tuple(acc))
        return
    for w in range(1, MAXW + 1):
        if off + w > 32: break
        if maxat(off, w) > mx[i]: continue
        acc.append((names[i], off, w))
        dfs(i+1, off+w, acc)
        acc.pop()

dfs(0, 0, [])
print("sols", len(sols))
for s in sols[:60]:
    print(" ".join("%s@%d/%d" % x for x in s))

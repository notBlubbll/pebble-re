import re, glob, os
base = r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures'
vals = set()
for fn in glob.glob(os.path.join(base, '*.log')):
    for line in open(fn, encoding='utf-8', errors='replace'):
        for m in re.finditer(r'"look":(\d+)', line):
            vals.add(int(m.group(1)))
vals = sorted(vals)
names = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
mx    = dict(zip(names, [3, 3, 3, 6, 5, 6, 9, 5, 4, 3, 3, 1, 3]))
w     = dict(zip(names, [2, 2, 2, 3, 3, 3, 4, 3, 3, 2, 2, 1, 2]))
cache = {}
def maxat(off, ww):
    k = (off, ww)
    if k in cache: return cache[k]
    m = 0; mask = (1 << ww) - 1
    for v in vals:
        x = (v >> off) & mask
        if x > m: m = x
    cache[k] = m
    return m

sols = []
def dfs(off, used, acc):
    if len(acc) == len(names):
        if off == 32: sols.append(tuple(acc))
        return
    for n in names:
        if n in used: continue
        ww = w[n]
        if off + ww > 32: continue
        if maxat(off, ww) > mx[n]: continue
        acc.append((n, off, ww))
        dfs(off+ww, used | {n}, acc)
        acc.pop()

dfs(0, set(), [])
print("sols", len(sols))
for s in sols[:80]:
    print(" ".join("%s@%d/%d" % x for x in s))

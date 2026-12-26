import re, glob, os
base = r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures'
vals = set()
for fn in glob.glob(os.path.join(base, '*.log')):
    for line in open(fn, encoding='utf-8', errors='replace'):
        for m in re.finditer(r'"look":(\d+)', line):
            vals.add(int(m.group(1)))
vals = sorted(vals)

names = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
width = dict(zip(names, [2,2,2,3,3,3,4,3,3,2,2,1,2]))

def maxat(off, w):
    m = 0
    mask = (1 << w) - 1
    for v in vals:
        x = (v >> off) & mask
        if x > m:
            m = x
    return m

sols = []
def dfs(off, used, acc):
    if len(acc) == len(names):
        if off == 32:
            sols.append(tuple(acc))
        return
    for n in names:
        if n in used: continue
        w = width[n]
        if off + w > 32: continue
        if maxat(off, w) > (1 << w) - 1:
            continue
        acc.append((n, off, w))
        dfs(off + w, used | {n}, acc)
        acc.pop()

dfs(0, set(), [])
print("sols", len(sols))
for s in sols[:40]:
    print(" ".join("%s@%d/%d" % x for x in s))

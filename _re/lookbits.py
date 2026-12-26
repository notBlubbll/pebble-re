import re
import glob

vals = set()
for f in glob.glob('_re/captures/*.log') + glob.glob('_re/*.log'):
    t = open(f, encoding='utf-8', errors='replace').read()
    for m in re.finditer(r'"look":(\d+)', t):
        vals.add(int(m.group(1)))
vals = sorted(vals)
n = len(vals)
print('n =', n)
freq = []
for b in range(32):
    c = sum((v >> b) & 1 for v in vals)
    freq.append(c / n)
for b in range(32):
    bar = '#' * int(freq[b] * 40)
    print(f'bit {b:2d}  {freq[b]:.3f} {bar}')
# never-set bits
allor = 0
for v in vals:
    allor |= v
print('OR all:', hex(allor), 'zero bits:', [b for b in range(32) if not (allor >> b) & 1])
# smallest nonzero pair differences
diffs = set()
sv = sorted(vals)
for i in range(len(sv)):
    for j in range(i + 1, min(i + 6, len(sv))):
        d = sv[j] - sv[i]
        if 0 < d < (1 << 16):
            diffs.add(d)
print('small neighbour diffs:', sorted(diffs)[:60])

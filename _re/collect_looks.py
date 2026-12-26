import re
import glob

vals = set()
for f in glob.glob('_re/captures/*.log'):
    t = open(f, encoding='utf-8', errors='replace').read()
    for m in re.finditer(r'"look":(\d+)', t):
        vals.add(int(m.group(1)))
print(len(vals))
print(sorted(vals))

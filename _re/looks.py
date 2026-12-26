import re, glob, collections, os
vals = collections.Counter()
base = r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures'
for fn in glob.glob(os.path.join(base, '*.log')):
    for line in open(fn, encoding='utf-8', errors='replace'):
        for m in re.finditer(r'"look":(\d+)', line):
            vals[int(m.group(1))] += 1
print('distinct', len(vals), 'total', sum(vals.values()))
for v, c in vals.most_common():
    print(v, c, hex(v), format(v, '032b'))

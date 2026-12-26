import re, glob, os
base = r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures'
vals = set()
for fn in glob.glob(os.path.join(base, '*.log')):
    for line in open(fn, encoding='utf-8', errors='replace'):
        for m in re.finditer(r'"look":(\d+)', line):
            vals.add(int(m.group(1)))
sh = [0, 2, 4, 6, 9, 12, 15, 18, 21, 24, 26, 29]
w = [2, 2, 2, 3, 3, 3, 3, 3, 3, 2, 3, 3]
names = 'eye_shape ear nose eye_color hair_color skin hair_type shirt boot brows mouth beard'.split()
mx = [0] * 12
for v in vals:
    for i, (s, ww) in enumerate(zip(sh, w)):
        x = (v >> s) & ((1 << ww) - 1)
        if x > mx[i]:
            mx[i] = x
print("samples", len(vals))
for n, m in zip(names, mx):
    print(n, "max", m)

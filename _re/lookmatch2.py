"""Layout search allowing the packer to clamp out-of-range character values."""
import re
import glob

NAMES = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
MAXV = dict(eye_shape=2, ear_size=7, nose_size=7, eye_color=6, hair_color=5,
            skin_color=6, hair_type=6, shirt_color=5, boot_color=3, brows=3,
            mouth=3, left_handed=1, beard=3)
TVALS = dict(eye_shape=1, ear_size=2, nose_size=2, eye_color=3, hair_color=4,
             skin_color=3, hair_type=4, shirt_color=2, boot_color=4, brows=0,
             mouth=4, left_handed=0, beard=0)

vals = set()
for f in glob.glob('_re/captures/*.log') + glob.glob('_re/*.log'):
    t = open(f, encoding='utf-8', errors='replace').read()
    for m in re.finditer(r'"look":(\d+)', t):
        vals.add(int(m.group(1)))
vals = sorted(vals)
MAXW = 6
sols = []


def dfs(i, pos, widths, order):
    if i == len(order):
        sols.append((tuple(order), tuple(widths), pos))
        return
    name = order[i]
    mx = MAXV[name]
    for w in range(1, MAXW + 1):
        if pos + w > 32:
            continue
        mask = (1 << w) - 1
        if any(((o >> pos) & mask) > mx for o in vals):
            continue
        widths.append(w)
        dfs(i + 1, pos + w, widths, order)
        widths.pop()


orders = [list(NAMES), ['left_handed'] + [n for n in NAMES if n != 'left_handed'], list(reversed(NAMES))]
for order in orders:
    dfs(0, 0, [], order)
print('layouts:', len(sols))

for target in (243970132, 277493994, 243967645):
    hits = 0
    for order, widths, end in sols:
        pos = 0
        ok = True
        for name, w in zip(order, widths):
            v = (target >> pos) & ((1 << w) - 1)
            want = TVALS[name]
            if v != want and v != min(want, MAXV[name]):
                ok = False
                break
            pos += w
        if ok:
            hits += 1
            print('MATCH', target, order, widths, 'sum', sum(widths))
    print(target, 'layouts matching (with clamp):', hits)

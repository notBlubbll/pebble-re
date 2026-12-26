"""Search bitfield layouts where every observed look decodes within per-field ranges.

Ranges from the character-creator option labels found in the binary:
  eye_shape 3, eye_color 7, brows 4, mouth 4, hair_type 7, beard 4,
  hair_color 6, skin_color 7, shirt_color 6, boot_color 4, hand 2
  (ear_size / nose_size: no option labels recovered -> generous 8)
"""
import re
import glob

NAMES = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
MAXV = dict(eye_shape=2, ear_size=7, nose_size=7, eye_color=6, hair_color=5,
            skin_color=6, hair_type=6, shirt_color=5, boot_color=3, brows=3,
            mouth=3, left_handed=1, beard=3)
TARGET = 243970132
TVALS = dict(eye_shape=1, ear_size=2, nose_size=2, eye_color=3, hair_color=4,
             skin_color=3, hair_type=4, shirt_color=2, boot_color=4, brows=0,
             mouth=4, left_handed=0, beard=0)

vals = set()
for f in glob.glob('_re/captures/*.log') + glob.glob('_re/*.log'):
    t = open(f, encoding='utf-8', errors='replace').read()
    for m in re.finditer(r'"look":(\d+)', t):
        vals.add(int(m.group(1)))
OTHERS = sorted(vals - {TARGET})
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
        if any(((o >> pos) & mask) > mx for o in OTHERS):
            continue
        widths.append(w)
        dfs(i + 1, pos + w, widths, order)
        widths.pop()


orders = [
    list(NAMES),                                  # struct order
    ['left_handed'] + [n for n in NAMES if n != 'left_handed'],  # memory order
    list(reversed(NAMES)),
]

for order in orders:
    dfs(0, 0, [], order)

print('solutions:', len(sols))
matching = []
for order, widths, end in sols:
    pos = 0
    ok = True
    for name, w in zip(order, widths):
        v = (TARGET >> pos) & ((1 << w) - 1)
        if v != TVALS[name]:
            ok = False
            break
        pos += w
    if ok:
        matching.append((order, widths, end))
print('matching target pair:', len(matching))
for m in matching[:40]:
    print(m)

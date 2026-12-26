import sys
vals = [1, 2, 2, 3, 4, 3, 4, 2, 4, 0, 4, 0, 0]
names = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
target = 243970132
b = format(target, '032b')
widths_max = 5
sols = []

def dfs(i, pos, order, acc):
    if i == len(vals):
        if order == 'msb':
            if pos <= 32:
                sols.append((order, tuple(acc), sum(acc)))
        else:
            if pos >= -1:
                sols.append((order, tuple(acc), sum(acc)))
        return
    for w in range(1, widths_max + 1):
        if order == 'msb':
            if pos + w > 32:
                continue
            seg = b[pos:pos + w]
            d = int(seg, 2)
            if d != vals[i]:
                continue
            acc.append(w)
            dfs(i + 1, pos + w, order, acc)
            acc.pop()
        else:
            if pos - w + 1 < 0:
                continue
            seg = b[pos - w + 1:pos + 1]
            d = int(seg, 2)
            if d != vals[i]:
                continue
            acc.append(w)
            dfs(i + 1, pos - w, order, acc)
            acc.pop()

for order in ('msb', 'lsb'):
    dfs(0, 0 if order == 'msb' else 31, order, [])
print("solutions:", len(sols))
for s in sols[:60]:
    print(s)

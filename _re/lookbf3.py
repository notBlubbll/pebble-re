import itertools
names = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
mx    = [3, 3, 3, 6, 5, 6, 9, 5, 4, 3, 3, 1, 3]
looks = [243970132, 4194837, 223883176, 547498514, 19801153, 3260975968, 19539657,
         39452864, 34473986, 76644738, 230028200, 54409756, 755220808]
bits = [format(v, '032b') for v in looks]

sols = []

def dfs(i, pos, order, acc, total):
    if i == len(names):
        sols.append((order, tuple(acc), total))
        return
    for w in range(1, 6):
        if order == 'msb':
            if pos + w > 32: continue
        else:
            if pos - w + 1 < 0: continue
        ok = True
        for b in bits:
            if order == 'msb':
                seg = b[pos:pos + w]
            else:
                seg = b[pos - w + 1:pos + 1]
            if int(seg, 2) > mx[i]:
                ok = False
                break
        if not ok:
            continue
        acc.append(w)
        dfs(i + 1, pos + w if order == 'msb' else pos - w, order, acc, total + w)
        acc.pop()

for order in ('msb', 'lsb'):
    dfs(0, 0 if order == 'msb' else 31, order, [], 0)

print("sols", len(sols))
for s in sols[:80]:
    print(s)

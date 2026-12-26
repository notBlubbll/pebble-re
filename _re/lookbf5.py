names = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
val   = dict(zip(names, [1,2,2,3,4,3,4,2,4,0,4,0,0]))
target = 243970132
b = format(target, '032b')
sols = []

def dfs(pos, used, acc, tot):
    if len(acc) == len(names):
        if tot == 32:
            sols.append(tuple(acc))
        return
    if tot >= 32: return
    for n in names:
        if n in used: continue
        for w in range(1, 6):
            if pos + w > 32: break
            if int(b[pos:pos+w], 2) != val[n]: continue
            acc.append((n, w))
            dfs(pos + w, used | {n}, acc, tot + w)
            acc.pop()

dfs(0, set(), [], 0)
print("sols", len(sols))
seen = set()
for s in sols[:200]:
    key = tuple(x[1] for x in s)
    print(" ", " ".join("%s:%d" % x for x in s))

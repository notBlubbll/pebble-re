import sys
names = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
width = dict(zip(names, [2,2,2,3,3,3,4,3,3,2,2,1,2]))
val   = dict(zip(names, [1,2,2,3,4,3,4,2,4,0,4,0,0]))
target = 243970132
b = format(target, '032b')
sols = []

def dfs(pos, used, acc):
    if len(acc) == len(names):
        sols.append(tuple(acc)); return
    for n in names:
        if n in used: continue
        w = width[n]
        if pos + w > 32: continue
        if int(b[pos:pos+w], 2) != val[n]: continue
        acc.append(n)
        dfs(pos + w, used | {n}, acc)
        acc.pop()

dfs(0, set(), [])
print("msb sols", len(sols))
for s in sols[:30]: print(" ", s)

import itertools

vals=[1,2,2,3,4,3,4,2,4,0,4,0,0]
names="eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()
targets=[(243970132,"published"),(4194837,"example1"),(223883176,"example2")]

def bits_of(v): return format(int(v),'032b')

hits=[]
for order in ('msb','lsb'):
    for widths in itertools.product(range(1,6),repeat=len(vals)):
        if sum(widths)>32: continue
        for tv,tname in targets:
            b=bits_of(tv)
            pos = 0 if order=='msb' else 31
            ok=True; dec=[]
            for w,v in zip(widths,vals):
                if order=='msb':
                    if pos+w>32: ok=False;break
                    seg=b[pos:pos+w]
                else:
                    if pos-w+1<0: ok=False;break
                    seg=b[pos-w+1:pos+1]
                dec.append(int(seg,2))
                pos += w if order=='msb' else -w
            if ok and dec==vals:
                hits.append((order,widths,tname))
for h in hits[:40]: print(h)
print("total",len(hits))

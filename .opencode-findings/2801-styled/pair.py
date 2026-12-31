import sys, time, json, collections
sys.path.insert(0, '_re')
import offset_drift as od
t=time.time()
old_pe, old_ranges = od._functions(r'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe' if False else r'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe')
new_pe, new_ranges = od._functions(r'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe')
print('ranges', len(old_ranges), len(new_ranges), time.time()-t)
old_sigs = collections.defaultdict(list)
for s,e in old_ranges:
    sig,c = od._signature(old_pe,s,e)
    if c>=5: old_sigs[sig].append((s,e,c))
new_sigs = collections.defaultdict(list)
for s,e in new_ranges:
    sig,c = od._signature(new_pe,s,e)
    if c>=5: new_sigs[sig].append((s,e,c))
print('sigs', len(old_sigs), len(new_sigs), time.time()-t)
targets = {
 'entry':0x14038db00, 'printer':0x14032b0a0, 'color':0x140d2bf10,
 'gradstyle':0x140c8cda0, 'gradcolor':0x1406b7e10, 'frame':0x1403ce880,
 'summonhook':0x14003fb70, 'spawn':0x140aeb110, 'send':0x14079e380,
 'critter':0x140ab6bc0, 'epilogue':0x140046620,
}
out={}
for name,s in targets.items():
    match=None
    for i,(a,b) in enumerate(old_ranges):
        if a==s:
            sig,c=od._signature(old_pe,a,b)
            olds=old_sigs.get(sig,[])
            news=new_sigs.get(sig,[])
            print(name, hex(a), hex(b), 'count',c, 'unique',len(olds)==1 and len(news)==1, [hex(n[0]) for n in news[:5]])
            if len(olds)==1 and len(news)==1: match=(news[0][0],news[0][1])
            break
    out[name]=match
json.dump({k:[hex(v[0]),hex(v[1])] if v else None for k,v in out.items()}, open('.opencode-findings/2801-styled/pairs.json','w'), indent=1)
print('done', time.time()-t)


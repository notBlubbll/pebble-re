import sys, os, json, re, hashlib
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, '.opencode-findings/2801-styled')
import tools, capstone
HEX = re.compile(r'0x[0-9a-f]+|0x[-+][0-9a-f]+')
MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
P2301 = tools.P2301; P2801 = tools.P2801
TARGETS = {
    'send': (0x14079e380, 0x14079e53c),
    'critter': (0x140ab6bc0, 0x140ab7a6c),
    'epilogue': (0x140046620, 0x140047173),
}
def norm(ins):
    return ins.mnemonic + ' ' + HEX.sub('0x#', ins.op_str)
def target_data():
    out = {}
    for name, (s, e) in TARGETS.items():
        raw = tools.read(P2301, s, e - s)
        seq = [norm(i) for i in MD.disasm(raw, s)]
        grams = set()
        for n in (3, 4, 5):
            for i in range(len(seq) - n + 1):
                grams.add(tuple(seq[i:i+n]))
        out[name] = (s, e, len(seq), grams)
    return out
G = None
def init(t):
    global G
    G = t
def worker(item):
    s, e = item
    out = []
    raw = tools.read(P2801, s, e - s)
    try:
        seq = [norm(i) for i in MD.disasm(raw, s)]
    except Exception:
        return []
    for name, (ts, te, tlen, grams) in G.items():
        if not (0.35 * tlen <= len(seq) <= 3.5 * tlen):
            continue
        score = 0
        for n in (3, 4, 5):
            for i in range(len(seq) - n + 1):
                if tuple(seq[i:i+n]) in grams:
                    score += 1
        if score:
            out.append((name, score, s, e, len(seq)))
    return out
if __name__ == '__main__':
    G = target_data()
    pe, data, funcs, starts = tools.img(P2801)
    print('targets', {k: (hex(v[0]), v[2], len(v[3])) for k,v in G.items()}, flush=True)
    results = {name: [] for name in TARGETS}
    with ProcessPoolExecutor(max_workers=8, initializer=init, initargs=(G,)) as ex:
        for res in ex.map(worker, funcs, chunksize=200):
            for name, score, s, e, n in res:
                results[name].append((score, s, e, n))
    for name in TARGETS:
        results[name].sort(reverse=True)
        print('==', name)
        for score, s, e, n in results[name][:12]:
            print(score, hex(s), hex(e), n)

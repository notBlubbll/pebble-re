"""List memory-operand uses of client-struct field displacements, grouped by function.

usage: python field_funcs.py <exe> <hex-displacement> [...] [--uses N]

A "use" is a disp32 equal to the displacement that sits in a [base+disp32] memory
operand (the byte before the displacement - after any REX prefix - is a ModRM byte
with mod == 0b10).  Functions come from .pdata (RUNTIME_FUNCTION entries), so a
leaf function without an entry is reported under the next lower entry's start.
"""
import bisect
import struct
import sys


def sections(data):
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    nsec = struct.unpack_from('<H', data, pe + 6)[0]
    opt = struct.unpack_from('<H', data, pe + 20)[0]
    base = struct.unpack_from('<Q', data, pe + 24 + 24)[0]
    out = []
    so = pe + 24 + opt
    for _ in range(nsec):
        name = data[so:so + 8].rstrip(b'\0').decode()
        vsize, va, rsize, raw = struct.unpack_from('<IIII', data, so + 8)
        out.append((name, va, vsize, raw, rsize))
        so += 40
    return base, out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    show = 6
    if '--uses' in sys.argv:
        show = int(sys.argv[sys.argv.index('--uses') + 1])
        args = [a for a in args if a != str(show)]
    path, disps = args[0], args[1:]
    data = open(path, 'rb').read()
    base, secs = sections(data)
    text = [s for s in secs if s[0] == '.text'][0]
    _, tva, tvsize, traw, trsize = text
    blob = data[traw:traw + trsize]
    pdata = [s for s in secs if s[0] == '.pdata'][0]
    _, pva, pvsize, praw, prsize = pdata
    funcs = []
    for off in range(praw, praw + min(prsize, pvsize) - 11, 12):
        begin, end, _unwind = struct.unpack_from('<III', data, off)
        if begin == 0 and end == 0:
            break
        funcs.append((base + begin, base + end))
    funcs.sort()
    starts = [f[0] for f in funcs]

    def function_of(va):
        i = bisect.bisect_right(starts, va) - 1
        if i < 0:
            return None
        s, e = funcs[i]
        return (s, e) if s <= va < e else (s, None)

    def is_field(off):
        j = off - 1
        while j >= 0 and 0x40 <= blob[j] <= 0x4F:
            j -= 1
        if j < 0:
            return False
        modrm = blob[j]
        return (modrm & 0xC7) != 0x05 and (modrm & 0xC0) == 0x80

    for arg in disps:
        want = int(arg, 16)
        pat = struct.pack('<I', want)
        groups = {}
        start = 0
        while True:
            i = blob.find(pat, start)
            if i < 0 or i >= tvsize:
                break
            start = i + 1
            if not is_field(i):
                continue
            va = base + tva + i - 4
            fn = function_of(va)
            groups.setdefault(fn, []).append((va, blob[max(0, i - 7):i + 8].hex(' ')))
        print('%s  %d uses in %d functions' % (arg, sum(len(v) for v in groups.values()), len(groups)))
        for fn, uses in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            name = ('%x..%x' % fn if fn and fn[1] else ('%x..' % fn[0] if fn else '?'))
            print('  %-24s %3d' % (name, len(uses)))
            for va, hx in uses[:show]:
                print('        %x  %s' % (va, hx))


if __name__ == '__main__':
    main()

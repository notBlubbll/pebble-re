import pefile, capstone, struct, bisect, json, hashlib
P2301 = r'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe'
P2801 = r'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe'
IMG = 0x140000000
_cache = {}
def img(path):
    if path not in _cache:
        pe = pefile.PE(path, fast_load=True)
        data = open(path, 'rb').read()
        sec = next(s for s in pe.sections if s.Name.rstrip(b'\0') == b'.pdata')
        raw = data[sec.PointerToRawData:sec.PointerToRawData + sec.SizeOfRawData]
        funcs = []
        for i in range(0, len(raw) - 11, 12):
            b, e, u = struct.unpack_from('<III', raw, i)
            if b and e > b:
                funcs.append((IMG + b, IMG + e))
        funcs.sort()
        starts = [f[0] for f in funcs]
        _cache[path] = (pe, data, funcs, starts)
    return _cache[path]
def func_at(path, va):
    pe, data, funcs, starts = img(path)
    i = bisect.bisect_right(starts, va) - 1
    if i >= 0 and funcs[i][0] <= va < funcs[i][1]:
        return funcs[i]
    return None
def read(path, va, n):
    pe, data, funcs, starts = img(path)
    off = pe.get_offset_from_rva(va - IMG)
    return data[off:off+n]
def dis(path, va, n=64, start=None):
    pe, data, funcs, starts = img(path)
    off = pe.get_offset_from_rva(va - IMG)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    out = []
    for ins in md.disasm(data[off:off+n], va):
        out.append((ins.address, ins.mnemonic, ins.op_str, ins.bytes))
    return out
def show(path, va, n=64):
    for a, m, o, b in dis(path, va, n):
        print(f'{a:#x}: {b.hex():<24} {m} {o}')

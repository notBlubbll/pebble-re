"""Quick x64 minidump peek: exception, registers, image-relative stack return addresses.

    python -m _re.dump_peek <dump> [image-name-substring]

Reads only the header streams (module list, exception, memory list); no symbols.
Prints every address as module+0xrva; the stack scan lists 8-byte values that point
into the main image (candidate return addresses), newest first.
"""
import struct
import sys


def main():
    path = sys.argv[1]
    want = sys.argv[2].lower() if len(sys.argv) > 2 else "pebble.exe"
    with open(path, "rb") as f:
        d = f.read()
    if d[:4] != b"MDMP":
        sys.exit("not a minidump")
    nstreams, dir_rva = struct.unpack_from("<II", d, 8)
    streams = {}
    for i in range(nstreams):
        st, _size, rva = struct.unpack_from("<III", d, dir_rva + 12 * i)
        streams.setdefault(st, rva)
    mods = []
    if 4 in streams:
        rva = streams[4]
        n = struct.unpack_from("<I", d, rva)[0]
        for i in range(n):
            base, size, _csum, _ts, name_rva = struct.unpack_from("<QIIII", d, rva + 4 + 108 * i)
            ln = struct.unpack_from("<I", d, name_rva)[0]
            name = d[name_rva + 4:name_rva + 4 + ln].decode("utf-16-le", "replace")
            mods.append((base, size, name.replace("\\", "/").split("/")[-1]))
    main_base = main_size = None
    for base, size, name in mods:
        if name.lower() == want:
            main_base, main_size = base, size
            break

    def where(addr):
        for base, size, name in mods:
            if base <= addr < base + size:
                return "%s+0x%x" % (name, addr - base)
        return ""

    ranges = []
    for st in (9, 5):
        if st in streams:
            rva = streams[st]
            n, _base_rva = struct.unpack_from("<II", d, rva)
            step, size_off, rva_off = (16, 8, 12) if st == 9 else (16, 8, 12)
            for i in range(n):
                start = struct.unpack_from("<Q", d, rva + 8 + step * i)[0]
                dsize, drva = struct.unpack_from("<II", d, rva + 8 + step * i + size_off)
                ranges.append((start, dsize, drva))
            break

    def read(addr, count):
        for start, dsize, drva in ranges:
            if start <= addr and addr + count <= start + dsize:
                off = drva + (addr - start)
                return d[off:off + count]
        return None

    print("modules: %d; main image %s base 0x%x size 0x%x" % (len(mods), want, main_base or 0, main_size or 0))
    for base, size, name in mods:
        if name.lower() == want or "native" in name.lower() or name.lower() in ("ntdll.dll", "kernelbase.dll", "ucrtbase.dll"):
            print("  0x%012x-0x%012x %s" % (base, base + size, name))
    if 6 not in streams:
        sys.exit("no exception stream")
    rva = streams[6]
    tid, _ = struct.unpack_from("<II", d, rva)
    code, flags, _rec, addr, nparams = struct.unpack_from("<IIQQI", d, rva + 8)
    info = struct.unpack_from("<15Q", d, rva + 40)
    ctx_size, ctx_rva = struct.unpack_from("<II", d, rva + 160)
    kind = {0: "read", 1: "write", 8: "DEP"}.get(info[0], str(info[0])) if code == 0xC0000005 else ""
    print("thread %d exception 0x%08x flags 0x%x at 0x%016x (%s) params %s %s" % (
        tid, code, flags, addr, where(addr), [hex(x) for x in info[:nparams]], kind))
    if code == 0xC0000005 and main_base is not None:
        fa = info[1]
        rva_of = "main-image RVA 0x%x" % (fa - main_base) if main_base <= fa < main_base + main_size else "outside the main image"
        print("  faulting data address 0x%016x (%s) %s" % (fa, where(fa), rva_of))
    ctx = d[ctx_rva:ctx_rva + ctx_size]
    names = [("rax", 0x78), ("rcx", 0x80), ("rdx", 0x88), ("rbx", 0x90), ("rsp", 0x98), ("rbp", 0xA0),
             ("rsi", 0xA8), ("rdi", 0xB0), ("r8", 0xB8), ("r9", 0xC0), ("r10", 0xC8), ("r11", 0xD0),
             ("r12", 0xD8), ("r13", 0xE0), ("r14", 0xE8), ("r15", 0xF0), ("rip", 0xF8)]
    regs = {}
    for n, off in names:
        regs[n] = struct.unpack_from("<Q", ctx, off)[0]
    for n in ("rip", "rsp", "rbp", "rax", "rcx", "rdx", "rbx", "rsi", "rdi", "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"):
        v = regs[n]
        extra = ""
        if main_base is not None and main_base <= v < main_base + main_size:
            extra = " [main RVA 0x%x]" % (v - main_base)
        print("  %-4s 0x%016x %s%s" % (n, v, where(v), extra))
    rsp = regs["rsp"]
    stack = read(rsp, 0x600) if ranges else None
    if stack and main_base is not None:
        print("stack values pointing into the main image (rsp+off -> module+rva), newest first:")
        shown = 0
        for off in range(0, len(stack) - 7, 8):
            v = struct.unpack_from("<Q", stack, off)[0]
            if main_base <= v < main_base + main_size:
                print("  rsp+0x%03x  %s+0x%x" % (off, want, v - main_base))
                shown += 1
                if shown >= 40:
                    break
    code_bytes = read(regs["rip"] - 16, 48) if ranges else None
    if code_bytes:
        print("bytes at rip-16: " + code_bytes.hex(" "))


if __name__ == "__main__":
    main()

from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UcError

base = 0x1403c5000
for size in (0x1000, 0x2000):
    m = Uc(UC_ARCH_X86, UC_MODE_64)
    m.mem_map(base, size)
    results = []
    for off in range(0, size, 0x20):
        p = base + off
        hits = []
        def h(uc, addr, sz, ud):
            hits.append(addr)
            uc.emu_stop()
        hh = m.hook_add(UC_HOOK_CODE, h)
        try:
            m.emu_start(p, 0, count=1)
            results.append((off, 'ok' if hits else 'nohit'))
        except UcError:
            results.append((off, 'ERR'))
        m.hook_del(hh)
    bad = [hex(o) for o, r in results if r != 'ok']
    print('size', hex(size), 'bad', bad[:10], '...', bad[-5:] if len(bad) > 10 else '', 'nb', len(bad))

from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UcError
from unicorn.x86_const import UC_X86_REG_RIP, UC_X86_REG_RSP

m = Uc(UC_ARCH_X86, UC_MODE_64)
m.mem_map(0x10000000, 0x1000)
m.mem_map(0x20000000, 0x1000)
m.mem_map(0x30000000, 0x1000)
m.mem_write(0x10000000, b'\xe8\xfb\xff\xff\x0f\x90')  # call 0x20000000; nop
m.mem_write(0x20000000, b'\xcc\xcc\xcc\xcc')        # int3 markers at the faked fn
m.reg_write(UC_X86_REG_RSP, 0x30000800)


def h(uc, addr, size, ud):
    print('hook', hex(addr), 'rip', hex(uc.reg_read(UC_X86_REG_RIP)))
    if addr == 0x20000000:
        rsp = uc.reg_read(UC_X86_REG_RSP)
        tgt = int.from_bytes(uc.mem_read(rsp, 8), 'little')
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, tgt)
        print('  faked ret to', hex(tgt))


m.hook_add(UC_HOOK_CODE, h)
try:
    m.emu_start(0x10000000, 0x10000006, count=10)
except UcError as exc:
    print('err', exc, hex(m.reg_read(UC_X86_REG_RIP)))
print('done rip', hex(m.reg_read(UC_X86_REG_RIP)))

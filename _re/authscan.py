"""Targeted string-xref scan for the login/auth path (no BN analysis).

Usage:
    python _re/authscan.py [needle ...]

Finds ASCII needles in Pebble.exe, resolves their VAs, linearly disassembles
.text with capstone and reports every RIP-relative / immediate reference.
Also maps each hit to its .pdata function range. Read-only, small memory.
"""
import struct
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re")
from peoff import PE
import capstone

PATH = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe"
DEFAULT = [
    b"PEBBLE_WEB_URL",
    b"PEBBLE_SERVER",
    b"PEBBLE_SERVER_NAME",
    b"shared-server.json",
    b"/api/game-login",
    b"usernameticket",
    b"Username or password is incorrect.",
    b"The Pebble website address is invalid.",
    b"Too many sign-in attempts. Try again soon.",
    b"pebbleworlds.com",
    b"install-id",
    b"account-",
    b"pb_",
]

pe = PE(PATH)
secs = {s[0]: s for s in pe.sections}
_, tva, tvs, trp, trs = secs[".text"]

# .pdata function ranges
pd = secs[".pdata"]
funcs = []
for i in range(0, pd[4], 12):
    start, end, _ = struct.unpack_from("<III", pe.data, pd[3] + i)
    if start:
        funcs.append((pe.image_base + start, pe.image_base + end))
funcs.sort()


def func_of(va):
    import bisect
    starts = [f[0] for f in funcs]
    i = bisect.bisect_right(starts, va) - 1
    if i >= 0 and funcs[i][0] <= va < funcs[i][1]:
        return funcs[i]
    return None


def find_strings(needle):
    out = []
    pos = 0
    while True:
        i = pe.data.find(needle, pos)
        if i < 0:
            return out
        va = pe.off2va(i)
        if va is not None:
            out.append(va)
        pos = i + 1


needles = [a.encode() for a in sys.argv[1:]] or DEFAULT
targets = {}
for n in needles:
    for va in find_strings(n):
        targets.setdefault(va, []).append(n.decode("latin1"))

print("== string VAs ==")
for va in sorted(targets):
    print(f"{va:#x}  {targets[va]!r}  {pe.cstr(va, 80)!r}")

tgt_set = set(targets)
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True
md.skipdata = True

hits = []
for insn in md.disasm(pe.data[trp:trp + trs], pe.image_base + tva):
    if not insn.operands:
        continue
    for op in insn.operands:
        val = None
        if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
            val = insn.address + insn.size + op.mem.disp
        elif op.type == capstone.x86.X86_OP_IMM:
            val = op.imm
        if val in tgt_set:
            hits.append((insn.address, insn.mnemonic, insn.op_str, val))
            break

print("\n== code refs ==")
for addr, mn, ops, val in hits:
    f = func_of(addr)
    fr = f"{f[0]:#x}-{f[1]:#x}" if f else "?"
    print(f"{addr:#x}  {mn} {ops}  -> {val:#x} {targets[val]}  func {fr}")

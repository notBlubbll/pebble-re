"""Helpers shared by the per-mod native checks (``_re/native_checks`` and
native-mod-owned ``native_check*.py`` files).

Keep this module import-light: a check file may run without unicorn installed
as long as its own cases do not need it (unicorn is imported inside the
assembly runner, exactly like the oracle tests).
"""
import ctypes
import struct


def map_memory(machine, address, size):
    """Map ``[address, address+size)`` in a unicorn machine, ignoring overlaps."""
    try:
        machine.mem_map(address, size)
    except Exception:
        pass  # already mapped (overlapping page)


def map_regions(machine, regions):
    """Map several ``(start, size)`` regions, merging the ones that overlap.

    ``map_memory`` ignores a mapping that overlaps a mapped region, which is
    right for an identical second mapping but leaves a hole when two regions
    overlap only partly (2301: the chat continuation 0x140078FCE and the chat
    epilogue 0x140079368 share no 0x2000 window).
    """
    spans = sorted((start, start + size) for start, size in regions)
    merged = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    for start, end in merged:
        map_memory(machine, start, end - start)


def load_dll(dll):
    """Load the built native mod DLL for ctypes callers."""
    return ctypes.WinDLL(str(dll))


# --- mid-function (Entry::Jmp) trampoline emulation ------------------------
#
# The probe trampoline is emitted by `pebble_jmp_trampoline!` in
# `mods/native/pebble_native/src/probe.rs` and registers no hook: these checks
# run its REAL compiled bytes, not a re-assembly of the design.
#
# Layout of the emulated machine (all addresses are plain choices):
STACK = 0x30000000       # 0x20000 bytes of stack
SLED = 0x50000000        # sentinel page reached by ACTION_CONTINUE
SKIP = 0x50002000        # sentinel page reached by ACTION_SKIP
SCRATCH = 0x60000000     # handler writes its own rsp here
STACK_SIZE = 0x20000
SEED_FLAGS = 0x246       # IF | ZF | PF | 1

# The fake handler the trampoline's `call` is redirected to.  It behaves like a
# compiled Win64 handler: it reserves its own aligned frame (0x28: shadow space
# plus the 8 bytes the call misaligned), performs 16-byte `movaps` spills (a
# misaligned frame faults on real hardware), clobbers xmm0 and xmm6 (xmm6 is
# nonvolatile - the trampoline must restore it anyway), uses the stack, and
# returns ACTION_CONTINUE (2) unless r9 == 1, in which case ACTION_SKIP (3).
HANDLER_STUB = bytes.fromhex(
    "4883ec28"          # sub rsp, 0x28
    "0f29442410"        # movaps [rsp+0x10], xmm0
    "0f290424"          # movaps [rsp], xmm6
    "4889242500000060"  # mov qword ptr [0x60000000], rsp
    "c7042478563412"    # mov dword ptr [rsp], 0x12345678
    "0f57c0"            # xorps xmm0, xmm0
    "0f57f6"            # xorps xmm6, xmm6
    "488b01"            # mov rax, [rcx]        (read the context)
    "b802000000"        # mov eax, 2            (ACTION_CONTINUE)
    "4883795001"        # cmp qword ptr [rcx+0x50], 1   (JmpContext::r9)
    "7505"              # jne +5
    "b803000000"        # mov eax, 3            (ACTION_SKIP)
    "4883c428"          # add rsp, 0x28
    "c3"                # ret
)

_GPR_NAMES = ["rax", "rbx", "rcx", "rdx", "rsi", "rdi", "r8", "r9", "r10",
              "r11", "r12", "r13", "r14", "r15", "rbp"]


def _load_image(machine, dll):
    """Map the DLL's PE image at its preferred base; return (pe, base)."""
    import pefile

    pe = pefile.PE(str(dll))
    base = pe.OPTIONAL_HEADER.ImageBase
    size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF
    machine.mem_map(base, size)
    machine.mem_write(base, bytes(pe.get_memory_mapped_image()))
    return pe, base


def _export_va(pe, base, name):
    for entry in pe.DIRECTORY_ENTRY_EXPORT.symbols:
        if entry.name == name.encode():
            return base + entry.address
    raise KeyError(f"{name} is not exported by the DLL")


def emulate_jmp_trampoline(dll, alignment, skip=False, patch=None):
    """Run the real mid-function trampoline bytes from ``dll`` in unicorn.

    ``alignment`` is the hook site's ``rsp % 16`` (0 or 8: a mid-function entry
    can be either).      ``skip`` seeds ``r9 == 1`` so the fake handler returns
    ``ACTION_SKIP``.  ``patch`` is an optional ``(find, replace)`` byte edit
    applied to the first occurrence of ``find``, which must lie in the
    trampoline prologue before the handler ``call`` (the negative control that
    breaks the dynamic alignment).  Anchoring on "the first occurrence at the
    trampoline entry" keeps the control deterministic as the DLL grows: the
    prologue is emitted first, so a look-alike later in the probe window can
    never be patched instead.

    Returns the comparable fields used by the checks: ``path`` (which sentinel
    was reached), ``rsp_restored``, ``flags``, ``gprs_restored``,
    ``xmm_restored``, ``stack_intact`` (nothing above the hook-site ``rsp`` was
    written) and ``handler_rsp_mod16`` (the alignment the handler's own frame
    saw - 0 is the Win64 requirement).
    """
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UcError
    from unicorn.x86_const import (
        UC_X86_REG_EFLAGS, UC_X86_REG_RSP, UC_X86_REG_XMM0,
        UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
        UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_R8, UC_X86_REG_R9,
        UC_X86_REG_R10, UC_X86_REG_R11, UC_X86_REG_R12, UC_X86_REG_R13,
        UC_X86_REG_R14, UC_X86_REG_R15, UC_X86_REG_RBP)
    registers = {"rax": UC_X86_REG_RAX, "rbx": UC_X86_REG_RBX,
                 "rcx": UC_X86_REG_RCX, "rdx": UC_X86_REG_RDX,
                 "rsi": UC_X86_REG_RSI, "rdi": UC_X86_REG_RDI,
                 "r8": UC_X86_REG_R8, "r9": UC_X86_REG_R9,
                 "r10": UC_X86_REG_R10, "r11": UC_X86_REG_R11,
                 "r12": UC_X86_REG_R12, "r13": UC_X86_REG_R13,
                 "r14": UC_X86_REG_R14, "r15": UC_X86_REG_R15,
                 "rbp": UC_X86_REG_RBP}

    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    pe, base = _load_image(machine, dll)
    tramp_export = _export_va(pe, base, "PEBBLE_TRAMP_JMP_PROBE")
    handler_export = _export_va(pe, base, "pebble_handler_jmp_probe")
    sled_slot = _export_va(pe, base, "PEBBLE_SLED_JMP_PROBE")
    skip_slot = _export_va(pe, base, "PEBBLE_SKIP_JMP_PROBE")
    tramp = struct.unpack("<Q", machine.mem_read(tramp_export, 8))[0]

    # The handler call is the one `call rel32` that targets the exported
    # handler; everything else in the trampoline is position-independent.
    code = bytes(machine.mem_read(tramp, 0x400))
    calls = [index for index in range(len(code) - 5)
             if code[index] == 0xE8
             and tramp + index + 5 + struct.unpack_from("<i", code, index + 1)[0]
             == handler_export]
    assert len(calls) == 1, f"expected one handler call, found {len(calls)}"
    call_at = calls[0]
    if patch is not None:
        find, replace = patch
        index = code.find(find)
        assert index != -1, f"negative-control bytes not found: {find.hex()}"
        # The trampoline starts exactly at `tramp`, so its prologue is the
        # first bytes in `code`: the first occurrence of a prologue instruction
        # is the real one, whatever look-alikes the rest of the window holds.
        assert index < call_at, (
            f"negative-control bytes not in the prologue: {find.hex()} at {index:#x}")
        machine.mem_write(tramp + index, replace)

    # The fake handler must be mapped outside the DLL image and within rel32
    # of the trampoline's `call` (the image grows as native mods are added).
    stub = base + ((pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF) + 0x1000
    assert -2**31 <= stub - (tramp + call_at + 5) < 2**31
    for address, size in ((STACK, STACK_SIZE), (stub, 0x1000), (SLED, 0x1000),
                          (SKIP, 0x1000), (SCRATCH, 0x1000)):
        machine.mem_map(address, size)
    machine.mem_write(SLED, b"\xf4")
    machine.mem_write(SKIP, b"\xf4")
    machine.mem_write(sled_slot, struct.pack("<Q", SLED))
    machine.mem_write(skip_slot, struct.pack("<Q", SKIP))
    machine.mem_write(stub, HANDLER_STUB)
    machine.mem_write(tramp + call_at + 1,
                      struct.pack("<i", stub - (tramp + call_at + 5)))

    # rsp parity at the hook site is the whole point: align 0 or 8.
    rsp = STACK + 0x10000 - 0x100 - alignment
    machine.reg_write(UC_X86_REG_RSP, rsp)
    machine.mem_write(rsp, b"\xa5" * 0x100)   # the game's live stack above rsp
    seeds = {name: 0x1111000000000000 + index
             for index, name in enumerate(_GPR_NAMES)}
    seeds["r9"] = 1 if skip else seeds["r9"]
    for name, value in seeds.items():
        machine.reg_write(registers[name], value)
    for index in range(16):
        machine.reg_write(UC_X86_REG_XMM0 + index,
                          ((0x2222000000000000 + index) << 64)
                          | (0x3333000000000000 + index))
    xmm_seeds = [machine.reg_read(UC_X86_REG_XMM0 + index) for index in range(16)]
    machine.reg_write(UC_X86_REG_EFLAGS, SEED_FLAGS)

    seen = {}

    def on_code(uc, address, size, userdata):
        if address in (SLED, SKIP):
            seen["pc"] = address
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_code)
    fault = None
    try:
        machine.emu_start(tramp, 0, count=500)
    except UcError as exc:
        fault = str(exc)
    handler_rsp = struct.unpack("<Q", machine.mem_read(SCRATCH, 8))[0]
    return {
        "fault": fault,
        "path": ("fault" if fault else
                 "skip" if seen.get("pc") == SKIP else
                 "continue" if seen.get("pc") == SLED else None),
        "rsp_restored": machine.reg_read(UC_X86_REG_RSP) == rsp,
        "flags": f"{machine.reg_read(UC_X86_REG_EFLAGS):#06x}",
        "gprs_restored": all(machine.reg_read(registers[name]) == value
                            for name, value in seeds.items()),
        "xmm_restored": all(machine.reg_read(UC_X86_REG_XMM0 + index) == value
                            for index, value in enumerate(xmm_seeds)),
        "stack_intact": bytes(machine.mem_read(rsp, 0x100)) == b"\xa5" * 0x100,
        "handler_rsp_mod16": handler_rsp % 16,
    }


def expected_jmp_trampoline(alignment, skip=False):
    """The model answer for :func:`emulate_jmp_trampoline` (alignment or skip)."""
    return {
        "fault": None,
        "path": "skip" if skip else "continue",
        "rsp_restored": True,
        "flags": f"{SEED_FLAGS:#06x}",
        "gprs_restored": True,
        "xmm_restored": True,
        "stack_intact": True,
        "handler_rsp_mod16": 0,
    }

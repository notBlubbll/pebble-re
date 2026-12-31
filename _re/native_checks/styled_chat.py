"""Differential check for ``styled_chat_format.format``.

Assembly oracle: ``styled_chat_1207``'s 544-byte stub + 258-byte extra block
run in unicorn exactly like ``_re/test_styled_chat_1207.py`` (chat Vec at
``client+0x13848``, the allocator faked with a recording bump heap, dealloc a
no-op).

Native side: ``pebble_test_styled_chat_format`` from ``pebble_native.dll`` -
the same rewrite on a caller-built 0xB8-byte entry with ctypes allocator
doubles - compared on the rewritten from-name, text, selector bytes and the
allocation sizes.  A case may fail the N-th allocation (``fail_at``) to cover
the stub's out-of-memory path.
"""
import ctypes
import struct

from mods.clientside.src import styled_chat_1207 as bridge, native_mods
from _re.native_checks.common import map_memory

HOOK_ID = "styled_chat_format.format"
# The native hook sits on the entry-copy call, one instruction before the
# Python stub's hook site.
HOOK_VA = "0x14031E4A1"
HOOK_ORIGINAL = "e83a45f801"


def _assembly(line, style, fail_at=None):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_R12,
                                  UC_X86_REG_R14, UC_X86_REG_RCX,
                                  UC_X86_REG_RSP)

    text_bytes = line.encode()
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for base, size in ((0x142620000, 0x20000),
                       (0x14031E000, 0x2000),
                       (0x141777000, 0x2000),
                       (0x30000000, 0x10000),
                       (0x50000000, 0x20000)):
        map_memory(machine, base, size)
    machine.mem_write(bridge.STUB_ADDRESS, bridge.STUB)
    machine.mem_write(bridge.STUB_EXTRA_ADDRESS, bridge._STUB_EXTRA)
    machine.mem_write(bridge.ALLOC, b"\xc3")
    machine.mem_write(bridge.DEALLOC, b"\xc3")
    machine.mem_write(bridge.RESUME, b"\xc3")
    client = 0x50000000
    chat = 0x30001000
    machine.mem_write(client + 0x13850, struct.pack("<Q", chat))
    machine.mem_write(client + 0x13848, struct.pack("<Q", 4))
    machine.mem_write(client + 0x13858, struct.pack("<Q", 0))
    old_text = 0x30002000
    old_name = 0x30008000
    machine.mem_write(old_text, text_bytes)
    machine.mem_write(old_name, b"oldname")
    machine.mem_write(chat, struct.pack("<QQQ", len(text_bytes), old_text,
                                        len(text_bytes)))
    machine.mem_write(chat + 0x18, struct.pack("<QQQ", 7, old_name, 7))
    machine.mem_write(chat + 0x38, bytes([0, style, 0]))
    heap = [0x50004000]
    allocs = []

    def on_code(uc, address, _size, _userdata):
        if address == bridge.ALLOC:
            size = uc.reg_read(UC_X86_REG_RCX)
            allocs.append(size)
            if fail_at is not None and len(allocs) - 1 == fail_at:
                uc.reg_write(UC_X86_REG_RAX, 0)
                return
            pointer = heap[0]
            heap[0] += (size + 15) & ~15
            uc.reg_write(UC_X86_REG_RAX, pointer)
        elif address == bridge.RESUME:
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_code)
    stack = 0x50018000
    machine.reg_write(UC_X86_REG_RSP, stack)
    machine.reg_write(UC_X86_REG_R14, client)
    machine.reg_write(UC_X86_REG_R12, 0)
    machine.emu_start(bridge.STUB_ADDRESS, 0, count=100000)
    cap, pointer, length = struct.unpack("<QQQ", machine.mem_read(chat, 24))
    name_cap, name_pointer, name_length = struct.unpack(
        "<QQQ", machine.mem_read(chat + 0x18, 24))
    assert cap == length and name_cap == name_length
    return {
        "name": bytes(machine.mem_read(name_pointer, name_length)),
        "text": bytes(machine.mem_read(pointer, length)),
        "selector": bytes(machine.mem_read(chat + 0x38, 3)),
        "allocs": allocs,
    }


def _native_runner(dll, hook_va, hook_original, max_shift, build=None):
    lib = ctypes.WinDLL(str(dll))
    alloc_type = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t)
    dealloc_type = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_size_t,
                                   ctypes.c_size_t)
    entry = lib.pebble_test_styled_chat_format
    entry.argtypes = [ctypes.c_void_p, alloc_type, dealloc_type]
    entry.restype = ctypes.c_uint32
    hook = next(h for h in native_mods.load_manifest(build=build)["hooks"]
                if h["id"] == HOOK_ID)

    def run(line, style, fail_at=None, relocated=False):
        assert hook["hook_va"] == hook_va, hook["hook_va"]
        assert hook["original"] == hook_original, hook["original"]
        shift = max_shift if relocated else 0
        text_bytes = line.encode()
        kept = []
        allocs = []

        def alloc(size, align):
            assert align == 1
            allocs.append(size)
            if fail_at is not None and len(allocs) - 1 == fail_at:
                return 0
            buffer = ctypes.create_string_buffer(max(size, 1))
            kept.append(buffer)
            return ctypes.addressof(buffer)

        def dealloc(_ptr, _size, align):
            assert align == 1

        alloc_cb = alloc_type(alloc)
        dealloc_cb = dealloc_type(dealloc)
        old_text = ctypes.create_string_buffer(text_bytes if text_bytes else b"\0",
                                               max(len(text_bytes), 1))
        old_name = ctypes.create_string_buffer(b"oldname", 7)
        kept += [old_text, old_name]
        buffer = ctypes.create_string_buffer(0xB8 + shift)
        chat = ctypes.addressof(buffer) + shift
        struct.pack_into("<QQQ", buffer, shift + 0x00, len(text_bytes),
                         ctypes.addressof(old_text), len(text_bytes))
        struct.pack_into("<QQQ", buffer, shift + 0x18, 7,
                         ctypes.addressof(old_name), 7)
        buffer[shift + 0x38] = 0
        buffer[shift + 0x39] = style
        entry(chat, alloc_cb, dealloc_cb)
        cap, pointer, length = struct.unpack_from("<QQQ", buffer, shift + 0x00)
        name_cap, name_pointer, name_length = struct.unpack_from("<QQQ", buffer,
                                                                 shift + 0x18)
        assert cap == length and name_cap == name_length
        return {
            "name": ctypes.string_at(name_pointer, name_length),
            "text": ctypes.string_at(pointer, length),
            "selector": bytes(buffer[shift + 0x38:shift + 0x3B]),
            "allocs": allocs,
        }

    return run


def _native(dll):
    return _native_runner(dll, HOOK_VA, HOOK_ORIGINAL, 0)


def _native_2103(dll):
    return _native_runner(dll, "0x14038EB06", "e8c5582b02", 0x1000,
                          build="2103")


# --------------------------------------------------------------------------- #
# Build 2103
# --------------------------------------------------------------------------- #

RELOC_DELTA = 0x40000000


def _assembly_2103(line, style, fail_at=None, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_R12,
                                  UC_X86_REG_R14, UC_X86_REG_RCX,
                                  UC_X86_REG_RSP)

    delta = RELOC_DELTA if relocated else 0
    stub = 0x142EC3A48 + delta
    extra = 0x142EC3E38 + delta
    alloc = 0x141AE7E30 + delta
    dealloc = 0x141AE7E40 + delta
    resume = 0x14038EB10 + delta
    text_bytes = line.encode()
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for base, size in ((stub & ~0xFFF, 0x2000), (alloc & ~0xFFF, 0x2000),
                       (resume & ~0xFFF, 0x2000),
                       (0x30000000, 0x10000), (0x50000000, 0x20000)):
        map_memory(machine, base, size)
    machine.mem_write(stub, bridge._make_stub_2103())
    machine.mem_write(extra, bridge._make_stub_extra_2103())
    machine.mem_write(alloc, b"\xc3")
    machine.mem_write(dealloc, b"\xc3")
    machine.mem_write(resume, b"\xc3")
    client = 0x50000000
    chat = 0x30001000
    machine.mem_write(client + 0x19110, struct.pack("<Q", chat))
    machine.mem_write(client + 0x19108, struct.pack("<Q", 4))
    machine.mem_write(client + 0x19118, struct.pack("<Q", 0))
    old_text = 0x30002000
    old_name = 0x30008000
    machine.mem_write(old_text, text_bytes)
    machine.mem_write(old_name, b"oldname")
    machine.mem_write(chat, struct.pack("<QQQ", len(text_bytes), old_text,
                                        len(text_bytes)))
    machine.mem_write(chat + 0x18, struct.pack("<QQQ", 7, old_name, 7))
    machine.mem_write(chat + 0x38, bytes([0, style, 0]))
    heap = [0x50006000]
    allocs = []

    def on_code(uc, address, _size, _userdata):
        if address == alloc:
            size = uc.reg_read(UC_X86_REG_RCX)
            allocs.append(size)
            if fail_at is not None and len(allocs) - 1 == fail_at:
                uc.reg_write(UC_X86_REG_RAX, 0)
                return
            pointer = heap[0]
            heap[0] += (size + 15) & ~15
            uc.reg_write(UC_X86_REG_RAX, pointer)
        elif address == resume:
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_code)
    stack = 0x50018000
    machine.reg_write(UC_X86_REG_RSP, stack)
    machine.reg_write(UC_X86_REG_R14, client)
    machine.reg_write(UC_X86_REG_R12, 0)
    machine.emu_start(stub, 0, count=100000)
    cap, pointer, length = struct.unpack("<QQQ", machine.mem_read(chat, 24))
    name_cap, name_pointer, name_length = struct.unpack(
        "<QQQ", machine.mem_read(chat + 0x18, 24))
    assert cap == length and name_cap == name_length
    return {
        "name": bytes(machine.mem_read(name_pointer, name_length)),
        "text": bytes(machine.mem_read(pointer, length)),
        "selector": bytes(machine.mem_read(chat + 0x38, 3)),
        "allocs": allocs,
    }


def _cases():
    return [
        # (label, line, style, fail_at)
        ("own gold", "WireGuest \u00bb hello from remote", 1, None),
        ("other plain", "WireGuest \u00bb hello from remote", 0, None),
        ("pebble", "CHEATS \u00bb unknown cheat command: .s", 2, None),
        ("pebble short", "A \u00bb x", 2, None),
        ("pebble empty text", "Enjoy your time here :) \u00bb ", 2, None),
        ("sentinel 3", "\ue0003BlueGuest \u00bb hello", 2, None),
        ("sentinel 4 empty", "\ue0004Enjoy your time here :) \u00bb ", 2, None),
        ("sentinel out of range", "\ue0007X \u00bb y", 2, None),
        ("plain short", "A \u00bb hi", 0, None),
        ("no separator", "plain message with no marker", 0, None),
        ("too short", "abc", 0, None),
        ("empty line", "", 0, None),
        ("empty name", " \u00bb hello", 0, None),
        ("second separator", "A \u00bb B \u00bb C", 0, None),
        ("long strings", "LongName" + "X" * 200 + " \u00bb " + "y" * 600, 1, None),
        ("name alloc fails", "Name \u00bb text", 0, 0),
        ("text alloc fails", "Name \u00bb text", 0, 1),
        ("empty name alloc fails", "Enjoy \u00bb ", 2, 0),
    ]


def _cases_2103():
    prepared = []
    for label, line, style, fail_at in _cases():
        prepared.append((f"{label} @base", line, style, fail_at, False))
        prepared.append((f"{label} @reloc", line, style, fail_at, True))
    return prepared


# --------------------------------------------------------------------------- #
# Build 2301
# --------------------------------------------------------------------------- #

def _assembly_2301(line, style, fail_at=None, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_R12,
                                  UC_X86_REG_R14, UC_X86_REG_RCX,
                                  UC_X86_REG_RSP)

    delta = RELOC_DELTA if relocated else 0
    stub = 0x142ED5350 + delta
    extra = 0x142ED5740 + delta
    # The stub's allocator triple (see styled_chat_1207): C60 HeapAlloc,
    # C70 HeapFree, C80 HeapReAlloc.
    alloc = 0x141AE8C60 + delta
    dealloc = 0x141AE8C70 + delta
    resume = 0x14038DD50 + delta
    text_bytes = line.encode()
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for base, size in ((stub & ~0xFFF, 0x2000), (alloc & ~0xFFF, 0x2000),
                       (resume & ~0xFFF, 0x2000),
                       (0x30000000, 0x10000), (0x50000000, 0x20000)):
        map_memory(machine, base, size)
    machine.mem_write(stub, bridge._make_stub_2301())
    machine.mem_write(extra, bridge._make_stub_extra_2301())
    machine.mem_write(alloc, b"\xc3")
    machine.mem_write(dealloc, b"\xc3")
    machine.mem_write(resume, b"\xc3")

    client = 0x50000000
    chat = 0x30001000
    machine.mem_write(client + 0x192C8, struct.pack("<Q", chat))
    machine.mem_write(client + 0x192C0, struct.pack("<Q", 4))
    machine.mem_write(client + 0x192D0, struct.pack("<Q", 0))
    old_text = 0x30002000
    old_name = 0x30008000
    machine.mem_write(old_text, text_bytes)
    machine.mem_write(old_name, b"oldname")
    machine.mem_write(chat, struct.pack("<QQQ", len(text_bytes), old_text,
                                        len(text_bytes)))
    machine.mem_write(chat + 0x18, struct.pack("<QQQ", 7, old_name, 7))
    machine.mem_write(chat + 0x38, bytes([0, style, 0]))
    heap = [0x50006000]
    allocs = []

    def on_code(uc, address, _size, _userdata):
        if address == alloc:
            size = uc.reg_read(UC_X86_REG_RCX)
            allocs.append(size)
            if fail_at is not None and len(allocs) - 1 == fail_at:
                uc.reg_write(UC_X86_REG_RAX, 0)
                return
            pointer = heap[0]
            heap[0] += (size + 15) & ~15
            uc.reg_write(UC_X86_REG_RAX, pointer)
        elif address == resume:
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_code)
    stack = 0x50018000
    machine.reg_write(UC_X86_REG_RSP, stack)
    machine.reg_write(UC_X86_REG_R14, client)
    machine.reg_write(UC_X86_REG_R12, 0)
    machine.emu_start(stub, 0, count=100000)
    cap, pointer, length = struct.unpack("<QQQ", machine.mem_read(chat, 24))
    name_cap, name_pointer, name_length = struct.unpack(
        "<QQQ", machine.mem_read(chat + 0x18, 24))
    assert cap == length and name_cap == name_length
    return {
        "name": bytes(machine.mem_read(name_pointer, name_length)),
        "text": bytes(machine.mem_read(pointer, length)),
        "selector": bytes(machine.mem_read(chat + 0x38, 3)),
        "allocs": allocs,
    }


def _native_2301(dll):
    return _native_runner(dll, "0x14038DD46", "e855762902", 0x1000,
                          build="2301")


def _cases_2301():
    prepared = []
    for label, line, style, fail_at in _cases():
        prepared.append((f"{label} @base", line, style, fail_at, False))
        prepared.append((f"{label} @reloc", line, style, fail_at, True))
    return prepared


def _addresses_assembly():
    """The 2301 allocator triple from the Python table (+ the documented realloc)."""
    from mods.clientside.src import styled_chat_1207 as table
    return {"alloc": table._2301["ALLOC"],
            "dealloc": table._2301["DEALLOC"],
            "realloc": 0x141AE8C80}


def _addresses_native(dll):
    lib = ctypes.WinDLL(str(dll))

    def read(name):
        return ctypes.cast(getattr(lib, name),
                           ctypes.POINTER(ctypes.c_uint64))[0]

    def run():
        return {"alloc": read("PEBBLE_STYLED_ALLOC_VA_2301"),
                "dealloc": read("PEBBLE_STYLED_DEALLOC_VA_2301"),
                "realloc": read("PEBBLE_STYLED_REALLOC_VA_2301")}
    return run


# --------------------------------------------------------------------------- #
# Build 2801
# --------------------------------------------------------------------------- #

def _assembly_2801(line, style, fail_at=None, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_R12,
                                  UC_X86_REG_R14, UC_X86_REG_RCX,
                                  UC_X86_REG_RSP)

    delta = RELOC_DELTA if relocated else 0
    stub = 0x1437453C8 + delta
    extra = 0x1437457B8 + delta
    # The 2801 allocator triple (see styled_chat_1207): 0x14228F830 alloc,
    # 0x14228F840 dealloc, 0x14228F850 realloc.
    alloc = 0x14228F830 + delta
    dealloc = 0x14228F840 + delta
    resume = 0x1404344D0 + delta
    text_bytes = line.encode()
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for base, size in ((stub & ~0xFFF, 0x2000), (alloc & ~0xFFF, 0x2000),
                       (resume & ~0xFFF, 0x2000),
                       (0x30000000, 0x10000), (0x50000000, 0x20000)):
        map_memory(machine, base, size)
    machine.mem_write(stub, bridge._make_stub_2801())
    machine.mem_write(extra, bridge._make_stub_extra_2801())
    machine.mem_write(alloc, b"\xc3")
    machine.mem_write(dealloc, b"\xc3")
    machine.mem_write(resume, b"\xc3")

    client = 0x50000000
    chat = 0x30001000
    machine.mem_write(client + 0x1A978, struct.pack("<Q", chat))
    machine.mem_write(client + 0x1A970, struct.pack("<Q", 4))
    machine.mem_write(client + 0x1A980, struct.pack("<Q", 0))
    old_text = 0x30002000
    old_name = 0x30008000
    machine.mem_write(old_text, text_bytes)
    machine.mem_write(old_name, b"oldname")
    machine.mem_write(chat, struct.pack("<QQQ", len(text_bytes), old_text,
                                        len(text_bytes)))
    machine.mem_write(chat + 0x18, struct.pack("<QQQ", 7, old_name, 7))
    machine.mem_write(chat + 0x38, bytes([0, style, 0]))
    heap = [0x50006000]
    allocs = []

    def on_code(uc, address, _size, _userdata):
        if address == alloc:
            size = uc.reg_read(UC_X86_REG_RCX)
            allocs.append(size)
            if fail_at is not None and len(allocs) - 1 == fail_at:
                uc.reg_write(UC_X86_REG_RAX, 0)
                return
            pointer = heap[0]
            heap[0] += (size + 15) & ~15
            uc.reg_write(UC_X86_REG_RAX, pointer)
        elif address == resume:
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_code)
    stack = 0x50018000
    machine.reg_write(UC_X86_REG_RSP, stack)
    machine.reg_write(UC_X86_REG_R14, client)
    machine.reg_write(UC_X86_REG_R12, 0)
    machine.emu_start(stub, 0, count=100000)
    cap, pointer, length = struct.unpack("<QQQ", machine.mem_read(chat, 24))
    name_cap, name_pointer, name_length = struct.unpack(
        "<QQQ", machine.mem_read(chat + 0x18, 24))
    assert cap == length and name_cap == name_length
    return {
        "name": bytes(machine.mem_read(name_pointer, name_length)),
        "text": bytes(machine.mem_read(pointer, length)),
        "selector": bytes(machine.mem_read(chat + 0x38, 3)),
        "allocs": allocs,
    }


def _native_2801(dll):
    return _native_runner(dll, "0x1404344C6", "e8557a9902", 0x1000,
                          build="2801")


def _cases_2801():
    prepared = []
    for label, line, style, fail_at in _cases():
        prepared.append((f"{label} @base", line, style, fail_at, False))
        prepared.append((f"{label} @reloc", line, style, fail_at, True))
    return prepared


def _addresses_assembly_2801():
    """The 2801 allocator triple from the Python table (+ the documented realloc)."""
    from mods.clientside.src import styled_chat_1207 as table
    return {"alloc": table._2801["ALLOC"],
            "dealloc": table._2801["DEALLOC"],
            "realloc": 0x14228F850}


def _addresses_native_2801(dll):
    lib = ctypes.WinDLL(str(dll))

    def read(name):
        return ctypes.cast(getattr(lib, name),
                           ctypes.POINTER(ctypes.c_uint64))[0]

    def run():
        return {"alloc": read("PEBBLE_STYLED_ALLOC_VA_2801"),
                "dealloc": read("PEBBLE_STYLED_DEALLOC_VA_2801"),
                "realloc": read("PEBBLE_STYLED_REALLOC_VA_2801")}
    return run


HOOKS = {
    HOOK_ID: {
        "manifest_id": HOOK_ID,
        "cases": _cases(),
        "assembly": _assembly,
        "native": _native,
        "compare": ("name", "text", "selector", "allocs"),
    },
    "styled_chat_format.format@2103": {
        "cases": _cases_2103(),
        "assembly": _assembly_2103,
        "native": _native_2103,
        "compare": ("name", "text", "selector", "allocs"),
    },
    "styled_chat_format.format@2301": {
        "cases": _cases_2301(),
        "assembly": _assembly_2301,
        "native": _native_2301,
        "compare": ("name", "text", "selector", "allocs"),
    },
    "styled_chat_format.addresses@2301": {
        "cases": [("allocator triple",)],
        "assembly": lambda: _addresses_assembly(),
        "native": _addresses_native,
        "compare": ("alloc", "dealloc", "realloc"),
    },
    "styled_chat_format.format@2801": {
        "cases": _cases_2801(),
        "assembly": _assembly_2801,
        "native": _native_2801,
        "compare": ("name", "text", "selector", "allocs"),
    },
    "styled_chat_format.addresses@2801": {
        "cases": [("allocator triple",)],
        "assembly": lambda: _addresses_assembly_2801(),
        "native": _addresses_native_2801,
        "compare": ("alloc", "dealloc", "realloc"),
    },
}

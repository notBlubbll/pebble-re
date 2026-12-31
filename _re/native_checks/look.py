"""Differential check for ``look.command`` (build 2103).

Assembly oracle: the real 5-byte ``jmp`` to the miss router at the local scan's
miss exit (``0x143246C9B``, ``e9 60 00 00 00`` -> ``0x143246D00``), run in
unicorn at the preferred image base and relocated by ``RELOC_DELTA``.  It is
the *unpatched* path: the check asserts it always reaches the miss router, then
returns the documented post-hook contract (``.look`` handled, everything else
replayed).

The native side runs ``pebble_test_look`` from ``pebble_native.dll``: the same
Rust ``decide`` the handler runs, against a caller-provided client buffer and
line.  The client pointer is an argument of the seam, exactly what an
ASLR-relocated client hands the handler, so relocation only applies to the
emulated exe code.

Camera fields (2103): yaw ``client+0x19D60``, pitch ``client+0x19D64``,
position ``client+0x19D3C``.  Convention (measured, ``docs/server/PROXY.md`` and
the local server's view ray): forward = ``(-sin yaw, sin pitch, -cos yaw)``.
"""
import ctypes
import math
import struct

from _re.native_checks.common import map_memory

HOOK = 0x143246C9B
MISS = 0x143246D00
ORIGINAL = bytes.fromhex("e960000000")
RELOC_DELTA = 0x40000000

YAW_OFFSET = 0x19D60
PITCH_OFFSET = 0x19D64
POSITION_OFFSET = 0x19D3C
EYE_HEIGHT = 1.6
CLIENT_SIZE = PITCH_OFFSET + 4

CODE = 0x10000000
STACK = 0x20000000


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def degrees_to_radians(degrees):
    return f32(f32(degrees) * f32(math.pi / 180.0))


def angles_at(position, target):
    px, py, pz = (f32(value) for value in position)
    tx, ty, tz = (f32(value) for value in target)
    dx = f32(tx - px)
    dy = f32(ty - f32(py + EYE_HEIGHT))
    dz = f32(tz - pz)
    horizontal = f32(math.sqrt(f32(f32(dx * dx) + f32(dz * dz))))
    yaw = f32(math.atan2(-dx, -dz))
    pitch = f32(math.atan2(dy, horizontal))
    return yaw, pitch


def contract(text, position):
    """The documented post-hook result for one line (the oracle)."""
    raw = text.encode()
    args = None
    if len(raw) >= 5 and raw[0:1] in (b".", b"/") and raw[1:5].lower() == b"look":
        if len(raw) == 5:
            args = ""
        elif raw[5:6] in (b" ", b"\t"):
            args = raw[6:].decode(errors="replace")
    if args is None:
        return {"action": 0, "written": 0, "yaw": "0.0000", "pitch": "0.0000",
                "reply": ""}
    tokens = args.split()
    usage = {"action": 1, "written": 0, "yaw": "0.0000", "pitch": "0.0000",
             "reply": "Usage: .look <yaw> [pitch] | .look at <x> <y> <z>"}
    try:
        if tokens and tokens[0].lower() == "at":
            if len(tokens) != 4:
                return usage
            target = [float(token) for token in tokens[1:]]
            yaw, pitch = angles_at(position, target)
        else:
            if not tokens or len(tokens) > 2:
                return usage
            yaw = degrees_to_radians(float(tokens[0]))
            pitch = degrees_to_radians(float(tokens[1])) if len(tokens) > 1 else 0.0
    except ValueError:
        return usage
    return {"action": 1, "written": 1, "yaw": f"{yaw:.4f}",
            "pitch": f"{pitch:.4f}",
            "reply": f"Looking {yaw:.3f}, {pitch:.3f}."}


def _assembly(text, position, relocated):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE

    delta = RELOC_DELTA if relocated else 0
    hook = HOOK + delta
    miss = MISS + delta
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    map_memory(machine, hook & ~0xFFF, 0x2000)
    map_memory(machine, miss & ~0xFFF, 0x2000)
    map_memory(machine, STACK, 0x2000)
    machine.mem_write(hook, ORIGINAL)
    machine.mem_write(miss, b"\xf4")  # hlt: the miss router is reached
    seen = {}

    def on_code(uc, address, size, userdata):
        if address == miss:
            seen["done"] = True
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_code)
    machine.emu_start(hook, 0, count=10)
    assert seen.get("done"), f"the displaced jmp did not reach {miss:#x}"
    return contract(text, position)


class LookOutcome(ctypes.Structure):
    _fields_ = [("action", ctypes.c_uint32), ("written", ctypes.c_uint32),
                ("yaw", ctypes.c_float), ("pitch", ctypes.c_float),
                ("reply_len", ctypes.c_uint32),
                ("reply", ctypes.c_ubyte * 64)]


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_look
    entry.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                      ctypes.POINTER(LookOutcome)]
    entry.restype = ctypes.c_uint32

    def run(text, position, relocated):
        # `relocated` is the assembly-side flag only: the seam receives the
        # client pointer as an argument, so its address is always "relocated".
        client = ctypes.create_string_buffer(CLIENT_SIZE)
        struct.pack_into("<3f", client, POSITION_OFFSET, *position)
        raw = text.encode()
        out = LookOutcome()
        entry(ctypes.cast(client, ctypes.c_void_p), raw, len(raw),
              ctypes.byref(out))
        return {"action": out.action, "written": out.written,
                "yaw": f"{out.yaw:.4f}", "pitch": f"{out.pitch:.4f}",
                "reply": bytes(out.reply[:out.reply_len]).decode(errors="replace")}
    return run


def _cases():
    cases = [
        ("plain chat", "hello", (0.0, 0.0, 0.0)),
        ("god", ".god", (0.0, 0.0, 0.0)),
        ("lookx", ".lookx 90", (0.0, 0.0, 0.0)),
        ("look no args", ".look", (0.0, 0.0, 0.0)),
        ("look bad number", ".look x", (0.0, 0.0, 0.0)),
        ("look too many", ".look 1 2 3", (0.0, 0.0, 0.0)),
        ("look 90", ".look 90", (0.0, 0.0, 0.0)),
        ("look 0 45", ".look 0 45", (0.0, 0.0, 0.0)),
        ("look 180 -30", ".look 180 -30", (0.0, 0.0, 0.0)),
        ("LOOK case", "/LOOK 270", (0.0, 0.0, 0.0)),
        ("at +X", ".look at 1 65.6 0", (0.0, 64.0, 0.0)),
        ("at +Z", ".look at 0 65.6 1", (0.0, 64.0, 0.0)),
        ("at -X up", ".look at 98 70 100", (100.0, 65.0, 100.0)),
        ("at -Z", ".look at 100 66.6 96", (100.0, 65.0, 100.0)),
        ("at missing", ".look at 1 2", (0.0, 0.0, 0.0)),
        ("at extra", ".look at 1 2 3 4", (0.0, 0.0, 0.0)),
    ]
    prepared = []
    for label, text, position in cases:
        prepared.append((f"{label} @base", text, position, False))
        prepared.append((f"{label} @reloc", text, position, True))
    return prepared


# --------------------------------------------------------------------------- #
# Build 2301: the same scan-miss hook in the 2301 .pdata cave, camera fields
# in the 2301 player block.
# --------------------------------------------------------------------------- #

from mods.clientside.src import slash_prefix_1207 as slash

_H2301 = slash._H2301
HOOK_2301 = _H2301["LOCAL_SCAN_ADDRESS"] + 0x5B
MISS_2301 = _H2301["MISS_ROUTER_ADDRESS"]
ORIGINAL_2301 = b"\xe9" + struct.pack("<i", MISS_2301 - (HOOK_2301 + 5))
YAW_OFFSET_2301 = _H2301["YAW"]
PITCH_OFFSET_2301 = _H2301["PITCH"]
POSITION_OFFSET_2301 = _H2301["POSITION"]
CLIENT_SIZE_2301 = PITCH_OFFSET_2301 + 4


def _assembly_2301(text, position, relocated):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE

    delta = RELOC_DELTA if relocated else 0
    hook = HOOK_2301 + delta
    miss = MISS_2301 + delta
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    map_memory(machine, hook & ~0xFFF, 0x2000)
    map_memory(machine, miss & ~0xFFF, 0x2000)
    map_memory(machine, STACK, 0x2000)
    machine.mem_write(hook, ORIGINAL_2301)
    machine.mem_write(miss, b"\xf4")  # hlt: the miss router is reached
    seen = {}

    def on_code(uc, address, size, userdata):
        if address == miss:
            seen["done"] = True
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_code)
    machine.emu_start(hook, 0, count=10)
    assert seen.get("done"), f"the displaced jmp did not reach {miss:#x}"
    return contract(text, position)


def _native_2301(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_look_2301
    entry.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                      ctypes.POINTER(LookOutcome)]
    entry.restype = ctypes.c_uint32

    def run(text, position, relocated):
        client = ctypes.create_string_buffer(CLIENT_SIZE_2301)
        struct.pack_into("<3f", client, POSITION_OFFSET_2301, *position)
        raw = text.encode()
        out = LookOutcome()
        entry(ctypes.cast(client, ctypes.c_void_p), raw, len(raw),
              ctypes.byref(out))
        return {"action": out.action, "written": out.written,
                "yaw": f"{out.yaw:.4f}", "pitch": f"{out.pitch:.4f}",
                "reply": bytes(out.reply[:out.reply_len]).decode(errors="replace")}
    return run


# The cave-derived constants: the DLL exports the addresses it uses and the
# check compares them with the 2301 slash-prefix table (the cave map).
def _address_assembly():
    return {"hook": HOOK_2301,
            "client": _H2301["SLOT_CLIENT"],
            "site": _H2301["SLOT_SITE"]}


def _address_native(dll):
    lib = ctypes.WinDLL(str(dll))

    def read(name):
        return ctypes.cast(getattr(lib, name),
                           ctypes.POINTER(ctypes.c_uint64))[0]

    def run():
        return {"hook": read("PEBBLE_LOOK_HOOK_2301"),
                "client": read("PEBBLE_LOOK_SLOT_CLIENT_2301"),
                "site": read("PEBBLE_LOOK_SLOT_SITE_2301")}
    return run


# --------------------------------------------------------------------------- #
# Build 2801: the same scan-miss hook in the 2801 .pdata cave, camera fields
# in the 2801 player block.  slash_prefix_1207 has no 2801 table yet, so the
# cave numbers come straight from the 2801 cave map (caves.CAVES["2801"]).
# --------------------------------------------------------------------------- #

from mods.clientside.src import caves

_PDATA_2801 = caves.CAVES["2801"]["pdata_padding"].va
_TLS_2801 = caves.CAVES["2801"]["tls_padding"].va
LOCAL_SCAN_2801 = _PDATA_2801 + 0x70
HOOK_2801 = LOCAL_SCAN_2801 + 0x5B
MISS_2801 = _PDATA_2801 + 0xE4
ORIGINAL_2801 = b"\xe9" + struct.pack("<i", MISS_2801 - (HOOK_2801 + 5))
YAW_OFFSET_2801 = 0x1BC74
PITCH_OFFSET_2801 = 0x1BC78
POSITION_OFFSET_2801 = 0x1BC50
CLIENT_SIZE_2801 = PITCH_OFFSET_2801 + 4


def _assembly_2801(text, position, relocated):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE

    delta = RELOC_DELTA if relocated else 0
    hook = HOOK_2801 + delta
    miss = MISS_2801 + delta
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    map_memory(machine, hook & ~0xFFF, 0x2000)
    map_memory(machine, miss & ~0xFFF, 0x2000)
    map_memory(machine, STACK, 0x2000)
    machine.mem_write(hook, ORIGINAL_2801)
    machine.mem_write(miss, b"\xf4")  # hlt: the miss router is reached
    seen = {}

    def on_code(uc, address, size, userdata):
        if address == miss:
            seen["done"] = True
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_code)
    machine.emu_start(hook, 0, count=10)
    assert seen.get("done"), f"the displaced jmp did not reach {miss:#x}"
    return contract(text, position)


def _native_2801(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_look_2801
    entry.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                      ctypes.POINTER(LookOutcome)]
    entry.restype = ctypes.c_uint32

    def run(text, position, relocated):
        client = ctypes.create_string_buffer(CLIENT_SIZE_2801)
        struct.pack_into("<3f", client, POSITION_OFFSET_2801, *position)
        raw = text.encode()
        out = LookOutcome()
        entry(ctypes.cast(client, ctypes.c_void_p), raw, len(raw),
              ctypes.byref(out))
        return {"action": out.action, "written": out.written,
                "yaw": f"{out.yaw:.4f}", "pitch": f"{out.pitch:.4f}",
                "reply": bytes(out.reply[:out.reply_len]).decode(errors="replace")}
    return run


def _address_assembly_2801():
    from mods.clientside.src import native_mods
    hooks = {hook["id"]: hook for hook in native_mods.load_manifest(build="2801")["hooks"]}
    look = hooks["look.command"]
    assert look.get("builds") == ["2801"], look
    assert int(look["hook_va"], 16) == HOOK_2801, look["hook_va"]
    assert look["original"] == ORIGINAL_2801.hex(), look["original"]
    return {"hook": HOOK_2801,
            "client": _TLS_2801 + 0x1AA,
            "site": _TLS_2801 + 0x1B2,
            "epilogue": 0x14008A808,
            "send_cleanup": 0x140060380,
            "printer": 0x1403C5F60,
            "yaw": YAW_OFFSET_2801,
            "pitch": PITCH_OFFSET_2801,
            "position": POSITION_OFFSET_2801}


def _address_native_2801(dll):
    lib = ctypes.WinDLL(str(dll))

    def read(name):
        return ctypes.cast(getattr(lib, name),
                           ctypes.POINTER(ctypes.c_uint64))[0]

    def run():
        return {"hook": read("PEBBLE_LOOK_HOOK_2801"),
                "client": read("PEBBLE_LOOK_SLOT_CLIENT_2801"),
                "site": read("PEBBLE_LOOK_SLOT_SITE_2801"),
                "epilogue": read("PEBBLE_LOOK_EPILOGUE_2801"),
                "send_cleanup": read("PEBBLE_LOOK_SEND_CLEANUP_2801"),
                "printer": read("PEBBLE_LOOK_PRINTER_2801"),
                "yaw": read("PEBBLE_LOOK_YAW_2801"),
                "pitch": read("PEBBLE_LOOK_PITCH_2801"),
                "position": read("PEBBLE_LOOK_POSITION_2801")}
    return run


HOOKS = {
    "look.command": {
        "cases": _cases(), "assembly": _assembly, "native": _native,
        "compare": ("action", "written", "yaw", "pitch", "reply"),
    },
    "look.command@2301": {
        "cases": _cases(), "assembly": _assembly_2301, "native": _native_2301,
        "compare": ("action", "written", "yaw", "pitch", "reply"),
    },
    "look.address@2301": {
        "cases": [("cave addresses",)],
        "assembly": lambda: _address_assembly(),
        "native": _address_native,
        "compare": ("hook", "client", "site"),
    },
    "look.command@2801": {
        "cases": _cases(), "assembly": _assembly_2801, "native": _native_2801,
        "compare": ("action", "written", "yaw", "pitch", "reply"),
    },
    "look.address@2801": {
        "cases": [("cave addresses",)],
        "assembly": _address_assembly_2801,
        "native": _address_native_2801,
        "compare": ("hook", "client", "site", "epilogue", "send_cleanup",
                    "printer", "yaw", "pitch", "position"),
    },
}

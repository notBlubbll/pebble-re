"""Check for ``glyph_probe.gradient``, ``glyph_probe.drawer`` and ``glyph_probe.quad`` (build 2301).

``glyph_probe`` is a diagnostic with no assembly stub: it records what the
game's text pipeline does and changes nothing.  The oracle is the ring
protocol, computed here in Python:

* every event (a metrics record or a glyph quad) becomes one 32-byte entry
  with a global sequence number written last;
* the kind (1 gradient, 2 drawer, 3 quad) is the top byte of the first
  word; a metrics entry then carries the code point, the advance bits,
  ``w | h << 16``, the two bearing bits and the font slot; a quad entry
  carries the atlas page, x0, y0, x1, y1 and a zero;
* an entry at ``index`` is live when ``seq != 0``, ``(seq - 1) & mask`` is
  that index and ``seq`` lies in ``(head - RING_ENTRIES, head]`` - so the
  ring wraps and old entries expire by their own sequence number.

The native side runs the DLL's own seams (``pebble_test_glyph_probe_*``):
the same ``push`` the handlers call, read back with the same validity rule.
``glyph_probe.addresses@2301`` ties the three hook sites to the manifest and
to the bytes in the 2301 executable, including the target of each call.
"""
import ctypes
import struct

from mods.clientside.src import builds, native_mods

GRADIENT_HOOK_ID = "glyph_probe.gradient"
DRAWER_HOOK_ID = "glyph_probe.drawer"
QUAD_HOOK_ID = "glyph_probe.quad"
RING_ENTRIES = 16384
RING_VERSION = 1
TAG_GRADIENT = 1
TAG_DRAWER = 2
TAG_QUAD = 3
METRICS_FN_VA = 0x140C874B0
QUAD_FN_VA = 0x140D35950
GRADIENT_HOOK_VA = 0x140C8D89F
DRAWER_HOOK_VA = 0x140D2C310
QUAD_HOOK_VA = 0x140D2C4D0
GRADIENT_ORIGINAL = "e80c9cffff"
DRAWER_ORIGINAL = "e89bb1f5ff"
QUAD_ORIGINAL = "e87b940000"


def bits(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


# An event is ("m", kind, slot, cp, adv, w, h, bx, by) or ("q", page, x0, y0, x1, y1).
def m(kind, slot, cp, adv, w, h, bx, by):
    return ("m", kind, slot, cp, adv, w, h, bx, by)


def q(page, x0, y0, x1, y1):
    return ("q", page, bits(x0), bits(y0), bits(x1), bits(y1))


# What one gradient-printer character produces in the ring: the drawer measures
# and draws the shadow, measures and draws the fill, then the printer measures
# for its pen.  Numbers stand in for the game's (the protocol is what is
# checked).
def glyph(cp):
    return [m(TAG_DRAWER, 0, cp, 1000, 4, 9, 1, -2), q(0xFFFE, 101.0, 40.0, 105.0, 49.0),
            m(TAG_DRAWER, 0, cp, 1000, 4, 9, 1, -2), q(0xFFFE, 100.0, 39.0, 104.0, 48.0),
            m(TAG_GRADIENT, 0, cp, 1000, 4, 9, 1, -2)]


SMILEY = glyph(0x3A) + glyph(0x29)
# (label, events, indices to read back)
CASES = [
    ("nothing recorded", [], [0, 1]),
    ("the smiley in the gradient", SMILEY, list(range(10))),
    ("slot and kind stay apart", [m(TAG_GRADIENT, 3, 0x65, 7, 8, 9, 10, 11),
                                  m(TAG_DRAWER, 0, 0x65, 7, 8, 9, 10, 11)], [0, 1]),
    ("the ring wraps", [m(TAG_DRAWER, 0, index, index, 1, 1, 0, 0)
                        for index in range(RING_ENTRIES + 3)],
     [0, 1, 2, 3, RING_ENTRIES - 1]),
]


def _entry(seq, tag, a, b, c, d, e, f):
    return (seq, (tag << 24) | (a & 0xFFFFFF), b, c, d, e, f)


def _expected_record(events, indices):
    slots = {}
    for seq, event in enumerate(events, start=1):
        index = (seq - 1) & (RING_ENTRIES - 1)
        if event[0] == "m":
            _, kind, slot, cp, adv, w, h, bx, by = event
            slots[index] = _entry(seq, kind, cp, adv & 0xFFFFFFFF, (w & 0xFFFF) | (h << 16),
                                  bx & 0xFFFFFFFF, by & 0xFFFFFFFF, slot & 0xFFFFFFFF)
        else:
            _, page, x0, y0, x1, y1 = event
            slots[index] = _entry(seq, TAG_QUAD, page, x0, y0, x1, y1, 0)
    head = len(events)
    entries, valid = [], []
    for index in indices:
        entry = slots.get(index)
        live = (entry is not None and entry[0] != 0 and entry[0] <= head
                and entry[0] + RING_ENTRIES > head)
        entries.append(entry if live else None)
        valid.append(int(live))
    return {"head": head, "info": (RING_ENTRIES, RING_VERSION, head),
            "entries": tuple(entries), "valid": tuple(valid)}


class EntryC(ctypes.Structure):
    _fields_ = [("seq", ctypes.c_uint64), ("a", ctypes.c_uint32), ("b", ctypes.c_uint32),
                ("c", ctypes.c_uint32), ("d", ctypes.c_uint32), ("e", ctypes.c_uint32),
                ("f", ctypes.c_uint32)]


def _native_record(dll):
    lib = ctypes.WinDLL(str(dll))
    u32, u64 = ctypes.c_uint32, ctypes.c_uint64
    assert ctypes.sizeof(EntryC) == 32
    lib.pebble_test_glyph_probe_reset.restype = None
    metrics = lib.pebble_test_glyph_probe_metrics
    metrics.argtypes, metrics.restype = [u32] * 8, None
    quad = lib.pebble_test_glyph_probe_quad
    quad.argtypes, quad.restype = [u32] * 5, None
    read = lib.pebble_test_glyph_probe_read
    read.argtypes, read.restype = [u64, ctypes.POINTER(EntryC)], u32
    info = lib.pebble_test_glyph_probe_info
    info.argtypes, info.restype = [ctypes.POINTER(u64)], None

    def run(events, indices):
        lib.pebble_test_glyph_probe_reset()
        for event in events:
            if event[0] == "m":
                metrics(*[value & 0xFFFFFFFF for value in event[1:]])
            else:
                quad(*[value & 0xFFFFFFFF for value in event[1:]])
        head = (u64 * 3)()
        info(head)
        entries, valid = [], []
        for index in indices:
            out = EntryC()
            live = read(index, ctypes.byref(out))
            entries.append(tuple([out.seq, out.a, out.b, out.c, out.d, out.e, out.f])
                          if live else None)
            valid.append(live)
        return {"head": head[2], "info": tuple(head), "entries": tuple(entries),
                "valid": tuple(valid)}

    return run


# --------------------------------------------------------------------------- #
# The hook sites: Rust constants, manifest and the 2301 executable agree.
# --------------------------------------------------------------------------- #

def _exe_reader():
    exe = builds.by_id("2301").find_exe()
    assert exe is not None, "the 2301 executable is not installed"
    import pefile
    pe = pefile.PE(str(exe), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase

    def read(va, length):
        with open(exe, "rb") as handle:
            handle.seek(pe.get_offset_from_rva(va - base))
            return handle.read(length)

    return read


SITES = (
    # hook id, hook va, original bytes, resume va, the callee, the Rust export
    (GRADIENT_HOOK_ID, GRADIENT_HOOK_VA, GRADIENT_ORIGINAL, "gradient"),
    (DRAWER_HOOK_ID, DRAWER_HOOK_VA, DRAWER_ORIGINAL, "drawer"),
    (QUAD_HOOK_ID, QUAD_HOOK_VA, QUAD_ORIGINAL, "quad"),
)


def _expected_addresses():
    hooks = {hook["id"]: hook for hook in native_mods.load_manifest(build="2301")["hooks"]}
    read = _exe_reader()
    out = {"metrics_fn": METRICS_FN_VA, "quad_fn": QUAD_FN_VA}
    for hook_id, expected_va, expected_original, prefix in SITES:
        hook = hooks[hook_id]
        assert hook["entry"] == "call", hook_id
        assert hook.get("builds") == ["2301"], hook_id
        assert hook.get("explicit_only") is True, hook_id
        assert hook.get("exclude_patches") == [], hook_id
        va = int(hook["hook_va"], 16)
        assert va == expected_va, f"{hook_id}: {va:#x}"
        assert hook["original"] == expected_original, hook_id
        raw = read(va, 5)
        assert raw.hex() == hook["original"], f"exe has {raw.hex()}, manifest {hook['original']}"
        assert raw[0] == 0xE8, f"{hook_id}: not a call"
        assert int(hook["resume_va"], 16) == va + 5, hook_id
        callee = va + 5 + struct.unpack_from("<i", raw, 1)[0]
        assert callee == (QUAD_FN_VA if prefix == "quad" else METRICS_FN_VA), hook_id
        out[f"{prefix}_hook"] = va
    return out


def _native_addresses(dll):
    lib = ctypes.WinDLL(str(dll))

    def read64(name):
        return ctypes.cast(getattr(lib, name), ctypes.POINTER(ctypes.c_uint64))[0]

    def run():
        for name in ("PEBBLE_TRAMP_GLYPH_PROBE_GRADIENT", "PEBBLE_TRAMP_GLYPH_PROBE_DRAWER",
                     "PEBBLE_TRAMP_GLYPH_PROBE_QUAD"):
            assert read64(name) != 0, f"{name} is null"
        assert read64("PEBBLE_GLYPH_PROBE_RING") != 0, "the ring is null"
        assert read64("PEBBLE_GLYPH_PROBE_ENTRIES") == RING_ENTRIES
        assert read64("PEBBLE_GLYPH_PROBE_VERSION") == RING_VERSION
        return {
            "metrics_fn": read64("PEBBLE_GLYPH_PROBE_METRICS_VA_2301"),
            "quad_fn": read64("PEBBLE_GLYPH_PROBE_QUAD_VA_2301"),
            "gradient_hook": read64("PEBBLE_GLYPH_PROBE_GRADIENT_HOOK_VA_2301"),
            "drawer_hook": read64("PEBBLE_GLYPH_PROBE_DRAWER_HOOK_VA_2301"),
            "quad_hook": read64("PEBBLE_GLYPH_PROBE_QUAD_HOOK_VA_2301"),
        }

    return run


HOOKS = {
    "glyph_probe.record@2301": {
        "cases": CASES,
        "expected": _expected_record,
        "native": _native_record,
        "compare": ("head", "info", "valid", "entries"),
    },
    "glyph_probe.addresses@2301": {
        "cases": [("hook sites and callees",)],
        "expected": lambda: _expected_addresses(),
        "native": _native_addresses,
        "compare": ("metrics_fn", "quad_fn", "gradient_hook", "drawer_hook", "quad_hook"),
    },
}

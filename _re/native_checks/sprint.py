"""Check for ``sprint.speed``, ``sprint.walk`` and ``sprint.fly`` (build 2301).

``sprint`` is a new native mod: it has no assembly stub to be 1:1 with. The
oracle is the documented rule, computed here in Python:

* the double tap - two press *starts* within 300 ms start a sprint, holding
  forward keeps it, the release ends it, a single press never sprints;
* the displayed Speed stat: "100 = 150, 200 = 250" - a sprint adds half the
  game's own speed on top of what the tick stores (``hub_speed`` doubles in
  the Hall): mode 0; mode 1 is +50 % of the stored speed (200 -> 300 in the
  Hall);
* the real movement: the walk target-speed constant (4.4 at 0x1426c29a8,
  ``xmm0``) and the fly dt constant (1/60 at 0x1426d55d0, ``xmm1``) are
  multiplied by ``PEBBLE_SPRINT_MOVE_FACTOR`` (f32, default 1.5) on a sprint
  tick; ``PEBBLE_SPRINT_FLY`` (default 1) gates the fly one and
  ``PEBBLE_SPRINT_ENABLED`` (default 1) gates both. Non-finite or negative
  factors fall back to 1.5.

The native side runs the DLL's own seams (``pebble_test_sprint_*``): the same
``observe_forward``, ``sprint_factor``, ``scale``, ``walk_speed`` and
``fly_dt`` the handlers call.

``sprint.addresses@2301`` ties the places each hook site is written down
together: the Rust constants (exported by the DLL), the manifest, and the
bytes in the 2301 executable (including the RIP-relative target and the xmm
register of each displaced load).
"""
import ctypes
import math
import struct

from mods.clientside.src import builds, native_mods

SPEED_HOOK_ID = "sprint.speed"
WALK_HOOK_ID = "sprint.walk"
FLY_HOOK_ID = "sprint.fly"
DOUBLE_TAP_MS = 300
HALL_REALM = 1
MODE_ADD = 0
MODE_TIMES = 1
DEFAULT_MOVE_FACTOR = 1.5
FORWARD_OFFSET = 0x3370
WALK_SPEED = 4.4
FLY_DT = struct.unpack("<f", struct.pack("<I", 0x3C888889))[0]
WALK_HOOK_VA = 0x140078301
WALK_RESUME_VA = 0x140078309
WALK_CONST_VA = 0x1426C29A8
WALK_ORIGINAL = "f30f10059fa66402"
FLY_HOOK_VA = 0x1403489CC
FLY_RESUME_VA = 0x1403489D4
FLY_CONST_VA = 0x1426D55D0
FLY_ORIGINAL = "f30f100dfccb3802"

# Build 2801 sites (the world tick 0x1403d5970..0x140413049, the walking
# function 0x140087f30..0x140089c6f and the speed function 0x1403c0040).
SPEED_HOOK_VA_2801 = 0x1403E6286
SPEED_RESUME_VA_2801 = 0x1403E628B
SPEED_FN_VA_2801 = 0x1403C0040
SPEED_STAT_OFFSET_2801 = 0x1BCF4
WALK_HOOK_VA_2801 = 0x1400897A5
WALK_RESUME_VA_2801 = 0x1400897AD
WALK_CONST_VA_2801 = 0x142E6BD28
WALK_ORIGINAL_2801 = "f30f10057b25de02"
FLY_HOOK_VA_2801 = 0x1403E852D
FLY_RESUME_VA_2801 = 0x1403E8535
FLY_CONST_VA_2801 = 0x142E82050
FLY_ORIGINAL_2801 = "f30f100d1b9ba902"
FORWARD_OFFSET_2801 = 0x10250
REALM_OFFSET_2801 = 0x40D0
COUNTER_COUNT = 12


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def bits(value):
    return struct.unpack("<I", struct.pack("<f", f32(value)))[0]


def hold(start, count, step=50):
    """Forward held from ``start`` for ``count`` observations."""
    return [(True, start + index * step) for index in range(count)]


DOUBLE_TAP = ([(False, 1_000), (True, 1_000), (True, 1_040), (False, 1_090),
               (True, 1_250), (True, 1_300)] + hold(2_000, 40))

# (label, observations, realm, mode, the game's own speed, the second float)
CASES = [
    # The double tap, in every realm and both modes, on the 100 scale.
    ("idle", [(False, 0), (False, 1_000), (False, 2_000)], 0, MODE_ADD, 100.0, 7.0),
    ("single press held", [(False, 0)] + hold(1_000, 80), 0, MODE_ADD, 100.0, 7.0),
    ("double tap", DOUBLE_TAP, 0, MODE_ADD, 100.0, 7.0),
    ("double tap in a dimension", DOUBLE_TAP, 2, MODE_ADD, 100.0, 7.0),
    ("double tap in the Hall", DOUBLE_TAP, HALL_REALM, MODE_ADD, 100.0, 7.0),
    ("double tap, mode times", DOUBLE_TAP, 0, MODE_TIMES, 100.0, 7.0),
    ("double tap, mode times, Hall", DOUBLE_TAP, HALL_REALM, MODE_TIMES, 100.0, 7.0),
    ("double tap, own speed 4.317", DOUBLE_TAP, 0, MODE_ADD, 4.317, 2.5),
    ("double tap, own speed 4.317, Hall", DOUBLE_TAP, HALL_REALM, MODE_ADD, 4.317, 2.5),
    ("double tap, realm not pinned", DOUBLE_TAP, 0xFFFF_FFFF, MODE_ADD, 100.0, 7.0),
    # The window runs between the press starts and excludes its own length.
    ("second press after 299 ms", [(True, 10_000), (False, 10_100), (True, 10_299)],
     0, MODE_ADD, 100.0, 7.0),
    ("second press after 300 ms", [(True, 10_000), (False, 10_100), (True, 10_300)],
     0, MODE_ADD, 100.0, 7.0),
    ("second press after 1 s", [(True, 10_000), (False, 10_100), (True, 11_100)],
     0, MODE_ADD, 100.0, 7.0),
    # The release ends it; a slow press does not restart it.
    ("release ends it", DOUBLE_TAP + [(False, 12_000)], 0, MODE_ADD, 100.0, 7.0),
    ("released then a slow press", DOUBLE_TAP + [(False, 12_000), (True, 12_500)],
     0, MODE_ADD, 100.0, 7.0),
    # 100 ms after the release, but a lifetime after the press start.
    ("press 100 ms after release", DOUBLE_TAP + [(False, 12_000), (True, 12_100)],
     0, MODE_ADD, 100.0, 7.0),
    ("triple tap", [(True, 0), (False, 50), (True, 200), (False, 300), (True, 450)],
     0, MODE_ADD, 100.0, 7.0),
    ("long hold is not a tap", [(True, 0)] + hold(100, 100, step=100)
     + [(False, 10_200), (True, 10_210)], 0, MODE_ADD, 100.0, 7.0),
    ("sprint again much later", [(True, 0), (False, 50), (True, 200), (False, 300),
                                 (True, 5_000), (False, 5_050), (True, 5_200)],
     0, MODE_ADD, 100.0, 7.0),
]


def model(events, realm, mode, base, second):
    """The rule, in Python: the speed handler's observation, factor and scaling."""
    held = False
    started = None
    sprinting = False
    presses = starts = 0
    for forward, now in events:
        if forward == held:
            continue
        held = forward
        if not forward:
            sprinting = False
            continue
        presses += 1
        again = started is not None and now - started < DOUBLE_TAP_MS
        starts += again
        started = now
        sprinting = again
    hub = 2.0 if realm == HALL_REALM else 1.0
    factor = (1.0 + 0.5 / hub) if mode == MODE_ADD else 1.5
    answered = f32(base) * f32(factor) if sprinting else f32(base)
    return {"sprinting": int(sprinting), "presses": presses, "starts": starts,
            "forward": int(held), "speed": bits(answered),
            "stored": bits(f32(answered) * hub), "second": bits(second)}


def _expected(events, realm, mode, base, second):
    return model(events, realm, mode, base, second)


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    u32, u64 = ctypes.c_uint32, ctypes.c_uint64
    lib.pebble_test_sprint_reset.restype = None
    observe = lib.pebble_test_sprint_observe
    observe.argtypes, observe.restype = [u32, u64], u32
    factor = lib.pebble_test_sprint_factor
    factor.argtypes, factor.restype = [u64, u32], u32
    hub = lib.pebble_test_sprint_hub_factor
    hub.argtypes, hub.restype = [u32], u32
    scale = lib.pebble_test_sprint_scale
    scale.argtypes, scale.restype = [u32, u32, u32, u32, ctypes.POINTER(u32)], None
    counters = lib.pebble_test_sprint_counters
    counters.argtypes, counters.restype = [ctypes.POINTER(u64)], None

    def run(events, realm, mode, base, second):
        lib.pebble_test_sprint_reset()
        sprinting = 0
        for forward, now in events:
            sprinting = observe(int(forward), now)
        out = (u32 * 2)()
        scale(bits(base), bits(second), sprinting, factor(mode, realm), out)
        counted = (u64 * COUNTER_COUNT)()
        counters(counted)
        hub_factor = struct.unpack("<f", struct.pack("<I", hub(realm)))[0]
        stored = struct.unpack("<f", struct.pack("<I", out[0]))[0] * hub_factor
        return {"sprinting": sprinting, "presses": counted[1], "starts": counted[2],
                "forward": counted[4], "speed": out[0],
                "stored": bits(stored), "second": out[1]}

    return run


# --------------------------------------------------------------------------- #
# Movement hooks: walk (4.4, xmm0) and fly (dt, xmm1).
# --------------------------------------------------------------------------- #

def final_sprinting(events):
    held = False
    started = None
    sprinting = False
    for forward, now in events:
        if forward == held:
            continue
        held = forward
        if not forward:
            sprinting = False
            continue
        again = started is not None and now - started < DOUBLE_TAP_MS
        started = now
        sprinting = again
    return sprinting


def sanitize_move_factor(value):
    value = f32(value)
    return value if math.isfinite(value) and value >= 0.0 else DEFAULT_MOVE_FACTOR


def _expected_move(kind, events, base, move_factor, fly, enabled):
    sprinting = final_sprinting(events)
    factor = sanitize_move_factor(move_factor)
    taken = sprinting and bool(enabled) and (kind == 0 or bool(fly))
    value = f32(f32(base) * f32(factor)) if taken else f32(base)
    out = {"sprinting": int(sprinting), "value": bits(value),
           "walk_calls": 0, "walk_taken": 0, "walk_passed": 0,
           "fly_calls": 0, "fly_taken": 0, "fly_passed": 0}
    if kind == 0:
        out.update(walk_calls=1, walk_taken=int(taken), walk_passed=int(not taken))
    else:
        out.update(fly_calls=1, fly_taken=int(taken), fly_passed=int(not taken))
    return out


def _native_move(dll):
    lib = ctypes.WinDLL(str(dll))
    u32, u64 = ctypes.c_uint32, ctypes.c_uint64
    lib.pebble_test_sprint_reset.restype = None
    observe = lib.pebble_test_sprint_observe
    observe.argtypes, observe.restype = [u32, u64], u32
    set_factor = lib.pebble_test_sprint_set_move_factor
    set_factor.argtypes, set_factor.restype = [u32], None
    set_fly = lib.pebble_test_sprint_set_fly
    set_fly.argtypes, set_fly.restype = [u32], None
    set_enabled = lib.pebble_test_sprint_set_enabled
    set_enabled.argtypes, set_enabled.restype = [u32], None
    move = lib.pebble_test_sprint_move
    move.argtypes, move.restype = [u32, u32, u32], u32
    counters = lib.pebble_test_sprint_counters
    counters.argtypes, counters.restype = [ctypes.POINTER(u64)], None

    def run(kind, events, base, move_factor, fly, enabled):
        lib.pebble_test_sprint_reset()
        sprinting = 0
        for forward, now in events:
            sprinting = observe(int(forward), now)
        set_factor(bits(move_factor))
        set_fly(int(fly))
        set_enabled(int(enabled))
        value = move(int(kind), bits(base), sprinting)
        counted = (u64 * COUNTER_COUNT)()
        counters(counted)
        return {"sprinting": sprinting, "value": value,
                "walk_calls": counted[6], "walk_taken": counted[7],
                "walk_passed": counted[8], "fly_calls": counted[9],
                "fly_taken": counted[10], "fly_passed": counted[11]}

    return run


def _move_cases(kind, base):
    return [
        ("double tap", kind, DOUBLE_TAP, base, 1.5, 1, 1),
        ("single press", kind, [(False, 0)] + hold(1_000, 80), base, 1.5, 1, 1),
        ("idle", kind, [(False, 0), (False, 1_000)], base, 1.5, 1, 1),
        ("released", kind, DOUBLE_TAP + [(False, 12_000)], base, 1.5, 1, 1),
        ("disabled", kind, DOUBLE_TAP, base, 1.5, 1, 0),
        ("factor 2.0", kind, DOUBLE_TAP, base, 2.0, 1, 1),
        ("factor 1.0", kind, DOUBLE_TAP, base, 1.0, 1, 1),
        ("factor 0.0", kind, DOUBLE_TAP, base, 0.0, 1, 1),
        ("factor NaN", kind, DOUBLE_TAP, base, float("nan"), 1, 1),
        ("factor negative", kind, DOUBLE_TAP, base, -1.0, 1, 1),
        ("fly switch off", kind, DOUBLE_TAP, base, 1.5, 0, 1),
    ]


WALK_CASES = _move_cases(0, WALK_SPEED)
FLY_CASES = _move_cases(1, FLY_DT)


# --------------------------------------------------------------------------- #
# The hook sites: Rust constants, manifest and the 2301 executable agree.
# --------------------------------------------------------------------------- #

def _exe_reader(build="2301"):
    exe = builds.by_id(build).find_exe()
    assert exe is not None, f"the {build} executable is not installed"
    import pefile
    pe = pefile.PE(str(exe), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase

    def read(va, length):
        with open(exe, "rb") as handle:
            handle.seek(pe.get_offset_from_rva(va - base))
            return handle.read(length)

    return read


def _expected_addresses():
    hooks = {hook["id"]: hook for hook in native_mods.load_manifest(build="2301")["hooks"]}
    read = _exe_reader()
    for hook in hooks.values():
        if hook.get("mod") != "sprint":
            continue
        slots = hook.get("slots", {})
        assert slots.get("PEBBLE_SPRINT_FORWARD_OFFSET") == "0x3370", hook["id"]
        assert slots.get("PEBBLE_SPRINT_REALM_OFFSET") == "0xB510", hook["id"]

    speed = hooks[SPEED_HOOK_ID]
    hook_va = int(speed["hook_va"], 16)
    raw = read(hook_va, 5)
    # The manifest says what is at the site, and the site is a call.
    assert raw.hex() == speed["original"], f"exe has {raw.hex()}, manifest {speed['original']}"
    assert raw[0] == 0xE8 and speed["entry"] == "call"
    assert int(speed["resume_va"], 16) == hook_va + len(raw)
    out = {"hook": hook_va,
           "speed_fn": hook_va + 5 + struct.unpack_from("<i", raw, 1)[0]}

    def move_site(hook_id, prefix, expected_va, expected_resume, expected_const,
                   expected_original, expected_value):
        hook = hooks[hook_id]
        assert hook["entry"] == "call", hook_id
        assert hook.get("builds") == ["2301"], hook_id
        va = int(hook["hook_va"], 16)
        assert va == expected_va, f"{hook_id}: {va:#x}"
        assert hook["original"] == expected_original, hook_id
        raw = read(va, 8)
        assert raw.hex() == hook["original"], f"exe has {raw.hex()}, manifest {hook['original']}"
        assert raw[:3] == bytes.fromhex("f30f10"), f"{hook_id}: not a movss load"
        assert raw[3] & 0xC7 == 0x05, f"{hook_id}: not RIP-relative"
        xmm = (raw[3] >> 3) & 7
        resume = int(hook["resume_va"], 16)
        assert resume == expected_resume == va + len(raw), hook_id
        disp = struct.unpack_from("<i", raw, 4)[0]
        const = va + len(raw) + disp
        assert const == expected_const, f"{hook_id}: {const:#x}"
        const_bits = struct.unpack("<I", read(const, 4))[0]
        assert const_bits == bits(expected_value), f"{hook_id}: {const_bits:#x}"
        out[f"{prefix}_hook"] = va
        out[f"{prefix}_resume"] = resume
        out[f"{prefix}_const"] = const
        out[f"{prefix}_const_value"] = const_bits
        out[f"{prefix}_xmm"] = xmm

    move_site(WALK_HOOK_ID, "walk", WALK_HOOK_VA, WALK_RESUME_VA, WALK_CONST_VA,
              WALK_ORIGINAL, WALK_SPEED)
    move_site(FLY_HOOK_ID, "fly", FLY_HOOK_VA, FLY_RESUME_VA, FLY_CONST_VA,
              FLY_ORIGINAL, FLY_DT)
    assert out["walk_xmm"] == 0 and out["fly_xmm"] == 1
    out["forward_offset"] = int(hooks[WALK_HOOK_ID]["slots"]["PEBBLE_SPRINT_FORWARD_OFFSET"], 16)
    assert out["forward_offset"] == FORWARD_OFFSET
    return out


def _expected_addresses_2801():
    """The 2801 sites: Rust constants, manifest and the 2801 exe agree."""
    hooks = {hook["id"]: hook for hook in native_mods.load_manifest(build="2801")["hooks"]}
    read = _exe_reader("2801")
    for hook_id in (SPEED_HOOK_ID, WALK_HOOK_ID, FLY_HOOK_ID):
        hook = hooks[hook_id]
        assert hook.get("mod") == "sprint", hook_id
        assert hook.get("builds") == ["2801"], hook_id
        slots = hook.get("slots", {})
        # The manifest writes the numbers in upper case ("0x40D0"); compare as
        # integers, like _native_2801 reads them.
        assert int(slots.get("PEBBLE_SPRINT_FORWARD_OFFSET", "0"), 16) == FORWARD_OFFSET_2801, hook_id
        assert int(slots.get("PEBBLE_SPRINT_REALM_OFFSET", "0"), 16) == REALM_OFFSET_2801, hook_id

    speed = hooks[SPEED_HOOK_ID]
    hook_va = int(speed["hook_va"], 16)
    assert hook_va == SPEED_HOOK_VA_2801, f"{hook_va:#x}"
    raw = read(hook_va, 5)
    assert raw.hex() == speed["original"] == "e8b59dfdff"
    assert raw[0] == 0xE8 and speed["entry"] == "call"
    assert int(speed["resume_va"], 16) == SPEED_RESUME_VA_2801 == hook_va + len(raw)
    speed_fn = hook_va + 5 + struct.unpack_from("<i", raw, 1)[0]
    assert speed_fn == SPEED_FN_VA_2801, f"{speed_fn:#x}"
    # The speed store that follows: movss [r15+0x1bcf4], xmm0
    assert read(hook_va + 5, 9).hex() == "f3410f1187f4bc0100", "speed store"
    out = {"hook": hook_va, "speed_fn": speed_fn}

    def move_site(hook_id, prefix, expected_va, expected_resume, expected_const,
                   expected_original, expected_value):
        hook = hooks[hook_id]
        assert hook["entry"] == "call", hook_id
        assert hook.get("builds") == ["2801"], hook_id
        va = int(hook["hook_va"], 16)
        assert va == expected_va, f"{hook_id}: {va:#x}"
        assert hook["original"] == expected_original, hook_id
        raw = read(va, 8)
        assert raw.hex() == hook["original"], f"exe has {raw.hex()}, manifest {hook['original']}"
        assert raw[:3] == bytes.fromhex("f30f10"), f"{hook_id}: not a movss load"
        assert raw[3] & 0xC7 == 0x05, f"{hook_id}: not RIP-relative"
        xmm = (raw[3] >> 3) & 7
        resume = int(hook["resume_va"], 16)
        assert resume == expected_resume == va + len(raw), hook_id
        disp = struct.unpack_from("<i", raw, 4)[0]
        const = va + len(raw) + disp
        assert const == expected_const, f"{hook_id}: {const:#x}"
        const_bits = struct.unpack("<I", read(const, 4))[0]
        assert const_bits == bits(expected_value), f"{hook_id}: {const_bits:#x}"
        out[f"{prefix}_hook"] = va
        out[f"{prefix}_resume"] = resume
        out[f"{prefix}_const"] = const
        out[f"{prefix}_const_value"] = const_bits
        out[f"{prefix}_xmm"] = xmm

    move_site(WALK_HOOK_ID, "walk", WALK_HOOK_VA_2801, WALK_RESUME_VA_2801,
              WALK_CONST_VA_2801, WALK_ORIGINAL_2801, WALK_SPEED)
    move_site(FLY_HOOK_ID, "fly", FLY_HOOK_VA_2801, FLY_RESUME_VA_2801,
              FLY_CONST_VA_2801, FLY_ORIGINAL_2801, FLY_DT)
    assert out["walk_xmm"] == 0 and out["fly_xmm"] == 1
    out["forward_offset"] = int(
        hooks[WALK_HOOK_ID]["slots"]["PEBBLE_SPRINT_FORWARD_OFFSET"], 16)
    assert out["forward_offset"] == FORWARD_OFFSET_2801
    out["realm_offset"] = int(
        hooks[WALK_HOOK_ID]["slots"]["PEBBLE_SPRINT_REALM_OFFSET"], 16)
    assert out["realm_offset"] == REALM_OFFSET_2801
    return out


def _native_addresses(dll):
    lib = ctypes.WinDLL(str(dll))

    def read64(name):
        return ctypes.cast(getattr(lib, name), ctypes.POINTER(ctypes.c_uint64))[0]

    def read32(name):
        return ctypes.cast(getattr(lib, name), ctypes.POINTER(ctypes.c_uint32))[0]

    def run():
        for name in ("PEBBLE_TRAMP_SPRINT_SPEED", "PEBBLE_TRAMP_SPRINT_WALK",
                     "PEBBLE_TRAMP_SPRINT_FLY"):
            assert read64(name) != 0, f"{name} is null"
        return {
            "hook": read64("PEBBLE_SPRINT_HOOK_VA_2301"),
            "speed_fn": read64("PEBBLE_SPRINT_SPEED_FN_VA_2301"),
            "walk_hook": read64("PEBBLE_SPRINT_WALK_HOOK_VA_2301"),
            "walk_resume": read64("PEBBLE_SPRINT_WALK_RESUME_VA_2301"),
            "walk_const": read64("PEBBLE_SPRINT_WALK_CONST_VA_2301"),
            "walk_const_value": read32("PEBBLE_SPRINT_WALK_CONST_VALUE_2301"),
            "walk_xmm": read64("PEBBLE_SPRINT_WALK_REGISTER_2301"),
            "fly_hook": read64("PEBBLE_SPRINT_FLY_HOOK_VA_2301"),
            "fly_resume": read64("PEBBLE_SPRINT_FLY_RESUME_VA_2301"),
            "fly_const": read64("PEBBLE_SPRINT_FLY_CONST_VA_2301"),
            "fly_const_value": read32("PEBBLE_SPRINT_FLY_CONST_VALUE_2301"),
            "fly_xmm": read64("PEBBLE_SPRINT_FLY_REGISTER_2301"),
            "forward_offset": read64("PEBBLE_SPRINT_FORWARD_OFFSET_2301"),
        }

    return run


def _native_addresses_2801(dll):
    lib = ctypes.WinDLL(str(dll))

    def read64(name):
        return ctypes.cast(getattr(lib, name), ctypes.POINTER(ctypes.c_uint64))[0]

    def read32(name):
        return ctypes.cast(getattr(lib, name), ctypes.POINTER(ctypes.c_uint32))[0]

    def run():
        for name in ("PEBBLE_TRAMP_SPRINT_SPEED_2801", "PEBBLE_TRAMP_SPRINT_WALK_2801",
                     "PEBBLE_TRAMP_SPRINT_FLY_2801"):
            assert read64(name) != 0, f"{name} is null"
        return {
            "hook": read64("PEBBLE_SPRINT_HOOK_VA_2801"),
            "speed_fn": read64("PEBBLE_SPRINT_SPEED_FN_VA_2801"),
            "walk_hook": read64("PEBBLE_SPRINT_WALK_HOOK_VA_2801"),
            "walk_resume": read64("PEBBLE_SPRINT_WALK_RESUME_VA_2801"),
            "walk_const": read64("PEBBLE_SPRINT_WALK_CONST_VA_2801"),
            "walk_const_value": read32("PEBBLE_SPRINT_WALK_CONST_VALUE_2801"),
            "walk_xmm": read64("PEBBLE_SPRINT_WALK_REGISTER_2801"),
            "fly_hook": read64("PEBBLE_SPRINT_FLY_HOOK_VA_2801"),
            "fly_resume": read64("PEBBLE_SPRINT_FLY_RESUME_VA_2801"),
            "fly_const": read64("PEBBLE_SPRINT_FLY_CONST_VA_2801"),
            "fly_const_value": read32("PEBBLE_SPRINT_FLY_CONST_VALUE_2801"),
            "fly_xmm": read64("PEBBLE_SPRINT_FLY_REGISTER_2801"),
            "forward_offset": read64("PEBBLE_SPRINT_FORWARD_OFFSET_2801"),
            "realm_offset": read64("PEBBLE_SPRINT_REALM_OFFSET_2801"),
        }

    return run


HOOKS = {
    "sprint.speed@2301": {
        "cases": CASES,
        "expected": _expected,
        "native": _native,
        "compare": ("sprinting", "presses", "starts", "forward", "speed", "stored",
                    "second"),
    },
    "sprint.walk@2301": {
        "cases": WALK_CASES,
        "expected": _expected_move,
        "native": _native_move,
        "compare": ("sprinting", "value", "walk_calls", "walk_taken", "walk_passed"),
    },
    "sprint.fly@2301": {
        "cases": FLY_CASES,
        "expected": _expected_move,
        "native": _native_move,
        "compare": ("sprinting", "value", "fly_calls", "fly_taken", "fly_passed"),
    },
    "sprint.addresses@2301": {
        "cases": [("hook sites and constants",)],
        "expected": lambda: _expected_addresses(),
        "native": _native_addresses,
        "compare": ("hook", "speed_fn", "walk_hook", "walk_resume", "walk_const",
                    "walk_const_value", "walk_xmm", "fly_hook", "fly_resume",
                    "fly_const", "fly_const_value", "fly_xmm", "forward_offset"),
    },
    "sprint.speed@2801": {
        "cases": CASES,
        "expected": _expected,
        "native": _native,
        "compare": ("sprinting", "presses", "starts", "forward", "speed", "stored",
                    "second"),
    },
    "sprint.walk@2801": {
        "cases": WALK_CASES,
        "expected": _expected_move,
        "native": _native_move,
        "compare": ("sprinting", "value", "walk_calls", "walk_taken", "walk_passed"),
    },
    "sprint.fly@2801": {
        "cases": FLY_CASES,
        "expected": _expected_move,
        "native": _native_move,
        "compare": ("sprinting", "value", "fly_calls", "fly_taken", "fly_passed"),
    },
    "sprint.addresses@2801": {
        "cases": [("hook sites and constants",)],
        "expected": _expected_addresses_2801,
        "native": _native_addresses_2801,
        "compare": ("hook", "speed_fn", "walk_hook", "walk_resume", "walk_const",
                    "walk_const_value", "walk_xmm", "fly_hook", "fly_resume",
                    "fly_const", "fly_const_value", "fly_xmm", "forward_offset",
                    "realm_offset"),
    },
}

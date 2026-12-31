"""Check for ``intro_skip.escape`` and ``intro_skip.addresses`` (build 2301).

``intro_skip`` is a new native mod: it has no assembly stub to be 1:1 with. The
oracle is the rule the client itself plays by, written down in
``src/mods/intro_skip.rs``:

* the player update ``0x140377330`` runs the new-world intro while the intro's
  struct exists: it takes the struct out of the game struct, copies it to its
  stack frame at ``[rsp+0x1fc0]`` (the first qword is the discriminant, -2 =
  none) and, 0.35 s in, looks for the Pause key (``0x72``) in its pressed-key
  string. Found, the branch at ``0x14037b217`` leaves ``byte [rsp+0x3c92] = 1``
  (``0x14037b28f``) and falls into the gate ``0x14037b29c``, which bypasses the
  "way in" scene for as long as that byte is set;
* the hook is that key press, automatic: with an intro in the frame and the
  switch on it raises the byte where it is 0 and jumps to the gate; no intro,
  or ``PEBBLE_INTRO_SKIP`` off, runs the game's own check.

The native side runs the DLL's own seam (``pebble_test_intro_skip``) on a
synthetic frame: the action, the byte afterwards and the counters.

``intro_skip.addresses`` ties the places together: the Rust constants (exported
by the DLL), the manifest, and the bytes in the 2301 executable - the displaced
load, the resume, the three ways into the gate and the Pause branch's store.

Build 2801 is checked by ``intro_skip.escape@2801`` and
``intro_skip.addresses@2801``: hook ``0x14041CCD7`` (`mov rax,[r15+0x10];
test rax,rax`, 7 bytes), resume ``0x14041CCDE`` (`je 0x14041e344`), skip
``0x14041e344``, intro copy ``[rsp+0x1f70]`` (0x1c68 bytes), stand spot
``[rsp+0x1f80]``, skipped byte ``[rsp+0x3bd2]`` (intro+0x1c62), elapsed
``[rsp+0x78]``, game state ``[game+0x1bd1c]``, and the game pointer in
``ctx.rsi`` (``FRAME_GAME = 0``).
"""
import ctypes
import struct

from mods.clientside.src import builds, native_mods

ACTION_CONTINUE, ACTION_SKIP = 2, 3
FRAME_GAME = 0x40
FRAME_INTRO = 0x1FC0
INTRO_NONE = -2
INTRO_SIZE = 0x1CD8
FRAME_ELAPSED = 0x3C70
FRAME_SKIPPED = 0x3C92
FRAME_STAND = 0x1FD0
FRAME_SIZE = FRAME_SKIPPED + 8
GAME_STATE = 0x19FB8
GAME_SIZE = GAME_STATE + 8

HOOK_ID = "intro_skip.escape"
HOOK_VA = 0x14037A7C4
ORIGINAL = bytes.fromhex("488b842480000000")  # mov rax, [rsp+0x80]
RESUME_VA = 0x14037A7CC
PAUSE_CMP_VA = 0x14037A7E7  # cmp byte [rcx+rdx], 0x72
PAUSE_JE_VA = 0x14037A7EB   # je 0x14037b217
LOOP_EXIT_VA = 0x14037A7F9  # jmp 0x14037b29c
PAUSE_HANDLER_VA = 0x14037B217
PAUSE_STORE_VA = 0x14037B28F  # mov byte [rsp+0x3c92], 1
GAME_LOAD_VA = 0x14037B297  # mov rsi, [rsp+0x40]
SKIP_VA = 0x14037B29C
SCENE_VA = 0x14037B2F5
OFF_WORDS = ("0", "off", "false", "no", "never")


def switch_from_value(value):
    """The DLL's rule: unset or anything but an off word leaves the hook on."""
    if value is None:
        return True
    return value.strip().lower() not in OFF_WORDS


def _expected(intro, skipped, enabled):
    """One frame: ``intro`` is the frame copy's discriminant (-2 = none)."""
    on = bool(enabled) and intro != INTRO_NONE
    return {
        "action": ACTION_SKIP if on else ACTION_CONTINUE,
        "skipped": 1 if on else skipped,
        "raised": int(on and skipped == 0),
        "passed": int(not on),
    }


def _cases():
    cases = [
        ("intro, first frame", 7, 0, 1),
        ("intro, byte already up", 0, 1, 1),
        ("intro, switched off", 7, 0, 0),
        ("intro, byte up, switched off", 0, 1, 0),
        ("no intro", INTRO_NONE, 0, 1),
        ("no intro, byte up", INTRO_NONE, 1, 1),
        ("discriminant -1 (taken)", -1, 0, 1),
        ("preview kind 7", 7, 0, 1),
        ("whole-world kind 8", 8, 0, 1),
    ]
    import random
    rng = random.Random(0x2301)
    for index in range(60):
        intro = rng.choice((INTRO_NONE, INTRO_NONE, -1, 0, rng.randrange(0, 12)))
        cases.append((f"fuzz {index}", intro, rng.randrange(0, 2), rng.randrange(0, 2)))
    return cases


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    seam = lib.pebble_test_intro_skip
    seam.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    seam.restype = ctypes.c_uint32
    counters = lib.pebble_test_intro_skip_counters
    counters.argtypes = [ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint64)]
    counters.restype = ctypes.c_uint32

    def run(intro, skipped, enabled):
        game = ctypes.create_string_buffer(GAME_SIZE)
        frame = ctypes.create_string_buffer(FRAME_SIZE)
        struct.pack_into("<Q", frame, FRAME_GAME, ctypes.addressof(game))
        struct.pack_into("<q", frame, FRAME_INTRO, intro)
        struct.pack_into("<f", frame, FRAME_ELAPSED, 0.5)
        struct.pack_into("<Q", frame, FRAME_STAND, 0x1234_5678)
        struct.pack_into("<B", frame, FRAME_SKIPPED, skipped)
        out = (ctypes.c_uint64 * 3)()
        counters(1, out)
        action = seam(ctypes.cast(frame, ctypes.c_void_p), enabled)
        counters(0, out)
        return {"action": action,
                "skipped": struct.unpack_from("<B", frame, FRAME_SKIPPED)[0],
                "raised": out[0], "passed": out[1]}

    return run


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


def _rel32_target(va, length, code):
    """The target of a ``rel32`` branch at ``va`` (``length`` bytes)."""
    return va + length + struct.unpack("<i", code[-4:])[0]


def _expected_addresses():
    hooks = {hook["id"]: hook for hook in native_mods.load_manifest(build="2301")["hooks"]}
    hook = hooks[HOOK_ID]
    read = _exe_reader()
    assert hook["mod"] == "intro_skip" and hook["entry"] == "jmp", hook
    assert hook.get("builds") == ["2301"], hook
    assert hook["original_export"] == "PEBBLE_ORIGINAL_INTRO_SKIP"
    assert hook["skip_export"] == "PEBBLE_SKIP_INTRO_SKIP"
    assert hook["trampoline_export"] == "PEBBLE_TRAMP_INTRO_SKIP"
    # The displaced load: the manifest, the model and the executable agree.
    assert int(hook["hook_va"], 16) == HOOK_VA
    assert bytes.fromhex(hook["original"]) == ORIGINAL
    assert read(HOOK_VA, len(ORIGINAL)) == ORIGINAL
    assert ORIGINAL[:3] == b"\x48\x8b\x84" and ORIGINAL[3] == 0x24, "not mov rax, [rsp+disp32]"
    assert struct.unpack_from("<I", ORIGINAL, 4)[0] == 0x80
    assert int(hook["resume_va"], 16) == RESUME_VA == HOOK_VA + len(ORIGINAL)
    assert int(hook["skip_va"], 16) == SKIP_VA
    # The check the hook replaces, instruction by instruction.
    assert read(RESUME_VA, 4) == bytes.fromhex("488b4010"), "mov rax, [rax+0x10]"
    assert read(RESUME_VA + 4, 3) == bytes.fromhex("4885c0"), "test rax, rax"
    je = read(RESUME_VA + 7, 6)
    assert je[:2] == b"\x0f\x84" and _rel32_target(RESUME_VA + 7, 6, je) == SKIP_VA, "je -> gate"
    assert read(RESUME_VA + 13, 11) == bytes.fromhex("488b8c2480000000488b49"), "reload, mov rcx,[rcx+8]"
    assert read(PAUSE_CMP_VA, 4) == bytes.fromhex("803c1172"), "cmp byte [rcx+rdx], 0x72"
    je = read(PAUSE_JE_VA, 6)
    assert je[:2] == b"\x0f\x84" and _rel32_target(PAUSE_JE_VA, 6, je) == PAUSE_HANDLER_VA
    assert read(PAUSE_JE_VA + 6, 6) == bytes.fromhex("48ffc24839d0"), "inc rdx; cmp rax, rdx"
    jne = read(LOOP_EXIT_VA - 2, 2)
    assert jne[0] == 0x75 and LOOP_EXIT_VA + struct.unpack("<b", jne[1:2])[0] == PAUSE_CMP_VA, "jne back to the compare"
    jmp = read(LOOP_EXIT_VA, 5)
    assert jmp[0] == 0xE9 and _rel32_target(LOOP_EXIT_VA, 5, jmp) == SKIP_VA, "jmp -> gate"
    # The Pause branch leaves exactly the byte the handler writes, then loads
    # the game pointer, then falls into the gate.
    assert read(PAUSE_STORE_VA, 8) == bytes.fromhex("c68424923c000001")
    assert struct.unpack_from("<I", read(PAUSE_STORE_VA, 8), 3)[0] == FRAME_SKIPPED
    assert read(GAME_LOAD_VA, 5) == bytes.fromhex("488b742440")
    assert read(GAME_LOAD_VA, 5)[4] == FRAME_GAME, "mov rsi, [rsp+0x40] (disp8)"
    assert GAME_LOAD_VA + 5 == SKIP_VA
    # The gate: the stand spot, then `skipped & has-a-stand`, else the scene.
    gate = read(SKIP_VA, 0x18)
    assert gate[:8] == bytes.fromhex("488b8c24d01f0000"), "mov rcx, [rsp+0x1fd0]"
    assert struct.unpack_from("<I", gate, 4)[0] == FRAME_STAND
    assert gate[8:12] == bytes.fromhex("4883f9ff"), "cmp rcx, -1"
    assert gate[12:15] == bytes.fromhex("0f95c0"), "setne al"
    assert gate[15:22] == bytes.fromhex("848424923c0000"), "test byte [rsp+0x3c92], al"
    assert struct.unpack_from("<I", gate, 18)[0] == FRAME_SKIPPED
    assert gate[22:24][:1] == b"\x74", "short je into the scene"
    scene = SKIP_VA + 24 + struct.unpack("<b", gate[23:24])[0]
    assert scene == SCENE_VA, hex(scene)
    # The skipped path hands the copy to the step: `lea rdx, [rsp+0x1fc0]`,
    # `mov r8d, 0x1cd8` (the copy's size, discriminant first), then the call.
    hand = read(SKIP_VA + 24, 0x22)
    lea = bytes.fromhex("488d9424c01f0000")  # lea rdx, [rsp+0x1fc0]
    r8 = bytes.fromhex("41b8d81c0000")       # mov r8d, 0x1cd8
    assert lea in hand and r8 in hand, "the skipped path copies [rsp+0x1fc0], 0x1cd8 bytes"
    assert struct.unpack_from("<I", lea, 4)[0] == FRAME_INTRO
    assert struct.unpack_from("<I", r8, 2)[0] == INTRO_SIZE
    return {
        "hook": HOOK_VA, "resume": RESUME_VA, "skip": SKIP_VA,
        "pause_store": PAUSE_STORE_VA, "frame_game": FRAME_GAME,
        "frame_intro": FRAME_INTRO, "frame_skipped": FRAME_SKIPPED,
        "intro_size": INTRO_SIZE,
    }


def _native_addresses(dll):
    lib = ctypes.WinDLL(str(dll))

    def read64(name):
        return ctypes.cast(getattr(lib, name), ctypes.POINTER(ctypes.c_uint64))[0]

    def run():
        assert read64("PEBBLE_TRAMP_INTRO_SKIP") != 0, "trampoline is null"
        return {
            "hook": read64("PEBBLE_INTRO_SKIP_HOOK_VA"),
            "resume": read64("PEBBLE_INTRO_SKIP_RESUME_VA"),
            "skip": read64("PEBBLE_INTRO_SKIP_SKIP_VA"),
            "pause_store": read64("PEBBLE_INTRO_SKIP_PAUSE_STORE_VA"),
            "frame_game": read64("PEBBLE_INTRO_SKIP_FRAME_GAME"),
            "frame_intro": read64("PEBBLE_INTRO_SKIP_FRAME_INTRO"),
            "frame_skipped": read64("PEBBLE_INTRO_SKIP_FRAME_SKIPPED"),
            "intro_size": read64("PEBBLE_INTRO_SKIP_INTRO_SIZE"),
        }

    return run


# --------------------------------------------------------------------------- #
# Build 2801
# --------------------------------------------------------------------------- #
HOOK_VA_2801 = 0x14041CCD7
ORIGINAL_2801 = bytes.fromhex("498b47104885c0")  # mov rax,[r15+0x10]; test rax,rax
RESUME_VA_2801 = 0x14041CCDE
SKIP_VA_2801 = 0x14041E344
SCENE_VA_2801 = 0x14041E39D
PAUSE_CMP_VA_2801 = 0x14041CCEA
PAUSE_JE_VA_2801 = 0x14041CCEE
PAUSE_HANDLER_VA_2801 = 0x14041E2C4
LOOP_EXIT_VA_2801 = 0x14041CCFC
PAUSE_STORE_VA_2801 = 0x14041E33C
INTRO_STEP_VA_2801 = 0x1401BF0D0
FRAME_GAME_2801 = 0
FRAME_INTRO_2801 = 0x1F70
FRAME_STAND_2801 = 0x1F80
FRAME_SKIPPED_2801 = 0x3BD2
FRAME_ELAPSED_2801 = 0x78
INTRO_SIZE_2801 = 0x1C68
INTRO_SKIPPED_2801 = FRAME_SKIPPED_2801 - FRAME_INTRO_2801
GAME_STATE_2801 = 0x1BD1C
FRAME_SIZE_2801 = FRAME_SKIPPED_2801 + 8
GAME_SIZE_2801 = GAME_STATE_2801 + 8


def _native_2801(dll):
    lib = ctypes.WinDLL(str(dll))
    seam = lib.pebble_test_intro_skip_2801
    seam.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
    seam.restype = ctypes.c_uint32
    counters = lib.pebble_test_intro_skip_counters
    counters.argtypes = [ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint64)]
    counters.restype = ctypes.c_uint32

    def run(intro, skipped, enabled):
        game = ctypes.create_string_buffer(GAME_SIZE_2801)
        frame = ctypes.create_string_buffer(FRAME_SIZE_2801)
        struct.pack_into("<q", frame, FRAME_INTRO_2801, intro)
        struct.pack_into("<f", frame, FRAME_ELAPSED_2801, 0.5)
        struct.pack_into("<Q", frame, FRAME_STAND_2801, 0x1234_5678)
        struct.pack_into("<B", frame, FRAME_SKIPPED_2801, skipped)
        out = (ctypes.c_uint64 * 3)()
        counters(1, out)
        action = seam(ctypes.cast(frame, ctypes.c_void_p),
                       ctypes.cast(game, ctypes.c_void_p), enabled)
        counters(0, out)
        return {"action": action,
                "skipped": struct.unpack_from("<B", frame, FRAME_SKIPPED_2801)[0],
                "raised": out[0], "passed": out[1]}

    return run


def _expected_addresses_2801():
    hooks = {hook["id"]: hook for hook in
             native_mods.load_manifest(build="2801")["hooks"]}
    hook = hooks[HOOK_ID]
    read = _exe_reader("2801")
    assert hook["mod"] == "intro_skip" and hook["entry"] == "jmp", hook
    assert hook.get("builds") == ["2801"], hook
    assert hook["original_export"] == "PEBBLE_ORIGINAL_INTRO_SKIP_2801"
    assert hook["skip_export"] == "PEBBLE_SKIP_INTRO_SKIP_2801"
    assert hook["trampoline_export"] == "PEBBLE_TRAMP_INTRO_SKIP_2801"
    # The displaced load: the manifest, the model and the executable agree.
    assert int(hook["hook_va"], 16) == HOOK_VA_2801
    assert bytes.fromhex(hook["original"]) == ORIGINAL_2801
    assert read(HOOK_VA_2801, len(ORIGINAL_2801)) == ORIGINAL_2801
    assert ORIGINAL_2801[:3] == bytes.fromhex("498b47") and ORIGINAL_2801[3] == 0x10, \
        "not mov rax, [r15+0x10]"
    assert ORIGINAL_2801[4:] == bytes.fromhex("4885c0"), "not test rax, rax"
    assert int(hook["resume_va"], 16) == RESUME_VA_2801 == HOOK_VA_2801 + len(ORIGINAL_2801)
    assert int(hook["skip_va"], 16) == SKIP_VA_2801
    # The resume: `je 0x14041e344` (the gate).
    je = read(RESUME_VA_2801, 6)
    assert je[:2] == b"\x0f\x84" and _rel32_target(RESUME_VA_2801, 6, je) == SKIP_VA_2801, \
        "je -> gate"
    # The Pause loop: compare, jump to the handler, inc/cmp, jne back, jmp gate.
    assert read(PAUSE_CMP_VA_2801, 4) == bytes.fromhex("803c1172"), \
        "cmp byte [rcx+rdx], 0x72"
    je = read(PAUSE_JE_VA_2801, 6)
    assert je[:2] == b"\x0f\x84" and \
        _rel32_target(PAUSE_JE_VA_2801, 6, je) == PAUSE_HANDLER_VA_2801
    assert read(PAUSE_JE_VA_2801 + 6, 6) == bytes.fromhex("48ffc24839d0"), \
        "inc rdx; cmp rax, rdx"
    jne = read(LOOP_EXIT_VA_2801 - 2, 2)
    assert jne[0] == 0x75 and \
        LOOP_EXIT_VA_2801 + struct.unpack("<b", jne[1:2])[0] == PAUSE_CMP_VA_2801, \
        "jne back to the compare"
    jmp = read(LOOP_EXIT_VA_2801, 5)
    assert jmp[0] == 0xE9 and _rel32_target(LOOP_EXIT_VA_2801, 5, jmp) == SKIP_VA_2801, \
        "jmp -> gate"
    # The Pause branch's store and the gate.
    assert read(PAUSE_STORE_VA_2801, 8) == bytes.fromhex("c68424d23b000001")
    assert struct.unpack_from("<I", read(PAUSE_STORE_VA_2801, 8), 3)[0] == FRAME_SKIPPED_2801
    gate = read(SKIP_VA_2801, 0x18)
    assert gate[:8] == bytes.fromhex("488b8c24801f0000"), "mov rcx, [rsp+0x1f80]"
    assert struct.unpack_from("<I", gate, 4)[0] == FRAME_STAND_2801
    assert gate[8:12] == bytes.fromhex("4883f9ff"), "cmp rcx, -1"
    assert gate[12:15] == bytes.fromhex("0f95c0"), "setne al"
    assert gate[15:22] == bytes.fromhex("848424d23b0000"), "test byte [rsp+0x3bd2], al"
    assert struct.unpack_from("<I", gate, 18)[0] == FRAME_SKIPPED_2801
    assert gate[22:24][:1] == b"\x74", "short je into the scene"
    scene = SKIP_VA_2801 + 24 + struct.unpack("<b", gate[23:24])[0]
    assert scene == SCENE_VA_2801, hex(scene)
    # The skipped path copies [rsp+0x1f70], 0x1c68 bytes.
    hand = read(SKIP_VA_2801 + 24, 0x30)
    lea = bytes.fromhex("488d9424701f0000")  # lea rdx, [rsp+0x1f70]
    r8 = bytes.fromhex("41b8681c0000")       # mov r8d, 0x1c68
    assert lea in hand and r8 in hand, "the skipped path copies [rsp+0x1f70], 0x1c68 bytes"
    assert struct.unpack_from("<I", lea, 4)[0] == FRAME_INTRO_2801
    assert struct.unpack_from("<I", r8, 2)[0] == INTRO_SIZE_2801
    assert INTRO_SKIPPED_2801 == 0x1C62
    return {
        "hook": HOOK_VA_2801, "resume": RESUME_VA_2801, "skip": SKIP_VA_2801,
        "pause_store": PAUSE_STORE_VA_2801, "frame_game": FRAME_GAME_2801,
        "frame_intro": FRAME_INTRO_2801, "frame_skipped": FRAME_SKIPPED_2801,
        "intro_size": INTRO_SIZE_2801,
    }


def _native_addresses_2801(dll):
    lib = ctypes.WinDLL(str(dll))

    def read64(name):
        return ctypes.cast(getattr(lib, name), ctypes.POINTER(ctypes.c_uint64))[0]

    def run():
        assert read64("PEBBLE_TRAMP_INTRO_SKIP_2801") != 0, "2801 trampoline is null"
        return {
            "hook": read64("PEBBLE_INTRO_SKIP_HOOK_VA_2801"),
            "resume": read64("PEBBLE_INTRO_SKIP_RESUME_VA_2801"),
            "skip": read64("PEBBLE_INTRO_SKIP_SKIP_VA_2801"),
            "pause_store": read64("PEBBLE_INTRO_SKIP_PAUSE_STORE_VA_2801"),
            "frame_game": read64("PEBBLE_INTRO_SKIP_FRAME_GAME_2801"),
            "frame_intro": read64("PEBBLE_INTRO_SKIP_FRAME_INTRO_2801"),
            "frame_skipped": read64("PEBBLE_INTRO_SKIP_FRAME_SKIPPED_2801"),
            "intro_size": read64("PEBBLE_INTRO_SKIP_INTRO_SIZE_2801"),
        }

    return run


HOOKS = {
    HOOK_ID: {
        "cases": _cases(),
        "expected": _expected,
        "native": _native,
        "compare": ("action", "skipped", "raised", "passed"),
    },
    "intro_skip.addresses": {
        "cases": [("hook site and constants",)],
        "expected": lambda: _expected_addresses(),
        "native": _native_addresses,
        "compare": ("hook", "resume", "skip", "pause_store", "frame_game",
                    "frame_intro", "frame_skipped", "intro_size"),
    },
    "intro_skip.escape@2801": {
        "cases": _cases(),
        "expected": _expected,
        "native": _native_2801,
        "compare": ("action", "skipped", "raised", "passed"),
    },
    "intro_skip.addresses@2801": {
        "cases": [("hook site and constants",)],
        "expected": _expected_addresses_2801,
        "native": _native_addresses_2801,
        "compare": ("hook", "resume", "skip", "pause_store", "frame_game",
                    "frame_intro", "frame_skipped", "intro_size"),
    },
}

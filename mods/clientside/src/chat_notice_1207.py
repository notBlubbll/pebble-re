"""Inject server presence notices and hub commands into the local chat log (2026121602).

The local server sends notices as an `error` message carrying a two-byte
control prefix (0x01 0x02), a one-byte color code (0-9a-f), and the text. The
client's Error handler arm at 0x140341aa1 is hooked; matching messages are
rewritten in place to UTF-8 `§<color><text>` and printed through the local
chat printer 0x1402c37b0, then the original error string is skipped. Non-matching
errors execute the original handler unchanged.

A second marker `0x01 0x03` is handled by a helper in the same `.rdata` zero
cave: when the client realm discriminant `client+0x8570` is 1 (Hall), it calls
the local snowman spawn handler at 0x14262e500 with rcx=client. Outside the
Hall the marker is consumed without spawning. A third marker `0x01 0x04`
(`killall`) is handled by the same helper: it sets the local mob Vec length
`client+0x420` to 0 (Vec header at client+0x400, cap/ptr/len at
+0x410/+0x418/+0x420), so every locally simulated mob disappears immediately;
the server broadcasts it to all joined clients in the realm for `/killall`.
The snowman handler calls the 1602 NPC
actor constructor 0x140b85350(&client+0x130f8, 2, &pos, 0.0) to append a
0x2f0-byte actor to the snowmen/NPC actor vector at client+0x130f8 (cap/ptr/len
+0x130f8/+0x13100/+0x13108) 3 blocks east/south of the player. Argument 2
selects the constructor's randomised snowman appearance (varied models) while
the handler sets actor kind +0x2E2=0 (snowman model and snowman sounds) and
walk flag +0x2DC=1, so the snowman uses the wandering snowman-villager AI
instead of the stationary Snowman Shopkeeper record (kind 1 in the separate
0x90-byte snowfolk/trader vector at client+0x10a58). The handler also
initialises the actor's live flag (+0x190=1), position (+0x194), yaw (+0x1A0)
and home position (+0x218). A second small `.rdata` stub hooks the actor-hit
call at 0x14031b44e (call to 0x140b7c350) and returns 0 without damage when
the client is in the Hall (`client+0x8570 == 1`, rsi) and the actor kind
`+0x2E2` is 0, making Hall snowmen immune to damage; it returns to
`0x14031B453` (the instruction after the replaced call) rather than using
`ret`, because the hook is entered through a 5-byte `jmp`. A third hook replaces
the right-click actor speech call at `0x14031c544` (`call 0x140b83e80`) with a
jump to a stub that first validates the actor vector header (`rcx`), its data
pointer (`[rcx+8]`) and the actor index (`rdx < [rcx+0x10]`); invalid input
takes the skip path. For a valid actor of kind 0 (snowman) it skips the call,
so right-clicking the Hall snowman is a no-op (no speech event, sound or
dialogue); all other actors still call the original function. The stub is
enabled by default; set `PEBBLE_CHAT_NOTICE_RIGHTCLICK=0` to leave it out.
The main stub lives in the unused `.reloc` padding at 0x142b8e794 (106 of 108
bytes); the helper, the 60-byte right-click stub, the snowman handler and the
immune stub live in the `.rdata` zero run at 0x14262e440 / 0x14262e4a6 /
0x14262e500 / 0x14262e5d0 (executable via styled-chat-format; memory mode maps
the patched page RWX). The right-click stub was originally 39 bytes at .rdata
0x14262e5f3; that location is not inert during startup - the bytes written
there change loading-bar behaviour and panicked the client
(`src/loadbar.rs:246` "RefCell already mutably borrowed") even though the hook
never executed before the menu - so it moved next to the helper.
Exact 2026121602 build only (SHA-256 ddda...23bd).
"""
import hashlib
import os
import struct

import pefile

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
HOOK = 0x140341AA1
ORIGINAL = bytes.fromhex("488b8424c0010000")   # mov rax, [rsp+0x1c0]
RESUME = 0x140341AA9
STUB_ADDRESS = 0x142B8E794                     # .reloc VA + old virtual size
PRINTER = 0x1402C37B0                          # local chat printer
DEALLOC = 0x141777B20                          # Rust allocator dealloc
NEXT_MESSAGE = 0x14033E290                     # continue message loop after error arm
MARKER = b"\x01\x02"
SUMMON_MARKER = b"\x01\x03"
KILLALL_MARKER = b"\x01\x04"
MOB_VEC_LEN_OFFSET = 0x420
HELPER_ADDRESS = 0x14262E440
SNOWMAN_HANDLER = 0x14262E500
IMMUNE_STUB_ADDRESS = 0x14262E5D0
IMMUNE_HOOK = 0x14031B44E                      # call 0x140b7c350 (actor hit)
IMMUNE_ORIGINAL = bytes.fromhex("e8fd0e8600")
IMMUNE_RESUME = 0x14031B453                    # after the replaced call
ACTOR_HIT = 0x140B7C350
REALM_OFFSET = 0x8570
ACTOR_SPAWN = 0x140B85350                      # 1602 NPC actor constructor
ACTOR_VECTOR = 0x130F8                         # snowmen/NPC actor vector header
ACTOR_PTR = 0x13100                            # actor vector data pointer
ACTOR_STRIDE = 0x2F0                           # actor record size
RIGHTCLICK_STUB_ADDRESS = 0x14262E4A6          # .rdata zero run, after the helper
RIGHTCLICK_HOOK = 0x14031C544                  # call 0x140b83e80 (right-click actor speech)
RIGHTCLICK_ORIGINAL = bytes.fromhex("e837798600")
RIGHTCLICK_RESUME = 0x14031C549                # after the replaced call
ACTOR_SPEECH = 0x140B83E80                     # generic actor speech/right-click action

# The right-click nop is ON by default; set PEBBLE_CHAT_NOTICE_RIGHTCLICK=0
# (false/no/off) to leave it out of the roster.
RIGHTCLICK_ENV = "PEBBLE_CHAT_NOTICE_RIGHTCLICK"


def rightclick_enabled(environ=None):
    """True unless the right-click nop is explicitly disabled."""
    value = (os.environ if environ is None else environ).get(RIGHTCLICK_ENV, "")
    return value.strip().lower() not in ("0", "false", "no", "off")

STUB = bytes.fromhex(
    "4c8b8c24680200004983f903724f4c8b9424600200006641813a01020f858afca9ff6641c702c2a7488b4c24704c89d24d89"
    "c8e8e44f73fd488b9424580200004885d27413488b8c246002000041b801000000e83493befee99ffa7afd488b8424c00100"
    "00e9ab327bfd"
)
# 102-byte helper: checks the 01 04 killall marker (clear mob Vec length at
# client+0x420), then the 01 03 snowman marker, then falls back to the original
# error handler. Fits before SNOWMAN_HANDLER at 0x14262e500.
HELPER = bytes.fromhex(
    "6641813a01047511488b4c2470c7812004000000000000eb1b6641813a01037538488b4c247083b970850000017505e88c000000"
    "488b9424580200004885d27413488b8c246002000041b801000000e88c9614ffe9f7fdd0fd488b8424c0010000e90336d1fd"
)
# rcx = client. Spawns a walking snowman villager 3 blocks east/south of the
# player: calls 0x140b85350(&client+0x130f8, 2, &pos, 0.0) to append a
# 0x2f0-byte actor to the snowmen/NPC actor vector at client+0x130f8.
# Argument 2 asks the constructor for randomised snowman appearance fields
# (varied models). The handler then forces actor kind +0x2E2=0 (snowman model
# and snowman sounds) and walk flag +0x2DC=1 (wandering snowman-villager AI),
# and initialises the live flag (+0x190=1), position (+0x194), yaw (+0x1A0=0)
# and home position (+0x218). No 0x90-byte Snowman Shopkeeper snowfolk record
# is created, so the snowman does not open the shopkeeper shop.
SNOWMAN = bytes.fromhex(
    "4989ca4883ec384c89542430b800004040660f6ec8f3410f108250450100f30f58c1f30f11442420f3410f108254450100f3"
    "0f11442424f3410f108258450100f30f58c1f30f11442428498d8af8300100ba020000004c8d4424200f57dbe8ed6d55"
    "fe4c8b542430498b8a003101004869c0f00200004801c1c681e202000000c681dc02000001c7819001000001000000f2"
    "0f104424200f138194010000f30f104c2428f30f11899c010000c781a0010000000000000f138118020000f30f1189"
    "200200004883c438c3"
)
# Entered by the 5-byte jump replacing the actor-hit call at 0x14031b44e.
# rcx = actor record, rsi = client. In the Hall (client+0x8570 == 1) a kind-0
# snowman actor returns al=0 without calling 0x140b7c350, so its hit counter
# (+0x2ED) and dead flag (+0x2E7) never change. All other hits call the
# original actor-hit function and return its result. The stub was entered via
# jmp (not call), so it jumps back to 0x14031b453 instead of executing ret.
IMMUNE_STUB = bytes.fromhex(
    "83be7085000001751080b9e202000000750731c0e96acecefde862dd54fee960cecefd"
)
# Entered by the 5-byte jump replacing the right-click actor speech call at
# 0x14031c544. rcx = &client+0x130f8 (actor vector header), rdx = actor index,
# r8 = output event Vec. Guards: a null header, a null data pointer or an
# out-of-range index take the skip path, so the stub never dereferences an
# uninitialised vector. A valid kind-0 actor (snowman) also skips the call:
# the caller already initialised r8 to an empty Vec, so no speech, sound or
# dialogue is produced. All other kinds call 0x140b83e80 normally. The hook is
# entered via jmp, so every path jumps back to 0x14031c549.
#   0x00 test rcx,rcx / jz skip        0x0e cmp rdx,[rcx+0x10] / jae skip
#   0x05 mov rax,[rcx+8] / test / jz   0x14 rax = [rcx+8] + rdx*0x2f0
#   0x22 cmp byte [rax+0x2e2],0 / jne call
#   0x2b skip: xor eax,eax / jmp      0x32 call: call 0x140b83e80 / jmp
RIGHTCLICK_STUB = (
    bytes.fromhex("4885c97426488b41084885c0741d483b51107317"
                  "4889d04869c0f002000048034108"
                  "80b8e202000000")
    + b"\x75\x07"
    + b"\x31\xc0"
    + b"\xe9" + struct.pack("<i", RIGHTCLICK_RESUME - (RIGHTCLICK_STUB_ADDRESS + 0x32))
    + b"\xe8" + struct.pack("<i", ACTOR_SPEECH - (RIGHTCLICK_STUB_ADDRESS + 0x37))
    + b"\xe9" + struct.pack("<i", RIGHTCLICK_RESUME - (RIGHTCLICK_STUB_ADDRESS + 0x3C))
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    if address != STUB_ADDRESS:
        raise ValueError("chat-notice stub is assembled for the fixed .reloc padding address")
    return STUB


def make_helper(address=HELPER_ADDRESS):
    if address != HELPER_ADDRESS:
        raise ValueError("chat-notice helper is assembled for the fixed .rdata address")
    return HELPER


def make_snowman(address=SNOWMAN_HANDLER):
    if address != SNOWMAN_HANDLER:
        raise ValueError("snowman handler is assembled for the fixed .rdata address")
    return SNOWMAN


def make_immune_stub(address=IMMUNE_STUB_ADDRESS):
    if address != IMMUNE_STUB_ADDRESS:
        raise ValueError("snowman immune stub is assembled for the fixed .rdata address")
    return IMMUNE_STUB


def make_immune_jump(address=IMMUNE_STUB_ADDRESS):
    return relative(b"\xe9", IMMUNE_HOOK, address)


def make_rightclick_stub(address=RIGHTCLICK_STUB_ADDRESS):
    if address != RIGHTCLICK_STUB_ADDRESS:
        raise ValueError("snowman right-click stub is assembled for the fixed .rdata address")
    return RIGHTCLICK_STUB


def make_rightclick_jump(address=RIGHTCLICK_STUB_ADDRESS):
    return relative(b"\xe9", RIGHTCLICK_HOOK, address)


def make_hook_jump(address=STUB_ADDRESS):
    jump = relative(b"\xe9", HOOK, address)
    return jump + b"\x90" * (len(ORIGINAL) - len(jump))


def patch_image(source, rightclick=None):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    include_rightclick = rightclick_enabled() if rightclick is None else bool(rightclick)
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    reloc = next((s for s in pe.sections if s.Name.rstrip(b"\0") == b".reloc"), None)
    if reloc is None:
        raise ValueError("reloc section not found")
    old_size = reloc.Misc_VirtualSize
    spare = reloc.SizeOfRawData - old_size
    stub_address = IMAGE_BASE + reloc.VirtualAddress + old_size
    if stub_address != STUB_ADDRESS:
        raise ValueError("unexpected reloc padding address")
    stub = make_stub(stub_address)
    helper = make_helper()
    snowman = make_snowman()
    immune = make_immune_stub()
    rightclick = make_rightclick_stub() if include_rightclick else b""
    cave = reloc.PointerToRawData + old_size
    if len(stub) > spare:
        raise ValueError("chat-notice stub does not fit reloc padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty reloc padding is unavailable")
    helper_off = pe.get_offset_from_rva(HELPER_ADDRESS - IMAGE_BASE)
    snowman_off = pe.get_offset_from_rva(SNOWMAN_HANDLER - IMAGE_BASE)
    immune_off = pe.get_offset_from_rva(IMMUNE_STUB_ADDRESS - IMAGE_BASE)
    rightclick_off = pe.get_offset_from_rva(RIGHTCLICK_STUB_ADDRESS - IMAGE_BASE)
    if source[helper_off:helper_off + len(helper)] != bytes(len(helper)):
        raise ValueError("expected empty .rdata helper space is unavailable")
    if source[snowman_off:snowman_off + len(snowman)] != bytes(len(snowman)):
        raise ValueError("expected empty .rdata snowman space is unavailable")
    if source[immune_off:immune_off + len(immune)] != bytes(len(immune)):
        raise ValueError("expected empty .rdata immune stub space is unavailable")
    if include_rightclick and source[rightclick_off:rightclick_off + len(rightclick)] != bytes(len(rightclick)):
        raise ValueError("expected empty .rdata right-click stub space is unavailable")
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original error-handler instructions")
    immune_hook = pe.get_offset_from_rva(IMMUNE_HOOK - IMAGE_BASE)
    if source[immune_hook:immune_hook + len(IMMUNE_ORIGINAL)] != IMMUNE_ORIGINAL:
        raise ValueError("unexpected original actor-hit call")
    rightclick_hook = pe.get_offset_from_rva(RIGHTCLICK_HOOK - IMAGE_BASE)
    if include_rightclick and source[rightclick_hook:rightclick_hook + len(RIGHTCLICK_ORIGINAL)] != RIGHTCLICK_ORIGINAL:
        raise ValueError("unexpected original right-click actor speech call")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    result[helper_off:helper_off + len(helper)] = helper
    result[snowman_off:snowman_off + len(snowman)] = snowman
    result[immune_off:immune_off + len(immune)] = immune
    if include_rightclick:
        result[rightclick_off:rightclick_off + len(rightclick)] = rightclick
    result[immune_hook:immune_hook + len(IMMUNE_ORIGINAL)] = make_immune_jump()
    if include_rightclick:
        result[rightclick_hook:rightclick_hook + len(RIGHTCLICK_ORIGINAL)] = make_rightclick_jump()
    header = reloc.get_file_offset()
    struct.pack_into("<I", result, header + 8, reloc.SizeOfRawData)
    struct.pack_into("<I", result, header + 0x24,
                     reloc.Characteristics | 0x20000000)
    result[hook:hook + len(ORIGINAL)] = make_hook_jump(stub_address)
    return bytes(result)


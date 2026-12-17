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
Hall the marker is consumed without spawning. The handler calls the 1602
snowfolk record helper 0x1400dad00(client, &pos) to append a 0x90-byte record
to the snowman/trader vector at client+0x10a58 (cap/ptr/len
+0x10a58/+0x10a60/+0x10a68), then rewrites the new record as snowman kind 1,
variant 0 (0x1400dad00 otherwise creates goblin kind 3, variant 5). The main
stub lives in the unused `.reloc` padding at 0x142b8e794 (106 of 108 bytes);
the helper and snowman handler live in the `.rdata` zero run at
0x14262e440 / 0x14262e500 (executable via styled-chat-format; memory mode maps
the patched page RWX).
Exact 2026121602 build only (SHA-256 ddda...23bd).
"""
import hashlib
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
HELPER_ADDRESS = 0x14262E440
SNOWMAN_HANDLER = 0x14262E500
REALM_OFFSET = 0x8570

STUB = bytes.fromhex(
    "4c8b8c24680200004983f903724f4c8b9424600200006641813a01020f858afca9ff6641c702c2a7488b4c24704c89d24d89"
    "c8e8e44f73fd488b9424580200004885d27413488b8c246002000041b801000000e83493befee99ffa7afd488b8424c00100"
    "00e9ab327bfd"
)
HELPER = bytes.fromhex(
    "6641813a01037538488b4c247083b970850000017505e8a5000000488b9424580200004885d27413488b8c246002000041b8"
    "01000000e8a59614ffe910fed0fd488b8424c0010000e91c36d1fd"
)
# rcx = client. Spawns a snowman NPC 3 blocks east/south of the player:
# calls 0x1400dad00(client, &pos) to append a 0x90-byte record to the snowfolk
# vector at client+0x10a58, then patches the new record to kind 1 (snowman),
# variant 0, state 0. 1602 has no snowman monster mob kind (see
# docs/ENTITIES.md); snowmen are 0x90-byte snowfolk records rendered from the
# snowman model key.
SNOWMAN = bytes.fromhex(
    "4989ca4883ec384c89542430b800004040660f6ec8f3410f108250450100f30f58c1f30f11442420f3410f108254450100f3"
    "0f11442424f3410f108258450100f30f58c1f30f11442428488d5424204c89d1e8a9c7aafd4c8b542430498b8a600a0100"
    "4869c0900000004801c1c6818c00000001c6818d00000000c78188000000000000004883c438c3"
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


def make_hook_jump(address=STUB_ADDRESS):
    jump = relative(b"\xe9", HOOK, address)
    return jump + b"\x90" * (len(ORIGINAL) - len(jump))


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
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
    cave = reloc.PointerToRawData + old_size
    if len(stub) > spare:
        raise ValueError("chat-notice stub does not fit reloc padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty reloc padding is unavailable")
    helper_off = pe.get_offset_from_rva(HELPER_ADDRESS - IMAGE_BASE)
    snowman_off = pe.get_offset_from_rva(SNOWMAN_HANDLER - IMAGE_BASE)
    if source[helper_off:helper_off + len(helper)] != bytes(len(helper)):
        raise ValueError("expected empty .rdata helper space is unavailable")
    if source[snowman_off:snowman_off + len(snowman)] != bytes(len(snowman)):
        raise ValueError("expected empty .rdata snowman space is unavailable")
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original error-handler instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    result[helper_off:helper_off + len(helper)] = helper
    result[snowman_off:snowman_off + len(snowman)] = snowman
    header = reloc.get_file_offset()
    struct.pack_into("<I", result, header + 8, reloc.SizeOfRawData)
    struct.pack_into("<I", result, header + 0x24,
                     reloc.Characteristics | 0x20000000)
    result[hook:hook + len(ORIGINAL)] = make_hook_jump(stub_address)
    return bytes(result)

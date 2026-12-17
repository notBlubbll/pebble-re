"""Inject server presence notices into the local chat log with a custom color (2026121602).

The local server sends notices as an `error` message carrying a two-byte
control prefix (0x01 0x02), a one-byte color code (0-9a-f), and the text. The
client's Error handler arm at 0x140341AA1 is hooked; matching messages are
rewritten in place to UTF-8 `§<color><text>` and printed through the local
chat printer 0x1402C37B0, then the original error string is skipped. Non-matching
errors execute the original handler unchanged.

The stub lives in the unused .reloc padding (0x6C bytes; stub is 102 bytes);
the hook is at the Error-message arm of the server-message dispatcher. Exact
2026121602 build only (SHA-256 ddda...23bd).
"""
import hashlib
from pathlib import Path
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
NEXT_MESSAGE = 0x14033E27D                     # message loop after error arm
MARKER = b"\x01\x02"
STUB = bytes.fromhex(
    "4c8b8c24680200004983f903724b4c8b9424600200006641813a0102753b6641c702c2a7488b"
    "4c24704c89d24d89c8e8e84f73fd488b9424580200004885d27413488b8c246002000041b801"
    "000000e83893befee990fa7afd488b8424c0010000e9af327bfd"
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    if address != STUB_ADDRESS:
        raise ValueError("chat-notice stub is assembled for the fixed .reloc padding address")
    return STUB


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
    cave = reloc.PointerToRawData + old_size
    if len(stub) > spare:
        raise ValueError("chat-notice stub does not fit reloc padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty reloc padding is unavailable")
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original error-handler instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    header = reloc.get_file_offset()
    struct.pack_into("<I", result, header + 8, reloc.SizeOfRawData)
    struct.pack_into("<I", result, header + 0x24,
                     reloc.Characteristics | 0x20000000)
    result[hook:hook + len(ORIGINAL)] = make_hook_jump(stub_address)
    return bytes(result)

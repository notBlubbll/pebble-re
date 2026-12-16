"""Inject server presence notices into the local chat log with a custom color.

The local server sends notices as an `error` message carrying a two-byte
control prefix (0x01 0x02), a one-byte color code (0-9a-f), and the text. The
client's error handler at 0x1402a56c9 is hooked; matching messages are rewritten
in place to UTF-8 `§<color><text>` and printed through the local chat printer
0x14021c670 (the same routine used by `.godmode`), then the original error
string is skipped. Non-matching errors execute the original handler unchanged.

The stub lives in the unused .reloc padding (104 bytes); the hook is at the
error-message arm of the server-message dispatcher. Exact 2026121207 build only.
"""
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000
HOOK = 0x1402A56C9
ORIGINAL = bytes.fromhex("488b8424f8000000")   # mov rax, [rsp+0xf8]
RESUME = 0x1402A56D1
STUB_ADDRESS = 0x142705F98                     # .reloc VA + old virtual size
PRINTER = 0x14021C670                          # local chat printer
DEALLOC = 0x1413541B0                          # Rust allocator dealloc
NEXT_MESSAGE = 0x14029F640                     # message loop after error arm
MARKER = b"\x01\x02"


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    code = bytearray()
    fixups = []

    def emit(data):
        code.extend(data)

    def rel32(opcode, target):
        fixups.append((len(code), opcode, target))
        code.extend(opcode + b"\0\0\0\0")

    emit(bytes.fromhex("4c8b8c2448020000"))      # mov r9, [rsp+0x248] (len)
    emit(bytes.fromhex("4983f903"))              # cmp r9, 3
    jb_at = len(code)
    emit(b"\x72\x00")                           # jb .orig
    emit(bytes.fromhex("4c8b942440020000"))      # mov r10, [rsp+0x240] (ptr)
    emit(bytes.fromhex("6641813a0102"))          # cmp word [r10], 0x0201
    jne_at = len(code)
    emit(b"\x75\x00")                           # jne .orig
    # Replace the 2-byte marker with UTF-8 section sign; byte +2 is the color.
    emit(bytes.fromhex("6641c702c2a7"))          # mov word [r10], 0xa7c2
    emit(bytes.fromhex("488b4c2470"))            # mov rcx, [rsp+0x70] (client)
    emit(bytes.fromhex("4c89d2"))                # mov rdx, r10
    emit(bytes.fromhex("4d89c8"))                # mov r8, r9 (full length)
    rel32(b"\xe8", PRINTER)                     # call chat printer
    emit(bytes.fromhex("488b8c2440020000"))      # mov rcx, [rsp+0x240] (ptr)
    emit(bytes.fromhex("488b942438020000"))      # mov rdx, [rsp+0x238] (cap)
    emit(bytes.fromhex("41b801000000"))          # mov r8d, 1
    rel32(b"\xe8", DEALLOC)                     # free the message String
    rel32(b"\xe9", NEXT_MESSAGE)                # jmp message loop
    orig_at = len(code)
    emit(bytes.fromhex("488b8424f8000000"))      # mov rax, [rsp+0xf8]
    rel32(b"\xe9", RESUME)                      # jmp original continuation
    for pos in (jb_at, jne_at):
        disp = orig_at - (pos + 2)
        if not -128 <= disp <= 127:
            raise ValueError("short branch out of range")
        code[pos + 1] = disp & 0xff
    for pos, opcode, target in fixups:
        struct.pack_into("<i", code, pos + 1,
                         target - (address + pos + 5))
    return bytes(code)


def make_hook_jump(address=STUB_ADDRESS):
    jump = relative(b"\xe9", HOOK, address)
    return jump + b"\x90" * (len(ORIGINAL) - len(jump))


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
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

"""Inject server presence notices and hub commands into the local chat log.

The local server sends notices as an `error` message carrying a two-byte
control prefix (0x01 0x02), a one-byte color code (0-9a-f), and the text. The
client's error handler at 0x1402a56c9 is hooked; matching messages are rewritten
in place to UTF-8 `A<color><text>` and printed through the local chat printer
0x14021c670 (the same routine used by `.godmode`), then the original error
string is skipped. Non-matching errors execute the original handler unchanged.

A second marker `0x01 0x03` invokes the client's local summon handler
0x1400651d0 with the single argument `snowman` (mob 33), used by the local
server to put one snowman in the Hall when a player joins.

The main stub lives in the unused .reloc padding (104 bytes); the small summon
helper lives in the PE-header slack at 0x380 (after the /v bridge at 0x318).
Exact 2026121207 build only.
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
HELPER_OFFSET = 0x380                          # PE header slack after v-trigger stub
HELPER_ADDRESS = IMAGE_BASE + HELPER_OFFSET
PRINTER = 0x14021C670                          # local chat printer
SUMMON_HANDLER = 0x1400651D0                   # local /summon handler
DEALLOC = 0x1413541B0                          # Rust allocator dealloc
NEXT_MESSAGE = 0x14029F640                     # message loop after error arm
MARKER = b"\x01\x02"
SUMMON_MARKER = b"\x01\x03"


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    code = bytearray()
    fixups = []

    def emit(data):
        code.extend(data)

    def rel32(opcode, target):
        fixups.append((len(code), len(opcode), target))
        code.extend(opcode + b"\0\0\0\0")

    emit(bytes.fromhex("4c8b8c2448020000"))      # mov r9, [rsp+0x248] (len)
    emit(bytes.fromhex("4983f903"))              # cmp r9, 3
    jb_at = len(code)
    emit(b"\x72\x00")                           # jb .orig
    emit(bytes.fromhex("4c8b942440020000"))      # mov r10, [rsp+0x240] (ptr)
    emit(bytes.fromhex("6641813a0102"))          # cmp word [r10], 0x0201
    rel32(b"\x0f\x85", HELPER_ADDRESS)          # jne helper (other markers)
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
    for pos, _oplen, target in fixups:
        pass
    disp = orig_at - (jb_at + 2)
    if not -128 <= disp <= 127:
        raise ValueError("short branch out of range")
    code[jb_at + 1] = disp & 0xff
    for pos, oplen, target in fixups:
        struct.pack_into("<i", code, pos + oplen,
                         target - (address + pos + oplen + 4))
    return bytes(code)


def make_helper(address=HELPER_ADDRESS):
    code = bytearray()
    fixups = []

    def emit(data):
        code.extend(data)

    def rel32(opcode, target):
        fixups.append((len(code), len(opcode), target))
        code.extend(opcode + b"\0\0\0\0")

    emit(bytes.fromhex("6641813a0103"))          # cmp word [r10], 0x0301
    jne_at = len(code)
    emit(b"\x75\x00")                           # jne .orig
    # Only spawn the snowman while the client is actually in the Hall
    # (realm discriminant at client+0x3bc8 == 1).
    emit(bytes.fromhex("488b4c2470"))            # mov rcx, [rsp+0x70] (client)
    emit(bytes.fromhex("83b9c83b000001"))        # cmp dword [rcx+0x3bc8], 1
    skip_at = len(code)
    emit(b"\x75\x00")                           # jne .skip_summon
    # Call the local /summon handler with one arg slice: ("snowman", 7).
    emit(bytes.fromhex("4883ec30"))              # sub rsp, 0x30 (shadow + slice)
    lea_at = len(code)
    emit(b"\x48\x8d\x05" + b"\0" * 4)           # lea rax, [rip+snowman_string]
    emit(bytes.fromhex("4889442420"))            # mov [rsp+0x20], rax
    emit(bytes.fromhex("48c744242807000000"))    # mov qword [rsp+0x28], 7
    emit(bytes.fromhex("488d542420"))            # lea rdx, [rsp+0x20]
    emit(bytes.fromhex("41b801000000"))          # mov r8d, 1
    emit(bytes.fromhex("4531c9"))                # xor r9d, r9d
    rel32(b"\xe8", SUMMON_HANDLER)              # call local summon handler
    emit(bytes.fromhex("4883c430"))              # add rsp, 0x30
    skip_label = len(code)
    emit(bytes.fromhex("488b8c2440020000"))      # mov rcx, [rsp+0x240] (ptr)
    emit(bytes.fromhex("488b942438020000"))      # mov rdx, [rsp+0x238] (cap)
    emit(bytes.fromhex("41b801000000"))          # mov r8d, 1
    rel32(b"\xe8", DEALLOC)                     # free the message String
    rel32(b"\xe9", NEXT_MESSAGE)                # jmp message loop
    orig_at = len(code)
    emit(bytes.fromhex("488b8424f8000000"))      # mov rax, [rsp+0xf8]
    rel32(b"\xe9", RESUME)                      # jmp original continuation
    disp = orig_at - (jne_at + 2)
    if not -128 <= disp <= 127:
        raise ValueError("short branch out of range")
    code[jne_at + 1] = disp & 0xff
    skip_disp = skip_label - (skip_at + 2)
    if not -128 <= skip_disp <= 127:
        raise ValueError("short branch out of range")
    code[skip_at + 1] = skip_disp & 0xff
    str_at = len(code)
    code.extend(b"snowman")
    struct.pack_into("<i", code, lea_at + 3,
                     address + str_at - (address + lea_at + 7))
    for pos, oplen, target in fixups:
        struct.pack_into("<i", code, pos + oplen,
                         target - (address + pos + oplen + 4))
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
    helper = make_helper(HELPER_ADDRESS)
    cave = reloc.PointerToRawData + old_size
    if len(stub) > spare:
        raise ValueError("chat-notice stub does not fit reloc padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty reloc padding is unavailable")
    if HELPER_OFFSET + len(helper) > pe.OPTIONAL_HEADER.SizeOfHeaders:
        raise ValueError("chat-notice helper does not fit PE header slack")
    if source[HELPER_OFFSET:HELPER_OFFSET + len(helper)] != bytes(len(helper)):
        raise ValueError("expected empty PE header slack is unavailable")
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original error-handler instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    result[HELPER_OFFSET:HELPER_OFFSET + len(helper)] = helper
    header = reloc.get_file_offset()
    struct.pack_into("<I", result, header + 8, reloc.SizeOfRawData)
    struct.pack_into("<I", result, header + 0x24,
                     reloc.Characteristics | 0x20000000)
    result[hook:hook + len(ORIGINAL)] = make_hook_jump(stub_address)
    return bytes(result)

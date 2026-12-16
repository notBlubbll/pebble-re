"""Unblock `/summon` in connected sessions and `.s <mob>` in plain chat (1207).

In a connected realm the command dispatcher takes the common-command route at
0x140069553 for length-7 tokens; it only knows `/friend` and `/unmute`, so
`/summon` falls through to "That command is unavailable in this session."
The alternate local parser route already has a `/summon` handler (0x1400651d0)
and expects rcx=client, rdx=arg slices, r8=arg count. This hook intercepts the
unmatched length-7 path, checks `/summon`, calls that handler with the parsed
argument vector, and returns through the normal command epilogue. Everything
else still reaches the original unavailable-message arm.

A second hook on the connected plain-chat path (0x140038e32) makes `.s <mob>
[args]` invoke the same local summon handler directly, so `.s` can spawn mobs
client-side without sending anything upstream. The first argument is matched
case-insensitively against the client's own 35-name summon table, or parsed as
a mob id (0-25 client mob-kind values, then 26-34 for the special-name mobs:
26 pig, 27 skeleton, 28 red_skeleton, 29 goblin, 30 mage, 31 trader, 32 frog,
33 snowman, 34 sneak_chest). Anything else (`.s item ...`, item specs, other
text) keeps the original plain-chat path to the proxy.
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000
HOOK = 0x14006957B
ORIGINAL = bytes.fromhex("0f8580040000")
STUB_ADDRESS = 0x1424BD610
SEND = 0x1411A1A70
SUMMON_SYNC_NONCE = 0x53594E43          # ping nonce read by the local server
SUMMON_SYNC_HELPER = 0x1426EF5CD        # .rsrc spare after slash-prefix WE_STUB
STUB = bytes.fromhex(
    "813f2f73756d753366817f046d6f752b807f066e75254889f1e800000000488b9424880100004883c2104d8d47ff4531c9e8"
    "8f7bbafde91bf1bafde9b6c3bafd"
)
FIXUPS = (
    (0x19, 0x1A, SUMMON_SYNC_HELPER),
    (49, 50, 0x1400651D0),
    (54, 55, 0x14006C761),
    (59, 60, 0x140069A01),
)

# Connected plain-chat hook: replicate `mov rcx,rbx; mov rdx,rdi;
# call 0x140deefd0` for every line, except `.s`/`.S` whose first token is a
# mob name (35-entry table at 0x141f366b0, excluding `item`). Those call the
# local `/summon` handler directly with slices of the remaining arguments.
DOT_HOOK = 0x140038E32
DOT_ORIGINAL = bytes.fromhex("4889d94889fae89361db00")
DOT_STUB_OFFSET = 0x40
DOT_STUB_ADDRESS = STUB_ADDRESS + DOT_STUB_OFFSET
DOT_STUB = bytes.fromhex(
    "4883ff020f8240010000803b2e0f85370100008a43010c203c730f852a0100004883ff02740f8a43"
    "023c2074083c090f85150100004881ec000100004c8d43024c8d0c3b4531d24183fa0f73484d39c8"
    "7343418a003c2074043c09750549ffc0ebeb4c89d148c1e1044c89040c4d89c34d39c87310418a00"
    "3c2074093c09740549ffc0ebeb4c89c04c29d84889440c0841ffc2ebb244899424f00000004585d2"
    "0f84b40000004c8b04244c8b4c24084c8d15cb0000004983f901724a4983f909774431c031c9410f"
    "b6140883ea3083fa0977336bc00a01d0ffc14c39c972e783f8227776488d159b0000000fb60402c1"
    "e004498b1402498b4c02084889142448894c2408eb544531db4183fb237334498b42084c39c87522"
    "498b1231c9418a04083c4172063c5a770204203a040a750a48ffc14c39c972e5eb204983c21041ff"
    "c3ebc64881c4000100004889d94889fae82b1893fee993b6b7fd488b8c2468010000e8000000004889"
    "e2448b8424f00000004531c9e80b7abafd4881c400010000e98e0fb8fd0b0a0d0c0e0f101108121314"
    "151718191a1b1c1d1e1f22202116000102030405060709"
)
DOT_FIXUPS = (
    (0xAF, 0xB2, 0x141F366B0),   # lea r10, [rip + T1 table]
    (0x150, 0x151, 0x140DEEFD0),
    (0x155, 0x156, 0x140038E3D),
    (0x162, 0x163, SUMMON_SYNC_HELPER),
    (0x175, 0x176, 0x1400651D0),
    (0x181, 0x182, 0x14003E75F),
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_sync_helper(address=SUMMON_SYNC_HELPER):
    """Return a tiny helper: rcx=client -> send ping nonce via v.send.

    Lives in the .rsrc spare bytes appended to slash-prefix's WE_STUB, which
    already maps that section executable. Preserves rcx so callers can call
    the summon handler right after.
    """
    code = bytearray(b"\x51")                      # push rcx (client)
    code += bytes.fromhex("488d8980060000")          # lea rcx, [rcx+0x680]
    code += b"\x68" + struct.pack("<I", SUMMON_SYNC_NONCE)  # push nonce
    code += bytes.fromhex("6a48")                    # push 0x48 (ping variant)
    code += bytes.fromhex("4889e2")                  # mov rdx, rsp
    code += relative(b"\xe8", address + len(code), SEND)
    code += bytes.fromhex("4883c410")                # add rsp, 0x10
    code += bytes.fromhex("59c3")                    # pop rcx; ret
    return bytes(code)


def make_stub(address=STUB_ADDRESS):
    stub = bytearray(STUB)
    for _pos, disp_at, target in FIXUPS:
        struct.pack_into("<i", stub, disp_at, target - (address + disp_at + 4))
    return bytes(stub)


def make_dot_stub(address=DOT_STUB_ADDRESS):
    stub = bytearray(DOT_STUB)
    for _pos, disp_at, target in DOT_FIXUPS:
        struct.pack_into("<i", stub, disp_at, target - (address + disp_at + 4))
    return bytes(stub)


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    rdata = next((s for s in pe.sections if s.Name.rstrip(b"\0") == b".rdata"), None)
    if rdata is None:
        raise ValueError("rdata section not found")
    old_size = rdata.Misc_VirtualSize
    spare = rdata.SizeOfRawData - old_size
    cave = rdata.PointerToRawData + old_size
    stub_address = IMAGE_BASE + rdata.VirtualAddress + old_size
    if stub_address != STUB_ADDRESS:
        raise ValueError("unexpected rdata padding address")
    stub = make_stub(stub_address)
    dot_stub = make_dot_stub()
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    dot_hook = pe.get_offset_from_rva(DOT_HOOK - IMAGE_BASE)
    if spare < len(stub) or source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty rdata padding is unavailable")
    if DOT_STUB_OFFSET + len(dot_stub) > spare:
        raise ValueError("dot-summon stub does not fit rdata padding")
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original hook instructions")
    if source[dot_hook:dot_hook + len(DOT_ORIGINAL)] != DOT_ORIGINAL:
        raise ValueError("unexpected original dot-hook instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    result[cave + DOT_STUB_OFFSET:cave + DOT_STUB_OFFSET + len(dot_stub)] = dot_stub
    struct.pack_into("<I", result, rdata.get_file_offset() + 8, rdata.SizeOfRawData)
    chars = struct.unpack_from("<I", result, rdata.get_file_offset() + 0x24)[0]
    struct.pack_into("<I", result, rdata.get_file_offset() + 0x24, chars | 0x20000000)
    result[hook:hook + len(ORIGINAL)] = relative(b"\xe9", HOOK, stub_address) + b"\x90"
    dot_jump = relative(b"\xe9", DOT_HOOK, DOT_STUB_ADDRESS)
    result[dot_hook:dot_hook + len(DOT_ORIGINAL)] = dot_jump + b"\x90" * (len(DOT_ORIGINAL) - len(dot_jump))
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        modified = patch_image(args.source.read_bytes())
        with args.output.open("xb") as out:
            out.write(modified)
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        parser.exit(1, f"Not patched: {exc}\n")
    print(f"Created {args.output}")


if __name__ == "__main__":
    main()

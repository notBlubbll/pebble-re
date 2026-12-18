"""Automatic Night Vision effect in the Hall for the 2026121602 client.

The client keeps active potion effects in a vector at client+0x13d70
(capacity), +0x13d78 (pointer) and +0x13d80 (length); each 8-byte entry is
``{u8 id, f32 seconds_left}``.  Effect id 4 is Night Vision (``ui/effect_night``)
and the game's apply routine at ``0x1401ab430(client, effect_id)`` adds or
refreshes an entry.  The per-tick player update function 0x1402c78b0 decrements
every effect's remaining time by 1/60 s per tick.

This mod hooks the per-tick store at 0x1402d92b1 (between the speed-command
stat hook and the slash-prefix tick hook; 8 bytes, ``movss [rsi+0x145f0],
xmm1``) with a small stub in the free ``.data`` tail after online-list-style's
8-byte colour globals.  The stub:

* runs the overwritten ``movss`` instruction first;
* in the Hall (``client+0x8570 == 1``) counts ticks in a 16-bit counter placed
  in zero-filled ``.bss`` space (the mod extends ``.bss`` VirtualSize from
  0x560 to 0x600; no file bytes exist for .bss, so the counter starts at 0);
* every 1799 ticks (~30 s at the client's 1/60 s tick) calls the effect apply
  routine twice, then sets the shared generic-effect refresh ceiling from
  8.0 s to 30.0 s, so the second call raises Night Vision's duration to 30 s
  (the first call adds an entry with 8 s when missing; the refresh ceiling is
  at 0x1423470e0, read by ``maxss`` in the apply routine);
* resets the counter to 0 when not in the Hall, so re-entering the Hall applies
  Night Vision immediately;
* jumps back to 0x1402d92b9 (the next instruction, or slash-prefix's tick hook
  when that mod is loaded).

The stub is 71 bytes and fits in the 72-byte free .data tail
0x14233b3b8..0x14233b400; the mod marks .data executable (its section header
is not touched by any other built-in mod).  Exact 2026121602 build only
(SHA-256 ddda...23bd).
"""
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
HOOK = 0x1402D92B1
HOOK_ORIGINAL = bytes.fromhex("f30f118ef0450100")  # movss [rsi+0x145f0], xmm1
HOOK_RESUME = 0x1402D92B9
APPLY_EFFECT = 0x1401AB430
STUB_ADDRESS = 0x14233B3B8                         # free .data tail after color-globals
STATE_ADDRESS = 0x142B5F580                         # extended zero-filled .bss
MAX_DURATION_VA = 0x1423470E0
MAX_DURATION_ORIGINAL = bytes.fromhex("00000041")   # 8.0f
MAX_DURATION_PATCH = bytes.fromhex("0000f041")      # 30.0f
DATA_CHARS_OFFSET = 0x1D4
DATA_CHARS_ORIGINAL = bytes.fromhex("400000c0")
DATA_CHARS_PATCH = bytes.fromhex("400000e0")
BSS_VSIZE_OFFSET = 0x258
BSS_VSIZE_ORIGINAL = bytes.fromhex("60050000")
BSS_VSIZE_PATCH = bytes.fromhex("00060000")
STUB = bytes.fromhex(
    "f30f118ef0450100"          # movss [rsi+0x145f0], xmm1
    "80be7085000001"            # cmp byte [rsi+0x8570], 1
    "7528"                      # jne not_hall
    "66ff0db0418200"            # dec word [rip+STATE_ADDRESS]
    "7928"                      # jns done
    "66c705a54182000607"        # mov word [rip+STATE_ADDRESS], 1798
    "4889f1"                    # mov rcx, rsi
    "b204"                      # mov dl, 4
    "e84b00e7fd"                # call 0x1401ab430
    "4889f1"                    # mov rcx, rsi
    "b204"                      # mov dl, 4
    "e84100e7fd"                # call 0x1401ab430
    "eb09"                      # jmp done
    "31c0"                      # xor eax, eax
    "66890586418200"            # mov word [rip+STATE_ADDRESS], ax
    "e9badef9fd"                # jmp 0x1402d92b9
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub():
    return STUB


def make_hook_jump():
    jump = relative(b"\xe9", HOOK, STUB_ADDRESS)
    return jump + b"\x90" * (len(HOOK_ORIGINAL) - len(jump))


def patch_image(source):
    """Return the patched executable (for tests and direct patcher parity)."""
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    pe = pefile.PE(data=bytes(source), fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    stub_off = pe.get_offset_from_rva(STUB_ADDRESS - IMAGE_BASE)
    if source[stub_off:stub_off + len(STUB)] != bytes(len(STUB)):
        raise ValueError("expected empty .data tail is unavailable")
    hook_off = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if source[hook_off:hook_off + len(HOOK_ORIGINAL)] != HOOK_ORIGINAL:
        raise ValueError("unexpected original night-vision hook instructions")
    max_off = pe.get_offset_from_rva(MAX_DURATION_VA - IMAGE_BASE)
    if source[max_off:max_off + 4] != MAX_DURATION_ORIGINAL:
        raise ValueError("unexpected effect duration constant")
    if source[DATA_CHARS_OFFSET:DATA_CHARS_OFFSET + 4] != DATA_CHARS_ORIGINAL:
        raise ValueError("unexpected .data characteristics")
    if source[BSS_VSIZE_OFFSET:BSS_VSIZE_OFFSET + 4] != BSS_VSIZE_ORIGINAL:
        raise ValueError("unexpected .bss VirtualSize")
    result = bytearray(source)
    result[DATA_CHARS_OFFSET:DATA_CHARS_OFFSET + 4] = DATA_CHARS_PATCH
    result[BSS_VSIZE_OFFSET:BSS_VSIZE_OFFSET + 4] = BSS_VSIZE_PATCH
    result[max_off:max_off + 4] = MAX_DURATION_PATCH
    result[stub_off:stub_off + len(STUB)] = STUB
    result[hook_off:hook_off + len(HOOK_ORIGINAL)] = make_hook_jump()
    return bytes(result)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="unmodified 2026121602 Pebble.exe")
    parser.add_argument("output", type=Path, help="new output file; must not already exist")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("source and output must be different files")
    try:
        modified = patch_image(args.source.read_bytes())
        with args.output.open("xb") as out:
            out.write(modified)
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        parser.exit(1, f"Not patched: {exc}\n")
    print(f"Created {args.output}; no existing executable was replaced.")


if __name__ == "__main__":
    main()

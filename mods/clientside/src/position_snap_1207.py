"""Shared 1602 position-snap emitter used by the `/back` and `/tp <player>` stubs.

One implementation so the two local commands cannot drift into two different
dynamic-position writers.  The emitted code expects `r8` to hold the client
pointer and clobbers only volatile registers (`rax`, `rcx`, `xmm0-3`).

It writes the source position into the live position, previous-position and
velocity fields, and adds 0.5 to y (the stock 1207 `/back` did the same so the
player does not land inside the block they died on).
"""
import struct

POSITION = 0x14550
PREVIOUS = 0x1455C
VELOCITY = 0x14568


def _load_relative(source):
    return (b"\xf3\x41\x0f\x10\x88" + struct.pack("<I", source)      # movss xmm1,[r8+src]
            + b"\xf3\x41\x0f\x10\x90" + struct.pack("<I", source + 4)  # movss xmm2,[r8+src+4]
            + b"\xf3\x41\x0f\x10\x98" + struct.pack("<I", source + 8))  # movss xmm3,[r8+src+8]


def _load_register(base="rsi"):
    if base != "rsi":
        raise ValueError("only rsi is supported")
    return (b"\xf3\x0f\x10\x0e"        # movss xmm1,[rsi]
            b"\xf3\x0f\x10\x56\x04"    # movss xmm2,[rsi+4]
            b"\xf3\x0f\x10\x5e\x08")   # movss xmm3,[rsi+8]


def _writes(destination=POSITION):
    code = bytearray()
    code += b"\xb8\x00\x00\x00\x3f"                             # mov eax, 0x3f000000
    code += b"\x66\x0f\x6e\xc0"                                 # movd xmm0, eax
    code += b"\xf3\x0f\x58\xd0"                                 # addss xmm2, xmm0
    code += b"\xf3\x41\x0f\x11\x88" + struct.pack("<I", destination)
    code += b"\xf3\x41\x0f\x11\x90" + struct.pack("<I", destination + 4)
    code += b"\xf3\x41\x0f\x11\x98" + struct.pack("<I", destination + 8)
    code += b"\xf3\x41\x0f\x11\x88" + struct.pack("<I", destination + 0xC)
    code += b"\xf3\x41\x0f\x11\x90" + struct.pack("<I", destination + 0x10)
    code += b"\xf3\x41\x0f\x11\x98" + struct.pack("<I", destination + 0x14)
    code += b"\x0f\x57\xc0"                                     # xorps xmm0, xmm0
    code += b"\x41\x0f\x11\x80" + struct.pack("<I", VELOCITY)          # movlps [vel],xmm0
    code += b"\xf3\x41\x0f\x11\x80" + struct.pack("<I", VELOCITY + 8)  # movss [vel+8],xmm0
    return bytes(code)


def make_snap(source, destination=POSITION):
    """Snap `r8`'s player to the position at `[r8+source]`."""
    return _load_relative(source) + _writes(destination)


def make_snap_register(base="rsi", destination=POSITION):
    """Snap `r8`'s player to the position at `[base]`."""
    return _load_register(base) + _writes(destination)

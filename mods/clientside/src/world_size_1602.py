"""Opt-in world-size control for the 2026121602 client (experimental).

The client keeps its horizontal world extent as a chunk-grid width ``S`` in
``World+0x1724`` (world constructor ``0x1416fbb50`` stores the ``edx`` argument
there; the PBW1 writer ``0x14172dfbb`` reads it back from ``rdi+0x1724``).  One
chunk is 16 blocks, so the horizontal wrap period is ``S * 16`` blocks.

The layout builder ``0x14171bf00`` hard-codes one width per layout mode:

    mode 0  PEBBLE_LAYOUT=normal     0x14171bf75  mov edx, 0x4e   78 chunks = 1248 blocks
    mode 1  legacy flag set         0x14171c10f  mov edx, 0x18   24 chunks =  384 blocks
                                   0x14171c1d3  mov edx, 0x18   (second branch, same value)
    mode 2                          0x14171bfa6  mov edx, 0x9c  156 chunks = 2496 blocks
    mode 3  PEBBLE_LAYOUT=streamed  0x14171bfee  mov r8d, 0x9c  156 chunks = 2496 blocks

Mode 0/1/2 pass their value straight to ``0x140e816f0``, which forwards it to
the world constructor (``mov edi, edx`` at ``0x140e8176f``, call at
``0x140e81788``).  Mode 3 goes through ``0x1417190a0`` (``mov edx, ebx`` at
``0x1417190e3``, call at ``0x1417190e5``).  With neither ``PEBBLE_LAYOUT`` nor
the legacy flag set the selector ``0x14171f4e0`` returns mode 3, i.e. the
default network world is 2496 blocks wide and wraps there; the legacy flag
selects mode 1 (384 blocks, the Python GUI client's default wire wrap).

This module patches every immediate operand that differs from the requested
width, so every layout mode builds the same requested width.  The minimum is
112 blocks (7 chunks): at 32 blocks the terrain structure placement range
`gen_range(48 .. S*16-48)` is empty and fastrand panics, which the client
reports as "Could not build that realm.".  It is an opt-in experiment: it is not part of
``build_pbmod.default_mods`` and does not change the default roster.

Not controlled here: the Hall's fixed 128x128 template, and any world that is
not built by this layout builder (for example an offline PBW1 save, whose
header carries its own S).
"""
import hashlib

import pefile

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
TARGET_BUILD = 2026121602

# (name, VA of the instruction, original bytes, offset of the imm32 operand)
SITES = (
    ("mode0-normal", 0x14171BF75, bytes.fromhex("ba4e000000"), 1),
    ("mode1-legacy-a", 0x14171C10F, bytes.fromhex("ba18000000"), 1),
    ("mode1-legacy-b", 0x14171C1D3, bytes.fromhex("ba18000000"), 1),
    ("mode2", 0x14171BFA6, bytes.fromhex("ba9c000000"), 1),
    ("mode3-streamed", 0x14171BFEE, bytes.fromhex("41b89c000000"), 2),
)

CHUNK = 16
# Terrain structure placement in 0x141150a80 computes gen_range(48 .. S*16-48)
# (0x141150aee reads World+0x1724, 0x141150af5 shl 4, 0x141150b41 lea r10d,
# [r11-0x30], panic at 0x141150b7d): S*16-48 must be > 48, so S >= 7.
# The PBW1 loader separately rejects S outside 1..256 (0x14172be9b).
MIN_CHUNKS = 7
MAX_CHUNKS = 256
MIN_BLOCKS = MIN_CHUNKS * CHUNK
MAX_BLOCKS = MAX_CHUNKS * CHUNK


def _offset(pe, va):
    return pe.get_offset_from_rva(va - IMAGE_BASE)


def make_patches(source, blocks):
    """Return the five byte patches for a world `blocks` wide, or raise."""
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    if type(blocks) is not int or blocks % CHUNK or not MIN_BLOCKS <= blocks <= MAX_BLOCKS:
        raise ValueError(
            f"world size must be a multiple of {CHUNK} in {MIN_BLOCKS}..{MAX_BLOCKS} "
            f"blocks; below {MIN_BLOCKS} the terrain structure range "
            f"48..S*16-48 is empty (fastrand panic)")
    chunks = blocks // CHUNK
    pe = pefile.PE(data=bytes(source), fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    patches = []
    for name, va, original, operand in SITES:
        offset = _offset(pe, va)
        if source[offset:offset + len(original)] != original:
            raise ValueError(f"{name}: unexpected original bytes at {va:#x}")
        patch = bytearray(original)
        patch[operand:operand + 4] = chunks.to_bytes(4, "little")
        if bytes(patch) != original:  # a no-op patch is invalid in a .pbmod
            patches.append({"name": name, "va": va,
                            "original": original, "patch": bytes(patch)})
    return patches


def make_mod(source, blocks):
    """Return a pbmod-style mod dict for the launcher's opt-in roster slot."""
    patches = make_patches(source, blocks)
    return {
        "name": "world-size",
        "version": "0.1.0",
        "target_build": TARGET_BUILD,
        "target_sha256": SOURCE_SHA256,
        "description": (f"Experimental: sets the client's world chunk-grid width to "
                        f"{blocks // CHUNK} chunks ({blocks} blocks) in every layout "
                        f"mode, moving the horizontal wrap. Throwaway saves only."),
        "patches": patches,
    }

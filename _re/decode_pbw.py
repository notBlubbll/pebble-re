r"""decode_pbw.py - parse the PBW1 offline world chunk file.

PBW1 is the block payload inside a save's ``world.bin.gz`` (the file itself
is gzip-compressed PBW1).  Layout, recovered from the 1207 loader
``sub_1412c15e0`` / writer ``sub_1412c2ac0`` (see docs/src/world/WORLD.md section 9)::

    offset  size  field
         0     4  magic "PBW1" (LE dword 0x31574250)
         4     4  u32 S   horizontal size in 16-block chunks, 1..256
         8   ...  exactly S*S*8 chunk records, chunk_index =
                  (z_chunk * S + x_chunk) * 8 + y_chunk

    record flag byte:
        0x00  uniform chunk:  u16 state            (whole chunk)
        else  full chunk:     4096 * u16 states    (0x2000 bytes)

4096-state cell order inside a full chunk:
``cell = x_local + 16 * z_local + 256 * y_local``.
Block state packing: ``block_id = state >> 6``, ``data = state & 63``.

Only the header and the chunk directory are structural; there are no
per-chunk coordinates, palettes, light fields or RLE.  Anything not
established by the loader is printed as "unknown" rather than guessed.

Usage::

    python _re/decode_pbw.py world.bin.gz             # summary
    python _re/decode_pbw.py world.bin.gz --json      # machine summary
    python _re/decode_pbw.py world.bin.gz --chunk 3 4 2  # one chunk's states
    python _re/decode_pbw.py world.bin.gz --chunk 3 4 2 --layer 5
"""
import argparse
import gzip
import io
import json
import struct
import sys
from collections import Counter

MAGIC = b"PBW1"
MAGIC_DWORD = 0x31574250
HEADER = struct.Struct("<4sI")
VERTICAL_CHUNKS = 8
CHUNK_EDGE = 16
CELLS_PER_CHUNK = CHUNK_EDGE ** 3          # 4096
FULL_CHUNK_BYTES = CELLS_PER_CHUNK * 2     # 0x2000
MAX_S = 256


class PbwError(ValueError):
    pass


class Chunk:
    __slots__ = ("index", "x", "y", "z", "uniform", "state", "states")

    def __init__(self, index, size, kind, states):
        self.index = index
        self.y = index % VERTICAL_CHUNKS
        plane = index // VERTICAL_CHUNKS
        self.x = plane % size
        self.z = plane // size
        self.uniform = kind == "uniform"
        self.states = states
        self.state = states[0] if self.uniform else None

    def __repr__(self):
        kind = "uniform state=%d" % self.state if self.uniform else "full"
        return "<Chunk %d (%d,%d,%d) %s>" % (self.index, self.x, self.y, self.z, kind)


def open_pbw(source):
    """Return (bytes, was_gzip).  Accepts a path or bytes."""
    if isinstance(source, (bytes, bytearray)):
        raw = bytes(source)
    else:
        with open(source, "rb") as f:
            raw = f.read()
    if raw[:2] == b"\x1f\x8b":
        return gzip.decompress(raw), True
    return raw, False


def parse_header(data):
    if len(data) < HEADER.size:
        raise PbwError("file shorter than the 8-byte PBW1 header")
    magic, size = HEADER.unpack_from(data, 0)
    if magic != MAGIC:
        raise PbwError("bad magic %r (expected PBW1)" % magic)
    if not 1 <= size <= MAX_S:
        raise PbwError("S=%d outside the loader's accepted range 1..256" % size)
    return size


def iter_chunks(data, size=None, limit=None):
    """Yield Chunk records from a PBW1 byte string."""
    if size is None:
        size = parse_header(data)
    total = size * size * VERTICAL_CHUNKS
    pos = HEADER.size
    for index in range(total):
        if limit is not None and index >= limit:
            return
        if pos + 1 > len(data):
            raise PbwError("truncated at chunk %d/%d" % (index, total))
        flag = data[pos]
        pos += 1
        if flag == 0:
            if pos + 2 > len(data):
                raise PbwError("truncated uniform chunk %d" % index)
            (state,) = struct.unpack_from("<H", data, pos)
            pos += 2
            yield Chunk(index, size, "uniform", [state])
        else:
            if pos + FULL_CHUNK_BYTES > len(data):
                raise PbwError("truncated full chunk %d" % index)
            states = list(struct.unpack_from("<%dH" % CELLS_PER_CHUNK, data, pos))
            pos += FULL_CHUNK_BYTES
            yield Chunk(index, size, "full", states)


def get_chunk(data, size, x, y, z):
    """Scan the directory and return the Chunk at (x,y,z)."""
    if not (0 <= x < size and 0 <= z < size and 0 <= y < VERTICAL_CHUNKS):
        raise PbwError("chunk coordinate outside 0..%d / 0..7" % (size - 1))
    target = (z * size + x) * VERTICAL_CHUNKS + y
    for chunk in iter_chunks(data, size, limit=target + 1):
        if chunk.index == target:
            return chunk
    raise PbwError("chunk directory ended before index %d" % target)


def find_trailer(data, size, limit=None):
    """Return bytes left after the chunk directory (0 for a complete file)."""
    pos = HEADER.size
    total = size * size * VERTICAL_CHUNKS
    count = 0
    for index in range(total):
        if limit is not None and index >= limit:
            return None
        if pos + 1 > len(data):
            raise PbwError("truncated at chunk %d/%d" % (index, total))
        flag = data[pos]
        pos += 1
        pos += 2 if flag == 0 else FULL_CHUNK_BYTES
        if pos > len(data):
            raise PbwError("truncated at chunk %d/%d" % (index, total))
        count += 1
    return len(data) - pos


def summarize(data, was_gzip=None, limit=None):
    size = parse_header(data)
    total = size * size * VERTICAL_CHUNKS
    kinds = Counter()
    uniform_states = Counter()
    full_nonzero = 0
    full_chunks = 0
    seen = 0
    for chunk in iter_chunks(data, size, limit=limit):
        seen += 1
        kinds["uniform" if chunk.uniform else "full"] += 1
        if chunk.uniform:
            uniform_states[chunk.state] += 1
        else:
            full_chunks += 1
            if any(chunk.states):
                full_nonzero += 1
    return {
        "magic": MAGIC.decode(),
        "S": size,
        "world_blocks": size * CHUNK_EDGE,
        "world_height": VERTICAL_CHUNKS * CHUNK_EDGE,
        "expected_chunks": total,
        "parsed_chunks": seen,
        "uniform_chunks": kinds["uniform"],
        "full_chunks": kinds["full"],
        "full_chunks_with_nonzero_state": full_nonzero,
        "top_uniform_states": uniform_states.most_common(10),
        "gzip": was_gzip,
        "unknown": [
            "no version/seed/terrain field in the header",
            "no per-chunk coordinates on disk (derived from the index order)",
            "no palette/light/RLE (only uniform-chunk compression)",
            "state->block migration uses the save's terrain_version (not in PBW1)",
        ],
        "truncated_by_limit": seen < total,
    }


def format_summary(s):
    lines = [
        "PBW1 world file",
        "  magic            : %(magic)s" % s,
        "  S (chunks)       : %(S)d  (%(world_blocks)d blocks wide/deep)" % s,
        "  height           : %(world_height)d blocks (8 vertical chunks)" % s,
        "  chunks expected  : %(expected_chunks)d  parsed: %(parsed_chunks)d" % s,
        "  uniform chunks   : %(uniform_chunks)d" % s,
        "  full chunks      : %(full_chunks)d  (%(full_chunks_with_nonzero_state)d with nonzero state)" % s,
        "  gzip-wrapped     : %(gzip)s" % s,
    ]
    if s["top_uniform_states"]:
        lines.append("  top uniform states: " + ", ".join(
            "state %d x%d" % (st, n) for st, n in s["top_uniform_states"]))
    if s["truncated_by_limit"]:
        lines.append("  note: stopped early (--limit)")
    lines.append("  unknown fields:")
    lines.extend("    - " + u for u in s["unknown"])
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Parse the PBW1 world chunk file.")
    ap.add_argument("input", help="world.bin.gz / raw PBW1 file")
    ap.add_argument("--json", action="store_true", help="machine-readable summary")
    ap.add_argument("--chunk", nargs=3, type=int, metavar=("X", "Y", "Z"),
                    help="dump one chunk's 4096 states as JSON")
    ap.add_argument("--layer", type=int, default=None,
                    help="with --chunk: only y_local layer L (0..15)")
    ap.add_argument("--limit", type=int, default=None,
                    help="stop after N chunks (summary of a partial file)")
    args = ap.parse_args(argv)

    data, was_gzip = open_pbw(args.input)
    size = parse_header(data)

    if args.chunk:
        x, y, z = args.chunk
        chunk = get_chunk(data, size, x, y, z)
        cells = [(i % 16, i // 16 % 16, i // 256) for i in range(CELLS_PER_CHUNK)]
        entries = []
        for i, st in enumerate(chunk.states):
            lx, lz, ly = cells[i]
            if args.layer is not None and ly != args.layer:
                continue
            entries.append({
                "cell": i, "x": lx, "y": ly, "z": lz,
                "state": st, "block": st >> 6, "data": st & 63,
            })
        out = {"chunk": [x, y, z], "uniform": chunk.uniform, "cells": entries}
        print(json.dumps(out, indent=2))
        return 0

    summary = summarize(data, was_gzip=was_gzip, limit=args.limit)
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(format_summary(summary))
        trailer = find_trailer(data, size, limit=args.limit)
        if trailer is not None:
            print("  trailing bytes   : %d" % trailer)
    return 0


if __name__ == "__main__":
    sys.exit(main())

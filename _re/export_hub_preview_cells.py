"""Export OUR Hub's Hall cells into the compact table the native hub-preview mod embeds.

The Hall portal preview never asks the server for cells: the client draws its
own baked-in Hall template (see docs/src/world/WORLD.md). ``hub_preview``
replaces the preview's section source with OUR Hub, and this tool produces its
data from the same cells file the server serves as the Hub base snapshot
(``hall_cells_hub_terraform_fit.txt``, 675,629 cells, ``<HHBH`` records with an
optional 2-byte extension when bit 7 of the y byte is set).

Format (little-endian, version 1)::

    magic   b"HUBP"
    u16     version = 1
    u32     cell_count          # cells after dropping air (state 0)
    u32     run_count
    runs:   varint delta_key    # key - previous key; key = x | y<<7 | z<<14
            varint run_length   # consecutive keys with the same state
            u16    state        # client block state ((id << 6) | data)

Keys are sorted ascending, so runs are maximal spans of consecutive keys that
share one state.  The 1602 Hub compresses to ~41k runs / ~167 KB with no
entropy coding, which is small enough to ship inside the DLL.

Usage::

    python _re/export_hub_preview_cells.py --source <hall_cells_hub_terraform_fit.txt>
    python _re/export_hub_preview_cells.py --check --source <file>
"""
import argparse
import base64
import struct
import sys
from pathlib import Path

MAGIC = b"HUBP"
VERSION = 1
DEFAULT_OUTPUT = (Path(__file__).resolve().parents[1] / "mods" / "native" / "pebble_native"
                  / "src" / "mods" / "hub_preview_cells.bin")
ORDINARY_CELL = 7
EXTENDED_FLAG = 0x80
EXTENDED_EXTRA = 2


class CellsError(ValueError):
    """The source cells payload is not a valid Hall/dimension snapshot."""


def decode_cells(data):
    """Decode ``block_snapshot_cells`` bytes into ``(x, y, z, state)`` tuples."""
    cells = []
    offset = 0
    while offset < len(data):
        if offset + ORDINARY_CELL > len(data):
            raise CellsError(f"truncated cell at offset {offset}")
        x, z, y_raw, state = struct.unpack_from("<HHBH", data, offset)
        offset += ORDINARY_CELL
        if y_raw & EXTENDED_FLAG:
            if offset + EXTENDED_EXTRA > len(data):
                raise CellsError(f"extended cell at {offset - ORDINARY_CELL} has no extension")
            offset += EXTENDED_EXTRA
            y_raw &= ~EXTENDED_FLAG
        if x > 0x7F or z > 0x7F or y_raw > 0x7F:
            raise CellsError(f"cell ({x},{y_raw},{z}) outside the 128x128x127 Hall box")
        cells.append((x, y_raw, z, state))
    return cells


def key(x, y, z):
    return x | (y << 7) | (z << 14)


def encode_runs(cells):
    """Sort, drop air and RLE the cells; return ``(cell_count, runs)``.

    ``runs`` is a list of ``(delta_key, run_length, state)`` with the first
    delta relative to key 0.
    """
    table = {}
    for x, y, z, state in cells:
        k = key(x, y, z)
        if k in table and table[k] != state:
            raise CellsError(f"duplicate position {k:#x} with different states")
        table[k] = state
    ordered = sorted((k, state) for k, state in table.items() if state != 0)
    runs = []
    next_key = 0
    index = 0
    while index < len(ordered):
        k, state = ordered[index]
        end = index + 1
        while (end < len(ordered) and ordered[end][0] == ordered[end - 1][0] + 1
               and ordered[end][1] == state):
            end += 1
        runs.append((k - next_key, end - index, state))
        next_key = k + (end - index)
        index = end
    return len(ordered), runs


def _varint(value):
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _read_varint(data, offset):
    value = 0
    shift = 0
    while True:
        if offset >= len(data):
            raise CellsError("truncated varint")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, offset
        shift += 7
        if shift > 35:
            raise CellsError("varint too long")


def encode_table(cells):
    """Serialize the embedded table for ``cells`` (a list of 4-tuples)."""
    cell_count, runs = encode_runs(cells)
    out = bytearray(MAGIC)
    out += struct.pack("<HII", VERSION, cell_count, len(runs))
    for delta, length, state in runs:
        out += _varint(delta) + _varint(length) + struct.pack("<H", state)
    return bytes(out)


def decode_table(data):
    """Inverse of :func:`encode_table` for tests: ``(version, cells_dict)``."""
    if len(data) < 14 or data[:4] != MAGIC:
        raise CellsError("not a hub preview table")
    version, cell_count, run_count = struct.unpack_from("<HII", data, 4)
    offset = 14
    cells = {}
    current = 0
    for _ in range(run_count):
        delta, offset = _read_varint(data, offset)
        length, offset = _read_varint(data, offset)
        if offset + 2 > len(data):
            raise CellsError("truncated run state")
        state = struct.unpack_from("<H", data, offset)[0]
        offset += 2
        current += delta
        for _ in range(length):
            cells[current] = state
            current += 1
    if len(cells) != cell_count:
        raise CellsError(f"decoded {len(cells)} cells, header says {cell_count}")
    if offset != len(data):
        raise CellsError("trailing bytes after the last run")
    return version, cells


def load_source(path):
    text = Path(path).read_text(encoding="ascii").strip()
    return decode_cells(base64.b64decode(text))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", required=True,
                        help="base64 Hall cells file (the server's Hub base snapshot)")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT),
                        help=f"table to write (default {DEFAULT_OUTPUT})")
    parser.add_argument("--check", action="store_true",
                        help="only verify that --output is up to date")
    args = parser.parse_args(argv)
    cells = load_source(args.source)
    table = encode_table(cells)
    output = Path(args.output)
    if args.check:
        if not output.is_file() or output.read_bytes() != table:
            print(f"hub preview table is stale: {output}", file=sys.stderr)
            return 1
        print(f"hub preview table is up to date ({len(table)} bytes)")
        return 0
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(table)
    version, decoded = decode_table(table)
    expected = {key(x, y, z): state for x, y, z, state in cells if state != 0}
    if decoded != expected:
        raise CellsError("round-trip mismatch: the table does not decode to the source cells")
    print(f"wrote {output}: {len(decoded)} cells, {len(table)} bytes (version {version})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

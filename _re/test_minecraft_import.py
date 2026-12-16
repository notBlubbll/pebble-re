"""Synthetic tests for the local hub template and Minecraft Anvil importer."""
import base64
import gzip
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from _re import hub_template as ht
from _re import minecraft_import as mc


def nbt_string(text):
    raw = text.encode("utf-8")
    return struct.pack(">H", len(raw)) + raw


def tag(tag_type, name, payload):
    return bytes([tag_type]) + nbt_string(name) + payload


def t_byte(name, value):
    return tag(1, name, struct.pack(">b", value))


def t_int(name, value):
    return tag(3, name, struct.pack(">i", value))


def t_long(name, value):
    return tag(4, name, struct.pack(">q", value))


def t_string(name, value):
    return tag(8, name, nbt_string(value))


def compound_payload(children):
    return b"".join(children) + b"\x00"


def t_compound(name, children):
    return tag(10, name, compound_payload(children))


def t_list(name, element_type, payloads):
    return tag(9, name, struct.pack(">bi", element_type, len(payloads))
               + b"".join(payloads))


def t_long_array(name, values):
    return tag(12, name, struct.pack(">i", len(values))
               + b"".join(struct.pack(">q", v if v < (1 << 63) else v - (1 << 64))
                          for v in values))


def t_byte_array(name, values):
    return tag(7, name, struct.pack(">i", len(values)) + bytes(values))


def pack_indices(indices, bits):
    """Pack palette indices the way modern Minecraft block_states data does."""
    longs = []
    for i in range(0, len(indices), 64 // bits if 64 % bits == 0 else 1):
        pass
    # Generic bit-packing with values allowed to span 64-bit longs.
    total_bits = len(indices) * bits
    data = bytearray((total_bits + 63) // 64 * 8)
    for index, value in enumerate(indices):
        bit = index * bits
        byte = bit // 8
        shift = bit % 8
        for j in range(bits + 7):
            if j < bits:
                if value & (1 << j):
                    pos = byte * 8 + shift + j
                    data[pos // 8] |= 1 << (pos % 8)
    for off in range(0, len(data), 8):
        longs.append(int.from_bytes(data[off:off + 8], "little"))
    return longs


def make_region(path, chunks):
    """Write a minimal `.mca` file with `(local_x, local_z, nbt_bytes)` chunks."""
    header = bytearray(8192)
    body = bytearray()
    sector = 2
    for local_x, local_z, nbt in chunks:
        compressed = zlib.compress(nbt)
        record = struct.pack(">I", len(compressed) + 1) + b"\x02" + compressed
        sectors = (len(record) + 4095) // 4096
        padded = record + bytes(sectors * 4096 - len(record))
        index = (local_z % 32) * 32 + (local_x % 32)
        header[index * 4:index * 4 + 4] = (
            sector.to_bytes(3, "big") + bytes([sectors]))
        body += padded
        sector += sectors
    Path(path).write_bytes(bytes(header) + bytes(body))


class HubTemplateTests(unittest.TestCase):
    def test_roundtrip_edits_and_snapshot_pages(self):
        template = ht.HubTemplate(
            [(1, 64, 2, 4 << 6), (1, 65, 2, 0), (3, 64, 4, 297 << 6, 0x1234)],
            name="test", revision=5, hide_props=False, spawn=[1, 65, 2])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "template.json"
            template.save(path)
            loaded = ht.HubTemplate.load(path)
        self.assertEqual(loaded.name, "test")
        self.assertEqual(loaded.revision, 5)
        self.assertFalse(loaded.hide_props)
        self.assertEqual(loaded.spawn, [1, 65, 2])
        self.assertEqual(loaded.cells[(1, 64, 2)], 4 << 6)
        self.assertEqual(loaded.cells[(1, 65, 2)], 0)
        self.assertEqual(loaded.extras[(3, 64, 4)], 0x1234)
        self.assertEqual(loaded.bounds(), [1, 64, 2, 3, 65, 4])

        applied = loaded.apply_edits([
            {"position": [1, 65, 2], "state": 1 << 6},
            {"position": [9, 70, 8], "state": 0},
        ])
        self.assertEqual(len(applied), 2)
        self.assertEqual(loaded.revision, 6)
        self.assertEqual(loaded.cells[(1, 65, 2)], 1 << 6)
        self.assertEqual(loaded.cells[(9, 70, 8)], 0)
        # Editing an extended cell clears its extension.
        loaded.apply_edits([{"position": [3, 64, 4], "state": 1 << 6}])
        self.assertNotIn((3, 64, 4), loaded.extras)

        pages = loaded.snapshot_pages({"kind": "hall"}, revision=99, max_cells=2)
        self.assertGreaterEqual(len(pages), 2)
        self.assertTrue(all(page["type"] == "block_snapshot_cells" for page in pages))
        self.assertEqual([page["complete"] for page in pages],
                         [False] * (len(pages) - 1) + [True])
        decoded = []
        for page in pages:
            self.assertEqual(page["revision"], 99)
            decoded.extend(ht.decode_cells_base64(page["cells"]))
        self.assertEqual(len(decoded), len(loaded.cells))
        self.assertEqual(decoded[0][:4], (1, 64, 2, 4 << 6))

    def test_empty_snapshot_is_one_complete_empty_page(self):
        template = ht.HubTemplate([])
        pages = template.snapshot_pages({"kind": "hall"})
        self.assertEqual(len(pages), 1)
        self.assertTrue(pages[0]["complete"])
        self.assertEqual(ht.decode_cells_base64(pages[0]["cells"]), [])

    def test_rejects_out_of_range_cells(self):
        with self.assertRaises(ht.TemplateError):
            ht.HubTemplate([(1, 128, 2, 0)])
        with self.assertRaises(ht.TemplateError):
            ht.HubTemplate([(1, 2, 3, 0x10000)])
        with self.assertRaises(ht.TemplateError):
            ht.HubTemplate.from_dict({"format": "wrong", "cells": []})


class MinecraftImportTests(unittest.TestCase):
    def _chunk_nbt(self, *, x_pos=0, z_pos=0, y_section=4, palette=None, indices=None):
        palette = palette or ["minecraft:air", "minecraft:stone",
                              "minecraft:grass_block", "minecraft:oak_log"]
        if indices is None:
            indices = [0] * 4096
            indices[0] = 1
            indices[1] = 2
            indices[16] = 3
        bits = max(4, (len(palette) - 1).bit_length())
        packed = pack_indices(indices, bits)
        palette_entries = [compound_payload([t_string("Name", name)])
                           for name in palette]
        section = compound_payload([
            t_byte("Y", y_section),
            t_compound("block_states", [
                t_list("palette", 10, palette_entries),
                t_long_array("data", packed),
            ]),
        ])
        return t_compound("", [
            t_int("xPos", x_pos),
            t_int("zPos", z_pos),
            t_list("sections", 10, [section]),
        ])

    def test_import_modern_chunk_maps_blocks_and_air_volume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            region_dir = root / "region"
            region_dir.mkdir()
            nbt = self._chunk_nbt()
            make_region(region_dir / "r.0.0.mca", [(0, 0, nbt)])
            template, summary = mc.build_template(
                root, area=(0, 0, 16, 16), y_min=64, y_max=65,
                translate=(50, 0, 64), name="synthetic")
        self.assertEqual(template.name, "synthetic")
        self.assertEqual(template.cells[(50, 64, 64)], 1 << 6)  # stone at local 0,0
        self.assertEqual(template.cells[(51, 64, 64)], 4 << 6)  # grass_block
        self.assertEqual(template.cells[(50, 64, 65)], 7 << 6)  # oak_log at z=1
        # Air volume clears base Hall inside the selected box.
        self.assertEqual(template.cells[(50, 65, 64)], 0)
        self.assertEqual(len(template.cells), 16 * 16 * 2)
        self.assertEqual(summary["chunks"], 1)
        self.assertTrue(template.hide_props)

    def test_solid_only_omits_air(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "region").mkdir()
            make_region(root / "region" / "r.0.0.mca",
                        [(0, 0, self._chunk_nbt())])
            template, _summary = mc.build_template(
                root, area=(0, 0, 16, 16), y_min=64, y_max=64,
                translate=(10, 0, 20), solid_only=True)
        self.assertEqual(set(template.cells), {
            (10, 64, 20), (11, 64, 20), (10, 64, 21)})

    def test_block_name_mapping(self):
        self.assertEqual(mc.map_block_name("minecraft:air"), 0)
        self.assertEqual(mc.map_block_name("minecraft:stone"), 1 << 6)
        self.assertEqual(mc.map_block_name("minecraft:grass_block"), 4 << 6)
        self.assertEqual(mc.map_block_name("minecraft:oak_planks"), 6 << 6)
        self.assertEqual(mc.map_block_name("minecraft:red_wool"), 111 << 6)
        self.assertEqual(mc.map_block_name("minecraft:stone_bricks"), 105 << 6)
        self.assertEqual(mc.map_block_name("minecraft:oak_stairs"), 6 << 6)
        self.assertEqual(mc.map_block_name("minecraft:unknown_thing"), 1 << 6)

    def test_parse_nbt_roundtrip(self):
        raw = self._chunk_nbt(x_pos=-3, z_pos=7)
        _name, root = mc.parse_nbt(raw)
        self.assertEqual(root["xPos"], -3)
        self.assertEqual(root["zPos"], 7)
        self.assertEqual(root["sections"][0]["Y"], 4)
        palette = root["sections"][0]["block_states"]["palette"]
        self.assertEqual(palette[1]["Name"], "minecraft:stone")

    def test_import_legacy_blocks_data_chunk(self):
        blocks = [0] * 4096
        blocks[0] = 1     # stone at local (0,0,0)
        blocks[1] = 2     # grass_block at (1,0,0)
        blocks[2] = 5     # oak_planks with data=1 -> spruce_planks
        blocks[16] = 17   # oak_log at (0,0,1)
        blocks[256] = 9   # water at (0,1,0)
        data = [0] * 2048
        data[1] = 0x01    # index 2 (second byte, low nibble) = 1
        section = compound_payload([
            t_byte("Y", 4),
            t_byte_array("Blocks", blocks),
            t_byte_array("Data", data),
        ])
        legacy = t_compound("", [t_compound("Level", [
            t_int("xPos", 0), t_int("zPos", 0),
            t_list("Sections", 10, [section]),
        ])])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "region").mkdir()
            make_region(root / "region" / "r.0.0.mca", [(0, 0, legacy)])
            template, summary = mc.build_template(
                root, area=(0, 0, 16, 16), y_min=64, y_max=65,
                translate=(10, 0, 20), solid_only=True)
        self.assertEqual(template.cells[(10, 64, 20)], 1 << 6)   # stone
        self.assertEqual(template.cells[(11, 64, 20)], 4 << 6)   # grass_block
        self.assertEqual(template.cells[(12, 64, 20)], (6 << 6) | 2)  # spruce planks
        self.assertEqual(template.cells[(10, 64, 21)], 7 << 6)   # oak_log
        self.assertEqual(template.cells[(10, 65, 20)], 53 << 6)  # water
        self.assertEqual(summary["chunks"], 1)

    def test_fit_hall_clamps_sorts_and_remaps_unsafe_states(self):
        source = ht.HubTemplate([
            # Center column top 27 with a flower; plus a tall column top 127.
            (0, 0, 0, 9 << 6), (0, 1, 0, 1 << 6),
            (2, 27, 2, 256), (2, 26, 2, 304 << 6), (2, 25, 2, 316 << 6),
            (3, 127, 3, 1 << 6),
        ], name="source", source={"kind": "test"})
        fitted = mc.fit_hall(source, width=4, height=4, surface_y=64,
                             clear_y=(60, 90), spawn=[2, 65, 2])
        self.assertEqual(fitted.name, "source (fitted 4x4)")
        self.assertEqual(fitted.spawn, [2, 65, 2])
        self.assertEqual(fitted.source["fit"], [4, 4])
        self.assertEqual(fitted.source["source_size"], [4, 4])
        self.assertEqual(fitted.bounds()[0], 0)
        self.assertEqual(fitted.bounds()[1], 48)
        self.assertEqual(fitted.bounds()[2], 0)
        self.assertEqual(fitted.bounds()[3], 3)
        self.assertEqual(fitted.bounds()[4], 127)
        self.assertEqual(fitted.bounds()[5], 3)
        # Cells are sorted by x/y/z and never use the client-rejected states.
        keys = list(fitted.cells)
        self.assertEqual(keys, sorted(keys))
        self.assertNotIn(9 << 6, fitted.cells.values())
        self.assertNotIn(304 << 6, fitted.cells.values())
        self.assertNotIn(316 << 6, fitted.cells.values())
        self.assertIn(13600, fitted.cells.values())
        # The center surface is raised to y=64 and the tall column reaches 127.
        center_top = max(y for (x, y, z), state in fitted.cells.items()
                         if (x, z) == (2, 2) and state != 0)
        self.assertEqual(center_top, 64)
        self.assertEqual(fitted.cells[(3, 127, 3)], 1 << 6)
        # Base Hall clearing box is air except where map cells overwrite it.
        self.assertEqual(fitted.cells[(0, 60, 0)], 0)


if __name__ == "__main__":
    unittest.main()

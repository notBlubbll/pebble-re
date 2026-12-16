"""Import a Minecraft Java (Anvil) map area into a Pebble hub template.

Reads `.mca` region files directly (no third-party NBT library), maps common
Minecraft block names to Pebble block IDs/data from the 1207 block catalogue,
and writes a `pebble-hub-template/1` JSON file usable by the proxy's
`/hub-template load <file>` command.

Supported chunk layouts:
  * 1.18+ root `sections` with `block_states` (palette + packed long data)
  * 1.13-1.17 `Level.Sections` with `Palette` / `BlockStates`
  * 1.7-1.12 `Level.Sections` with legacy `Blocks` / `Data` / `AddBlocks`

Air blocks are included inside the selected volume by default, so the template
overrides (clears) the client's hardcoded Hall base inside that volume. Pass
`--solid-only` to emit only non-air blocks (overlay on top of the base Hall).
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import gzip
import json
import math
from pathlib import Path
import struct
import sys
import zlib

try:
    from _re.hub_template import HubTemplate, encode_cells
    from _re.block_names import RANGES as BLOCK_RANGES
except ImportError:  # direct execution: python _re/minecraft_import.py
    from hub_template import HubTemplate, encode_cells
    from block_names import RANGES as BLOCK_RANGES


class ImportError_(ValueError):
    """Malformed region/chunk data or invalid import options."""


# ---------------------------------------------------------------------------
# Minimal NBT reader
# ---------------------------------------------------------------------------

TAG_END = 0
TAG_BYTE = 1
TAG_SHORT = 2
TAG_INT = 3
TAG_LONG = 4
TAG_FLOAT = 5
TAG_DOUBLE = 6
TAG_BYTE_ARRAY = 7
TAG_STRING = 8
TAG_LIST = 9
TAG_COMPOUND = 10
TAG_INT_ARRAY = 11
TAG_LONG_ARRAY = 12


class _NBTReader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def _take(self, n):
        if n < 0 or self.pos + n > len(self.data):
            raise ImportError_("truncated NBT data")
        out = self.data[self.pos:self.pos + n]
        self.pos += n
        return out

    def _unpack(self, fmt, size):
        return struct.unpack(fmt, self._take(size))[0]

    def _string(self):
        length = self._unpack(">H", 2)
        raw = self._take(length)
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ImportError_(f"invalid NBT string: {exc}") from exc

    def _payload(self, tag):
        if tag == TAG_BYTE:
            return self._unpack(">b", 1)
        if tag == TAG_SHORT:
            return self._unpack(">h", 2)
        if tag == TAG_INT:
            return self._unpack(">i", 4)
        if tag == TAG_LONG:
            return self._unpack(">q", 8)
        if tag == TAG_FLOAT:
            return self._unpack(">f", 4)
        if tag == TAG_DOUBLE:
            return self._unpack(">d", 8)
        if tag == TAG_BYTE_ARRAY:
            length = self._unpack(">i", 4)
            if length < 0:
                raise ImportError_("negative NBT byte-array length")
            return list(self._take(length))
        if tag == TAG_STRING:
            return self._string()
        if tag == TAG_LIST:
            element = self._unpack(">b", 1)
            length = self._unpack(">i", 4)
            if length < 0 or length > 10_000_000:
                raise ImportError_(f"invalid NBT list length: {length}")
            if element == TAG_END:
                return []
            return [self._payload(element) for _ in range(length)]
        if tag == TAG_COMPOUND:
            out = {}
            while True:
                child = self._unpack(">b", 1)
                if child == TAG_END:
                    return out
                name = self._string()
                out[name] = self._payload(child)
        if tag == TAG_INT_ARRAY:
            length = self._unpack(">i", 4)
            if length < 0 or length > 10_000_000:
                raise ImportError_(f"invalid NBT int-array length: {length}")
            return list(struct.unpack(f">{length}i", self._take(4 * length)))
        if tag == TAG_LONG_ARRAY:
            length = self._unpack(">i", 4)
            if length < 0 or length > 10_000_000:
                raise ImportError_(f"invalid NBT long-array length: {length}")
            return [value & 0xFFFFFFFFFFFFFFFF
                    for value in struct.unpack(f">{length}q", self._take(8 * length))]
        raise ImportError_(f"unknown NBT tag type {tag}")


def parse_nbt(data):
    """Parse one root compound NBT payload (without region compression)."""
    if not isinstance(data, (bytes, bytearray)):
        raise ImportError_("NBT payload must be bytes")
    reader = _NBTReader(bytes(data))
    tag = reader._unpack(">b", 1)
    if tag != TAG_COMPOUND:
        raise ImportError_(f"NBT root must be a compound, got tag {tag}")
    name = reader._string()
    value = reader._payload(TAG_COMPOUND)
    if reader.pos != len(reader.data):
        # Trailing bytes are tolerated by some tools; ignore them.
        pass
    return name, value


# ---------------------------------------------------------------------------
# Anvil region/chunk reading
# ---------------------------------------------------------------------------

def _decompress_region_chunk(compression, payload):
    try:
        if compression == 1:
            return gzip.decompress(payload)
        if compression == 2:
            return zlib.decompress(payload)
        if compression == 3:
            return payload
    except Exception as exc:
        raise ImportError_(f"could not decompress chunk (type {compression}): {exc}") from exc
    raise ImportError_(f"unsupported region chunk compression type {compression}")


def read_region_chunks(path):
    """Yield `(local_x, local_z, root_nbt_dict)` for chunks in a `.mca`."""
    raw = Path(path).read_bytes()
    if len(raw) < 8192:
        raise ImportError_(f"region file too small: {path}")
    for index in range(1024):
        entry = raw[index * 4:index * 4 + 4]
        offset = int.from_bytes(entry[:3], "big") * 4096
        sectors = entry[3]
        if not offset or not sectors:
            continue
        if offset + 5 > len(raw):
            raise ImportError_(f"chunk location past end of region file {path}")
        length = struct.unpack_from(">I", raw, offset)[0]
        if length < 1 or offset + 4 + length > len(raw):
            raise ImportError_(f"invalid chunk length in {path}")
        compression = raw[offset + 4]
        payload = raw[offset + 5:offset + 4 + length]
        nbt_raw = _decompress_region_chunk(compression, payload)
        _name, root = parse_nbt(nbt_raw)
        yield index % 32, index // 32, root


def find_region_files(input_path):
    path = Path(input_path)
    if not path.exists():
        raise ImportError_(f"input path does not exist: {path}")
    if path.is_file():
        if path.suffix.lower() == ".mca":
            return [path]
        raise ImportError_("input file must be a .mca region file")
    candidates = []
    for folder in (path / "region", path):
        if folder.is_dir():
            candidates.extend(sorted(folder.glob("*.mca")))
    if not candidates:
        # Some world layouts place the overworld under dimensions/.../region.
        candidates = sorted(path.rglob("*.mca"))
    if not candidates:
        raise ImportError_(f"no .mca region files under {path}")
    return candidates


# ---------------------------------------------------------------------------
# Minecraft block state -> Pebble state mapping
# ---------------------------------------------------------------------------

def _build_name_table():
    table = {}
    for block_id in sorted(BLOCK_RANGES):
        for lo, _hi, name in BLOCK_RANGES[block_id]:
            table.setdefault(name.casefold(), (block_id, lo))
    return table


_PEBBLE_NAMES = _build_name_table()

_COLORS = {
    "white": (96, 0), "red": (111, 0), "blue": (112, 0),
    "yellow": (113, 0), "green": (114, 0), "light_blue": (115, 0),
    "purple": (116, 0), "orange": (117, 0),
}
_GLASS_COLORS = {
    "red": (201, 0), "blue": (202, 0), "yellow": (203, 0),
    "green": (204, 0), "purple": (205, 0),
}

_MC_BLOCKS = {
    "air": (0, 0), "cave_air": (0, 0), "void_air": (0, 0),
    "structure_void": (0, 0),
    "stone": (1, 0), "granite": (1, 0), "diorite": (107, 0),
    "andesite": (1, 0), "deepslate": (169, 0), "cobbled_deepslate": (2, 0),
    "tuff": (1, 0), "calcite": (107, 0), "dripstone_block": (1, 0),
    "cobblestone": (2, 0), "mossy_cobblestone": (48, 0),
    "dirt": (3, 0), "coarse_dirt": (3, 0), "rooted_dirt": (3, 0),
    "grass_block": (4, 0), "podzol": (66, 0), "mycelium": (66, 0),
    "mud": (61, 0), "packed_mud": (3, 0), "muddy_mangrove_roots": (3, 0),
    "sand": (5, 0), "red_sand": (5, 0), "suspicious_sand": (5, 0),
    "gravel": (58, 0), "suspicious_gravel": (58, 0),
    "clay": (56, 0), "terracotta": (55, 0),
    "oak_planks": (6, 0), "spruce_planks": (6, 2),
    "birch_planks": (6, 0), "jungle_planks": (6, 0),
    "acacia_planks": (6, 0), "dark_oak_planks": (6, 0),
    "mangrove_planks": (6, 3), "cherry_planks": (6, 0),
    "bamboo_planks": (6, 0), "pale_oak_planks": (6, 0),
    "oak_log": (7, 0), "spruce_log": (7, 2), "birch_log": (7, 0),
    "jungle_log": (7, 0), "acacia_log": (7, 0), "dark_oak_log": (7, 0),
    "mangrove_log": (91, 0), "cherry_log": (7, 0),
    "pale_oak_log": (173, 0),
    "oak_wood": (7, 0), "spruce_wood": (7, 2), "birch_wood": (7, 0),
    "jungle_wood": (7, 0), "acacia_wood": (7, 0), "dark_oak_wood": (7, 0),
    "mangrove_wood": (91, 0), "cherry_wood": (7, 0),
    "stripped_oak_log": (7, 0), "stripped_spruce_log": (7, 2),
    "stripped_birch_log": (7, 0), "stripped_jungle_log": (7, 0),
    "stripped_acacia_log": (7, 0), "stripped_dark_oak_log": (7, 0),
    "stripped_mangrove_log": (91, 0), "stripped_cherry_log": (7, 0),
    "oak_leaves": (79, 0), "spruce_leaves": (90, 0),
    "birch_leaves": (79, 0), "jungle_leaves": (79, 0),
    "acacia_leaves": (79, 0), "dark_oak_leaves": (79, 0),
    "mangrove_leaves": (90, 0), "cherry_leaves": (82, 0),
    "azalea_leaves": (79, 0), "flowering_azalea_leaves": (79, 0),
    "glass": (8, 0), "glass_pane": (8, 0), "tinted_glass": (8, 0),
    "bedrock": (9, 0),
    "torch": (10, 0), "wall_torch": (10, 0), "soul_torch": (10, 0),
    "soul_wall_torch": (10, 0), "redstone_torch": (10, 0),
    "redstone_wall_torch": (10, 0),
    "lantern": (43, 0), "soul_lantern": (43, 0),
    "chest": (35, 0), "trapped_chest": (35, 0), "barrel": (35, 0),
    "ender_chest": (37, 0), "campfire": (36, 0), "soul_campfire": (36, 0),
    "crafting_table": (41, 0), "fletching_table": (41, 0),
    "smithing_table": (41, 0), "cartography_table": (41, 0),
    "loom": (41, 0), "stonecutter": (41, 0),
    "anvil": (42, 0), "chipped_anvil": (42, 0), "damaged_anvil": (42, 0),
    "cauldron": (42, 32), "water_cauldron": (42, 32),
    "lava_cauldron": (42, 32), "powder_snow_cauldron": (42, 32),
    "ice": (100, 0), "packed_ice": (44, 0), "blue_ice": (44, 0),
    "frosted_ice": (100, 0),
    "rail": (45, 0), "powered_rail": (45, 0), "detector_rail": (45, 0),
    "activator_rail": (45, 0),
    "iron_bars": (324, 0), "chain": (325, 0),
    "sandstone": (57, 0), "smooth_sandstone": (57, 0),
    "cut_sandstone": (57, 0), "chiseled_sandstone": (57, 0),
    "red_sandstone": (57, 0), "smooth_red_sandstone": (57, 0),
    "cut_red_sandstone": (57, 0), "chiseled_red_sandstone": (57, 0),
    "magma_block": (59, 0), "lava": (54, 0), "water": (53, 0),
    "bubble_column": (53, 0), "fire": (254, 0), "soul_fire": (254, 0),
    "iron_ore": (63, 0), "deepslate_iron_ore": (63, 0),
    "gold_ore": (64, 0), "deepslate_gold_ore": (64, 0),
    "nether_gold_ore": (64, 0),
    "copper_ore": (65, 0), "deepslate_copper_ore": (65, 0),
    "coal_ore": (70, 0), "deepslate_coal_ore": (70, 0),
    "redstone_ore": (70, 0), "deepslate_redstone_ore": (70, 0),
    "lapis_ore": (70, 0), "deepslate_lapis_ore": (70, 0),
    "diamond_ore": (70, 0), "deepslate_diamond_ore": (70, 0),
    "emerald_ore": (70, 0), "deepslate_emerald_ore": (70, 0),
    "nether_quartz_ore": (70, 0),
    "snow": (85, 0), "snow_block": (102, 0), "powder_snow": (85, 0),
    "short_grass": (81, 0), "grass": (81, 0), "fern": (81, 0),
    "tall_grass": (81, 0), "large_fern": (81, 0), "dead_bush": (81, 0),
    "seagrass": (195, 0), "tall_seagrass": (195, 0),
    "kelp": (194, 0), "kelp_plant": (194, 0),
    "cactus": (97, 0), "bamboo": (97, 0), "sugar_cane": (208, 0),
    "vine": (92, 0), "glow_lichen": (71, 0), "lily_pad": (93, 0),
    "stone_bricks": (105, 0), "mossy_stone_bricks": (105, 0),
    "cracked_stone_bricks": (105, 0), "chiseled_stone_bricks": (105, 0),
    "deepslate_bricks": (105, 0), "deepslate_tiles": (105, 0),
    "polished_stone": (107, 0), "smooth_stone": (107, 0),
    "bricks": (108, 0), "mud_bricks": (108, 0),
    "nether_bricks": (108, 0), "red_nether_bricks": (108, 0),
    "white_wool": (96, 0), "red_wool": (111, 0), "blue_wool": (112, 0),
    "yellow_wool": (113, 0), "green_wool": (114, 0),
    "light_blue_wool": (115, 0), "purple_wool": (116, 0),
    "orange_wool": (117, 0),
    "obsidian": (206, 0), "crying_obsidian": (206, 0),
    "red_stained_glass": (201, 0), "blue_stained_glass": (202, 0),
    "yellow_stained_glass": (203, 0), "green_stained_glass": (204, 0),
    "purple_stained_glass": (205, 0),
    "poppy": (304, 0), "dandelion": (316, 0), "sunflower": (316, 0),
    "blue_orchid": (308, 0), "allium": (308, 0), "azure_bluet": (308, 0),
    "oxeye_daisy": (308, 0), "cornflower": (308, 0),
    "lily_of_the_valley": (308, 0), "wither_rose": (308, 0),
    "torchflower": (308, 0), "pitcher_plant": (308, 0),
    "pink_tulip": (308, 0), "red_tulip": (308, 0),
    "orange_tulip": (308, 0), "white_tulip": (308, 0),
    "brown_mushroom": (60, 0), "red_mushroom": (40, 0),
    "brown_mushroom_block": (101, 0), "red_mushroom_block": (101, 0),
    "mushroom_stem": (104, 0),
    "pumpkin": (234, 0), "carved_pumpkin": (235, 0),
    "jack_o_lantern": (235, 0), "melon": (234, 0),
    "cobweb": (236, 0), "spawner": (47, 0), "trial_spawner": (47, 0),
    "bookshelf": (103, 0), "chiseled_bookshelf": (103, 0),
    "note_block": (6, 0), "jukebox": (6, 0),
    "coral_block": (188, 0), "tube_coral_block": (190, 0),
    "brain_coral_block": (191, 0), "bubble_coral_block": (190, 0),
    "fire_coral_block": (191, 0), "horn_coral_block": (192, 0),
    "tube_coral": (197, 0), "brain_coral": (197, 0),
    "bubble_coral": (197, 0), "fire_coral": (197, 0),
    "horn_coral": (197, 0), "dead_coral": (188, 0),
    "sea_pickle": (196, 0), "sponge": (222, 0), "wet_sponge": (222, 0),
    "crimson_stem": (177, 0), "warped_stem": (177, 0),
    "crimson_planks": (6, 0), "warped_planks": (6, 0),
    "crimson_nylium": (66, 0), "warped_nylium": (66, 0),
    "crimson_hyphae": (177, 0), "warped_hyphae": (177, 0),
    "shroomlight": (239, 0), "glowstone": (239, 0),
    "basalt": (181, 0), "smooth_basalt": (181, 0),
    "polished_basalt": (181, 0), "blackstone": (206, 0),
    "gilded_blackstone": (206, 0), "netherrack": (120, 0),
    "soul_sand": (3, 0), "soul_soil": (3, 0),
    "end_stone": (107, 0), "purpur_block": (107, 0),
    "prismarine": (188, 0), "prismarine_bricks": (188, 0),
    "dark_prismarine": (188, 0), "sea_lantern": (239, 0),
}

_SUFFIXES = (
    "_wall_hanging_sign", "_hanging_sign", "_wall_sign", "_sign",
    "_wall_banner", "_banner", "_wall_torch", "_torch", "_wall_head",
    "_head", "_wall_skull", "_skull", "_stairs", "_slab", "_wall",
    "_fence_gate", "_fence", "_door", "_trapdoor", "_pressure_plate",
    "_button", "_carpet", "_pane", "_sapling", "_leaves", "_log",
    "_wood", "_planks", "_ore", "_block", "_roots", "_wart_block",
)


def _color_pair(base, colors):
    for color, pair in colors.items():
        if base == color or base.startswith(color + "_"):
            return pair
    return None


def map_block_name(name):
    """Map a Minecraft block name (namespace optional) to a Pebble state."""
    if not isinstance(name, str):
        return 0
    raw = name
    if ":" in raw:
        raw = raw.split(":", 1)[1]
    base = raw.casefold()
    if base in _MC_BLOCKS:
        block_id, data = _MC_BLOCKS[base]
        return (block_id << 6) | data
    # Coloured families with Pebble wool/glass equivalents.
    for family, colors in (
        ("wool", _COLORS), ("carpet", _COLORS),
        ("concrete", _COLORS), ("concrete_powder", _COLORS),
        ("stained_glass", _GLASS_COLORS),
        ("terracotta", {}), ("glazed_terracotta", {}),
    ):
        if base.endswith("_" + family):
            stem = base[:-(len(family) + 1)]
            pair = _color_pair(stem, colors) if colors else None
            if pair:
                return (pair[0] << 6) | pair[1]
            if family in ("concrete", "concrete_powder", "carpet"):
                return (96 << 6)
            if family in ("terracotta", "glazed_terracotta"):
                return (55 << 6)
            if family == "stained_glass":
                return (8 << 6)
    # Strip common variant suffixes and retry the explicit map.
    stem = base
    for suffix in _SUFFIXES:
        if stem.endswith(suffix) and len(stem) > len(suffix):
            stem = stem[:-len(suffix)]
            for candidate in (stem, stem + "s", stem + "_planks"):
                if candidate in _MC_BLOCKS:
                    return (_MC_BLOCKS[candidate][0] << 6) | _MC_BLOCKS[candidate][1]
            break
    # Name heuristics for unknown blocks.
    if any(word in base for word in ("air",)):
        return 0
    if "water" in base:
        return 53 << 6
    if "lava" in base:
        return 54 << 6
    if "glass" in base:
        return 8 << 6
    if "brick" in base:
        return 105 << 6 if "stone" in base else 108 << 6
    if "plank" in base or "wood" in base or "fence" in base or "door" in base:
        return 6 << 6
    if "log" in base or "stem" in base:
        return 7 << 6
    if "leaves" in base or "leaf" in base:
        return 79 << 6
    if "wool" in base or "carpet" in base or "concrete" in base:
        return 96 << 6
    if "sand" in base:
        return 5 << 6
    if "gravel" in base:
        return 58 << 6
    if "snow" in base:
        return 85 << 6
    if "ice" in base:
        return 100 << 6
    if "coral" in base:
        return 188 << 6
    if "mushroom" in base:
        return 60 << 6
    if any(word in base for word in ("flower", "tulip", "rose", "orchid", "daisy")):
        return 308 << 6
    if "sapling" in base:
        return 80 << 6
    if "grass" in base or "moss" in base:
        return 4 << 6
    if "dirt" in base or "mud" in base:
        return 3 << 6
    if "terracotta" in base or "clay" in base:
        return 55 << 6
    if "ore" in base:
        return 1 << 6
    if "stone" in base:
        return 1 << 6
    # Safe visible fallback; the caller reports unmapped names.
    return 1 << 6


# ---------------------------------------------------------------------------
# Chunk parsing and template building
# ---------------------------------------------------------------------------

def _palette_indices(palette, data):
    length = len(palette)
    if length <= 1:
        return [0] * 4096
    bits = max(4, (length - 1).bit_length())
    mask = (1 << bits) - 1
    if not isinstance(data, list) or not data:
        return [0] * 4096

    def spanning():
        out = []
        for index in range(4096):
            bit_index = index * bits
            long_index = bit_index >> 6
            offset = bit_index & 63
            if long_index >= len(data):
                out.append(0)
                continue
            value = data[long_index] >> offset
            end = offset + bits
            if end > 64 and long_index + 1 < len(data):
                value |= data[long_index + 1] << (64 - offset)
            out.append(value & mask)
        return out

    def padded():
        per_long = 64 // bits
        out = []
        for index in range(4096):
            long_index = index // per_long
            offset = (index % per_long) * bits
            if long_index >= len(data):
                out.append(0)
                continue
            out.append((data[long_index] >> offset) & mask)
        return out

    # 1.16+ values may span 64-bit longs; 1.13-1.15 padded each long.
    # Prefer the layout whose total data length matches, with a fallback when
    # any decoded palette index is out of range.
    spanning_len = (4096 * bits + 63) // 64
    padded_len = (4096 + (64 // bits) - 1) // (64 // bits)
    if len(data) == padded_len and len(data) != spanning_len:
        values = padded()
    else:
        values = spanning()
    if any(value >= length for value in values):
        alt = padded() if len(data) == padded_len else spanning()
        if not any(value >= length for value in alt):
            values = alt
    return [value if value < length else 0 for value in values]


_LEGACY_BLOCKS = {
    0: "air", 1: "stone", 2: "grass_block", 3: "dirt", 4: "cobblestone",
    5: "oak_planks", 6: "oak_sapling", 7: "bedrock", 8: "water", 9: "water",
    10: "lava", 11: "lava", 12: "sand", 13: "gravel", 14: "gold_ore",
    15: "iron_ore", 16: "coal_ore", 17: "oak_log", 18: "oak_leaves",
    19: "sponge", 20: "glass", 21: "lapis_ore", 22: "blue_wool",
    23: "stone", 24: "sandstone", 25: "note_block", 26: "white_wool",
    27: "powered_rail", 28: "detector_rail", 29: "stone", 30: "cobweb",
    31: "short_grass", 32: "dead_bush", 33: "stone", 34: "stone", 35: "white_wool",
    36: "air", 37: "dandelion", 38: "poppy", 39: "brown_mushroom",
    40: "red_mushroom", 41: "yellow_wool", 42: "polished_stone",
    43: "stone", 44: "stone", 45: "bricks", 46: "red_wool", 47: "bookshelf",
    48: "mossy_cobblestone", 49: "obsidian", 50: "torch", 51: "fire",
    52: "spawner", 53: "oak_planks", 54: "chest", 55: "stone", 56: "diamond_ore",
    57: "glass", 58: "crafting_table", 59: "short_grass", 60: "dirt",
    61: "stone", 62: "stone", 63: "oak_planks", 64: "oak_planks",
    65: "iron_bars", 66: "rail", 67: "stone", 68: "oak_planks", 69: "stone",
    70: "stone", 71: "iron_bars", 72: "oak_planks", 73: "redstone_ore",
    74: "redstone_ore", 75: "redstone_torch", 76: "redstone_torch",
    77: "stone", 78: "snow", 79: "ice", 80: "snow_block", 81: "cactus",
    82: "clay", 83: "sugar_cane", 84: "oak_planks", 85: "oak_planks",
    86: "pumpkin", 87: "netherrack", 88: "soul_sand", 89: "glowstone",
    90: "obsidian", 91: "jack_o_lantern", 92: "white_wool", 93: "stone",
    94: "stone", 95: "glass", 96: "oak_planks", 97: "stone",
    98: "stone_bricks", 99: "brown_mushroom_block", 100: "red_mushroom_block",
    101: "iron_bars", 102: "glass_pane", 103: "melon", 104: "short_grass",
    105: "short_grass", 106: "vine", 107: "oak_planks", 108: "bricks",
    109: "stone_bricks", 110: "mycelium", 111: "lily_pad",
    112: "nether_bricks", 113: "nether_bricks", 114: "nether_bricks",
    115: "short_grass", 116: "bookshelf", 117: "stone", 118: "cauldron",
    119: "obsidian", 120: "stone", 121: "end_stone", 122: "obsidian",
    123: "glowstone", 124: "glowstone", 125: "oak_planks", 126: "oak_planks",
    127: "short_grass", 128: "sandstone", 129: "diamond_ore",
    130: "ender_chest", 131: "stone", 132: "stone", 133: "green_wool",
    134: "spruce_planks", 135: "birch_planks", 136: "jungle_planks",
    137: "stone", 138: "glass", 139: "cobblestone", 140: "stone",
    141: "short_grass", 142: "short_grass", 143: "oak_planks",
    144: "stone", 145: "anvil", 146: "trapped_chest", 147: "stone",
    148: "stone", 149: "stone", 150: "stone", 151: "glass",
    152: "red_wool", 153: "stone", 154: "iron_bars", 155: "polished_stone",
    156: "polished_stone", 157: "activator_rail", 158: "stone",
    159: "terracotta", 160: "glass_pane", 161: "oak_leaves", 162: "oak_log",
    163: "oak_planks", 164: "oak_planks", 165: "green_wool",
    166: "glass", 167: "iron_bars", 168: "prismarine", 169: "sea_lantern",
    170: "yellow_wool", 171: "white_wool", 172: "terracotta",
}

_LEGACY_PLANKS = ("oak_planks", "spruce_planks", "birch_planks", "jungle_planks")
_LEGACY_LOGS = ("oak_log", "spruce_log", "birch_log", "jungle_log")
_LEGACY_LEAVES = ("oak_leaves", "spruce_leaves", "birch_leaves", "jungle_leaves")
_LEGACY_WOOL = (
    "white_wool", "orange_wool", "magenta_wool", "light_blue_wool",
    "yellow_wool", "lime_wool", "pink_wool", "gray_wool",
    "light_gray_wool", "cyan_wool", "purple_wool", "blue_wool",
    "brown_wool", "green_wool", "red_wool", "black_wool",
)
_LEGACY_SLAB = (
    "stone", "sandstone", "oak_planks", "cobblestone",
    "bricks", "stone_bricks", "nether_bricks", "polished_stone",
)
_LEGACY_FLOWERS = (
    "poppy", "blue_orchid", "allium", "azure_bluet", "red_tulip",
    "orange_tulip", "white_tulip", "pink_tulip", "oxeye_daisy",
)
_LEGACY_STONE_VARIANTS = ("stone", "granite", "granite", "diorite",
                          "diorite", "andesite", "andesite")


def legacy_block_name(block_id, data=0):
    """Map a 1.7-1.12 numeric block id + metadata nibble to a Minecraft name."""
    if not isinstance(block_id, int):
        return "minecraft:stone"
    data = int(data) & 0xF if isinstance(data, int) else 0
    if block_id == 0:
        return "minecraft:air"
    if block_id == 1:
        name = _LEGACY_STONE_VARIANTS[data] if data < len(_LEGACY_STONE_VARIANTS) else "stone"
    elif block_id == 3:
        name = "podzol" if data == 2 else "dirt"
    elif block_id == 5:
        name = _LEGACY_PLANKS[data & 3]
    elif block_id == 6:
        name = ("oak_sapling", "spruce_sapling", "birch_sapling", "jungle_sapling")[data & 3]
    elif block_id == 12:
        name = "red_sand" if data == 1 else "sand"
    elif block_id == 17:
        name = _LEGACY_LOGS[data & 3]
    elif block_id == 18:
        name = _LEGACY_LEAVES[data & 3]
    elif block_id == 24:
        name = "chiseled_sandstone" if data == 1 else ("cut_sandstone" if data == 2 else "sandstone")
    elif block_id == 31:
        name = ("dead_bush", "short_grass", "fern")[data] if data < 3 else "short_grass"
    elif block_id == 35:
        name = _LEGACY_WOOL[data]
    elif block_id == 38:
        name = _LEGACY_FLOWERS[data] if data < len(_LEGACY_FLOWERS) else "poppy"
    elif block_id in (43, 44):
        name = _LEGACY_SLAB[data & 7]
    elif block_id == 95:
        name = ("white_stained_glass", "orange_stained_glass", "magenta_stained_glass",
                "light_blue_stained_glass", "yellow_stained_glass", "lime_stained_glass",
                "pink_stained_glass", "gray_stained_glass", "light_gray_stained_glass",
                "cyan_stained_glass", "purple_stained_glass", "blue_stained_glass",
                "brown_stained_glass", "green_stained_glass", "red_stained_glass",
                "black_stained_glass")[data]
    elif block_id == 161:
        name = _LEGACY_LEAVES[data & 1] if data & 1 else "oak_leaves"
    elif block_id == 162:
        name = "spruce_log" if data & 1 else "oak_log"
    elif block_id == 171:
        name = _LEGACY_WOOL[data]
    else:
        name = _LEGACY_BLOCKS.get(block_id, "stone")
    return "minecraft:" + name


def _iter_chunk_blocks(root):
    """Yield `(x, y, z, block_name)` for a parsed chunk NBT root."""
    if "sections" in root:
        sections = root.get("sections") or []
        x_chunk = root.get("xPos")
        z_chunk = root.get("zPos")
    elif isinstance(root.get("Level"), dict):
        level = root["Level"]
        sections = level.get("Sections") or []
        x_chunk = level.get("xPos")
        z_chunk = level.get("zPos")
    else:
        return
    if type(x_chunk) is not int or type(z_chunk) is not int:
        return
    for section in sections:
        if not isinstance(section, dict):
            continue
        y_section = section.get("Y")
        if type(y_section) is not int:
            continue
        if "block_states" in section and isinstance(section["block_states"], dict):
            states = section["block_states"]
            palette = states.get("palette") or []
            data = states.get("data")
        else:
            palette = section.get("Palette") or []
            data = section.get("BlockStates")
        if not (isinstance(palette, list) and palette):
            blocks = section.get("Blocks")
            if isinstance(blocks, list) and len(blocks) == 4096:
                nibble = section.get("Data")
                add = section.get("AddBlocks")
                if not isinstance(add, list):
                    add = section.get("Add")
                base_x = x_chunk * 16
                base_z = z_chunk * 16
                base_y = y_section * 16
                for local_y in range(16):
                    for local_z in range(16):
                        for local_x in range(16):
                            idx = (local_y * 256) + (local_z * 16) + local_x
                            block_id = blocks[idx]
                            if isinstance(add, list) and idx // 2 < len(add):
                                block_id |= ((add[idx // 2] >> (4 * (idx & 1))) & 0xF) << 8
                            block_data = 0
                            if isinstance(nibble, list) and idx // 2 < len(nibble):
                                block_data = (nibble[idx // 2] >> (4 * (idx & 1))) & 0xF
                            yield (base_x + local_x, base_y + local_y,
                                   base_z + local_z,
                                   legacy_block_name(block_id, block_data))
            continue
        names = []
        for entry in palette:
            if isinstance(entry, dict):
                names.append(entry.get("Name") or "minecraft:air")
            else:
                names.append("minecraft:air")
        indices = _palette_indices(names, data)
        base_x = x_chunk * 16
        base_z = z_chunk * 16
        base_y = y_section * 16
        for local_y in range(16):
            for local_z in range(16):
                for local_x in range(16):
                    idx = indices[(local_y * 256) + (local_z * 16) + local_x]
                    yield (base_x + local_x, base_y + local_y,
                           base_z + local_z, names[idx])


def _is_air(name):
    return isinstance(name, str) and name.split(":", 1)[-1].casefold() in (
        "air", "cave_air", "void_air", "structure_void")


def build_template(input_path, *, area=None, center=None, radius=None,
                   translate=(0, 0, 0), center_at=None, y_min=None, y_max=None,
                   solid_only=False, name=None, hide_props=True, spawn=None,
                   verbose=False):
    """Read Minecraft region files and return `(HubTemplate, summary)`."""
    regions = find_region_files(input_path)
    chunks = []
    chunk_bounds = [None, None, None, None]
    for region in regions:
        for _lx, _lz, root in read_region_chunks(region):
            chunks.append(root)
    if not chunks:
        raise ImportError_("no chunks found in region files")
    if area is not None:
        if len(area) != 4:
            raise ImportError_("area must be x0 z0 x1 z1")
        x0, z0, x1, z1 = (int(v) for v in area)
        if x1 <= x0 or z1 <= z0:
            raise ImportError_("area must have max > min")
    else:
        for root in chunks:
            if "sections" in root:
                cx, cz = root.get("xPos"), root.get("zPos")
            else:
                level = root.get("Level") if isinstance(root.get("Level"), dict) else {}
                cx, cz = level.get("xPos"), level.get("zPos")
            if type(cx) is not int or type(cz) is not int:
                continue
            bx0, bz0 = cx * 16, cz * 16
            bx1, bz1 = bx0 + 16, bz0 + 16
            if chunk_bounds[0] is None:
                chunk_bounds = [bx0, bz0, bx1, bz1]
            else:
                chunk_bounds[0] = min(chunk_bounds[0], bx0)
                chunk_bounds[1] = min(chunk_bounds[1], bz0)
                chunk_bounds[2] = max(chunk_bounds[2], bx1)
                chunk_bounds[3] = max(chunk_bounds[3], bz1)
        if center is not None:
            if radius is None:
                raise ImportError_("--center requires --radius")
            cx, cz = int(center[0]), int(center[1])
            r = int(radius)
            if r < 0:
                raise ImportError_("radius must be non-negative")
            x0, z0, x1, z1 = cx - r, cz - r, cx + r + 1, cz + r + 1
        elif chunk_bounds[0] is None:
            raise ImportError_("could not determine chunk bounds; pass --area")
        else:
            x0, z0, x1, z1 = chunk_bounds
    if center is not None and area is not None:
        raise ImportError_("use either --area or --center/--radius")
    if center_at is not None:
        if len(center_at) != 2:
            raise ImportError_("center-at must be X Z")
        tx = int(center_at[0]) - ((x0 + x1 - 1) // 2)
        tz = int(center_at[1]) - ((z0 + z1 - 1) // 2)
        translate = (tx, translate[1], tz)
    tx, ty, tz = (int(v) for v in translate)
    if y_min is not None:
        y_min = int(y_min)
    if y_max is not None:
        y_max = int(y_max)
        if y_min is not None and y_max < y_min:
            raise ImportError_("--y-max must be >= --y-min")

    non_air = {}
    unmapped = Counter()
    total_blocks = 0
    skipped_y = 0
    min_src_y = None
    max_src_y = None
    for root in chunks:
        for x, y, z, mc_name in _iter_chunk_blocks(root):
            if not (x0 <= x < x1 and z0 <= z < z1):
                continue
            if y_min is not None and y < y_min:
                continue
            if y_max is not None and y > y_max:
                continue
            total_blocks += 1
            if _is_air(mc_name):
                continue
            state = map_block_name(mc_name)
            if state == 0:
                continue
            dest_x, dest_y, dest_z = x + tx, y + ty, z + tz
            if not (0 <= dest_x <= 0xFFFF and 0 <= dest_z <= 0xFFFF):
                continue
            if not 0 <= dest_y <= 0x7F:
                skipped_y += 1
                continue
            non_air[(dest_x, dest_y, dest_z)] = state
            if min_src_y is None or y < min_src_y:
                min_src_y = y
            if max_src_y is None or y > max_src_y:
                max_src_y = y
            base = mc_name.split(":", 1)[-1].casefold()
            if base not in _MC_BLOCKS:
                unmapped[base] += 1

    cells = []
    if non_air:
        if solid_only:
            for (x, y, z), state in non_air.items():
                cells.append((x, y, z, state))
        else:
            vol_y0 = (min_src_y if y_min is None else y_min) + ty
            vol_y1 = (max_src_y if y_max is None else y_max) + ty
            vol_y0 = max(0, vol_y0)
            vol_y1 = min(0x7F, vol_y1)
            if vol_y1 >= vol_y0:
                for x in range(x0 + tx, x1 + tx):
                    if not 0 <= x <= 0xFFFF:
                        continue
                    for z in range(z0 + tz, z1 + tz):
                        if not 0 <= z <= 0xFFFF:
                            continue
                        for y in range(vol_y0, vol_y1 + 1):
                            key = (x, y, z)
                            cells.append((x, y, z, non_air.get(key, 0)))
            else:
                for (x, y, z), state in non_air.items():
                    cells.append((x, y, z, state))
    template_name = name or Path(input_path).stem or "hub-template"
    source = {
        "kind": "minecraft-anvil",
        "input": str(Path(input_path)),
        "regions": len(regions),
        "chunks": len(chunks),
        "area": [x0, z0, x1, z1],
        "translate": [tx, ty, tz],
        "y_range": [min_src_y, max_src_y],
        "solid_only": bool(solid_only),
        "source_blocks": total_blocks,
        "non_air_cells": len(non_air),
        "template_cells": len(cells),
        "skipped_y": skipped_y,
        "unmapped": dict(unmapped.most_common(32)),
    }
    template = HubTemplate(
        cells, name=template_name, enabled=True, revision=1,
        hide_props=hide_props, source=source, spawn=spawn,
    )
    return template, source


HALL_WIDTH = 128
HALL_HEIGHT = 128
HALL_Y_MIN = 1
HALL_Y_MAX = 127
HALL_SURFACE_Y = 64
HALL_CLEAR_Y = (60, 90)


def safe_hall_state(state):
    """Avoid states the live 1207 client rejects in Hall snapshots.

    The client resets the connection for block id 9 (bedrock) and for block
    ids >= 304 (poppy/sunflower and later entries). Map those to safe states
    the client renders: stone for bedrock, poppy for the flower ids.
    """
    block_id = state >> 6
    if block_id == 9:
        return 1 << 6
    if block_id >= 304:
        return (212 << 6) | 32
    return state


def fit_hall(template, *, width=HALL_WIDTH, height=HALL_HEIGHT,
             surface_y=HALL_SURFACE_Y, clear_y=HALL_CLEAR_Y, spawn=None):
    """Resample a template to fit the client's 128x128 Hall world.

    The client Hall world accepts cells only for x/z 0..127 and y 1..127,
    sorted by x/y/z, and resets on unsupported states. Resample source columns
    by nearest neighbour to the target width/height, map the source center
    surface height to `surface_y` while keeping the tallest source column at
    y=127, remap unsafe states, add an air box that clears the hardcoded Hall
    base, and return a sorted HubTemplate.
    """
    if not (1 <= int(width) <= 0xFFFF and 1 <= int(height) <= 0xFFFF):
        raise ImportError_("hall size must be positive")
    width, height = int(width), int(height)
    surface_y = max(HALL_Y_MIN, min(HALL_Y_MAX, int(surface_y)))
    clear0 = max(HALL_Y_MIN, min(HALL_Y_MAX, int(clear_y[0])))
    clear1 = max(clear0, min(HALL_Y_MAX, int(clear_y[1])))
    columns = {}
    for (x, y, z), state in template.cells.items():
        if state == 0 or y < HALL_Y_MIN or y > HALL_Y_MAX:
            continue
        columns.setdefault((x, z), []).append((y, state))
    if not columns:
        raise ImportError_("cannot fit an empty template")
    xs = [key[0] for key in columns]
    zs = [key[1] for key in columns]
    x0, x1 = min(xs), max(xs)
    z0, z1 = min(zs), max(zs)
    src_w = x1 - x0 + 1
    src_h = z1 - z0 + 1

    def sample(tx, tz):
        sx = x0 + min(src_w - 1, int((tx + 0.5) * src_w / width))
        sz = z0 + min(src_h - 1, int((tz + 0.5) * src_h / height))
        return sx, sz

    center_x, center_z = sample(width // 2, height // 2)
    center_top = max((y for y, _state in columns.get((center_x, center_z), ())),
                     default=None)
    if center_top is None:
        center_top = min(HALL_Y_MAX, surface_y)
    max_y = max(y for column in columns.values() for y, _state in column)
    if max_y > center_top:
        slope = (HALL_Y_MAX - surface_y) / (max_y - center_top)

        def map_y(y):
            return int(round(surface_y + (y - center_top) * slope))
    else:
        def map_y(y):
            return int(round(surface_y + (y - center_top)))

    mapped = {}
    for tx in range(width):
        for tz in range(height):
            sx, sz = sample(tx, tz)
            for y, state in columns.get((sx, sz), ()):
                ty = max(HALL_Y_MIN, min(HALL_Y_MAX, map_y(y)))
                mapped[(tx, ty, tz)] = safe_hall_state(state)

    cells = {}
    for x in range(width):
        for z in range(height):
            for y in range(clear0, clear1 + 1):
                cells[(x, y, z)] = 0
    cells.update(mapped)
    ordered = [(x, y, z, state) for (x, y, z), state in sorted(cells.items())]
    source = dict(template.source)
    source.update({
        "fit": [width, height],
        "source_size": [src_w, src_h],
        "vertical_map": f"{center_top}->{surface_y},{max_y}->{HALL_Y_MAX}",
        "clear_y": [clear0, clear1],
        "remapped": {"bedrock": "stone", "block_id>=304": "poppy"},
    })
    if spawn is None:
        spawn = template.spawn or [
            min(width - 1, width // 2 + 3),
            min(HALL_Y_MAX, surface_y + 1),
            min(height - 1, height // 2),
        ]
    return HubTemplate(
        ordered,
        name=(template.name or "hub-template") + f" (fitted {width}x{height})",
        enabled=template.enabled,
        revision=max(1, template.revision),
        hide_props=template.hide_props,
        source=source,
        spawn=list(spawn),
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", type=Path,
                        help="Minecraft world directory, region directory or .mca file")
    parser.add_argument("--out", type=Path, required=True,
                        help="output pebble-hub-template JSON (overwritten)")
    parser.add_argument("--area", nargs=4, type=int, metavar=("X0", "Z0", "X1", "Z1"),
                        help="Minecraft block rectangle (max exclusive)")
    parser.add_argument("--center", nargs=2, type=int, metavar=("X", "Z"),
                        help="source area center (requires --radius)")
    parser.add_argument("--radius", type=int, help="square radius around --center")
    parser.add_argument("--translate", nargs=3, type=int, default=(0, 0, 0),
                        metavar=("DX", "DY", "DZ"),
                        help="translation added to Minecraft coordinates (default 0 0 0)")
    parser.add_argument("--center-at", nargs=2, type=int, metavar=("X", "Z"),
                        help="translate the source area center to this Pebble x/z")
    parser.add_argument("--y-min", type=int, help="minimum Minecraft Y (inclusive)")
    parser.add_argument("--y-max", type=int, help="maximum Minecraft Y (inclusive)")
    parser.add_argument("--solid-only", action="store_true",
                        help="emit only non-air cells (overlay; do not clear base Hall)")
    parser.add_argument("--name", help="template name (default input basename)")
    parser.add_argument("--show-props", action="store_true",
                        help="keep upstream Hall realm_props (default hides them)")
    parser.add_argument("--spawn", nargs=3, type=int, metavar=("X", "Y", "Z"),
                        help="optional template spawn metadata")
    parser.add_argument("--fit-hall", action="store_true",
                        help="fit the imported map into the client's 128x128 Hall bounds")
    parser.add_argument("--hall-size", nargs=2, type=int, default=(128, 128),
                        metavar=("W", "H"), help="target Hall width/height for --fit-hall")
    parser.add_argument("--hall-surface-y", type=int, default=64,
                        help="target surface Y at the map center for --fit-hall (default 64)")
    parser.add_argument("--hall-clear-y", nargs=2, type=int, default=(60, 90),
                        metavar=("Y0", "Y1"), help="base-Hall clearing box Y range (default 60 90)")
    parser.add_argument("--cells-out", type=Path,
                        help="also write a base64 ordinary-cell snapshot for the local server")
    args = parser.parse_args(argv)
    try:
        template, summary = build_template(
            args.input, area=args.area, center=args.center, radius=args.radius,
            translate=args.translate, center_at=args.center_at,
            y_min=args.y_min, y_max=args.y_max, solid_only=args.solid_only,
            name=args.name, hide_props=not args.show_props, spawn=args.spawn,
        )
        if args.fit_hall:
            template = fit_hall(
                template, width=args.hall_size[0], height=args.hall_size[1],
                surface_y=args.hall_surface_y, clear_y=args.hall_clear_y,
                spawn=args.spawn,
            )
            summary["fit"] = [args.hall_size[0], args.hall_size[1]]
        template.save(args.out)
        if args.cells_out:
            raw = encode_cells(template.cell_tuples())
            args.cells_out.parent.mkdir(parents=True, exist_ok=True)
            args.cells_out.write_text(base64.b64encode(raw).decode("ascii"),
                                      encoding="utf-8")
    except (ImportError_, OSError, ValueError) as exc:
        print(f"import failed: {exc}", file=sys.stderr)
        return 1
    bounds = template.bounds()
    print(f"Wrote {args.out}: {len(template.cells)} cells, bounds {bounds}")
    print(f"  source chunks={summary['chunks']} non-air={summary['non_air_cells']} "
          f"skipped_y={summary['skipped_y']}")
    if summary["unmapped"]:
        print("  unmapped block names (mapped by fallback):")
        for name, count in list(summary["unmapped"].items())[:15]:
            print(f"    {count:6d}  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

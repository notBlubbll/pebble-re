"""Import a Minecraft Java (Anvil) map area into a Pebble hub template.

Reads `.mca` region files directly (no third-party NBT library), maps common
Minecraft block names to Pebble block IDs/data from the 1207 block catalogue,
and writes a `pebble-hub-template/1` JSON file usable by the proxy's
`/hub-template load <file>` command.

Supported chunk layouts:
  * 1.18+ root `sections` with `block_states` (palette + packed long data)
  * 1.13-1.17 `Level.Sections` with `Palette` / `BlockStates`

Air blocks are included inside the selected volume by default, so the template
overrides (clears) the client's hardcoded Hall base inside that volume. Pass
`--solid-only` to emit only non-air blocks (overlay on top of the base Hall).
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
import math
from pathlib import Path
import struct
import sys
import zlib

try:
    from _re.hub_template import HubTemplate
    from _re.block_names import RANGES as BLOCK_RANGES
except ImportError:  # direct execution: python _re/minecraft_import.py
    from hub_template import HubTemplate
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
        if not isinstance(palette, list) or not palette:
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
    args = parser.parse_args(argv)
    try:
        template, summary = build_template(
            args.input, area=args.area, center=args.center, radius=args.radius,
            translate=args.translate, center_at=args.center_at,
            y_min=args.y_min, y_max=args.y_max, solid_only=args.solid_only,
            name=args.name, hide_props=not args.show_props, spawn=args.spawn,
        )
        template.save(args.out)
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

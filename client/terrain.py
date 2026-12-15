"""Deterministic approximation of Pebble terrain and the local block palette.

This is a compact Python port of the generator in hayattgd/pebble_client
(`src/terrain.rs`, `src/blocks.rs`): the server only sends the sparse edit
overlay, so the client regenerates the base world locally from `(seed,
terrain)` and layers the edits on top for rendering and movement.
"""
from __future__ import annotations

import math
import random

SEA_LEVEL = 48
MAX_HEIGHT = 140
MAX_Y = 128

# Hall/dimension worlds have `joined.seed = null`; the server sends the Hall
# structure cells over a locally generated flat hall template.  Official Hall
# cells span x 16..93, y 64..77, z 39..90 and players stand at y=65.0, so the
# fallback base is a floor slab at y=64 with the decoded overlay on top.
HALL_BASE_Y = 64
HALL_REGION = (0, 128, 0, 128)
HALL_SPAWN = (50.5, 65.0, 64.5)

# Local palette indices (match the reference client's BlockId values).
AIR = 0
STONE = 1
COBBLESTONE = 2
DIRT = 3
GRASS = 4
SAND = 5
GRAVEL = 6
PLANKS = 7
LOG = 8
LEAVES = 9
WATER = 10
GLASS = 11
SNOW = 12
BEDROCK = 13
COAL_ORE = 14
IRON_ORE = 15
GOLD_ORE = 16
DIAMOND_ORE = 17
BRICKS = 18
LAVA = 19
OBSIDIAN = 20
SANDSTONE = 21
TALL_GRASS = 22
FLOWER = 23
TORCH = 24
MOSSY_STONE = 25
CACTUS = 26

# (name, top rgb, side rgb, solid, kind)
BLOCKS = [
    ("Air", (0, 0, 0), (0, 0, 0), False, "air"),
    ("Stone", (126, 126, 130), (120, 120, 124), True, "opaque"),
    ("Cobblestone", (116, 114, 112), (106, 104, 102), True, "opaque"),
    ("Dirt", (134, 97, 68), (128, 92, 64), True, "opaque"),
    ("Grass", (96, 160, 62), (118, 140, 76), True, "opaque"),
    ("Sand", (220, 208, 164), (213, 200, 156), True, "opaque"),
    ("Gravel", (133, 124, 122), (125, 117, 115), True, "opaque"),
    ("Oak Planks", (182, 144, 94), (172, 135, 87), True, "opaque"),
    ("Oak Log", (168, 136, 88), (104, 82, 52), True, "opaque"),
    ("Leaves", (72, 126, 52), (62, 112, 45), True, "opaque"),
    ("Water", (64, 126, 190), (52, 108, 166), False, "transparent"),
    ("Glass", (190, 220, 230), (160, 200, 214), True, "transparent"),
    ("Snow", (238, 242, 248), (220, 226, 236), True, "opaque"),
    ("Bedrock", (48, 48, 52), (40, 40, 44), True, "opaque"),
    ("Coal Ore", (98, 98, 100), (88, 88, 90), True, "opaque"),
    ("Iron Ore", (146, 132, 118), (132, 120, 108), True, "opaque"),
    ("Gold Ore", (172, 150, 86), (150, 132, 78), True, "opaque"),
    ("Diamond Ore", (96, 176, 188), (86, 156, 166), True, "opaque"),
    ("Bricks", (156, 92, 78), (142, 82, 70), True, "opaque"),
    ("Lava", (232, 110, 34), (206, 74, 24), False, "transparent"),
    ("Obsidian", (48, 38, 64), (40, 32, 54), True, "opaque"),
    ("Sandstone", (214, 198, 150), (200, 184, 138), True, "opaque"),
    ("Tall Grass", (79, 146, 52), (66, 128, 46), False, "cross"),
    ("Flower", (198, 90, 104), (92, 150, 64), False, "cross"),
    ("Torch", (252, 198, 64), (186, 132, 54), False, "cross"),
    ("Mossy Stone", (94, 122, 86), (82, 108, 76), True, "opaque"),
    ("Cactus", (62, 126, 64), (52, 108, 56), True, "opaque"),
]

BLOCK_COUNT = len(BLOCKS)


def block_name(block_id: int) -> str:
    if 0 <= block_id < BLOCK_COUNT:
        return BLOCKS[block_id][0]
    return f"Block {block_id}"


def block_colors(block_id: int):
    if 0 <= block_id < BLOCK_COUNT:
        return BLOCKS[block_id][1], BLOCKS[block_id][2]
    return BLOCKS[STONE][1], BLOCKS[STONE][2]


def is_solid(block_id: int) -> bool:
    if 0 <= block_id < BLOCK_COUNT:
        return BLOCKS[block_id][3]
    return True


def from_pebble_state(state: int) -> int:
    """Wire state -> local palette (capture-verified mapping, unknown -> stone)."""
    state = int(state)
    if state == 0:
        return AIR
    material = state >> 4
    return {
        0: AIR,
        4: STONE,
        8: COBBLESTONE,
        12: DIRT,
        16: GRASS,
        20: SAND,
        24: PLANKS,
        28: LOG,
        32: GLASS,
        40: TORCH,
        192: MOSSY_STONE,
        200: PLANKS,
        201: PLANKS,
        228: SANDSTONE,
        340: SNOW,
        388: CACTUS,
        420: BRICKS,
        824: OBSIDIAN,
        850: FLOWER,
    }.get(material, STONE)


# Choices shown in the console palette / used by `.block` name lookup.
PALETTE_STATES = {
    "air": 0,
    "stone": 64,
    "cobblestone": 128,
    "dirt": 192,
    "grass": 256,
    "sand": 320,
    "planks": 384,
    "log": 448,
    "glass": 512,
    "torch": 640,
    "mossy": 3072,
    "mossy_stone": 3072,
    "door": 3200,
    "sandstone": 3648,
    "snow": 5440,
    "cactus": 6208,
    "bricks": 6720,
    "obsidian": 13184,
    "flower": 13604,
    "bedrock": 576,
}
HOTBAR = (GRASS, DIRT, STONE, PLANKS, LOG, GLASS, SAND, SANDSTONE, OBSIDIAN)


def wire_state_name(state: int) -> str:
    state = int(state)
    if state == 0:
        return "Air"
    if state == 13604:
        return "Flower"
    if (state >> 4) in (200, 201):
        return "Wooden Door"
    local = from_pebble_state(state)
    return block_name(local)


class Perlin:
    """Small deterministic 2D/3D gradient noise."""

    _GRAD3 = (
        (1, 1, 0), (-1, 1, 0), (1, -1, 0), (-1, -1, 0),
        (1, 0, 1), (-1, 0, 1), (1, 0, -1), (-1, 0, -1),
        (0, 1, 1), (0, -1, 1), (0, 1, -1), (0, -1, -1),
    )

    def __init__(self, seed: int):
        rng = random.Random(int(seed) & 0xFFFFFFFF)
        perm = list(range(256))
        rng.shuffle(perm)
        self.perm = perm + perm

    @staticmethod
    def _fade(t):
        return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)

    @staticmethod
    def _lerp(a, b, t):
        return a + (b - a) * t

    def _h(self, x, y, z=0):
        return self.perm[(self.perm[(self.perm[x & 255] + y) & 255] + z) & 255]

    @staticmethod
    def _dot(g, x, y, z=0.0):
        return g[0] * x + g[1] * y + g[2] * z

    def noise2(self, x: float, y: float) -> float:
        xi = math.floor(x)
        yi = math.floor(y)
        xf = x - xi
        yf = y - yi
        u = self._fade(xf)
        v = self._fade(yf)
        aa = self._h(xi, yi, 0) % 12
        ab = self._h(xi, yi + 1, 0) % 12
        ba = self._h(xi + 1, yi, 0) % 12
        bb = self._h(xi + 1, yi + 1, 0) % 12
        g = self._GRAD3
        x1 = self._lerp(self._dot(g[aa], xf, yf, 0.0),
                        self._dot(g[ba], xf - 1, yf, 0.0), u)
        x2 = self._lerp(self._dot(g[ab], xf, yf - 1, 0.0),
                        self._dot(g[bb], xf - 1, yf - 1, 0.0), u)
        return self._lerp(x1, x2, v)

    def noise3(self, x: float, y: float, z: float) -> float:
        xi = math.floor(x)
        yi = math.floor(y)
        zi = math.floor(z)
        xf = x - xi
        yf = y - yi
        zf = z - zi
        u = self._fade(xf)
        v = self._fade(yf)
        w = self._fade(zf)
        g = self._GRAD3
        aaa = self._h(xi, yi, zi) % 12
        aba = self._h(xi, yi + 1, zi) % 12
        aab = self._h(xi, yi, zi + 1) % 12
        abb = self._h(xi, yi + 1, zi + 1) % 12
        baa = self._h(xi + 1, yi, zi) % 12
        bba = self._h(xi + 1, yi + 1, zi) % 12
        bab = self._h(xi + 1, yi, zi + 1) % 12
        bbb = self._h(xi + 1, yi + 1, zi + 1) % 12
        x1 = self._lerp(self._dot(g[aaa], xf, yf, zf),
                        self._dot(g[baa], xf - 1, yf, zf), u)
        x2 = self._lerp(self._dot(g[aba], xf, yf - 1, zf),
                        self._dot(g[bba], xf - 1, yf - 1, zf), u)
        x3 = self._lerp(self._dot(g[aab], xf, yf, zf - 1),
                        self._dot(g[bab], xf - 1, yf, zf - 1), u)
        x4 = self._lerp(self._dot(g[abb], xf, yf - 1, zf - 1),
                        self._dot(g[bbb], xf - 1, yf - 1, zf - 1), u)
        return self._lerp(self._lerp(x1, x2, v), self._lerp(x3, x4, v), w)


def hash3(x: int, y: int, z: int, seed: int) -> int:
    h = (int(seed) ^ 0x811C9DC5) & 0xFFFFFFFF
    for v in (x & 0xFFFFFFFF, y & 0xFFFFFFFF, z & 0xFFFFFFFF):
        h ^= v
        h = (h * 0x01000193) & 0xFFFFFFFF
        h ^= h >> 15
    return h


def fold_seed(seed: int) -> int:
    seed = int(seed) & 0xFFFFFFFFFFFFFFFF
    return ((seed & 0xFFFFFFFF) ^ ((seed >> 32) & 0xFFFFFFFF)) & 0xFFFFFFFF


def ring(radius: int):
    if radius == 0:
        yield (0, 0)
        return
    for x in range(-radius, radius + 1):
        for z in range(-radius, radius + 1):
            if abs(x) == radius or abs(z) == radius:
                yield (x, z)


class Terrain:
    def __init__(self, seed: int, terrain_id: int = 8):
        self.seed = int(seed) & 0xFFFFFFFF
        self.terrain_id = int(terrain_id)
        self.noise = Perlin(self.seed)
        self._height_cache = {}

    def _fbm2(self, x: float, z: float, octaves: int, persistence: float) -> float:
        frequency = 1.0
        amplitude = 1.0
        total = 0.0
        norm = 0.0
        for _ in range(octaves):
            total += self.noise.noise2(x * frequency, z * frequency) * amplitude
            norm += amplitude
            amplitude *= persistence
            frequency *= 2.0
        return total / norm if norm else 0.0

    def height(self, x: int, z: int) -> int:
        key = (int(x), int(z))
        cached = self._height_cache.get(key)
        if cached is not None:
            return cached
        fx = float(x)
        fz = float(z)
        # Keep the per-column cost bounded; the cache is cleared on realm
        # change, and only nearby columns are sampled.
        if len(self._height_cache) > 120000:
            self._height_cache.clear()
        continent = self._fbm2(fx * 0.0028, fz * 0.0028, 4, 0.5)
        hills = self._fbm2(fx * 0.011, fz * 0.011, 4, 0.5)
        detail = self._fbm2(fx * 0.047, fz * 0.047, 2, 0.5)
        mountain = min(max((continent - 0.12) / 0.88, 0.0), 1.0)
        ridge = (1.0 - abs(continent)) ** 2 * mountain
        height = SEA_LEVEL + continent * 34.0 + hills * 9.0 + detail * 2.0 + ridge * 38.0
        value = max(1, min(MAX_HEIGHT, int(height)))
        self._height_cache[key] = value
        return value

    def surface_block(self, height: int, x: int, z: int) -> int:
        if height <= SEA_LEVEL + 1:
            return SAND
        if height >= 86:
            return SNOW
        if hash3(x, 0, z, self.seed ^ 0xA53C9E17) % 37 == 0:
            return MOSSY_STONE
        return GRASS

    def surface_plant(self, x: int, z: int, height: int) -> int:
        if height <= SEA_LEVEL + 1 or height >= 84:
            return AIR
        if self.surface_block(height, x, z) != GRASS:
            return AIR
        roll = hash3(x, height, z, self.seed ^ 0xC2B2AE35) % 100
        if roll <= 4:
            return TALL_GRASS
        if roll in (5, 6):
            return FLOWER
        if roll == 7:
            return TORCH
        return AIR

    def voxel(self, x: int, y: int, z: int) -> int:
        height = self.height(x, z)
        if y < 0 or y > MAX_HEIGHT + 8:
            return AIR
        if y == 0:
            return BEDROCK
        if y > height:
            if y <= SEA_LEVEL:
                return WATER
            if y == height + 1:
                return self.surface_plant(x, z, height)
            return AIR
        depth = height - y
        if depth == 0:
            return self.surface_block(height, x, z)
        if height <= SEA_LEVEL + 2 and depth <= 3:
            return SAND
        if height >= 88 and depth <= 2:
            return SNOW
        if depth <= 3:
            return DIRT
        ore = hash3(x, y, z, self.seed ^ 0x9E3779B9) % 1000
        depth_bonus = min(depth // 12, 4)
        if ore < 5 + depth_bonus and y > 4:
            return (COAL_ORE, IRON_ORE, GOLD_ORE, DIAMOND_ORE)[ore % 4]
        if depth > 18 and hash3(x, y, z, self.seed ^ 0x51ED2701) % 233 == 0:
            return MOSSY_STONE
        return STONE

    def column_info(self, x: int, z: int, column_edits=None):
        """Return `(top_y, block_id, is_water)` for a column with edit overlay.

        `column_edits` maps `(x, z) -> {y: wire_state}` (maintained by the GUI
        from snapshots and `blocks_changed`).
        """
        x = int(x)
        z = int(z)
        base = self.height(x, z)
        edits = column_edits.get((x, z)) if column_edits else None
        if base < SEA_LEVEL:
            top = SEA_LEVEL
            block = WATER
            water = True
        else:
            top = base
            block = self.surface_block(base, x, z)
            water = False
        if not edits:
            return top, block, water
        solid_edits = {y: state for y, state in edits.items() if state != 0}
        air_edits = {y for y, state in edits.items() if state == 0}
        if water:
            if solid_edits:
                highest = max(solid_edits)
                if highest >= SEA_LEVEL:
                    return highest, from_pebble_state(solid_edits[highest]), False
            return top, block, water
        if solid_edits:
            highest = max(solid_edits)
            if highest >= top:
                top = highest
        while top > 0 and top in air_edits:
            top -= 1
        if top in solid_edits:
            return top, from_pebble_state(solid_edits[top]), False
        if top == base:
            return top, block, False
        if base - top >= 3:
            return top, DIRT, False
        return top, self.surface_block(base, x, z), False

    def spawn_position(self, bounds=None):
        for radius in range(0, 64):
            for dx, dz in ring(radius):
                height = self.height(dx, dz)
                if SEA_LEVEL + 2 < height < 86:
                    pos = [dx + 0.5, float(height + 2), dz + 0.5]
                    if bounds is not None:
                        pos = bounds.pose_to_wire(pos)
                    return pos
        pos = [0.5, float(SEA_LEVEL + 8), 0.5]
        if bounds is not None:
            pos = bounds.pose_to_wire(pos)
        return pos


def hall_base_column(x: int, z: int, region=HALL_REGION, base_y: int = HALL_BASE_Y):
    """Fallback Hall base: solid floor at base_y inside the region, void outside."""
    x0, x1, z0, z1 = region
    if x0 <= x < x1 and z0 <= z < z1:
        return base_y, STONE, False
    return 0, AIR, False


def hall_column(x: int, z: int, edits=None, region=HALL_REGION,
                base_y: int = HALL_BASE_Y):
    """Column info `(top_y, block_id, is_water)` for Hall with cell edits."""
    base_top, base_block, base_water = hall_base_column(x, z, region, base_y)
    if not edits:
        return base_top, base_block, base_water
    solid = {y: state for y, state in edits.items() if state != 0}
    removed = {y for y, state in edits.items() if state == 0}
    top = None
    block = AIR
    if base_block != AIR and base_top not in removed:
        top, block = base_top, base_block
    if solid:
        highest = max(solid)
        if top is None or highest > top:
            top = highest
            block = from_pebble_state(solid[highest])
    return (0, AIR, False) if top is None else (top, block, False)

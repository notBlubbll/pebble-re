"""Build a private, separate Pebble asset tree from a Minecraft Java client JAR.

Requires Pillow. No Minecraft or Pebble assets are included with this script.
It never edits the input trees, overwrites an output, or launches the game.
"""
import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
import zipfile

from PIL import Image, ImageChops


# Minecraft tints these grayscale textures in its renderer. Pebble's source
# textures are already colored, so bake in representative plains biome tints.
GRASS = (145, 189, 89)
FOLIAGE = (119, 171, 47)
SPRUCE = (97, 153, 97)
WATER = (63, 118, 228)
TINTS = {"grass_block_top": GRASS, "short_grass": GRASS,
         "oak_leaves": FOLIAGE, "spruce_leaves": SPRUCE,
         "vine": FOLIAGE, "water_still": WATER}

# Keys are Pebble names, values are Minecraft names. Unmatched Pebble-specific
# textures, models, audio and configuration are copied without modification.
BLOCK_ALIASES = {
    "grass_top": "grass_block_top", "grass_side": "grass_block_side",
    "snowy_grass_side": "grass_block_snow", "snowy_grass_top": "snow",
    "cobble": "cobblestone", "mossy_cobble": "mossy_cobblestone",
    "basalt": "basalt_side", "clay_bricks": "bricks", "clay_soft": "clay",
    "hardened_clay": "terracotta", "sandstone_side": "sandstone",
    "sandstone_bricks": "cut_sandstone", "polished_stone": "smooth_stone",
    "log_side": "oak_log", "log_side_lying": "oak_log", "log_top": "oak_log_top",
    "planks": "oak_planks", "redwood_log_side": "spruce_log",
    "redwood_log_top": "spruce_log_top", "redwood_planks": "spruce_planks",
    "mangrove_log_side": "mangrove_log", "pale_log_side": "pale_oak_log",
    "pale_log_top": "pale_oak_log_top", "sapling": "oak_sapling",
    "pine_sapling": "spruce_sapling", "redwood_sapling": "spruce_sapling",
    "mangrove_sapling": "mangrove_propagule", "farmland_wet": "farmland_moist",
    "cactus_up": "cactus_top", "cactus_down": "cactus_bottom",
    "pumpkin_up": "pumpkin_top", "pumpkin_down": "pumpkin_top",
    "pumpkin_carved": "carved_pumpkin", "mushroom": "red_mushroom",
    "mushroom_cap": "red_mushroom_block", "mushroom_cap_spot": "red_mushroom_block",
    "mushroom_cap_under": "mushroom_block_inside", "mushroom_stem_top": "mushroom_block_inside",
    "wool": "white_wool", "wool_white": "white_wool",
}
for _side in ("east", "west", "north", "south"):
    BLOCK_ALIASES["cactus_" + _side] = "cactus_side"
    BLOCK_ALIASES["pumpkin_" + _side] = "pumpkin_side"
for _face in ("top", "side", "bottom"):
    BLOCK_ALIASES["leaves_" + _face] = "oak_leaves"
    BLOCK_ALIASES["pine_leaves_" + _face] = "spruce_leaves"
    BLOCK_ALIASES["redwood_leaves_" + _face] = "spruce_leaves"
for _color in ("blue", "green", "light_blue", "orange", "purple", "red", "yellow"):
    BLOCK_ALIASES["wool_" + _color] = _color + "_wool"
for _i in range(5):
    BLOCK_ALIASES["short_grass_" + str(_i)] = "short_grass"
for _i in range(8):
    BLOCK_ALIASES["wheat_" + str(_i)] = "wheat_stage" + str(_i)
for _i in range(31):
    BLOCK_ALIASES["water_" + str(_i)] = "water_still"
for _i in range(43):
    BLOCK_ALIASES["lava_" + str(_i)] = "lava_still"
    BLOCK_ALIASES["magma_stone_" + str(_i)] = "magma"
for _color in ("", "_blue", "_green", "_purple", "_red", "_yellow"):
    _source = (_color.lstrip("_") + "_stained_glass") if _color else "glass"
    for _i in range(16):
        BLOCK_ALIASES["glass" + _color + "_" + str(_i)] = _source

ITEM_ALIASES = {
    "bucket_lava": "lava_bucket", "bucket_water": "water_bucket",
    "ingot_copper": "copper_ingot", "ingot_gold": "gold_ingot",
    "pork_cooked": "cooked_porkchop", "pork_raw": "porkchop",
}
for _tool in ("axe", "hoe", "pickaxe", "shovel", "sword"):
    ITEM_ALIASES["wood_" + _tool] = "wooden_" + _tool


def _png_name(kind, name):
    return f"assets/minecraft/textures/{kind}/{name}.png"


def _frame_number(target, source):
    if source in ("water_still", "lava_still", "magma"):
        return int(target.rsplit("_", 1)[1])
    return 0


def convert_png(raw, target, source):
    with Image.open(BytesIO(raw)) as im:
        if im.format != "PNG" or im.width != 16 or im.height < 16 or im.height > 4096 or im.height % 16:
            raise ValueError(f"{source} is not a 16-pixel-wide Minecraft PNG or frame strip")
        index = _frame_number(target, source) % (im.height // 16)
        tile = im.crop((0, index * 16, 16, index * 16 + 16)).convert("RGBA")
    if source in TINTS:
        tile = ImageChops.multiply(tile, Image.new("RGBA", tile.size, TINTS[source] + (255,)))
    if target == "log_side_lying":
        tile = tile.rotate(90)
    result = BytesIO()
    tile.save(result, format="PNG")
    return result.getvalue()


def make_plan(source, archive):
    """Validate all source images before copying any asset directory."""
    converted, missing = {}, []
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        counts = Counter(info.filename for info in infos)
        for pebble_kind, mc_kind, aliases in (("blocks", "block", BLOCK_ALIASES),
                                               ("items", "item", ITEM_ALIASES)):
            directory = source / "textures" / pebble_kind
            if not directory.is_dir():
                raise ValueError(f"missing Pebble texture directory: {directory}")
            for path in sorted(directory.glob("*.png")):
                target = path.stem
                minecraft = aliases.get(target, target)
                mc_kind_used = mc_kind
                if pebble_kind == "items" and target == "torch":
                    minecraft, mc_kind_used = "torch", "block"
                name = _png_name(mc_kind_used, minecraft)
                if not counts[name]:
                    if target in aliases:
                        missing.append(name)
                    continue
                if counts[name] != 1:
                    raise ValueError(f"ambiguous duplicate archive member: {name}")
                info = z.getinfo(name)
                if info.file_size > 8 * 1024 * 1024:
                    raise ValueError(f"Minecraft image is too large: {name}")
                converted[path.relative_to(source)] = (convert_png(z.read(info), target, minecraft), name)
    if missing:
        raise ValueError("Minecraft source is missing mapped textures: " + ", ".join(sorted(set(missing))))
    return converted


def build(source, archive, output):
    source = Path(source).resolve(strict=True)
    archive = Path(archive).resolve(strict=True)
    output = Path(output).resolve()
    if not source.is_dir() or not archive.is_file():
        raise ValueError("source must be a Pebble assets directory and archive must be a file")
    if output.exists() or source in output.parents or output in source.parents:
        raise ValueError("output must not exist or overlap the source assets")
    if output in archive.parents or output == archive:
        raise ValueError("output must not overlap the source archive")
    if any(path.is_symlink() or getattr(path, "is_junction", lambda: False)()
           for path in source.rglob("*")):
        raise ValueError("source asset tree contains links; refusing to follow them")
    converted = make_plan(source, archive)
    if not converted:
        raise ValueError("no compatible textures found")
    # copytree creates a new directory exclusively; it never merges into one.
    shutil.copytree(source, output)
    for relative, (data, _) in converted.items():
        (output / relative).write_bytes(data)
    digest = hashlib.sha256()
    with archive.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    manifest = {"source_archive_sha256": digest.hexdigest(),
                "textures": {relative.as_posix(): name for relative, (_, name) in converted.items()},
                "notes": "Tinted grass, foliage and water use approximate plains colors; animation strips are split into frames."}
    (output / "pebble-minecraft-look-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return Counter(relative.parts[1] for relative in converted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-assets", required=True, help="existing Pebble assets directory (read only)")
    parser.add_argument("--minecraft-jar", required=True, help="Minecraft client JAR or compatible resource-pack ZIP")
    parser.add_argument("--output", required=True, help="new private asset directory (must not exist)")
    args = parser.parse_args()
    counts = build(args.source_assets, args.minecraft_jar, args.output)
    print(f"Created {args.output}: {counts['blocks']} block and {counts['items']} item textures replaced.")
    print("Unmatched Pebble assets were retained. No client was started or modified.")


if __name__ == "__main__":
    main()

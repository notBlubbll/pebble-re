"""Render Pebble painting drafts to PNG for moderation and inspection.

Painting wire drafts carry:
  dimensions: [cells_w, cells_h]   (each cell is 16x16 pixels)
  palette: flat row-major list of palette indices (0..63), length cells_w*cells_h*256
  title: optional string

The 64-colour painting palette is the game's 8x8 palette (stored as 2x2-pixel
blocks in assets/textures/fx/palette.png).  This module renders every valid
game painting size: 1x1, 1x2, 1x3, 2x1, 2x2, 2x3, 3x2, 3x3, and any other
1..16-cell dimensions accepted by the server (16x16 pixels per cell).

Library use:
    from _re.painting_png import painting_to_png, painting_to_image
    png_bytes = painting_to_png(painting_record)          # bytes
    painting_to_png(painting_record, "out.png", scale=8) # writes a PNG
    image = painting_to_image(draft, scale=4)             # PIL.Image

CLI (renders all records in a server paintings.json):
    python -m _re.painting_png _re/state/paintings.json _re/paintings-out
    python -m _re.painting_png painting.json out.png --scale 8
"""
from __future__ import annotations

import argparse
import base64
import io
import json
from pathlib import Path
import re
import zlib

try:
    from PIL import Image
except ImportError as exc:  # pragma: no cover - Pillow is installed locally
    raise SystemExit("Pillow is required for painting PNG export") from exc

CELL_PIXELS = 16
MAX_CELLS = 16
PALETTE_SIZE = 64

# Exact 8x8 colours sampled from assets/textures/fx/palette.png (2x2 blocks).
PALETTE = (
    (0x1E, 0x1C, 0x24), (0x34, 0x32, 0x3A), (0x4E, 0x4C, 0x54), (0x68, 0x66, 0x6C),
    (0x82, 0x80, 0x84), (0x9C, 0x9A, 0x9C), (0xB6, 0xB4, 0xB4), (0xD0, 0xCE, 0xCC),
    (0xE8, 0xE6, 0xE2), (0xFA, 0xFA, 0xF8), (0x14, 0x12, 0x18), (0x47, 0x0E, 0x15),
    (0x73, 0x1E, 0x23), (0x9E, 0x39, 0x35), (0xCC, 0x62, 0x54), (0xF2, 0x8E, 0x75),
    (0x47, 0x19, 0x0B), (0x73, 0x37, 0x1B), (0x9E, 0x5D, 0x31), (0xCC, 0x8B, 0x4F),
    (0xF2, 0xBA, 0x6F), (0x47, 0x32, 0x0E), (0x73, 0x5B, 0x1E), (0x9E, 0x89, 0x35),
    (0xCC, 0xBE, 0x54), (0xF2, 0xEE, 0x75), (0x37, 0x47, 0x11), (0x54, 0x73, 0x23),
    (0x70, 0x9E, 0x3B), (0x8D, 0xCC, 0x5A), (0xA7, 0xF2, 0x7C), (0x17, 0x47, 0x16),
    (0x2A, 0x73, 0x2E), (0x44, 0x9E, 0x50), (0x64, 0xCC, 0x7B), (0x86, 0xF2, 0xA7),
    (0x1B, 0x47, 0x39), (0x32, 0x73, 0x63), (0x4E, 0x9E, 0x91), (0x70, 0xCC, 0xC4),
    (0x92, 0xF2, 0xF2), (0x19, 0x3C, 0x47), (0x2F, 0x5C, 0x73), (0x4A, 0x7B, 0x9E),
    (0x6B, 0x9B, 0xCC), (0x8D, 0xB7, 0xF2), (0x17, 0x29, 0x47), (0x2D, 0x40, 0x73),
    (0x47, 0x58, 0x9E), (0x68, 0x73, 0xCC), (0x8A, 0x8D, 0xF2), (0x33, 0x1F, 0x47),
    (0x5A, 0x38, 0x73), (0x86, 0x55, 0x9E), (0xB7, 0x78, 0xCC), (0xE4, 0x9B, 0xF2),
    (0x47, 0x2D, 0x23), (0x73, 0x51, 0x3E), (0x9E, 0x79, 0x5D), (0xCC, 0xA8, 0x81),
    (0xF2, 0xD3, 0xA4), (0xC4, 0xE2, 0xFA), (0xE2, 0xCE, 0xA0), (0xF0, 0xE8, 0xD0),
)


class PaintingError(ValueError):
    """Raised for a malformed painting draft or unsupported size."""


def _palette_from_image(path):
    image = Image.open(path).convert("RGB")
    if image.size == (8, 8):
        colors = [image.getpixel((x, y)) for y in range(8) for x in range(8)]
    elif image.size == (16, 16):
        # The shipped palette texture is 8x8 colours stored as 2x2 blocks.
        colors = [image.getpixel(((i % 8) * 2, (i // 8) * 2)) for i in range(64)]
    else:
        raise PaintingError(f"unsupported palette image size: {image.size}")
    return tuple(tuple(color) for color in colors)


def load_palette(palette=None):
    """Return 64 RGB(A) colours from a path, sequence, or the built-in palette."""
    if palette is None:
        return PALETTE
    if isinstance(palette, (str, Path)):
        return _palette_from_image(palette)
    colors = tuple(tuple(color[:3]) for color in palette)
    if len(colors) < PALETTE_SIZE:
        raise PaintingError(f"palette needs at least {PALETTE_SIZE} colours")
    return colors[:PALETTE_SIZE]


def extract_draft(painting):
    """Accept a server painting record, a draft dict, or raw JSON string/bytes."""
    if isinstance(painting, (str, bytes, bytearray)):
        painting = json.loads(painting)
    if isinstance(painting, dict) and isinstance(painting.get("draft"), dict):
        painting = painting["draft"]
    if not isinstance(painting, dict):
        raise PaintingError("painting must be a record, draft dict, or JSON")
    return painting


def _decode_palette(palette):
    """Decode compact on-disk palettes ("zlib:<base64>") back to index lists."""
    if isinstance(palette, str) and palette.startswith("zlib:"):
        try:
            raw = zlib.decompress(base64.b64decode(palette[5:]))
        except (ValueError, TypeError, zlib.error) as exc:
            raise PaintingError(f"invalid compressed palette: {exc}") from exc
        return list(raw)
    return palette


def painting_pixel_size(painting):
    """Return (width, height) in pixels for any valid painting size."""
    draft = extract_draft(painting)
    dims = draft.get("dimensions")
    if (not isinstance(dims, (list, tuple)) or len(dims) != 2
            or any(type(v) is not int for v in dims)):
        raise PaintingError("dimensions must be [cells_w, cells_h]")
    cells_w, cells_h = dims
    if not (1 <= cells_w <= MAX_CELLS and 1 <= cells_h <= MAX_CELLS):
        raise PaintingError(
            f"dimensions must be 1..{MAX_CELLS} cells each (got {cells_w}x{cells_h})")
    palette = _decode_palette(draft.get("palette"))
    expected = cells_w * cells_h * CELL_PIXELS * CELL_PIXELS
    if not isinstance(palette, list) or len(palette) != expected:
        raise PaintingError(
            f"palette must have {expected} entries for {cells_w}x{cells_h} "
            f"(got {len(palette) if isinstance(palette, list) else type(palette).__name__})")
    for value in palette:
        if type(value) is not int or not 0 <= value < PALETTE_SIZE:
            raise PaintingError(f"palette index out of range: {value!r}")
    return cells_w * CELL_PIXELS, cells_h * CELL_PIXELS


def painting_to_image(painting, *, palette=None, scale=1):
    """Return a PIL RGB Image of the painting, optionally nearest-neighbour scaled."""
    draft = extract_draft(painting)
    width, height = painting_pixel_size(draft)
    if type(scale) is not int or scale < 1:
        raise PaintingError("scale must be a positive integer")
    colors = load_palette(palette)
    data = [colors[index] for index in _decode_palette(draft["palette"])]
    image = Image.new("RGB", (width, height))
    image.putdata(data)
    if scale != 1:
        image = image.resize((width * scale, height * scale), Image.NEAREST)
    return image


def painting_to_png(painting, path=None, *, palette=None, scale=1):
    """Return PNG bytes; if path is given, also write the PNG there."""
    image = painting_to_image(painting, palette=palette, scale=scale)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    data = buffer.getvalue()
    if path is not None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return data


def painting_to_fitted_png(painting, size=512, *, palette=None):
    """Return a nearest-neighbour upscaled PNG whose longest side is size."""
    image = painting_to_image(painting, palette=palette)
    width, height = image.size
    if width >= height:
        target = (size, max(1, round(height * size / width)))
    else:
        target = (max(1, round(width * size / height)), size)
    image = image.resize(target, Image.NEAREST)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _safe_name(text, limit=48):
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(text or "painting")).strip("_")
    return (cleaned or "painting")[:limit]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", type=Path,
                        help="paintings.json, a single painting record, or a draft JSON file")
    parser.add_argument("output", type=Path,
                        help="output directory for a list, or output .png for one painting")
    parser.add_argument("--scale", type=int, default=1, help="nearest-neighbour upscale (default 1)")
    parser.add_argument("--palette", type=Path, default=None,
                        help="optional palette PNG (default: built-in 64-colour palette)")
    args = parser.parse_args(argv)
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        args.output.mkdir(parents=True, exist_ok=True)
        for index, item in enumerate(payload):
            draft = extract_draft(item)
            key = ""
            if isinstance(item, dict) and isinstance(item.get("id"), list):
                key = "_" + bytes(item["id"]).hex()[:8]
            name = f"{index:02d}{key}_{_safe_name(draft.get('title'))}.png"
            painting_to_png(item, args.output / name, palette=args.palette, scale=args.scale)
            print(args.output / name)
    else:
        painting_to_png(payload, args.output, palette=args.palette, scale=args.scale)
        print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

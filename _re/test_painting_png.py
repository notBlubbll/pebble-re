"""Offline tests for painting draft -> PNG rendering (all game sizes)."""
import base64
import io
import json
import tempfile
from pathlib import Path
import unittest
import zlib

from PIL import Image

from _re import painting_png


def synthetic_painting(dims, values=(0, 14, 63)):
    w, h = dims
    palette = [values[(i % len(values))] for i in range(w * h * 256)]
    return {"dimensions": [w, h], "title": f"test-{w}x{h}", "palette": palette}


class PaintingPngTests(unittest.TestCase):
    def test_all_game_painting_sizes_render_at_16_pixels_per_cell(self):
        for dims in ((1, 1), (1, 2), (1, 3), (2, 1), (2, 2), (2, 3), (3, 2), (3, 3), (16, 16)):
            with self.subTest(dims=dims):
                draft = synthetic_painting(dims)
                image = painting_png.painting_to_image(draft)
                self.assertEqual(image.size, (dims[0] * 16, dims[1] * 16))
                self.assertEqual(image.mode, "RGB")
                data = painting_png.painting_to_png(draft)
                self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
                decoded = Image.open(io.BytesIO(data))
                self.assertEqual(decoded.size, (dims[0] * 16, dims[1] * 16))

    def test_palette_indices_map_to_game_palette_colours(self):
        draft = synthetic_painting((1, 1), values=(0, 14, 63))
        image = painting_png.painting_to_image(draft)
        self.assertEqual(image.getpixel((0, 0)), painting_png.PALETTE[0])
        self.assertEqual(image.getpixel((1, 0)), painting_png.PALETTE[14])
        self.assertEqual(image.getpixel((2, 0)), painting_png.PALETTE[63])

    def test_scale_and_file_output_and_cli_list(self):
        draft = synthetic_painting((1, 2))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "one.png"
            painting_png.painting_to_png({"id": [1] * 16, "author": "test", "draft": draft},
                                         out, scale=4)
            with Image.open(out) as image:
                self.assertEqual(image.size, (64, 128))
            source = Path(tmp) / "paintings.json"
            source.write_text(json.dumps([
                {"id": [1] * 16, "author": "test", "draft": draft},
                {"id": [2] * 16, "author": "test", "draft": synthetic_painting((3, 3))},
            ]), encoding="utf-8")
            folder = Path(tmp) / "out"
            self.assertEqual(painting_png.main([str(source), str(folder)]), 0)
            pngs = sorted(folder.glob("*.png"))
            self.assertEqual(len(pngs), 2)
            with Image.open(pngs[0]) as image:
                self.assertEqual(image.size, (16, 32))
            with Image.open(pngs[1]) as image:
                self.assertEqual(image.size, (48, 48))

    def test_fitted_png_upscales_to_512_longest_side(self):
        cases = {(1, 1): (512, 512), (2, 2): (512, 512), (3, 3): (512, 512),
                 (2, 1): (512, 256), (1, 2): (256, 512), (3, 2): (512, 341)}
        for dims, expected in cases.items():
            with self.subTest(dims=dims):
                data = painting_png.painting_to_fitted_png(synthetic_painting(dims), 512)
                image = Image.open(io.BytesIO(data))
                self.assertEqual(image.size, expected)
                self.assertEqual(image.getpixel((0, 0)), painting_png.PALETTE[0])

    def test_compact_zlib_palette_renders_identically(self):
        draft = synthetic_painting((2, 2), values=(1, 2, 3, 63))
        compact = dict(draft)
        compact["palette"] = "zlib:" + base64.b64encode(
            zlib.compress(bytes(draft["palette"]), 9)).decode("ascii")
        self.assertEqual(painting_png.painting_to_png(compact),
                         painting_png.painting_to_png(draft))
        self.assertEqual(painting_png.painting_pixel_size(compact), (32, 32))

    def test_malformed_paintings_are_rejected(self):
        cases = (
            {"dimensions": [0, 1], "palette": [0] * 256},
            {"dimensions": [17, 1], "palette": [0] * 17 * 256},
            {"dimensions": [1, 1], "palette": [0] * 255},
            {"dimensions": [1, 1], "palette": [64] * 256},
            {"dimensions": [1, 1], "palette": [-1] * 256},
        )
        for draft in cases:
            with self.subTest(draft=draft["dimensions"]):
                with self.assertRaises(painting_png.PaintingError):
                    painting_png.painting_to_png(draft)


if __name__ == "__main__":
    unittest.main()

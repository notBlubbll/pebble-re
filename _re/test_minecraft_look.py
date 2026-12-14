"""Synthetic tests: no game assets or client profile are touched."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
import zipfile

try:
    from PIL import Image
    from _re.build_minecraft_look import build, make_plan
except ImportError:
    Image = None


def png(size, pixels):
    image = Image.new("RGBA", size)
    image.putdata(pixels)
    data = BytesIO()
    image.save(data, format="PNG")
    return data.getvalue()


@unittest.skipIf(Image is None, "Minecraft-look tests require Pillow")
class MinecraftLookTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.source = root / "assets"
        self.output = root / "output"
        self.archive = root / "client.jar"
        for category, names in (("blocks", ("grass_top", "water_0", "water_1", "log_side",
                                            "log_side_lying", "stone", "pebble_special")),
                                ("items", ("apple", "wood_pickaxe", "pebble_special"))):
            folder = self.source / "textures" / category
            folder.mkdir(parents=True)
            for name in names:
                (folder / (name + ".png")).write_bytes(b"synthetic original " + name.encode())
        (self.source / "shared-server.json").write_text('{"synthetic":true}', encoding="utf-8")
        (self.source / "music").mkdir()
        (self.source / "music" / "test.dat").write_bytes(b"unchanged")
        solid = png((16, 16), [(200, 200, 200, 255)] * 256)
        water = png((16, 32), [(100, 100, 100, 180)] * 256 + [(200, 200, 200, 180)] * 256)
        log = png((16, 16), [(x, y, 1, 255) for y in range(16) for x in range(16)])
        with zipfile.ZipFile(self.archive, "w") as z:
            for name, data in (("block/grass_block_top", solid), ("block/water_still", water),
                               ("block/oak_log", log), ("block/stone", solid),
                               ("item/apple", solid), ("item/wooden_pickaxe", solid)):
                z.writestr("assets/minecraft/textures/" + name + ".png", data)

    def tearDown(self):
        self.temp.cleanup()

    def test_build_preserves_source_and_converts_tint_and_animation(self):
        before = {p.relative_to(self.source): p.read_bytes() for p in self.source.rglob("*") if p.is_file()}
        counts = build(self.source, self.archive, self.output)
        self.assertEqual((counts["blocks"], counts["items"]), (6, 2))
        self.assertEqual(before, {p.relative_to(self.source): p.read_bytes() for p in self.source.rglob("*") if p.is_file()})
        self.assertEqual((self.output / "music/test.dat").read_bytes(), b"unchanged")
        self.assertEqual((self.output / "textures/blocks/pebble_special.png").read_bytes(), before[Path("textures/blocks/pebble_special.png")])
        self.assertEqual((self.output / "shared-server.json").read_bytes(), before[Path("shared-server.json")])
        with Image.open(self.output / "textures/blocks/grass_top.png") as im:
            self.assertEqual(im.size, (16, 16))
            self.assertEqual(im.getpixel((0, 0)), (113, 148, 69, 255))
        with Image.open(self.output / "textures/blocks/water_0.png") as a, Image.open(self.output / "textures/blocks/water_1.png") as b:
            self.assertEqual(a.getpixel((0, 0)), (24, 46, 89, 180))
            self.assertEqual(b.getpixel((0, 0)), (49, 92, 178, 180))
        with Image.open(self.output / "textures/blocks/log_side.png") as a, Image.open(self.output / "textures/blocks/log_side_lying.png") as b:
            self.assertEqual(a.rotate(90).tobytes(), b.tobytes())

    def test_existing_or_overlapping_output_is_never_overwritten(self):
        self.output.mkdir()
        marker = self.output / "existing.txt"
        marker.write_text("keep", encoding="utf-8")
        for output in (self.output, self.source, self.source / "nested", self.source.parent):
            with self.subTest(output=output), self.assertRaises(ValueError):
                build(self.source, self.archive, output)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_missing_mapped_texture_fails_before_creating_output(self):
        with zipfile.ZipFile(self.archive, "w") as z:
            z.writestr("placeholder", "x")
        with self.assertRaisesRegex(ValueError, "missing mapped textures"):
            build(self.source, self.archive, self.output)
        self.assertFalse(self.output.exists())

    def test_invalid_png_fails_before_creating_output(self):
        with zipfile.ZipFile(self.archive, "a") as z:
            z.writestr("assets/minecraft/textures/item/bread.png", b"bad")
        (self.source / "textures/items/bread.png").write_bytes(b"synthetic")
        with self.assertRaises(Exception):
            make_plan(self.source, self.archive)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()

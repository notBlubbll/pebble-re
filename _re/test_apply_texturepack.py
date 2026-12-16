"""Offline tests for _re/apply_texturepack.py."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from _re import apply_texturepack as pack


class ApplyTexturePackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.assets = self.root / "assets"
        (self.assets / "textures" / "blocks").mkdir(parents=True)
        (self.assets / "textures" / "blocks" / "stone.png").write_bytes(b"old")
        (self.assets / "textures" / "blocks" / "dirt.png").write_bytes(b"same")
        self.pack = self.root / "pack.zip"
        with zipfile.ZipFile(self.pack, "w") as z:
            z.writestr("assets/textures/blocks/stone.png", b"new")
            z.writestr("assets/textures/blocks/dirt.png", b"same")
            z.writestr("assets/textures/blocks/new.png", b"added")
            z.writestr("READMETOINSTALL.txt", b"ignored")
        self.backup = self.root / "backup.zip"

    def test_apply_merges_and_backs_up_then_restore_undoes(self):
        manifest = pack.apply_pack(self.pack, self.assets, self.backup)
        self.assertEqual(manifest["replaced"], ["textures/blocks/stone.png"])
        self.assertEqual(manifest["added"], ["textures/blocks/new.png"])
        self.assertEqual(manifest["unchanged"], ["textures/blocks/dirt.png"])
        self.assertEqual((self.assets / "textures" / "blocks" / "stone.png").read_bytes(), b"new")
        self.assertEqual((self.assets / "textures" / "blocks" / "new.png").read_bytes(), b"added")
        with zipfile.ZipFile(self.backup) as z:
            self.assertEqual(z.read("textures/blocks/stone.png"), b"old")
            self.assertEqual(json.loads(z.read("manifest.json"))["pack_sha256"],
                             manifest["pack_sha256"])
        pack.restore_pack(self.backup, self.assets)
        self.assertEqual((self.assets / "textures" / "blocks" / "stone.png").read_bytes(), b"old")
        self.assertEqual((self.assets / "textures" / "blocks" / "dirt.png").read_bytes(), b"same")
        self.assertFalse((self.assets / "textures" / "blocks" / "new.png").exists())

    def test_unsafe_paths_are_rejected(self):
        bad = self.root / "bad.zip"
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("assets/../evil.png", b"x")
        with self.assertRaisesRegex(ValueError, "unsafe"):
            pack.read_pack(bad)


if __name__ == "__main__":
    unittest.main()

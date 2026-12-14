"""Tests the private client downloader without accessing the network."""
import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from _re import fetch_minecraft_client as fetch


class Response(BytesIO):
    def __init__(self, body, url):
        super().__init__(body)
        self.url = url

    def geturl(self):
        return self.url


class FetchMinecraftClientTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.output = Path(self.temp.name) / "client.jar"
        self.body = b"synthetic client"
        self.url = "https://piston-data.mojang.com/v1/objects/test/client.jar"
        self.client = {"url": self.url, "size": len(self.body),
                       "sha1": hashlib.sha1(self.body).hexdigest()}

    def tearDown(self):
        self.temp.cleanup()

    def test_download_verifies_and_existing_file_is_not_overwritten(self):
        with patch.object(fetch, "metadata", return_value=self.client), patch.object(
                fetch, "urlopen", side_effect=lambda *a, **k: Response(self.body, self.url)):
            self.assertTrue(fetch.download("26.3", self.output))
            self.assertEqual(self.output.read_bytes(), self.body)
            self.assertFalse(fetch.download("26.3", self.output))
            self.output.write_bytes(b"user data")
            with self.assertRaises(FileExistsError):
                fetch.download("26.3", self.output)
            self.assertEqual(self.output.read_bytes(), b"user data")

    def test_bad_checksum_leaves_no_output(self):
        with patch.object(fetch, "metadata", return_value=self.client), patch.object(
                fetch, "urlopen", side_effect=lambda *a, **k: Response(b"x" * len(self.body), self.url)):
            with self.assertRaises(ValueError):
                fetch.download("26.3", self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.output.parent.iterdir()), [])

    def test_unexpected_url_is_rejected(self):
        for url in ("http://piston-data.mojang.com/x", "https://example.com/x",
                    "https://piston-data.mojang.com:444/x", "https://x@piston-data.mojang.com/x"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                fetch.check_url(url, "piston-data.mojang.com")


if __name__ == "__main__":
    unittest.main()

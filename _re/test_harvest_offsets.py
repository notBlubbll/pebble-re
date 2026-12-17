"""Offline tests for the offset harvester against the pinned 1602 build."""
import hashlib
import json
import os
import sys
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import harvest_offsets as ho  # noqa: E402


def _installed_1602():
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Pebble" / "Pebble.exe",
        Path(os.environ.get("APPDATA", "")) / "Pebble" / "updates" / "2026121602" / "Pebble" / "Pebble.exe",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return candidates[-1]


EXE_1602 = _installed_1602()


def _have_1602():
    if not EXE_1602.is_file():
        return False
    with open(EXE_1602, "rb") as stream:
        return hashlib.sha256(stream.read()).hexdigest() == ho.BUILD_1602_SHA256


HAVE_1602 = _have_1602()


class HarvesterFormattingTests(unittest.TestCase):
    def test_fmt_values(self):
        self.assertEqual(ho._fmt(0x140038E0F), "0x140038e0f")
        self.assertEqual(ho._fmt([1, 2]), "[0x1, 0x2]")
        self.assertEqual(ho._fmt("x"), "x")

    def test_expected_values_are_unique_keys(self):
        self.assertEqual(len(ho.EXPECTED_1602), len(set(ho.EXPECTED_1602)))


@unittest.skipUnless(HAVE_1602, "installed 2026121602 build not available")
class Harvester1602Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(EXE_1602, "rb") as stream:
            cls.data = stream.read()
        cls.h = ho.harvest(cls.data)

    def test_every_anchor_matches_the_reference_build(self):
        self.assertEqual(self.h.errors, [])
        self.assertEqual(self.h.sha256, ho.BUILD_1602_SHA256)
        for name, anchor in self.h.anchors.items():
            with self.subTest(anchor=name):
                self.assertEqual(anchor["status"], "ok",
                                 f"{name}: {anchor['value']} != {anchor['expected_1207']}")

    def test_key_sites_and_fields(self):
        anchors = self.h.anchors
        self.assertEqual(anchors["chat.slash_hook"]["value"], 0x14003FB58)
        self.assertEqual(anchors["dispatcher.entry"]["value"], 0x14006CF30)
        self.assertEqual(anchors["creative_inventory.catalogue"]["value"], 0x142576F98)
        self.assertEqual(anchors["creative_inventory.item_count"]["value"], 749)
        self.assertEqual(len(anchors["creative_inventory.gates"]["value"]), 14)
        self.assertEqual(anchors["slash.clearchat_string"]["value"], 0x1425119E8)
        self.assertEqual(anchors["field.speed_stat"]["value"], 0x145EC)
        self.assertEqual(anchors["field.coins"]["value"], 0x12F68)
        self.assertEqual(anchors["field.spawn_point"]["value"], 0x1474C)
        self.assertEqual(anchors["cave.idata"]["value"], 0x142B6525C)
        self.assertEqual(anchors["cave.reloc_tail"]["value"], 0x142B8E800)
        self.assertEqual(anchors["tick.hook"]["value"], 0x1402D92B9)

    def test_tables_match_documented_contents(self):
        tables = self.h.tables
        self.assertEqual(tables["multiplayer"]["va"], 0x1425119F8)
        self.assertEqual(tables["multiplayer"]["count"], 13)
        self.assertEqual(tables["multiplayer"]["entries"],
                         ["/help", "/leaderboard", "/friends", "/home", "/list",
                          "/realm", "/msg", "/r", "/tpa", "/tpaccept", "/mute",
                          "/unmute", "/clearchat"])
        self.assertEqual(tables["death_cause"]["va"], 0x14255FCD0)
        self.assertEqual(tables["death_cause"]["count"], 43)
        self.assertEqual(tables["death_cause"]["entries"][-1], "unknown")
        self.assertIn("dwarf", tables["death_cause"]["entries"])
        self.assertEqual(tables["model_keys"]["va"], 0x1425A6F58)
        self.assertEqual(tables["model_keys"]["count"], 159)
        self.assertEqual(tables["mob_rules"]["va"], 0x142532C70)
        self.assertEqual(tables["mob_rules"]["count"], 9)

    def test_report_is_json_serializable(self):
        report = self.h.report()
        text = json.dumps(report)
        parsed = json.loads(text)
        self.assertEqual(parsed["build"]["sha256"], ho.BUILD_1602_SHA256)
        self.assertIn("chat.slash_hook", parsed["anchors"])
        self.assertEqual(parsed["anchors"]["chat.slash_hook"]["value"], 0x14003FB58)
        self.assertEqual(parsed["tables"]["multiplayer"]["count"], 13)

    def test_cli_verify_1602(self):
        import io
        from contextlib import redirect_stdout, redirect_stderr
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = ho.main(["--exe", str(EXE_1602), "--verify-1602"])
        self.assertEqual(rc, 0, err.getvalue())
        self.assertIn("OK      chat.slash_hook", out.getvalue())
        self.assertIn("build sha256: " + ho.BUILD_1602_SHA256, out.getvalue())


if __name__ == "__main__":
    unittest.main()

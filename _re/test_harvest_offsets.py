"""Offline tests for the offset harvester against the pinned 1207 build."""
import hashlib
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import harvest_offsets as ho  # noqa: E402

EXE_1207 = os.path.join(
    os.environ.get("APPDATA", ""), "Pebble", "updates", "2026121207",
    "Pebble", "Pebble.exe")
def _have_1207():
    if not os.path.isfile(EXE_1207):
        return False
    with open(EXE_1207, "rb") as stream:
        return hashlib.sha256(stream.read()).hexdigest() == ho.BUILD_1207_SHA256


HAVE_1207 = _have_1207()


class HarvesterFormattingTests(unittest.TestCase):
    def test_fmt_values(self):
        self.assertEqual(ho._fmt(0x140038E0F), "0x140038e0f")
        self.assertEqual(ho._fmt([1, 2]), "[0x1, 0x2]")
        self.assertEqual(ho._fmt("x"), "x")

    def test_expected_values_are_unique_keys(self):
        self.assertEqual(len(ho.EXPECTED_1207), len(set(ho.EXPECTED_1207)))


@unittest.skipUnless(HAVE_1207, "installed 2026121207 build not available")
class Harvester1207Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(EXE_1207, "rb") as stream:
            cls.data = stream.read()
        cls.h = ho.harvest(cls.data)

    def test_every_anchor_matches_the_reference_build(self):
        self.assertEqual(self.h.errors, [])
        self.assertEqual(self.h.sha256, ho.BUILD_1207_SHA256)
        for name, anchor in self.h.anchors.items():
            with self.subTest(anchor=name):
                self.assertEqual(anchor["status"], "ok",
                                 f"{name}: {anchor['value']} != {anchor['expected_1207']}")

    def test_key_sites_and_fields(self):
        anchors = self.h.anchors
        self.assertEqual(anchors["chat.slash_hook"]["value"], 0x140038E0F)
        self.assertEqual(anchors["dispatcher.entry"]["value"], 0x1400685E0)
        self.assertEqual(anchors["creative_inventory.item_table"]["value"], 0x141F2F214)
        self.assertEqual(anchors["creative_inventory.item_count"]["value"], 206)
        self.assertEqual(len(anchors["creative_inventory.gates"]["value"]), 14)
        self.assertEqual(anchors["slash.clearchat_string"]["value"], 0x142218338)
        self.assertEqual(anchors["field.speed_stat"]["value"], 0xE6C4)
        self.assertEqual(anchors["field.coins"]["value"], 0x70C0)
        self.assertEqual(anchors["field.spawn_point"]["value"], 0xEADC)
        self.assertEqual(anchors["cave.idata"]["value"], 0x1426DF25C)

    def test_tables_match_documented_contents(self):
        tables = self.h.tables
        self.assertEqual(tables["help"]["va"], 0x141F394B0)
        self.assertEqual(tables["help"]["count"], 78)
        self.assertEqual(tables["help"]["entries"][0], "/help [page|command]")
        self.assertEqual(tables["multiplayer"]["count"], 13)
        self.assertEqual(tables["multiplayer"]["entries"],
                         ["/help", "/leaderboard", "/friends", "/home", "/list",
                          "/realm", "/msg", "/r", "/tpa", "/tpaccept", "/mute",
                          "/unmute", "/clearchat"])
        self.assertEqual(tables["summon"]["count"], 36)
        self.assertEqual(tables["summon"]["entries"][0], "pig")
        self.assertEqual(tables["summon"]["entries"][-1], "item")
        self.assertEqual(tables["summon_duplicate"]["va"], 0x14221A9C8)
        self.assertEqual(tables["death_cause"]["count"], 42)
        self.assertEqual(tables["death_cause"]["entries"][-1], "unknown")
        self.assertEqual(tables["model_keys"]["count"], 161)
        self.assertEqual(tables["mob_rules"]["count"], 9)

    def test_report_is_json_serializable(self):
        report = self.h.report()
        text = json.dumps(report)
        parsed = json.loads(text)
        self.assertEqual(parsed["build"]["sha256"], ho.BUILD_1207_SHA256)
        self.assertIn("chat.slash_hook", parsed["anchors"])
        self.assertEqual(parsed["anchors"]["chat.slash_hook"]["value"], 0x140038E0F)
        self.assertEqual(parsed["tables"]["help"]["count"], 78)

    def test_cli_verify_1207(self):
        import io
        from contextlib import redirect_stdout, redirect_stderr
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = ho.main(["--exe", EXE_1207, "--verify-1207"])
        self.assertEqual(rc, 0, err.getvalue())
        self.assertIn("OK      chat.slash_hook", out.getvalue())
        self.assertIn("build sha256: " + ho.BUILD_1207_SHA256, out.getvalue())


if __name__ == "__main__":
    unittest.main()

import copy
import json
import os
import tempfile
import unittest

from _re import hub_portals


def synthetic_dim(seed=12963100000000000001, name="Original"):
    record = copy.deepcopy(hub_portals._FALLBACK_TEMPLATE)
    record["key"] = f"r-{seed:016x}"
    record["seed"] = seed
    record["name"] = name
    return record


def synthetic_progress():
    record = synthetic_dim()
    door = copy.deepcopy(hub_portals.HUB_DOORS[0])
    return {
        "location": {"realm": {"kind": "hall"}},
        "inventory": {"main": []},
        "book": {
            "list": [record],
            "return_doors": {record["key"]: copy.deepcopy(door), "hall": {"feet": [1, 2, 3]}},
            "came": {record["key"]: ["hall", [1.0, 2.0, 3.0], 0.0], "hall": ["home:x", [1, 2, 3], 0.0]},
        },
        "portal_origins": [
            [{"kind": "hall"}, {"realm": {"kind": "home", "owner": "a" * 32},
                                "door": copy.deepcopy(door)}],
            [{"kind": "dimension", "key": hub_portals.dim_key_for_r_key(record["key"])},
             {"realm": {"kind": "hall"}, "door": copy.deepcopy(door)}],
        ],
    }


class HubPortalTests(unittest.TestCase):
    def test_generate_rotation_creates_eight_distinct_dimensions(self):
        with tempfile.TemporaryDirectory() as state:
            pages = hub_portals.encode_progress_pages(synthetic_progress())
            with open(os.path.join(state, "progress-a.json"), "w", encoding="utf-8") as fh:
                json.dump(pages, fh)
            rotation = hub_portals.generate_rotation(100, state)
            self.assertEqual(len(rotation["dimensions"]), len(hub_portals.HUB_DOORS))
            keys = [d["info"]["key"] for d in rotation["dimensions"]]
            seeds = [d["info"]["seed"] for d in rotation["dimensions"]]
            names = [d["info"]["title"] for d in rotation["dimensions"]]
            self.assertEqual(len(set(keys)), 8)
            self.assertEqual(len(set(seeds)), 8)
            self.assertEqual(len(set(names)), 8)
            for entry in rotation["dimensions"]:
                rec = entry["record"]
                self.assertEqual(rec["key"], hub_portals.r_key_for_dim(entry["info"]["key"]))
                self.assertEqual(rec["seed"], entry["info"]["seed"])
                self.assertEqual(rec["name"], entry["info"]["title"])
                self.assertTrue(entry["info"]["key"].startswith("book-"))
                self.assertEqual(len(entry["info"]["key"]), 21)

    def test_apply_rotation_binds_all_hub_doors_and_preserves_other_portals(self):
        with tempfile.TemporaryDirectory() as state:
            rotation = hub_portals.generate_rotation(1, state)
            progress = synthetic_progress()
            hub_portals.apply_rotation(progress, rotation)
            book = progress["book"]
            dim_keys = {d["info"]["key"] for d in rotation["dimensions"]}
            hall_origins = []
            other = []
            for origin in progress["portal_origins"]:
                dest, info = origin
                if info["realm"].get("kind") == "hall":
                    hall_origins.append(origin)
                else:
                    other.append(origin)
            self.assertEqual(len(other), 1)
            self.assertEqual(other[0][0], {"kind": "hall"})
            self.assertEqual(len(hall_origins), 8)
            doors = set()
            for origin in hall_origins:
                dest, info = origin
                self.assertEqual(dest["kind"], "dimension")
                self.assertIn(dest["key"], dim_keys)
                doors.add((tuple(tuple(s) for s in info["door"]["aperture"]["stands"]),
                           info["door"]["aperture"]["axis"]))
            self.assertEqual(doors, set(hub_portals._DOOR_KEYS))
            records = {r["key"]: r for r in book["list"] if isinstance(r, dict)}
            for entry in rotation["dimensions"]:
                r_key = entry["record"]["key"]
                self.assertIn(r_key, records)
                self.assertEqual(records[r_key]["name"], entry["info"]["title"])
                self.assertIn(r_key, book["return_doors"])
                self.assertEqual(book["came"][r_key][0], "hall")
            # The original dimension remains in the book list.
            self.assertIn(synthetic_dim()["key"], records)

    def test_rotation_is_idempotent_and_cleans_previous_generated_records(self):
        with tempfile.TemporaryDirectory() as state:
            first = hub_portals.generate_rotation(1, state)
            progress = synthetic_progress()
            hub_portals.apply_rotation(progress, first)
            snapshot = json.dumps(progress, sort_keys=True)
            hub_portals.apply_rotation(progress, first)
            self.assertEqual(json.dumps(progress, sort_keys=True), snapshot)
            second = hub_portals.generate_rotation(2, state, previous=first)
            hub_portals.apply_rotation(progress, second)
            old_keys = {d["record"]["key"] for d in first["dimensions"]}
            new_keys = {d["record"]["key"] for d in second["dimensions"]}
            records = {r["key"] for r in progress["book"]["list"]}
            self.assertTrue(old_keys.isdisjoint(records))
            self.assertTrue(new_keys.issubset(records))
            for key in old_keys:
                self.assertNotIn(key, progress["book"]["return_doors"])
                self.assertNotIn(key, progress["book"]["came"])

    def test_state_roundtrip_and_lookup(self):
        with tempfile.TemporaryDirectory() as state:
            rotation = hub_portals.generate_rotation(5, state)
            hub_portals.save_state(state, rotation)
            loaded = hub_portals.load_state(state)
            self.assertEqual(loaded["slot"], 5)
            lookup = hub_portals.dimension_lookup(loaded)
            for entry in rotation["dimensions"]:
                self.assertEqual(lookup[entry["info"]["key"]]["title"], entry["info"]["title"])

    def test_progress_pages_roundtrip(self):
        progress = synthetic_progress()
        pages = hub_portals.encode_progress_pages(progress)
        decoded = hub_portals.decode_progress_pages(pages)
        self.assertEqual(decoded, progress)


if __name__ == "__main__":
    unittest.main()

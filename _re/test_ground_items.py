"""Disposable synthetic tests for the experimental ground-item database."""
from contextlib import closing
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from _re.ground_items import GroundStore, item_json


def item(ident=1, count=3):
    return {"id": ident, "stack": {"id": 5, "n": count, "data": 7},
            "p": [1, 2, 3], "v": [0, 1, 0], "delay": 0.5,
            "held": True, "max": 64, "carried": {"record": {"synthetic": True}}}


class GroundStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / "ground.sqlite3")
        self.store = GroundStore(self.path)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_drop_take_metadata_and_restart(self):
        original = item((1 << 64) - 1)
        self.assertEqual(self.store.drop("home:a", "player-a", original), (1, True))
        self.assertEqual(self.store.drop("home:b", "player-a", item(1)), (1, True))
        self.store.close()
        self.store = GroundStore(self.path)
        self.assertEqual(self.store.page("home:a"), ([original], None))
        taken, seq = self.store.take("home:a", "player-b", 42, original["id"], 3)
        self.assertEqual((taken, seq), (original, 2))
        self.assertIsNone(self.store.take("home:a", "player-b", 42, original["id"], 3))
        self.assertEqual(self.store.drop("home:a", "player-a", original), (1, False))
        self.assertEqual(self.store.page("home:a"), ([], None))
        self.assertEqual(self.store.page("home:b"), ([item(1)], None))
        self.store.close()
        self.store = GroundStore(self.path)
        self.assertEqual(self.store.page("home:a"), ([], None))
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM takes").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT active FROM realms WHERE realm='home:a'").fetchone()[0], 0)

    def test_duplicate_id_and_partial_take_cannot_change_items(self):
        original = item()
        self.assertEqual(self.store.drop("a", "p", original), (1, True))
        self.assertEqual(self.store.drop("a", "p", original), (1, False))
        with self.assertRaises(ValueError):
            self.store.drop("a", "other", original)
        with self.assertRaises(ValueError):
            self.store.drop("a", "p", item(1, 2))
        self.assertIsNone(self.store.take("a", "p", 4, 1, 2))
        self.assertEqual(self.store.page("a"), ([original], None))

    def test_pagination_is_unsigned_and_continues_after_last_id(self):
        ids = list(range(64)) + [1 << 63, (1 << 64) - 1]
        for ident in reversed(ids):
            self.store.drop("a", "p", item(ident))
        page, cursor = self.store.page("a")
        self.assertEqual([x["id"] for x in page], ids[:64])
        self.assertEqual(cursor, ids[63])
        page, cursor = self.store.page("a", cursor)
        self.assertEqual([x["id"] for x in page], ids[64:])
        self.assertIsNone(cursor)

    def test_concurrent_lower_id_insert_is_not_in_later_pages(self):
        # This documents a limitation, not snapshot-safe pagination: a new
        # item before the cursor is missed until the client starts over.
        for ident in range(1, 66):
            self.store.drop("a", "p", item(ident))
        first, cursor = self.store.page("a")
        self.store.drop("a", "p", item(0))
        last, next_cursor = self.store.page("a", cursor)
        self.assertEqual((len(first), cursor, next_cursor), (64, 64, None))
        self.assertEqual([x["id"] for x in last], [65])
        self.assertNotIn(0, [x["id"] for x in first + last])
        self.assertEqual(self.store.page("a")[0][0]["id"], 0)

    def test_lost_pickup_success_is_not_replayed_after_restart(self):
        # Simulate an acknowledgement lost after commit; never use a real
        # player save to test the unresolved client recovery behavior.
        self.store.drop("a", "p", item())
        taken, seq = self.store.take("a", "p", 42, 1, 3)
        self.assertEqual((taken, seq), (item(), 2))
        self.store.close()
        self.store = GroundStore(self.path)
        self.assertIsNone(self.store.take("a", "p", 42, 1, 3))
        self.assertEqual(self.store.page("a"), ([], None))
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM takes").fetchone()[0], 1)

    def test_large_items_paginate_within_the_frame_budget(self):
        for ident in range(3):
            large = item(ident)
            large["carried"] = {"record": "x" * 6000}
            self.store.drop("a", "p", large)
        first, cursor = self.store.page("a")
        self.assertEqual([i["id"] for i in first], [0, 1])
        self.assertEqual(cursor, 1)
        last, cursor = self.store.page("a", cursor)
        self.assertEqual([i["id"] for i in last], [2])
        self.assertIsNone(cursor)

    def test_settle_and_release_keep_opaque_metadata(self):
        original = item()
        self.store.drop("a", "p", original)
        settled = self.store.settle("a", 1, [4, 5, 6])
        self.assertEqual(settled["p"], [4, 5, 6])
        self.assertNotIn("v", settled)
        released = self.store.release("a", [1, 1, 999])
        self.assertEqual(len(released), 1)
        self.assertNotIn("held", released[0])
        self.assertEqual(released[0]["carried"], original["carried"])
        self.assertEqual(self.store.page("a"), (released, None))

    def test_storage_failure_rolls_back_item_and_sequence(self):
        self.store.drop("a", "p", item())
        self.store._db.execute("CREATE TRIGGER fail_take BEFORE INSERT ON takes "
                               "BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.take("a", "p", 1, 1, 3)
        self.assertEqual(self.store.page("a"), ([item()], None))
        self.assertEqual(self.store.drop("a", "p", item(2)), (2, True))

    def test_competing_takes_have_only_one_winner(self):
        self.store.drop("a", "p", item())
        barrier = threading.Barrier(3)
        results = []
        def worker(actor):
            barrier.wait()
            results.append(self.store.take("a", actor, 1, 1, 3))
        threads = [threading.Thread(target=worker, args=(str(i),)) for i in range(2)]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join()
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(self.store.page("a"), ([], None))

    def test_competing_database_connections_have_only_one_winner(self):
        self.store.drop("a", "p", item())
        other = GroundStore(self.path)
        try:
            barrier = threading.Barrier(3)
            results, errors = [], []
            def worker(store, actor):
                try:
                    barrier.wait()
                    results.append(store.take("a", actor, 1, 1, 3))
                except Exception as exc:
                    errors.append(exc)
            threads = [threading.Thread(target=worker, args=(store, str(i)))
                       for i, store in enumerate((self.store, other))]
            for thread in threads:
                thread.start()
            barrier.wait()
            for thread in threads:
                thread.join(timeout=5)
            self.assertFalse(any(thread.is_alive() for thread in threads))
            self.assertEqual(errors, [])
            self.assertEqual(len(results), 2)
            self.assertEqual(sum(result is not None for result in results), 1)
            self.assertEqual(other.page("a"), ([], None))
        finally:
            other.close()

    def test_capacity_counter_is_transactional(self):
        with patch("_re.ground_items.MAX_ITEMS_PER_REALM", 1):
            self.store.drop("a", "p", item(1))
            with self.assertRaises(ValueError):
                self.store.drop("a", "p", item(2))
            self.store.take("a", "p", 1, 1, 3)
            self.assertEqual(self.store.drop("a", "p", item(2)), (3, True))

    def test_invalid_items_and_cursors_are_rejected(self):
        for bad in (True, -1, 1 << 64, "1", None):
            with self.subTest(bad=bad):
                invalid = item()
                invalid["id"] = bad
                with self.assertRaises(ValueError):
                    item_json(invalid)
                if bad is not None:
                    with self.assertRaises(ValueError):
                        self.store.page("a", bad)
        for change in ({"p": [1, float("nan"), 3]}, {"v": [0, float("inf"), 0]},
                       {"stack": {"id": 5, "n": 0}}, {"held": 1}, {"delay": -1},
                       {"carried": {"record": "x" * 20000}}):
            invalid = dict(item(), **change)
            with self.assertRaises(ValueError):
                item_json(invalid)


if __name__ == "__main__":
    unittest.main()

"""Friend storage tests with synthetic identities and isolated databases."""
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from _re.friends import FriendStore


ALICE = "a" * 32
BOB = "b" * 32
CAROL = "c" * 32


class FriendStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name) / "friends.sqlite3")
        self.store = FriendStore(self.path)
        for ident, name in ((ALICE, "Alice"), (BOB, "Bob"), (CAROL, "Carol")):
            self.store.register(ident, name)

    def test_invite_accept_persistence_and_remove(self):
        self.store.invite(ALICE, BOB)
        self.assertEqual(self.store.incoming(BOB), [(ALICE, "Alice")])
        self.assertEqual(self.store.friends(ALICE), [])
        with self.assertRaises(ValueError):
            self.store.accept(ALICE, CAROL)
        self.assertEqual(self.store.incoming(BOB), [(ALICE, "Alice")])
        self.store.accept(ALICE, BOB)
        self.store = FriendStore(self.path)
        self.assertEqual(self.store.friends(ALICE), [(BOB, "Bob")])
        self.assertEqual(self.store.friends(BOB), [(ALICE, "Alice")])
        self.assertEqual(self.store.incoming(BOB), [])
        self.assertTrue(self.store.remove(BOB, ALICE))
        self.assertFalse(self.store.remove(BOB, ALICE))
        self.assertEqual(self.store.friends(ALICE), [])

    def test_reject_invalid_and_unsolicited_operations(self):
        with self.assertRaises(ValueError):
            self.store.invite(ALICE, ALICE)
        with self.assertRaises(ValueError):
            self.store.invite("invalid", BOB)
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.invite(ALICE, "d" * 32)
        with self.assertRaises(ValueError):
            self.store.accept(ALICE, BOB)
        self.store.invite(ALICE, BOB)
        with self.assertRaises(ValueError):
            self.store.invite(BOB, ALICE)
        self.assertTrue(self.store.remove(BOB, ALICE))
        self.assertEqual(self.store.incoming(BOB), [])
        self.assertEqual(self.store.friends(BOB), [])

    def test_name_lookup_and_collision(self):
        self.assertEqual(self.store.find_name("aLiCe"), (ALICE, "Alice"))
        self.assertIsNone(self.store.find_name("not a username"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.register("d" * 32, "ALICE")

    def test_simultaneous_invites_cannot_create_two_pending_requests(self):
        start = threading.Barrier(2)
        outcomes = []

        def invite(a, b):
            start.wait(timeout=5)
            try:
                self.store.invite(a, b)
                outcomes.append("created")
            except (ValueError, sqlite3.IntegrityError):
                outcomes.append("rejected")

        threads = [threading.Thread(target=invite, args=(ALICE, BOB)),
                   threading.Thread(target=invite, args=(BOB, ALICE))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())
        self.assertCountEqual(outcomes, ["created", "rejected"])
        self.assertEqual(len(self.store.incoming(ALICE)) + len(self.store.incoming(BOB)), 1)


if __name__ == "__main__":
    unittest.main()

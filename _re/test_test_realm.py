"""Synthetic tests for the opt-in /test realm switch; never starts a client."""
import unittest

from mods.private_server.commands import test_realm


def page(index, total, data=""):
    return {"type": "switch_test_realm", "index": index, "total": total, "data": data}


class FailClosed(unittest.TestCase):
    """Default behaviour must stay exactly as it was: refuse and discard."""

    def setUp(self):
        self.state = {}

    def test_first_page_earns_one_rejection_then_the_batch_is_discarded(self):
        self.assertEqual(test_realm.handle_pages(self.state, page(0, 3))["type"], "test_realm_rejected")
        self.assertIsNone(test_realm.handle_pages(self.state, page(1, 3)))
        self.assertIsNone(test_realm.handle_pages(self.state, page(2, 3)))
        # a new batch may retry
        self.assertEqual(test_realm.handle_pages(self.state, page(0, 1))["type"], "test_realm_rejected")

    def test_enabled_is_off_by_default(self):
        self.assertEqual(test_realm.handle_pages(self.state, page(0, 2))["type"], "test_realm_rejected")


class Enabled(unittest.TestCase):
    def setUp(self):
        self.state = {}

    def test_last_page_of_a_batch_acks_once(self):
        self.assertIsNone(test_realm.handle_pages(self.state, page(0, 3), True))
        self.assertIsNone(test_realm.handle_pages(self.state, page(1, 3), True))
        self.assertEqual(test_realm.handle_pages(self.state, page(2, 3), True),
                         {"type": "test_realm_changing"})
        self.assertNotIn("test_realm_batch", self.state)

    def test_single_page_batch_acks(self):
        self.assertEqual(test_realm.handle_pages(self.state, page(0, 1), True),
                         {"type": "test_realm_changing"})

    def test_malformed_or_reordered_pages_are_refused(self):
        self.assertEqual(test_realm.handle_pages(self.state, page(0, 2), True), None)
        for bad in ({"index": 1}, page("1", 2), page(-1, 2), page(2, 2), page(0, 0)):
            with self.subTest(bad=bad):
                reply = test_realm.handle_pages(self.state, bad, True)
                self.assertEqual(reply["type"], "test_realm_rejected")
                self.assertNotIn("test_realm_batch", self.state)

    def test_snapshot_payload_is_never_stored(self):
        secret = "sensitive-player-snapshot"
        test_realm.handle_pages(self.state, page(0, 1, secret), True)
        self.assertFalse(any(secret in str(v) for v in self.state.values()))


if __name__ == "__main__":
    unittest.main()

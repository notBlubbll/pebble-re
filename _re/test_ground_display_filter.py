"""Synthetic tests for the optional proxy-only ground display filter."""
import json
import struct
import unittest
from unittest.mock import patch

from _re.ground_display_filter import GroundDisplayFilter

REALM = {'kind': 'home', 'seed': 123}
OTHER_REALM = {'kind': 'hall'}


def item(ident, pos):
    return {'id': ident, 'stack': {'id': 5, 'n': 1}, 'p': pos}


def news(items=(), gone=(), realm=REALM):
    return {'type': 'ground_news', 'realm': realm, 'items': list(items), 'gone': list(gone)}


def encode(message):
    raw = json.dumps(message, separators=(',', ':')).encode()
    return struct.pack('>I', len(raw)) + raw


def decode(data):
    result = []
    while data:
        length = struct.unpack('>I', data[:4])[0]
        result.append(json.loads(data[4:4 + length]))
        data = data[4 + length:]
    return result


class GroundDisplayFilterTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.view = GroundDisplayFilter(clock=lambda: self.now)

    def test_five_second_interval_and_hidden_items_stay_hidden(self):
        first, second, third = item(1, [0, 0, 0]), item(2, [1, 0, 0]), item(3, [2, 0, 0])
        self.assertEqual(self.view.filter(news([first])), news([first]))
        self.now = 4.999
        self.assertIsNone(self.view.filter(news([second])))
        self.now = 5.0
        self.assertIsNone(self.view.filter(news([second])))
        self.assertEqual(self.view.filter(news([third])), news([third]))
        self.assertEqual(self.view.suppressed, 2)

    def test_duplicate_position_hidden_even_after_interval(self):
        first = item(1, [0, 0, 0])
        duplicate = item(2, [0.0, 0.0, 0.0])
        self.assertEqual(self.view.filter(news([first])), news([first]))
        self.now = 10
        self.assertIsNone(self.view.filter(news([duplicate])))
        gone = news(gone=[1, 2])
        self.assertEqual(self.view.filter(gone), gone)
        self.assertEqual(self.view.filter(news([duplicate])), news([duplicate]))

    def test_realm_scoped_locations_but_connection_wide_interval(self):
        self.assertEqual(self.view.filter(news([item(1, [0, 0, 0])])), news([item(1, [0, 0, 0])]))
        self.now = 2
        self.assertIsNone(self.view.filter(news([item(1, [0, 0, 0])], realm=OTHER_REALM)))
        self.assertEqual(self.view.filter(news(gone=[1], realm=OTHER_REALM)), news(gone=[1], realm=OTHER_REALM))
        self.now = 5
        self.assertEqual(self.view.filter(news([item(1, [0, 0, 0])], realm=OTHER_REALM)),
                         news([item(1, [0, 0, 0])], realm=OTHER_REALM))

    def test_visible_updates_pass_and_server_gone_is_not_invented(self):
        self.view.filter(news([item(1, [0, 0, 0])]))
        update = news([item(1, [3, 0, 0]), item(2, [3, 0, 0])], gone=[55])
        filtered = self.view.filter(update)
        self.assertEqual(filtered, news([item(1, [3, 0, 0])], gone=[55]))
        self.assertEqual(update['items'], [item(1, [3, 0, 0]), item(2, [3, 0, 0])])
        self.assertEqual(filtered['gone'], [55])
        self.assertEqual(self.view.filter(news(gone=[1])), news(gone=[1]))

    def test_carried_updates_are_never_hidden_even_if_previously_hidden(self):
        self.view.filter(news([item(1, [0, 0, 0])]))
        hidden = item(2, [0, 0, 0])
        self.assertIsNone(self.view.filter(news([hidden])))
        carried = dict(hidden, carried={'record': 10}, held=True)
        self.assertEqual(self.view.filter(news([carried])), news([carried]))
        # The item was exposed to the client, so later normal updates must pass.
        self.assertEqual(self.view.filter(news([hidden])), news([hidden]))

    def test_strict_carried_filter_preserves_current_transactions_and_held(self):
        view = GroundDisplayFilter(clock=lambda: 0, filter_carried=True)
        first = dict(item(1, [0, 0, 0]), carried={'record': 'example'})
        hidden = dict(item(2, [0, 0, 0]), carried={'record': 'example'})
        active = dict(item(3, [0, 0, 0]), carried={'record': 'example'})
        held = dict(item(4, [0, 0, 0]), carried={'record': 'example'}, held=True)
        view.observe_client({'type': 'drop_ground_item', 'realm': REALM, 'item': active})
        self.assertEqual(view.filter(news([first, hidden, active, held])), news([first, active, held]))
        view.observe_client({'type': 'take_ground_item', 'realm': REALM, 'id': 2})
        self.assertEqual(view.filter(news([hidden])), news([hidden]))
        self.assertEqual(view.filter(news(gone=[2, 3])), news(gone=[2, 3]))
        self.assertFalse(view.active)

    def test_active_limit_fails_open(self):
        view = GroundDisplayFilter(clock=lambda: 0, max_tracked=1, filter_carried=True)
        view.observe_client({'type': 'take_ground_item', 'realm': REALM, 'id': 2})
        view.observe_client({'type': 'take_ground_item', 'realm': REALM, 'id': 3})
        msg = news([item(2, [0, 0, 0]), item(3, [0, 0, 0])])
        self.assertTrue(view.disabled)
        self.assertIs(view.filter(msg), msg)

    def test_snapshot_cursor_and_other_fields_are_preserved(self):
        msg = {'type': 'ground_items', 'realm': REALM,
               'items': [item(1, [0, 0, 0]), item(2, [1, 0, 0])], 'next': 99, 'extra': 'keep'}
        self.assertEqual(self.view.filter(msg), dict(msg, items=[item(1, [0, 0, 0])]))
        second = dict(msg, items=[item(2, [1, 0, 0])], next=None)
        self.assertEqual(self.view.filter(second), dict(second, items=[]))
        # Nonstandard ground-news fields are not discarded even if all items are hidden.
        update = dict(news([item(2, [1, 0, 0])]), extra='keep')
        self.assertEqual(self.view.filter(update), dict(update, items=[]))

    def test_other_messages_and_malformed_frames_pass_without_mutation(self):
        ack = {'type': 'ground_dropped', 'realm': REALM, 'id': 1, 'seq': 4}
        taken = {'type': 'ground_taken', 'realm': REALM, 'request': 4, 'id': 1, 'stack': None, 'seq': 0}
        for msg in (ack, taken, news([item(True, [0, 0, 0])]), news([item(3, [0, float('nan'), 0])]),
                    news(gone=[True]), {'type': 'ground_news', 'realm': None, 'items': [], 'gone': []}):
            self.assertIs(self.view.filter(msg), msg)
        self.assertEqual(self.view.visible, {})
        self.assertEqual(self.view.hidden, set())

    def test_capacity_fails_open_without_synthetic_removals(self):
        view = GroundDisplayFilter(clock=lambda: 0, max_tracked=1)
        view.filter(news([item(1, [0, 0, 0])]))
        msg = news([item(2, [0, 0, 0])])
        self.assertIs(view.filter(msg), msg)
        self.assertTrue(view.disabled)
        self.assertEqual(view.visible, {})
        self.assertEqual(view.hidden, set())
        self.assertIs(view.filter(msg), msg)


class FakeSocket:
    def __init__(self, data=b''):
        self.data = data
        self.sent = b''

    def recv(self, size):
        data, self.data = self.data[:size], self.data[size:]
        return data

    def sendall(self, data):
        self.sent += data

    def shutdown(self, how):
        pass


class ProxyWireTests(unittest.TestCase):
    def test_filtered_server_frames_and_client_requests_remain_independent(self):
        from _re import proxy
        first = news([item(1, [0, 0, 0])])
        burst = news([item(2, [0, 0, 0])])
        ack = {'type': 'ground_dropped', 'realm': REALM, 'id': 2, 'seq': 7}
        gone = news(gone=[1, 2])
        source = FakeSocket(b''.join(map(encode, (first, burst, ack, gone))))
        dest = FakeSocket()
        view = GroundDisplayFilter(clock=lambda: 0)
        with patch.object(proxy, 'TRANSPARENT', False), patch.object(proxy, 'log'), patch.object(proxy, 'record') as record:
            proxy.pump(source, dest, 'S>C', view)
        self.assertEqual(decode(dest.sent), [first, ack, gone])
        self.assertEqual(record.call_count, 4)  # original private capture is unchanged
        take = {'type': 'take_ground_item', 'realm': REALM, 'id': 1, 'request': 1, 'n': 1, 'lost': False}
        drop = {'type': 'drop_ground_item', 'realm': REALM, 'item': item(3, [0, 0, 0])}
        source, dest = FakeSocket(encode(take) + encode(drop)), FakeSocket()
        with patch.object(proxy, 'TRANSPARENT', False), patch.object(proxy, 'log'), patch.object(proxy, 'record'):
            proxy.pump(source, dest, 'C>S', view)
        self.assertEqual(decode(dest.sent), [take, drop])


if __name__ == '__main__':
    unittest.main()

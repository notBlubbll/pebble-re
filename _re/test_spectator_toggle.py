"""Offline tests only; do not connect to a game server."""
import json
import struct
import unittest
from unittest.mock import patch

from _re import proxy
from mods.mitm.commands.v import SpectatorToggle, private_endpoint, TRIGGER_NONCE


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


class SpectatorToggleTests(unittest.TestCase):
    def test_private_endpoint_rejects_public_and_ambiguous_addresses(self):
        self.assertEqual(private_endpoint('127.0.0.1:12345'), ('127.0.0.1', 12345))
        for endpoint in ('', 'localhost:12345', 'pebbleworlds.com:28443',
                         '8.8.8.8:1', '127.0.0.1:0', '127.0.0.1:65536',
                         '127.0.0.1:-1', '127.0.0.1:+1'):
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                private_endpoint(endpoint)

    def test_fresh_toggle_starts_in_survival_and_toggle_keeps_local_creative(self):
        toggle = SpectatorToggle()
        self.assertEqual(toggle.get_local_mode(), "survival")
        toggle.observe("survival")
        self.assertEqual(toggle.toggle(), "spectator")
        self.assertEqual(toggle.get_local_mode(), "creative")
        self.assertEqual(toggle.toggle(), "survival")
        self.assertEqual(toggle.get_local_mode(), "creative")

    def test_requires_observed_or_explicit_return_mode(self):
        for mode in ("", "spectator"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                SpectatorToggle(mode)
        toggle = SpectatorToggle()
        self.assertIsNone(toggle.toggle())
        self.assertFalse(toggle.requested)
        toggle.observe('survival')
        self.assertEqual(toggle.toggle(), 'spectator')
        self.assertEqual(toggle.toggle(), 'survival')

    def test_two_triggers_send_real_mode_requests_keep_local_creative(self):
        toggle = SpectatorToggle('survival')
        marker = {'type': 'ping', 'nonce': TRIGGER_NONCE}
        source, dest = FakeSocket(encode(marker) * 2), FakeSocket()
        with patch.object(proxy, 'TRANSPARENT', False), patch.object(proxy, 'log') as log, \
             patch.object(proxy, 'record'):
            proxy.pump(source, dest, 'C>S', spectator=toggle)
        self.assertEqual(decode(dest.sent), [{'type': 'set_game_mode', 'mode': 'spectator'},
                                             {'type': 'set_game_mode', 'mode': 'survival'}])
        local = decode(source.sent)
        self.assertEqual([local[0], local[2]], [{'type': 'game_mode', 'mode': 'creative'}] * 2)
        self.assertEqual([local[1]['type'], local[3]['type']],
                         ['styled_chat', 'styled_chat'])
        self.assertTrue(all('unverified' in local[i]['text'] for i in (1, 3)))
        self.assertFalse(toggle.requested)
        self.assertIsNone(toggle.last_server_mode)
        self.assertTrue(any('visibility not verified' in call.args[0] for call in log.call_args_list))

    def test_generic_chat_trigger_is_consumed_not_broadcast(self):
        toggle = SpectatorToggle('creative')
        source, dest = FakeSocket(encode({'type': 'channel_chat', 'text': '/v', 'global': True})), FakeSocket()
        with patch.object(proxy, 'TRANSPARENT', False), patch.object(proxy, 'log'), patch.object(proxy, 'record'):
            proxy.pump(source, dest, 'C>S', spectator=toggle)
        self.assertEqual(decode(dest.sent), [{'type': 'set_game_mode', 'mode': 'spectator'}])
        self.assertTrue(toggle.requested)

    def test_server_reply_is_observed_but_error_is_forwarded_and_no_visibility_claimed(self):
        toggle = SpectatorToggle('survival')
        toggle.toggle()
        response = {'type': 'game_mode', 'mode': 'spectator'}
        error = {'type': 'error', 'message': 'Not allowed'}
        source, dest = FakeSocket(encode(response) + encode(error)), FakeSocket()
        with patch.object(proxy, 'TRANSPARENT', False), patch.object(proxy, 'log'), patch.object(proxy, 'record'):
            proxy.pump(source, dest, 'S>C', spectator=toggle)
        self.assertEqual(toggle.last_server_mode, 'spectator')
        self.assertEqual(decode(dest.sent), [{'type': 'game_mode', 'mode': 'creative'}, error])

    def test_no_state_leaks_between_connections(self):
        first, second = SpectatorToggle('survival'), SpectatorToggle('creative')
        self.assertEqual(first.toggle(), 'spectator')
        first.set_local_mode('survival')
        self.assertEqual(second.toggle(), 'spectator')
        self.assertEqual(second.get_local_mode(), 'creative')
        self.assertEqual(first.toggle(), 'survival')
        self.assertEqual(second.toggle(), 'creative')

    def test_transparent_proxy_forwards_marker_without_toggle(self):
        toggle = SpectatorToggle('survival')
        marker = {'type': 'ping', 'nonce': TRIGGER_NONCE}
        source, dest = FakeSocket(encode(marker)), FakeSocket()
        with patch.object(proxy, 'TRANSPARENT', True), patch.object(proxy, 'log'), patch.object(proxy, 'record'):
            proxy.pump(source, dest, 'C>S', spectator=toggle)
        self.assertEqual(decode(dest.sent), [marker])
        self.assertFalse(toggle.requested)

    def test_ordinary_spectator_mode_does_not_trigger_v(self):
        toggle = SpectatorToggle('creative')
        marker = {'type': 'set_game_mode', 'mode': 'spectator'}
        source, dest = FakeSocket(encode(marker)), FakeSocket()
        with patch.object(proxy, 'TRANSPARENT', False), patch.object(proxy, 'log'), patch.object(proxy, 'record'):
            proxy.pump(source, dest, 'C>S', spectator=toggle)
        self.assertFalse(toggle.requested)
        self.assertEqual(decode(dest.sent), [])  # existing local-only mode override
        self.assertEqual(decode(source.sent), [{'type': 'game_mode', 'mode': 'spectator'}])


if __name__ == '__main__':
    unittest.main()

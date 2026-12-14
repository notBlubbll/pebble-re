"""Optional client-view filter for ground-item announcements.

This is not a server rate limiter or an item deletion mechanism. It does not
alter client-to-server requests, acknowledgements, or server removal notices.
"""
import json
import math
import time


class GroundDisplayFilter:
    """Limit newly displayed items, keeping duplicates at identical positions hidden.

    State is per proxy connection. Once an item is hidden, it remains hidden
    until the server announces its removal; no fabricated removals are sent.
    """

    def __init__(self, interval=5.0, clock=time.monotonic, max_tracked=100000):
        self.interval = interval
        self.clock = clock
        self.max_tracked = max_tracked
        self.visible = {}
        self.positions = {}
        self.hidden = set()
        self.last_shown = None
        self.suppressed = 0
        self.disabled = False

    @staticmethod
    def _realm(value):
        if not isinstance(value, dict):
            return None
        try:
            text = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
        except (TypeError, ValueError, RecursionError):
            return None
        return text if len(text) <= 2048 else None

    @staticmethod
    def _id(value):
        return type(value) is int and 0 <= value < (1 << 64)

    @staticmethod
    def _position(item):
        position = item.get('p')
        if not isinstance(position, list) or len(position) != 3:
            return None
        try:
            if any(type(value) not in (int, float) or not math.isfinite(value)
                   for value in position):
                return None
        except OverflowError:
            return None
        return tuple(position)

    def _remove_visible(self, key):
        position = self.visible.pop(key, None)
        if position is not None:
            location = (key[0], position)
            occupants = self.positions[location]
            occupants.remove(key)
            if not occupants:
                del self.positions[location]

    def _set_visible(self, key, position):
        self._remove_visible(key)
        self.visible[key] = position
        self.positions.setdefault((key[0], position), set()).add(key)

    def filter(self, message):
        """Return a view-only message or None for a fully suppressed update.

        Unknown or malformed frames pass through untouched. Cursors and server
        removal notices are never changed. Unexpectedly large tracking state
        disables filtering for the connection rather than discarding state.
        """
        if self.disabled or not isinstance(message, dict):
            return message
        typ = message.get('type')
        if typ not in ('ground_items', 'ground_news'):
            return message
        realm = self._realm(message.get('realm'))
        items = message.get('items')
        gone = message.get('gone') if typ == 'ground_news' else []
        if realm is None or not isinstance(items, list) or not isinstance(gone, list):
            return message
        # Validate the complete frame before mutating state or hiding anything.
        if any(not self._id(ident) for ident in gone):
            return message
        prepared = []
        for item in items:
            if not isinstance(item, dict) or not self._id(item.get('id')):
                return message
            position = self._position(item)
            if position is None:
                return message
            prepared.append((item, (realm, item['id']), position))
        if len(self.visible) + len(self.hidden) + len(prepared) > self.max_tracked:
            self.disabled = True
            self.visible.clear()
            self.positions.clear()
            self.hidden.clear()
            return message
        for ident in gone:
            key = (realm, ident)
            self.hidden.discard(key)
            self._remove_visible(key)
        shown = []
        for item, key, position in prepared:
            if key in self.hidden:
                self.suppressed += 1
                continue
            if key in self.visible:
                self._set_visible(key, position)
                shown.append(item)
                continue
            now = self.clock()
            duplicate = bool(self.positions.get((realm, position)))
            if duplicate or (self.last_shown is not None and now - self.last_shown < self.interval):
                self.hidden.add(key)
                self.suppressed += 1
                continue
            self._set_visible(key, position)
            self.last_shown = now
            shown.append(item)
        if len(shown) == len(items):
            return message
        if typ == 'ground_news' and not shown and not gone and set(message) == {'type', 'realm', 'items', 'gone'}:
            return None
        return dict(message, items=shown)

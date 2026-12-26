"""Experimental durable ground-item storage, independent of live player saves.

This does not make the client-owned inventory and server-owned ground state one
atomic transaction. Use only with disposable profiles until the wire recovery
semantics are established.
"""
from contextlib import contextmanager
import json
import math
import sqlite3
import threading


PAGE_SIZE = 64
MAX_ITEM_BYTES = 8192
PAGE_ITEM_BUDGET = 14000
MAX_ITEMS_PER_REALM = 100000
U64_LIMIT = 1 << 64


def u64(value):
    if type(value) is not int or not 0 <= value < U64_LIMIT:
        raise ValueError("expected unsigned 64-bit integer")
    return value.to_bytes(8, "big")


def vector(value):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError("expected a three-component vector")
    try:
        if not all(type(x) in (int, float) and math.isfinite(x) for x in value):
            raise ValueError("invalid vector component")
    except OverflowError as exc:
        raise ValueError("invalid vector component") from exc


def item_json(item):
    """Validate known fields but preserve all stack/carried metadata verbatim."""
    if not isinstance(item, dict) or set(item) - {"id", "stack", "p", "v", "delay", "held", "max", "carried"}:
        raise ValueError("invalid ground item")
    u64(item.get("id"))
    stack = item.get("stack")
    if (not isinstance(stack, dict) or type(stack.get("id")) is not int
            or not 0 <= stack["id"] <= 65535 or type(stack.get("n")) is not int
            or not 0 < stack["n"] <= 65535):
        raise ValueError("invalid ground stack")
    vector(item.get("p"))
    if "v" in item:
        vector(item["v"])
    if "held" in item and type(item["held"]) is not bool:
        raise ValueError("invalid held flag")
    if "max" in item and (type(item["max"]) is not int or not 0 < item["max"] <= 65535):
        raise ValueError("invalid maximum stack size")
    if "delay" in item:
        delay = item["delay"]
        try:
            valid_delay = type(delay) in (int, float) and math.isfinite(delay) and delay >= 0
        except OverflowError:
            valid_delay = False
        if not valid_delay:
            raise ValueError("invalid ground item delay")
    if "carried" in item and not isinstance(item["carried"], dict):
        raise ValueError("invalid carried object")
    try:
        raw = json.dumps(item, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError("invalid ground item metadata") from exc
    if len(raw.encode("ascii")) > MAX_ITEM_BYTES:
        raise ValueError("ground item too large")
    return raw


class GroundStore:
    """SQLite store with full-sync commits and unsigned-ID ordered pagination."""

    def __init__(self, path):
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path, timeout=10, isolation_level=None, check_same_thread=False)
        try:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            version = self._db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise ValueError("unsupported ground database version")
            self._db.executescript("""
                CREATE TABLE IF NOT EXISTS realms (
                    realm TEXT PRIMARY KEY, seq INTEGER NOT NULL, active INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS items (
                    realm TEXT NOT NULL, id BLOB NOT NULL, body TEXT NOT NULL,
                    PRIMARY KEY (realm, id));
                CREATE TABLE IF NOT EXISTS drops (
                    realm TEXT NOT NULL, id BLOB NOT NULL, actor TEXT NOT NULL,
                    body TEXT NOT NULL, seq INTEGER NOT NULL,
                    PRIMARY KEY (realm, id));
                CREATE TABLE IF NOT EXISTS takes (
                    realm TEXT NOT NULL, seq INTEGER NOT NULL, id BLOB NOT NULL,
                    actor TEXT NOT NULL, request BLOB NOT NULL, item TEXT NOT NULL,
                    PRIMARY KEY (realm, seq));
                PRAGMA user_version=1;
            """)
        except Exception:
            self._db.close()
            raise

    def close(self):
        with self._lock:
            self._db.close()

    @contextmanager
    def transaction(self):
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._db
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    @staticmethod
    def _sequence(db, realm, delta):
        db.execute("INSERT OR IGNORE INTO realms(realm, seq, active) VALUES (?, 0, 0)", (realm,))
        db.execute("UPDATE realms SET seq=seq+1, active=active+? WHERE realm=?", (delta, realm))
        return db.execute("SELECT seq FROM realms WHERE realm=?", (realm,)).fetchone()[0]

    def drop(self, realm, actor, item):
        """Commit an item before returning its acknowledgement sequence.

        An exact retransmission by the same actor returns its original sequence
        and cannot create another item, even after the original was picked up.
        """
        body = item_json(item)
        ident = u64(item["id"])
        with self.transaction() as db:
            old = db.execute("SELECT actor, body, seq FROM drops WHERE realm=? AND id=?", (realm, ident)).fetchone()
            if old:
                if old[:2] != (actor, body):
                    raise ValueError("ground item ID already used")
                return old[2], False
            row = db.execute("SELECT active FROM realms WHERE realm=?", (realm,)).fetchone()
            if row and row[0] >= MAX_ITEMS_PER_REALM:
                raise ValueError("ground realm is full")
            seq = self._sequence(db, realm, 1)
            db.execute("INSERT INTO items VALUES (?, ?, ?)", (realm, ident, body))
            db.execute("INSERT INTO drops VALUES (?, ?, ?, ?, ?)", (realm, ident, actor, body, seq))
            return seq, True

    def page(self, realm, after=None):
        cursor = u64(after) if after is not None else None
        with self._lock:
            if cursor is None:
                rows = self._db.execute("SELECT id, body FROM items WHERE realm=? ORDER BY id LIMIT ?",
                                        (realm, PAGE_SIZE + 1)).fetchall()
            else:
                rows = self._db.execute("SELECT id, body FROM items WHERE realm=? AND id>? ORDER BY id LIMIT ?",
                                        (realm, cursor, PAGE_SIZE + 1)).fetchall()
        page = []
        size = 0
        for row in rows[:PAGE_SIZE]:
            row_size = len(row[1].encode("ascii")) + 1
            if size + row_size > PAGE_ITEM_BUDGET:
                break
            page.append(row)
            size += row_size
        # item_json limits individual entries to less than PAGE_ITEM_BUDGET.
        if rows and not page:
            raise ValueError("ground item cannot fit in a page")
        next_cursor = int.from_bytes(page[-1][0], "big") if len(rows) > len(page) else None
        return [json.loads(row[1]) for row in page], next_cursor

    def take(self, realm, actor, request, ident, count):
        """Remove and journal one full stack atomically; return (item, seq) or None."""
        key, request_key = u64(ident), u64(request)
        if type(count) is not int or not 0 < count <= 65535:
            raise ValueError("invalid pickup count")
        with self.transaction() as db:
            row = db.execute("SELECT body FROM items WHERE realm=? AND id=?", (realm, key)).fetchone()
            if not row:
                return None
            item = json.loads(row[0])
            # Partial-pickup and carried-object splitting rules are not yet known.
            if item["stack"]["n"] != count:
                return None
            seq = self._sequence(db, realm, -1)
            db.execute("DELETE FROM items WHERE realm=? AND id=?", (realm, key))
            db.execute("INSERT INTO takes VALUES (?, ?, ?, ?, ?, ?)",
                       (realm, seq, key, actor, request_key, row[0]))
            return item, seq

    def settle(self, realm, ident, position):
        vector(position)
        key = u64(ident)
        with self.transaction() as db:
            row = db.execute("SELECT body FROM items WHERE realm=? AND id=?", (realm, key)).fetchone()
            if not row:
                return None
            item = json.loads(row[0])
            item["p"] = position
            item.pop("v", None)
            db.execute("UPDATE items SET body=? WHERE realm=? AND id=?", (item_json(item), realm, key))
            return item

    def release(self, realm, ids):
        if not isinstance(ids, list) or len(ids) > 256:
            raise ValueError("invalid release list")
        keys = list(dict.fromkeys(u64(ident) for ident in ids))
        updated = []
        with self.transaction() as db:
            for key in keys:
                row = db.execute("SELECT body FROM items WHERE realm=? AND id=?", (realm, key)).fetchone()
                if not row:
                    continue
                item = json.loads(row[0])
                if "held" in item:
                    item.pop("held")
                    db.execute("UPDATE items SET body=? WHERE realm=? AND id=?", (item_json(item), realm, key))
                    updated.append(item)
        return updated

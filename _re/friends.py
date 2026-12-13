"""Persistent local friendship state; independent of client packet formats."""
from contextlib import contextmanager
import re
import sqlite3


ID = re.compile(r"[0-9a-f]{32}\Z")
NAME = re.compile(r"[A-Za-z0-9_]{3,24}\Z")


class FriendStore:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS players (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE UNIQUE);
                CREATE TABLE IF NOT EXISTS invitations (
                    requester TEXT NOT NULL REFERENCES players(id),
                    target TEXT NOT NULL REFERENCES players(id),
                    PRIMARY KEY (requester, target), CHECK (requester != target));
                CREATE TABLE IF NOT EXISTS friendships (
                    low TEXT NOT NULL REFERENCES players(id),
                    high TEXT NOT NULL REFERENCES players(id),
                    PRIMARY KEY (low, high), CHECK (low < high));
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db
        finally:
            db.close()

    def register(self, ident, name):
        if not isinstance(ident, str) or not ID.fullmatch(ident) or not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError("invalid player")
        with self.connect() as db:
            db.execute("INSERT INTO players(id, name) VALUES (?, ?) "
                       "ON CONFLICT(id) DO UPDATE SET name=excluded.name", (ident, name))

    def find_name(self, name):
        if not isinstance(name, str) or not NAME.fullmatch(name):
            return None
        with self.connect() as db:
            return db.execute("SELECT id, name FROM players WHERE name=? COLLATE NOCASE", (name,)).fetchone()

    def find_id(self, ident):
        if not isinstance(ident, str) or not ID.fullmatch(ident):
            return None
        with self.connect() as db:
            return db.execute("SELECT id, name FROM players WHERE id=?", (ident,)).fetchone()

    @staticmethod
    def pair(a, b):
        if not isinstance(a, str) or not isinstance(b, str) or not ID.fullmatch(a) or not ID.fullmatch(b) or a == b:
            raise ValueError("invalid friendship")
        return tuple(sorted((a, b)))

    def invite(self, requester, target):
        pair = self.pair(requester, target)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM friendships WHERE low=? AND high=?", pair).fetchone():
                raise ValueError("already friends")
            if db.execute("SELECT 1 FROM invitations WHERE requester=? AND target=?", (target, requester)).fetchone():
                raise ValueError("incoming invitation already exists")
            db.execute("INSERT INTO invitations(requester, target) VALUES (?, ?)", (requester, target))

    def accept(self, requester, target):
        pair = self.pair(requester, target)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            deleted = db.execute("DELETE FROM invitations WHERE requester=? AND target=?", (requester, target)).rowcount
            if not deleted:
                raise ValueError("invitation not found")
            db.execute("INSERT INTO friendships(low, high) VALUES (?, ?)", pair)
            db.execute("DELETE FROM invitations WHERE requester=? AND target=?", (target, requester))

    def remove(self, a, b):
        pair = self.pair(a, b)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            removed = db.execute("DELETE FROM friendships WHERE low=? AND high=?", pair).rowcount
            removed += db.execute("DELETE FROM invitations WHERE (requester=? AND target=?) OR (requester=? AND target=?)", (a, b, b, a)).rowcount
            return bool(removed)

    def friends(self, ident):
        if not isinstance(ident, str) or not ID.fullmatch(ident):
            raise ValueError("invalid player")
        with self.connect() as db:
            return db.execute("SELECT p.id, p.name FROM friendships f JOIN players p "
                              "ON p.id = CASE WHEN f.low=? THEN f.high ELSE f.low END "
                              "WHERE f.low=? OR f.high=? ORDER BY p.name COLLATE NOCASE", (ident, ident, ident)).fetchall()

    def incoming(self, ident):
        if not isinstance(ident, str) or not ID.fullmatch(ident):
            raise ValueError("invalid player")
        with self.connect() as db:
            return db.execute("SELECT p.id, p.name FROM invitations i JOIN players p ON p.id=i.requester "
                              "WHERE i.target=? ORDER BY p.name COLLATE NOCASE", (ident,)).fetchall()

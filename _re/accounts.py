"""Private local accounts shared by the loopback login and game servers.

This is a single-machine service, not a substitute for a public auth provider.
The first successful login for a name creates that local account.
"""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time

NAME = re.compile(r"[A-Za-z0-9_]{3,24}\Z")
TICKET_LIFETIME = 120


def connect(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS accounts (
            name_key TEXT PRIMARY KEY, name TEXT NOT NULL,
            salt BLOB NOT NULL, password_hash BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS tickets (
            digest BLOB PRIMARY KEY, name_key TEXT NOT NULL, expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS reconnects (
            digest BLOB PRIMARY KEY, name_key TEXT NOT NULL);
    """)
    return db


def digest(token):
    return hashlib.sha256(token.encode("ascii")).digest()


def password_hash(password, salt):
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)


def login(path, name, password):
    if (not isinstance(name, str) or not NAME.fullmatch(name)
            or not isinstance(password, str) or not password or len(password.encode("utf-8")) > 1024):
        raise ValueError("invalid credentials")
    key = name.casefold()
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT name, salt, password_hash FROM accounts WHERE name_key=?", (key,)).fetchone()
        if row is None:
            salt = secrets.token_bytes(16)
            pw_hash = password_hash(password, salt)
            db.execute("INSERT INTO accounts VALUES (?, ?, ?, ?)", (key, name, salt, pw_hash))
            canonical = name
        else:
            canonical, salt, expected = row
            if not hmac.compare_digest(password_hash(password, salt), expected):
                raise ValueError("invalid credentials")
        token = "pb_" + secrets.token_hex(32)
        db.execute("DELETE FROM tickets WHERE expires <= ?", (int(time.time()),))
        db.execute("INSERT INTO tickets VALUES (?, ?, ?)", (digest(token), key, int(time.time()) + TICKET_LIFETIME))
        db.execute("COMMIT")
        return canonical, token
    except Exception:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    finally:
        db.close()


def exchange(path, name, invite, reconnect):
    """Validate a single-use login ticket or reconnect token and rotate it."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError("invalid credentials")
    if isinstance(invite, str) and re.fullmatch(r"pb_[0-9a-f]{64}", invite):
        table, token = "tickets", invite
    elif isinstance(reconnect, str) and re.fullmatch(r"[0-9a-f]{64}", reconnect):
        table, token = "reconnects", reconnect
    else:
        raise ValueError("invalid credentials")
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        key = name.casefold()
        if table == "tickets":
            row = db.execute("SELECT name_key FROM tickets WHERE digest=? AND expires > ?",
                             (digest(token), int(time.time()))).fetchone()
        else:
            row = db.execute("SELECT name_key FROM reconnects WHERE digest=?", (digest(token),)).fetchone()
        account = db.execute("SELECT name FROM accounts WHERE name_key=?", (key,)).fetchone()
        if not row or row[0] != key or not account:
            raise ValueError("invalid credentials")
        db.execute("DELETE FROM " + table + " WHERE digest=?", (digest(token),))
        # Keep one current reconnect token per account; a new login invalidates old ones.
        db.execute("DELETE FROM reconnects WHERE name_key=?", (key,))
        new_token = secrets.token_hex(32)
        db.execute("INSERT INTO reconnects VALUES (?, ?)", (digest(new_token), key))
        db.execute("COMMIT")
        return account[0], new_token
    except Exception:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    finally:
        db.close()

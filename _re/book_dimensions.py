"""Book-dimension identity rules shared by the local server and its tests.

A book dimension is addressed as ``book-<16 hex>``: the 16 hex digits ARE the
u64 seed, and the 2103 client only treats an id as a book dimension while
``(seed >> 40) == 0xb3e62f``. An id without that tag - or a destination whose
seed/terrain does not agree with it - makes the client drop the connection:
2026-12-23 the dev server sent ``book-00000000000000aa`` (seed 170, terrain 39)
and both the user's real 2103 client and a test client closed within 100 ms.
"""

SEED_TAG = 0xb3e62f

# Highest world/terrain version any client build in this line knows: 39 is what
# a 2001+ client writes, 33 the 1602 default, 8/9 (older captures also 2/4/5/6)
# are the versions old saves migrate through
# (docs/builds/2001/world-dimensions.md section 2.1).
MAX_KNOWN_TERRAIN = 39


def seed_of(key):
    """The u64 seed of a book-<16 hex> key, or None."""
    if not (isinstance(key, str) and key.startswith("book-") and len(key) == 21):
        return None
    try:
        return int(key[5:], 16)
    except ValueError:
        return None


def is_tagged(seed):
    return type(seed) is int and seed >= 0 and (seed >> 40) == SEED_TAG


def is_valid_key(key):
    """A key the client accepts as a book dimension: book-<hex> with the tag."""
    seed = seed_of(key)
    return seed is not None and is_tagged(seed)


def is_known_terrain(terrain):
    return type(terrain) is int and 0 < terrain <= MAX_KNOWN_TERRAIN


def key_for_seed(seed):
    return f"book-{seed:016x}"


def entry_defect(key, record, destination):
    """None when a registry entry may be sent to a client, else why it may not.

    An entry is eligible only when the key is a tagged book key, the stored
    seed is the key's seed, and the destination is a known terrain version:
    the client regenerates the destination from exactly these numbers.
    """
    seed = seed_of(key)
    if seed is None:
        return "key is not book-<16 hex>"
    if not is_tagged(seed):
        return f"seed {seed:016x} is not tagged b3e62f"
    if not isinstance(record, dict):
        return "no registry record"
    if record.get("seed") != seed:
        return f"registry seed {record.get('seed')!r} != key seed {seed:016x}"
    if not isinstance(destination, dict):
        return "no destination"
    if destination.get("seed") != seed:
        return f"destination seed {destination.get('seed')!r} != key seed {seed:016x}"
    if not is_known_terrain(destination.get("terrain")):
        return f"unknown terrain {destination.get('terrain')!r}"
    return None

"""Wire codec and protocol helpers for the minimal Pebble GUI client.

The framing, cell layout, progress gzip pages and packed look format are the
capture-verified 2026121207 shapes documented in this repository.  The
`motion` u64 is not reversed in the official binary; this client uses a small,
documented bitfield for its own pose/action state and relays it as an opaque
u64 (`.motion <value>` can override it for experiments).
"""
from __future__ import annotations

import base64
import gzip
import json
import math
import struct
from dataclasses import dataclass

PROTOCOL_VERSION = 4
BUILD = 2026121207
MAX_PACKET_SIZE = 0x4000
MAX_PLAYERS = 256
DEFAULT_PORT = 28443
DEFAULT_SERVER = "tls://pebbleworlds.com:28443"
DEFAULT_WORLD_SIZE = 384
DEFAULT_MAX_Y = 128

LOOK_FIELDS = (
    ("eye_shape", 0, 2),
    ("ear_size", 2, 2),
    ("nose_size", 4, 2),
    ("eye_color", 6, 3),
    ("hair_color", 9, 3),
    ("skin_color", 12, 3),
    ("hair_type", 15, 3),
    ("shirt_color", 18, 3),
    ("boot_color", 21, 3),
    ("brows", 24, 2),
    ("mouth", 26, 3),
    ("beard", 29, 3),
)


class ProtocolError(ValueError):
    """Malformed or oversized protocol frame."""


class CellsError(ValueError):
    """Unsupported `block_snapshot_cells` payload."""


class PacketDecoder:
    """Incremental 4-byte big-endian length-prefixed JSON decoder."""

    def __init__(self):
        self.buffer = bytearray()

    def feed(self, data: bytes) -> None:
        self.buffer.extend(data)

    def next_packet(self):
        if len(self.buffer) < 4:
            return None
        length = struct.unpack(">I", self.buffer[:4])[0]
        if length > MAX_PACKET_SIZE:
            raise ProtocolError(f"frame is too large: {length} > {MAX_PACKET_SIZE}")
        if len(self.buffer) < 4 + length:
            return None
        payload = bytes(self.buffer[4:4 + length])
        del self.buffer[:4 + length]
        if not payload:
            raise ProtocolError("empty frame")
        try:
            packet = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProtocolError(f"invalid protocol message: {exc}") from exc
        if not isinstance(packet, dict):
            raise ProtocolError("protocol message is not a JSON object")
        return packet


def encode_frame(packet: dict) -> bytes:
    if not isinstance(packet, dict):
        raise ProtocolError("packet must be a JSON object")
    payload = json.dumps(packet, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(payload) > MAX_PACKET_SIZE:
        raise ProtocolError(f"frame is too large: {len(payload)} > {MAX_PACKET_SIZE}")
    return struct.pack(">I", len(payload)) + payload


def parse_address(text: str):
    """Return `(tls, host, port)`; scheme-less addresses use plain TCP."""
    text = (text or "").strip()
    if not text:
        raise ValueError("empty server address")
    tls = False
    if "://" in text:
        scheme, text = text.split("://", 1)
        scheme = scheme.lower()
        if scheme in ("tls", "ssl", "pebble"):
            tls = True
        elif scheme in ("tcp", "plain", "local"):
            tls = False
        else:
            raise ValueError(f"unsupported address scheme: {scheme}")
    if text.startswith("["):
        end = text.find("]")
        if end < 0:
            raise ValueError("missing closing bracket in IPv6 address")
        host = text[1:end]
        rest = text[end + 1:]
        port = DEFAULT_PORT
        if rest.startswith(":"):
            port = int(rest[1:])
        elif rest:
            raise ValueError("bad IPv6 address suffix")
    elif ":" in text:
        host, port_text = text.rsplit(":", 1)
        port = int(port_text)
    else:
        host, port = text, DEFAULT_PORT
    if not host:
        raise ValueError("missing server host")
    if not 1 <= port <= 65535:
        raise ValueError("port out of range")
    return tls, host, port


@dataclass(frozen=True)
class RealmBounds:
    """Horizontal wrap size and vertical cap used by the wire coordinates."""

    size_x: int = DEFAULT_WORLD_SIZE
    size_z: int = DEFAULT_WORLD_SIZE
    max_y: int = DEFAULT_MAX_Y

    @classmethod
    def square(cls, size: int, max_y: int = DEFAULT_MAX_Y):
        size = max(2, int(size))
        return cls(size, size, max_y)

    def to_wire(self, position):
        x, y, z = position
        if not 0 <= y <= self.max_y:
            return None
        return [
            int(math.floor(x)) % self.size_x,
            int(y),
            int(math.floor(z)) % self.size_z,
        ]

    def from_wire(self, position):
        x, y, z = position
        return [unwrap_axis(int(x), self.size_x), int(y), unwrap_axis(int(z), self.size_z)]

    def pose_to_wire(self, position):
        x, y, z = position
        return [
            float(x) % self.size_x,
            min(max(float(y), 0.0), float(self.max_y)),
            float(z) % self.size_z,
        ]

    def wrap_pose(self, position):
        return self.pose_to_wire(position)


def unwrap_axis(value: int, size: int) -> int:
    return value - size if value >= size // 2 else value


@dataclass(frozen=True)
class Cell:
    x: int
    z: int
    y: int
    state: int
    # Extended Hall/dimension cells carry a 16-bit extension after `state`
    # (observed 0xffde / 0xffdf).  `None` means the ordinary 7-byte record.
    extra: int | None = None

    @property
    def position(self):
        return (self.x, self.y, self.z)


ORDINARY_CELL_SIZE = 7
EXTENDED_CELL_FLAG = 0x80
EXTENDED_CELL_EXTRA_SIZE = 2


def decode_cells_bytes(data: bytes):
    """Decode `block_snapshot_cells` bytes.

    Ordinary records are 7 bytes little-endian ``<HHBH`` (x, z, y, state).
    Hall/dimension snapshots also use *extended* records: when bit 7 of the
    y byte is set, clear it to get y and read a 2-byte little-endian extra
    value after the state.  The 1207 official Hall snapshot (5389 bytes, 755
    cells, 52 extended) only decodes cleanly with this rule; the cells are
    sorted by (x, y, z).
    """
    cells = []
    offset = 0
    length = len(data)
    while offset < length:
        if offset + ORDINARY_CELL_SIZE > length:
            raise CellsError(
                f"cells payload truncated at offset {offset}: "
                f"{length - offset} byte(s) left of {ORDINARY_CELL_SIZE}")
        x, z, y_raw, state = struct.unpack_from("<HHBH", data, offset)
        offset += ORDINARY_CELL_SIZE
        extra = None
        y = y_raw
        if y_raw & EXTENDED_CELL_FLAG:
            y = y_raw & ~EXTENDED_CELL_FLAG
            if offset + EXTENDED_CELL_EXTRA_SIZE > length:
                raise CellsError(
                    f"extended cell at offset {offset - ORDINARY_CELL_SIZE} "
                    "is missing its 2-byte extension")
            extra = struct.unpack_from("<H", data, offset)[0]
            offset += EXTENDED_CELL_EXTRA_SIZE
        cells.append(Cell(x, z, y, state, extra))
    return cells


def decode_cells_base64(payload: str):
    try:
        raw = base64.b64decode(payload, validate=True)
    except Exception as exc:
        raise CellsError(f"invalid base64 cells payload: {exc}") from exc
    return decode_cells_bytes(raw)


def encode_cells(cells) -> bytes:
    out = bytearray()
    for cell in cells:
        if isinstance(cell, Cell):
            x, y, z, state, extra = cell.x, cell.y, cell.z, cell.state, cell.extra
        elif len(cell) == 4:
            x, y, z, state = cell
            extra = None
        elif len(cell) == 5:
            x, y, z, state, extra = cell
        else:
            raise ValueError("cell must be Cell or (x, y, z, state[, extra])")
        x, y, z, state = int(x), int(y), int(z), int(state)
        if not (0 <= x <= 0xFFFF and 0 <= z <= 0xFFFF and 0 <= y <= 0x7F
                and 0 <= state <= 0xFFFF):
            raise ValueError("cell field out of range")
        if extra is None:
            out += struct.pack("<HHBH", x, z, y, state)
        else:
            extra = int(extra)
            if not 0 <= extra <= 0xFFFF:
                raise ValueError("cell extension out of range")
            out += struct.pack("<HHBH", x, z, y | EXTENDED_CELL_FLAG, state)
            out += struct.pack("<H", extra)
    return bytes(out)


def pack_cells_base64(cells) -> str:
    return base64.b64encode(encode_cells(cells)).decode("ascii")


def gzip_bytes(raw: bytes) -> bytes:
    # mtime=0 keeps output deterministic like the official client's stream.
    return gzip.compress(raw, compresslevel=9, mtime=0)


def encode_progress_pages(profile: dict, msg_type: str = "save_progress",
                          chunk_bytes: int = 7500):
    """Encode a profile object into base64 gzip pages (7.5 KB raw chunks)."""
    if not isinstance(profile, dict):
        raise ValueError("progress must be a JSON object")
    raw = json.dumps(profile, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    compressed = gzip_bytes(raw)
    chunks = [compressed[i:i + chunk_bytes] for i in range(0, len(compressed), chunk_bytes)]
    if not chunks:
        chunks = [b""]
    total = len(chunks)
    return [
        {
            "type": msg_type,
            "index": index,
            "total": total,
            "data": base64.b64encode(chunk).decode("ascii"),
        }
        for index, chunk in enumerate(chunks)
    ]


def decode_progress_pages(pages: dict, total: int):
    """Decode a complete `{index: base64}` batch; returns the JSON object."""
    if total == 0:
        return None
    if total < 0 or len(pages) < total:
        raise ValueError("incomplete progress batch")
    pieces = []
    for index in range(total):
        if index not in pages:
            raise ValueError(f"missing progress page {index}")
        try:
            pieces.append(base64.b64decode(pages[index], validate=True))
        except Exception as exc:
            raise ValueError(f"bad base64 on progress page {index}: {exc}") from exc
    blob = b"".join(pieces)
    try:
        raw = gzip.decompress(blob)
        profile = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"bad gzip/JSON progress stream: {exc}") from exc
    if not isinstance(profile, dict):
        raise ValueError("progress JSON is not an object")
    return profile


def pack_look(character: dict) -> int:
    value = 0
    for name, shift, width in LOOK_FIELDS:
        field = int(character.get(name, 0)) & ((1 << width) - 1)
        value |= field << shift
    return value & 0xFFFFFFFF


def unpack_look(value: int) -> dict:
    value = int(value) & 0xFFFFFFFF
    result = {}
    for name, shift, width in LOOK_FIELDS:
        result[name] = (value >> shift) & ((1 << width) - 1)
    return result


DEFAULT_CHARACTER = {
    "eye_shape": 2, "ear_size": 2, "nose_size": 2, "eye_color": 3,
    "hair_color": 4, "skin_color": 3, "hair_type": 4, "shirt_color": 2,
    "boot_color": 4, "brows": 0, "mouth": 4, "beard": 0,
}
DEFAULT_LOOK = pack_look(DEFAULT_CHARACTER)


MOTION_FLAG_ALIVE = 1 << 0
MOTION_FLAG_ON_GROUND = 1 << 1
MOTION_FLAG_SNEAKING = 1 << 2
MOTION_FLAG_SPRINTING = 1 << 3
MOTION_FLAG_JUMPING = 1 << 4
MOTION_FLAG_SWINGING = 1 << 5
MOTION_FLAG_BLOCKING = 1 << 6
MOTION_FLAG_USING = 1 << 7

MOTION2_FLYING = 1 << 0
MOTION2_SWIMMING = 1 << 1
MOTION2_SITTING = 1 << 2
MOTION2_CRAWLING = 1 << 3
MOTION2_CLIMBING = 1 << 4
MOTION2_GLIDING = 1 << 5
MOTION2_RIDING = 1 << 6

ACTION_CODES = {
    "idle": 0, "walk": 1, "sprint": 2, "jump": 3, "fly": 4, "swim": 5,
    "sit": 6, "sneak": 7, "crawl": 8, "climb": 9, "glide": 10,
    "ride": 11, "swing": 12, "block": 13, "use": 14,
}
ACTION_NAMES = {value: name for name, value in ACTION_CODES.items()}


def pack_motion(state: dict, tick: int, yaw: float = 0.0) -> int:
    """Pack local animation/action state into the opaque `motion` u64.

    Layout: bits 0-7 animation tick, 8-15 primary flags, 16-23 head yaw,
    24-31 action code, 32-39 secondary flags, 40-47 swing/use progress,
    48-63 frame counter.  The official client's exact layout is unknown; the
    server relays the value verbatim and `.motion` can override it.
    """
    flags = MOTION_FLAG_ALIVE
    if state.get("on_ground", True):
        flags |= MOTION_FLAG_ON_GROUND
    if state.get("sneak"):
        flags |= MOTION_FLAG_SNEAKING
    if state.get("sprint"):
        flags |= MOTION_FLAG_SPRINTING
    if state.get("jumping"):
        flags |= MOTION_FLAG_JUMPING
    if state.get("swinging"):
        flags |= MOTION_FLAG_SWINGING
    if state.get("block"):
        flags |= MOTION_FLAG_BLOCKING
    if state.get("use"):
        flags |= MOTION_FLAG_USING
    flags2 = 0
    if state.get("fly"):
        flags2 |= MOTION2_FLYING
    if state.get("swim"):
        flags2 |= MOTION2_SWIMMING
    if state.get("sit"):
        flags2 |= MOTION2_SITTING
    if state.get("crawl"):
        flags2 |= MOTION2_CRAWLING
    if state.get("climb"):
        flags2 |= MOTION2_CLIMBING
    if state.get("glide"):
        flags2 |= MOTION2_GLIDING
    if state.get("ride"):
        flags2 |= MOTION2_RIDING
    action = ACTION_CODES.get(state.get("action", "idle"), 0) & 0xFF
    head_yaw = int((yaw % (2 * math.pi)) / (2 * math.pi) * 256) & 0xFF
    progress = int(state.get("swing_progress", 0)) & 0xFF
    value = (
        (tick & 0xFF)
        | ((flags & 0xFF) << 8)
        | (head_yaw << 16)
        | (action << 24)
        | ((flags2 & 0xFF) << 32)
        | (progress << 40)
        | ((tick & 0xFFFF) << 48)
    )
    return value & 0xFFFFFFFFFFFFFFFF


def unpack_motion(value: int) -> dict:
    value = int(value) & 0xFFFFFFFFFFFFFFFF
    flags = (value >> 8) & 0xFF
    flags2 = (value >> 32) & 0xFF
    return {
        "tick": value & 0xFF,
        "frame": (value >> 48) & 0xFFFF,
        "flags": flags,
        "head_yaw": (value >> 16) & 0xFF,
        "action": ACTION_NAMES.get((value >> 24) & 0xFF, "unknown"),
        "flags2": flags2,
        "progress": (value >> 40) & 0xFF,
        "alive": bool(flags & MOTION_FLAG_ALIVE),
        "on_ground": bool(flags & MOTION_FLAG_ON_GROUND),
        "sneak": bool(flags & MOTION_FLAG_SNEAKING),
        "sprint": bool(flags & MOTION_FLAG_SPRINTING),
        "jumping": bool(flags & MOTION_FLAG_JUMPING),
        "swinging": bool(flags & MOTION_FLAG_SWINGING),
        "block": bool(flags & MOTION_FLAG_BLOCKING),
        "use": bool(flags & MOTION_FLAG_USING),
        "fly": bool(flags2 & MOTION2_FLYING),
        "swim": bool(flags2 & MOTION2_SWIMMING),
        "sit": bool(flags2 & MOTION2_SITTING),
        "crawl": bool(flags2 & MOTION2_CRAWLING),
        "climb": bool(flags2 & MOTION2_CLIMBING),
        "glide": bool(flags2 & MOTION2_GLIDING),
        "ride": bool(flags2 & MOTION2_RIDING),
    }


def realm_home(owner: str) -> dict:
    return {"kind": "home", "owner": owner}


def realm_hall() -> dict:
    return {"kind": "hall"}


def realm_dimension(key: str) -> dict:
    return {"kind": "dimension", "key": key}


def realm_label(realm) -> str:
    if not isinstance(realm, dict):
        return str(realm)
    kind = realm.get("kind") or "home"
    if kind == "hall":
        return "Hall"
    if kind == "home":
        return f"Home ({realm.get('owner', '?')[:8]})"
    if kind == "dimension":
        return f"Dimension {realm.get('key', '?')}"
    return f"{kind} {realm.get('owner') or realm.get('key') or ''}".strip()


def format_realm(realm) -> str:
    if not isinstance(realm, dict):
        return str(realm)
    return json.dumps(realm, separators=(",", ":"), ensure_ascii=False)

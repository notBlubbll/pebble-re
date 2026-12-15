"""Wire codec and protocol helpers for the minimal Pebble GUI client.

The framing, cell layout, progress gzip pages, packed look format and the
2026121207 `motion` u64 layout are the capture/static-analysis verified shapes
documented in this repository.  `pack_motion`/`unpack_motion` implement the
same 14-byte Motion struct and wire packing as the official binary
(encoder `0x1402f33f0`, serializer `0x141124500`, deserializer `0x141124620`).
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


# ---- 2026121207 pose motion u64 -------------------------------------------
# Official binary layout (see `_re` notes / captures):
#   bits  0..7   byte+4  world+0x61e8 action/swing counter (byte)
#   bits  8..15  byte+5  primary flags (see MOTION_FLAG_*)
#   bits 16..23  byte+6  head pitch in degrees, signed int8
#   bits 24..27  byte+7  held-item descriptor byte 0 low nibble
#   bits 28..31  byte+8  held-item descriptor byte 1 low nibble
#   bits 32..35  byte+9  held-item descriptor byte 2 low nibble
#   bits 36..39  byte+10 world+0x61e9 hurt/event counter low nibble
#   bit  40      byte+12 dead flag (e6e2==1 && ee12==0)
#   bit  41      byte+13 activity flag (e6e2==0 && ee12==0 && active)
#   bits 42..47  byte+11 secondary flags low 6 bits (see MOTION2_*)
#   bits 48..63  dword+0 low 16 bits: (world_time_ms % 65535) + 1
#
# There is no dedicated ride/sit/crawl bit in the 1207 motion u64: the real
# client keeps those states in other simulation state (for minecart riding it
# sends the cart's position/yaw and an ordinary motion while `ride_vehicle` /
# `vehicle_moved` carry the vehicle relationship).
MOTION_FLAG_SNEAKING = 1 << 0
MOTION_FLAG_SPRINTING = 1 << 1
MOTION_FLAG_MOVING = 1 << 2
MOTION_FLAG_BLOCKING = 1 << 3
MOTION_FLAG_USING_ITEM = 1 << 4
MOTION_FLAG_SWINGING = 1 << 5
MOTION_FLAG_HOLDING_ITEM_RIGHT = 1 << 6
MOTION_FLAG_HOLDING_ITEM_LEFT = 1 << 7

MOTION2_AIRBORNE = 1 << 0          # wire bit is !on_ground (world+0xe6dc == 0)
MOTION2_FLYING = 1 << 1            # pebble_flying (world+0xe6e1)
MOTION2_SWIMMING = 1 << 2          # world+0xe6e0 == 1 && world+0xeca8 >= 0.5
MOTION2_STAGE_SHIFT = 3            # world+0x61eb low 3 bits

MOTION_MAX_PITCH = 90
MOTION_MIN_PITCH = -90


def motion_time_code(elapsed_ms) -> int:
    """Encode elapsed milliseconds the way `0x1402f33f0` fills dword+0."""
    ms = max(0.0, float(elapsed_ms))
    return (int(ms) % 65535) + 1


def held_item_nibbles(state: dict):
    """Return the three low nibbles the official encoder puts in bytes 7..9.

    The official client derives these from the held stack via `0x140b4cbd0`;
    most items/empty hands yield (0, 0, 0).  Callers may pass `held_nibbles`
    or `held_descriptor` explicitly for special held-item visual states.
    """
    explicit = state.get("held_nibbles")
    if explicit is not None:
        try:
            a, b, c = explicit
        except (TypeError, ValueError):
            a = b = c = 0
        return (int(a) & 0xF, int(b) & 0xF, int(c) & 0xF)
    descriptor = state.get("held_descriptor")
    if descriptor is None:
        held = state.get("held", state.get("held_item"))
        if isinstance(held, dict):
            held = held.get("id")
        try:
            item_id = int(held or 0)
        except (TypeError, ValueError):
            item_id = 0
        descriptor = 0
        # Known nonzero descriptors from capture analysis (`sub_140b4cbd0`).
        # Their wire form is only the low nibble of each descriptor byte.
        if item_id == 310:
            descriptor = 0x0003060A  # base Wand visual; data overrides below
            held = state.get("held")
            if isinstance(held, dict) and held.get("data") == 2743:
                descriptor = 0x000C0A0A
        elif item_id == 569:
            descriptor = 0x00080406
    try:
        descriptor = int(descriptor) & 0xFFFFFF
    except (TypeError, ValueError):
        descriptor = 0
    return (descriptor & 0xF, (descriptor >> 8) & 0xF,
            (descriptor >> 16) & 0xF)


def pack_motion(state: dict, elapsed_ms=0.0, pitch=0.0) -> int:
    """Pack local animation state into the real 2026121207 `motion` u64.

    `elapsed_ms` is the client's world time in milliseconds (the official
    encoder stores `(ms % 65535) + 1` in the high 16 bits).  `pitch` is the
    camera pitch in radians; it is rounded and clamped to -90..90 degrees for
    the signed byte at bits 16..23.  A `pitch`/`head_pitch` key in `state`
    overrides the positional value.
    """
    if "head_pitch" in state:
        pitch_deg = int(round(float(state["head_pitch"])))
    else:
        pitch_rad = state.get("pitch", pitch)
        try:
            pitch_deg = int(round(math.degrees(float(pitch_rad))))
        except (TypeError, ValueError, OverflowError):
            pitch_deg = 0
    pitch_deg = max(MOTION_MIN_PITCH, min(MOTION_MAX_PITCH, pitch_deg))

    dead = bool(state.get("dead", state.get("is_dead", False)))
    held = state.get("held", state.get("held_item"))
    if isinstance(held, dict):
        held_id = held.get("id")
    else:
        held_id = held
    try:
        held_id = int(held_id or 0)
    except (TypeError, ValueError):
        held_id = 0

    flags = 0
    if state.get("sneak", state.get("sneaking", False)):
        flags |= MOTION_FLAG_SNEAKING
    sprinting = bool(state.get("sprint", state.get("sprinting", False)))
    if sprinting:
        flags |= MOTION_FLAG_SPRINTING
    elif state.get("moving", state.get("walking", False)):
        # Official encoder: bit1 = smoothed sprint bool > 0.5; bit2 =
        # smoothed speed > 0.5 only while bit1 is not set.
        flags |= MOTION_FLAG_MOVING
    if state.get("block", state.get("blocking", False)):
        flags |= MOTION_FLAG_BLOCKING
    if state.get("use", state.get("using_item", False)):
        flags |= MOTION_FLAG_USING_ITEM
    if state.get("swinging", state.get("swing", False)):
        flags |= MOTION_FLAG_SWINGING
    holding_right = state.get("holding_item_right")
    if holding_right is None:
        holding_right = bool(held_id) and not dead
    if holding_right:
        flags |= MOTION_FLAG_HOLDING_ITEM_RIGHT
    if state.get("holding_item_left", held_id == 298):
        flags |= MOTION_FLAG_HOLDING_ITEM_LEFT

    flags2 = 0
    if not state.get("on_ground", True):
        flags2 |= MOTION2_AIRBORNE
    if state.get("fly", state.get("flying", state.get("pebble_flying", False))):
        flags2 |= MOTION2_FLYING
    if state.get("swim", state.get("swimming", state.get("in_water", False))):
        flags2 |= MOTION2_SWIMMING
    stage = state.get("pose_stage", state.get("use_stage", 0))
    try:
        flags2 |= (int(stage) & 0x7) << MOTION2_STAGE_SHIFT
    except (TypeError, ValueError):
        pass
    flags2 |= int(state.get("extra_flags2", 0)) & 0x30

    counter = int(state.get("swing_counter", state.get("counter", 0))) & 0xFF
    hurt = int(state.get("hurt_counter", 0)) & 0xF
    dead_bit = 1 if dead else 0
    active_bit = 1 if state.get("active", state.get("limb_active", False)) else 0
    n0, n1, n2 = held_item_nibbles(state)

    value = (
        (motion_time_code(elapsed_ms) & 0xFFFF) << 48
        | (counter & 0xFF)
        | ((flags & 0xFF) << 8)
        | ((pitch_deg & 0xFF) << 16)
        | ((n0 & 0xF) << 24)
        | ((n1 & 0xF) << 28)
        | ((n2 & 0xF) << 32)
        | ((hurt & 0xF) << 36)
        | (dead_bit << 40)
        | (active_bit << 41)
        | ((flags2 & 0x3F) << 42)
    )
    return value & 0xFFFFFFFFFFFFFFFF


def unpack_motion(value: int) -> dict:
    """Decode a 2026121207 `motion` u64 into the Motion struct fields."""
    value = int(value) & 0xFFFFFFFFFFFFFFFF
    flags = (value >> 8) & 0xFF
    flags2 = (value >> 42) & 0x3F
    pitch_raw = (value >> 16) & 0xFF
    head_pitch = pitch_raw - 256 if pitch_raw >= 128 else pitch_raw
    n0 = (value >> 24) & 0xF
    n1 = (value >> 28) & 0xF
    n2 = (value >> 32) & 0xF
    return {
        "time_code": (value >> 48) & 0xFFFF,
        "counter": value & 0xFF,
        "flags": flags,
        "head_pitch": head_pitch,
        "pitch": math.radians(head_pitch),
        "held": (n0, n1, n2),
        "held_code": n0 | (n1 << 8) | (n2 << 16),
        "hurt_counter": (value >> 36) & 0xF,
        "dead": bool((value >> 40) & 1),
        "active": bool((value >> 41) & 1),
        "flags2": flags2,
        "sneak": bool(flags & MOTION_FLAG_SNEAKING),
        "sneaking": bool(flags & MOTION_FLAG_SNEAKING),
        "sprint": bool(flags & MOTION_FLAG_SPRINTING),
        "sprinting": bool(flags & MOTION_FLAG_SPRINTING),
        "moving": bool(flags & MOTION_FLAG_MOVING),
        "block": bool(flags & MOTION_FLAG_BLOCKING),
        "blocking": bool(flags & MOTION_FLAG_BLOCKING),
        "use": bool(flags & MOTION_FLAG_USING_ITEM),
        "using_item": bool(flags & MOTION_FLAG_USING_ITEM),
        "swinging": bool(flags & MOTION_FLAG_SWINGING),
        "holding_item_right": bool(flags & MOTION_FLAG_HOLDING_ITEM_RIGHT),
        "holding_item_left": bool(flags & MOTION_FLAG_HOLDING_ITEM_LEFT),
        "on_ground": not bool(flags2 & MOTION2_AIRBORNE),
        "airborne": bool(flags2 & MOTION2_AIRBORNE),
        "fly": bool(flags2 & MOTION2_FLYING),
        "flying": bool(flags2 & MOTION2_FLYING),
        "swim": bool(flags2 & MOTION2_SWIMMING),
        "swimming": bool(flags2 & MOTION2_SWIMMING),
        "in_water": bool(flags2 & MOTION2_SWIMMING),
        "pose_stage": (flags2 >> MOTION2_STAGE_SHIFT) & 0x7,
        "extra_flags2": flags2 & 0x30,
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

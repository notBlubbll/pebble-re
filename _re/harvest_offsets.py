"""Harvest Pebble client addresses, field offsets and tables for any build.

The 2026121602 client is the current reference build (2026121207 remains the
historical baseline).  Every active clientside mod and the documented RE
catalogues pin image-base virtual addresses (VAs) from that build, so a client
update invalidates them.  This script re-derives those anchors from a new
Pebble.exe using semantic patterns, string references, PE section metadata and
table structure.  It never patches the executable.

Usage:
    python _re/harvest_offsets.py --exe PATH
    python _re/harvest_offsets.py --exe PATH --json report.json
    python _re/harvest_offsets.py --exe PATH --verify-1602

Exit status is 0 when every anchor resolves uniquely (and, with --verify-1602,
matches the 2026121602 reference values; --verify-1207 is accepted as an
alias).  Anchors that resolve to a different value on a new build are reported
as CHANGED, not as errors.
"""
import argparse
import bisect
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

IMAGE_BASE = 0x140000000
BUILD_1602_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
BUILD_1207_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
ROOT = Path(__file__).resolve().parent.parent


class HarvestError(ValueError):
    """An anchor could not be resolved unambiguously."""


class Section:
    __slots__ = ("name", "va", "vsize", "raw_off", "raw_size", "characteristics")

    def __init__(self, name, va, vsize, raw_off, raw_size, characteristics):
        self.name = name
        self.va = va
        self.vsize = vsize
        self.raw_off = raw_off
        self.raw_size = raw_size
        self.characteristics = characteristics

    @property
    def cave_va(self):
        return IMAGE_BASE + self.va + self.vsize

    @property
    def cave_offset(self):
        return self.raw_off + self.vsize

    @property
    def cave_spare(self):
        return self.raw_size - self.vsize


class PebbleImage:
    """Minimal PE64 image reader plus pattern/string/table/xref helpers."""

    def __init__(self, data):
        self.data = bytes(data)
        if len(self.data) < 0x40 or self.data[:2] != b"MZ":
            raise HarvestError("not a PE executable (missing MZ)")
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe:pe + 4] != b"PE\0\0":
            raise HarvestError("not a PE executable (missing PE signature)")
        self.pe = pe
        machine, nsec = struct.unpack_from("<HH", self.data, pe + 4)
        opt_size = struct.unpack_from("<H", self.data, pe + 20)[0]
        opt = pe + 24
        magic = struct.unpack_from("<H", self.data, opt)[0]
        if magic != 0x20B:
            raise HarvestError("expected a PE32+ (64-bit) executable")
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, opt + 56)[0]
        self.sections = []
        so = opt + opt_size
        for index in range(nsec):
            off = so + index * 40
            name = self.data[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, va, raw_size, raw_off = struct.unpack_from("<IIII", self.data, off + 8)
            chars = struct.unpack_from("<I", self.data, off + 36)[0]
            self.sections.append(Section(name, va, vsize, raw_off, raw_size, chars))
        self._section_by_name = {s.name: s for s in self.sections}
        self._pattern_cache = {}
        self._xrefs = None
        self._tables = None
        self._functions = None
        self._parse_pdata()

    def _parse_pdata(self):
        self._functions = []
        pdata = self._section_by_name.get(".pdata")
        if not pdata:
            return
        raw = self.data[pdata.raw_off:pdata.raw_off + pdata.raw_size]
        for off in range(0, len(raw) - 11, 12):
            begin, end, _unwind = struct.unpack_from("<III", raw, off)
            if begin == 0 or end <= begin:
                continue
            va = self.image_base + begin
            eva = self.image_base + end
            self._functions.append((va, eva))
        self._functions.sort()

    def section(self, name):
        try:
            return self._section_by_name[name]
        except KeyError:
            raise HarvestError(f"missing PE section {name}") from None

    def va_to_offset(self, va, section=None):
        secs = [section] if section is not None else self.sections
        for sec in secs:
            rva = va - self.image_base
            if sec.va <= rva < sec.va + sec.raw_size:
                return sec.raw_off + rva - sec.va
        raise HarvestError(f"address {va:#x} is not file-backed")

    def offset_to_va(self, offset):
        for sec in self.sections:
            if sec.raw_off <= offset < sec.raw_off + sec.raw_size:
                return self.image_base + sec.va + offset - sec.raw_off
        raise HarvestError(f"file offset {offset:#x} is outside raw sections")

    def read_va(self, va, size):
        off = self.va_to_offset(va)
        return self.data[off:off + size]

    def u8(self, va):
        return self.read_va(va, 1)[0]

    def i8(self, va):
        return struct.unpack("<b", self.read_va(va, 1))[0]

    def u16(self, va):
        return struct.unpack("<H", self.read_va(va, 2))[0]

    def u32(self, va):
        return struct.unpack("<I", self.read_va(va, 4))[0]

    def i32(self, va):
        return struct.unpack("<i", self.read_va(va, 4))[0]

    def u64(self, va):
        return struct.unpack("<Q", self.read_va(va, 8))[0]

    def ascii_at(self, va, max_len=512):
        off = self.va_to_offset(va)
        end = self.data.find(b"\0", off, off + max_len)
        if end < 0:
            return None
        raw = self.data[off:end]
        if not raw or any(c < 32 or c > 126 for c in raw):
            return None
        return raw.decode("ascii")

    def find_ascii(self, text, section=".rdata"):
        sec = self.section(section)
        needle = text.encode("ascii")
        raw = self.data[sec.raw_off:sec.raw_off + sec.raw_size]
        out = []
        pos = 0
        while True:
            i = raw.find(needle, pos)
            if i < 0:
                break
            out.append(self.image_base + sec.va + i)
            pos = i + 1
        return out

    def find_bytes(self, needle, section=".rdata"):
        sec = self.section(section)
        raw = self.data[sec.raw_off:sec.raw_off + sec.raw_size]
        out = []
        pos = 0
        while True:
            i = raw.find(needle, pos)
            if i < 0:
                break
            out.append(self.image_base + sec.va + i)
            pos = i + 1
        return out

    def _compile_pattern(self, spec):
        if spec in self._pattern_cache:
            return self._pattern_cache[spec]
        rx = bytearray()
        for token in spec.split():
            if token in ("?", "??"):
                rx.append(0x2E)
            else:
                if len(token) % 2:
                    raise HarvestError(f"bad pattern token {token!r}")
                rx.extend(re.escape(bytes.fromhex(token)))
        compiled = re.compile(bytes(rx), re.DOTALL)
        self._pattern_cache[spec] = compiled
        return compiled

    def find_pattern(self, spec, section=".text", start=None, end=None):
        sec = self.section(section)
        lo = sec.raw_off if start is None else self.va_to_offset(start, sec)
        hi = sec.raw_off + sec.raw_size if end is None else self.va_to_offset(end, sec)
        blob = self.data[lo:hi]
        base_va = self.image_base + sec.va + (lo - sec.raw_off)
        return [base_va + m.start() for m in self._compile_pattern(spec).finditer(blob)]

    def find_one_pattern(self, spec, section=".text", start=None, end=None, what=None):
        hits = self.find_pattern(spec, section, start, end)
        if len(hits) != 1:
            label = what or spec
            shown = ", ".join(hex(x) for x in hits[:8])
            raise HarvestError(f"{label}: expected 1 match, found {len(hits)} ({shown})")
        return hits[0]

    def function_of(self, va):
        if not self._functions:
            return None
        i = bisect.bisect_right(self._functions, (va, 1 << 64)) - 1
        if i >= 0 and self._functions[i][0] <= va < self._functions[i][1]:
            return self._functions[i]
        return None

    def function_start(self, va, what=None):
        fn = self.function_of(va)
        if fn is None:
            raise HarvestError(f"{what or hex(va)}: address is not inside a .pdata function")
        return fn[0]

    def jump_target(self, va):
        """Decode one direct relative branch/call at *va*."""
        op = self.u8(va)
        if op in (0xE8, 0xE9):
            return va + 5 + self.i32(va + 1)
        if op == 0xEB or 0x70 <= op <= 0x7F:
            return va + 2 + self.i8(va + 1)
        if op == 0x0F and 0x80 <= self.u8(va + 1) <= 0x8F:
            return va + 6 + self.i32(va + 2)
        raise HarvestError(f"no relative branch/call at {va:#x} (opcode {op:#x})")

    def xrefs_to(self, target):
        """Return direct RIP-relative reference sites to *target* in .text.

        The scan recognizes common one-byte and 0F two-byte RIP-relative
        instructions.  False mid-instruction hits caused by a preceding REX
        prefix are filtered out.
        """
        if self._xrefs is None:
            self._xrefs = self._build_xrefs()
        return list(self._xrefs.get(target, ()))

    def _build_xrefs(self):
        sec = self.section(".text")
        text = self.data[sec.raw_off:sec.raw_off + sec.raw_size]
        base = self.image_base + sec.va
        refs = {}

        def add(site, target):
            refs.setdefault(target, []).append(site)

        pat1 = re.compile(rb"[\x40-\x4f][\x8d\x8b\x89\x3b\x39\x03\x01\x29\x2b\x85\x8a\x88]"
                          rb"[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]")
        for m in pat1.finditer(text):
            i = m.start()
            disp = struct.unpack_from("<i", text, i + 3)[0]
            add(base + i, base + i + 7 + disp)
        pat2 = re.compile(rb"[\x8d\x8b\x89\x3b\x39\x03\x01\x29\x2b\x85\x8a\x88]"
                          rb"[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]")
        for m in pat2.finditer(text):
            i = m.start()
            if i > 0 and 0x40 <= text[i - 1] <= 0x4F:
                continue
            disp = struct.unpack_from("<i", text, i + 2)[0]
            add(base + i, base + i + 6 + disp)
        pat3 = re.compile(rb"([\x40-\x4f])?\x0f[\xb6\xb7\xbe\xbf\x84\x85]"
                          rb"[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]")
        for m in pat3.finditer(text):
            i = m.start()
            rex = 1 if m.group(1) else 0
            if not rex and i > 0 and 0x40 <= text[i - 1] <= 0x4F:
                continue
            disp = struct.unpack_from("<i", text, i + rex + 3)[0]
            add(base + i, base + i + rex + 7 + disp)
        for target, sites in refs.items():
            refs[target] = tuple(sorted(set(sites)))
        return refs

    def string_tables(self):
        """Scan .rdata for contiguous 16-byte (pointer, length) string pairs."""
        if self._tables is not None:
            return self._tables
        sec = self.section(".rdata")
        raw = self.data[sec.raw_off:sec.raw_off + sec.raw_size]
        rva_start = self.image_base + sec.va
        rva_end = rva_start + sec.raw_size
        valid = {}
        for off in range(0, len(raw) - 15, 8):
            ptr, length = struct.unpack_from("<QQ", raw, off)
            if not 1 <= length <= 256:
                continue
            if not (rva_start <= ptr and ptr + length <= rva_end):
                continue
            po = ptr - rva_start
            chunk = raw[po:po + length]
            if any(c < 32 or c > 126 for c in chunk):
                continue
            valid[off] = chunk.decode("ascii")
        keys = sorted(valid)
        tables = []
        i = 0
        while i < len(keys):
            start = keys[i]
            end = start
            entries = [valid[start]]
            while end + 16 in valid:
                end += 16
                entries.append(valid[end])
            if len(entries) >= 4:
                tables.append({
                    "va": rva_start + start,
                    "offset": sec.raw_off + start,
                    "entries": entries,
                })
            j = i + 1
            while j < len(keys) and keys[j] <= end:
                j += 1
            i = j
        self._tables = tables
        return tables

    def find_string_tables(self, predicate, what):
        hits = [t for t in self.string_tables() if predicate(t["entries"])]
        if not hits:
            raise HarvestError(f"{what}: no matching string table")
        return hits


def _call_target(img, va):
    if img.u8(va) != 0xE8:
        raise HarvestError(f"expected call at {va:#x}")
    return img.jump_target(va)


def _jmp_target(img, va):
    if img.u8(va) != 0xE9:
        raise HarvestError(f"expected jmp at {va:#x}")
    return img.jump_target(va)


class Harvester:
    def __init__(self, data):
        self.img = PebbleImage(data)
        self.data = self.img.data
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.anchors = {}
        self.tables = {}
        self.errors = []
        self._resolved = {}

    def set(self, name, value, expected=None, method="", detail=None):
        if isinstance(value, list):
            value_out = [int(x) for x in value]
        elif isinstance(value, int):
            value_out = int(value)
        else:
            value_out = value
        if expected is not None:
            exp = [int(x) for x in expected] if isinstance(expected, list) else expected
            status = "ok" if value_out == exp else "changed"
        else:
            exp = None
            status = "ok"
        self.anchors[name] = {
            "value": value_out,
            "expected_1207": exp,
            "status": status,
            "method": method,
            "detail": detail,
        }
        self._resolved[name] = value_out
        return value_out

    def resolve(self, name, fn, expected=None, method="", detail=None):
        try:
            value = fn()
        except Exception as exc:
            self.errors.append(f"{name}: {exc}")
            self.anchors[name] = {
                "value": None,
                "expected_1207": expected,
                "status": "error",
                "method": method,
                "detail": str(exc),
            }
            self._resolved[name] = None
            return None
        return self.set(name, value, expected, method, detail)

    def get(self, name):
        return self._resolved.get(name)

    def add_table(self, name, table, count=None, detail=None, expected_va=None):
        entries = table["entries"]
        info = {
            "va": table["va"],
            "offset": table["offset"],
            "count": count if count is not None else len(entries),
            "entries": entries,
        }
        if detail:
            info.update(detail)
        self.tables[name] = info
        self.set(f"table.{name}", table["va"], expected_va, f"string table {name}")
        return info

    def report(self):
        return {
            "build": {
                "sha256": self.sha256,
                "image_base": f"0x{self.img.image_base:x}",
                "size": len(self.data),
                "sections": {
                    s.name: {
                        "va": f"0x{self.img.image_base + s.va:x}",
                        "vsize": f"0x{s.vsize:x}",
                        "raw_size": f"0x{s.raw_size:x}",
                        "cave_va": f"0x{s.cave_va:x}",
                        "cave_spare": f"0x{s.cave_spare:x}",
                    }
                    for s in self.img.sections
                },
            },
            "anchors": self.anchors,
            "tables": self.tables,
            "errors": self.errors,
        }


EXPECTED_1602 = {
    # section padding caves used by the clientside packages
    "cave.text": 0x1422A3F70, "cave.text.spare": 0x90,
    "cave.data": 0x14233B3B0, "cave.data.spare": 0x50,
    "cave.rdata": 0x1429105B0, "cave.rdata.spare": 0x50,
    "cave.pdata": 0x1429A25CC, "cave.pdata.spare": 0x34,
    "cave.xdata": 0x142B5E640, "cave.xdata.spare": 0x1C0,
    "cave.idata": 0x142B6525C, "cave.idata.spare": 0x1A4,
    "cave.tls": 0x142B66010, "cave.tls.spare": 0x1F0,
    "cave.rsrc": 0x142B75580, "cave.rsrc.spare": 0x80,
    "cave.reloc": 0x142B8E794, "cave.reloc.spare": 0x6C,
    "cave.reloc_tail": 0x142B8E800, "cave.reloc_tail.spare": 0x800,
    # chat submit path
    "chat.slash_hook": 0x14003FB58,
    "chat.tp_hook": 0x14003FB60,
    "chat.tp_offline": 0x140041696,
    "chat.tp_connected": 0x14003FB6D,
    "chat.god_hook": 0x14003FB6D,
    "chat.speed_hook": 0x14003FB72,
    "chat.summon_dot_hook": 0x14003FB7C,
    "chat.summon_dot_resume": 0x14003FB87,
    "chat.slash_target": 0x1400416A9,
    "chat.formatter": 0x14071B1A0,
    "chat.epilogue": 0x140046DB7,
    "chat.printer": 0x1402C37B0,
    "chat.unavailable_emitter": 0x14006EC8A,
    # command dispatcher and gates
    "dispatcher.entry": 0x14006CF30,
    "dispatcher.epilogue": 0x14006E870,
    "dispatcher.v_done": 0x14006ECD5,
    "dispatcher.v_hook": 0x14006CF7C,
    "dispatcher.v_connected": 0x14006CF8B,
    "dispatcher.v_offline": 0x14006E238,
    "unlock.operator_block_creative": 0x14006D25D,
    "unlock.operator_block_flag": 0x14006D266,
    "unlock.day_night_creative": 0x14006D532,
    "unlock.time_weather_mode": 0x14006D562,
    "unlock.time_weather_permission": 0x14006D56D,
    "unlock.local_dispatch_in_test_realm": 0x14006D58F,
    "unlock.visit_mirror": 0x14006D8EF,
    "unlock.time_set_permission": 0x1400E4984,
    # tpa / visit / home / friends mirror gates
    "tpa.handler": 0x1400E6540,
    "tpa.handler_mirror_gate": 0x1400E655E,
    "tpa.send_helper": 0x1400E6A40,
    "tpa.send_helper_mirror_gate": 0x1400E6A72,
    "tpa.home_mirror_gate": 0x14006E1F7,
    "visit.helper": 0x1400E6C10,
    "visit.helper_mirror_gate": 0x1400E6C1D,
    "friends.panel_flag": 0x14036DDAE,
    "friends.panel_gate": 0x1403717CB,
    # test realm, time, creative inventory
    "test_realm.function": 0x14016B780,
    "test_realm.owner_gate": 0x14016B790,
    "time.set_function": 0x1400E4610,
    "creative_inventory.function": 0x1403B70E0,
    "creative_inventory.range_check": 0x1403B71CB,
    "creative_inventory.catalogue": 0x142576F98,
    "creative_inventory.item_count": 749,
    "creative_inventory.early_gate": 0x1403B7119,
    "creative_inventory.hard_deny_minecart": 0x1403B722D,
    "creative_inventory.hard_deny_wizard_hat": 0x1403B7236,
    "creative_inventory.gates": [
        0x1403B7135, 0x1403B7142, 0x1403B714F, 0x1403B715C,
        0x1403B7168, 0x1403B7174, 0x1403B7180, 0x1403B7189,
        0x1403B7192, 0x1403B719E, 0x1403B71AA, 0x1403B71B3,
        0x1403B71BC, 0x1403B71C5,
    ],
    # local command handlers and hooks
    "tp.teleport_routine": 0x14006F1C0,
    "heal.max_health": 0x1400CF400,
    "god.damage_hook": 0x1402A2BD0,
    "god.damage_resume": 0x1402A2BD6,
    "speed.stat_hook": 0x1402D92A9,
    "speed.stat_resume": 0x1402D92B1,
    "tick.hook": 0x1402D92B9,
    "tick.resume": 0x1402D92C1,
    "slash.mode_apply": 0x14031E5D0,
    "slash.clearchat_string": 0x1425119E8,
    "v.send": 0x1406BF720,
    # special clientside mods
    "chat_channels.branch": 0x140047CFD,
    "pose_motion.branch": 0x1403B786D,
    "full_illumination.curve": 0x1425F6FAB,
    # client struct fields used by stubs/patches
    "field.connection_state": 0x8328,
    "field.creative_mode": 0xB550,
    "field.operator_flag": 0xB552,
    "field.operator_latch": 0xB553,
    "field.test_owner": 0x8030,
    "field.time_permission": 0x8130,
    "field.mirror_capability": 0x8568,
    "field.home_mirror_state": 0x8570,
    "field.speed_stat": 0x145EC,
    "field.speed_stat_companion": 0x145F0,
    "field.health": 0x145A4,
    "field.fly_capability": 0x14DF5,
    "field.fly_toggle": 0x1460B,
    "field.on_ground": 0x14606,
    "field.spectator": 0xB551,
    "field.coins": 0x12F68,
    "field.spawn_point": 0x1474C,
    "field.spawn_point_respawn": 0x14404,
    "field.position": 0x14550,
    "field.prev_position": 0x1455C,
    "field.velocity": 0x14568,
    "field.cleared_state_offset": 0x80,
    "field.cleared_state_length": 0x348,
    "field.chat_channel_latch": 0xB982,
    "field.pose_latch": 0xB94A,
    # documented string tables and catalog anchors
    "table.multiplayer": 0x1425119F8,
    "table.multiplayer.count": 13,
    "table.death_cause": 0x14255FCD0,
    "table.death_cause.count": 43,
    "table.model_keys": 0x1425A6F58,
    "table.model_keys.count": 159,
    "table.mob_rules": 0x142532C70,
    "table.mob_rules.count": 9,
    "table.item_names": 0x1425689C8,
    "command.help_handler": 0x14006CF30,
    "item.registry_init_start": 0x140BDE4A0,
    "item.registry_init_end": 0x140BEC6A6,
    "block.constructor_start": 0x140814980,
}
EXPECTED_1207 = EXPECTED_1602  # compatibility alias; values now describe 2026121602


CHAT_CLUSTER_PATTERN = (
    "48 8b bc 24 ?? ?? ?? ?? 83 b8"
)
V_ROUTE_PATTERN = (
    "41 83 bc 24 ?? ?? 00 00 ff 0f 84 ?? ?? ?? ?? 49 8d 9c 24"
)
OPERATOR_GATES_PATTERN = (
    "0f b6 81 ?? ?? 00 00 3c 01 75 ?? 80 b9 ?? ?? 00 00 00 74 ?? 48 8d 46 fd"
)
DAY_NIGHT_PATTERN = (
    "41 80 bc 24 ?? ?? 00 00 01 74 ?? eb ?? b8 2f 74 69 6d"
)
TIME_WEATHER_PATTERN = (
    "41 80 bc 24 ?? ?? 00 00 00 74 ?? 41 80 bc 24 ?? ?? 00 00 01 75 ??"
)
VISIT_MIRROR_PATTERN = (
    "41 80 bc 24 ?? ?? 00 00 00 0f 84 ?? ?? ?? ?? 48 8d 4c 24 60"
)
LOCAL_TEST_DISPATCH_PATTERN = (
    "e8 ?? ?? ?? ?? 84 c0 0f 84 ?? ?? ?? ?? 48 8b 54 24 30 48 85 d2"
)
HOME_MIRROR_PATTERN = (
    "41 83 bc 24 ?? ?? 00 00 01 74 ?? 49 8d 8c 24 e0 2b 01 00"
)
DISPATCH_EP_PATTERN = (
    "48 8b 54 24 30 48 85 d2 0f 84 ?? ?? ?? ?? 48 c1 e2 04 41 b8 08 00 00 00 "
    "48 8b 4c 24 50"
)
TIME_SET_GATE_PATTERN = (
    "40 84 ff 74 ?? 48 83 be ?? ?? 00 00 ff 74 ?? 48 83 be"
)
TPA_HANDLER_GATE_PATTERN = (
    "80 b9 ?? ?? 00 00 00 74 ?? 4d 85 f6"
)
TPA_SEND_GATE_PATTERN = (
    "80 b9 ?? ?? 00 00 00 75 ?? 48 8d 8f e0 2b 01 00"
)
VISIT_HELPER_GATE_PATTERN = (
    "80 b9 ?? ?? 00 00 01 75 ?? 4c 89 c6"
)
FRIENDS_FLAG_PATTERN = (
    "0f b6 ae ?? ?? 00 00 f3 44 0f 10 b7"
)
FRIENDS_GATE_PATTERN = (
    "80 b9 ?? ?? 00 00 00 75 ?? 48 8b 8c 24 a8 03 00 00"
)
TEST_REALM_GATE_PATTERN = (
    "80 b9 ?? ?? 00 00 01 75 ?? 48 89 ce 48 83 b9 28 80 00 00 00"
)
CREATIVE_RANGE_PATTERN = (
    "44 8b 7f 14 41 8d 87 12 fd ff ff 0f b7 c0 3d 13 fd 00 00 73"
)
CREATIVE_CATALOGUE_PATTERN = (
    "48 8d 15 ?? ?? ?? ?? 48 8d 0c 02 48 83 f9 60"
)
CREATIVE_EARLY_PATTERN = (
    "84 c0 74 ?? 0f 10 07 0f 10 4f 10"
)
CREATIVE_HARD_PATTERN = (
    "41 81 fd 3a 01 00 00 74 ?? 41 81 fd 7d 02 00 00 74 ??"
)
TELEPORT_STORES_PATTERN = (
    "f3 44 0f 11 86 ?? ?? ?? ?? f3 0f 11 b6 ?? ?? ?? ?? "
    "f3 0f 11 be ?? ?? ?? ?? f3 44 0f 11 86 ?? ?? ?? ?? "
    "f3 0f 11 b6 ?? ?? ?? ?? f3 0f 11 be ?? ?? ?? ?? "
    "48 c7 86 ?? ?? ?? ?? 00 00 00 00 c7 86 ?? ?? ?? ?? 00 00 00 00"
)
TELEPORT_CLEAR_PATTERN = (
    "48 8d 8e ?? ?? 00 00 48 8d 15 ?? ?? ?? ?? 41 b8 ?? ?? 00 00 e8"
)
HEAL_MAX_PATTERN = (
    "56 57 48 81 ec c8 00 00 00 48 89 ce 48 8d 91 ?? ?? ?? ?? "
    "48 8d 4c 24 68 e8 ?? ?? ?? ?? 8b 7c 24 78"
)
GOD_DAMAGE_PATTERN = (
    "41 57 41 56 41 55 41 54 56 57 55 53 48 81 ec b8 03 00 00 "
    "44 0f 29 ac 24 a0 03 00 00 44 0f 29 a4 24 90 03 00 00"
)
MODE_APPLY_PATTERN = (
    "41 57 41 56 41 54 56 57 55 53 48 81 ec 90 00 00 00 "
    "44 0f 29 84 24 80 00 00 00 0f 29 7c 24 70 0f 29 74 24 60 "
    "48 89 ce 0f b6 a9 f6 4d 01 00"
)
SPEED_STAT_PATTERN = (
    "f3 0f 11 86 ?? ?? ?? ?? f3 0f 11 8e ?? ?? ?? ?? "
    "48 8d 8c 24 ?? ?? 00 00 48 8b 94 24"
)
SEND_FUNC_PATTERN = (
    "56 57 48 81 ec ?? ?? 00 00 83 b9 ?? ?? 00 00 ff 75 09 "
    "80 b9 ?? ?? 00 00 00 74 14"
)
POSE_BUILDER_PATTERN = (
    "0f b6 96 ?? ?? ?? ?? 00 d2 0a 96 ?? ?? ?? ??"
)
CREATIVE_CAP_PATTERN = (
    "80 bb ?? ?? ?? ?? 00 0f 84 ?? ?? ?? ?? 80 bb ?? ?? ?? ?? 00 0f 85"
)
SPAWN_POINT_PATTERN = (
    "48 8b 84 24 90 49 00 00 48 89 87 ?? ?? ?? ?? "
    "8b 84 24 98 49 00 00 89 84 24 ec 00 00 00"
)
SPAWN_RESPAWN_PATTERN = (
    "f2 0f 10 86 ?? ?? ?? ?? f3 0f 16 d0 f3 0f 10 8e ?? ?? ?? ??"
)
COINS_PATTERN = (
    "8b b7 ?? ?? ?? ?? c7 87 ?? ?? ?? ?? 00 00 00 00 48 85 f6"
)
HEALTH_RESET_PATTERN = (
    "48 b8 14 00 00 00 0a 00 00 00 48 89 87 ?? ?? ?? ??"
)
SPECTATOR_PATTERN = (
    "0f 94 81 ?? ?? ?? ?? 41 0f 94 c0"
)
CHAT_CHANNELS_PATTERN = (
    "80 be ?? ?? ?? ?? 00 0f 84 ?? ?? ?? ?? 48 8d 8e"
)
POSE_MOTION_PATTERN = (
    "80 ba ?? ?? ?? ?? 01 75 ?? 48 8d 4e 18 e8"
)
BLOCK_AIR_PATTERN = (
    "48 8d 0d ?? ?? ?? ?? 48 89 08 48 c7 40 08 03 00 00 00 "
    "48 8d 0d ?? ?? ?? ?? 48 89 48 10 48 c7 40 18 03 00 00 00 "
    "66 0f ef c0 f3 0f 7f 40 20"
)


def _creative_gates(img, function_start, function_end, range_check):
    """Return the branch sites that all jump to the creative deny block."""
    try:
        import capstone
    except ImportError as exc:
        raise HarvestError("capstone is required to enumerate creative gates") from exc
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    raw = img.read_va(function_start, function_end - function_start)
    branches = []
    for ins in md.disasm(raw, function_start):
        if ins.group(capstone.CS_GRP_JUMP) and ins.operands:
            op = ins.operands[0]
            if op.type == capstone.x86.X86_OP_IMM:
                target = op.imm
                if function_start <= ins.address < range_check and function_start <= target < function_end:
                    branches.append((ins.address, target))
    counts = {}
    for _site, target in branches:
        counts[target] = counts.get(target, 0) + 1
    if not counts:
        raise HarvestError("creative-inventory gates: no local branches found")
    target, count = max(counts.items(), key=lambda item: (item[1], -item[0]))
    if count < 8:
        raise HarvestError(f"creative-inventory gates: deny block only has {count} incoming branches")
    sites = sorted(site for site, tgt in branches if tgt == target)
    return sites, target, count


def _string_xref_site(img, text, what):
    occurrences = img.find_ascii(text)
    if len(occurrences) != 1:
        raise HarvestError(f"{what}: expected one literal, found {len(occurrences)}")
    sites = img.xrefs_to(occurrences[0])
    if len(sites) != 1:
        raise HarvestError(f"{what}: expected one xref, found {len(sites)}")
    return occurrences[0], sites[0]


def harvest(data):
    h = Harvester(data)
    img = h.img

    def E(name):
        return EXPECTED_1602.get(name)

    def set_anchor(name, value, method, detail=None):
        return h.set(name, value, E(name), method, detail)

    # --- section caves -----------------------------------------------------
    for sec_name in (".text", ".data", ".rdata", ".pdata", ".xdata",
                     ".idata", ".tls", ".rsrc", ".reloc"):
        sec = img.section(sec_name)
        key = f"cave.{sec_name[1:]}"
        set_anchor(key, sec.cave_va, f"{sec_name} VA + VirtualSize")
        set_anchor(key + ".spare", sec.cave_spare, f"{sec_name} raw size - VirtualSize")
    reloc = img.section(".reloc")
    tail_va = img.image_base + reloc.va + reloc.raw_size
    tail_end = (reloc.va + reloc.raw_size + 0xFFF) & ~0xFFF
    set_anchor("cave.reloc_tail", tail_va, ".reloc mapped zero tail start")
    set_anchor("cave.reloc_tail.spare", tail_end - (reloc.va + reloc.raw_size),
               ".reloc mapped zero tail size")

    # --- chat submit path --------------------------------------------------
    m = img.find_one_pattern(CHAT_CLUSTER_PATTERN, what="chat submit cluster")
    set_anchor("chat.slash_hook", m, "chat submit cluster invariant prefix")
    set_anchor("field.connection_state", img.i32(m + 10),
               "cmp dword [client+disp], -1 in chat cluster")
    tp_hook = m + 8
    set_anchor("chat.tp_hook", tp_hook, "chat cluster +8")
    set_anchor("chat.tp_offline", img.jump_target(tp_hook + 7), "je target at tp hook")
    tp_connected = tp_hook + 13
    set_anchor("chat.tp_connected", tp_connected, "instruction after tp-hook je")
    set_anchor("chat.god_hook", tp_connected, "same site as tp_connected")
    speed_hook = tp_connected + 5
    set_anchor("chat.speed_hook", speed_hook, "cmp byte [r15],'/' after god hook")
    slash_target = img.jump_target(speed_hook + 4)
    set_anchor("chat.slash_target", slash_target, "je target for '/' input")
    dot_hook = speed_hook + 10
    set_anchor("chat.summon_dot_hook", dot_hook, "plain-chat formatter call site")
    set_anchor("chat.formatter", _call_target(img, dot_hook + 6),
               "call target in plain-chat path")
    dot_resume = dot_hook + 11
    set_anchor("chat.summon_dot_resume", dot_resume, "instruction after formatter call")
    set_anchor("chat.epilogue", img.jump_target(dot_resume + 3),
               "je target after formatter test")
    if img.read_va(slash_target, 5) != bytes.fromhex("488b4c2470"):
        raise HarvestError("slash dispatch target does not start with mov rcx,[rsp+0x70]")
    dispatcher = _call_target(img, slash_target + 11)
    set_anchor("dispatcher.entry", dispatcher, "call target from slash dispatch target")
    set_anchor("chat.epilogue", img.jump_target(slash_target + 16),
               "jmp target after dispatcher call")
    fn = img.function_of(dispatcher)
    if fn is None:
        raise HarvestError("dispatcher entry is not inside a .pdata function")
    d_start, d_end = fn
    set_anchor("command.help_handler", dispatcher, "/help dispatcher function")

    # --- dispatcher-internal route and command gates ----------------------
    v = img.find_one_pattern(V_ROUTE_PATTERN, start=d_start, end=d_end, what="v route")
    set_anchor("dispatcher.v_hook", v, "v-route pattern in dispatcher")
    set_anchor("dispatcher.v_offline", img.jump_target(v + 9), "je target at v hook")
    set_anchor("dispatcher.v_connected", v + 15, "v-route pattern +0x0f")

    op = img.find_one_pattern(OPERATOR_GATES_PATTERN, start=d_start, end=d_end,
                              what="operator gates")
    set_anchor("unlock.operator_block_creative", op + 9, "jne after cmp al,1")
    set_anchor("field.creative_mode", img.i32(op + 3),
               "movzx byte [client+disp] in operator gate")
    set_anchor("unlock.operator_block_flag", op + 18, "je after operator flag compare")
    set_anchor("field.operator_flag", img.i32(op + 13),
               "cmp byte [client+disp],0 in operator gate")

    dn = img.find_one_pattern(DAY_NIGHT_PATTERN, start=d_start, end=d_end,
                              what="day/night gate")
    set_anchor("unlock.day_night_creative", dn + 9,
               "je after creative flag compare for /day,/night")
    set_anchor("field.creative_mode", img.i32(dn + 4),
               "cmp byte [client+disp],1 for /day,/night")

    tw = img.find_one_pattern(TIME_WEATHER_PATTERN, start=d_start, end=d_end,
                              what="time/weather gates")
    set_anchor("unlock.time_weather_mode", tw + 9,
               "je after creative flag compare for /time,/weather")
    set_anchor("unlock.time_weather_permission", tw + 20,
               "jne after permission byte compare for /time,/weather")
    set_anchor("field.creative_mode", img.i32(tw + 4),
               "cmp byte [client+disp],0 for /time,/weather")
    set_anchor("field.time_permission", img.i32(tw + 15),
               "cmp byte [client+disp],1 for /time,/weather")

    vm = img.find_one_pattern(VISIT_MIRROR_PATTERN, start=d_start, end=d_end,
                              what="visit mirror gate")
    set_anchor("unlock.visit_mirror", vm + 9,
               "je after mirror compare in /visit arm")
    set_anchor("field.mirror_capability", img.i32(vm + 4),
               "cmp byte [client+disp],0 in /visit arm")

    ltd = img.find_one_pattern(LOCAL_TEST_DISPATCH_PATTERN, start=d_start, end=d_end,
                               what="test-realm local dispatch gate")
    set_anchor("unlock.local_dispatch_in_test_realm", ltd + 7,
               "je after test-realm predicate call")

    hm = img.find_one_pattern(HOME_MIRROR_PATTERN, start=d_start, end=d_end,
                              what="home mirror gate")
    set_anchor("tpa.home_mirror_gate", hm + 9,
               "je after home mirror-state compare")
    set_anchor("field.home_mirror_state", img.i32(hm + 4),
               "cmp dword [client+disp],1 in /home gate")

    ep_hits = img.find_pattern(DISPATCH_EP_PATTERN, start=d_start, end=d_end)
    ep_good = [hit for hit in ep_hits
               if img.read_va(img.jump_target(hit + 8), 12)
               == bytes.fromhex("41b8010000004889f94889f2")]
    if len(ep_good) != 1:
        raise HarvestError(f"dispatcher epilogue: expected one shared-free target, found {len(ep_good)}")
    ep = ep_good[0]
    set_anchor("dispatcher.epilogue", ep, "dispatcher epilogue pattern")
    set_anchor("dispatcher.v_done", img.jump_target(ep + 8),
               "je target in dispatcher epilogue")

    # --- tpa / visit / friends gates --------------------------------------
    th = img.find_one_pattern(TPA_HANDLER_GATE_PATTERN, what="tpa handler mirror gate")
    set_anchor("tpa.handler_mirror_gate", th + 7,
               "je after mirror compare in tpa handler")
    set_anchor("tpa.handler", img.function_start(th, "tpa handler"),
               "function containing tpa handler mirror gate")
    set_anchor("field.mirror_capability", img.i32(th + 2),
               "cmp byte [client+disp],0 in tpa handler")

    tsg = img.find_one_pattern(TPA_SEND_GATE_PATTERN, what="tpa send-helper mirror gate")
    set_anchor("tpa.send_helper_mirror_gate", tsg + 7,
               "jne after mirror compare in tpa send helper")
    set_anchor("tpa.send_helper", img.function_start(tsg, "tpa send helper"),
               "function containing tpa send-helper gate")
    set_anchor("field.mirror_capability", img.i32(tsg + 2),
               "cmp byte [client+disp],0 in tpa send helper")

    vh = img.find_one_pattern(VISIT_HELPER_GATE_PATTERN, what="visit helper mirror gate")
    set_anchor("visit.helper_mirror_gate", vh,
               "cmp byte [client+disp],1 ; jne in visit helper")
    set_anchor("field.mirror_capability", img.i32(vh + 2),
               "cmp byte [client+disp],1 in visit helper")
    set_anchor("visit.helper", img.function_start(vh, "visit helper"),
               "function containing visit-helper gate")

    ff = img.find_one_pattern(FRIENDS_FLAG_PATTERN, what="friends panel mirror flag")
    set_anchor("friends.panel_flag", ff, "movzx byte [client+disp] in friends panel")
    set_anchor("field.mirror_capability", img.i32(ff + 3),
               "movzx byte [client+disp] in friends panel")
    fg = img.find_one_pattern(FRIENDS_GATE_PATTERN, what="friends panel mirror gate")
    set_anchor("friends.panel_gate", fg,
               "cmp byte [client+disp],0 in friends panel")
    set_anchor("field.mirror_capability", img.i32(fg + 2),
               "cmp byte [client+disp],0 in friends panel")

    # --- test realm / time -------------------------------------------------
    tr = img.find_one_pattern(TEST_REALM_GATE_PATTERN, what="test-realm owner gate")
    set_anchor("test_realm.owner_gate", tr + 7, "jne after owner byte compare")
    set_anchor("test_realm.function", img.function_start(tr, "test realm function"),
               "function containing test-realm owner gate")
    set_anchor("field.test_owner", img.i32(tr + 2),
               "cmp byte [client+disp],1 in test-realm gate")

    ts = img.find_one_pattern(TIME_SET_GATE_PATTERN, what="/time set permission gate")
    set_anchor("unlock.time_set_permission", ts + 3,
               "je after test dil,dil in /time set function")
    set_anchor("time.set_function", img.function_start(ts, "time set function"),
               "function containing /time set permission gate")

    # --- creative inventory ------------------------------------------------
    cr = img.find_one_pattern(CREATIVE_RANGE_PATTERN, what="creative item range check")
    cif = img.function_of(cr)
    if cif is None:
        raise HarvestError("creative inventory function is outside .pdata")
    set_anchor("creative_inventory.function", cif[0],
               "function containing creative item range check")
    set_anchor("creative_inventory.range_check", cr + 4, "item range check instruction")
    bound = -img.i32(cr + 7)
    set_anchor("creative_inventory.item_count", bound - 1,
               "item id bound in range check minus one")
    cat = img.find_one_pattern(CREATIVE_CATALOGUE_PATTERN, what="creative catalogue")
    set_anchor("creative_inventory.catalogue", cat + 7 + img.i32(cat + 3),
               "lea rdx,[rip+disp] target in creative item path")
    early = img.find_one_pattern(CREATIVE_EARLY_PATTERN, what="creative early gate")
    set_anchor("creative_inventory.early_gate", early + 2,
               "je after connection/helper predicate")
    hard = img.find_one_pattern(CREATIVE_HARD_PATTERN, what="creative hard denies")
    set_anchor("creative_inventory.hard_deny_minecart", hard + 7,
               "je deny for MINECART")
    set_anchor("creative_inventory.hard_deny_wizard_hat", hard + 16,
               "je deny for WIZARD_HAT")
    gates, refusal, gate_count = _creative_gates(img, cif[0], cif[1], cr)
    set_anchor("creative_inventory.gates", gates,
               f"conditional branches to deny block {refusal:#x} ({gate_count} sites)")
    clt = img.find_one_pattern(CREATIVE_CAP_PATTERN, what="creative fly capability gate")
    set_anchor("field.fly_capability", img.i32(clt + 2),
               "cmp byte [client+disp],0 before spectator/creative gates")

    # --- local handlers ----------------------------------------------------
    tps = img.find_one_pattern(TELEPORT_STORES_PATTERN, what="teleport position stores")
    pos = img.i32(tps + 5)
    prev = img.i32(tps + 30)
    vel = img.i32(tps + 53)
    if img.i32(tps + 13) != pos + 4 or img.i32(tps + 21) != pos + 8:
        raise HarvestError("teleport position fields are not contiguous")
    if img.i32(tps + 38) != prev + 4 or img.i32(tps + 46) != prev + 8:
        raise HarvestError("teleport previous-position fields are not contiguous")
    set_anchor("field.position", pos, "movss stores in coordinate teleport routine")
    set_anchor("field.prev_position", prev, "second movss store group in teleport routine")
    set_anchor("field.velocity", vel, "zeroed qword store in teleport routine")
    tpfn = img.function_of(tps)
    if tpfn is None:
        raise HarvestError("teleport routine is outside .pdata")
    set_anchor("tp.teleport_routine", tpfn[0],
               "function containing coordinate teleport stores")
    tcl = img.find_one_pattern(TELEPORT_CLEAR_PATTERN, start=tpfn[0], end=tpfn[1],
                               what="teleport state clear")
    set_anchor("field.cleared_state_offset", img.i32(tcl + 3),
               "lea rcx,[client+disp] before state clear memcpy")
    set_anchor("field.cleared_state_length", img.u32(tcl + 16),
               "mov r8d,imm before state clear memcpy")

    mh_hits = [hit for hit in img.find_pattern(HEAL_MAX_PATTERN)
               if img.function_of(hit) and img.function_of(hit)[1] - img.function_of(hit)[0] <= 0x80]
    if len(mh_hits) != 1:
        raise HarvestError(f"heal max health: expected one small getter, found {len(mh_hits)}")
    set_anchor("heal.max_health", mh_hits[0], "max-health getter prologue pattern")

    gd = img.find_one_pattern(GOD_DAMAGE_PATTERN, what="damage function")
    set_anchor("god.damage_hook", gd, "damage function prologue pattern")
    set_anchor("god.damage_resume", gd + 6,
               "first three pushes overwritten by damage hook")

    ma = img.find_one_pattern(MODE_APPLY_PATTERN, what="game mode apply routine")
    set_anchor("slash.mode_apply", ma, "game-mode state applier prologue")
    sp = img.find_one_pattern(SPECTATOR_PATTERN, what="spectator state byte")
    set_anchor("field.spectator", img.i32(sp + 3),
               "sete byte [client+disp] in game-mode state update")

    st = img.find_one_pattern(SPEED_STAT_PATTERN, what="speed stat recompute sequence")
    set_anchor("field.speed_stat", img.i32(st + 4),
               "first movss [client+disp],xmm0 in speed stat store")
    set_anchor("field.speed_stat_companion", img.i32(st + 12),
               "second movss [client+disp],xmm1 in speed stat store")
    set_anchor("speed.stat_hook", st, "first speed stat store instruction")
    set_anchor("speed.stat_resume", st + 8, "second speed stat store instruction")
    set_anchor("tick.hook", st + 16, "lea rcx,[rsp+0x290] after speed stores")
    set_anchor("tick.resume", st + 24, "instruction after tick hook candidate")

    pb = img.find_one_pattern(POSE_BUILDER_PATTERN, what="pose motion builder")
    set_anchor("field.fly_toggle", img.i32(pb + 3),
               "movzx byte [client+disp] packed into motion flags2")
    set_anchor("field.on_ground", img.i32(pb + 11),
               "or dl,[client+disp] on-ground bit in pose builder")

    sr = img.find_one_pattern(SPAWN_POINT_PATTERN, what="spawn point reset")
    set_anchor("field.spawn_point", img.i32(sr + 11),
               "qword store [client+disp] from world spawn")
    srhits = img.find_pattern(SPAWN_RESPAWN_PATTERN)
    if not srhits:
        raise HarvestError("spawn respawn copy pattern: no match")
    set_anchor("field.spawn_point_respawn", img.i32(srhits[0] + 4),
               "movsd [client+disp] in respawn placement")

    coins = img.find_one_pattern(COINS_PATTERN, what="coins reset sequence")
    set_anchor("field.coins", img.i32(coins + 2), "coins field reset sequence")

    hr = img.find_one_pattern(HEALTH_RESET_PATTERN, what="health reset sequence")
    set_anchor("field.health", img.i32(hr + 13), "health initialisation store")

    ch = img.find_one_pattern(CHAT_CHANNELS_PATTERN, start=img.function_of(m)[0],
                              end=img.function_of(m)[1], what="chat channel send branch")
    set_anchor("field.chat_channel_latch", img.i32(ch + 2),
               "cmp byte [client+disp],0 before chat send branch")
    set_anchor("chat_channels.branch", ch + 7,
               "je branch selecting channel-aware chat send")

    pm = img.find_one_pattern(POSE_MOTION_PATTERN, what="pose motion branch")
    set_anchor("field.pose_latch", img.i32(pm + 2),
               "cmp byte [client+disp],1 before pose motion branch")
    set_anchor("pose_motion.branch", pm + 7,
               "jne branch skipping motion packer")

    # --- unavailable emitter and printer ----------------------------------
    needle = bytes.fromhex("15c2a763") + b"Unknown command: /"
    tmpl = img.find_bytes(needle, ".rdata")
    if len(tmpl) != 1:
        raise HarvestError(f"unknown-command template: expected 1, found {len(tmpl)}")
    emitter_sites = img.xrefs_to(tmpl[0])
    if len(emitter_sites) != 1:
        raise HarvestError(f"unknown-command template xrefs: expected 1, found {len(emitter_sites)}")
    emitter = emitter_sites[0]
    set_anchor("chat.unavailable_emitter", emitter,
               "lea rdx,[rip+disp] to unknown-command template")
    call_sites = [emitter + off for off in range(7, 64)
                  if img.u8(emitter + off) == 0xE8
                  and img.function_of(img.jump_target(emitter + off)) is not None
                  and img.jump_target(emitter + off) == img.function_of(img.jump_target(emitter + off))[0]]
    if not call_sites:
        raise HarvestError("unavailable emitter: no call to a function entry found")
    # The emitter first calls the string formatter and then the local chat
    # printer; the printer call is the last function-entry call in the window.
    set_anchor("chat.printer", _call_target(img, call_sites[-1]),
               "last call target inside unknown-command emitter")

    # --- v-trigger send function ------------------------------------------
    send = img.find_one_pattern(SEND_FUNC_PATTERN, what="client message send function")
    set_anchor("v.send", send, "send-function prologue pattern")

    # --- full illumination curve ------------------------------------------
    curve = img.find_bytes(b"fn curve(l: vec3<f32>) -> vec3<f32> {", ".rdata")
    if len(curve) != 1:
        raise HarvestError(f"full-illumination curve: expected 1, found {len(curve)}")
    set_anchor("full_illumination.curve", curve[0], "embedded terrain WGSL curve function")

    # --- command and entity string tables ---------------------------------
    def is_multiplayer(entries):
        return (len(entries) == 13
                and all(re.fullmatch(r"/[a-z]+", value) for value in entries)
                and {"/help", "/leaderboard", "/tpaccept", "/clearchat"}.issubset(entries))

    mp_hits = sorted(img.find_string_tables(is_multiplayer, "multiplayer table"),
                     key=lambda t: t["va"])
    if len(mp_hits) != 1:
        raise HarvestError(f"multiplayer table: expected 1, found {len(mp_hits)}")
    h.add_table("multiplayer", mp_hits[0], count=len(mp_hits[0]["entries"]),
                expected_va=E("table.multiplayer"))
    set_anchor("table.multiplayer.count", len(mp_hits[0]["entries"]),
               "multiplayer table entries")

    clear_hits = img.find_bytes(b"/clearchat\0", ".rdata")
    if len(clear_hits) != 1:
        raise HarvestError(f"standalone /clearchat string: expected 1, found {len(clear_hits)}")
    set_anchor("slash.clearchat_string", clear_hits[0],
               "standalone NUL-terminated /clearchat literal in .rdata")

    def is_death(entries):
        return (len(entries) >= 40
                and all(re.fullmatch(r"[a-z0-9_]+", value) for value in entries)
                and {"goblin_mage", "boomkeg", "water_curse", "unknown", "dwarf"}.issubset(entries))

    death_hits = img.find_string_tables(is_death, "death-cause table")
    if len(death_hits) != 1:
        raise HarvestError(f"death-cause table: expected 1, found {len(death_hits)}")
    h.add_table("death_cause", death_hits[0], count=len(death_hits[0]["entries"]),
                expected_va=E("table.death_cause"))
    set_anchor("table.death_cause.count", len(death_hits[0]["entries"]),
               "death-cause table entries")

    def is_models(entries):
        return (len(entries) >= 150
                and all(re.fullmatch(r"[a-z0-9_]+", value) for value in entries)
                and {"player", "christmas_tree_lights_off", "wind_chime", "lantern_off"}.issubset(entries))

    model_hits = img.find_string_tables(is_models, "model-key table")
    if len(model_hits) != 1:
        raise HarvestError(f"model-key table: expected 1, found {len(model_hits)}")
    h.add_table("model_keys", model_hits[0], count=len(model_hits[0]["entries"]),
                expected_va=E("table.model_keys"))
    set_anchor("table.model_keys.count", len(model_hits[0]["entries"]),
               "model-key table entries")

    def is_mob_rules(entries):
        return (len(entries) == 9
                and all(re.fullmatch(r"[a-z0-9_]+", value) for value in entries)
                and {"hostile_pigs", "quiet_arrival", "big_jelly"}.issubset(entries))

    mob_hits = img.find_string_tables(is_mob_rules, "MobRules field table")
    if len(mob_hits) != 1:
        raise HarvestError(f"MobRules field table: expected 1, found {len(mob_hits)}")
    h.add_table("mob_rules", mob_hits[0], count=len(mob_hits[0]["entries"]),
                expected_va=E("table.mob_rules"))
    set_anchor("table.mob_rules.count", len(mob_hits[0]["entries"]),
               "MobRules field entries")

    item_marker = img.find_bytes(b"stickStickcoalCoalappleApple", ".rdata")
    if len(item_marker) != 1:
        raise HarvestError(f"item name table marker: expected 1, found {len(item_marker)}")
    set_anchor("table.item_names", item_marker[0],
               "item name/token literal marker")

    item_msg_va, item_xref = _string_xref_site(img, "item ids out of order",
                                               "item registry assertion")
    item_fn = img.function_of(item_xref)
    if item_fn is None:
        raise HarvestError("item registry assertion is outside .pdata")
    set_anchor("item.registry_init_start", item_fn[0],
               "function containing 'item ids out of order' xref")
    set_anchor("item.registry_init_end", item_fn[1],
               "end of item registry initializer from .pdata")

    air = img.find_one_pattern(BLOCK_AIR_PATTERN, what="block constructor air/Air record")
    set_anchor("block.constructor_start", img.function_start(air, "block constructor"),
               "function containing initial air/Air record builder")

    return h


def _fmt(value):
    if isinstance(value, int):
        return f"0x{value:x}"
    if isinstance(value, list):
        return "[" + ", ".join(_fmt(v) for v in value) + "]"
    return str(value)


def print_report(h, stream=None):
    stream = sys.stdout if stream is None else stream
    print(f"build sha256: {h.sha256}", file=stream)
    print(f"image base:   0x{h.img.image_base:x}", file=stream)
    for name, item in h.anchors.items():
        status = item["status"].upper()
        value = _fmt(item["value"])
        exp = _fmt(item["expected_1207"]) if item["expected_1207"] is not None else "-"
        suffix = "" if status == "OK" else f"  (expected 1602 {exp})"
        print(f"{status:7} {name:44} {value:28}{suffix}", file=stream)
    if h.tables:
        print("\ntables:", file=stream)
        for name, table in h.tables.items():
            print(f"  {name:20} {table['va']:#x}  count={table['count']}", file=stream)
    if h.errors:
        print("\nerrors:", file=stream)
        for error in h.errors:
            print(f"  {error}", file=stream)


def find_latest_exe():
    env = os.environ.get("PEBBLE_EXE")
    if env:
        return Path(env)
    root = Path(os.environ.get("APPDATA", "")) / "Pebble" / "updates"
    builds = sorted((p for p in root.iterdir() if p.is_dir() and p.name.isdigit()),
                    key=lambda p: int(p.name)) if root.is_dir() else []
    if builds:
        candidate = builds[-1] / "Pebble" / "Pebble.exe"
        if candidate.is_file():
            return candidate
    local = (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs"
             / "Pebble" / "Pebble.exe")
    return local if local.is_file() else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--exe", type=Path, default=find_latest_exe(),
                        help="Pebble.exe to inspect (default: latest %%APPDATA%% update or PEBBLE_EXE)")
    parser.add_argument("--json", type=Path, help="write the complete harvest report as JSON")
    parser.add_argument("--verify-1602", "--verify-1207", dest="verify_1602",
                        action="store_true",
                        help="fail unless every anchor matches the 2026121602 reference value")
    args = parser.parse_args(argv)
    if args.exe is None or not args.exe.is_file():
        parser.error(f"Pebble.exe not found: {args.exe}")
    try:
        data = args.exe.read_bytes()
        h = harvest(data)
    except (OSError, HarvestError) as exc:
        print(f"harvest failed: {exc}", file=sys.stderr)
        return 1
    print_report(h)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(h.report(), indent=2) + "\n", encoding="utf-8")
        print(f"\nJSON report written to {args.json}")
    errors = [a for a in h.anchors.values() if a["status"] == "error"]
    if h.errors or errors:
        return 1
    if args.verify_1602:
        if h.sha256 != BUILD_1602_SHA256:
            print(f"not the 2026121602 build: {h.sha256}", file=sys.stderr)
            return 1
        changed = [name for name, a in h.anchors.items() if a["status"] != "ok"]
        if changed:
            print("anchors differ from 2026121602: " + ", ".join(changed), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Harvest Pebble client addresses, field offsets and tables for any build.

The 2026121207 client is the reference build.  Every active clientside mod and
the documented RE catalogues pin image-base virtual addresses (VAs) from that
build, so a client update invalidates them.  This script re-derives those
anchors from a new Pebble.exe using semantic patterns, string references,
PE section metadata and table structure.  It never patches the executable.

Usage:
    python _re/harvest_offsets.py --exe PATH
    python _re/harvest_offsets.py --exe PATH --json report.json
    python _re/harvest_offsets.py --exe PATH --verify-1207

Exit status is 0 when every anchor resolves uniquely (and, with --verify-1207,
matches the 2026121207 reference values).  Anchors that resolve to a different
value on a new build are reported as CHANGED, not as errors.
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


EXPECTED_1207 = {
    # section padding caves used by the clientside packages
    "cave.text": 0x141E802F0, "cave.text.spare": 0x110,
    "cave.data": 0x141F182A0, "cave.data.spare": 0x160,
    "cave.rdata": 0x1424BD610, "cave.rdata.spare": 0x1F0,
    "cave.pdata": 0x142544A48, "cave.pdata.spare": 0x1B8,
    "cave.xdata": 0x1426D8E64, "cave.xdata.spare": 0x19C,
    "cave.idata": 0x1426DF25C, "cave.idata.spare": 0x1A4,
    "cave.tls": 0x1426E0010, "cave.tls.spare": 0x1F0,
    # chat submit path
    "chat.slash_hook": 0x140038E0F,
    "chat.tp_hook": 0x140038E17,
    "chat.tp_offline": 0x14003B791,
    "chat.tp_connected": 0x140038E24,
    "chat.god_hook": 0x140038E24,
    "chat.speed_hook": 0x140038E29,
    "chat.summon_dot_hook": 0x140038E32,
    "chat.summon_dot_resume": 0x140038E3D,
    "chat.slash_target": 0x14003B7A3,
    "chat.formatter": 0x140DEEFD0,
    "chat.epilogue": 0x14003E75F,
    "chat.printer": 0x14021C670,
    "chat.unavailable_emitter": 0x140069A01,
    # command dispatcher and gates
    "dispatcher.entry": 0x1400685E0,
    "dispatcher.epilogue": 0x14006C761,
    "dispatcher.v_done": 0x1400704D7,
    "dispatcher.v_hook": 0x14006880A,
    "dispatcher.v_connected": 0x140068817,
    "dispatcher.v_offline": 0x140069E7E,
    "unlock.operator_block_creative": 0x140068BA4,
    "unlock.operator_block_flag": 0x140068BAD,
    "unlock.day_night_creative": 0x140068E86,
    "unlock.time_weather_mode": 0x140068EB9,
    "unlock.time_weather_permission": 0x140068EC7,
    "unlock.local_dispatch_in_test_realm": 0x140068F50,
    "unlock.visit_mirror": 0x14006A093,
    "unlock.time_set_permission": 0x1400DE324,
    "summon.hook": 0x14006957B,
    "summon.handler": 0x1400651D0,
    # tpa / visit / home / friends mirror gates
    "tpa.handler": 0x1400DF810,
    "tpa.handler_mirror_gate": 0x1400DF830,
    "tpa.handler_offline_branch_gate": 0x1400DF959,
    "tpa.send_helper": 0x1400DFEE0,
    "tpa.send_helper_mirror_gate": 0x1400DFF12,
    "tpa.home_mirror_gate": 0x140069D68,
    "visit.helper": 0x1400E00B0,
    "visit.helper_mirror_gate": 0x1400E00BD,
    "friends.panel_flag": 0x1402C545D,
    "friends.panel_gate": 0x1402C83E8,
    # test realm, time, creative inventory
    "test_realm.function": 0x14014C860,
    "test_realm.owner_gate": 0x14014C873,
    "time.set_function": 0x1400DDFB0,
    "creative_inventory.function": 0x1402F3010,
    "creative_inventory.gates": [
        0x1402F306D, 0x1402F307A, 0x1402F3087, 0x1402F3094,
        0x1402F30A4, 0x1402F30B4, 0x1402F30C4, 0x1402F30D1,
        0x1402F30DE, 0x1402F30EE, 0x1402F30FE, 0x1402F310B,
        0x1402F3118, 0x1402F3125,
    ],
    "creative_inventory.item_arm": 0x1402F312B,
    "creative_inventory.item_table": 0x141F2F214,
    "creative_inventory.give_arm": 0x1402F314B,
    "creative_inventory.deny_arm": 0x1402F330E,
    "creative_inventory.item_count": 206,
    # local command handlers and hooks
    "tp.teleport_routine": 0x140077E20,
    "heal.max_health": 0x1400C61D0,
    "god.damage_hook": 0x1401FE480,
    "god.damage_resume": 0x1401FE486,
    "speed.stat_hook": 0x14022C999,
    "speed.stat_resume": 0x14022C9A1,
    "slash.mode_apply": 0x140268CE0,
    "slash.clearchat_string": 0x142218338,
    "v.send": 0x1411A1A70,
    # client struct fields used by stubs/patches
    "field.connection_state": 0x39C8,
    "field.creative_mode": 0x5EC8,
    "field.operator_flag": 0x5ECA,
    "field.operator_latch": 0x5ECB,
    "field.test_owner": 0x3790,
    "field.time_permission": 0x3878,
    "field.mirror_capability": 0x3BC0,
    "field.home_mirror_state": 0x3BC8,
    "field.speed_stat": 0xE6C4,
    "field.health": 0xE67C,
    "field.fly_capability": 0xEE11,
    "field.fly_toggle": 0xE6E1,
    "field.spectator": 0x5EC9,
    "field.coins": 0x70C0,
    "field.spawn_point": 0xEADC,
    "field.position": 0xE628,
    "field.prev_position": 0xE634,
    "field.velocity": 0xE640,
    "field.cleared_state_offset": 0x80,
    "field.cleared_state_length": 0x348,
    # documented string tables and catalog anchors
    "table.help": 0x141F394B0,
    "table.help_duplicate": 0x1421589F0,
    "table.help.count": 78,
    "table.multiplayer": 0x142218348,
    "table.multiplayer.count": 13,
    "table.summon": 0x141F366B0,
    "table.summon_duplicate": 0x14221A9C8,
    "table.summon.count": 36,
    "table.death_cause": 0x141FB3F10,
    "table.death_cause.count": 42,
    "table.model_keys": 0x1421BDC78,
    "table.model_keys.count": 161,
    "table.mob_rules": 0x141FA4C60,
    "table.mob_rules.count": 9,
    "table.item_names": 0x1422043F8,
    "command.help_handler": 0x14007D9C0,
    "item.registry_init_start": 0x1410AD700,
    "item.registry_init_end": 0x1410B94AA,
    "block.constructor_start": 0x1410C1B90,
    "block.constructor_stop": 0x1410D4CDD,
}


CHAT_CLUSTER_PATTERN = (
    "48 8b bc 24 ?? ?? ?? ?? 83 b8 ?? ?? 00 00 ff 0f 84 ?? ?? ?? ?? "
    "48 85 ff 74 09 80 3b 2f 0f 84 ?? ?? ?? ?? 48 89 d9 48 89 fa "
    "e8 ?? ?? ?? ?? 48 85 d2 0f 84 ?? ?? ?? ??"
)
V_ROUTE_PATTERN = (
    "83 be ?? ?? 00 00 ff 0f 84 ?? ?? ?? ?? 4c 8d a6 ?? ?? 00 00"
)
OPERATOR_GATES_PATTERN = (
    "0f b6 8a ?? ?? 00 00 80 f9 01 75 ?? 80 ba ?? ?? 00 00 00 74 ?? "
    "48 8d 4b fd 48 83 f9 06 0f 87"
)
DAY_NIGHT_PATTERN = (
    "48 8b 44 24 ?? 80 b8 ?? ?? 00 00 01 74 ?? eb ?? b8 2f 74 69 6d 33 07"
)
TIME_WEATHER_PATTERN = (
    "48 8b 44 24 ?? 80 b8 ?? ?? 00 00 00 74 ?? 48 8b 44 24 ?? "
    "80 b8 ?? ?? 00 00 01 75 ??"
)
VISIT_MIRROR_PATTERN = (
    "b8 2f 76 69 73 33 07 0f b7 4f 04 81 f1 69 74 00 00 09 c1 "
    "0f 85 ?? ?? ?? ?? 80 be ?? ?? 00 00 00 0f 84 ?? ?? ?? ??"
)
LOCAL_TEST_DISPATCH_PATTERN = (
    "e8 ?? ?? ?? ?? 84 c0 0f 84 ?? ?? ?? ?? 48 89 b4 24 ?? ?? ?? ?? "
    "4c 89 a4 24 ?? ?? ?? ??"
)
HOME_MIRROR_PATTERN = (
    "83 be ?? ?? 00 00 01 74 ?? 48 8d 8e ?? ?? 00 00 66 ba f4 01 "
    "e8 ?? ?? ?? ?? 85 c0 48 8b 74 24 ?? 0f 84 ?? ?? ?? ?? 48 89 f1 e8"
)
TPA_ARM_PATTERN = (
    "81 3f 2f 74 70 61 0f 85 ?? ?? ?? ?? 48 8d 8c 24 ?? ?? ?? ?? "
    "e8 ?? ?? ?? ?? 49 89 d0 48 89 f1 48 89 c2 e8 ?? ?? ?? ?? e9"
)
SUMMON_HOOK_PATTERN = (
    "b8 2f 66 72 69 33 07 b9 69 65 6e 64 33 4f 03 09 c1 "
    "0f 84 ?? ?? ?? ?? b8 2f 75 6e 6d 33 07 b9 6d 75 74 65 33 4f 03 09 c1 "
    "0f 85 ?? ?? ?? ??"
)
EPILOGUE_PATTERN = (
    "48 8b 94 24 ?? ?? ?? ?? 48 85 d2 74 ?? 48 8b 8c 24 ?? ?? ?? ?? "
    "41 b8 01 00 00 00 e8 ?? ?? ?? ?? 48 8b 94 24 ?? ?? ?? ?? 48 85 d2 "
    "0f 84 ?? ?? ?? ?? 48 8b 8c 24 ?? ?? ?? ?? 48 c1 e2 04 41 b8 08 00 00 00 e9"
)
TP_SUMMON_PAIR_PATTERN = (
    "48 89 f1 e8 ?? ?? ?? ?? e9 ?? ?? ?? ?? 48 89 f1 e8 ?? ?? ?? ?? "
    "e9 ?? ?? ?? ?? 48 8b 96 ?? ?? 00 00"
)
TIME_CALL_PATTERN = (
    "81 3f 2f 64 61 79 48 8b 4c 24 ?? 4d 89 f8 0f 84 ?? ?? ?? ?? "
    "48 8b 94 24 ?? ?? ?? ?? e8 ?? ?? ?? ??"
)
TIME_SET_GATE_PATTERN = (
    "40 84 ff 74 ?? 48 83 be ?? ?? 00 00 ff 74 ?? 48 83 be ?? ?? 00 00 ff 75 ??"
)
TEST_REALM_GATE_PATTERN = (
    "80 b9 ?? ?? 00 00 00 74 ?? 48 83 be ?? ?? 00 00 00 74 ?? c6 86 ?? ?? 00 00 01"
)
TPA_HANDLER_GATE_PATTERN = (
    "80 b9 ?? ?? 00 00 00 75 ?? 48 8d 8e ?? ?? 00 00 66 ba f4 01 "
    "e8 ?? ?? ?? ?? 85 c0 0f 84 ?? ?? ?? ??"
)
TPA_OFFLINE_PATTERN = (
    "80 be ?? ?? 00 00 00 0f 84 ?? ?? ?? ?? 48 8b 86 ?? ?? 00 00 48 85 c0 0f 84"
)
TPA_SEND_GATE_PATTERN = (
    "80 b9 ?? ?? 00 00 00 75 ?? 48 8d 8f ?? ?? 00 00 66 ba f4 01 "
    "e8 ?? ?? ?? ?? 85 c0 0f 84"
)
VISIT_HELPER_GATE_PATTERN = (
    "80 b9 ?? ?? 00 00 01 75 ?? 4c 89 c6 48 89 cf 4c 8d a1 ?? ?? 00 00"
)
FRIENDS_FLAG_PATTERN = (
    "0f b6 a8 ?? ?? 00 00 48 8b 84 24 ?? ?? ?? ?? f3 0f 10 b8 ?? ?? 00 00"
)
FRIENDS_GATE_PATTERN = (
    "80 b8 ?? ?? 00 00 00 75 ?? 48 8b 8c 24 ?? ?? ?? ?? 66 ba f4 01 "
    "e8 ?? ?? ?? ?? 85 c0 0f 95 c3"
)
CREATIVE_LOOKUP_PATTERN = (
    "0f b7 c5 ff c8 3d cd 00 00 00 0f 87 ?? ?? ?? ?? 48 8d 0d ?? ?? ?? ?? "
    "48 63 04 81 48 01 c8 ff e0"
)
CREATIVE_LATCH_PATTERN = (
    "80 bf ?? ?? 00 00 00 0f 84 ?? ?? ?? ?? 0f b7 c5 ff c8 3d cd 00 00 00"
)
SEND_FUNC_PATTERN = (
    "56 57 48 81 ec ?? ?? 00 00 83 b9 ?? ?? 00 00 ff 75 09 "
    "80 b9 ?? ?? 00 00 00 74 14"
)
HEAL_HANDLER_PATTERN = (
    "41 8b b6 ?? ?? 00 00 e8 ?? ?? ?? ?? 39 c6 0f 4c c6 41 89 86 ?? ?? 00 00"
)
GOD_DAMAGE_PATTERN = (
    "85 d2 0f 8e ?? ?? ?? ?? 49 89 cf 80 b9 ?? ?? 00 00 00 0f 85 ?? ?? ?? ?? "
    "f3 41 0f 10 87 ?? ?? 00 00 0f 57 c9 0f 2e c1 0f 87 ?? ?? ?? ??"
)
MODE_APPLY_SPECTATOR_PATTERN = (
    "0f 94 81 ?? ?? 00 00 41 0f 94 c0 84 db 0f 95 c2 e8 ?? ?? ?? ?? "
    "48 8b 4c 24 ?? 8b 81 ?? ?? 00 00 83 f8 02"
)
FLY_HANDLER_PATTERN = (
    "48 89 f0 80 be ?? ?? 00 00 00 0f 84 ?? ?? ?? ?? 48 89 c6 "
    "0f b6 80 ?? ?? 00 00 89 c1 80 f1 01 88 8e ?? ?? 00 00"
)
SPAWNPOINT_PATTERN = (
    "48 b8 73 70 61 77 6e 70 6f 69 49 33 06 41 0f b7 4e 08 "
    "48 81 f1 6e 74 00 00 48 09 c1 0f 85 ?? ?? ?? ?? 8b 86 ?? ?? 00 00 "
    "89 86 ?? ?? 00 00 48 8b 86 ?? ?? 00 00 48 89 86 ?? ?? 00 00"
)
COINS_PATTERN = (
    "8b 86 ?? ?? 00 00 39 d0 0f 42 d0 89 c1 29 d1 89 8e ?? ?? 00 00 "
    "89 d7 85 c0 74 ?? 0f 57 d2 f2 48 0f 2a d7 48 8d 0d"
)
TELEPORT_STORES_PATTERN = (
    "f3 44 0f 11 86 ?? ?? 00 00 f3 0f 11 b6 ?? ?? 00 00 f3 0f 11 be ?? ?? 00 00 "
    "f3 44 0f 11 86 ?? ?? 00 00 f3 0f 11 b6 ?? ?? 00 00 f3 0f 11 be ?? ?? 00 00 "
    "48 c7 86 ?? ?? 00 00 00 00 00 00 c7 86 ?? ?? 00 00 00 00 00 00 "
    "c7 86 ?? ?? 00 00 00 00 00 00 48 c7 46 60 00 00 00 00 "
    "48 c7 46 78 00 00 00 00 45 0f 57 c9 44 0f 29 0e"
)
TELEPORT_CLEAR_PATTERN = (
    "48 8d 8e ?? ?? 00 00 48 8d 15 ?? ?? ?? ?? 41 b8 ?? ?? 00 00 "
    "e8 ?? ?? ?? ?? 48 c7 86 ?? ?? 00 00 00 00 00 00 44 0f 11 8e"
)
SPEED_STAT_PATTERN = (
    "f3 0f 58 bc 24 ?? ?? ?? ?? f3 0f 58 bc 24 ?? ?? ?? ?? f3 0f 58 fe "
    "f3 0f 10 05 ?? ?? ?? ?? f3 0f 5f c7 f3 0f 10 0d ?? ?? ?? ?? "
    "f3 0f 5d c8 f3 0f 11 8e ?? ?? 00 00"
)
BLOCK_AIR_PATTERN = (
    "48 8d 0d ?? ?? ?? ?? 48 89 08 48 c7 40 08 03 00 00 00 "
    "48 8d 0d ?? ?? ?? ?? 48 89 48 10 48 c7 40 18 03 00 00 00 "
    "66 0f ef c0 f3 0f 7f 40 20 f3 0f 7f 40 2d"
)
BLOCK_STOP_PATTERN = (
    "e8 ?? ?? ?? ?? 48 8b 84 24 90 06 00 00 48 89 84 24 a0 00 00 00 "
    "48 8b 84 24 b8 00 00 00 48 8b 00 48 8b 30 48 8d 05"
)


def _string_xref_sites(img, text, what):
    occurrences = img.find_ascii(text)
    if len(occurrences) != 1:
        raise HarvestError(f"{what}: expected one literal, found {len(occurrences)}")
    sites = img.xrefs_to(occurrences[0])
    if not sites:
        raise HarvestError(f"{what}: no code xref found")
    return occurrences[0], sites


def _string_xref_site(img, text, what):
    occurrence, sites = _string_xref_sites(img, text, what)
    if len(sites) != 1:
        raise HarvestError(f"{what}: expected one xref, found {len(sites)}")
    return occurrence, sites[0]


def _creative_gates(img, function_start, function_end, item_arm):
    """Return the branch sites that all jump to the creative refusal block."""
    try:
        import capstone
    except ImportError as exc:
        raise HarvestError("capstone is required to enumerate creative-inventory gates") from exc
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    raw = img.read_va(function_start, function_end - function_start)
    branches = []
    for ins in md.disasm(raw, function_start):
        if ins.group(capstone.CS_GRP_JUMP) and ins.operands:
            op = ins.operands[0]
            if op.type == capstone.x86.X86_OP_IMM:
                target = op.imm
                if function_start <= ins.address < item_arm and function_start <= target < function_end:
                    branches.append((ins.address, target))
    counts = {}
    for _site, target in branches:
        counts[target] = counts.get(target, 0) + 1
    if not counts:
        raise HarvestError("creative-inventory gates: no local branches found")
    target, count = max(counts.items(), key=lambda item: (item[1], -item[0]))
    if count < 8:
        raise HarvestError(f"creative-inventory gates: refusal block only has {count} incoming branches")
    sites = sorted(site for site, tgt in branches if tgt == target)
    return sites, target, count


def harvest(data):
    h = Harvester(data)
    img = h.img

    def E(name):
        return EXPECTED_1207.get(name)

    # --- section caves used by all clientside packages ---------------------
    for sec_name in (".text", ".data", ".rdata", ".pdata", ".xdata", ".idata", ".tls"):
        sec = img.section(sec_name)
        key = f"cave.{sec_name[1:]}"
        h.set(key, sec.cave_va, E(key), f"{sec_name} VA + VirtualSize")
        h.set(key + ".spare", sec.cave_spare, E(key + ".spare"), f"{sec_name} raw size - VirtualSize")

    # --- chat submit path cluster -----------------------------------------
    m = img.find_one_pattern(CHAT_CLUSTER_PATTERN, what="chat submit cluster")
    h.set("chat.slash_hook", m, E("chat.slash_hook"), "chat submit cluster pattern")
    h.set("field.connection_state", img.i32(m + 10), E("field.connection_state"),
          "cmp dword [client+disp], -1 in chat cluster")
    h.set("chat.tp_hook", m + 8, E("chat.tp_hook"), "chat cluster +8")
    h.set("chat.tp_offline", img.jump_target(m + 15), E("chat.tp_offline"), "je target at tp hook")
    h.set("chat.tp_connected", m + 21, E("chat.tp_connected"), "chat cluster +0x15")
    h.set("chat.god_hook", m + 21, E("chat.god_hook"), "chat cluster +0x15")
    h.set("chat.speed_hook", m + 26, E("chat.speed_hook"), "chat cluster +0x1a")
    h.set("chat.summon_dot_hook", m + 35, E("chat.summon_dot_hook"), "chat cluster +0x23")
    h.set("chat.summon_dot_resume", m + 46, E("chat.summon_dot_resume"), "chat cluster +0x2e")
    h.set("chat.formatter", _call_target(img, m + 41), E("chat.formatter"),
          "call target in plain-chat path")
    h.set("chat.epilogue", img.jump_target(m + 49), E("chat.epilogue"), "je target after formatter")
    slash_target = img.jump_target(m + 29)
    h.set("chat.slash_target", slash_target, E("chat.slash_target"), "je target for '/' input")
    if img.read_va(slash_target, 5) != bytes.fromhex("488b4c2468"):
        raise HarvestError("slash dispatch target does not start with mov rcx,[rsp+0x68]")
    dispatcher = _call_target(img, slash_target + 11)
    h.set("dispatcher.entry", dispatcher, E("dispatcher.entry"),
          "call target from slash dispatch target")
    h.set("chat.epilogue", _jmp_target(img, slash_target + 16), E("chat.epilogue"),
          "jmp target after dispatcher call")
    fn = img.function_of(dispatcher)
    if fn is None:
        raise HarvestError("dispatcher entry is not inside a .pdata function")
    d_start, d_end = fn

    # --- dispatcher-internal route and command gates ----------------------
    v = img.find_one_pattern(V_ROUTE_PATTERN, start=d_start, end=d_end, what="v route")
    h.set("dispatcher.v_hook", v, E("dispatcher.v_hook"), "v-route pattern in dispatcher")
    h.set("dispatcher.v_offline", img.jump_target(v + 7), E("dispatcher.v_offline"), "je target at v hook")
    h.set("dispatcher.v_connected", v + 13, E("dispatcher.v_connected"), "v-route pattern +0x0d")

    op = img.find_one_pattern(OPERATOR_GATES_PATTERN, start=d_start, end=d_end, what="operator gates")
    h.set("unlock.operator_block_creative", op + 10, E("unlock.operator_block_creative"),
          "jne after cmp cl,1 in operator block")
    h.set("field.creative_mode", img.i32(op + 3), E("field.creative_mode"),
          "movzx byte [client+disp] in operator gate")
    h.set("unlock.operator_block_flag", op + 19, E("unlock.operator_block_flag"),
          "je after operator flag compare")
    h.set("field.operator_flag", img.i32(op + 14), E("field.operator_flag"),
          "cmp byte [client+disp],0 in operator gate")

    dn = img.find_one_pattern(DAY_NIGHT_PATTERN, start=d_start, end=d_end, what="day/night gate")
    h.set("unlock.day_night_creative", dn + 12, E("unlock.day_night_creative"),
          "je after creative flag compare for /day,/night")
    h.set("field.creative_mode", img.i32(dn + 7), E("field.creative_mode"),
          "cmp byte [client+disp],1 for /day,/night")

    tw = img.find_one_pattern(TIME_WEATHER_PATTERN, start=d_start, end=d_end, what="time/weather gates")
    h.set("unlock.time_weather_mode", tw + 12, E("unlock.time_weather_mode"),
          "je after creative flag compare for /time,/weather")
    h.set("unlock.time_weather_permission", tw + 26, E("unlock.time_weather_permission"),
          "jne after permission byte compare for /time,/weather")
    h.set("field.creative_mode", img.i32(tw + 7), E("field.creative_mode"),
          "cmp byte [client+disp],0 for /time,/weather")
    h.set("field.time_permission", img.i32(tw + 21), E("field.time_permission"),
          "cmp byte [client+disp],1 for /time,/weather")

    vm = img.find_one_pattern(VISIT_MIRROR_PATTERN, start=d_start, end=d_end, what="visit mirror gate")
    h.set("unlock.visit_mirror", vm + 32, E("unlock.visit_mirror"),
          "je after mirror compare in /visit arm")
    h.set("field.mirror_capability", img.i32(vm + 27), E("field.mirror_capability"),
          "cmp byte [client+disp],0 in /visit arm")

    ltd = img.find_one_pattern(LOCAL_TEST_DISPATCH_PATTERN, start=d_start, end=d_end,
                               what="test-realm local dispatch gate")
    h.set("unlock.local_dispatch_in_test_realm", ltd + 7, E("unlock.local_dispatch_in_test_realm"),
          "je after test-realm predicate call")

    hm = img.find_one_pattern(HOME_MIRROR_PATTERN, start=d_start, end=d_end, what="home mirror gate")
    h.set("tpa.home_mirror_gate", hm + 7, E("tpa.home_mirror_gate"),
          "je after home mirror-state compare")
    h.set("field.home_mirror_state", img.i32(hm + 2), E("field.home_mirror_state"),
          "cmp dword [client+disp],1 in /home gate")

    sh = img.find_one_pattern(SUMMON_HOOK_PATTERN, start=d_start, end=d_end, what="summon hook")
    h.set("summon.hook", sh + 40, E("summon.hook"), "jne after /friend,/unmute comparisons")

    ep = img.find_one_pattern(EPILOGUE_PATTERN, start=d_start, end=d_end, what="dispatcher epilogue")
    h.set("dispatcher.epilogue", ep, E("dispatcher.epilogue"), "dispatcher epilogue pattern")
    h.set("dispatcher.v_done", img.jump_target(ep + 43), E("dispatcher.v_done"),
          "je target in dispatcher epilogue")

    # --- tpa / visit / friends gates --------------------------------------
    tpa_msg_va, tpa_xref = _string_xref_site(img, "Teleport requests need a Magic Mirror on this server.",
                                             "tpa magic-mirror message")
    h.set("tpa.handler", img.function_start(tpa_xref, "tpa handler"), E("tpa.handler"),
          "function containing magic-mirror message xref")
    tpa_arm = img.find_one_pattern(TPA_ARM_PATTERN, start=d_start, end=d_end, what="tpa dispatcher arm")
    tpa_handler_call = _call_target(img, tpa_arm + 34)
    h.set("tpa.handler", tpa_handler_call, E("tpa.handler"), "call target in /tpa dispatcher arm")

    th = img.find_one_pattern(TPA_HANDLER_GATE_PATTERN, start=img.function_start(tpa_handler_call),
                              end=img.function_of(tpa_handler_call)[1], what="tpa handler mirror gate")
    h.set("tpa.handler_mirror_gate", th + 7, E("tpa.handler_mirror_gate"),
          "jne after mirror compare in tpa handler")
    h.set("field.mirror_capability", img.i32(th + 2), E("field.mirror_capability"),
          "cmp byte [client+disp],0 in tpa handler")
    thf = img.function_of(th)
    to = img.find_one_pattern(TPA_OFFLINE_PATTERN, start=thf[0], end=thf[1], what="tpa offline branch gate")
    h.set("tpa.handler_offline_branch_gate", to + 7, E("tpa.handler_offline_branch_gate"),
          "je after mirror compare in tpa offline branch")

    tsg = img.find_one_pattern(TPA_SEND_GATE_PATTERN, what="tpa send-helper mirror gate")
    h.set("tpa.send_helper_mirror_gate", tsg + 7, E("tpa.send_helper_mirror_gate"),
          "jne after mirror compare in tpa send helper")
    h.set("tpa.send_helper", img.function_start(tsg, "tpa send helper"), E("tpa.send_helper"),
          "function containing tpa send-helper gate")

    vh = img.find_one_pattern(VISIT_HELPER_GATE_PATTERN, what="visit helper mirror gate")
    h.set("visit.helper_mirror_gate", vh, E("visit.helper_mirror_gate"),
          "cmp byte [client+disp],1 ; jne in visit helper")
    h.set("field.mirror_capability", img.i32(vh + 2), E("field.mirror_capability"),
          "cmp byte [client+disp],1 in visit helper")
    h.set("visit.helper", img.function_start(vh, "visit helper"), E("visit.helper"),
          "function containing visit-helper gate")

    ff = img.find_one_pattern(FRIENDS_FLAG_PATTERN, what="friends panel mirror flag")
    h.set("friends.panel_flag", ff, E("friends.panel_flag"), "movzx byte [client+disp] in friends panel")
    h.set("field.mirror_capability", img.i32(ff + 3), E("field.mirror_capability"),
          "movzx byte [client+disp] in friends panel")
    fg = img.find_one_pattern(FRIENDS_GATE_PATTERN, what="friends panel mirror gate")
    h.set("friends.panel_gate", fg, E("friends.panel_gate"),
          "cmp byte [client+disp],0 in friends panel")
    h.set("field.mirror_capability", img.i32(fg + 2), E("field.mirror_capability"),
          "cmp byte [client+disp],0 in friends panel")

    # --- test realm / time -------------------------------------------------
    tr = img.find_one_pattern(TEST_REALM_GATE_PATTERN, what="test-realm owner gate")
    h.set("test_realm.owner_gate", tr + 7, E("test_realm.owner_gate"), "je after owner byte compare")
    h.set("test_realm.function", img.function_start(tr, "test realm function"), E("test_realm.function"),
          "function containing test-realm owner gate")
    h.set("field.test_owner", img.i32(tr + 2), E("field.test_owner"),
          "cmp byte [client+disp],0 in test-realm gate")

    tc = img.find_one_pattern(TIME_CALL_PATTERN, start=d_start, end=d_end, what="/time call in dispatcher")
    time_set_fn = _call_target(img, tc + 28)
    h.set("time.set_function", time_set_fn, E("time.set_function"), "call target in /time dispatcher arm")
    tf = img.function_of(time_set_fn)
    ts = img.find_one_pattern(TIME_SET_GATE_PATTERN, start=tf[0], end=tf[1], what="/time set permission gate")
    h.set("unlock.time_set_permission", ts + 3, E("unlock.time_set_permission"),
          "je after test dil,dil in /time set function")

    # --- creative inventory ------------------------------------------------
    ci_msg_va, ci_xrefs = _string_xref_sites(img, "Live creative inventory is unavailable right now.",
                                             "creative inventory unavailable message")
    ci_functions = {img.function_start(site, "creative inventory function") for site in ci_xrefs}
    if len(ci_functions) != 1:
        raise HarvestError(f"creative inventory message xrefs span functions: {sorted(ci_functions)}")
    h.set("creative_inventory.function", ci_functions.pop(),
          E("creative_inventory.function"), "function containing unavailable-message xref")
    cl = img.find_one_pattern(CREATIVE_LOOKUP_PATTERN, what="creative inventory item lookup")
    h.set("creative_inventory.item_arm", cl, E("creative_inventory.item_arm"), "item lookup pattern")
    h.set("creative_inventory.item_table", cl + 23 + img.i32(cl + 19), E("creative_inventory.item_table"),
          "lea rcx,[rip+disp] target in item lookup")
    h.set("creative_inventory.give_arm", cl + 32, E("creative_inventory.give_arm"),
          "instruction after jmp rax in item lookup")
    h.set("creative_inventory.deny_arm", img.jump_target(cl + 10), E("creative_inventory.deny_arm"),
          "ja target in item lookup")
    count_imm = img.u32(cl + 6)
    h.set("creative_inventory.item_count", count_imm + 1, E("creative_inventory.item_count"),
          "cmp eax, imm ; count = imm + 1 in item lookup")
    cif = img.function_of(cl)
    if cif is None:
        raise HarvestError("creative inventory item lookup is outside .pdata")
    gates, refusal, gate_count = _creative_gates(img, cif[0], cif[1], cl)
    h.set("creative_inventory.gates", gates, E("creative_inventory.gates"),
          f"conditional branches to refusal block {refusal:#x} ({gate_count} sites)")
    clt = img.find_one_pattern(CREATIVE_LATCH_PATTERN, what="creative inventory operator latch")
    h.set("field.operator_latch", img.i32(clt + 2), E("field.operator_latch"),
          "cmp byte [client+disp],0 before item lookup")

    # --- local handlers ----------------------------------------------------
    pair = img.find_one_pattern(TP_SUMMON_PAIR_PATTERN, start=d_start, end=d_end,
                                what="/tp and /summon handler call pair")
    teleport = _call_target(img, pair + 3)
    summon_handler = _call_target(img, pair + 16)
    h.set("tp.teleport_routine", teleport, E("tp.teleport_routine"),
          "call target for coordinate teleport in dispatcher")
    h.set("summon.handler", summon_handler, E("summon.handler"),
          "call target for /summon in dispatcher")

    hh = img.find_one_pattern(HEAL_HANDLER_PATTERN, start=d_start, end=d_end, what="heal handler")
    health_a = img.i32(hh + 3)
    health_b = img.i32(hh + 20)
    if health_a != health_b:
        raise HarvestError(f"heal handler health offsets disagree: {health_a:#x} vs {health_b:#x}")
    h.set("field.health", health_a, E("field.health"), "mov [client+disp],eax in /heal handler")
    h.set("heal.max_health", _call_target(img, hh + 7), E("heal.max_health"),
          "call target inside /heal handler")

    gd = img.find_one_pattern(GOD_DAMAGE_PATTERN, what="god-mode damage function")
    damage_hook = img.function_start(gd, "damage function")
    h.set("god.damage_hook", damage_hook, E("god.damage_hook"),
          "function containing damage function signature")
    h.set("god.damage_resume", damage_hook + 6, E("god.damage_resume"),
          "first three pushes overwritten by damage hook")

    ms = img.find_one_pattern(MODE_APPLY_SPECTATOR_PATTERN, what="game mode spectator state")
    h.set("field.spectator", img.i32(ms + 3), E("field.spectator"),
          "sete byte [client+disp] in game-mode state applier")
    h.set("slash.mode_apply", _call_target(img, ms + 16), E("slash.mode_apply"),
          "call target after spectator update")
    health_c = img.i32(ms + 28)
    if health_c != health_a:
        raise HarvestError(f"game-mode health offset differs from /heal offset: {health_c:#x} vs {health_a:#x}")

    fh = img.find_one_pattern(FLY_HANDLER_PATTERN, start=d_start, end=d_end, what="fly handler")
    h.set("field.fly_capability", img.i32(fh + 5), E("field.fly_capability"),
          "cmp byte [client+disp],0 in fly handler")
    toggle_a = img.i32(fh + 22)
    toggle_b = img.i32(fh + 33)
    if toggle_a != toggle_b:
        raise HarvestError(f"fly toggle offsets disagree: {toggle_a:#x} vs {toggle_b:#x}")
    h.set("field.fly_toggle", toggle_a, E("field.fly_toggle"), "xor/load/store in fly handler")

    sp = img.find_one_pattern(SPAWNPOINT_PATTERN, what="/spawnpoint handler")
    position_z = img.i32(sp + 36)
    spawn_z = img.i32(sp + 42)
    position_base = img.i32(sp + 49)
    spawn_base = img.i32(sp + 56)
    if position_z != position_base + 8:
        raise HarvestError("spawnpoint handler position fields are not contiguous")
    if spawn_z != spawn_base + 8:
        raise HarvestError("spawnpoint handler spawn fields are not contiguous")
    h.set("field.position", position_base, E("field.position"),
          "qword load [client+disp] in /spawnpoint handler")
    h.set("field.spawn_point", spawn_base, E("field.spawn_point"),
          "qword store [client+disp] in /spawnpoint handler")

    coins = img.find_one_pattern(COINS_PATTERN, what="coins update path")
    coins_a = img.i32(coins + 2)
    coins_b = img.i32(coins + 17)
    if coins_a != coins_b:
        raise HarvestError(f"coin offsets disagree: {coins_a:#x} vs {coins_b:#x}")
    h.set("field.coins", coins_a, E("field.coins"), "coin subtract sequence in shop purchase path")

    tps = img.find_one_pattern(TELEPORT_STORES_PATTERN, what="teleport position stores")
    pos = img.i32(tps + 5)
    prev = img.i32(tps + 30)
    vel = img.i32(tps + 53)
    if img.i32(tps + 13) != pos + 4 or img.i32(tps + 21) != pos + 8:
        raise HarvestError("teleport position fields are not contiguous")
    if img.i32(tps + 38) != prev + 4 or img.i32(tps + 46) != prev + 8:
        raise HarvestError("teleport previous-position fields are not contiguous")
    h.set("field.position", pos, E("field.position"), "movss stores in coordinate teleport routine")
    h.set("field.prev_position", prev, E("field.prev_position"),
          "second movss store group in coordinate teleport routine")
    h.set("field.velocity", vel, E("field.velocity"), "zeroed qword store in teleport routine")

    tcl = img.find_one_pattern(TELEPORT_CLEAR_PATTERN, what="teleport state clear")
    h.set("field.cleared_state_offset", img.i32(tcl + 3), E("field.cleared_state_offset"),
          "lea rcx,[client+disp] before state clear memcpy")
    h.set("field.cleared_state_length", img.u32(tcl + 16), E("field.cleared_state_length"),
          "mov r8d,imm before state clear memcpy")

    # --- speed stat hook ---------------------------------------------------
    st = img.find_one_pattern(SPEED_STAT_PATTERN, what="speed stat recompute sequence")
    h.set("field.speed_stat", img.i32(st + 50), E("field.speed_stat"),
          "movss [client+disp],xmm1 in speed stat store")
    h.set("speed.stat_hook", st + 46, E("speed.stat_hook"), "speed stat store instruction")
    h.set("speed.stat_resume", st + 54, E("speed.stat_resume"), "instruction after speed stat store")

    # --- unavailable emitter and printer ----------------------------------
    unavail_va, emitter = _string_xref_site(img, "That command is unavailable in this session.",
                                            "unavailable-command message")
    h.set("chat.unavailable_emitter", emitter, E("chat.unavailable_emitter"),
          "xref to unavailable-command message")
    call_sites = [emitter + off for off in range(7, 40)
                  if img.u8(emitter + off) == 0xE8
                  and img.function_of(img.jump_target(emitter + off)) is not None
                  and img.jump_target(emitter + off) == img.function_of(img.jump_target(emitter + off))[0]]
    if len(call_sites) != 1:
        raise HarvestError(f"unavailable emitter: expected one call to a function entry, found {len(call_sites)}")
    h.set("chat.printer", _call_target(img, call_sites[0]), E("chat.printer"),
          "call target inside unavailable-command emitter")

    # --- v-trigger send function ------------------------------------------
    send = img.find_one_pattern(SEND_FUNC_PATTERN, what="client message send function")
    h.set("v.send", send, E("v.send"), "send-function prologue pattern")

    # --- command and entity string tables ---------------------------------
    def is_help(entries):
        if len(entries) < 20 or len(entries) % 2:
            return False
        if not entries[0].startswith("/help"):
            return False
        return all(entries[i].startswith("/") and entries[i + 1]
                   for i in range(0, len(entries), 2))

    help_hits = sorted(img.find_string_tables(is_help, "help table"), key=lambda t: t["va"])
    h.add_table("help", help_hits[0], count=len(help_hits[0]["entries"]) // 2,
                expected_va=E("table.help"))
    h.set("table.help.count", len(help_hits[0]["entries"]) // 2, E("table.help.count"),
          "help table pairs")
    if len(help_hits) >= 2:
        h.add_table("help_duplicate", help_hits[1], count=len(help_hits[1]["entries"]) // 2,
                    expected_va=E("table.help_duplicate"))
    help_refs = img.xrefs_to(help_hits[0]["va"])
    if help_refs:
        h.set("command.help_handler", img.function_start(help_refs[0], "help handler"),
              E("command.help_handler"), "function containing help-table xref")

    def is_multiplayer(entries):
        return (len(entries) == 13
                and all(re.fullmatch(r"/[a-z]+", value) for value in entries)
                and {"/help", "/leaderboard", "/tpaccept", "/clearchat"}.issubset(entries))

    mp_hits = sorted(img.find_string_tables(is_multiplayer, "multiplayer table"), key=lambda t: t["va"])
    h.add_table("multiplayer", mp_hits[0], count=len(mp_hits[0]["entries"]),
                expected_va=E("table.multiplayer"))
    h.set("table.multiplayer.count", len(mp_hits[0]["entries"]), E("table.multiplayer.count"),
          "multiplayer table entries")

    clear_hits = img.find_bytes(b"/clearchat\0", ".rdata")
    if len(clear_hits) != 1:
        raise HarvestError(f"standalone /clearchat string: expected 1, found {len(clear_hits)}")
    h.set("slash.clearchat_string", clear_hits[0], E("slash.clearchat_string"),
          "standalone NUL-terminated /clearchat literal in .rdata")

    def is_summon(entries):
        return (len(entries) == 36
                and all(re.fullmatch(r"[a-z0-9_]+", value) for value in entries)
                and {"pig", "skeleton", "sneak_chest", "lurker", "item"}.issubset(entries))

    summon_hits = sorted(img.find_string_tables(is_summon, "summon table"), key=lambda t: t["va"])
    if len(summon_hits) < 2:
        raise HarvestError(f"summon table: expected primary and duplicate, found {len(summon_hits)}")
    h.add_table("summon", summon_hits[0], count=len(summon_hits[0]["entries"]),
                expected_va=E("table.summon"))
    h.add_table("summon_duplicate", summon_hits[1], count=len(summon_hits[1]["entries"]),
                expected_va=E("table.summon_duplicate"))
    h.set("table.summon.count", len(summon_hits[0]["entries"]), E("table.summon.count"),
          "summon completion table entries")

    def is_death(entries):
        return (len(entries) == 42
                and all(re.fullmatch(r"[a-z0-9_]+", value) for value in entries)
                and {"goblin_mage", "boomkeg", "water_curse", "unknown"}.issubset(entries))

    death_hits = img.find_string_tables(is_death, "death-cause table")
    if len(death_hits) != 1:
        raise HarvestError(f"death-cause table: expected 1, found {len(death_hits)}")
    h.add_table("death_cause", death_hits[0], count=len(death_hits[0]["entries"]),
                expected_va=E("table.death_cause"))
    h.set("table.death_cause.count", len(death_hits[0]["entries"]), E("table.death_cause.count"),
          "death-cause table entries")

    def is_models(entries):
        return (len(entries) == 161
                and all(re.fullmatch(r"[a-z0-9_]+", value) for value in entries)
                and {"player", "christmas_tree_lights_off", "wind_chime", "lantern_off"}.issubset(entries))

    model_hits = img.find_string_tables(is_models, "model-key table")
    if len(model_hits) != 1:
        raise HarvestError(f"model-key table: expected 1, found {len(model_hits)}")
    h.add_table("model_keys", model_hits[0], count=len(model_hits[0]["entries"]),
                expected_va=E("table.model_keys"))
    h.set("table.model_keys.count", len(model_hits[0]["entries"]), E("table.model_keys.count"),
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
    h.set("table.mob_rules.count", len(mob_hits[0]["entries"]), E("table.mob_rules.count"),
          "MobRules field entries")

    item_marker = img.find_bytes(b"stickStickcoalCoalappleApple", ".rdata")
    if len(item_marker) != 1:
        raise HarvestError(f"item name table marker: expected 1, found {len(item_marker)}")
    h.set("table.item_names", item_marker[0], E("table.item_names"),
          "item name/token literal marker")

    item_msg_va, item_xref = _string_xref_site(img, "item ids out of order", "item registry assertion")
    item_fn = img.function_of(item_xref)
    if item_fn is None:
        raise HarvestError("item registry assertion is outside .pdata")
    h.set("item.registry_init_start", item_fn[0], E("item.registry_init_start"),
          "function containing 'item ids out of order' xref")
    h.set("item.registry_init_end", item_fn[1], E("item.registry_init_end"),
          "end of item registry initializer from .pdata")

    # --- block registry constructor anchors -------------------------------
    air = img.find_one_pattern(BLOCK_AIR_PATTERN, what="block constructor air/Air record")
    h.set("block.constructor_start", img.function_start(air, "block constructor"), E("block.constructor_start"),
          "function containing initial air/Air record builder")
    h.set("block.constructor_stop", img.find_one_pattern(BLOCK_STOP_PATTERN, what="block constructor stop"),
          E("block.constructor_stop"), "call before block name-to-index map construction")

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
        suffix = "" if status == "OK" else f"  (expected 1207 {exp})"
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
    if not builds:
        return None
    return builds[-1] / "Pebble" / "Pebble.exe"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--exe", type=Path, default=find_latest_exe(),
                        help="Pebble.exe to inspect (default: latest %%APPDATA%% update or PEBBLE_EXE)")
    parser.add_argument("--json", type=Path, help="write the complete harvest report as JSON")
    parser.add_argument("--verify-1207", action="store_true",
                        help="fail unless every anchor matches the 2026121207 reference value")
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
    if args.verify_1207:
        if h.sha256 != BUILD_1207_SHA256:
            print(f"not the 2026121207 build: {h.sha256}", file=sys.stderr)
            return 1
        changed = [name for name, a in h.anchors.items() if a["status"] != "ok"]
        if changed:
            print("anchors differ from 2026121207: " + ", ".join(changed), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

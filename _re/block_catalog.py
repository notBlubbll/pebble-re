"""Static, read-only block evidence for the pinned Pebble 2026121207 build.

This module never runs the game and never reads game assets.  It verifies a few
machine-checkable facts about block IDs and prints them as text:

* the packed block-state encoding  state = (block_id << 6) | data
* the block registry globals used by the state -> block-definition lookup
* the clear/air state written by the block removal path
* the literal name pool in .rdata and every absolute pointer into it

The registry globals are zero-filled in the file and filled at run time. This
limited static checker does not reconstruct its constructor or enumerate its
entries; see block_constructor_probe.py for a separate bounded reconstruction.

Usage:
    python _re/block_catalog.py --exe PATH
"""
import argparse
import hashlib
import os
import struct
import sys

BUILD = "2026121207"
BUILD_SHA256 = "8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610"
IMAGE_BASE = 0x140000000

NAME_POOL_MARKER = b"airAirstoneStonecobbleCobblestone"
NAME_POOL_LEN = 709

STATE_DECODE_SITES = (0x1403471BB, 0x1403471BF)
REGISTRY_ACCESS_SITES = (0x14034724B, 0x140347252)
REGISTRY_ENTRIES_VA = 0x141E82EB0
REGISTRY_COUNT_VA = 0x141E82EB8
REGISTRY_GUARD_VA = 0x141E83138

AIR_CLEAR_SITES = (0x14025A552, 0x14025A5B9)
BED_STATE_SITES = (0x1402DFC82, 0x1402DFCD2, 0x1402DFCEC, 0x1402DFD13)


class BuildError(RuntimeError):
    """The input is not the pinned build or a required dependency is missing."""


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def check_build(data, expected=BUILD_SHA256):
    """True only for the pinned 2026121207 binary."""
    return sha256_hex(data).lower() == expected.lower()


def pe_sections(data):
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    image_base = struct.unpack_from("<Q", data, pe + 24 + 24)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    so = pe + 24 + optsz
    secs = []
    for _ in range(nsec):
        name = data[so:so + 8].rstrip(b"\0").decode()
        vs, va, rs, rp = struct.unpack_from("<IIII", data, so + 8)
        secs.append((name, va, vs, rp, rs))
        so += 40
    return image_base, secs


def section(secs, name):
    for sec in secs:
        if sec[0] == name:
            return sec
    raise KeyError(name)


def va_to_off(image_base, secs, va):
    for _name, sva, vs, rp, rs in secs:
        if sva <= va - image_base < sva + max(vs, rs):
            return rp + va - image_base - sva
    return None


def read_va(data, image_base, secs, va, size):
    off = va_to_off(image_base, secs, va)
    if off is None or size < 0 or off + size > len(data):
        raise BuildError("address %#x length %d is not file-backed" % (va, size))
    return data[off:off + size]


def cstr(data, image_base, secs, va, limit=100000):
    out = read_va(data, image_base, secs, va, limit)
    end = out.find(b"\0")
    if end < 0:
        raise BuildError("unterminated string at %#x" % va)
    return out[:end]


def _capstone():
    try:
        import capstone
    except ImportError as exc:
        raise BuildError("capstone is required for instruction checks") from exc
    return capstone


def disasm_at(data, image_base, secs, va, count=1):
    """Disassemble exactly at va and return [(address, mnemonic, op_str)]."""
    capstone = _capstone()
    text = section(secs, ".text")
    off = va_to_off(image_base, secs, va)
    if off is None:
        raise BuildError("address %#x is not in .text" % va)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    code = data[off:off + 15 * count + 15]
    out = []
    for ins in md.disasm(code, va):
        out.append((ins.address, ins.mnemonic, ins.op_str))
        if len(out) == count:
            break
    if len(out) != count:
        raise BuildError("could not decode %d instruction(s) at %#x" % (count, va))
    return out


def disasm_text(data, image_base, secs, va, count=1):
    return ["%#x: %s %s" % row for row in disasm_at(data, image_base, secs, va, count)]


def find_name_pool(data, image_base, secs):
    """Locate the merged block/pouch name literal in .rdata."""
    off = data.find(NAME_POOL_MARKER)
    if off < 0:
        raise BuildError("block name pool marker not found")
    va = None
    for _name, sva, vs, rp, rs in secs:
        if rp <= off < rp + rs:
            va = image_base + sva + off - rp
            break
    if va is None:
        raise BuildError("name pool is outside the section map")
    text = cstr(data, image_base, secs, va)
    if len(text) != NAME_POOL_LEN:
        raise BuildError("name pool length changed: %d != %d" % (len(text), NAME_POOL_LEN))
    return va, text


def name_pool_references(data, image_base, secs, pool_va, pool_len):
    """Every absolute (ptr, len) pair in file-backed sections pointing into the pool."""
    refs = []
    lo, hi = pool_va, pool_va + pool_len
    for secname, sva, vs, rp, rs in secs:
        if secname not in (".rdata", ".data"):
            continue
        for off in range(rp, rp + rs - 16, 8):
            ptr, size = struct.unpack_from("<QQ", data, off)
            if lo <= ptr < hi and 0 < size < 100:
                refs.append((image_base + sva + off - rp, ptr, size,
                             read_va(data, image_base, secs, ptr, size)))
    return refs


def verify_state_encoding(data, image_base, secs):
    want = [(0x1403471BB, "and", "r9d, 0x3f"), (0x1403471BF, "shr", "r10d, 6")]
    got = disasm_at(data, image_base, secs, 0x1403471BB, 2)
    for (addr, mnem, ops), (waddr, wmnem, wops) in zip(got, want):
        if (addr, mnem, ops) != (waddr, wmnem, wops):
            raise BuildError("state decode changed at %#x: %s %s" % (addr, mnem, ops))
    return ["%#x: %s %s" % row for row in got]


def _rip_targets(data, image_base, secs, va, count):
    capstone = _capstone()
    text = section(secs, ".text")
    off = va_to_off(image_base, secs, va)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    targets = []
    for ins in md.disasm(data[off:off + 15 * count + 15], va):
        for op in ins.operands:
            if op.type == capstone.x86_const.X86_OP_MEM and ins.reg_name(op.mem.base) == "rip":
                targets.append(ins.address + ins.size + op.mem.disp)
        if len(targets) >= count:
            break
    return targets


def verify_registry_access(data, image_base, secs):
    rows = disasm_at(data, image_base, secs, REGISTRY_ACCESS_SITES[0], 2)
    targets = _rip_targets(data, image_base, secs, REGISTRY_ACCESS_SITES[0], 2)
    if targets != [REGISTRY_ENTRIES_VA, REGISTRY_COUNT_VA]:
        raise BuildError("registry globals changed: %s" % [hex(t) for t in targets])
    return ["%#x: %s %s ; -> %#x" % (row + (target,))
            for row, target in zip(rows, targets)]


def verify_air_clear(data, image_base, secs):
    lines = disasm_text(data, image_base, secs, 0x14025A53B, 3)
    ins = disasm_at(data, image_base, secs, 0x14025A53B, 3)
    if [(m, o) for _a, m, o in ins] != [("and", "eax, 0xffc0"), ("cmp", "eax, 0x1d80"),
                                       ("jne", "0x14025a580")]:
        raise BuildError("air/clear mask changed: %s" % lines)
    clears = []
    for va in AIR_CLEAR_SITES:
        row = disasm_at(data, image_base, secs, va, 1)[0]
        if (row[1], row[2]) != ("xor", "r8d, r8d"):
            raise BuildError("expected a zero state write at %#x, got %s %s" % (va, row[1], row[2]))
        clears.append("%#x: %s %s" % row)
    return lines + clears


def verify_bed_states(data, image_base, secs):
    lines = []
    for va in BED_STATE_SITES:
        row = disasm_at(data, image_base, secs, va, 1)[0]
        lines.append("%#x: %s %s" % row)
    words = [row[2] for row in [disasm_at(data, image_base, secs, va, 1)[0] for va in BED_STATE_SITES]]
    if words != ["r8w, 0x180", "r8w, 0x180", "r8w, 0x1d80", "r8w, 0x1d84"]:
        raise BuildError("bed state immediates changed: %s" % words)
    return lines


def file_offset_table(image_base, secs, vas):
    rows = []
    for va in vas:
        off = va_to_off(image_base, secs, va)
        secname = None
        for name, sva, vs, rp, rs in secs:
            if sva <= va - image_base < sva + max(vs, rs):
                secname = name
                break
        rows.append((va, secname, off))
    return rows


def report(exe):
    with open(exe, "rb") as fh:
        data = fh.read()
    if not check_build(data):
        raise BuildError("refusing %s: sha256 %s is not build %s (%s)"
                         % (exe, sha256_hex(data), BUILD, BUILD_SHA256))
    image_base, secs = pe_sections(data)
    pool_va, pool = find_name_pool(data, image_base, secs)
    out = []
    out.append("# pinned build: %s sha256 %s" % (BUILD, sha256_hex(data)))
    out.append("# block name pool: %#x (%d bytes, not an id map)" % (pool_va, len(pool)))
    refs = name_pool_references(data, image_base, secs, pool_va, len(pool))
    out.append("# absolute references into the pool: %d" % len(refs))
    for site, ptr, size, text in refs[:12]:
        out.append("#   %#x -> %#x len %d %r" % (site, ptr, size, text.decode("ascii")))
    out.append("")
    out.append("## packed state encoding")
    out.extend("  " + line for line in verify_state_encoding(data, image_base, secs))
    out.append("## registry globals (runtime-initialised in .data)")
    out.extend("  " + line for line in verify_registry_access(data, image_base, secs))
    out.append("## clear/air state")
    out.extend("  " + line for line in verify_air_clear(data, image_base, secs))
    out.append("## /mirror bed states")
    out.extend("  " + line for line in verify_bed_states(data, image_base, secs))
    out.append("## addresses")
    for va, secname, off in file_offset_table(
            image_base, secs,
            [0x1403471A0, 0x1403471BB, 0x1403471BF, 0x14034724B, 0x140347252,
             0x14025A53B, 0x14025A552, 0x1402DFC82, 0x1402DFCEC, 0x1402DFD13,
             0x1410ADBB2, 0x142206490, 0x141E82EB0, 0x141E82EB8, 0x141E83138]):
        out.append("  %#x  %s  file offset %s" % (va, secname, hex(off) if off is not None else "none"))
    out.append("")
    out.append("# This limited checker does not enumerate block ID -> name pairs.")
    out.append("# See docs/BLOCKS.md for the separate bounded constructor reconstruction.")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    args = ap.parse_args(argv)
    try:
        print(report(args.exe))
    except BuildError as exc:
        sys.exit("error: %s" % exc)
    return 0


if __name__ == "__main__":
    sys.exit(main())

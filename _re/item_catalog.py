"""Derive the item name/token catalogue from the Pebble 2026121207 build.

The client keeps large concatenated string literals of names in .rdata.  The
registry initialiser `sub_1410ad700` references individual tokens with
RIP-relative `lea` instructions, so the referenced offsets give a tokenisation
of the literal without guessing where an id ends and a display name begins.

Five generated blocks are produced:

* `ITEM-CATALOG` - `display name <- lowercase token(s)`.  This is a
   tokenisation, not an item list. A group with more than one lowercase token,
   or a detected merged display name, is marked ambiguous and never gets a slot
   or a numeric id assigned. The merge detection is heuristic and can miss cases.
* `NUMERIC-IDS` - named records with an explicitly stored low u16 at +0x28 and
  exact-length id and display strings, including reviewed loop models.
* `MATERIAL-IDS`, `EMPTY-IDS`, and `BLANK-DISPLAY-IDS` - modeled material
  iterations and records with empty string fields. These are conservative
  static analyses, not runtime verification or a complete item list.

Build pinning: all modes refuse a binary whose SHA256 is not the 2026121207
hash. Capstone is required for `--check` and `--update`; without it those modes
fail closed instead of writing an incomplete numeric block.

Usage:
    python _re/item_catalog.py --exe PATH
    python _re/item_catalog.py --exe PATH --check
    python _re/item_catalog.py --exe PATH --update docs/src/items/ITEMS.md

`--update` replaces the marked blocks in the given file and leaves everything
outside the markers untouched.
"""
import argparse
import hashlib
import os
import re
import struct
import sys

try:
    import capstone
except ImportError:  # the token catalogue still works; numeric ids fail closed
    capstone = None

DEFAULT_ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")

BUILD = "2026121207"
BUILD_SHA256 = "8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610"
EXPECTED_DIRECT_RECORDS = 178

# sub_1410ad700 is the registry initialiser in build 2026121207.  The bounds
# come from .pdata and are only used to restrict the byte scan.
INIT_START = 0x1410AD700
INIT_END = 0x1410B94AA
TABLE_LEN = 0x1730

# Separately reviewed static evidence, not output of numeric_candidates().
# The /home item-count check corroborates the record; see docs/src/items/ITEMS.md §2.5.3.
REVIEWED_ITEM_HINTS = {"magic_mirror": 500}

GARBAGE_NAMES = {"IX B", "aX B"}
CONNECTORS = {"of", "in", "a", "the", "and", "or", "on", "with", "to", "for", "from", "by"}

_GPR_RE = re.compile(r"^(r[a-z0-9]{1,4}|e[a-z]{2}|[abcd][xlh]|[sd]il|[sb]pl)$")
_ALIAS = {
    "eax": "rax", "ebx": "rbx", "ecx": "rcx", "edx": "rdx", "esi": "rsi", "edi": "rdi",
    "ebp": "rbp", "esp": "rsp",
    "ax": "rax", "bx": "rbx", "cx": "rcx", "dx": "rdx",
    "al": "rax", "ah": "rax", "bl": "rbx", "bh": "rbx", "cl": "rcx", "ch": "rcx",
    "dl": "rdx", "dh": "rdx", "sil": "rsi", "dil": "rdi", "bpl": "rbp", "spl": "rsp",
}


def canon_reg(reg):
    """Canonical 64-bit name for a GPR spelling (r14d -> r14, eax -> rax)."""
    if reg in _ALIAS:
        return _ALIAS[reg]
    m = re.match(r"^(r(?:[89]|1[0-5]))[dwb]$", reg)
    return m.group(1) if m else reg


def is_gpr(reg):
    return bool(_GPR_RE.match(reg))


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


def find_item_table(data, image_base, secs):
    """Return (table_va, table_off) for the `stickStick...` literal."""
    marker = b"stickStickcoalCoalappleApple"
    off = data.find(marker)
    if off < 0:
        raise BuildError("item name table not found")
    for _name, sva, vs, rp, rs in secs:
        if rp <= off < rp + rs:
            return image_base + sva + off - rp, off
    raise BuildError("item name table outside the section map")


def read_table(data, image_base, secs, table_va, length=TABLE_LEN):
    chars = []
    for off in range(length):
        fo = va_to_off(image_base, secs, table_va + off)
        b = data[fo] if fo is not None else 0
        chars.append(chr(b) if 32 <= b < 127 else "|")
    return "".join(chars)


def scan_token_offsets(data, image_base, secs, table_va, length=TABLE_LEN,
                       init_start=INIT_START, init_end=INIT_END):
    """Offsets inside the table referenced by RIP-relative `lea` in the initialiser."""
    text = section(secs, ".text")
    tb = data[text[3]:text[3] + text[4]]
    lo = init_start - image_base - text[1]
    hi = init_end - image_base - text[1]
    hits = []
    for i in range(lo, hi - 7):
        b0, b1, b2 = tb[i], tb[i + 1], tb[i + 2]
        if b0 in (0x48, 0x4C, 0x49, 0x4D) and b1 == 0x8D and b2 & 0xC7 == 0x05:
            disp = struct.unpack_from("<i", tb, i + 3)[0]
            va = image_base + text[1] + i
            target = va + 7 + disp
            if table_va <= target < table_va + length:
                hits.append(target - table_va)
    return sorted(set(hits))


def token_at(table, off, limit):
    out = []
    for k in range(off, limit):
        if table[k] == "|":
            break
        out.append(table[k])
    return "".join(out)


def tokenize(table, targets, length=TABLE_LEN):
    return [(off, token_at(table, off, targets[j + 1] if j + 1 < len(targets) else length))
            for j, off in enumerate(targets)]


def group_tokens(tokens):
    """Split the token stream at every Title Case token.

    Returns dicts with `ids` (lowercase tokens seen since the previous name),
    `name` (the Title Case token, possibly a merged run) and `off`.
    """
    groups = []
    pending = []
    for off, tok in tokens:
        if tok[:1].islower():
            pending.append((off, tok))
        else:
            groups.append({"ids": pending, "name": tok, "off": off})
            pending = []
    if pending:
        groups.append({"ids": pending, "name": "", "off": None})
    return groups


def merge_index(name, known_lower):
    """Position where a known id is followed by a capital inside `name`, or -1.

    The known id may sit inside a longer lowercase run (`Trophypoppy` contains
    `poppy`), so search within each run, not only at its start.
    """
    for m in re.finditer(r"[a-z_]{2,}", name):
        run = m.group(0)
        for tok in known_lower:
            k = run.find(tok)
            while k >= 0:
                end = m.start() + k + len(tok)
                if name[end:end + 1].isupper():
                    return m.start() + k
                k = run.find(tok, k + 1)
    return -1


def is_garbage(name, ids):
    if not name and not ids:
        return True
    if "item ids out of order" in name:
        return True
    if not name and len(ids) == 1 and ids[0][1] in GARBAGE_NAMES | {"item ids out of order"}:
        return True
    return name in GARBAGE_NAMES


def group_ambiguity(group, known_lower):
    """Return (ambiguous, reason).  Never decide aliases from adjacency."""
    ids = [t for _o, t in group["ids"]]
    name = group["name"]
    if len(ids) > 1:
        return True, "multiple lowercase tokens; no alias/canonical decision is made"
    if name and re.search(r"[a-z][A-Z]", name):
        return True, "display name runs into a following entry"
    if name and merge_index(name, known_lower) > 0:
        return True, "display name contains a merged id"
    return False, ""


def classify_group(group, known_lower):
    """(slot, evidence) for one group.

    A slot is only named when the group has exactly one lowercase token and no
    merge.  Even then the assignment is by item *name*, not by a code binding:
    the slot's existence may be verified separately, item membership is not.
    """
    ids = [t for _o, t in group["ids"]]
    name = group["name"]
    ambiguous, reason = group_ambiguity(group, known_lower)
    if is_garbage(name, group["ids"]):
        return "non-item fragment", "filtered"
    if ambiguous:
        return "unassigned", "ambiguous group: " + reason
    if not ids:
        return "unassigned", "name-only token; no id to bind"
    n = ids[0]
    if n.endswith("_helmet"):
        return "armor slot (head by name)", "name suffix only; armor index order is inferred"
    if n.endswith("_chestplate"):
        return "armor slot (chest by name)", "name suffix only; armor index order is inferred"
    if n.endswith("_leggings"):
        return "armor slot (legs by name)", "name suffix only; armor index order is inferred"
    if n.endswith("_boots"):
        return "armor slot (feet by name)", "name suffix only; armor index order is inferred"
    if "shield" in n:
        return "shield slot family", "slot exists (trim target/ghost icon); item membership inferred from name"
    if n.startswith("ring_") or n in ("ring", "bone_ring", "ring_band"):
        return "ring slot family", "slot exists (trim target/ghost icon); item membership inferred from name"
    if n == "cape" or n.endswith("_cape"):
        return "cape slot family", "slot exists (trim target/ghost icon); item membership inferred from name"
    if n == "quiver":
        return "quiver slot family", "slot exists (Inventory field/ghost icon); item membership inferred"
    if n == "backpack":
        return "backpack slot family", "slot exists (Inventory field/ghost icon); item membership inferred"
    if n == "minecart":
        return "cart slot family", "slot exists (Inventory field/ghost icon); item membership inferred"
    if n == "coin_pouch":
        return "pouch slot family", "slot exists (Inventory field/ghost icon); item membership inferred"
    if "lantern" in n:
        return "lantern slot family", ("slot exists (Inventory field/ghost icon); the fairy_bottle "
                                       "ghost icon is a placeholder; item membership inferred from name")
    if "bottle" in n or n == "empty_jar":
        return "unassigned", "bottle-named; whether `bottles` holds bottle items is unverified"
    if "shell_cart" in n:
        return "unassigned", "cart-named; no evidence retired shell carts are equippable"
    if n.startswith("potion_") or n == "mana_potion":
        return "unassigned", "consumable by name; no slot-specific evidence"
    if n.endswith(("_pickaxe", "_axe", "_shovel", "_sword", "_hoe")) or n.startswith("wand_") or n == "bow":
        return "unassigned", "hand tool/weapon by name; no slot binding recovered"
    return "unassigned", "no slot-specific evidence"


_UNSET = object()


def disassemble_init(data, image_base, secs, capstone_module=_UNSET):
    """Disassemble the registry initialiser, or raise if no disassembler."""
    capstone_module = capstone if capstone_module is _UNSET else capstone_module
    if capstone_module is None:
        raise BuildError("capstone is required for numeric item ids")
    text = section(secs, ".text")
    tb = data[text[3]:text[3] + text[4]]
    md = capstone_module.Cs(capstone_module.CS_ARCH_X86, capstone_module.CS_MODE_64)
    md.skipdata = True
    md.detail = True
    return list(md.disasm(tb[INIT_START - image_base - text[1]:INIT_END - image_base - text[1]],
                          INIT_START))


def direct_records(ins, data, image_base, secs, include_empty=False, include_blank_display=False):
    """Extract complete records whose five fields are constant within one block.

    Record stores must share a basic block. A nonvolatile pointer may be
    recovered from an earlier RIP-relative definition only if no other write or
    outside direct jump can enter the intervening window. The fixed allocation
    and vector append have different addressing modes; only the pinned fixed
    interval and a freshly calculated vector address are accepted. Both string
    lengths and the numeric word must be explicit constants. No token-boundary
    or display-name heuristic is used.
    """
    if capstone is None:
        raise BuildError("capstone is required for numeric item ids")
    x86 = capstone.x86_const
    jumps = [(x.address, int(x.op_str, 16)) for x in ins
             if x.mnemonic.startswith("j") and re.fullmatch(r"0x[0-9a-f]+", x.op_str)]
    targets = {target for _site, target in jumps}
    regs, fixed, vector = {}, {}, None
    vector_index = None
    fixed_base_valid = True
    vector_base_ready = False
    results = []

    def text(ptr, size):
        if not isinstance(ptr, int) or not isinstance(size, int) or not 0 < size <= 80:
            return None
        for _n, va, _vs, raw, raw_size in secs:
            offset = ptr - image_base - va
            if 0 <= offset and offset + size <= raw_size:
                chunk = data[raw + offset:raw + offset + size]
                try:
                    value = chunk.decode("ascii")
                except UnicodeDecodeError:
                    return None
                return value if all(32 <= c < 127 for c in chunk) else None
        return None

    def complete(rec, site):
        if not all(k in rec for k in (0, 8, 0x10, 0x18, 0x28)):
            return
        empty = rec[0] == 1 and rec[8] == 0 and rec[0x10] == 1 and rec[0x18] == 0
        if empty:
            if include_empty and isinstance(rec[0x28], int) and (rec[0x28] & 0xffff) >= 256:
                results.append({"item": rec[0x28] & 0xffff, "id": "", "name": "", "at": site,
                                "_record": rec, "_fields": dict(rec)})
            return
        token = text(rec[0], rec[8])
        name = text(rec[0x10], rec[0x18])
        blank_display = include_blank_display and rec[0x10] == 1 and rec[0x18] == 0
        if token is None or (name is None and not blank_display) or not re.fullmatch(r"[a-z][a-z0-9_]*", token):
            return
        if (not blank_display and not name[:1].isupper()) or not isinstance(rec[0x28], int):
            return
        number = rec[0x28] & 0xffff
        if number < 256:
            return
        results.append({"item": number, "id": token, "name": name or "", "at": site,
                        "_record": rec, "_fields": dict(rec)})

    def earlier_nonvolatile(pos, reg):
        """Prove a RIP address survives calls and direct branches to this use.

        Only Windows x64 nonvolatile registers are considered. Reject a window
        with an outside jump into it, an indirect jump, or any other write to
        the register. This also catches back-edges bypassing the definition.
        """
        if reg not in {"rbx", "rbp", "rsi", "rdi", "r12", "r13", "r14", "r15"}:
            return None
        end = ins[pos].address
        for j in range(pos - 1, max(-1, pos - 1200), -1):
            prev = ins[j]
            try:
                if prev.mnemonic.startswith("j") and not re.fullmatch(r"0x[0-9a-f]+", prev.op_str):
                    return None
                _read, written = prev.regs_access()
                writes = {canon_reg(prev.reg_name(r)) for r in written}
            except capstone.CsError:
                return None
            if reg not in writes:
                continue
            ops = prev.operands
            if (prev.mnemonic != "lea" or len(ops) != 2 or ops[0].type != x86.X86_OP_REG
                    or canon_reg(prev.reg_name(ops[0].reg)) != reg or ops[0].size != 8
                    or ops[1].type != x86.X86_OP_MEM or prev.reg_name(ops[1].mem.base) != "rip"
                    or ops[1].mem.index):
                return None
            start = prev.address
            if any(start < target <= end and not start <= site < end for site, target in jumps):
                return None
            return prev.address + prev.size + ops[1].mem.disp
        return None

    for pos, x in enumerate(ins):
        if x.address in targets:
            regs, fixed, vector, vector_index, vector_base_ready = {}, {}, None, None, False
        if x.mnemonic == "call" or x.mnemonic.startswith("j") or x.mnemonic.startswith("ret"):
            regs, fixed, vector, vector_index, vector_base_ready = {}, {}, None, None, False
            continue
        try:
            ops = x.operands
            _reads, writes = x.regs_access()
        except capstone.CsError:  # skipdata or unsupported instruction
            regs, fixed, vector, vector_index, vector_base_ready = {}, {}, None, None, False
            continue
        old = regs.copy()
        changed = {canon_reg(x.reg_name(r)) for r in writes}
        for reg in changed:
            regs.pop(reg, None)
        if 0x1410aea71 <= x.address < 0x1410af4e0 and "rbx" in changed:
            fixed, fixed_base_valid = {}, False
        if "rax" in changed or vector_index in changed:
            vector, vector_index = None, None
        if "rax" in changed:
            vector_base_ready = False

        if x.mnemonic == "mov" and len(ops) == 2 and ops[0].type == x86.X86_OP_REG:
            dst = canon_reg(x.reg_name(ops[0].reg))
            if dst == "rax" and ops[0].size == 8 and ops[1].type == x86.X86_OP_MEM:
                m = ops[1].mem
                if x.reg_name(m.base) == "rsp" and not m.index and m.disp == 0x40:
                    vector_base_ready = True

        if (x.mnemonic == "imul" and len(ops) == 3 and ops[0].type == x86.X86_OP_REG
                and x.reg_name(ops[0].reg) in ("rcx", "r8") and ops[2].type == x86.X86_OP_IMM
                and ops[2].imm == 0x38 and vector_base_ready):
            vector = {}
            vector_index = x.reg_name(ops[0].reg)

        if x.mnemonic in ("lea", "mov", "movabs") and len(ops) == 2 and ops[0].type == x86.X86_OP_REG:
            dst = canon_reg(x.reg_name(ops[0].reg))
            src = ops[1]
            value = None
            kind = None
            if x.mnemonic == "lea" and src.type == x86.X86_OP_MEM and x.reg_name(src.mem.base) == "rip" and not src.mem.index:
                value = x.address + x.size + src.mem.disp
                kind = "ptr"
            elif x.mnemonic != "lea" and src.type == x86.X86_OP_IMM:
                value = src.imm
                kind = "imm"
            elif x.mnemonic != "lea" and src.type == x86.X86_OP_REG:
                source = old.get(canon_reg(x.reg_name(src.reg)))
                if source is not None:
                    value, kind = source
            if value is not None and ops[0].size in (4, 8):
                regs[dst] = (value & (0xffffffff if ops[0].size == 4 else 0xffffffffffffffff), kind)

        if (not ops or ops[0].type != x86.X86_OP_MEM
                or not ops[0].access & capstone.CS_AC_WRITE):
            continue
        dest = ops[0]
        m = dest.mem
        base, index = x.reg_name(m.base), x.reg_name(m.index)
        field, rec = None, None
        if (fixed_base_valid and 0x1410aea71 <= x.address < 0x1410af4e0 and base == "rbx" and not m.index):
            # Handle writes crossing a record boundary, including writes that
            # start just before the allocation but overlap its first field.
            for record_index, known in fixed.items():
                for offset in (0, 8, 0x10, 0x18, 0x28):
                    absolute = record_index * 0x38 + offset
                    if m.disp < absolute + 8 and m.disp + dest.size > absolute:
                        known.pop(offset, None)
            if 0 <= m.disp < 30 * 0x38:
                field = m.disp % 0x38
                rec = fixed.setdefault(m.disp // 0x38, {})
        elif vector is not None and base == "rax" and index == vector_index and m.scale == 1:
            field, rec = m.disp, vector
            for offset in (0, 8, 0x10, 0x18, 0x28):
                if field < offset + 8 and field + dest.size > offset:
                    rec.pop(offset, None)
        if rec is None:
            continue
        if x.mnemonic != "mov" or len(ops) != 2 or field not in (0, 8, 0x10, 0x18, 0x28):
            continue
        src = ops[1]
        value = None
        if dest.size == 8:
            if src.type == x86.X86_OP_REG and src.size == 8:
                source = canon_reg(x.reg_name(src.reg))
                tracked = old.get(source)
                if tracked is not None and (tracked[1] == ("ptr" if field in (0, 0x10) else "imm")
                                            or (field in (0, 0x10) and tracked == (1, "imm"))):
                    value = tracked[0]
                elif tracked is None and field in (0, 0x10):
                    value = earlier_nonvolatile(pos, source)
            elif src.type == x86.X86_OP_IMM:
                if field not in (0, 0x10) or src.imm == 1:
                    value = src.imm & 0xffffffffffffffff
        if value is None:
            rec.pop(field, None)
        else:
            rec[field] = value
        if field == 0x28:
            complete(rec, x.address)

    # Reject a record if a later same-block store changed a required field,
    # even when its ID store happened before the overwriting instruction.
    results = [r for r in results if r["_record"] == r["_fields"]]
    for r in results:
        del r["_record"], r["_fields"]
    # Duplicate numeric IDs need review, not arbitrary selection.
    counts = {}
    for r in results:
        counts[r["item"]] = counts.get(r["item"], 0) + 1
    return sorted((r for r in results if counts[r["item"]] == 1), key=lambda r: r["item"])


def read_va(data, image_base, secs, va, size):
    """Read exactly from one file-backed PE section, never from virtual padding."""
    for _name, sva, _vs, raw, raw_size in secs:
        offset = va - image_base - sva
        if 0 <= offset and 0 <= size <= raw_size - offset:
            result = data[raw + offset:raw + offset + size]
            if len(result) == size:
                return result
    raise BuildError("address %#x length %d is not file-backed" % (va, size))


def read_material_table(data, image_base, secs, base):
    """Read the four length-delimited strings fields and category byte."""
    rows = []
    for index in range(54):
        blob = read_va(data, image_base, secs, base + 0x48 * index, 0x48)
        token_ptr, token_len, name_ptr, name_len = struct.unpack_from("<QQQQ", blob)

        def text(ptr, length):
            if length == 0 and ptr == 1:
                return ""
            if not 0 < length <= 80:
                raise BuildError("invalid material string length")
            try:
                result = read_va(data, image_base, secs, ptr, length).decode("ascii")
            except UnicodeDecodeError as e:
                raise BuildError("non-ASCII material string") from e
            if not all(32 <= ord(c) < 127 for c in result):
                raise BuildError("non-printable material string")
            return result

        rows.append({"token": text(token_ptr, token_len), "name": text(name_ptr, name_len),
                     "kind": blob[0x40], "index": index})
    return rows


def material_loop_records(materials, gold, copper):
    """Model three reviewed material loops; table names are not item names.

    The first loop emits categories 1, 2, 4. Only sulfur's category 2 path
    copies a material token/name into the item record. The other two loops
    select categories 0, 1, 3, and only gold and copper have named ingot
    records in the third loop. See the instruction addresses in ITEMS.md.
    """
    if (len(materials) != 54 or [r["index"] for r in materials] != list(range(54))
            or [r["kind"] for r in materials] != [0] * 3 + [1] * 29 + [4, 2] + [4] * 4 + [3] * 16
            or [materials[i]["token"] for i in (0, 1, 2, 33)] != ["iron", "gold", "copper", "sulfur"]
            or materials[33]["name"] != "Sulfur"
            or gold != ("gold_ingot", "Gold Ingot") or copper != ("copper_ingot", "Copper Ingot")):
        raise BuildError("material-loop invariants failed")
    first = second = third = 0
    out = []
    for m in materials:
        row = {"index": m["index"], "material": m["token"], "first": None, "second": None, "third": None}
        if m["kind"] in (1, 2, 4):
            row["first"] = 357 + first
            first += 1
        if m["kind"] in (0, 1, 3):
            row["second"] = 392 + second
            row["third"] = 440 + third
            second += 1
            third += 1
        out.append(row)
    if (first, second, third) != (35, 48, 48):
        raise BuildError("unexpected material-loop counts")
    named = [
        {"item": out[33]["first"], "id": materials[33]["token"], "name": materials[33]["name"],
         "at": 0x1410b3658},
        {"item": out[1]["third"], "id": gold[0], "name": gold[1], "at": 0x1410b389a},
        {"item": out[2]["third"], "id": copper[0], "name": copper[1], "at": 0x1410b389a},
    ]
    return out, named


def extract_material_records(data, image_base, secs):
    """Extract the two material tables and the exact special ingot literals."""
    first = read_material_table(data, image_base, secs, 0x1421cad28)
    other = read_material_table(data, image_base, secs, 0x141fa5360)
    if first != other:
        raise BuildError("the two material tables disagree")

    def literal(va, length):
        try:
            return read_va(data, image_base, secs, va, length).decode("ascii")
        except UnicodeDecodeError as e:
            raise BuildError("invalid ingot literal") from e

    return material_loop_records(first, (literal(0x142205afe, 10), literal(0x142205b08, 10)),
                                 (literal(0x142205ada, 12), literal(0x142205ae6, 12)))


def extract_late_records(data, image_base, secs):
    """Model reviewed, hash-pinned flower, tool and cosmetic record loops.

    The flowers/cosmetics use file-backed pointer-length pairs; the nine tool
    descriptors are built on the stack from exact-length literals. Store sites
    are shared by the respective loops. This model is specific to build 1207.
    """
    def text(ptr, length):
        if not 0 < length <= 80:
            raise BuildError("invalid late-record string length")
        try:
            result = read_va(data, image_base, secs, ptr, length).decode("ascii")
        except UnicodeDecodeError as e:
            raise BuildError("invalid late-record string") from e
        if not all(32 <= ord(c) < 127 for c in result):
            raise BuildError("invalid late-record character")
        return result

    def pair(ptr, size, name_ptr, name_size, number, site):
        token, name = text(ptr, size), text(name_ptr, name_size)
        if not re.fullmatch(r"[a-z][a-z0-9_]*", token) or not name[:1].isupper():
            raise BuildError("invalid late-record name")
        return {"item": number, "id": token, "name": name, "at": site}

    named = []
    for i in range(13):
        fields = struct.unpack("<QQQQ", read_va(data, image_base, secs, 0x142205080 + i * 0x60, 0x20))
        named.append(pair(*fields, 574 + i, 0x1410b6387))

    # Literal addresses and lengths are from the stack descriptor stores at
    # 0x1410b6d2d..0x1410b6fce, not inferred from string adjacency.
    tools = [(0x142205632, 13, 0x14220563f, 13),
             (0x14220564c, 9, 0x142205655, 9),
             (0x14220565e, 12, 0x14220566a, 12),
             (0x142205676, 8, 0x14220567e, 8),
             (0x142205686, 14, 0x142205694, 14),
             (0x1422056a2, 10, 0x1422056ac, 10),
             (0x1422056b6, 13, 0x1422056c3, 13),
             (0x1422056d0, 12, 0x1422056dc, 12),
             (0x1422056e8, 10, 0x1422056f2, 10)]
    for i, fields in enumerate(tools):
        named.append(pair(*fields, 600 + i, 0x1410b704c))

    for i in range(12):
        ptr = struct.unpack("<Q", read_va(data, image_base, secs, 0x142208fc0 + i * 8, 8))[0]
        if i == 5:
            if ptr != 0:
                raise BuildError("unexpected cosmetic placeholder descriptor")
            continue  # the initializer appends an empty record instead
        desc = read_va(data, image_base, secs, ptr, 0x60)
        fields = struct.unpack_from("<QQQQ", desc, 0x18)
        number = struct.unpack_from("<H", desc, 0x58)[0]
        if number != 632 + i:
            raise BuildError("unexpected cosmetic record ID")
        named.append(pair(*fields, number, 0x1410b8594))
    if len(named) != 33 or named[0]["id"] != "poppy" or named[-1]["id"] != "snow_boots":
        raise BuildError("late-record invariants failed")
    return named, [{"item": 637, "id": "", "name": "", "at": 0x1410b8594}]


def render_material_records(rows):
    out = ["| table index | source material token | first loop | second loop | third loop |",
           "|---|---|---|---|---|"]
    for row in rows:
        values = [str(row[k]) if row[k] is not None else "—" for k in ("first", "second", "third")]
        out.append("| %d | %s | %s | %s | %s |"
                   % (row["index"], "`%s`" % row["material"] if row["material"] else "empty",
                      *values))
    return "\n".join(out)


def render_empty_records(records):
    out = ["| item id | record store |", "|---|---|"]
    for r in records:
        out.append("| %d (0x%03x) | `%#x` |" % (r["item"], r["item"], r["at"]))
    return "\n".join(out)


def render_blank_display_records(records):
    out = ["| item id | record token | display name | record store |", "|---|---|---|---|"]
    for r in records:
        out.append("| %d (0x%03x) | `%s` | empty | `%#x` |"
                   % (r["item"], r["item"], r["id"], r["at"]))
    return "\n".join(out)


def numeric_candidates(ins, table_va, token_by_off, length=TABLE_LEN):
    """Sparse *candidate* (item id, id token, name token, immediate VA).

    The pairing relies on forward register tracking that is reset at jump
    targets.  It is a candidate list, not proof: callers must label the rows
    as such.  No manual anchor is added here.
    """
    targets = {INIT_START}
    for x in ins:
        if x.mnemonic.startswith("j") and re.match(r"^0x[0-9a-f]+$", x.op_str):
            targets.add(int(x.op_str, 16))
    regs, cur, recs = {}, {}, []

    def setreg(k, v):
        if v is None:
            regs.pop(k, None)
        else:
            regs[k] = v

    for x in ins:
        if x.address in targets:
            regs, cur = {}, {}
        ops = x.op_str
        if x.mnemonic == "call":
            # caller-saved registers are clobbered
            for r in ("rax", "rcx", "rdx", "rsi", "rdi", "r8", "r9", "r10", "r11"):
                regs.pop(r, None)
            continue
        if x.mnemonic in ("lea", "movabs"):
            m = re.match(r"(\w+), \[rip \+ (0x[0-9a-f]+)\]", ops)
            if m:
                setreg(canon_reg(m.group(1)), x.address + x.size + int(m.group(2), 16))
            else:
                m = re.match(r"(\w+), (0x[0-9a-f]+)$", ops)
                if m:
                    setreg(canon_reg(m.group(1)), int(m.group(2), 16))
                else:
                    m = re.match(r"(\w+), (\w+)$", ops)
                    if m and is_gpr(m.group(2)):
                        setreg(canon_reg(m.group(1)), regs.get(canon_reg(m.group(2))))
                    elif m:
                        regs.pop(canon_reg(m.group(1)), None)
                    else:
                        m = re.match(r"(\w+),", ops)
                        if m and is_gpr(m.group(1)):
                            regs.pop(canon_reg(m.group(1)), None)
        elif x.mnemonic == "mov":
            m = re.match(r"(\w+), (.+)$", ops)
            if m and is_gpr(m.group(1)):
                dst, src = canon_reg(m.group(1)), m.group(2)
                if is_gpr(src):
                    setreg(dst, regs.get(canon_reg(src)))
                else:
                    regs.pop(dst, None)
        else:
            # Any other instruction that writes a register invalidates it unless
            # the register is tracked as an explicit destination we understand.
            m = re.match(r"(\w+),", ops)
            if m and is_gpr(m.group(1)):
                regs.pop(canon_reg(m.group(1)), None)

        if x.mnemonic != "mov":
            continue
        m = re.match(r"qword ptr \[(rax \+ rcx|rbx)\], (\w+)$", ops)
        if m:
            val = regs.get(canon_reg(m.group(2)))
            if val is not None and table_va <= val < table_va + length:
                r = {"id": val, "name": None, "item": None, "item_at": None}
                recs.append(r)
                cur[m.group(1)] = r
            else:
                cur.pop(m.group(1), None)
            continue
        m = re.match(r"qword ptr \[(rax \+ rcx|rbx) \+ (0x[0-9a-f]+)\], (.+)$", ops)
        if m and m.group(1) in cur:
            field = int(m.group(2), 16)
            src = m.group(3)
            val = regs.get(canon_reg(src))
            if val is None and re.match(r"^0x[0-9a-f]+$", src):
                val = int(src, 16)
            r = cur[m.group(1)]
            if field == 0x10:
                r["name"] = val
            elif field == 0x28 and val is not None:
                r["item"] = val & 0xFFFF
                r["item_at"] = x.address
    out = []
    for r in recs:
        if r["item"] is None or r["name"] is None:
            continue
        i, n = token_by_off.get(r["id"] - table_va, ""), token_by_off.get(r["name"] - table_va, "")
        if i and n and n[:1].isupper():
            out.append({"item": r["item"], "id": i, "name": n, "at": r["item_at"]})
    out.sort(key=lambda r: r["item"])
    return out


def anchors_by_token(anchors):
    out = {}
    for a in anchors:
        out.setdefault(a["id"], []).append(a["item"])
    return out


def validate_direct_records(records):
    """Fail closed before replacing a published block with incomplete output."""
    if len(records) != EXPECTED_DIRECT_RECORDS:
        raise BuildError("expected %d direct records for %s, got %d"
                         % (EXPECTED_DIRECT_RECORDS, BUILD, len(records)))
    by_id = {r["item"]: (r["id"], r["name"]) for r in records}
    if len(by_id) != len(records) or any(by_id.get(k) != v for k, v in (
            (256, ("stick", "Stick")), (325, ("armor_stand", "Armor Stand")),
            (500, ("magic_mirror", "Magic Mirror")), (649, ("eyeball", "Eyeball")))):
        raise BuildError("direct record invariants failed for %s" % BUILD)


def numeric_cell(group, by_token, known_lower, reviewed=None, direct=None):
    ids = [t for _o, t in group["ids"]]
    ambiguous, _reason = group_ambiguity(group, known_lower)
    if ambiguous or len(ids) != 1:
        return "?"
    if reviewed and ids[0] in reviewed:
        return str(reviewed[ids[0]]) + " (reviewed)"
    if direct and ids[0] in direct:
        vals = sorted(set(direct[ids[0]]))
        if len(vals) == 1:
            return str(vals[0]) + " (static record)"
        return "?"
    vals = by_token.get(ids[0])
    if not vals:
        return "?"
    return "~" + "/".join(str(v) for v in sorted(set(vals))) + "?"


def render_catalog(groups, by_token, known_lower, textures, reviewed=None, direct=None):
    out = ["| # | display name | lowercase token(s) | item texture | slot | slot evidence | numeric id |",
           "|---|---|---|---|---|---|---|"]
    for idx, g in enumerate(groups):
        if is_garbage(g["name"], g["ids"]):
            continue
        name = g["name"]
        merge = merge_index(name, known_lower) if name else -1
        shown = name
        if merge > 0:
            shown = name[:merge] + "..."
        if len(shown) > 48:
            shown = shown[:45] + "..."
        id_text = " ".join(t for _o, t in g["ids"]) or "-"
        tex = " ".join("?" if textures is None else "+" if t in textures else "-"
                       for _o, t in g["ids"]) or "-"
        slot, why = classify_group(g, known_lower)
        out.append("| %d | %s | %s | %s | %s | %s | %s |"
                   % (idx, shown or "-", id_text, tex, slot, why,
                       numeric_cell(g, by_token, known_lower, reviewed, direct)))
    return "\n".join(out)


def render_numeric(anchors):
    out = ["| item id | record token | display name | likely equipment slot (inferred) | record store |",
           "|---|---|---|---|---|"]
    for a in anchors:
        g = {"ids": [(0, a["id"])], "name": a["name"], "off": 0}
        slot, _why = classify_group(g, {a["id"]})
        if slot == "unassigned":
            slot = "not established"
        out.append("| %d (0x%03x) | `%s` | %s | %s | `%#x` |"
                   % (a["item"], a["item"], a["id"], a["name"], slot, a["at"]))
    return "\n".join(out)


def replace_blocks(doc, blocks):
    nl = "\r\n" if "\r\n" in doc else "\n"
    for begin, end, blk in blocks:
        a, b = doc.find(begin), doc.find(end)
        if a < 0 or b < a:
            raise BuildError("markers %s / %s not found" % (begin, end))
        doc = doc[:a + len(begin)] + nl + blk.replace("\n", nl) + nl + doc[b:]
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True, help="path to the exact 2026121207 client binary")
    ap.add_argument("--assets", default=DEFAULT_ASSETS)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="assert invariants; never writes")
    mode.add_argument("--update", metavar="MD", help="replace the marked blocks in MD")
    args = ap.parse_args(argv)

    with open(args.exe, "rb") as fh:
        data = fh.read()
    pinned = check_build(data)

    if not pinned:
        sys.exit("refusing: %s is not build %s (sha256 %s, expected %s)"
                 % (args.exe, BUILD, sha256_hex(data), BUILD_SHA256))
    if (args.check or args.update) and capstone is None:
        sys.exit("refusing: capstone is required for numeric item ids")

    image_base, secs = pe_sections(data)
    try:
        table_va, _table_off = find_item_table(data, image_base, secs)
    except BuildError as exc:
        sys.exit(str(exc))
    table = read_table(data, image_base, secs, table_va)
    targets = scan_token_offsets(data, image_base, secs, table_va)
    if not targets:
        sys.exit("no table references found: the initialiser bounds %#x..%#x are pinned to build %s"
                 % (INIT_START, INIT_END, BUILD))
    tokens = tokenize(table, targets)
    groups = group_tokens(tokens)
    known_lower = {t for _o, t in tokens if t[:1].islower()}
    token_by_off = {o: t for o, t in tokens}

    anchors, direct, empty, partial, materials, material_named, late_named, late_empty = ([], [], [], [], [], [], [], [])
    if capstone is not None:
        ins = disassemble_init(data, image_base, secs)
        anchors = numeric_candidates(ins, table_va, token_by_off)
        records = direct_records(ins, data, image_base, secs, include_empty=True, include_blank_display=True)
        direct = [r for r in records if r["id"] and r["name"]]
        partial = [r for r in records if r["id"] and not r["name"]]
        empty = [r for r in records if not r["id"]]
        try:
            materials, material_named = extract_material_records(data, image_base, secs)
            late_named, late_empty = extract_late_records(data, image_base, secs)
        except BuildError as exc:
            sys.exit("refusing: %s" % exc)
    if args.check or args.update:
        try:
            validate_direct_records(direct)
            early = [r["item"] for r in direct + empty if 256 <= r["item"] <= 356]
            if len(early) != 101 or set(early) != set(range(256, 357)):
                raise BuildError("initial 256..356 record coverage incomplete")
            if [(r["item"], r["id"]) for r in partial] != [(561, "retired_red_shell_cart"),
                                                               (562, "retired_green_shell_cart")]:
                raise BuildError("unexpected blank-display records")
            material_ids = [r[k] for r in materials for k in ("first", "second", "third") if r[k] is not None]
            all_ids = ([r["item"] for r in direct + empty + partial + late_named + late_empty]
                       + material_ids + list(range(512, 553)))
            if len(all_ids) != 394 or set(all_ids) != set(range(256, 650)):
                raise BuildError("256..649 record coverage is incomplete or overlaps")
        except BuildError as exc:
            sys.exit("refusing: %s" % exc)
    by_token = anchors_by_token(anchors)
    direct_by_token = anchors_by_token(direct + material_named + late_named)

    textures = None
    tex_dir = os.path.join(args.assets, "textures", "items")
    if os.path.isdir(tex_dir):
        textures = {os.path.splitext(f)[0] for f in os.listdir(tex_dir) if f.lower().endswith(".png")}

    catalog = render_catalog(groups, by_token, known_lower, textures, REVIEWED_ITEM_HINTS, direct_by_token)
    numeric = render_numeric(sorted(direct + material_named + late_named, key=lambda r: r["item"])) if direct else \
        "<!-- numeric records unavailable: capstone missing or no complete records matched -->"
    material_block = render_material_records(materials)
    empty_block = render_empty_records(sorted(empty + late_empty, key=lambda r: r["item"]))
    partial_block = render_blank_display_records(partial)
    header = ("<!-- generated by _re/item_catalog.py from %s (%d bytes, sha256 %s) -->"
               % (os.path.basename(args.exe), len(data), sha256_hex(data)))
    catalog_block = header + "\n\n" + catalog

    if args.update:
        with open(args.update, encoding="utf-8", newline="") as fh:
            doc = fh.read()
        try:
            doc = replace_blocks(doc, (("<!-- ITEM-CATALOG:BEGIN -->", "<!-- ITEM-CATALOG:END -->", catalog_block),
                                        ("<!-- NUMERIC-IDS:BEGIN -->", "<!-- NUMERIC-IDS:END -->", numeric),
                                        ("<!-- MATERIAL-IDS:BEGIN -->", "<!-- MATERIAL-IDS:END -->", material_block),
                                        ("<!-- EMPTY-IDS:BEGIN -->", "<!-- EMPTY-IDS:END -->", empty_block),
                                        ("<!-- BLANK-DISPLAY-IDS:BEGIN -->", "<!-- BLANK-DISPLAY-IDS:END -->", partial_block)))
        except BuildError as exc:
            sys.exit(str(exc))
        with open(args.update, "w", encoding="utf-8", newline="") as fh:
            fh.write(doc)
        print("updated %s (%d catalogue rows, %d direct and %d loop-generated named records)"
              % (args.update, len(groups), len(direct), len(material_named) + len(late_named)), file=sys.stderr)
    else:
        print(catalog_block)
        print()
        print(numeric)

    if args.check:
        assert pinned
        assert len(groups) >= 170, len(groups)
        assert sum(1 for _o, t in tokens if t[:1].islower()) >= 190
        assert REVIEWED_ITEM_HINTS == {"magic_mirror": 500}
        assert all(anchors[i]["item"] < anchors[i + 1]["item"] for i in range(len(anchors) - 1))
        by_id = {}
        for g in groups:
            for _o, t in g["ids"]:
                by_id.setdefault(t, g["name"])
        for k, v in (("stick", "Stick"), ("magic_mirror", "Magic Mirror"),
                     ("iron_helmet", "Iron Helmet")):
            assert by_id.get(k, "").startswith(v), (k, by_id.get(k))
        print("check: %d groups, %d direct named, %d direct empty, %d blank display, %d loop named, %d older candidates; invariants ok"
              % (len(groups), len(direct), len(empty), len(partial), len(material_named) + len(late_named), len(anchors)), file=sys.stderr)


if __name__ == "__main__":
    main()

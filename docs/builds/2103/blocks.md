# Blocks: 2001 -> 2103 re-derivation

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-21.

Target: build **2026122103** (`Pebble-2103\Pebble\Pebble.exe`, 54,910,976 bytes,
SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`, PE
timestamp 2026-12-21 09:28:37 UTC). Baseline: build **2026122001** and, through it,
build **2026121602** ([`docs/src/blocks/BLOCKS.md`](../../src/blocks/BLOCKS.md) and
[`docs/builds/2001/blocks.md`](../2001/blocks.md)). Both binaries use image base
`0x140000000`. No game was launched; everything below is static analysis of the
binary, its `.pdata`, its string pool, the Tarnish decompiler output and the shared
2103 source map (`bn-2103\rust_source_map_2103.json`).

2103 sections: `.text` RVA `0x1000` / raw `0x400`, `.data` RVA `0x2646000`,
`.rdata` RVA `0x26DF000` / raw `0x26DD800`. In 2103 `.text`
`VA = file_offset + 0x140000C00` (unchanged from 2001) and `.rdata`
`VA = file_offset + 0x140001800`.

## 1. Block registry, lookup and constructor in 2103 (key VAs)

| Item | 2001 | 2103 | Evidence |
|---|---|---|---|
| Block constructor | `0x140CE5E10`-`0x140CFC4A6` | **`0x141A90AA0`-`0x141AA6FE8`** (.pdata), size `0x16548` | the only RIP-relative xref to the pool is `0x141A90B15 lea rcx,[rip+0x1486DB4]`; Tarnish header `// sub_141a90aa0 @ 0x141a90aa0`, `// source: src/blocks.rs:2192, 2197, 2269` |
| Block string pool start | `0x142722F48` (`airAir`) | **`0x142F178D0`** (`airAir`), `.rdata`, file `0x2F160D0` | one occurrence |
| Registry vector global (64-byte records) | `0x1425E3F58` (ptr), `0x1425E3F60` (len) | **`0x142649548`** (ptr), **`0x142649550`** (len) | `mov rax,[rip+..]` at `0x140935F2F`, `mov rdx,[rip+..]` at `0x140935F36` |
| 4 special definitions | `0x1425E3F98`, `0x1425E3FD8`, `0x1425E4018`, `0x1425E4058` | **`0x142649588`, `0x1426495C8`, `0x142649608`, `0x142649648`** | `lea rax,[rip+..]` at `0x140935F1B`, `0x140935EC8`, `0x140935EEE`, `0x140935EA8` |
| Lookup "initialised" flag | `0x1425E41E8` | **`0x1426497D8`** | `mov eax,[rip+0x1d1395c]` at `0x140935E76` |
| Block lookup function | `0x140CE5310`-`0x140CE5A6D` | **`0x140935E70`**-... (copy next to the constructor region); 9 identical copies total | prologue bytes `44 0f b7 d1 45 89 d1 41 83 e1 3f 41 c1 ea 06` at `0x1404D47A4`, `0x140632144`, `0x1407EBB04`, `0x140935E84`, `0x140BBC1D4`, `0x140E5CE84`, `0x140F49544`, `0x14149F764`, `0x1415C65F4` |
| 38-entry u16 copy-index list | `0x1427246D0` (duplicates `0x142E4919C`, `0x142E7EC3C`) | **`0x142732A72`** (duplicate `0x142F19058`) | `11,12,13,14,19-33,145-163`, identical values and order |

The lookup logic is replicated: 9 matches of the decode prologue in 2103, the same
count as 2001 (1602 had 10). Every copy references the same registry global and
contains the same block-specific constants at the same relative offsets
(`cmp r10w,0x46` at `0x140935E93`, `cmp r10d,0x55` at `0x140935E9A`,
`cmp r11d,0xa80` at `0x140935EE0`, `cmp dl,0x30` at `0x140935EF5`,
`cmp r9b,0x2f` at `0x140935EFA`), so the state decode is **unchanged**:
`data = state & 0x3f`, `block_id = state >> 6`, i.e. `state = (block_id << 6) | data`.

Registry record count: the 2103 constructor's Tarnish output calls the
vector-push helper `sub_140D32670` **212** times - the same count as 2001 (212;
1602 was 210). So **no block record was added or removed between 2001 and 2103**,
and the expected registry holds the 2001 count (333 records by the 2001
inference). This is an inference from push counts, not a live measurement (the
length in `0x142649550` is runtime-only, zero in the file). Confidence: medium.

## 2. 2001 -> 2103 diff: block records and names

Method: aligned string-pool windows (`0x142722F48` vs `0x142F178D0`, `0x8000`
bytes) with a printable-run multiset diff, plus the constructor push count.

### Added / removed block records

**None.** 212 pushes in both builds. Every record name visible in the pool
(`magma_crystalMagic Crystal`, `magma_crystal_blockMagic Crystal Block`,
`purple_lichenGlow Lichen`, `purple_foliageLichen Sprouts`, `sulfurSulfur Block`,
`beanstalk`, `bean_leaf`, ...) is present in both.

### Display-name / literal changes

The pool also holds binary texture-index tables whose layout shifted, so the raw
window diff is dominated by non-string noise. Filtering to letter-initial
printable runs, the remaining name-level deltas are:

| literal | 2001 | 2103 |
|---|---|---|
| `cushion_christmas` | present (x2) | absent |
| `magma_crystal_1` | present | absent |
| `rose` + `portal_stand_top_lit` | one run `roseportal_stand_top_lit` | split into `rose` and `portal_stand_top_lit` |
| `neon_lamplampplain` | absent | present |
| `book_destinations`, `primitive_surface` | present | absent |
| struct-name run | `Saved, WandPortal, Machine, Sign, FarLink, Portal, Inventory, Ink, Shape, InTransit` | adds `DeathOrigin`, `Loose`, `Returns`, `Waiting` |

These are low-confidence as to id impact: they are pool literals, not proven
record fields, and no block id is shown to change.

### Texture / non-record string changes (do not change IDs)

The same class of changes as 2001: texture names, struct/field names and
platform/font literals from neighbouring data in the window.

### Asset diff (2103 vs 2001)

- Files: 3261 vs 3261. added 0, removed 0, changed 2 - only
  `package-manifest.json` (build string and `shared-server.json` hash) and
  `shared-server.json` (build string). No block texture or model changed.

## 3. Complete 2103 block table

A complete per-ID 2103 table cannot be measured statically in this environment:
the 1602 table in `BLOCKS.md` was produced by executing the live registry vector of
a running client in Unicorn, and no 2103 client was launched. What is statically
established for 2103:

- The state encoding and the ID-remapping lookup are unchanged (identical decode
  prologue and block-specific constants; one registry global for all copies).
- The 38-entry copy-index list is unchanged.
- No block record was added or removed (212 pushes, same as 2001).
- The 1602 data-zero table (331 records) is therefore the 2103 table up to the
  renames already documented for 2001, with no 2103-specific record change.
- There is still **no sign block**: zero occurrences of `sign` in the 2103 block
  pool window.

To get a verified 2103 table, re-run the 1602 procedure (`_re/block_names.py` +
Unicorn against a live 2103 registry), or adapt `_re/block_constructor_probe.py`.

## 4. Block states / offsets the servers and mods rely on

| Thing | 2103 status | Evidence / confidence |
|---|---|---|
| Chest block state `0x1b80` (= ID 110, data 0 = `chest_back`) | **Unchanged** | `cmp eax,0x1b80` in the loot roller at `0x1403AA707`, `0x1403AB5F4`, `0x1403AB7BC`; decode unchanged. High confidence |
| `portal_stand` / `portal_stand_lit` (IDs 51/52) | **Unchanged (by pool text)** | both tokens still in the pool; IDs < 256. Medium |
| Sign blocks | **No sign block exists** | zero `sign` in the block pool; sign support lives outside the registry (`src/signs/*`, `src/multiplayer/online_signs.rs`) |
| Sign item 609 | **Item unchanged** | see [items.md](items.md) |
| World accessor anchors | **Moved, not pinned** | outside this pass; see the source map |

## 5. Confidence and gaps

High confidence:
- Constructor `0x141A90AA0`-`0x141AA6FE8`, pool `0x142F178D0`,
  registry `0x142649548`/`0x142649550`, lookup decode unchanged, copy list
  unchanged, 212 pushes (no record change).
- No sign block token.

Medium confidence:
- Registry count 333 (inherited from the 2001 push-count inference).
- Effect of the pool literal deltas on display names.

Gaps / unverified:
- Complete per-ID 2103 table and the data-variant remaps were not re-executed.
- Live 2103 registry contents and the late-base value.
- Whether the pool literal deltas (`cushion_christmas`, `neon_lamp`, ...) are
  record names or neighbouring data.

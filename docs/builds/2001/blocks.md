# Blocks: 1602 -> 2001 documentation re-derivation

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Feature owner: BLOCKS. Target: build **2026122001** (`Pebble-2001\Pebble\Pebble.exe`,
51.9 MB, SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`,
PE timestamp 2026-12-20 21:16:46 UTC). Baseline: build **2026121602** (`Pebble-2026121602`,
SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`) and the
baseline doc `docs/src/blocks/BLOCKS.md`. Both binaries use image base `0x140000000`.
No game was launched; everything below is static analysis of the two binaries, their
`.pdata`, their string pools and the shared 2001 source map
(`bn-2001\rust_source_map_2001.json`).

Section deltas (PE): 2001 `.text` RVA `0x1000` / raw `0x400`, `.data` RVA `0x25e3000`,
`.rdata` RVA `0x267c000` / raw `0x267a000`. For 2001 `.text` `VA = file_offset + 0x140000C00`
(unchanged from 1602); `.rdata` `VA = file_offset + 0x140002000` (1602 was `+0x140001800`).

## 1. Block registry, lookup and constructor in 2001 (key VAs)

| Item | 1602 | 2001 | Evidence |
|---|---|---|---|
| Block constructor | `0x140814980`-`0x14082A59D` (pdata) | **`0x140CE5E10`-`0x140CFC4A6`** (pdata), size `0x16696` | `.pdata` RUNTIME_FUNCTION entry; prologue identical shape (`push r15..rbx; sub rsp, 0xa18`); air record built first |
| Air record name stores | lea `0x1408149F2` / `0x140814A04` | lea **`0x140CE5E7F`** (`air`) / **`0x140CE5E91`** (`Air`), stores `0x140CE5E86`-`0x140CE5EC0` | `lea rcx,[rip+...]` targets `0x142722F48` / `0x142722F4B`; `mov [rax],rcx; mov [rax+8],3` (verbatim in both) |
| Block string pool start | `0x1425259B0` (`airAir`) | **`0x142722F48`** (`airAir`), `.rdata` | one occurrence of `airAir` at file offset `0x2720F48`, `.rdata` RVA = off+0x2000 |
| Registry vector global (64-byte records) | `0x1422A4AC0` (ptr), `0x1422A4AC8` (len) | **`0x1425E3F58`** (ptr), **`0x1425E3F60`** (len), `.data` | lookup `mov rax,[rip+..]` / `mov rdx,[rip+..]` |
| 4 special definitions | `0x1422A4B00`, `0x1422A4B40`, `0x1422A4B80`, `0x1422A4BC0` | **`0x1425E3F98`, `0x1425E3FD8`, `0x1425E4018`, `0x1425E4058`** | lookup `lea rax,[rip+..]` at the cauldron/flint/sticks/snow-block special cases |
| Lookup "initialised" flag | `0x1422A4D48` | **`0x1425E41E8`** | first `mov eax,[rip+..]` / `test eax,eax` in lookup |
| Block lookup function | `0x1403EF090` | **`0x140CE5310`-`0x140CE5A6D`** (copy next to the constructor); 9 identical copies total | distinctive prologue bytes `44 0f b7 d1 45 89 d1 41 83 e1 3f 41 c1 ea 06` + block-specific constants |
| 38-entry u16 copy-index list | `0x142527138` | **`0x1427246D0`** (duplicate copies `0x142E4919C`, `0x142E7EC3C`) | byte sequence `0b 00 0c 00 0d 00 0e 00 13 00 ... a3 00` (11-14, 19-33, 145-163) found verbatim; same 38 values |

The lookup logic is replicated: the 1602 binary has 10 matches of the decode
prologue, the 2001 binary 9. Every 2001 copy inspected (`0x140CE5310`, `0x1404CACA0`)
references the same registry global `0x1425E3F58` and contains the same
block-specific constants at the same relative offsets (`cmp r10w,0x46` at +35,
`cmp r10d,0x55` at +42, `cmp r11d,0xa80` at +112), so the state decode is
**unchanged**: `data = state & 0x3f`, `block_id = state >> 6`, i.e.
`state = (block_id << 6) | data`.

Registry record count: the constructor calls the vector-push helper
(`0x140C9A360`) **212** times vs **210** in 1602 (`0x140B18070`), and the string
pool gained exactly two record name pairs (below). Since the 1602 live registry
held 331 records, the 2001 registry is expected to hold **333**. This is an
inference, not a live measurement (the count is stored in `0x1425E3F60` at
runtime only, zero in the file). Confidence: medium.

## 2. 1602 -> 2001 diff: block records and names

Method: aligned string-pool comparison (`0x1425259B0` vs `0x142722F48`, 0x8000-byte
windows) plus a multiset diff of the printable strings, cross-checked against the
1602 `_re/block_names.py` names.

### Added block records (+2)

| Pool text (verbatim, 2001) | Meaning |
|---|---|
| `moss_blockMoss Blockbeanstalkbean_endBeanstalkbean_leafBeanstalk Leafheart_crystal` | two new records inserted between Moss Block and Heart Crystal: token `beanstalk` (display `Beanstalk`, texture `bean_end`) and token `bean_leaf` (display `Beanstalk Leaf`) |

This is the only addition of block-name pairs; it matches the +2 constructor pushes.

### Display-name changes (same token/record)

| Token | 1602 display | 2001 display |
|---|---|---|
| `magma_crystal` | Magnetic Crystal | **Magic Crystal** |
| `magma_crystal_block` | Magnetic Crystal Block | **Magic Crystal Block** |
| `purple_lichen` | Purple Lichen | **Glow Lichen** |
| `purple_foliage` | Purple Foliage | **Lichen Sprouts** |
| `magnetic_fuse` | Magnetic Dust | **Magic Dust** |

Because Rust deduplicates identical `&str` literals, `magnetic_switch` (ID 241),
which shared the display `Magnetic Crystal` with `magma_crystal`, now resolves to
`Magic Crystal` as well; ID 84 shares `Magic Crystal Block`. Verify on a live
client before relying on ID 241's display.

The `sulfur` record now carries an explicit `sulfur` token in the pool
(`sulfurSulfur Block`; 1602 had only `Sulfur Block` with no lowercase token).

### Texture / non-record string changes (do not change IDs)

- New block texture names: `ash_planks` (after `grey_oak_planksAsh Planks`),
  `bean_leaf` (`blocks/bean_leaf`), `blocks/field_`, `blocks/field_front`,
  `blocks/field_steel_`, `blocks/lab_gold`, `fx/ground_dust`, `bog_oxeye_daisy`,
  `magma_crystal_1`, `Ice` (inserted between `Roots` and `mushroom_cap`).
- `cushion_christmas` added (cushion/dye variant, not a block record).
- The ore/material list `minecraft:rr:coalmagma` was replaced by a long metal
  catalog (`minecraft:rr:copper...` with Tin, Manganese, Zinc, Silver, Platinum,
  Ignatius, ... Desichalkos). This belongs to the material/item catalog
  (`src/metals.rs`), not to block IDs.
- Error string `block registry not initialised` sits immediately before the pool
  in 2001.

### Asset diff (2001 vs 1602)

- Files: 3261 vs 2774. `textures/blocks`: 673 vs 672 -> **`textures/blocks/ash_planks.png` is new**.
- A large number of existing block textures changed hash (cactus faces, grass,
  water_0-30, maple/pine/redwood leaves, log sides, planks, stone, dirt, ...);
  these are art re-exports, not new block IDs.
- `textures/icons` (431 files) exists only in 2001 - icons were added as separate
  assets (e.g. `wooden_sign.png`, `portal_stand.png`, `iron_block.png`).
- Changed models: `chest*.bbmodel`, `workbench.bbmodel`, `backpack*.bbmodel`,
  `horse`, `pig`, `thornback`, `mimic`, `held_*`; new `magma_crystal.png`,
  `stone_knight*.bbmodel`, `block_breaker.json`, `inventory.rgb`.
- Music files moved between `music/day|dimension|dungeon|village`.

## 3. Complete 2001 block table

A complete per-ID 2001 table cannot be measured in this environment: the 1602
table in `BLOCKS.md` was produced by executing the live registry vector of a
running client in Unicorn, and the running game (1602) must not be touched.
No 2001 client was launched. What is statically established for 2001:

- The state encoding and the ID-remapping lookup are unchanged (byte-identical
  decode prologue and block-specific constants; same registry global in all
  copies).
- The 38-entry copy-index list is unchanged (same values, same order).
- Exactly two block records were added (`beanstalk`, `bean_leaf`), and five
  display names changed (section 2).
- The 1602 data-zero table (331 records) is therefore the 2001 table with:
  - `beanstalk` and `bean_leaf` inserted at definition indices just after
    `moss_block` (1602 record 301), shifting all later definition indices by +2;
  - the renamed displays;
  - no block removed from the pool.

To get a verified 2001 table, re-run the 1602 procedure (`_re/block_names.py` +
Unicorn against a live 2001 registry) on a 2001 client, or adapt
`_re/block_constructor_probe.py` (it is currently pinned to the 1207 hash).

## 4. Block states / offsets the servers and mods rely on

| Thing | 2001 status | Evidence / confidence |
|---|---|---|
| Chest block state `0x1b80` (= ID 110, data 0 = `chest_back`) | **Unchanged** | ID 110 < 256, pool order around `campfire_outchest_backwool_red` unchanged; decode unchanged. High confidence |
| `portal_stand` / `portal_stand_lit` (IDs 51/52) | **Unchanged** | both tokens still in the 2001 pool at the same relative place; IDs < 256 |
| Sign blocks | **No sign block exists in either build** | zero occurrences of `sign` in the block string pool of both binaries. Sign support lives outside the block registry (`src/signs/appearance.rs`, `src/signs/editor.rs`, `src/multiplayer/online_signs.rs` - present in both builds); 2001 adds a `Sign` variant to a network enum (`struct Signstruct FarLink...`) |
| Sign item 609 | **Not verified** | item IDs are the items feature; no sign block ID exists to compare against |
| Hub Home portal block `(64,65,64)` | **Not verified** | it is a world coordinate; `src/portalgame/hall_home.rs` exists in both builds. Static verification would need the hub world data or a decompiled constant, not done here |
| World accessor `0x1417009F0` (1602 `src/world.rs:339`, func `0x1417009D0`-`0x141700C87`) | **Moved, not pinned** | 2001 `src/world.rs:348` has 303 functions; the exact 2001 counterpart was not disambiguated |
| World accessor `0x1400F1180` (1602 `src/world/streamed.rs:45`, func `0x1400F0770`-`0x1400F1809`) | **Moved to `0x140118EC0`** (func `0x140118EC0`-`0x140119444`, `src_world_streamed_rs_45`) | matched by identical source file:line in the 2001 source map. Medium-high |
| World accessor `0x1416FB9E0` (1602 `src/world.rs:339`, func `0x1416FB7A0`-`0x1416FC9D7`) | **Moved, not pinned** | same ambiguity as above |

## 5. Confidence and gaps

High confidence:
- Constructor `0x140CE5E10`-`0x140CFC4A6`, pool `0x142722F48`, registry `0x1425E3F58`,
  lookup decode unchanged, copy list unchanged, +2 block records, the five renames.
- No sign block token in either build.

Medium confidence:
- Registry count 333 (inferred from 212 vs 210 pushes and +2 names).
- `magnetic_switch` display now `Magic Crystal` (literal dedup inference).

Gaps / unverified:
- Complete per-ID 2001 table and the 2001 data-variant remaps (ID 6/7/46/80/212,
  late records 320+) were not re-executed; they are assumed unchanged except for
  the +2 shift, which is not proven.
- Live 2001 registry contents, late-base value, and whether new records are
  placeable/rendered.
- The two `src/world.rs:339` accessor addresses.
- Hub Home portal coordinate `(64,65,64)` and sign item 609.
- `Ice` string after `Roots` and `magma_crystal_1` are unexplained new literals.

Tools used: `pefile` + `capstone` (Python 3.14), `.pdata` RUNTIME_FUNCTION parsing,
RIP-relative reference scanning, string-pool alignment, shared 2001 source map
`bn-2001\rust_source_map_2001.json`. No Binary Ninja project was built for this pass.

# Loot tables in build 2103 (2001 -> 2103 re-derivation)

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-21.

Read-only research for the build-2103 documentation pass. Baseline:
[`docs/builds/2001/loot-tables.md`](../2001/loot-tables.md) and the 1602 note
`.opencode-findings/chest-loot-tables-1602.md`.

Targets (both PE32+, image base `0x140000000`):

| build | size | SHA-256 |
|---|---:|---|
| 2103 | 54,910,976 | `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada` |
| 2001 | 54,460,928 | `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816` |

Method: exact byte-pattern search of the 2001 tables in the 2103 image, capstone
disassembly of the 2103 `src/loot.rs` roller, and the 2103 source map
(`bn-2103\rust_source_map_2103.json`). All addresses are preferred-base VAs.

## 1. Verdict: loot is still rolled client-side in 2103

1. **The roller is compiled in.** `src/loot.rs` has the same `src_loot_rs_596`
   container roller at **`0x1403AA3A0`-`0x1403AD7B7`** (2001
   `0x1403A2F90`-`0x1403A62BA`). `src/loot.rs:325` is at `0x1407D4910`.
2. **The chest block-state branch is unchanged** (capstone):
   `cmp eax, 0x1b80` at `0x1403AA707`, `0x1403AB5F4`, `0x1403AB7BC`.
   `0x1b80 >> 6 = 110`, the same lootable chest id as 1602/2001.
3. **The same position/world-seeded RNG** at `0x1403AB9CD`-`0x1403AB9F9`:
   `imul r8d, 0x9e3779b1` / `imul r11d, 0x85ebca77` / `imul eax, 0xc2b2ae3d` /
   `imul eax, 0x2c1b3c6d` / `movabs rax, 0x7402642370d36fca`, the same constants
   as 2001 (`0x1403A4532`-`0x1403A456E`) and 1602 `loot.rs.c:225-227`.
4. **The tables are still there** (section 2).
5. **The wire vocabulary is unchanged.** `seed_chest`, `open_live_chest`,
   `chest_opened`, `chest_part`, `edit_chest`, `shut_live_chest`, `get_chests`,
   `open_chest`, `close_chest`, `chests_changed`, `chest_refused`,
   `chest_prepared`, `chest_committed`, `chest_slots`, `chest_edited`,
   `grave_owned` and `pantry_stock` each occur exactly once in 2103, as in 2001.
   No frame carries loot tables.

## 2. 2001 -> 2103 diff

All 2001 tables were searched in the 2103 image by exact bytes.

### 2.1 Loot categories and enums

The serde name run `OverworldDungeonVillageHellSkyNormalStacksSingle` is the same
shape as 2001 (45 bytes, five families x three quantity modes). Not re-addressed
in this pass.

### 2.2 Chest block state: unchanged

`cmp eax, 0x1b80` at the three roller sites above.

### 2.3 Static item-id / weight tables

| table | 2001 | 2103 | result |
|---|---|---|---|
| main item table (56 u16) | `0x1426E0780` | **`0x142731028`** | **byte-identical**, including the two `625` entries (entry 5 and 8) |
| second item table (12 u16) | `0x1426E0838` | **`0x1427310E0`** | byte-identical |
| weighted item table | `0x1426E41C8` | **`0x142E01CC0`** | byte-identical: ids `500 800 950 995`, u64 weights `0 4 8 14 21`; second 4-id copy at `0x142E01578` |
| weight block | `0x1426D2E30` | **`0x142727DB0`** | rows 0-14 byte-identical (weight rows, u64 counts, tier/quantity rows); tail layout differs (below) |
| chest-loot filter (8 u16) | `0x1426DDFB2` | **`0x142703E68`, `0x14272DF48`, `0x142E1DEB0`, `0x142EDA880`** | identical `339 340 341 342 344 343 615 616`; 2103 has four copies (2001: three) |
| tier table | `0x1426E70F0` | **`0x142DE0730`** (byte array) | 18-byte array `01 02 03 04 02 04 06 08 0c 10 0e 0f 10 11 12 13 14 15` unchanged; the 2001 8-byte id prefix `1 259 2 4` is absent, preceded by rel32 jump-table entries `a1f3ffff a6f3ffff acf3ffff 00000000` |

The main item table is referenced from `0x14079FF28` (function `0x14079FB90`) and
`0x1407A0277` (function `0x1407A01C0`). As in 2001, the big roller does not
reference the table directly; the helper functions do (2001: `0x140934AB0`).

Weight block tail: 2001 rows 15-17 are `5602 0100...` / `f101 0100...` /
`0000 0100...` (u16 `0x256`, `0x1f1`); 2103 continues at `0x142727EB0` with a
repeat of rows 9-13 and then a 32-bit-relative dispatch table
(`fa8407fe 838507fe ...`). The semantic rows (0-14) are unchanged.

### 2.4 Protocol: chest / pantry messages

`pantry_stock` (introduced in 2001) is still present exactly once, alongside all
the 1602 chest message names. No new chest message was added 2001 -> 2103.

### 2.5 Mob drop tables

Mob drops live in `src/dimmobs/*`. Their tables were not re-derived in this pass
(entities work), and nothing in the loot section indicates a change.

## 3. What our servers would have to change

Both servers already implement the 1602/2001 loot contract (an unknown live chest
answers `items:null`, `seed_chest` is stored verbatim and broadcast with
`chests_changed`; `_re/server.py:5708-5733`, `docs/server/CHESTS.md:21-44`,
`docs/protocol/PROTOCOL.md:660-697`).

For 2103:

1. **No loot-table change is needed.** Every client-side loot table is unchanged
   from 2001, so the server stores whatever stacks the client sends.
2. **Item ids are stable** (0 added, 0 removed, 2 source-field changes), so no
   server loot or shop table keyed by item id needs updating for 2103.
3. **`pantry_stock`** is still unhandled by both servers (the 2001 open item); if
   pantry storage matters in multiplayer, both need a handler analogous to
   `seed_chest`.

## 4. Confidence and gaps

High confidence (direct binary evidence):
- Loot is still rolled client-side in 2103 (roller exists, chest branch, RNG
  constants, table reads).
- Every loot data table is byte-identical except the weight-block tail layout and
  the tier-table prefix; the chest filter gained a fourth copy.

Medium/low or unverified:
- The exact wire shape of `seed_chest` / `pantry_stock` in 2103 (needs a decompile
  of `shared_chests.rs` / `pantry.rs`).
- The semantic role of individual rows (inherited from 1602).
- `src/rareloot.rs` tables (4 functions in 2103, 3 in 2001) were not diffed.

# Loot tables in build 2001 (1602 -> 2001 re-derivation)

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Read-only research for the build-2001 documentation pass. Baseline note:
`.opencode-findings/chest-loot-tables-1602.md`.

Targets (both PE32+, image base `0x140000000`):

| build | path | size | SHA-256 |
|---|---|---|---|
| 2001 | `Pebble.exe (build 2001 install)` | 54,460,928 | `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816` |
| 1602 | `Pebble.exe (build 1602 baseline)` | 45,645,824 | `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd` |

Method: static table/string/byte-pattern work plus capstone disassembly of the
2001 `src/loot.rs` functions. The 2001 source map came from the shared pack
(`...\bn-2001\rust_source_map_2001.json`). The shared `.bndb` was not ready
during this pass, so no 2001 decompilation was done (see Gaps).

## 1. Verdict: loot is still rolled client-side in 2001

Yes. All three pieces of 1602 evidence survive in 2001:

1. **The roller is still compiled in.** `src/loot.rs` still has 6 functions in
   the 2001 source map (same count as 1602), including the big container-loot
   roller `src_loot_rs_596` at `0x1403a2f90`-`0x1403a62ba`
   (13,098 bytes; 1602 was `0x1403381e0`, 14,079 bytes). The other five:
   `0x1409337c0`, `0x1409351d0`, `0x140935880`, `0x140935ab0` (all `loot.rs:325/326/...`).
2. **The chest block-state branch is unchanged.** In the 2001 roller
   (capstone):
   - `0x1403a3301: and eax, 0xffc0` / `0x1403a3306: cmp eax, 0x1b80`
   - `0x1403a418a: and eax, 0xffc0` / `0x1403a418f: cmp eax, 0x1b80`
   - `0x1403a431f: and eax, 0xffc0` / `0x1403a4324: cmp eax, 0x1b80`
   `0x1b80 >> 6 = 110`, the same chest block id the 1602 baseline documented
   (`_re/decompiled/rust/src/loot.rs.c:181`, `:190`, `:1035`, `:1654`, `:1658`).
3. **The same position/world-seeded RNG.** 2001 `0x1403a4532`-
   `0x1403a456e`:
   `imul eax, r8d, 0x9e3779b1` / `imul edx, r11d, 0x85ebca77` /
   `imul eax, ecx, 0xc2b2ae3d` / `xor`-shift / `imul eax, ecx, 0x2c1b3c6d` /
   `movabs rax, 0x7402642370d36fca` / `xor r10, rax` / `xor r10, rcx`, with the
   world seed loaded at `0x1403a44d6` (`mov r10, [r14 + 0xec90]`; 1602 read
   `result_10 + 0x1e00`). Same constants as `loot.rs.c:225-227`.
4. **The tables are still there and still referenced by that code**
   (`0x1426e0780`, `0x1426d2e60`, `0x1426ddfb2`; see section 2).
5. **The wire vocabulary is unchanged.** The 2001 name pool still contains
   `seed_chest` (`0x142e566ea`), `open_live_chest` (`0x142e566cf`),
   `chest_opened` (`0x142e59a7b`), `chest_part`, `edit_chest`,
   `shut_live_chest`, `get_chests`, `open_chest`, `close_chest`,
   `chests_changed`, `chest_refused`, `chest_prepared`, `chest_committed`,
   `chest_slots`, `chest_edited`, `grave_owned` - each exactly once, as in 1602.
   No frame carries loot tables in 1602 or 2001.

`src/chests.rs` (1 function), `src/multiplayer/shared_chests.rs` (8) and
`src/rareloot.rs` (3) are also still present (1602: 1 / 9 / 4).

## 2. 1602 -> 2001 diff

### 2.1 Loot categories and enums: unchanged

The serde name run is byte-identical (45 bytes):
`OverworldDungeonVillageHellSkyNormalStacksSingle`.

| | 1602 | 2001 |
|---|---|---|
| variant names | `0x1425c3540` | `0x1426dafb8` |
| `Normal`/`Stacks`/`Single` slice entries | `0x1425c3570` | `0x1426dafe8` |
| struct field names | `Profile family quantity` (`0x1425c35a0`/`a7`/`ad`) | `Profile quantity` at `0x1426db018`/`0x1426db01f`, plus `family` at `0x1426dacf5` |

The 2001 field pointers parse to exactly the 1602 set: `Normal, Stacks,
Single`, `Profile`, `family`, `quantity`, `Overworld, Dungeon, Village, Hell,
Sky`. `family` is merely deduplicated into the shared item-registry string block
at `0x1426dacf5` in 2001, so the "Profilequantity" run next to the variant names
is not a schema change. Five families x three quantity modes, same as 1602.

### 2.2 Chest block state: unchanged

`state & 0xffc0 == 0x1b80` in the 2001 roller (section 1). This is a
registry-encoded block state, so it says the client still treats block 110 as
the lootable chest.

### 2.3 Static item-id / weight tables (complete 2001 tables)

All addresses are preferred-base VAs in 2001; the 1602 address is the matching
table from the baseline note.

**Main item table** - 2001 `0x1426e0780` (1602 `0x1425c9778`), 56 u16:

```
287 291 288 290 289 625   1   2 625   2   4 256   1   7 295   1
  5 262   1   3 263   1   3   2   1   4  10   2   9 257   2   6
300   4  14 286   1   1 309   1   1 275   2   5 300   8  23 286
  1   1 309   1   1 258   1   2
```

1602 is identical except **entry 5 and entry 8: `557` -> `625`**. These are the
only two byte differences in the table (the rest of the 0xb8-byte region differs
only in relocated pointers). Sub-table references used by the code are at the
same relative offsets: `0x1426e0796` (+0x16), `0x1426e07b4` (+0x34),
`0x1426e07d2` (+0x52) - 1602 `0x1425c978e`/`0x1425c97ac`/`0x1425c97ca`.

**Second item table** - 2001 `0x1426e0838` (1602 `0x1425c9830`), 12 u16,
byte-identical:

```
672 597 310 307 495 500 297 496 37 491 490 490
```

**Weighted item table** - 2001 `0x1426e41c8` (1602 `0x1425cd918`):
item ids `500 800 950 995`, then u64 cumulative weights `0 4 8 14 21`.
Byte-identical except the trailing relocated pointer.

**Weight block** - 2001 `0x1426d2e30`-`0x1426d2fa0` (1602
`0x1425b40d0`-...), 0x170 bytes, **byte-identical**. It contains

- u16 weight rows: `[295,10,258,259]`, `[263,309,309,309]`,
  `[262,257,275,286]`, `[256,257,258,261]`, `[262,10,275,286]`
- u64 counts: `[1,3,5,7,3,5,2,5,2,4]`
- and the tier/quantity rows `[1,3,300,14,35,286,1,1]`,
  `[1,1,259,1,2,261,1,2]`, `[3,7,300,25,66,286,1,2]`,
  `[1,2,259,2,4,261,2,4]`.

The 2001 code loads this block at the same 16-byte strides as 1602
(`0x1426d2e30 ... 0x1426d2eb0`, dumped identical).

**Chest-loot item filter** - 8 u16, identical and still referenced by the 2001
roller: 2001 `0x1426ddfb2` (1602 `0x1425c5268`)

```
339 340 341 342 344 343 615 616
```

The other two copies are at `0x1426a0df8` and `0x1427209a0` (1602
`0x142523316`, `0x142538110`), same 16 bytes.

**Tier table** - 2001 `0x1426e70f0`: `1 259 2 4` followed by the byte array
`01 02 03 04 02 04 06 08 0c 10 0e 0f 10 11 12 13 14 15`. The byte array is
identical to 1602 `0x1425151b0` and `0x1427bbb78`; only the 8-byte item-id
prefix is new (1602 stored the array alone, preceded by a jump table/zeros).

**Dispatch/jump tables** - 2001 `0x1426d2fc0`, `0x1426d2fd4`, `0x1426d2fe8`,
`0x1426d2ffc`, `0x1426d3010`, `0x1426d3020`, `0x1426d3034` (1602 region
`0x1425b4288`). These hold 32-bit relative offsets, so they are not
byte-comparable across builds; their repeat pattern (many duplicated targets) is
the same shape as 1602. The three 1602 family/chest-kind dispatch tables
(`0x14235187c`, `0x1423518a4`, `0x1423518cc`) likewise cannot be byte-compared;
their 2001 equivalents were not located without `.bndb` xrefs.

### 2.4 Protocol: one new chest/pantry message

The flattened name pool (1602 `0x14237d8a0`, 2001 `0x142e56420` per
`build-2001-drift.md`) around the chest messages:

- 1602: `... get_chests open_chest cell chest_part store close_chest changed
  open_live_chest seed_chest edit_chest game edit slot item shut_live_chest ...`
- 2001: `... get_chests open_chest cell chest_part store close_chest changed
  open_live_chest pantry_stock seed_chest edit_chest game edit slot
  shut_live_chest ...`

`pantry_stock` (`0x142e566de`) is new in 2001 (0 hits in 1602) and a new
module string `src/multiplayer/pantry.rs` exists at `0x1426b7f48` (no pantry
module in 1602). The `item` name is gone from the 2001 pool (the drift note
lists it as an alignment delete), so `slot` + `shut_live_chest` is the same
`slot` field, not a rename to `slots`. The `seed_chest` shape itself could not be
re-derived without decompilation, but the message name, the `shared_chests.rs`
module and its functions are still present.

### 2.5 Mob drop tables

Neither build has a dedicated `*drops*` module; mob drops live in the
`src/dimmobs/*` modules. All 2001 modules are still present (source map):
`lurker` (13 locations), `crawl` (15), `fish` (25), `gazer` (13), `kin` (34),
`potling` (21), `paintling` (2), `traits` (2). The baseline note never
documented their drop tables, and re-deriving them is the entities/mobs work,
not loot - not done here.

## 3. What our servers would have to change

Both servers already implement the 1602 loot contract: an unknown live chest
answers `items:null`, and `seed_chest` is stored verbatim and broadcast with
`chests_changed` (`_re/server.py:5708-5733`, C#
`GameServer.World.cs:1542-1604`, `GameServer.Handle.cs:105-106`,
`docs/server/CHESTS.md:21-44`, `docs/protocol/PROTOCOL.md:660-697`).

For 2001:

1. **`seed_chest`: no change expected.** The item-id renumber 557 -> 625 does
   not matter: the server stores whatever stacks the client sends (including
   `data`, `trim`, `mat`, `origin`). The wire shape is the open question
   (section 4), not the data.
2. **`pantry_stock`: new, currently unhandled.** `rg pantry_stock` matches
   nothing in `znw_pb-server` or `_re/server.py`; the default branch would log
   and drop it. If pantry storage matters in multiplayer, both servers need a
   handler (likely analogous to `seed_chest`/chest persistence, keyed by
   realm + position). Its exact shape must be derived from the 2001 serializer
   before implementing.
3. **Chest block ids** are a server constant (`CHEST_BLOCK_IDS`
   `{35,37,110,237,255}`) and are not decided by the client's `0x1b80` branch;
   if the 2001 registry renumbers blocks, that belongs to the block/item agent.

No server-side loot generation is needed: the tables are still in the client.

## 4. Confidence and gaps

High confidence (direct binary evidence):

- Loot is still rolled client-side in 2001: the `src/loot.rs` roller exists,
  still branches on `state & 0xffc0 == 0x1b80`, still uses the 1602 RNG
  constants, and still reads the same item/weight tables.
- The family/quantity enum set is unchanged (`Overworld/Dungeon/Village/Hell/
  Sky` x `Normal/Stacks/Single`; struct fields `Profile/family/quantity`).
- Every loot data table the 1602 note documented is byte-identical in 2001
  except the item id `557 -> 625` (2 entries) in the main item table at
  `0x1426e0780`. The weight block (`0x1426d2e30`, 0x170 bytes), the second item
  table (`0x1426e0838`), the weighted table (`0x1426e41c8`) and the 8-id chest
  filter (`0x1426ddfb2`) are identical.
- All chest wire message names survive; `pantry_stock` is the only new one.

Medium/low confidence or unverified:

- The exact wire shape of `seed_chest` and `pantry_stock` in 2001 (field names
  and whether `items:null` still triggers the client upload). This needs the
  `.bndb` and a decompile of `shared_chests.rs` / `pantry.rs`.
- The semantic role of individual tables (weights vs. counts vs. ids) is
  inherited from 1602's decompilation and inferred from shape; only the
  contents were diffed here.
- `src/rareloot.rs` tables were not diffed (3 functions in 2001 vs 4 in 1602).
- Jump/dispatch tables were not compared entry-by-entry (relative offsets).
- What item id 625 is (item registry is another agent's deliverable). Note the
  1602 capture seeded a chest with id 557 (`session-20261220-105744.jsonl:86689`),
  i.e. the same item is likely 625 in 2001.
- No 2001 decompilation was done: the shared `.bndb`
  (`...\bn-2001\Pebble-2001.bndb`) was not ready during this pass.

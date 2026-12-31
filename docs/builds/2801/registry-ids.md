# Registry ids: build 2301 vs build 2801 (blocks and items)

> Static analysis only (no game launched, no code edited). Harvested 2026-12-31.
> Machine-readable data: `_re/registry_ids_2301_vs_2801.json`.
> Canonical deliverable copy: `docs/builds/2801/registry-ids.md`.

Targets (SHA-256 re-measured before the analysis):

- **2301** `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`, 54,808,064 bytes,
  SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`.
- **2801** `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
  64,183,808 bytes, SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`.

## 0. Verdict (executive summary)

**No block id and no item id was renumbered between 2301 and 2801.**

| registry | 2301 | 2801 | verdict |
|---|---|---|---|
| Block definition vector | 333 records, constructor `0x1419628B0` | 333 records, constructor `0x14109BB70` | identical order and tokens; one display rename: record 239 `Steam Tank` -> `Tank` |
| Block lookup (u16 state -> record) | `0x141961DF0`, 65,536 states | `0x14109B420`, 65,536 states | 172 states resolve to a different name (all data variants of id 46, 48, 58, the 239 rename and the new id 756); **id 53 (water) is identical: state 3392 -> `water` / `Water`** |
| Item definition table | `0x142E2D228`, 500 records, ids 256-755 | `0x14371F958`, 560 records, ids 256-815 | ids 256-755 unchanged (0 moved); 69 field changes (50 fish token renames, 6 retired, 12 source edits, 1 slot edit); 60 new items 756-815 |
| Item id 609 | `wooden_sign`, kind `Prop`, source `craft`, record `0x142E35688` | `wooden_sign`, kind `Prop`, source `craft`, record `0x143727DB8` | **unchanged (Wooden Sign)** |
| Item id 344 | `canvas_3x2`, record `0x142E2F328` | `canvas_3x2`, record `0x143721A58` | **unchanged (Long Canvas (3x2))** |

Key consequences:

1. The Hub's water is **water (id 53)** on both 2301 and 2801. The Hub's base cells use only
   11 distinct states (id 0, 1, 3, 4, 5, 7, 53, 79, 81, 102, 212) and none of them is among the
   172 states that resolve differently on 2801 (section 4).
2. The server's `HubRules.ClientSignItemId = 609` no longer matches what the **2801** client
   reports on the Hub floor: the 2801 client sends `drop_ground_item` with `stack.id = 344`
   (`canvas_3x2`, carrying a gzip/base64 canvas record), not 609. This is a *different item*, not
   a shifted sign id (section 5).
3. The one real id shift in the registry history is **1602 -> 2301 (+2 from id 302)** because
   `beanstalk` and `bean_leaf` were inserted at records 302/303 (331 -> 333 records). That shift
   is already present on 2301 and is not a 2801 change. It affects no entry of the server's
   `BuildBlockStateNames` (all its ids are <= 212) but it does make the 1602-derived
   `_re/block_names.py` wrong for ids 302..330 on both 2301 and 2801 (section 2.4).

## 1. Method

- PE parsed with `_re/item_catalog.pe_sections`. Image base `0x140000000` in both builds.
  Sections: 2301 `.text` VA `0x140001000` raw `0x400` (`0x2625950`), `.rdata` VA `0x1426C0000` raw
  `0x26BE800` (`0xACCA00`); 2801 `.text` VA `0x140001000` raw `0x400` (`0x2DCC600`), `.rdata` VA
  `0x142E69000` raw `0x2E67200` (`0xBB0000`).
- **Item table**: located by the 2001/2103/2301 invariant (`docs/builds/2301/content.md` section 1.1):
  `0x60`-byte records whose `+0x48` qword has `low16 == 0x100 + index` for a long consecutive run.
  Fields read: `+0x08/+0x10` token ptr/len, `+0x18/+0x20` slot, `+0x28/+0x30` kind, `+0x38/+0x40`
  source, `+0x48` packed word (`low16` = item id). The scan was run unchanged on both exes.
- **Block registry**: both builds build the registry at startup in a constructor that pushes
  64-byte records (token ptr/len, display ptr/len, texture, render flags) into a stack vector.
  I emulated each constructor in Unicorn from its entry to the end of the record-push phase and
  read the vector:
  - 2301: `0x1419628B0` (`.pdata` `0x1419628B0..0x141978D15`, size `0x16465`), stop `0x141975B09`,
    vector at `[rsp+0x50]`, length `[rsp+0x58]`.
  - 2801: `0x14109BB70` (`.pdata` `0x14109BB70..0x1410B2E50`, size `0x172E0`), stop `0x1410AEDA9`,
    same stack layout.
  - Modeled calls: vector-grow (2301 `0x140C819B0` / 2801 `0x140F2A320`), texture-name `format!`
    (2301 `0x142603C30` / 2801 `0x142DAA7B0`), texture lookup (2301 `0x140C70D00` / 2801
    `0x141C24BA0`), dealloc (2301 `0x141AE8C70` / 2801 `0x14228F840`), memcpy (2301 `0x1426253A0` /
    2801 `0x142DCBF20`), alloc (2301 `0x141AE8C60` / 2801 `0x14228F830`), no-op (2301 `0x141AE8CA0` /
    2801 `0x14228F870`), placeholder-return (2301 `0x1418794B0` / 2801 `0x140FD6820`). Code executed
    as-is: record builder (`0x141879650` / `0x140FD69C0`), late-range builder (`0x14063B100` /
    `0x140797BE0`) and its loop (`0x14142CF60` / `0x141670530`).
- **Block lookup**: emulated the lookup function on every u16 state `0..65535` with the emulated vector
  installed in the vector globals: 2301 `0x141961DF0` (globals `0x142629DC0` ptr, `0x142629DC8` len,
  init flag `0x14262A050`, late base `0x14341A1C0` = 327); 2801 `0x14109B420` (globals
  `0x142DCE138` ptr, `0x142DCE140` len, init flag `0x142DCE448`, late base `0x143D06088` = 327).
  The 2801 lookup calls two pure helpers that are executed as-is: `0x1410CC0B0` and `0x1410FCAF0`.
  In 2301 the same lookup is inlined in 9 copies (all reference the same globals and each has its
  own copy of the id jump table, e.g. `0x1404D2EA0`, `0x140637D30`, `0x1407F0250`,
  `0x140B248D0`, `0x140D95610`, `0x1410F6500`, `0x1414948D0`, `0x1417A5680`, `0x141961DF0`);
  the emulated one is the copy next to the constructor. 2801 has no copy of the 2301 prologue
  bytes (`44 0F B7 D1 45 89 D1 41 83 E1 3F 41 C1 EA 06` count 9 in 2301, 0 in 2801) because the
  2801 lookup was rewritten around the shared helpers.
- **Server data**: `hall_cells.txt` / `hub_arena_cells.txt` decoded as base64 `<HHBH` 7-byte cells
  (no extended cells were present), matching `docs/protocol/PROTOCOL.md:284-287`.

## 2. Block registry

### 2.1 The 333 records (both builds)

The constructor of each build pushes **333** records. Comparing every field (token, display name and
the render-flag bytes `+0x2C..+0x3F`; the texture word was mocked to 0):

- **0 records added, 0 removed, 0 reordered** between 2301 and 2801.
- **1 record changed**: index 239, token `steam_battery` unchanged, display `Steam Tank` -> `Tank`.
  All other records are byte-identical apart from internal string pointers.
- Record 0 = `air`/`Air`, 1 = `stone`/`Stone`, 2 = `cobble`/`Cobblestone`, 3 = `dirt`/`Dirt`,
  4 = `grass`/`Grass Block`, 5 = `sand`/`Sand`, 6 = `planks`/`Oak Planks`, 7 = `log`/`Oak Log`,
  8 = `glass`/`Glass`, 9 = `bedrock`/`Bedrock`, 10 = `torch`/`Torch`, ..., 53 = `water`/`Water`,
  54 = `lava`/`Lava` in both.

1602 comparison: build 1602 had **331** records (`_re/block_names.py`). 2301/2801 have **333**:
`beanstalk` and `bean_leaf` sit at records 302 and 303, so every 1602 id from 302 to 330 is
**+2 on 2301 and on 2801** (e.g. 1602 `heart_crystal` 302 -> 304; 1602 `tnt_barrel` 330 -> 332).
The 2301 constructor has 333 records and the 2801 constructor has 333 records, so this +2 shift is
**not** a 2801 change: it is present already on 2301 (and 2001/2103 per
`docs/builds/2001/items.md` section 3.1, which lists the 6 added items 750-755).

### 2.2 Lookup over all 65,536 states

Both lookups decode `data = state & 0x3F`, `block_id = state >> 6` (2301 constants
`cmp r10w,0x46`, `cmp r10d,0x55`, `cmp r11d,0xa80`, `cmp dl,0x30`, `cmp r9b,0x2f`; 2801 keeps the
same special ids with a rewritten function: `cmp di,0x46`, `cmp edi,0x55`, `cmp r8d,0xa80`,
`cmp bl,0x2f`, plus a new `cmp edx,0x2f4` (id 756) and a new id-46 data 40..63 special).

Number of states whose lookup result differs by resolved name (2301 vs 2801): **172**:

| block id | data | 2301 resolves to | 2801 resolves to | states |
|---:|---|---|---|---:|
| 46 | 40-63 | `iron_bars` / Iron Bars (record 328) | static special record `0x142DCE178` (empty at rest) | 24 |
| 48 | 35, 42, 43 | `mossy_cobble` / Mossy Cobblestone (record 48) | `moss_block` / Moss Block (record 301) | 3 |
| 58 | 34-39, 42-47, 52-55, 57 | `gravel` / Gravel (record 58) | `ash_block` / Ash Block (record 298) | 17 |
| 239 | 0-63 | `steam_battery` / Steam Tank (record 239) | `steam_battery` / Tank (record 239) | 64 |
| 756 | 0-63 | out of range -> Air (record 0) | static special record `0x142DCE238` (new id) | 64 |

Additional 45 states differ only in which static placeholder VA is returned for identical
placeholder records (id 42 data 32-52/54-62, id 70 data 24-27 and 28-31, id 85 data 16-22),
i.e. 217 state results differ in total, 172 by name. The static placeholder records are
once-cell records filled at runtime, so their names are not recoverable statically (marked
unverified below).

**Water is unchanged:** state 3392 (id 53, data 0) -> record 53 `water` / `Water` in both 2301 and
2801. Every one of the 64 states of id 53 resolves identically in both builds.

### 2.3 Complete block table (333 records, identical ids in 2301 and 2801)

`1602 id` is the matching id in `_re/block_names.py` (1602). `-` = no record in 1602.

| id (2301 = 2801) | token | display 2301 | display 2801 | 1602 id | note |
|---:|---|---|---|---:|---|
| 0 | `air` | Air | Air | 0 | used by hall_cells.txt; used by hub_arena_cells.txt |
| 1 | `stone` | Stone | Stone | 1 | used by hall_cells.txt; used by hub_arena_cells.txt |
| 2 | `cobble` | Cobblestone | Cobblestone | 2 |  |
| 3 | `dirt` | Dirt | Dirt | 3 | used by hall_cells.txt |
| 4 | `grass` | Grass Block | Grass Block | 4 | used by hall_cells.txt; used by hub_arena_cells.txt |
| 5 | `sand` | Sand | Sand | 5 | used by hall_cells.txt |
| 6 | `planks` | Oak Planks | Oak Planks | 6 |  |
| 7 | `log` | Oak Log | Oak Log | 7 | used by hall_cells.txt |
| 8 | `glass` | Glass | Glass | 8 |  |
| 9 | `bedrock` | Bedrock | Bedrock | 9 |  |
| 10 | `torch` | Torch | Torch | 10 |  |
| 11 | `` | *empty* | *empty* | 11 |  |
| 12 | `` | *empty* | *empty* | 12 |  |
| 13 | `` | *empty* | *empty* | 13 |  |
| 14 | `` | *empty* | *empty* | 14 |  |
| 15 | `box` | Storage Pouch | Storage Pouch | 15 |  |
| 16 | `clay_pot` | Clay Pot | Clay Pot | 16 |  |
| 17 | `crate` | Crate | Crate | 17 |  |
| 18 | `white_pouch` | White Pouch | White Pouch | 18 |  |
| 19 | `` | *empty* | *empty* | 19 |  |
| 20 | `` | *empty* | *empty* | 20 |  |
| 21 | `` | *empty* | *empty* | 21 |  |
| 22 | `` | *empty* | *empty* | 22 |  |
| 23 | `` | *empty* | *empty* | 23 |  |
| 24 | `` | *empty* | *empty* | 24 |  |
| 25 | `` | *empty* | *empty* | 25 |  |
| 26 | `` | *empty* | *empty* | 26 |  |
| 27 | `` | *empty* | *empty* | 27 |  |
| 28 | `` | *empty* | *empty* | 28 |  |
| 29 | `` | *empty* | *empty* | 29 |  |
| 30 | `` | *empty* | *empty* | 30 |  |
| 31 | `` | *empty* | *empty* | 31 |  |
| 32 | `` | *empty* | *empty* | 32 |  |
| 33 | `` | *empty* | *empty* | 33 |  |
| 34 | `placed_backpack` | Backpack | Backpack | 34 |  |
| 35 | `chest` | Chest | Chest | 35 |  |
| 36 | `campfire` | Campfire | Campfire | 36 |  |
| 37 | `genie_chest` | Dimensional Chest | Dimensional Chest | 37 |  |
| 38 | `farmland` | Farmland | Farmland | 38 |  |
| 39 | `wheat_crop` | Wheat Crop | Wheat Crop | 39 |  |
| 40 | `mushroom` | Mushroom | Mushroom | 40 |  |
| 41 | `workbench` | Workbench | Workbench | 41 |  |
| 42 | `anvil` | Anvil | Anvil | 42 |  |
| 43 | `placed_lantern` | Lantern | Lantern | 43 |  |
| 44 | `mob_ice` | Block of Ice | Block of Ice | 44 |  |
| 45 | `rail` | Rail | Rail | 45 |  |
| 46 | `minecart_model` | Minecart | Minecart | 46 | lookup: data 40-63 differs on 2801 |
| 47 | `bone_cage` | Bone Cage | Bone Cage | 47 |  |
| 48 | `mossy_cobble` | Mossy Cobblestone | Mossy Cobblestone | 48 | lookup: data 35,42,43 differ on 2801 |
| 49 | `canvas` | Canvas | Canvas | 49 |  |
| 50 | `door` | Wooden Door | Wooden Door | 50 |  |
| 51 | `portal_stand` | Portal Stand | Portal Stand | 51 |  |
| 52 | `portal_stand_lit` | Portal Stand | Portal Stand | 52 |  |
| 53 | `water` | Water | Water | 53 | used by hall_cells.txt; Hub water = state 3392 |
| 54 | `lava` | Lava | Lava | 54 |  |
| 55 | `hardened_clay` | Hardened Clay | Hardened Clay | 55 |  |
| 56 | `clay` | Clay | Clay | 56 |  |
| 57 | `sandstone` | Sandstone | Sandstone | 57 |  |
| 58 | `gravel` | Gravel | Gravel | 58 | lookup: data 34-39,42-47,52-55,57 differ on 2801 |
| 59 | `magma_stone` | Magma Stone | Magma Stone | 59 |  |
| 60 | `blue_mushroom` | Blue Mushroom | Blue Mushroom | 60 |  |
| 61 | `mud` | Mud | Mud | 61 |  |
| 62 | `giant_mushroom` | Giant Mushroom | Giant Mushroom | 62 |  |
| 63 | `iron_ore` | Iron Ore | Iron Ore | 63 |  |
| 64 | `gold_ore` | Gold Ore | Gold Ore | 64 |  |
| 65 | `copper_ore` | Copper Ore | Copper Ore | 65 |  |
| 66 | `mycelium` | Mycelium | Mycelium | 66 |  |
| 67 | `cave_foliage` | Cave Foliage | Cave Foliage | 67 |  |
| 68 | `vine` | Cave Vine | Cave Vine | 68 |  |
| 69 | `mycelium_vine` | Mycelium Vine | Mycelium Vine | 69 |  |
| 70 | `coal_ore` | Coal Ore | Coal Ore | 70 |  |
| 71 | `purple_lichen` | Glow Lichen | Glow Lichen | 71 |  |
| 72 | `purple_mushroom` | Purple Mushroom | Purple Mushroom | 72 |  |
| 73 | `giant_purple_mushroom` | Giant Purple Mushroom | Giant Purple Mushroom | 73 |  |
| 74 | `purple_vine` | Purple Vine | Purple Vine | 74 |  |
| 75 | `purple_foliage` | Lichen Sprouts | Lichen Sprouts | 75 |  |
| 76 | `magma_crystal` | Magic Crystal | Magic Crystal | 76 |  |
| 77 | `lichen_grass` | Lichen Grass | Lichen Grass | 77 |  |
| 78 | `tree_log` | Log | Log | 78 |  |
| 79 | `leaves` | Oak Leaves | Oak Leaves | 79 | used by hall_cells.txt |
| 80 | `sapling` | Oak Sapling | Oak Sapling | 80 |  |
| 81 | `short_grass` | Short Grass | Short Grass | 81 | used by hall_cells.txt |
| 82 | `maple_leaves` | Purple Maple Leaves | Purple Maple Leaves | 82 |  |
| 83 | `maple_sapling` | Maple Sapling | Maple Sapling | 83 |  |
| 84 | `magma_crystal_block` | Magic Crystal Block | Magic Crystal Block | 84 |  |
| 85 | `snow_layer` | Snow | Snow | 85 |  |
| 86 | `snowy_grass` | Snowy Grass Block | Snowy Grass Block | 86 |  |
| 87 | `pine_leaves` | Pine Needles | Pine Needles | 87 |  |
| 88 | `frost_grass` | Frosty Grass | Frosty Grass | 88 |  |
| 89 | `redwood_log` | Redwood Log | Redwood Log | 89 |  |
| 90 | `redwood_leaves` | Redwood Leaves | Redwood Leaves | 90 |  |
| 91 | `mangrove_log` | Mangrove Log | Mangrove Log | 91 |  |
| 92 | `hanging_vine` | Hanging Vine | Hanging Vine | 92 |  |
| 93 | `lily_pad` | Lily Pad | Lily Pad | 93 |  |
| 94 | `lily_flower` | Flowering Lily Pad | Flowering Lily Pad | 94 |  |
| 95 | `giant_lily_pad` | Giant Lily Pad | Giant Lily Pad | 95 |  |
| 96 | `wool` | Wool | Wool | 96 |  |
| 97 | `cactus` | Cactus | Cactus | 97 |  |
| 98 | `fallen_log` | Fallen Log | Fallen Log | 98 |  |
| 99 | `roots` | Roots | Roots | 99 |  |
| 100 | `ice` | Ice | Ice | 100 |  |
| 101 | `mushroom_cap` | Mushroom Cap | Mushroom Cap | 101 |  |
| 102 | `snow_block` | Snow Block | Snow Block | 102 | used by hall_cells.txt |
| 103 | `` | Oak Planks | Oak Planks | 103 |  |
| 104 | `mushroom_stem` | Mushroom Stem | Mushroom Stem | 104 |  |
| 105 | `stone_bricks` | Stone Bricks | Stone Bricks | 105 |  |
| 106 | `sandstone_bricks` | Sandstone Bricks | Sandstone Bricks | 106 |  |
| 107 | `polished_stone` | Polished Stone | Polished Stone | 107 |  |
| 108 | `clay_bricks` | Clay Bricks | Clay Bricks | 108 |  |
| 109 | `campfire_out` | Campfire | Campfire | 109 |  |
| 110 | `chest_back` | Chest | Chest | 110 |  |
| 111 | `wool_red` | Red Wool | Red Wool | 111 |  |
| 112 | `wool_blue` | Blue Wool | Blue Wool | 112 |  |
| 113 | `wool_yellow` | Yellow Wool | Yellow Wool | 113 |  |
| 114 | `wool_green` | Green Wool | Green Wool | 114 |  |
| 115 | `wool_light_blue` | Light Blue Wool | Light Blue Wool | 115 |  |
| 116 | `wool_purple` | Purple Wool | Purple Wool | 116 |  |
| 117 | `wool_orange` | Orange Wool | Orange Wool | 117 |  |
| 118 | `bed` | Bed | Bed | 118 |  |
| 119 | `chalkstone` | Chalkstone | Chalkstone | 119 |  |
| 120 | `cinderstone` | Cinderstone | Cinderstone | 120 |  |
| 121 | `` | *empty* | *empty* | 121 |  |
| 122 | `` | *empty* | *empty* | 122 |  |
| 123 | `` | *empty* | *empty* | 123 |  |
| 124 | `` | *empty* | *empty* | 124 |  |
| 125 | `cloudbloom` | Cloudbloom | Cloudbloom | 125 |  |
| 126 | `honeyreed` | Honeyreed | Honeyreed | 126 |  |
| 127 | `glowsprout` | Glowsprout | Glowsprout | 127 |  |
| 128 | `cinderfern` | Cinderfern | Cinderfern | 128 |  |
| 129 | `` | *empty* | *empty* | 129 |  |
| 130 | `` | *empty* | *empty* | 130 |  |
| 131 | `` | *empty* | *empty* | 131 |  |
| 132 | `` | *empty* | *empty* | 132 |  |
| 133 | `` | *empty* | *empty* | 133 |  |
| 134 | `` | *empty* | *empty* | 134 |  |
| 135 | `` | *empty* | *empty* | 135 |  |
| 136 | `` | *empty* | *empty* | 136 |  |
| 137 | `` | *empty* | *empty* | 137 |  |
| 138 | `` | *empty* | *empty* | 138 |  |
| 139 | `` | *empty* | *empty* | 139 |  |
| 140 | `` | *empty* | *empty* | 140 |  |
| 141 | `` | *empty* | *empty* | 141 |  |
| 142 | `` | *empty* | *empty* | 142 |  |
| 143 | `` | *empty* | *empty* | 143 |  |
| 144 | `` | *empty* | *empty* | 144 |  |
| 145 | `` | *empty* | *empty* | 145 |  |
| 146 | `` | *empty* | *empty* | 146 |  |
| 147 | `` | *empty* | *empty* | 147 |  |
| 148 | `` | *empty* | *empty* | 148 |  |
| 149 | `` | *empty* | *empty* | 149 |  |
| 150 | `` | *empty* | *empty* | 150 |  |
| 151 | `` | *empty* | *empty* | 151 |  |
| 152 | `` | *empty* | *empty* | 152 |  |
| 153 | `` | *empty* | *empty* | 153 |  |
| 154 | `` | *empty* | *empty* | 154 |  |
| 155 | `` | *empty* | *empty* | 155 |  |
| 156 | `` | *empty* | *empty* | 156 |  |
| 157 | `` | *empty* | *empty* | 157 |  |
| 158 | `` | *empty* | *empty* | 158 |  |
| 159 | `` | *empty* | *empty* | 159 |  |
| 160 | `` | *empty* | *empty* | 160 |  |
| 161 | `` | *empty* | *empty* | 161 |  |
| 162 | `` | *empty* | *empty* | 162 |  |
| 163 | `` | *empty* | *empty* | 163 |  |
| 164 | `` | *empty* | *empty* | 164 |  |
| 165 | `glow_vine` | Glow Vine | Glow Vine | 165 |  |
| 166 | `green_mushroom` | Green Mushroom | Green Mushroom | 166 |  |
| 167 | `giant_green_mushroom` | Giant Green Mushroom | Giant Green Mushroom | 167 |  |
| 168 | `mycelium_leaves` | Mycelium Leaves | Mycelium Leaves | 168 |  |
| 169 | `cold_stone` | Cold Stone | Cold Stone | 169 |  |
| 170 | `ice_stone` | Ice Stone | Ice Stone | 170 |  |
| 171 | `` | *empty* | *empty* | 171 |  |
| 172 | `` | *empty* | *empty* | 172 |  |
| 173 | `pale_log` | Pale Log | Pale Log | 173 |  |
| 174 | `black_ice` | Black Ice | Black Ice | 174 |  |
| 175 | `icy_lava` | Icy Lava | Icy Lava | 175 |  |
| 176 | `black_snow` | Black Snow | Black Snow | 176 |  |
| 177 | `crimson_stem` | Crimson Stem | Crimson Stem | 177 |  |
| 178 | `crimson_cap` | Crimson Leaves | Crimson Leaves | 178 |  |
| 179 | `crimson_moss` | Crimson Moss | Crimson Moss | 179 |  |
| 180 | `sulfur` | Sulfur Block | Sulfur Block | 180 |  |
| 181 | `basalt` | Basalt | Basalt | 181 |  |
| 182 | `keep_bricks` | Keep Bricks | Keep Bricks | 182 |  |
| 183 | `ember_bricks` | Ember Bricks | Ember Bricks | 183 |  |
| 184 | `rime_crystal_block` | Crystal Block | Crystal Block | 184 |  |
| 185 | `bone_block` | Bone Block | Bone Block | 185 |  |
| 186 | `soot` | Soot | Soot | 186 |  |
| 187 | `red_cactus` | Red Cactus | Red Cactus | 187 |  |
| 188 | `coral` | Coral | Coral | 188 |  |
| 189 | `coral_green` | Green Coral | Green Coral | 189 |  |
| 190 | `coral_blue` | Blue Coral | Blue Coral | 190 |  |
| 191 | `coral_red` | Red Coral | Red Coral | 191 |  |
| 192 | `coral_yellow` | Yellow Coral | Yellow Coral | 192 |  |
| 193 | `coral_orange` | Orange Coral | Orange Coral | 193 |  |
| 194 | `kelp` | Kelp | Kelp | 194 |  |
| 195 | `seagrass` | Seagrass | Seagrass | 195 |  |
| 196 | `urchin` | Urchin | Urchin | 196 |  |
| 197 | `coral_fan` | Coral Fan | Coral Fan | 197 |  |
| 198 | `anemone` | Anemone | Anemone | 198 |  |
| 199 | `blue_stone` | Blue Stone Bricks | Blue Stone Bricks | 199 |  |
| 200 | `white_stone` | White Stone Bricks | White Stone Bricks | 200 |  |
| 201 | `glass_red` | Red Stained Glass | Red Stained Glass | 201 |  |
| 202 | `glass_blue` | Blue Stained Glass | Blue Stained Glass | 202 |  |
| 203 | `glass_yellow` | Yellow Stained Glass | Yellow Stained Glass | 203 |  |
| 204 | `glass_green` | Green Stained Glass | Green Stained Glass | 204 |  |
| 205 | `glass_purple` | Purple Stained Glass | Purple Stained Glass | 205 |  |
| 206 | `obsidian` | Obsidian | Obsidian | 206 | used by hub_arena_cells.txt |
| 207 | `wild_bloom` | Bloom | Bloom | 207 |  |
| 208 | `wild_reed` | Reed | Reed | 208 |  |
| 209 | `wild_bell` | Bells | Bells | 209 |  |
| 210 | `wild_puff` | Puff | Puff | 210 |  |
| 211 | `flower_pink` | Pink Flower | Pink Flower | 211 |  |
| 212 | `flower_red` | Red Flower | Red Flower | 212 | used by hall_cells.txt |
| 213 | `` | *empty* | *empty* | 213 |  |
| 214 | `` | *empty* | *empty* | 214 |  |
| 215 | `candy_cane` | Candy Cane Block | Candy Cane Block | 215 |  |
| 216 | `` | *empty* | *empty* | 216 |  |
| 217 | `conveyor` | Conveyor Belt | Conveyor Belt | 217 |  |
| 218 | `magnet` | Magnetic Field Block | Magnetic Field Block | 218 |  |
| 219 | `` | *empty* | *empty* | 219 |  |
| 220 | `` | *empty* | *empty* | 220 |  |
| 221 | `iron_block` | Iron Block | Iron Block | 221 |  |
| 222 | `` | *empty* | *empty* | 222 |  |
| 223 | `` | *empty* | *empty* | 223 |  |
| 224 | `` | *empty* | *empty* | 224 |  |
| 225 | `` | *empty* | *empty* | 225 |  |
| 226 | `` | *empty* | *empty* | 226 |  |
| 227 | `` | *empty* | *empty* | 227 |  |
| 228 | `` | *empty* | *empty* | 228 |  |
| 229 | `present` | Present | Present | 229 |  |
| 230 | `` | *empty* | *empty* | 230 |  |
| 231 | `` | *empty* | *empty* | 231 |  |
| 232 | `` | *empty* | *empty* | 232 |  |
| 233 | `assembly_table` | Assembly Table | Assembly Table | 233 |  |
| 234 | `pumpkin` | Pumpkin | Pumpkin | 234 |  |
| 235 | `` | *empty* | *empty* | 235 |  |
| 236 | `cobweb` | Cobweb | Cobweb | 236 |  |
| 237 | `gravestone` | Gravestone | Gravestone | 237 |  |
| 238 | `dead_log` | Dead Log | Dead Log | 238 |  |
| 239 | `steam_battery` | Steam Tank | Tank | 239 | DISPLAY RENAMED 2301->2801 |
| 240 | `pressure_plate` | Copper Pressure Plate | Copper Pressure Plate | 240 |  |
| 241 | `magnetic_switch` | Magic Crystal | Magic Crystal | 241 |  |
| 242 | `magnetic_fuse` | Magic Dust | Magic Dust | 242 |  |
| 243 | `gold_block` | Gold Block | Gold Block | 243 |  |
| 244 | `copper_pipe` | Copper Pipe | Copper Pipe | 244 |  |
| 245 | `copper_operator` | Copper Machine | Copper Machine | 245 |  |
| 246 | `neon` | Yellow Neon Light | Yellow Neon Light | 246 |  |
| 247 | `copper_block` | Copper Block | Copper Block | 247 |  |
| 248 | `jelly_red` | Liquid Jelly | Liquid Jelly | 248 |  |
| 249 | `jelly_green` | Bouncy Jelly | Bouncy Jelly | 249 |  |
| 250 | `` | *empty* | *empty* | 250 |  |
| 251 | `cloud` | Cloud | Cloud | 251 |  |
| 252 | `rain_cloud` | Rain Cloud | Rain Cloud | 252 |  |
| 253 | `crusher` | Crusher | Crusher | 253 |  |
| 254 | `fire_block` | Fire | Fire | 254 |  |
| 255 | `silver_chest` | Silver Chest | Silver Chest | 255 |  |
| 256 | `red_torch` | Red Torch | Red Torch | 256 |  |
| 257 | `green_torch` | Green Torch | Green Torch | 257 |  |
| 258 | `blue_torch` | Blue Torch | Blue Torch | 258 |  |
| 259 | `purple_torch` | Purple Torch | Purple Torch | 259 |  |
| 260 | `light_gray_pouch` | Light Gray Pouch | Light Gray Pouch | 260 |  |
| 261 | `gray_pouch` | Gray Pouch | Gray Pouch | 261 |  |
| 262 | `black_pouch` | Black Pouch | Black Pouch | 262 |  |
| 263 | `brown_pouch` | Brown Pouch | Brown Pouch | 263 |  |
| 264 | `red_pouch` | Red Pouch | Red Pouch | 264 |  |
| 265 | `orange_pouch` | Orange Pouch | Orange Pouch | 265 |  |
| 266 | `yellow_pouch` | Yellow Pouch | Yellow Pouch | 266 |  |
| 267 | `lime_pouch` | Lime Pouch | Lime Pouch | 267 |  |
| 268 | `green_pouch` | Green Pouch | Green Pouch | 268 |  |
| 269 | `cyan_pouch` | Cyan Pouch | Cyan Pouch | 269 |  |
| 270 | `light_blue_pouch` | Light Blue Pouch | Light Blue Pouch | 270 |  |
| 271 | `blue_pouch` | Blue Pouch | Blue Pouch | 271 |  |
| 272 | `purple_pouch` | Purple Pouch | Purple Pouch | 272 |  |
| 273 | `magenta_pouch` | Magenta Pouch | Magenta Pouch | 273 |  |
| 274 | `pink_pouch` | Pink Pouch | Pink Pouch | 274 |  |
| 275 | `` | *empty* | *empty* | 275 |  |
| 276 | `` | *empty* | *empty* | 276 |  |
| 277 | `` | *empty* | *empty* | 277 |  |
| 278 | `` | *empty* | *empty* | 278 |  |
| 279 | `` | *empty* | *empty* | 279 |  |
| 280 | `` | *empty* | *empty* | 280 |  |
| 281 | `` | *empty* | *empty* | 281 |  |
| 282 | `` | *empty* | *empty* | 282 |  |
| 283 | `` | *empty* | *empty* | 283 |  |
| 284 | `` | *empty* | *empty* | 284 |  |
| 285 | `` | *empty* | *empty* | 285 |  |
| 286 | `` | *empty* | *empty* | 286 |  |
| 287 | `` | *empty* | *empty* | 287 |  |
| 288 | `` | *empty* | *empty* | 288 |  |
| 289 | `` | *empty* | *empty* | 289 |  |
| 290 | `` | *empty* | *empty* | 290 |  |
| 291 | `` | *empty* | *empty* | 291 |  |
| 292 | `` | *empty* | *empty* | 292 |  |
| 293 | `` | *empty* | *empty* | 293 |  |
| 294 | `pink_torch` | Pink Torch | Pink Torch | 294 |  |
| 295 | `orange_torch` | Orange Torch | Orange Torch | 295 |  |
| 296 | `cyan_torch` | Cyan Torch | Cyan Torch | 296 |  |
| 297 | `burnt_log` | Burnt Log | Burnt Log | 297 |  |
| 298 | `ash_block` | Ash Block | Ash Block | 298 |  |
| 299 | `ash_pile` | Ash Pile | Ash Pile | 299 |  |
| 300 | `purple_maple_log` | Maple Log | Maple Log | 300 |  |
| 301 | `moss_block` | Moss Block | Moss Block | 301 |  |
| 302 | `beanstalk` | Beanstalk | Beanstalk | - | new vs 1602 (1602 id 302 was Heart Crystal) |
| 303 | `bean_leaf` | Beanstalk Leaf | Beanstalk Leaf | - | new vs 1602 (1602 id 303 was Mana Crystal) |
| 304 | `heart_crystal` | Heart Crystal | Heart Crystal | 302 |  |
| 305 | `mana_crystal` | Mana Crystal | Mana Crystal | 303 |  |
| 306 | `poppy` | Poppy | Poppy | 304 |  |
| 307 | `emberspire` | Emberspire | Emberspire | 305 |  |
| 308 | `mintfrost` | Mintfrost | Mintfrost | 306 |  |
| 309 | `velvet_spur` | Velvet Spur | Velvet Spur | 307 |  |
| 310 | `flower` | Flower | Flower | 308 |  |
| 311 | `oasis_crown` | Oasis Crown | Oasis Crown | 309 |  |
| 312 | `meadow_freckles` | Meadow Freckles | Meadow Freckles | 310 |  |
| 313 | `duskcap` | Duskcap | Duskcap | 311 |  |
| 314 | `ambercap` | Ambercap | Ambercap | 312 |  |
| 315 | `peachplume` | Peachplume | Peachplume | 313 |  |
| 316 | `butter_ruffle` | Butter Ruffle | Butter Ruffle | 314 |  |
| 317 | `nightbriar` | Nightbriar | Nightbriar | 315 |  |
| 318 | `sunflower` | Sunflower | Sunflower | 316 |  |
| 319 | `maple_planks` | Maple Planks | Maple Planks | 317 |  |
| 320 | `redwood_planks` | Redwood Planks | Redwood Planks | 318 |  |
| 321 | `mangrove_planks` | Mangrove Planks | Mangrove Planks | 319 |  |
| 322 | `grey_oak_planks` | Ash Planks | Ash Planks | 320 |  |
| 323 | `pine_sapling` | Pine Sapling | Pine Sapling | 321 |  |
| 324 | `redwood_sapling` | Redwood Sapling | Redwood Sapling | 322 |  |
| 325 | `mangrove_sapling` | Mangrove Sapling | Mangrove Sapling | 323 |  |
| 326 | `grey_oak_sapling` | Ash Sapling | Ash Sapling | 324 |  |
| 327 | `spikes` | Spikes | Spikes | 325 |  |
| 328 | `iron_bars` | Iron Bars | Iron Bars | 326 |  |
| 329 | `chain` | Chain | Chain | 327 |  |
| 330 | `ladder` | Rope | Rope | 328 |  |
| 331 | `skull_post` | Skull on a Stake | Skull on a Stake | 329 |  |
| 332 | `tnt_barrel` | Explosive Barrel | Explosive Barrel | 330 |  |

### 2.4 What moved between 1602 and 2301/2801 (+2 shift from id 302)

The 1602 table in `_re/block_names.py` (331 records, live registry at `0x1422a4ac0`) vs the 2301/2801
table (333 records):

| 1602 id | 1602 name | 2301/2801 id | 2301/2801 name |
|---:|---|---:|---|
| - | - | 302 | Beanstalk (new record) |
| - | - | 303 | Beanstalk Leaf (new record) |
| 302 | Heart Crystal | 304 | Heart Crystal |
| 303 | Mana Crystal | 305 | Mana Crystal |
| 304 | Poppy | 306 | Poppy |
| 305 | Emberspire | 307 | Emberspire |
| ... | (every 1602 id 302..330) | +2 | (same name) |
| 330 | Explosive Barrel | 332 | Explosive Barrel |

So on 2301 and 2801, the 1602 names `heart_crystal` (302), `mana_crystal` (303), `poppy` (304),
`emberspire` (305), `mintfrost` (306), `flower` (307), `oasis_crown` (308), `meadow_freckles` (309),
`duskcap` (310), `ambercap` (311), `peachplume` (312), `butter_ruffle` (313), `nightbriar` (314),
`sunflower` (315), `maple_planks` (316), `redwood_planks` (317), `mangrove_planks` (318),
`ash_planks` (319), `pine_sapling` (320), `redwood_sapling` (321), `mangrove_sapling` (322),
`ash_sapling` (323), `spikes` (324), `iron_bars` (325), `chain` (326), `rope` (327), `skull_post` (328),
`tnt_barrel` (329) live at **+2** (1602 302..330 -> 2301/2801 304..332).

Side effect of the insertion (measured in both builds, identical): the lookup's moss/gravel
handler in the block lookup returns records 0x12D-0x12F (301-303) for some data values, and
after the insertion those are `moss_block`, `beanstalk`, `bean_leaf`; as a result id 48 (mossy
cobblestone) data 1-6 resolves to `bean_leaf`/`beanstalk` in BOTH 2301 and 2801 (seen in the
emulated lookup; not a 2801-only difference).
The ids the task names are all below 302 and unchanged: air 0, stone 1, cobblestone 2, dirt 3,
grass_block 4, sand 5, oak_planks 6, oak_log 7, glass 8, bedrock 9, torch 10, chest 35,
workbench 41, ice 44, water 53, lava 54, clay 56, sandstone 57, gravel 58, wool 96,
crystal_block 184.

## 3. Item registry

### 3.1 The tables

| | 2301 | 2801 |
|---|---|---|
| table VA (id 256) | `0x142E2D228` | `0x14371F958` |
| records | 500 | 560 |
| id range | 256-755 | 256-815 |
| stride / id field | `0x60`, qword at `+0x48`, low 16 bits | same |
| common ids | 500 | 500 |
| new in 2801 | - | 60 (ids 756-815) |
| removed | - | 0 |
| changed in common ids | - | 69 (token/slot/kind/source/packed only, never the id) |

The 69 changed records:

- **50 fish token renames** (ids 680-704 and 714-738), e.g. 680 `silver_sardine` -> `sardine`,
  720 `glass_goby` -> `shrimp`, 735 `rift_carp` -> `platinum_butterfly_koi`; the id is the same.
- **6 retired** (653, 658, 663, 665, 666, 669): source -> `legacy` (653 was `world`, the
  other five `craft`) and a packed flag bit set (same id).
- **12 source edits**: 258, 320, 336, 441, 442, 493, 558, 559, 560, 568, 649, 753.
- **1 slot edit**: 297 `cape` slot `Back` -> `Cape`.

60 new records (ids 756-815): 756 `plastic_bricks`, 757 `peach`, 758 `plum`, 759 `pear`,
760-764 `*_sapling`, 765-769 `giant_*`, 770-781 `oats`/`grapes`/`tomato`/`strawberry`/
`moon_turnip`/`lantern_pepper` + `*_seeds`, 782 `orange`, 783-791 `retired_783`..`retired_791`,
792 `signed_canvas`, 793-811 sea creatures, 812 `mailbox`, 813 `guestbook`, 814 `clay_golem`,
815 `printing_press`.

### 3.2 The ids named in the brief

| id | token 2301 | token 2801 | display name | kind | source | verdict |
|---:|---|---|---|---|---|---|
| 1 | n/a | n/a | Stone | - | - | not in the static 256+ table; low ids are built at runtime (`_re/item_names.py` `LOW_IDS = {1: 'Stone'}`); not re-measured here |
| 263 | `arrow` | `arrow` | Arrow | None | craft,purchase,loot | unchanged |
| 264 | `bow` | `bow` | Bow | Bow | craft,purchase,loot | unchanged |
| 270 | `wooden_sword` | `wooden_sword` | Wooden Sword | Tool | world | unchanged |
| 274 | `stone_sword` | `stone_sword` | Stone Sword | Tool | world | unchanged |
| 344 | `canvas_3x2` | `canvas_3x2` | Long Canvas (3x2) | None | world | unchanged |
| 355 | `iron_sword` | `iron_sword` | Iron Sword | Tool | craft,purchase | unchanged |
| 553 | `empty_bottle` | `empty_bottle` | Empty Bottle | None | craft | unchanged |
| 569 | `magical_pencil` | `magical_pencil` | Magical Pencil | None | purchase,quest | unchanged |
| 607 | `copper_sword` | `copper_sword` | Copper Sword | Tool | craft | unchanged |
| 609 | `wooden_sign` | `wooden_sign` | Wooden Sign | Prop | craft | unchanged |

**Direct answers:**

- **Item 344 on 2801 = `canvas_3x2`, Long Canvas (3x2)**, kind None, source world, packed
  `0x0101000000010158` (record `0x143721A58`); on 2301 it is the same `canvas_3x2` at
  `0x142E2F328`.
- **The wooden sign on 2801 is still `wooden_sign` at id 609**, kind `Prop`, source `craft`, packed
  `0x0101000000400261` (record `0x143727DB8`); on 2301 `wooden_sign` at id 609, record `0x142E35688`.
  It did not change to another id.
- The 2301 item table has 500 records (ids 256-755); the 2801 table has 560 records
  (ids 256-815); every common id has the same token/kind/source except the 69 records above.

### 3.3 Display-name table

The item display names are not a field of the record; they come from the concatenated name
table (`stickStickcoalCoalappleApple...`). 2301 table at `0x142713CF0` (2,348 printable bytes),
2801 at `0x14304B548` (2,258 printable bytes). Literal byte counts in the two exes:

| literal | 2301 | 2801 |
|---|---:|---:|
| `Raw Porkchop` | 13 | **0** |
| `Cooked Porkchop` | 13 | **0** |
| `Meat` | 0 | **26** |
| `Cooked Meat` | 0 | **13** |
| `Wooden Sign` | 13 | 13 |
| `Long Canvas (3x2)` | 13 | 13 |
| `Plastic Bricks` | 0 | 8 |
| `Mailbox` | 7 | 22 |
| `Guestbook` | 0 | 17 |
| `Printing Press` | 0 | 13 |
| `item.SIGN` | 0 | 1 |

So 2801 renamed the displays of items 260/261 (`Raw Porkchop` -> `Meat`, `Cooked Porkchop` ->
`Cooked Meat`) - inferred: the table is a concatenation and the id attribution is by position -
and added localisation keys `item.PLASTIC_BRICKS`, `item.MAILBOX`, `item.GUESTBOOK`,
`item.PRINTING_PRESS`, `item.SIGN`. No id changed.

### 3.4 Complete 2801 item table (560 rows)

`token` = 2301 token -> 2801 token when they differ; `kind`/`source` are the 2801 values (the
2301 value is given when it changed).

| id | token | kind | source | note |
|---:|---|---|---|---|
| 256 | `stick` | None | craft,loot |  |
| 257 | `coal` | None | smelt,purchase,mine,loot |  |
| 258 | `apple` | Food | purchase,loot -> purchase,loot,mine | source changed |
| 259 | `bread` | Food | craft,purchase,loot |  |
| 260 | `porkchop` | Food | purchase,loot | display 'Raw Porkchop' -> 'Meat' (inferred from name table) |
| 261 | `cooked_porkchop` | Food | smelt,purchase,loot,campfire | display 'Cooked Porkchop' -> 'Cooked Meat' (inferred from name table) |
| 262 | `bone` | None | purchase,loot |  |
| 263 | `arrow` | None | craft,purchase,loot |  |
| 264 | `bow` | Bow | craft,purchase,loot |  |
| 265 | `backpack` | Backpack | purchase,mine |  |
| 266 | `quiver` | Quiver | purchase |  |
| 267 | `wooden_pickaxe` | Tool | world |  |
| 268 | `wooden_axe` | Tool | world |  |
| 269 | `wooden_shovel` | Tool | world |  |
| 270 | `wooden_sword` | Tool | world |  |
| 271 | `stone_pickaxe` | Tool | world |  |
| 272 | `stone_axe` | Tool | world |  |
| 273 | `stone_shovel` | Tool | world |  |
| 274 | `stone_sword` | Tool | world |  |
| 275 | `iron_ingot` | None | craft,smelt,mine,loot |  |
| 276 | `leather` | None | loot |  |
| 277 | `leather_helmet` | Armor | purchase |  |
| 278 | `leather_chestplate` | Armor | purchase |  |
| 279 | `leather_leggings` | Armor | legacy |  |
| 280 | `leather_boots` | Armor | purchase |  |
| 281 | `iron_helmet` | Armor | craft |  |
| 282 | `iron_chestplate` | Armor | craft |  |
| 283 | `iron_leggings` | Armor | craft |  |
| 284 | `iron_boots` | Armor | craft |  |
| 285 | `bone_ring` | Ring | legacy |  |
| 286 | `potion_healing` | Potion | purchase,loot |  |
| 287 | `potion_regeneration` | Potion | loot |  |
| 288 | `potion_swiftness` | Potion | purchase,loot |  |
| 289 | `potion_leaping` | Potion | loot |  |
| 290 | `potion_night_vision` | Potion | purchase,loot |  |
| 291 | `potion_strength` | Potion | loot |  |
| 292 | `shield` | Shield | purchase,loot |  |
| 293 | `wooden_hoe` | Tool | world |  |
| 294 | `stone_hoe` | Tool | world |  |
| 295 | `wheat_seeds` | Seeds | purchase,loot |  |
| 296 | `wheat` | None | purchase |  |
| 297 | `cape` | Cape | purchase,supporter,web | slot 'Back' -> 'Cape' |
| 298 | `lantern` | Lantern | legacy |  |
| 299 | `` | None | legacy |  |
| 300 | `gold_coin` | None | loot,web |  |
| 301 | `old_coin_a` | None | legacy |  |
| 302 | `old_coin_b` | None | legacy |  |
| 303 | `old_coin_c` | None | legacy |  |
| 304 | `coin_pouch` | None | purchase |  |
| 305 | `ring_of_magic` | Ring | legacy |  |
| 306 | `ring_of_healing` | Ring | legacy |  |
| 307 | `speed_boots` | Armor | world |  |
| 308 | `book_of_healing` | Spell | legacy |  |
| 309 | `mana_potion` | Mana | purchase |  |
| 310 | `wand` | Spell | world |  |
| 311 | `fire_wand` | Spell | legacy |  |
| 312 | `ice_wand` | Spell | legacy |  |
| 313 | `` | None | legacy |  |
| 314 | `` | None | legacy |  |
| 315 | `minecart` | Minecart | craft,purchase |  |
| 316 | `flint_and_steel` | Igniter | craft,purchase |  |
| 317 | `` | None | legacy |  |
| 318 | `` | None | legacy |  |
| 319 | `` | None | legacy |  |
| 320 | `magma_crystal` | Block | purchase,mine -> purchase,mine,loot | source changed |
| 321 | `book` | None | craft,purchase |  |
| 322 | `written_book` | None | world |  |
| 323 | `retired_candle` | None | legacy |  |
| 324 | `tool_rack` | Prop | legacy |  |
| 325 | `armor_stand` | Prop | craft |  |
| 326 | `statue` | Prop | craft |  |
| 327 | `cushion` | Prop | craft,purchase |  |
| 328 | `blue_cushion` | Prop | purchase |  |
| 329 | `green_cushion` | Prop | purchase |  |
| 330 | `cream_cushion` | Prop | world |  |
| 331 | `planter` | Prop | world |  |
| 332 | `skybell` | None | world |  |
| 333 | `watering_can` | None | craft,purchase |  |
| 334 | `stone_furnace` | Prop | craft |  |
| 335 | `fishing_rod` | None | craft,purchase |  |
| 336 | `heart_crystal` | None | world -> world,loot | source changed |
| 337 | `soul_crystal` | None | legacy |  |
| 338 | `` | None | purchase |  |
| 339 | `canvas` | None | purchase |  |
| 340 | `canvas_2x1` | None | purchase |  |
| 341 | `canvas_1x2` | None | purchase |  |
| 342 | `canvas_2x2` | None | purchase |  |
| 343 | `canvas_3x3` | None | purchase |  |
| 344 | `canvas_3x2` | None | world |  |
| 345 | `paper` | None | craft,purchase |  |
| 346 | `camera` | None | world |  |
| 347 | `photo` | None | world |  |
| 348 | `map` | None | world |  |
| 349 | `bucket` | Bucket | craft,purchase |  |
| 350 | `water_bucket` | Bucket | world |  |
| 351 | `lava_bucket` | Bucket | world |  |
| 352 | `iron_pickaxe` | Tool | craft,purchase,supporter |  |
| 353 | `iron_axe` | Tool | craft |  |
| 354 | `iron_shovel` | Tool | craft |  |
| 355 | `iron_sword` | Tool | craft,purchase |  |
| 356 | `iron_hoe` | Tool | craft |  |
| 357 | `` | None | legacy |  |
| 358 | `` | None | legacy |  |
| 359 | `` | None | legacy |  |
| 360 | `` | None | legacy |  |
| 361 | `` | None | legacy |  |
| 362 | `` | None | legacy |  |
| 363 | `` | None | legacy |  |
| 364 | `` | None | legacy |  |
| 365 | `` | None | legacy |  |
| 366 | `` | None | legacy |  |
| 367 | `` | None | legacy |  |
| 368 | `` | None | legacy |  |
| 369 | `` | None | legacy |  |
| 370 | `` | None | legacy |  |
| 371 | `` | None | legacy |  |
| 372 | `` | None | legacy |  |
| 373 | `` | None | legacy |  |
| 374 | `` | None | legacy |  |
| 375 | `` | None | legacy |  |
| 376 | `` | None | legacy |  |
| 377 | `` | None | legacy |  |
| 378 | `` | None | legacy |  |
| 379 | `` | None | legacy |  |
| 380 | `` | None | legacy |  |
| 381 | `` | None | legacy |  |
| 382 | `` | None | legacy |  |
| 383 | `` | None | legacy |  |
| 384 | `` | None | legacy |  |
| 385 | `` | None | legacy |  |
| 386 | `` | None | legacy |  |
| 387 | `sulfur` | None | mine |  |
| 388 | `` | None | legacy |  |
| 389 | `` | None | legacy |  |
| 390 | `` | None | legacy |  |
| 391 | `` | None | legacy |  |
| 392 | `` | None | legacy |  |
| 393 | `` | None | legacy |  |
| 394 | `` | None | legacy |  |
| 395 | `` | None | legacy |  |
| 396 | `` | None | legacy |  |
| 397 | `` | None | legacy |  |
| 398 | `` | None | legacy |  |
| 399 | `` | None | legacy |  |
| 400 | `` | None | legacy |  |
| 401 | `` | None | legacy |  |
| 402 | `` | None | legacy |  |
| 403 | `` | None | legacy |  |
| 404 | `` | None | legacy |  |
| 405 | `` | None | legacy |  |
| 406 | `` | None | legacy |  |
| 407 | `` | None | legacy |  |
| 408 | `` | None | legacy |  |
| 409 | `` | None | legacy |  |
| 410 | `` | None | legacy |  |
| 411 | `` | None | legacy |  |
| 412 | `` | None | legacy |  |
| 413 | `` | None | legacy |  |
| 414 | `` | None | legacy |  |
| 415 | `` | None | legacy |  |
| 416 | `` | None | legacy |  |
| 417 | `` | None | legacy |  |
| 418 | `` | None | legacy |  |
| 419 | `` | None | legacy |  |
| 420 | `` | None | legacy |  |
| 421 | `` | None | legacy |  |
| 422 | `` | None | legacy |  |
| 423 | `` | None | legacy |  |
| 424 | `` | None | legacy |  |
| 425 | `` | None | legacy |  |
| 426 | `` | None | legacy |  |
| 427 | `` | None | legacy |  |
| 428 | `` | None | legacy |  |
| 429 | `` | None | legacy |  |
| 430 | `` | None | legacy |  |
| 431 | `` | None | legacy |  |
| 432 | `` | None | legacy |  |
| 433 | `` | None | legacy |  |
| 434 | `` | None | legacy |  |
| 435 | `` | None | legacy |  |
| 436 | `` | None | legacy |  |
| 437 | `` | None | legacy |  |
| 438 | `` | None | legacy |  |
| 439 | `` | None | legacy |  |
| 440 | `` | None | world |  |
| 441 | `gold_ingot` | None | craft,smelt,mine -> craft,smelt,mine,loot | source changed |
| 442 | `copper_ingot` | None | craft,smelt,mine -> craft,smelt,mine,loot | source changed |
| 443 | `` | None | legacy |  |
| 444 | `` | None | legacy |  |
| 445 | `` | None | legacy |  |
| 446 | `` | None | legacy |  |
| 447 | `` | None | legacy |  |
| 448 | `` | None | legacy |  |
| 449 | `` | None | legacy |  |
| 450 | `` | None | legacy |  |
| 451 | `` | None | legacy |  |
| 452 | `` | None | legacy |  |
| 453 | `` | None | legacy |  |
| 454 | `` | None | legacy |  |
| 455 | `` | None | legacy |  |
| 456 | `` | None | legacy |  |
| 457 | `` | None | legacy |  |
| 458 | `` | None | legacy |  |
| 459 | `` | None | legacy |  |
| 460 | `` | None | legacy |  |
| 461 | `` | None | legacy |  |
| 462 | `` | None | legacy |  |
| 463 | `` | None | legacy |  |
| 464 | `` | None | legacy |  |
| 465 | `` | None | legacy |  |
| 466 | `` | None | legacy |  |
| 467 | `` | None | legacy |  |
| 468 | `` | None | legacy |  |
| 469 | `` | None | legacy |  |
| 470 | `` | None | legacy |  |
| 471 | `` | None | legacy |  |
| 472 | `` | None | legacy |  |
| 473 | `` | None | legacy |  |
| 474 | `` | None | legacy |  |
| 475 | `` | None | legacy |  |
| 476 | `` | None | legacy |  |
| 477 | `` | None | legacy |  |
| 478 | `` | None | legacy |  |
| 479 | `` | None | legacy |  |
| 480 | `` | None | legacy |  |
| 481 | `` | None | legacy |  |
| 482 | `` | None | legacy |  |
| 483 | `` | None | legacy |  |
| 484 | `` | None | legacy |  |
| 485 | `` | None | legacy |  |
| 486 | `` | None | legacy |  |
| 487 | `` | None | legacy |  |
| 488 | `jelly` | Food | purchase,loot |  |
| 489 | `fire_jelly` | Food | loot |  |
| 490 | `magic_key` | None | purchase |  |
| 491 | `genie_bottle` | None | purchase |  |
| 492 | `genie_bottle_full` | None | world |  |
| 493 | `grass_seeds` | Seeds | purchase -> purchase,loot | source changed |
| 494 | `old_book` | None | legacy |  |
| 495 | `heros_shield` | Shield | world |  |
| 496 | `fairy_in_a_bottle` | None | world |  |
| 497 | `magic_dye` | None | world |  |
| 498 | `sugar` | Food | legacy |  |
| 499 | `wind_chime` | Prop | legacy |  |
| 500 | `magic_mirror` | None | purchase |  |
| 501 | `sporecap` | Block | world |  |
| 502 | `chocolate_bar` | Food | loot |  |
| 503 | `neon_red` | Block | legacy |  |
| 504 | `neon_green` | Block | legacy |  |
| 505 | `neon_blue` | Block | legacy |  |
| 506 | `neon_purple` | Block | legacy |  |
| 507 | `lamp` | Block | craft |  |
| 508 | `lamp_red` | Block | legacy |  |
| 509 | `lamp_green` | Block | legacy |  |
| 510 | `lamp_blue` | Block | legacy |  |
| 511 | `lamp_purple` | Block | legacy |  |
| 512 | `red_torch` | Block | mine |  |
| 513 | `green_torch` | Block | mine |  |
| 514 | `blue_torch` | Block | mine |  |
| 515 | `purple_torch` | Block | mine |  |
| 516 | `light_gray_pouch` | Block | world |  |
| 517 | `gray_pouch` | Block | world |  |
| 518 | `black_pouch` | Block | world |  |
| 519 | `brown_pouch` | Block | world |  |
| 520 | `red_pouch` | Block | world |  |
| 521 | `orange_pouch` | Block | world |  |
| 522 | `yellow_pouch` | Block | world |  |
| 523 | `lime_pouch` | Block | world |  |
| 524 | `green_pouch` | Block | world |  |
| 525 | `cyan_pouch` | Block | world |  |
| 526 | `light_blue_pouch` | Block | world |  |
| 527 | `blue_pouch` | Block | world |  |
| 528 | `purple_pouch` | Block | world |  |
| 529 | `magenta_pouch` | Block | world |  |
| 530 | `pink_pouch` | Block | world |  |
| 531 | `` | Block | mine |  |
| 532 | `` | Block | mine |  |
| 533 | `` | Block | mine |  |
| 534 | `` | Block | mine |  |
| 535 | `` | Block | mine |  |
| 536 | `` | Block | mine |  |
| 537 | `` | Block | mine |  |
| 538 | `` | Block | mine |  |
| 539 | `` | Block | mine |  |
| 540 | `` | Block | mine |  |
| 541 | `` | Block | mine |  |
| 542 | `` | Block | mine |  |
| 543 | `` | Block | mine |  |
| 544 | `` | Block | legacy |  |
| 545 | `` | Block | mine |  |
| 546 | `` | Block | legacy |  |
| 547 | `` | Block | legacy |  |
| 548 | `` | Block | legacy |  |
| 549 | `` | Block | legacy |  |
| 550 | `pink_torch` | Block | mine |  |
| 551 | `orange_torch` | Block | mine |  |
| 552 | `cyan_torch` | Block | mine |  |
| 553 | `empty_bottle` | None | craft |  |
| 554 | `dungeon_map` | None | world |  |
| 555 | `small_key` | None | world |  |
| 556 | `big_key` | None | world |  |
| 557 | `retired_557` | None | legacy |  |
| 558 | `red_shell` | Armor | world -> world,loot | source changed |
| 559 | `green_shell` | Armor | world -> world,loot | source changed |
| 560 | `spike` | None | world -> world,loot | source changed |
| 561 | `retired_red_shell_cart` | None | legacy |  |
| 562 | `retired_green_shell_cart` | None | legacy |  |
| 563 | `burnt_log` | Block | legacy |  |
| 564 | `ash_block` | Block | world,mine |  |
| 565 | `ash_pile` | Block | world |  |
| 566 | `bomb` | None | legacy |  |
| 567 | `golem_shield` | Shield | world |  |
| 568 | `mana_crystal` | None | purchase -> purchase,loot | source changed |
| 569 | `magical_pencil` | None | purchase,quest |  |
| 570 | `gold_chest` | Block | mine |  |
| 571 | `trophy_gold` | Prop | supporter |  |
| 572 | `trophy_silver` | Prop | world |  |
| 573 | `trophy_copper` | Prop | world |  |
| 574 | `poppy` | Block | legacy |  |
| 575 | `emberspire` | Block | legacy |  |
| 576 | `mintfrost` | Block | legacy |  |
| 577 | `velvet_spur` | Block | legacy |  |
| 578 | `flower` | Block | world |  |
| 579 | `oasis_crown` | Block | legacy |  |
| 580 | `meadow_freckles` | Block | legacy |  |
| 581 | `duskcap` | Block | legacy |  |
| 582 | `ambercap` | Block | legacy |  |
| 583 | `peachplume` | Block | legacy |  |
| 584 | `butter_ruffle` | Block | legacy |  |
| 585 | `nightbriar` | Block | legacy |  |
| 586 | `sunflower` | Block | world |  |
| 587 | `spikes` | Block | craft |  |
| 588 | `iron_bars` | Block | legacy |  |
| 589 | `retired_chain` | None | legacy |  |
| 590 | `ladder` | Block | loot |  |
| 591 | `skull_post` | Block | legacy |  |
| 592 | `explosive_barrel` | Block | craft |  |
| 593 | `` | None | legacy |  |
| 594 | `unlit_lantern` | Block | legacy |  |
| 595 | `purple_maple_log` | Block | mine |  |
| 596 | `moss_block` | Block | world,mine |  |
| 597 | `ring` | Ring | world |  |
| 598 | `world_trim` | Trim | world |  |
| 599 | `flint` | None | world |  |
| 600 | `crude_pickaxe` | Tool | craft,purchase |  |
| 601 | `crude_axe` | Tool | craft,purchase |  |
| 602 | `bone_pickaxe` | Tool | craft,purchase |  |
| 603 | `bone_axe` | Tool | craft,purchase,loot |  |
| 604 | `copper_pickaxe` | Tool | craft |  |
| 605 | `copper_axe` | Tool | craft |  |
| 606 | `copper_shovel` | Tool | craft |  |
| 607 | `copper_sword` | Tool | craft |  |
| 608 | `copper_hoe` | Tool | craft |  |
| 609 | `wooden_sign` | Prop | craft |  |
| 610 | `water_jelly` | Food | loot |  |
| 611 | `player_head` | None | world |  |
| 612 | `dungeon_chart` | None | purchase |  |
| 613 | `string` | None | loot |  |
| 614 | `reed` | Block | world |  |
| 615 | `canvas_2x3` | None | world |  |
| 616 | `canvas_1x3` | None | world |  |
| 617 | `cauldron` | Block | craft,mine |  |
| 618 | `potion_fire_resistance` | Potion | world |  |
| 619 | `potion_water_breathing` | Potion | world |  |
| 620 | `potion_poison` | Potion | world |  |
| 621 | `potion_resistance` | Potion | world |  |
| 622 | `potion_slow_fall` | Potion | world |  |
| 623 | `message_bottle` | None | world |  |
| 624 | `snowball` | None | world |  |
| 625 | `magic_dust` | Block | craft,loot |  |
| 626 | `maple_planks` | Block | craft,mine |  |
| 627 | `redwood_planks` | Block | craft,mine |  |
| 628 | `mangrove_planks` | Block | craft,mine |  |
| 629 | `pine_sapling` | Block | world |  |
| 630 | `redwood_sapling` | Block | world |  |
| 631 | `mangrove_sapling` | Block | world |  |
| 632 | `santa_hat` | None | world |  |
| 633 | `reindeer_antlers` | None | world |  |
| 634 | `christmas_jumper` | None | world |  |
| 635 | `elf_boots` | None | world |  |
| 636 | `candy_cane_pickaxe` | None | world |  |
| 637 | `` | None | legacy |  |
| 638 | `wizard_hat` | None | world |  |
| 639 | `snowman_hat` | None | world |  |
| 640 | `snowman_scarf` | None | world |  |
| 641 | `snow_head` | None | world |  |
| 642 | `snow_body` | None | world |  |
| 643 | `snow_boots` | None | world |  |
| 644 | `christmas_bed` | Block | world |  |
| 645 | `christmas_tree` | Prop | world |  |
| 646 | `village_chart` | None | world |  |
| 647 | `soul` | None | loot |  |
| 648 | `dark_soul` | None | loot |  |
| 649 | `eyeball` | None | world -> world,loot | source changed |
| 650 | `gold_rail` | Block | craft |  |
| 651 | `gold_cart` | Minecart | legacy |  |
| 652 | `boost_rail` | Block | legacy |  |
| 653 | `gold_plate` | Block | world -> legacy | source changed; packed 0x010100000040028d -> 0x010101000040028d |
| 654 | `furnace` | Prop | craft |  |
| 655 | `creative_battery` | Block | world |  |
| 656 | `retired_656` | None | legacy |  |
| 657 | `retired_657` | None | legacy |  |
| 658 | `engine` | Block | craft -> legacy | source changed; packed 0x0101000000400292 -> 0x0101010000400292 |
| 659 | `retired_659` | None | legacy |  |
| 660 | `core` | Block | craft |  |
| 661 | `steel_magnet` | Block | legacy |  |
| 662 | `steel_field` | Block | craft |  |
| 663 | `conveyor_belt` | Block | craft -> legacy | source changed; packed 0x0101000000400297 -> 0x0101010000400297 |
| 664 | `steel_machine` | Block | craft |  |
| 665 | `steel_crusher` | Block | craft -> legacy | source changed; packed 0x0101000000400299 -> 0x0101010000400299 |
| 666 | `steel_assembler` | Block | craft -> legacy | source changed; packed 0x010100000040029a -> 0x010101000040029a |
| 667 | `steel_furnace` | Prop | legacy |  |
| 668 | `iron_plate` | Block | legacy |  |
| 669 | `magnetic_generator` | Block | craft -> legacy | source changed; packed 0x010100000040029d -> 0x010101000040029d |
| 670 | `retired_670` | None | legacy |  |
| 671 | `copper_wrench` | None | craft |  |
| 672 | `balloons` | None | world |  |
| 673 | `knight_head` | Prop | world |  |
| 674 | `gear_gem` | None | world |  |
| 675 | `trap_plate` | Block | craft |  |
| 676 | `retired_676` | None | legacy |  |
| 677 | `spawner` | Block | world |  |
| 678 | `mage_wand` | Spell | world |  |
| 679 | `eyeball_arrow` | None | legacy |  |
| 680 | `silver_sardine` -> `sardine` | None | world | token renamed |
| 681 | `blue_mackerel` -> `mackerel` | None | world | token renamed |
| 682 | `kelp_cod` -> `cod` | None | world | token renamed |
| 683 | `sunfin_tuna` -> `tuna` | None | world | token renamed |
| 684 | `coral_snapper` -> `snapper` | None | world | token renamed |
| 685 | `river_perch` -> `perch` | None | world | token renamed |
| 686 | `brook_trout` -> `trout` | None | world | token renamed |
| 687 | `golden_carp` -> `carp` | None | world | token renamed |
| 688 | `whisker_catfish` -> `catfish` | None | world | token renamed |
| 689 | `reed_minnow` -> `minnow` | None | world | token renamed |
| 690 | `mangrove_goby` -> `goby` | None | world | token renamed |
| 691 | `moss_guppy` -> `guppy` | None | world | token renamed |
| 692 | `lily_gourami` -> `gourami` | None | world | token renamed |
| 693 | `frost_char` -> `char` | None | world | token renamed |
| 694 | `snowwhite_dace` -> `dace` | None | world | token renamed |
| 695 | `oasis_pupfish` -> `pupfish` | None | world | token renamed |
| 696 | `sandstripe_loach` -> `loach` | None | world | token renamed |
| 697 | `redwood_salmon` -> `salmon` | None | world | token renamed |
| 698 | `maple_darter` -> `darter` | None | world | token renamed |
| 699 | `ember_koi` -> `koi` | None | world | token renamed |
| 700 | `ash_eel` -> `eel` | None | world | token renamed |
| 701 | `obsidian_grouper` -> `grouper` | None | world | token renamed |
| 702 | `cinder_bonefish` -> `bonefish` | None | world | token renamed |
| 703 | `cloudray` -> `stingray` | None | world | token renamed |
| 704 | `inkscale` -> `squid` | None | world | token renamed |
| 705 | `fishing_crate` | Block | world |  |
| 706 | `uncommon_fishing_crate` | Block | world |  |
| 707 | `rare_fishing_crate` | Block | world |  |
| 708 | `epic_fishing_crate` | Block | world |  |
| 709 | `legendary_fishing_crate` | Block | world |  |
| 710 | `green_jelly_bucket` | Bucket | world |  |
| 711 | `blue_jelly_bucket` | Bucket | world |  |
| 712 | `fire_jelly_bucket` | Bucket | world |  |
| 713 | `fishing_bait` | None | world |  |
| 714 | `moon_jellyfish` -> `jellyfish` | None | world | token renamed |
| 715 | `blackfin_tuna` -> `swordfish` | None | world | token renamed |
| 716 | `silver_anchovy` -> `anchovy` | None | world | token renamed |
| 717 | `speckled_bream` -> `bream` | None | world | token renamed |
| 718 | `sunny_bluegill` -> `bluegill` | None | world | token renamed |
| 719 | `rootfin_mullet` -> `mullet` | None | world | token renamed |
| 720 | `glass_goby` -> `shrimp` | None | world | token renamed |
| 721 | `icebound_pike` -> `pike` | None | world | token renamed |
| 722 | `snowcap_whitefish` -> `whitefish` | None | world | token renamed |
| 723 | `dune_killifish` -> `land_fish` | None | world | token renamed |
| 724 | `fern_smelt` -> `smelt` | None | world | token renamed |
| 725 | `sulfur_skate` -> `skate` | None | world | token renamed |
| 726 | `molten_bream` -> `red_lobster` | None | world | token renamed |
| 727 | `basalt_lamprey` -> `lamprey` | None | world | token renamed |
| 728 | `caldera_sturgeon` -> `sturgeon` | None | world | token renamed |
| 729 | `furnace_angler` -> `angler_fish` | None | world | token renamed |
| 730 | `sootscale_gar` -> `gar` | None | world | token renamed |
| 731 | `comet_dace` -> `starfish` | None | world | token renamed |
| 732 | `halo_koi` -> `butterfly_koi` | None | world | token renamed |
| 733 | `stratus_manta` -> `manta_ray` | None | world | token renamed |
| 734 | `starlit_eel` -> `electric_eel` | None | world | token renamed |
| 735 | `rift_carp` -> `platinum_butterfly_koi` | None | world | token renamed |
| 736 | `hollow_angler` -> `octopus` | None | world | token renamed |
| 737 | `veil_puffer` -> `puffer_fish` | None | world | token renamed |
| 738 | `eclipse_trout` -> `composite_lobster` | None | world | token renamed |
| 739 | `uncommon_fishing_bait` | None | world |  |
| 740 | `rare_fishing_bait` | None | world |  |
| 741 | `epic_fishing_bait` | None | world |  |
| 742 | `legendary_fishing_bait` | None | world |  |
| 743 | `cooked_fish` | Food | world |  |
| 744 | `grey_oak_log` | Block | mine |  |
| 745 | `grey_oak_planks` | Block | craft,mine |  |
| 746 | `grey_oak_sapling` | Block | world |  |
| 747 | `wayfarer_wand` | None | craft |  |
| 748 | `tool_handle` | None | world |  |
| 749 | `magnetic_ingot` | None | world |  |
| 750 | `beanstalk` | Block | world |  |
| 751 | `bean_leaf` | Block | world |  |
| 752 | `cloud_jelly` | Food | loot |  |
| 753 | `magic_bean` | Block | mine -> world | source changed |
| 754 | `pumpkin_seeds` | Seeds | craft,mine |  |
| 755 | `stone_knight_shield` | Shield | world |  |
| 756 | `plastic_bricks` | Block | mine,creative | NEW in 2801 |
| 757 | `peach` | Food | mine | NEW in 2801 |
| 758 | `plum` | Food | mine | NEW in 2801 |
| 759 | `pear` | Food | mine | NEW in 2801 |
| 760 | `apple_sapling` | Block | craft,mine | NEW in 2801 |
| 761 | `orange_sapling` | Block | craft,mine | NEW in 2801 |
| 762 | `peach_sapling` | Block | craft,mine | NEW in 2801 |
| 763 | `plum_sapling` | Block | craft,mine | NEW in 2801 |
| 764 | `pear_sapling` | Block | craft,mine | NEW in 2801 |
| 765 | `giant_apple` | Block | craft,mine | NEW in 2801 |
| 766 | `giant_orange` | Block | craft,mine | NEW in 2801 |
| 767 | `giant_peach` | Block | craft,mine | NEW in 2801 |
| 768 | `giant_plum` | Block | craft,mine | NEW in 2801 |
| 769 | `giant_pear` | Block | craft,mine | NEW in 2801 |
| 770 | `oats` | None | harvest | NEW in 2801 |
| 771 | `grapes` | Food | harvest | NEW in 2801 |
| 772 | `tomato` | Food | harvest | NEW in 2801 |
| 773 | `strawberry` | Food | harvest | NEW in 2801 |
| 774 | `moon_turnip` | Food | harvest | NEW in 2801 |
| 775 | `lantern_pepper` | Food | harvest | NEW in 2801 |
| 776 | `oat_seeds` | Seeds | craft,mine | NEW in 2801 |
| 777 | `grape_seeds` | Seeds | craft,mine | NEW in 2801 |
| 778 | `tomato_seeds` | Seeds | craft,mine | NEW in 2801 |
| 779 | `strawberry_seeds` | Seeds | craft,mine | NEW in 2801 |
| 780 | `moon_turnip_seeds` | Seeds | craft,mine | NEW in 2801 |
| 781 | `lantern_pepper_seeds` | Seeds | craft,mine | NEW in 2801 |
| 782 | `orange` | Food | mine | NEW in 2801 |
| 783 | `retired_783` | None | legacy | NEW in 2801 |
| 784 | `retired_784` | None | legacy | NEW in 2801 |
| 785 | `retired_785` | None | legacy | NEW in 2801 |
| 786 | `retired_786` | None | legacy | NEW in 2801 |
| 787 | `retired_787` | None | legacy | NEW in 2801 |
| 788 | `retired_788` | None | legacy | NEW in 2801 |
| 789 | `retired_789` | None | legacy | NEW in 2801 |
| 790 | `retired_790` | None | legacy | NEW in 2801 |
| 791 | `retired_791` | None | legacy | NEW in 2801 |
| 792 | `signed_canvas` | None | world | NEW in 2801 |
| 793 | `alligator_gar` | None | world | NEW in 2801 |
| 794 | `beluga_whale` | None | world | NEW in 2801 |
| 795 | `blue_lobster` | None | world | NEW in 2801 |
| 796 | `blue_whale` | None | world | NEW in 2801 |
| 797 | `box_jellyfish` | None | world | NEW in 2801 |
| 798 | `colossal_squid` | None | world | NEW in 2801 |
| 799 | `crawfish` | None | world | NEW in 2801 |
| 800 | `dolphin` | None | world | NEW in 2801 |
| 801 | `giant_squid` | None | world | NEW in 2801 |
| 802 | `goldfish` | None | world | NEW in 2801 |
| 803 | `great_white_shark` | None | world | NEW in 2801 |
| 804 | `hammerhead_shark` | None | world | NEW in 2801 |
| 805 | `humpback_whale` | None | world | NEW in 2801 |
| 806 | `narwhal` | None | world | NEW in 2801 |
| 807 | `orca` | None | world | NEW in 2801 |
| 808 | `reef_shark` | None | world | NEW in 2801 |
| 809 | `sablefish` | None | world | NEW in 2801 |
| 810 | `sea_horse` | None | world | NEW in 2801 |
| 811 | `sperm_whale` | None | world | NEW in 2801 |
| 812 | `mailbox` | Prop | craft | NEW in 2801 |
| 813 | `guestbook` | Prop | craft | NEW in 2801 |
| 814 | `clay_golem` | None | world | NEW in 2801 |
| 815 | `printing_press` | Prop | craft | NEW in 2801 |

## 4. The Hub cells and the 'water shows as stone' symptom

### 4.1 Hub cell state census (measured)

Decoded `<HHBH` 7-byte cells (`docs/protocol/PROTOCOL.md:284-287`; 0 extended cells, 0 trailing bytes):

| file | cells | distinct states | distinct ids | max id |
|---|---:|---:|---:|---:|
| `worlds/hub/hall_cells.txt` | 675,629 | 11 | 11 | 212 |
| `worlds/hub/hub_arena_cells.txt` | 1,477 | 4 | 4 | 206 |

Hall states (all of them): 0 (air, 361,314), 64 (stone 1:0, 271,414), 192 (dirt 3:0, 7,894),
256 (grass_block 4:0, 9,034), 320 (sand 5:0, 7,563), 448 (oak_log 7:0, 269), 3392 (**water
53:0, 6,781**), 5056 (oak_leaves 79:0, 3,324), 5184 (short_grass 81:0, 520), 6528 (snow_block
102:0, 7,489), 13600 (poppy 212:32, 27).

Arena states: 0 (12), 64 (stone, 504), 256 (grass_block, 960), 13184 (obsidian 206:0, 1).

Against the 2301/2801 differences:

- **None** of the Hub's states (hall or arena) is among the 172 states that resolve differently
  on 2801, nor among the 45 placeholder-address differences, nor is any id 756.
- Water (state 3392 = 53 << 6) resolves to `water` / `Water` (record 53) in both builds; every one
  of the 64 states of id 53 is identical.
- Id 48 and 58, the only ones with data-dependent changes, are not used by either Hub file.
- The 1602 +2 shift starts at id 302 and the Hub only uses ids <= 212, so it does not touch the
  Hub cells either.

**Conclusion (measured): the block registry / lookup is not what turns the Hub's water (state
3392) into stone on 2801.** The remaining candidates are outside the registry and are listed in
4.2 as hypotheses.

### 4.2 Other 2801-side changes that could affect block display (hypotheses, not measured)

Measured from `docs/builds/2801/protocol.md` and `docs/builds/2801/changes.md`:

- 2801 adds three block-art/canvas frames that do not exist in 2301: client `break_canvas`
  (`[realm, position, expected, tile]`, 2801 arm 188, `0x141EDE275`), server `canvas_changed`
  (2801 index 198, `0x14373BDB0`) and server `block_art` (2801 index 222, `0x14373BF30`).
- `blocks_changed` moved from index 34 to 35; `block_snapshot_cells` stays 33; the JSON field
  tables are reported identical (protocol.md line 437).
- The server (`znw_pb-server`) only lists `break_canvas` in a pass-through table entry
  (`GameServer.Handle.cs:122`: `["break_canvas"] = "request"`); it has no `canvas_changed` /
  `block_art` handler or sender.
- `_re`/server side, no numeric block id constant above 255 exists in `BuildBlockStateNames`
  (max 212) and `HubArenaRuins` (max 238); `GravestoneBlockId = 237`.

Hypotheses that would explain 'water renders as stone' on 2801 - **not verified**:

1. The 2801 client's `block_snapshot_cells` reader or renderer treating the water state
   differently (e.g. a new canvas/block-art overlay replacing the cell). Note `state 3392 = 0x0D40`;
   its low byte `0x40` is 64 = stone 1:0 - a u8 truncation would show water as stone, but no
   truncation was observed in the registry code; this needs a runtime check of the 2801 snapshot
   decoder/renderer.
2. The 2801 client asking the server for block art (`block_art`) or sending `break_canvas` for
   cells it cannot render; the server does not implement `block_art`.
3. Extended cells / water-logged encoding: the docs mention extended cells with y bit 0x80 and a
   two-byte extension (`0xffde`/`0xffdf`) - `hall_cells.txt` has 0 extended cells, but stored
   edits served from the DB were not inspected.

## 5. Server consequences (znw_pb-server)

Checked in `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server` (the copy at
`Pebble\mods\znw` has the same files).

| constant / data | value | 2301 ok? | 2801 ok? | needs per-build value? |
|---|---|---|---|---|
| `HubRules.ClientSignItemId` (`Features/HubRules.cs:39`) | `609` (Wooden Sign) | yes | **no** - the 2801 client reports `drop_ground_item` with `stack.id = 344` (`canvas_3x2`) | **YES** |
| `HubRules.IsSignSpawn` (`HubRules.cs:45-46`) / `HubRules.GroundItem` (`HubRules.cs:81`) | compares `stackId == 609` | yes | no (falls to `HubGroundItem.Return` -> `ReturnHubGroundItem` -> `HubDropNotice` "Items can't be dropped in the Hub.") | **YES** |
| `GameServer.World.cs:92` `GravestoneBlockId` | `237` (gravestone) | yes | yes (record 237 `gravestone` in both) | no |
| `GameServer.Social.cs:1599-1719` `BuildBlockStateNames` | 102 name/alias entries, ids 0..212 (stone 1, ... water 53, lava 54, clay 56, sandstone 57, gravel 58, wool 96, crystal 184, poppy = 212<<6 with data 32, sunflower = 212<<6 with data 44) | yes | yes - no entry uses an id >= 302, so the 1602->2301 +2 shift affects none; every id <= 212 resolves the same on 2801 | no (but see note) |
| `Server/GameServer.World.cs` `GravestoneBlockId` uses at 1505, 1743, 1900, 1913, 1975, 2263 | `>> 6 == 237` | yes | yes | no |
| `World/HubArenaRuins.cs:39-66` block constants | Stone 1, Cobble 2, Dirt 3, OakPlanks 6, RedwoodPlanks 6 with data 2, AshPlanks 6 with data 4, OakLog 7, Glass 8, ClayPot 16, Lantern 43, MossyCobble 48, Gravel 58, StoneBricks 105, PolishedStone 107, ClayBricks 108, KeepBricks 182, DeadLog 238 | yes | yes (all <= 238) | no |
| `worlds/hub/hall_cells.txt` (675,629 cells) | states only ids 0,1,3,4,5,7,53,79,81,102,212 | yes | yes - none of them differs on 2801; water 3392 = Water | no |
| `worlds/hub/hub_arena_cells.txt` (1,477 cells) | ids 0,1,4,206 | yes | yes | no |
| `worlds/hub/hub_portals.json` | block **names** as strings (`stone_bricks`, `cobble`, `mossy_cobble`, ...), no numeric item ids | yes | yes (name table ids <= 212) | no |
| `profiles/dev.json`, `profiles/prod.json` | no numeric item/block ids (hub geometry, cells file paths, feature flags) | - | - | no |
| `Features/ItemNames.g.cs` | 1602-derived display names (344 = "Long Canvas (3x2)", 609 = "Wooden Sign") | yes | mostly yes; 2801 renames 260/261 to Meat/Cooked Meat | minor |

### 5.1 Why the sign-drop rule fails for 2801

- `HubRules.cs:39`: `public const int ClientSignItemId = 609;`
- `HubRules.cs:46`: `type == "drop_ground_item" && stackId == ClientSignItemId && (count is null || count == 1)`
- `HubRules.cs:81`: `if (type == "drop_ground_item" && stackId == ClientSignItemId && count is null or 1)` -> `HubGroundItem.Block`, otherwise `HubGroundItem.Return`.
- On 2801 the client's unexplained drop is `drop_ground_item` with `stack.id = 344` (item 344 = `canvas_3x2`, Long Canvas (3x2)), `"carried":{"record":"H4sI..."}` (a gzip base64 record that decodes to the 16-byte payload `[56,17,26,143,232,170,83,172,232,126,64,57,81,226,238,75]`), position `[47.5, 70.35, 36.5]` in the Hall, a new random ground `id` about once per second. Live evidence in
  `znw_pb-server\runtime\logs\server-20261231-062822-683.log` (player `v2801e2`, from 08:13:29):
  `{"type":"drop_ground_item","realm":{"kind":"hall"},"item":{"id":1222913555038015240,"stack":{"id":344,"n":1},...`,
  followed by `hub floor: drop_ground_item from v2801e2 lies back at the player's feet for its owner (item 344)`.
  The 2301 client in the older log (`server-20261231-023009-810.log`) sends the same frame with `"stack":{"id":609,"n":1}` (Wooden Sign).
- So the Hub's sign rule is matching the **2301** client's Wooden Sign (609) but the **2801** client reports a different item: Long Canvas (3x2), id 344. This is not an id renumbering: 609 is still `wooden_sign` and 344 is still `canvas_3x2` on 2801.

### 5.2 Recommended translation layer

- Translate **by viewer build** (the build already available as `state.Build`, used the same way
  in `GameServer.Features.cs:1383`: `public static bool LeaderboardHasPlaces(ClientSession state) => state.Build >= Build2801;`).
- Put the per-build item-id sets in `HubRules` (e.g. `ClientSignItemIds(BuiltBuild build)` /
  `IsClientSignItem(int stackId, int build)`): 609 for builds below 2801, and 609 **plus 344**
  (the canvas item the 2801 client reports) for `>= 2026122801`. Use that predicate at
  `HubRules.IsSignSpawn` (`HubRules.cs:45-46`) and `HubRules.GroundItem` (`HubRules.cs:81`), and
  keep `ClientSignItemId` for the 2301 default.
- Alternative (if 344 is a separate 2801 canvas-sync bug rather than the Hub sign): add the
  `{"id":...,"stack":{"id":344,"n":1},"carried":{"record":...}}` drop shape as a
  `HubGroundItem.Block` case (or suppress the notice for repeated frames) - but per-build ids is
  the safer rule since a player can also drop a real canvas.
- Put any block-id translation in the same place: `GameServer.Social.cs` `BuildBlockStateNames`
  (all ids <= 212, no per-build value needed today); if the server ever encodes ids >= 302, use
  `_re/block_names.py` ids +2 for 2301/2801, or read ids from `_re/registry_ids_2301_vs_2801.json`.

## 6. Confidence and unverified

**Read directly from code (high confidence):**

- Item tables: 2301 `0x142E2D228` (500 records) and 2801 `0x14371F958` (560 records), `0x60`-byte
  records, id = qword at `+0x48` low 16 bits; record 609 `wooden_sign` (`0x142E35688` /
  `0x143727DB8`), record 344 `canvas_3x2` (`0x142E2F328` / `0x143721A58`).
- Block registries: emulated constructors 2301 `0x1419628B0..0x141978D15` (stop `0x141975B09`) and
  2801 `0x14109BB70..0x1410B2E50` (stop `0x1410AEDA9`); 333 records each, only record 239 display
  renamed.
- Block lookups: emulated `0x141961DF0` and `0x14109B420` on all 65,536 states with the emulated
  vectors; 172 name differences; state 3392 -> `water`/`Water` in both.
- Hub cells: 675,629 cells (`hall_cells.txt`) and 1,477 cells (`hub_arena_cells.txt`), 7-byte
  `<HHBH`; states listed in section 4.1.
- Server constants: exact lines cited in section 5 (HubRules.cs:39/46/81, GameServer.Social.cs:1599-1719,
  GameServer.World.cs:92, HubArenaRuins.cs:39-66, GameServer.Features.cs:1383).

**Inferred (medium confidence):**

- Item display names (from the concatenated name table; `Raw Porkchop` -> `Meat`,
  `Cooked Porkchop` -> `Cooked Meat` attribution by position). The tokens, kinds, sources and ids
  are exact.
- The 2301/2801 `1602 id` column in the block table assumes the 1602 record order equals the
  2301/2801 order shifted by the two inserted records (confirmed by all data=0 names matching for
  ids 0..301).
- Item ids below 256 are not in the static table (built at runtime); `1 = Stone` comes from
  `_re/item_names.py` `LOW_IDS` and was not re-measured.

**Unverified / not measured:**

- The runtime names of the static placeholder records (`0x142DCE178`, `0x142DCE1B8`,
  `0x142DCE1F8`, `0x142DCE238`, `0x142DCE278`, `0x142DCE2B8` in 2801; `0x142629E00`,
  `0x142629E40`, `0x142629E80`, `0x142629EC0` in 2301) - they are once-cell records filled at
  runtime; at rest they have empty token/name.
- The cause of 'water shows as stone' on 2801: the registry and lookup for state 3392 are identical;
  the remaining candidates (snapshot decoder, block-art/canvas overlay, extended cells in stored
  edits) are hypotheses in section 4.2, not verified.
- 2801 runtime (live) item registry construction was not executed; the static definition table and
  initializer references (`item ids out of order` at `0x14304DAA1`, referenced by `0x141A6251D` in
  function `0x141A525E0`, which uses 0x38-byte runtime records) were read, not run.
- Creative-catalogue (localisation keys per id) was not fully scanned for 2801; the token/kind/source
  fields of the definition table are the authoritative ids.

## 7. Artifacts

- `_re/registry_ids_2301_vs_2801.json` - complete machine-readable item tables, block tables,
  lookup differences and Hub cell census.
- Reproduction scripts (outside the repo): `%TEMP%\opencode\registry\scan_item_reg.py`,
  `dump_items.py`, `emulate_blocks.py`, `emulate_lookup.py`, `hub_states.py`.

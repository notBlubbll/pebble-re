# Pebble block-state catalogue

> **Partial reconstruction, not a complete list of existing or placeable blocks.**
> The tables below give the client definition selected for data value **0**
> for IDs 0–255, examples of additional names, and modeled results for all
> 65,536 packed states. They were
> recovered by executing bounded 1207 code in an isolated emulator with modeled
> helpers, and have **not** been checked against a live
> client, server validation, or saved worlds. Some names, states and the
> behavior of later initialization remain unresolved.

Target (historical reconstruction): **build 2026121207**, SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
PE32+ x86-64. The tables and per-state sections below describe build **1602**
(`2026121602`), SHA256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
45,645,824 bytes, unless a section names another build (see "Build 2001" and
"Build 2301 and 2801"). Since 2026-12-31 the default build is **2801**
(`2026122801`); build 2301 (`2026122301`) is the previous one.
Addresses below are 1207 image-base virtual addresses
(image base `0x140000000`). The repository-root 1206 binary is a different
build; do not reuse these addresses for it.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001` (`Pebble.exe`, 54,460,928 bytes, SHA-256
`25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`) moved the
block constructor to **`0x140CE5E10`-`0x140CFC4A6`** and the registry string
pool to **`0x142722F48`**; the registry vector global is
**`0x1425E3F58`** (ptr) / **`0x1425E3F60`** (len). The state decode
(`data = state & 0x3f`, `block_id = state >> 6`) and the 38-entry copy-index
list (`0x1427246D0`) are **unchanged**. Exactly **two block records were added**
(`beanstalk`, `bean_leaf`) and five display names changed (`magma_crystal` ->
Magic Crystal, `magma_crystal_block`, `purple_lichen` -> Glow Lichen,
`purple_foliage` -> Lichen Sprouts, `magnetic_fuse` -> Magic Dust). The registry
is expected to hold **333** records (1602: 331; medium confidence, inferred
from 212 vs 210 constructor pushes). No sign block exists in either build.
A complete per-ID 2001 table was **not** measured (no 2001 client was run).
Full details: [`docs/builds/2001/blocks.md`](../../builds/2001/blocks.md).

## Build 2301 and 2801

> Derived from the 2301 exe SHA-256 `ec7ed143...` and the 2801 exe SHA-256
> `bd189af2...`, 2026-12-31 (static harvest: no game launched, no code edited).
> Machine-readable data: `_re/registry_ids_2301_vs_2801.json`; full report:
> [`docs/builds/2801/registry-ids.md`](../../builds/2801/registry-ids.md).
> Since 2026-12-31 **2801** (`2026122801`) is the default build; **2301**
> (`2026122301`) is the previous one. Every table in this document describes
> build 1602 unless a section names another build.

### Registry, constructor and lookup (2301 and 2801)

The constructor of each build pushes 64-byte records (token ptr/len, display
ptr/len, texture, render flags) into a stack vector.

| | 2301 | 2801 |
|---|---|---|
| block registry records | 333 | 333 |
| constructor | `0x1419628B0` (bounds `0x1419628B0`-`0x141978D15`) | `0x14109BB70` (bounds `0x14109BB70`-`0x1410B2E50`) |
| lookup (u16 state -> record) | `0x141961DF0` | `0x14109B420` |
| lookup vector globals | ptr `0x142629DC0`, len `0x142629DC8`, init flag `0x14262A050`, late base `0x14341A1C0` = 327 | ptr `0x142DCE138`, len `0x142DCE140`, init flag `0x142DCE448`, late base `0x143D06088` = 327 |
| records added / removed / reordered vs each other | 0 / 0 / 0 | 0 / 0 / 0 |
| render-flag bytes changed | 0 | 0 |

Between 2301 and 2801 the 333 records have identical order and tokens, and the
only record change is one display rename:

| record | token | display 2301 | display 2801 |
|---:|---|---|---|
| 239 | `steam_battery` | Steam Tank | Tank |

### The 1602 -> 2301/2801 shift (+2 from id 302)

Build 1602 had **331** records (`_re/block_names.py`); 2301 and 2801 both have
**333**. The two inserted records are at id **302** (`beanstalk` / Beanstalk)
and id **303** (`bean_leaf` / Beanstalk Leaf), so every 1602 id from **302 to
330** lives at **id + 2** (304-332) on both 2301 and 2801. Ids 0-301 are
identical to 1602. This shift is already present on 2301; it is **not** a 2801
change. The 2301 and 2801 display names in the table are identical (the only
display rename is record 239, above).

| 1602 id | 2301/2801 id | token | display name |
|---:|---:|---|---|
| - (new) | 302 | `beanstalk` | Beanstalk |
| - (new) | 303 | `bean_leaf` | Beanstalk Leaf |
| 302 | 304 | `heart_crystal` | Heart Crystal |
| 303 | 305 | `mana_crystal` | Mana Crystal |
| 304 | 306 | `poppy` | Poppy |
| 305 | 307 | `emberspire` | Emberspire |
| 306 | 308 | `mintfrost` | Mintfrost |
| 307 | 309 | `velvet_spur` | Velvet Spur |
| 308 | 310 | `flower` | Flower |
| 309 | 311 | `oasis_crown` | Oasis Crown |
| 310 | 312 | `meadow_freckles` | Meadow Freckles |
| 311 | 313 | `duskcap` | Duskcap |
| 312 | 314 | `ambercap` | Ambercap |
| 313 | 315 | `peachplume` | Peachplume |
| 314 | 316 | `butter_ruffle` | Butter Ruffle |
| 315 | 317 | `nightbriar` | Nightbriar |
| 316 | 318 | `sunflower` | Sunflower |
| 317 | 319 | `maple_planks` | Maple Planks |
| 318 | 320 | `redwood_planks` | Redwood Planks |
| 319 | 321 | `mangrove_planks` | Mangrove Planks |
| 320 | 322 | `grey_oak_planks` | Ash Planks |
| 321 | 323 | `pine_sapling` | Pine Sapling |
| 322 | 324 | `redwood_sapling` | Redwood Sapling |
| 323 | 325 | `mangrove_sapling` | Mangrove Sapling |
| 324 | 326 | `grey_oak_sapling` | Ash Sapling |
| 325 | 327 | `spikes` | Spikes |
| 326 | 328 | `iron_bars` | Iron Bars |
| 327 | 329 | `chain` | Chain |
| 328 | 330 | `ladder` | Rope |
| 329 | 331 | `skull_post` | Skull on a Stake |
| 330 | 332 | `tnt_barrel` | Explosive Barrel |

So 1602 id 302 (`heart_crystal`) is 304, 1602 id 303 (`mana_crystal`) is 305,
... and 1602 id 330 (`tnt_barrel`) is 332 (the highest id; 333 records are ids
0-332). Side effect of the insertion (identical in both builds): the lookup
returns records 301-303 for some data values, so id 48 (mossy cobblestone)
data 1-6 resolves to `bean_leaf`/`beanstalk` in BOTH 2301 and 2801.

### Lookup state differences on 2801 (172 states)

Both lookups decode `data = state & 0x3F`, `block_id = state >> 6` over all
65,536 states. **172** states resolve to a different name on 2801:

| block id | data | 2301 resolves to | 2801 resolves to | states |
|---:|---|---|---|---:|
| 46 | 40-63 | `iron_bars` / Iron Bars (record 328) | static special record `0x142DCE178` (empty at rest) | 24 |
| 48 | 35, 42, 43 | `mossy_cobble` / Mossy Cobblestone (record 48) | `moss_block` / Moss Block (record 301) | 3 |
| 58 | 34-39, 42-47, 52-55, 57 | `gravel` / Gravel (record 58) | `ash_block` / Ash Block (record 298) | 17 |
| 239 | 0-63 | `steam_battery` / Steam Tank (record 239) | `steam_battery` / Tank (record 239) | 64 |
| 756 | 0-63 | out of range -> Air (record 0) | static special record `0x142DCE238` (new id) | 64 |

Water is unchanged: state 3392 (id 53, data 0) resolves to `water` / Water
(record 53) in both builds, and all 64 states of id 53 resolve identically.

A further **45** states differ only in which static placeholder record VA is
returned for otherwise identical placeholder records (217 state results differ
in total). These static placeholder records are once-cell records filled at
runtime and have empty token/name at rest, so their runtime names are
unverified:

| block id | data | 2301 returns | 2801 returns | states |
|---:|---|---|---|---:|
| 42 | 32-52, 54-62 | `special:0x142629E80` | `special:0x142DCE278` | 30 |
| 70 | 24-27 | `special:0x142629E00` | `special:0x142DCE1B8` | 4 |
| 70 | 28-31 | `special:0x142629E40` | `special:0x142DCE1F8` | 4 |
| 85 | 16-22 | `special:0x142629EC0` | `special:0x142DCE2B8` | 7 |

### New id 756

On 2301, id 756 is out of range: all 64 states (data 0-63) resolve to Air
(record 0). On 2801 the lookup adds a new check (`cmp edx,0x2f4`, id 756) and
all 64 states resolve to the static special record `0x142DCE238` (once-cell
record, empty at rest at static-analysis time). The 333-record registry holds
ids 0-332, so 756 is a lookup-level id only.

### Note for the server (`znw_pb-server`)

`BuildBlockStateNames` in `znw_pb-server`
(`src\ZnwPbServer.Core\Server\GameServer.Social.cs:1608`) is built from the
**1602** table (the same 331-record table as `_re/block_names.py`, live registry
`0x1422a4ac0`) and is therefore **wrong from id 302 upward on both 2301 and
2801**: every id >= 302 must be shifted by +2 (or read from
`_re/registry_ids_2301_vs_2801.json`). Its current entries all use ids
<= 212, so no existing entry is affected today, but no server code should emit
a 1602 id >= 302 for a 2301 or 2801 client. Hub cells are unaffected: hall uses
only ids 0, 1, 3, 4, 5, 7, 53, 79, 81, 102, 212 and arena uses 0, 1, 4, 206.

## Current build 2026121602

The installed build is now **2026121602**, SHA256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
45,645,824 bytes, PE32+ x86-64. The per-state tables below remain 1207
results; this section records what was verified against 1602.

Address mapping: `.text` `VA = file_offset + 0x140000C00` (same delta as
1207); `.rdata` `VA = file_offset + 0x140001800` (1207 used `+0x140002400`).

Block constructor: starts at **`0x140814980`** (function
`0x140814980`-`0x14082A59D`, size `0x15C1D`); the stop point is
**UNKNOWN** for 1602 (the 1207 stop was `0x1410d4cdd`). The air record is
built first from `air` at `0x1425259B0` and `Air` at `0x1425259B3`
(length 3 each; stores `0x1408149F2`-`0x140814A3C`). The 256-entry vector
check is at `0x14082616F`; the following copy loop is driven by the 38-entry
u16 index list at `0x142527138` (values 11, 12, 13, 14, 19-33, 145-163).

Block registry string pool: starts at **`0x1425259B0`** with `airAir`, split
into text chunks around **`0x142525F78`**, **`0x14252634B`** and
**`0x142527077`** (all `.rdata`).

### Verified 1602 block registry and lookup

The live 1602 client keeps a vector of **331** 64-byte block records at
global `0x1422a4ac0` (the vector pointer observed during the scan was
`0x1bd81f41650`). The lookup function is **`0x1403ef090`**. It decodes
`data = state & 0x3f` and `block_id = state >> 6` at `0x1403ef0a4`-`0x1403ef0af`,
then applies the same style of data/ID remapping as 1207. The
constructor-written late-base global at **`0x142b5f208`** is **325**; the
ID 46 data variants use it to select records 325-330. All `331 x 64` inputs
were executed in Unicorn against the live registry vector and live
`.data`/`.bss`, and the resulting display-name ranges are in
`_re/block_names.py` (`lookup(block_id, data)`).

**ID 220 vs ID 221 (iron_block).** The binary lookup maps **ID 221** to
record 221, token `iron_block`, display **Iron Block**; its packed state is
`(221 << 6) = 14144`. **ID 220** maps to record 220, which is an **empty
placeholder** (no token or display name; its texture index is 134, the same
fallback texture as dirt) and packed state `14080`. ID 221 replaces the 1207
Sugar Block. If an external list says "220 = iron_block", it is off by one
(or 0-based / excludes air); the 1602 lookup result is 221. The 1207 ID 221
was `sugar_block` / Sugar Block.

#### New and replaced block tokens in 1602

| ID | Record | Token | Display | Notes |
|---:|---:|---|---|---|
| 37 | 37 | `genie_chest` | Dimensional Chest | display renamed from Genie's Chest |
| 76 | 76 | `magma_crystal` | Magnetic Crystal | display renamed from Magma Crystal |
| 84 | 84 | `magma_crystal_block` | Magnetic Crystal Block | display renamed from Magma Crystal Block |
| 217 | 217 | `conveyor` | Conveyor Belt | replaces 1207 Gumdrop |
| 218 | 218 | `magnet` | Magnetic Field Block | replaces 1207 Gumdrop Bush |
| 221 | 221 | `iron_block` | Iron Block | replaces 1207 Sugar Block; state 14144 |
| 233 | 233 | `assembly_table` | Assembly Table | replaces 1207 Wreath |
| 239 | 239 | `steam_battery` | Steam Tank | replaces 1207 Spooky Glow |
| 240 | 240 | `pressure_plate` | Copper Pressure Plate | empty in 1207 |
| 241 | 241 | `magnetic_switch` | Magnetic Crystal | replaces 1207 Red Felt |
| 242 | 242 | `magnetic_fuse` | Magnetic Dust | replaces 1207 Green Felt |
| 243 | 243 | `gold_block` | Gold Block | replaces 1207 Gold Trim |
| 244 | 244 | `copper_pipe` | Copper Pipe | replaces 1207 Chip Stack |
| 245 | 245 | `copper_operator` | Copper Machine | replaces 1207 Slot Machine |
| 247 | 247 | `copper_block` | Copper Block | replaces 1207 Checker Floor |
| 248 | 248 | `jelly_red` | Liquid Jelly | display renamed from Red Jelly |
| 253 | 253 | `crusher` | Crusher | replaces 1207 Silver Lining |
| 320 | 320 | `grey_oak_planks` | Ash Planks | selected by ID 6 data 4; direct ID 320 also resolves |
| 324 | 324 | `grey_oak_sapling` | Ash Sapling | selected by ID 80 data 8-9/24-25/40-41/56-57; direct ID 324 also resolves |

`grey_oak_planks` and `grey_oak_sapling` are also reachable through the
existing planks/sapling IDs: **ID 6 data 4** gives record 320 (Ash Planks),
and **ID 80 data 8** gives record 324 (Ash Sapling). ID 7 data 4 now gives
record 173 `pale_log` / Pale Log (in 1207 data 4 was Oak Log).

#### Removed / empty data-zero slots in 1602

The following 1207 named IDs now resolve to empty placeholder records:
**213, 214, 216, 219, 220, 222, 223, 224, 225, 226, 227, 228, 231, 232, 235,
250** (Red Hard Candy, Blue Hard Candy, Chocolate Block, Candy Stick,
Lollipop Swirl, Vanilla/Chocolate Sponge, the five Frostings, String Lights,
Gingerbread, Jack o'Lantern, Blue Jelly). The 1207 names absent from the 1602
string pool are listed under "1207 tokens not found in the 1602 pool" below.
Other placeholder IDs present in both builds include 121-124, 129-164,
171-172, 230, 275-293.

The 1207 tokens absent from the 1602 pool text are: `candy_red`, `candy_blue`,
`chocolate_block`, `gumdrop`, `gumdrop_bush`, `candy_stick`, `lollipop`,
`sugar_block`, `sponge_vanilla`, `sponge_chocolate`, `frosting_white`,
`frosting_pink`, `frosting_chocolate`, `frosting_lemon`, `frosting_mint`,
`string_lights`, `gingerbread`, `wreath`, `jack_o_lantern`, `spooky_glow`,
`felt_red`, `felt_green`, `gold_trim`, `chip_stack`, `slot_machine`,
`checker_floor`, `jelly_blue`, `silver_lining`. The 1602 pool also contains
`clayClay Pot`, `Sulfur Block` without a matching lowercase token, and
`placed_lantern` without the display `Lantern`; `pouch_brown` is a texture
name next to Chest, not a separate block token.

#### Shifted records at 320-330

Because `grey_oak_planks` (record 320) and `grey_oak_sapling` (record 324)
were inserted, the late records moved by two:

| 1207 ID / display | 1602 ID / display |
|---:|---|
| 320 Pine Sapling | 321 Pine Sapling |
| 321 Redwood Sapling | 322 Redwood Sapling |
| 322 Mangrove Sapling | 323 Mangrove Sapling |
| 323 Spikes | 325 Spikes |
| 324 Iron Bars | 326 Iron Bars |
| 325 Chain | 327 Chain |
| 326 Rope | 328 Rope |
| 327 Skull on a Stake | 329 Skull on a Stake |
| 328 Explosive Barrel | 330 Explosive Barrel |
| - | 320 Ash Planks (ID 6 data 4) |
| - | 324 Ash Sapling (ID 80 data 8) |

#### Data-variant changes in 1602

- **ID 6**: data 0 Oak Planks; 1 Maple Planks; 2 Redwood Planks; 3 Mangrove
  Planks; **4 Ash Planks** (record 320); 5-63 Oak Planks.
- **ID 7**: data 0 Oak Log; 1 Maple Log; 2 Redwood Log; 3 Mangrove Log;
  **4 Pale Log** (record 173); 5-63 Oak Log.
- **ID 46**: data 0-3 Minecart; 4-7 Spikes (325); 8-11 Iron Bars (326);
  12-19 Chain (327); 20-23 Rope (328); 24-27 Skull on a Stake (329);
  28-31 Explosive Barrel (330); 32-35 Minecart; 36-39 Rope (328);
  40-63 Iron Bars (326). (The 1207 model's 36-39 Minecart and 40-63 Iron
  Bars differ at 36-39.)
- **ID 80**: data 0-1 Oak Sapling; 2-3 Pine; 4-5 Redwood; 6-7 Mangrove;
  **8-9 Ash Sapling** (repeated at 18-19/24-25/34-35/40-41/50-51/56-57
  modulo 16); other values Oak Sapling.
- **ID 42**: data 0-31, 53, 63 Anvil; 32-52 and 54-62 Cauldron (48-49 are
  Cauldron in 1602, Anvil in the 1207 table).
- **ID 10, 18, 48, 58, 76, 85, 98, 212**: same selection structure as the
  1207 table, with the 1602 display names (Magnetic Crystal for ID 76, etc.).
- **ID 53/54/175** (water/lava/icy_lava): all 64 data values still select
  the same record.

#### Full 1602 data-zero lookup

<!-- BEGIN 1602 ZERO-DATA TABLE -->
| Block ID | Definition index | Token | Display name |
|---:|---:|---|---|
| 0 | 0 | `air` | Air |
| 1 | 1 | `stone` | Stone |
| 2 | 2 | `cobble` | Cobblestone |
| 3 | 3 | `dirt` | Dirt |
| 4 | 4 | `grass` | Grass Block |
| 5 | 5 | `sand` | Sand |
| 6 | 6 | `planks` | Oak Planks |
| 7 | 7 | `log` | Oak Log |
| 8 | 8 | `glass` | Glass |
| 9 | 9 | `bedrock` | Bedrock |
| 10 | 10 | `torch` | Torch |
| 11 | 256 | `red_torch` | Red Torch |
| 12 | 257 | `green_torch` | Green Torch |
| 13 | 258 | `blue_torch` | Blue Torch |
| 14 | 259 | `purple_torch` | Purple Torch |
| 15 | 15 | `box` | Storage Pouch |
| 16 | 16 | `clay_pot` | Clay Pot |
| 17 | 17 | `crate` | Crate |
| 18 | 18 | `white_pouch` | White Pouch |
| 19 | 260 | `light_gray_pouch` | Light Gray Pouch |
| 20 | 261 | `gray_pouch` | Gray Pouch |
| 21 | 262 | `black_pouch` | Black Pouch |
| 22 | 263 | `brown_pouch` | Brown Pouch |
| 23 | 264 | `red_pouch` | Red Pouch |
| 24 | 265 | `orange_pouch` | Orange Pouch |
| 25 | 266 | `yellow_pouch` | Yellow Pouch |
| 26 | 267 | `lime_pouch` | Lime Pouch |
| 27 | 268 | `green_pouch` | Green Pouch |
| 28 | 269 | `cyan_pouch` | Cyan Pouch |
| 29 | 270 | `light_blue_pouch` | Light Blue Pouch |
| 30 | 271 | `blue_pouch` | Blue Pouch |
| 31 | 272 | `purple_pouch` | Purple Pouch |
| 32 | 273 | `magenta_pouch` | Magenta Pouch |
| 33 | 274 | `pink_pouch` | Pink Pouch |
| 34 | 34 | `placed_backpack` | Backpack |
| 35 | 35 | `chest` | Chest |
| 36 | 36 | `campfire` | Campfire |
| 37 | 37 | `genie_chest` | Dimensional Chest |
| 38 | 38 | `farmland` | Farmland |
| 39 | 39 | `wheat_crop` | Wheat Crop |
| 40 | 40 | `mushroom` | Mushroom |
| 41 | 41 | `workbench` | Workbench |
| 42 | 42 | `anvil` | Anvil |
| 43 | 43 | `placed_lantern` | Lantern |
| 44 | 44 | `mob_ice` | Block of Ice |
| 45 | 45 | `rail` | Rail |
| 46 | 46 | `minecart_model` | Minecart |
| 47 | 47 | `bone_cage` | Bone Cage |
| 48 | 48 | `mossy_cobble` | Mossy Cobblestone |
| 49 | 49 | `canvas` | Canvas |
| 50 | 50 | `door` | Wooden Door |
| 51 | 51 | `portal_stand` | Portal Stand |
| 52 | 52 | `portal_stand_lit` | Portal Stand |
| 53 | 53 | `water` | Water |
| 54 | 54 | `lava` | Lava |
| 55 | 55 | `hardened_clay` | Hardened Clay |
| 56 | 56 | `clay` | Clay |
| 57 | 57 | `sandstone` | Sandstone |
| 58 | 58 | `gravel` | Gravel |
| 59 | 59 | `magma_stone` | Magma Stone |
| 60 | 60 | `blue_mushroom` | Blue Mushroom |
| 61 | 61 | `mud` | Mud |
| 62 | 62 | `giant_mushroom` | Giant Mushroom |
| 63 | 63 | `iron_ore` | Iron Ore |
| 64 | 64 | `gold_ore` | Gold Ore |
| 65 | 65 | `copper_ore` | Copper Ore |
| 66 | 66 | `mycelium` | Mycelium |
| 67 | 67 | `cave_foliage` | Cave Foliage |
| 68 | 68 | `vine` | Cave Vine |
| 69 | 69 | `mycelium_vine` | Mycelium Vine |
| 70 | 70 | `coal_ore` | Coal Ore |
| 71 | 71 | `purple_lichen` | Purple Lichen |
| 72 | 72 | `purple_mushroom` | Purple Mushroom |
| 73 | 73 | `giant_purple_mushroom` | Giant Purple Mushroom |
| 74 | 74 | `purple_vine` | Purple Vine |
| 75 | 75 | `purple_foliage` | Purple Foliage |
| 76 | 76 | `magma_crystal` | Magnetic Crystal |
| 77 | 77 | `lichen_grass` | Lichen Grass |
| 78 | 78 | `tree_log` | Log |
| 79 | 79 | `leaves` | Oak Leaves |
| 80 | 80 | `sapling` | Oak Sapling |
| 81 | 81 | `short_grass` | Short Grass |
| 82 | 82 | `maple_leaves` | Purple Maple Leaves |
| 83 | 83 | `maple_sapling` | Maple Sapling |
| 84 | 84 | `magma_crystal_block` | Magnetic Crystal Block |
| 85 | 85 | `snow_layer` | Snow |
| 86 | 86 | `snowy_grass` | Snowy Grass Block |
| 87 | 87 | `pine_leaves` | Pine Needles |
| 88 | 88 | `frost_grass` | Frosty Grass |
| 89 | 89 | `redwood_log` | Redwood Log |
| 90 | 90 | `redwood_leaves` | Redwood Leaves |
| 91 | 91 | `mangrove_log` | Mangrove Log |
| 92 | 92 | `hanging_vine` | Hanging Vine |
| 93 | 93 | `lily_pad` | Lily Pad |
| 94 | 94 | `lily_flower` | Flowering Lily Pad |
| 95 | 95 | `giant_lily_pad` | Giant Lily Pad |
| 96 | 96 | `wool` | Wool |
| 97 | 97 | `cactus` | Cactus |
| 98 | 98 | `fallen_log` | Fallen Log |
| 99 | 99 | `roots` | Roots |
| 100 | 100 | `ice` | Ice |
| 101 | 101 | `mushroom_cap` | Mushroom Cap |
| 102 | 102 | `snow_block` | Snow Block |
| 103 | 103 | *empty* | Oak Planks |
| 104 | 104 | `mushroom_stem` | Mushroom Stem |
| 105 | 105 | `stone_bricks` | Stone Bricks |
| 106 | 106 | `sandstone_bricks` | Sandstone Bricks |
| 107 | 107 | `polished_stone` | Polished Stone |
| 108 | 108 | `clay_bricks` | Clay Bricks |
| 109 | 109 | `campfire_out` | Campfire |
| 110 | 110 | `chest_back` | Chest |
| 111 | 111 | `wool_red` | Red Wool |
| 112 | 112 | `wool_blue` | Blue Wool |
| 113 | 113 | `wool_yellow` | Yellow Wool |
| 114 | 114 | `wool_green` | Green Wool |
| 115 | 115 | `wool_light_blue` | Light Blue Wool |
| 116 | 116 | `wool_purple` | Purple Wool |
| 117 | 117 | `wool_orange` | Orange Wool |
| 118 | 118 | `bed` | Bed |
| 119 | 119 | `chalkstone` | Chalkstone |
| 120 | 120 | `cinderstone` | Cinderstone |
| 121 | 121 | *empty* | *empty* |
| 122 | 122 | *empty* | *empty* |
| 123 | 123 | *empty* | *empty* |
| 124 | 124 | *empty* | *empty* |
| 125 | 125 | `cloudbloom` | Cloudbloom |
| 126 | 126 | `honeyreed` | Honeyreed |
| 127 | 127 | `glowsprout` | Glowsprout |
| 128 | 128 | `cinderfern` | Cinderfern |
| 129 | 129 | *empty* | *empty* |
| 130 | 130 | *empty* | *empty* |
| 131 | 131 | *empty* | *empty* |
| 132 | 132 | *empty* | *empty* |
| 133 | 133 | *empty* | *empty* |
| 134 | 134 | *empty* | *empty* |
| 135 | 135 | *empty* | *empty* |
| 136 | 136 | *empty* | *empty* |
| 137 | 137 | *empty* | *empty* |
| 138 | 138 | *empty* | *empty* |
| 139 | 139 | *empty* | *empty* |
| 140 | 140 | *empty* | *empty* |
| 141 | 141 | *empty* | *empty* |
| 142 | 142 | *empty* | *empty* |
| 143 | 143 | *empty* | *empty* |
| 144 | 144 | *empty* | *empty* |
| 145 | 275 | *empty* | *empty* |
| 146 | 276 | *empty* | *empty* |
| 147 | 277 | *empty* | *empty* |
| 148 | 278 | *empty* | *empty* |
| 149 | 279 | *empty* | *empty* |
| 150 | 280 | *empty* | *empty* |
| 151 | 281 | *empty* | *empty* |
| 152 | 282 | *empty* | *empty* |
| 153 | 283 | *empty* | *empty* |
| 154 | 284 | *empty* | *empty* |
| 155 | 285 | *empty* | *empty* |
| 156 | 286 | *empty* | *empty* |
| 157 | 287 | *empty* | *empty* |
| 158 | 288 | *empty* | *empty* |
| 159 | 289 | *empty* | *empty* |
| 160 | 290 | *empty* | *empty* |
| 161 | 291 | *empty* | *empty* |
| 162 | 292 | *empty* | *empty* |
| 163 | 293 | *empty* | *empty* |
| 164 | 164 | *empty* | *empty* |
| 165 | 165 | `glow_vine` | Glow Vine |
| 166 | 166 | `green_mushroom` | Green Mushroom |
| 167 | 167 | `giant_green_mushroom` | Giant Green Mushroom |
| 168 | 168 | `mycelium_leaves` | Mycelium Leaves |
| 169 | 169 | `cold_stone` | Cold Stone |
| 170 | 170 | `ice_stone` | Ice Stone |
| 171 | 171 | *empty* | *empty* |
| 172 | 172 | *empty* | *empty* |
| 173 | 173 | `pale_log` | Pale Log |
| 174 | 174 | `black_ice` | Black Ice |
| 175 | 175 | `icy_lava` | Icy Lava |
| 176 | 176 | `black_snow` | Black Snow |
| 177 | 177 | `crimson_stem` | Crimson Stem |
| 178 | 178 | `crimson_cap` | Crimson Leaves |
| 179 | 179 | `crimson_moss` | Crimson Moss |
| 180 | 180 | `sulfur` | Sulfur Block |
| 181 | 181 | `basalt` | Basalt |
| 182 | 182 | `keep_bricks` | Keep Bricks |
| 183 | 183 | `ember_bricks` | Ember Bricks |
| 184 | 184 | `rime_crystal_block` | Crystal Block |
| 185 | 185 | `bone_block` | Bone Block |
| 186 | 186 | `soot` | Soot |
| 187 | 187 | `red_cactus` | Red Cactus |
| 188 | 188 | `coral` | Coral |
| 189 | 189 | `coral_green` | Green Coral |
| 190 | 190 | `coral_blue` | Blue Coral |
| 191 | 191 | `coral_red` | Red Coral |
| 192 | 192 | `coral_yellow` | Yellow Coral |
| 193 | 193 | `coral_orange` | Orange Coral |
| 194 | 194 | `kelp` | Kelp |
| 195 | 195 | `seagrass` | Seagrass |
| 196 | 196 | `urchin` | Urchin |
| 197 | 197 | `coral_fan` | Coral Fan |
| 198 | 198 | `anemone` | Anemone |
| 199 | 199 | `blue_stone` | Blue Stone Bricks |
| 200 | 200 | `white_stone` | White Stone Bricks |
| 201 | 201 | `glass_red` | Red Stained Glass |
| 202 | 202 | `glass_blue` | Blue Stained Glass |
| 203 | 203 | `glass_yellow` | Yellow Stained Glass |
| 204 | 204 | `glass_green` | Green Stained Glass |
| 205 | 205 | `glass_purple` | Purple Stained Glass |
| 206 | 206 | `obsidian` | Obsidian |
| 207 | 207 | `wild_bloom` | Bloom |
| 208 | 208 | `wild_reed` | Reed |
| 209 | 209 | `wild_bell` | Bells |
| 210 | 210 | `wild_puff` | Puff |
| 211 | 211 | `flower_pink` | Pink Flower |
| 212 | 212 | `flower_red` | Red Flower |
| 213 | 213 | *empty* | *empty* |
| 214 | 214 | *empty* | *empty* |
| 215 | 215 | `candy_cane` | Candy Cane Block |
| 216 | 216 | *empty* | *empty* |
| 217 | 217 | `conveyor` | Conveyor Belt |
| 218 | 218 | `magnet` | Magnetic Field Block |
| 219 | 219 | *empty* | *empty* |
| 220 | 220 | *empty* | *empty* |
| 221 | 221 | `iron_block` | Iron Block |
| 222 | 222 | *empty* | *empty* |
| 223 | 223 | *empty* | *empty* |
| 224 | 224 | *empty* | *empty* |
| 225 | 225 | *empty* | *empty* |
| 226 | 226 | *empty* | *empty* |
| 227 | 227 | *empty* | *empty* |
| 228 | 228 | *empty* | *empty* |
| 229 | 229 | `present` | Present |
| 230 | 230 | *empty* | *empty* |
| 231 | 231 | *empty* | *empty* |
| 232 | 232 | *empty* | *empty* |
| 233 | 233 | `assembly_table` | Assembly Table |
| 234 | 234 | `pumpkin` | Pumpkin |
| 235 | 235 | *empty* | *empty* |
| 236 | 236 | `cobweb` | Cobweb |
| 237 | 237 | `gravestone` | Gravestone |
| 238 | 238 | `dead_log` | Dead Log |
| 239 | 239 | `steam_battery` | Steam Tank |
| 240 | 240 | `pressure_plate` | Copper Pressure Plate |
| 241 | 241 | `magnetic_switch` | Magnetic Crystal |
| 242 | 242 | `magnetic_fuse` | Magnetic Dust |
| 243 | 243 | `gold_block` | Gold Block |
| 244 | 244 | `copper_pipe` | Copper Pipe |
| 245 | 245 | `copper_operator` | Copper Machine |
| 246 | 246 | `neon` | Yellow Neon Light |
| 247 | 247 | `copper_block` | Copper Block |
| 248 | 248 | `jelly_red` | Liquid Jelly |
| 249 | 249 | `jelly_green` | Bouncy Jelly |
| 250 | 250 | *empty* | *empty* |
| 251 | 251 | `cloud` | Cloud |
| 252 | 252 | `rain_cloud` | Rain Cloud |
| 253 | 253 | `crusher` | Crusher |
| 254 | 254 | `fire_block` | Fire |
| 255 | 255 | `silver_chest` | Silver Chest |
| 256 | 256 | `red_torch` | Red Torch |
| 257 | 257 | `green_torch` | Green Torch |
| 258 | 258 | `blue_torch` | Blue Torch |
| 259 | 259 | `purple_torch` | Purple Torch |
| 260 | 260 | `light_gray_pouch` | Light Gray Pouch |
| 261 | 261 | `gray_pouch` | Gray Pouch |
| 262 | 262 | `black_pouch` | Black Pouch |
| 263 | 263 | `brown_pouch` | Brown Pouch |
| 264 | 264 | `red_pouch` | Red Pouch |
| 265 | 265 | `orange_pouch` | Orange Pouch |
| 266 | 266 | `yellow_pouch` | Yellow Pouch |
| 267 | 267 | `lime_pouch` | Lime Pouch |
| 268 | 268 | `green_pouch` | Green Pouch |
| 269 | 269 | `cyan_pouch` | Cyan Pouch |
| 270 | 270 | `light_blue_pouch` | Light Blue Pouch |
| 271 | 271 | `blue_pouch` | Blue Pouch |
| 272 | 272 | `purple_pouch` | Purple Pouch |
| 273 | 273 | `magenta_pouch` | Magenta Pouch |
| 274 | 274 | `pink_pouch` | Pink Pouch |
| 275 | 275 | *empty* | *empty* |
| 276 | 276 | *empty* | *empty* |
| 277 | 277 | *empty* | *empty* |
| 278 | 278 | *empty* | *empty* |
| 279 | 279 | *empty* | *empty* |
| 280 | 280 | *empty* | *empty* |
| 281 | 281 | *empty* | *empty* |
| 282 | 282 | *empty* | *empty* |
| 283 | 283 | *empty* | *empty* |
| 284 | 284 | *empty* | *empty* |
| 285 | 285 | *empty* | *empty* |
| 286 | 286 | *empty* | *empty* |
| 287 | 287 | *empty* | *empty* |
| 288 | 288 | *empty* | *empty* |
| 289 | 289 | *empty* | *empty* |
| 290 | 290 | *empty* | *empty* |
| 291 | 291 | *empty* | *empty* |
| 292 | 292 | *empty* | *empty* |
| 293 | 293 | *empty* | *empty* |
| 294 | 294 | `pink_torch` | Pink Torch |
| 295 | 295 | `orange_torch` | Orange Torch |
| 296 | 296 | `cyan_torch` | Cyan Torch |
| 297 | 297 | `burnt_log` | Burnt Log |
| 298 | 298 | `ash_block` | Ash Block |
| 299 | 299 | `ash_pile` | Ash Pile |
| 300 | 300 | `purple_maple_log` | Maple Log |
| 301 | 301 | `moss_block` | Moss Block |
| 302 | 302 | `heart_crystal` | Heart Crystal |
| 303 | 303 | `mana_crystal` | Mana Crystal |
| 304 | 304 | `poppy` | Poppy |
| 305 | 305 | `emberspire` | Emberspire |
| 306 | 306 | `mintfrost` | Mintfrost |
| 307 | 307 | `velvet_spur` | Velvet Spur |
| 308 | 308 | `flower` | Flower |
| 309 | 309 | `oasis_crown` | Oasis Crown |
| 310 | 310 | `meadow_freckles` | Meadow Freckles |
| 311 | 311 | `duskcap` | Duskcap |
| 312 | 312 | `ambercap` | Ambercap |
| 313 | 313 | `peachplume` | Peachplume |
| 314 | 314 | `butter_ruffle` | Butter Ruffle |
| 315 | 315 | `nightbriar` | Nightbriar |
| 316 | 316 | `sunflower` | Sunflower |
| 317 | 317 | `maple_planks` | Maple Planks |
| 318 | 318 | `redwood_planks` | Redwood Planks |
| 319 | 319 | `mangrove_planks` | Mangrove Planks |
| 320 | 320 | `grey_oak_planks` | Ash Planks |
| 321 | 321 | `pine_sapling` | Pine Sapling |
| 322 | 322 | `redwood_sapling` | Redwood Sapling |
| 323 | 323 | `mangrove_sapling` | Mangrove Sapling |
| 324 | 324 | `grey_oak_sapling` | Ash Sapling |
| 325 | 325 | `spikes` | Spikes |
| 326 | 326 | `iron_bars` | Iron Bars |
| 327 | 327 | `chain` | Chain |
| 328 | 328 | `ladder` | Rope |
| 329 | 329 | `skull_post` | Skull on a Stake |
| 330 | 330 | `tnt_barrel` | Explosive Barrel |
<!-- END 1602 ZERO-DATA TABLE -->

### UNKNOWN in 1602

The 1602 constructor stop point and later initialization are not modeled
here; the registry vector and lookup results above are live-runtime
measurements. Whether a state can be placed/rendered is separate from
lookup: in live local tests the test client ignored some new record states in
`blocks_changed` and disconnected on some snapshots containing them (see the
world docs); treat in-game renderability of the new IDs as unverified until
the matching 1602 assets are confirmed.

## Encoding and limitations

The inspected lookup at `0x1403471a0` decodes a u16 state using
`data = state & 63` and `block_id = state >> 6` (`0x1403471bb` and
`0x1403471bf`). Thus `state = (block_id << 6) | data`, with a 10-bit
encoded ID and 6-bit data field. For example, `0x1d80` and `0x1d84`
both encode ID 118, with data 0 and 4 respectively. The inspected
`/mirror bed` path writes both states (`0x1402dfcec`, `0x1402dfd13`).

**Do not use a registry index as an ID.** The lookup has data-dependent
remapping before it multiplies the selected index by 64 (`0x14034724b`
through `0x1403475d4`); it also has special definitions outside the array.
For example, the synthetic lookup of ID 11, data 0 selects registry index 256,
while ID 6 selects index 6 for data 0 and indices 317–319 for data 1–3.
Whether a server accepts a particular encoded state is not established by this
lookup. A token, registry index, item ID, instance ID and packed state are
separate concepts; no formula relating block IDs to item IDs is claimed.

## How this table was reconstructed

The constructor beginning at `0x1410c1b90` (1602: `0x140814980`) creates 64-byte records. The first
record receives explicit `air` / `Air` pointers and lengths at
`0x1410c1bff`–`0x1410c1c1c` (1602: `air` at `0x1425259B0`, `Air` at `0x1425259B3`, stores `0x1408149F2`–`0x140814A3C`); the lookup selects it for state zero.
The constructor checks that the initial vector has 256 entries at
`0x1410d37bd`. It then copies selected earlier records to later indexes and
clears their original name pairs (`0x1410d38e7`–`0x1410d3938`). This is
why simple constructor order or a scan of the concatenated string pool is not
sufficient to map IDs to names.

**Build 2026121602:** the constructor runs `0x140814980`–`0x14082A59D`.
Its stop point, taken in 1207 as the call immediately before name-to-index map
construction, is **UNKNOWN** for 1602: the name map is an argument already
built by the caller `0x140CFE6D0`–`0x140D0742E`, which calls the record builder
at `0x140D055DB`, and no single corresponding call was identified unambiguously.

`_re/block_constructor_probe.py` runs the constructor **only through
`0x1410d4cdd`**, before name-to-index map construction and later
initialization, in Unicorn. It executes the additional record producer at
`0x140393410` and its generation loop at `0x140d63470`.
Allocation, formatting, texture lookup and several record-building calls are
modeled or stubbed; no process is started or attached, and no game assets,
player data or network are accessed. The simulated prefix has 329 entries;
nonempty names must point into the executable's file-backed `.rdata`. The
same probe executes the lookup separately with those entries' count as a
synthetic bound. Its 329-entry count and the constructor-written global at
`0x1426d9140` (value 323, written at `0x1410d4bd0`) are carried into
that isolated lookup. The first table has 211 entries with both token and
display name, one with an empty token, and 44 with both fields empty. The
constructor and lookup results are **reconstructed candidates**, not an independent runtime
measurement. Later initialization and external helper behavior are not fully
modeled.

The simulated allocator reserves capacity for 1,024 records up front, rather
than reproducing the real vector's growth and allocation history. Texture
lookup is forced to zero and parts of some record-building outputs are zeroed,
so texture/material fields from this probe are **not** reliable. The table
uses only the first 32 bytes of each record (the two name pointer/length
pairs); allocator failures, real reallocation side effects and later writes
remain unverified. Static disassembly independently confirms that the modeled
record builder copies those four name fields from its arguments
(stores at 0x14106bd16–0x14106bd21) and that the separately modeled texture
helper writes outside those name fields (0x14106ba70–0x14106ba84).

The probe separately executes the straight-line construction of four special
records at `0x1410d69a0`–`0x1410d6c32`, the name copy from modeled registry
entry 102 at `0x1410d4ef1`–`0x1410d4f32`, and the successful once-cell copy
callback at `0x140e88f50`, with its two memcpy calls modeled. The constructor
passes the aggregate at stack offset `0xc0` and global `0x141e82ea8` to the
once-cell helper at `0x1410d7136`–`0x1410d7145`; its callback copies the first
qword and remaining `0x288` bytes (`0x140e88f70`–`0x140e88faa`). The four
name pairs at aggregate offsets `0x48`, `0x88`, `0xc8` and `0x108` therefore
land at the special addresses returned by the modeled lookup. The once-cell
dispatch, later writes, full initialization and live state are not emulated;
these names remain reconstructed candidates, not verified live mappings.

The table shows the definition selected for **data 0 only**. An *empty* field
is what this bounded reconstruction found; it does not prove an ID is unused.
Both an ID and an index are shown so their distinction remains visible. Adjacent
empty rows are grouped only when both the IDs and indexes are consecutive; each
ID in such a range maps to the corresponding index in the displayed range.

## Data-zero lookup results

<!-- BEGIN ZERO-DATA TABLE -->
| Block ID | Definition index | Token | Display name |
|---:|---:|---|---|
| 0 | 0 | `air` | Air |
| 1 | 1 | `stone` | Stone |
| 2 | 2 | `cobble` | Cobblestone |
| 3 | 3 | `dirt` | Dirt |
| 4 | 4 | `grass` | Grass Block |
| 5 | 5 | `sand` | Sand |
| 6 | 6 | `planks` | Oak Planks |
| 7 | 7 | `log` | Oak Log |
| 8 | 8 | `glass` | Glass |
| 9 | 9 | `bedrock` | Bedrock |
| 10 | 10 | `torch` | Torch |
| 11 | 256 | `red_torch` | Red Torch |
| 12 | 257 | `green_torch` | Green Torch |
| 13 | 258 | `blue_torch` | Blue Torch |
| 14 | 259 | `purple_torch` | Purple Torch |
| 15 | 15 | `box` | Storage Pouch |
| 16 | 16 | `clay_pot` | Clay Pot |
| 17 | 17 | `crate` | Crate |
| 18 | 18 | `white_pouch` | White Pouch |
| 19 | 260 | `light_gray_pouch` | Light Gray Pouch |
| 20 | 261 | `gray_pouch` | Gray Pouch |
| 21 | 262 | `black_pouch` | Black Pouch |
| 22 | 263 | `brown_pouch` | Brown Pouch |
| 23 | 264 | `red_pouch` | Red Pouch |
| 24 | 265 | `orange_pouch` | Orange Pouch |
| 25 | 266 | `yellow_pouch` | Yellow Pouch |
| 26 | 267 | `lime_pouch` | Lime Pouch |
| 27 | 268 | `green_pouch` | Green Pouch |
| 28 | 269 | `cyan_pouch` | Cyan Pouch |
| 29 | 270 | `light_blue_pouch` | Light Blue Pouch |
| 30 | 271 | `blue_pouch` | Blue Pouch |
| 31 | 272 | `purple_pouch` | Purple Pouch |
| 32 | 273 | `magenta_pouch` | Magenta Pouch |
| 33 | 274 | `pink_pouch` | Pink Pouch |
| 34 | 34 | `placed_backpack` | Backpack |
| 35 | 35 | `chest` | Chest |
| 36 | 36 | `campfire` | Campfire |
| 37 | 37 | `genie_chest` | Genie's Chest |
| 38 | 38 | `farmland` | Farmland |
| 39 | 39 | `wheat_crop` | Wheat Crop |
| 40 | 40 | `mushroom` | Mushroom |
| 41 | 41 | `workbench` | Workbench |
| 42 | 42 | `anvil` | Anvil |
| 43 | 43 | `placed_lantern` | Lantern |
| 44 | 44 | `mob_ice` | Block of Ice |
| 45 | 45 | `rail` | Rail |
| 46 | 46 | `minecart_model` | Minecart |
| 47 | 47 | `bone_cage` | Bone Cage |
| 48 | 48 | `mossy_cobble` | Mossy Cobblestone |
| 49 | 49 | `canvas` | Canvas |
| 50 | 50 | `door` | Wooden Door |
| 51 | 51 | `portal_stand` | Portal Stand |
| 52 | 52 | `portal_stand_lit` | Portal Stand |
| 53 | 53 | `water` | Water |
| 54 | 54 | `lava` | Lava |
| 55 | 55 | `hardened_clay` | Hardened Clay |
| 56 | 56 | `clay` | Clay |
| 57 | 57 | `sandstone` | Sandstone |
| 58 | 58 | `gravel` | Gravel |
| 59 | 59 | `magma_stone` | Magma Stone |
| 60 | 60 | `blue_mushroom` | Blue Mushroom |
| 61 | 61 | `mud` | Mud |
| 62 | 62 | `giant_mushroom` | Giant Mushroom |
| 63 | 63 | `iron_ore` | Iron Ore |
| 64 | 64 | `gold_ore` | Gold Ore |
| 65 | 65 | `copper_ore` | Copper Ore |
| 66 | 66 | `mycelium` | Mycelium |
| 67 | 67 | `cave_foliage` | Cave Foliage |
| 68 | 68 | `vine` | Cave Vine |
| 69 | 69 | `mycelium_vine` | Mycelium Vine |
| 70 | 70 | `coal_ore` | Coal Ore |
| 71 | 71 | `purple_lichen` | Purple Lichen |
| 72 | 72 | `purple_mushroom` | Purple Mushroom |
| 73 | 73 | `giant_purple_mushroom` | Giant Purple Mushroom |
| 74 | 74 | `purple_vine` | Purple Vine |
| 75 | 75 | `purple_foliage` | Purple Foliage |
| 76 | 76 | `magma_crystal` | Magma Crystal |
| 77 | 77 | `lichen_grass` | Lichen Grass |
| 78 | 78 | `tree_log` | Log |
| 79 | 79 | `leaves` | Oak Leaves |
| 80 | 80 | `sapling` | Oak Sapling |
| 81 | 81 | `short_grass` | Short Grass |
| 82 | 82 | `maple_leaves` | Purple Maple Leaves |
| 83 | 83 | `maple_sapling` | Maple Sapling |
| 84 | 84 | `magma_crystal_block` | Magma Crystal Block |
| 85 | 85 | `snow_layer` | Snow |
| 86 | 86 | `snowy_grass` | Snowy Grass Block |
| 87 | 87 | `pine_leaves` | Pine Needles |
| 88 | 88 | `frost_grass` | Frosty Grass |
| 89 | 89 | `redwood_log` | Redwood Log |
| 90 | 90 | `redwood_leaves` | Redwood Leaves |
| 91 | 91 | `mangrove_log` | Mangrove Log |
| 92 | 92 | `hanging_vine` | Hanging Vine |
| 93 | 93 | `lily_pad` | Lily Pad |
| 94 | 94 | `lily_flower` | Flowering Lily Pad |
| 95 | 95 | `giant_lily_pad` | Giant Lily Pad |
| 96 | 96 | `wool` | Wool |
| 97 | 97 | `cactus` | Cactus |
| 98 | 98 | `fallen_log` | Fallen Log |
| 99 | 99 | `roots` | Roots |
| 100 | 100 | `ice` | Ice |
| 101 | 101 | `mushroom_cap` | Mushroom Cap |
| 102 | 102 | `snow_block` | Snow Block |
| 103 | 103 | *empty* | Oak Planks |
| 104 | 104 | `mushroom_stem` | Mushroom Stem |
| 105 | 105 | `stone_bricks` | Stone Bricks |
| 106 | 106 | `sandstone_bricks` | Sandstone Bricks |
| 107 | 107 | `polished_stone` | Polished Stone |
| 108 | 108 | `clay_bricks` | Clay Bricks |
| 109 | 109 | `campfire_out` | Campfire |
| 110 | 110 | `chest_back` | Chest |
| 111 | 111 | `wool_red` | Red Wool |
| 112 | 112 | `wool_blue` | Blue Wool |
| 113 | 113 | `wool_yellow` | Yellow Wool |
| 114 | 114 | `wool_green` | Green Wool |
| 115 | 115 | `wool_light_blue` | Light Blue Wool |
| 116 | 116 | `wool_purple` | Purple Wool |
| 117 | 117 | `wool_orange` | Orange Wool |
| 118 | 118 | `bed` | Bed |
| 119 | 119 | `chalkstone` | Chalkstone |
| 120 | 120 | `cinderstone` | Cinderstone |
| 121-124 | 121-124 | *empty* | *empty* |
| 125 | 125 | `cloudbloom` | Cloudbloom |
| 126 | 126 | `honeyreed` | Honeyreed |
| 127 | 127 | `glowsprout` | Glowsprout |
| 128 | 128 | `cinderfern` | Cinderfern |
| 129-144 | 129-144 | *empty* | *empty* |
| 145-163 | 275-293 | *empty* | *empty* |
| 164 | 164 | *empty* | *empty* |
| 165 | 165 | `glow_vine` | Glow Vine |
| 166 | 166 | `green_mushroom` | Green Mushroom |
| 167 | 167 | `giant_green_mushroom` | Giant Green Mushroom |
| 168 | 168 | `mycelium_leaves` | Mycelium Leaves |
| 169 | 169 | `cold_stone` | Cold Stone |
| 170 | 170 | `ice_stone` | Ice Stone |
| 171-172 | 171-172 | *empty* | *empty* |
| 173 | 173 | `pale_log` | Pale Log |
| 174 | 174 | `black_ice` | Black Ice |
| 175 | 175 | `icy_lava` | Icy Lava |
| 176 | 176 | `black_snow` | Black Snow |
| 177 | 177 | `crimson_stem` | Crimson Stem |
| 178 | 178 | `crimson_cap` | Crimson Leaves |
| 179 | 179 | `crimson_moss` | Crimson Moss |
| 180 | 180 | `sulfur` | Sulfur Block |
| 181 | 181 | `basalt` | Basalt |
| 182 | 182 | `keep_bricks` | Keep Bricks |
| 183 | 183 | `ember_bricks` | Ember Bricks |
| 184 | 184 | `rime_crystal_block` | Crystal Block |
| 185 | 185 | `bone_block` | Bone Block |
| 186 | 186 | `soot` | Soot |
| 187 | 187 | `red_cactus` | Red Cactus |
| 188 | 188 | `coral` | Coral |
| 189 | 189 | `coral_green` | Green Coral |
| 190 | 190 | `coral_blue` | Blue Coral |
| 191 | 191 | `coral_red` | Red Coral |
| 192 | 192 | `coral_yellow` | Yellow Coral |
| 193 | 193 | `coral_orange` | Orange Coral |
| 194 | 194 | `kelp` | Kelp |
| 195 | 195 | `seagrass` | Seagrass |
| 196 | 196 | `urchin` | Urchin |
| 197 | 197 | `coral_fan` | Coral Fan |
| 198 | 198 | `anemone` | Anemone |
| 199 | 199 | `blue_stone` | Blue Stone Bricks |
| 200 | 200 | `white_stone` | White Stone Bricks |
| 201 | 201 | `glass_red` | Red Stained Glass |
| 202 | 202 | `glass_blue` | Blue Stained Glass |
| 203 | 203 | `glass_yellow` | Yellow Stained Glass |
| 204 | 204 | `glass_green` | Green Stained Glass |
| 205 | 205 | `glass_purple` | Purple Stained Glass |
| 206 | 206 | `obsidian` | Obsidian |
| 207 | 207 | `wild_bloom` | Bloom |
| 208 | 208 | `wild_reed` | Reed |
| 209 | 209 | `wild_bell` | Bells |
| 210 | 210 | `wild_puff` | Puff |
| 211 | 211 | `flower_pink` | Pink Flower |
| 212 | 212 | `flower_red` | Red Flower |
| 213 | 213 | `candy_red` | Red Hard Candy |
| 214 | 214 | `candy_blue` | Blue Hard Candy |
| 215 | 215 | `candy_cane` | Candy Cane Block |
| 216 | 216 | `chocolate_block` | Chocolate Block |
| 217 | 217 | `gumdrop` | Gumdrop |
| 218 | 218 | `gumdrop_bush` | Gumdrop Bush |
| 219 | 219 | `candy_stick` | Candy Stick |
| 220 | 220 | `lollipop` | Lollipop Swirl |
| 221 | 221 | `sugar_block` | Sugar Block |
| 222 | 222 | `sponge_vanilla` | Vanilla Sponge |
| 223 | 223 | `sponge_chocolate` | Chocolate Sponge |
| 224 | 224 | `frosting_white` | Cream Frosting |
| 225 | 225 | `frosting_pink` | Strawberry Frosting |
| 226 | 226 | `frosting_chocolate` | Chocolate Frosting |
| 227 | 227 | `frosting_lemon` | Lemon Frosting |
| 228 | 228 | `frosting_mint` | Mint Frosting |
| 229 | 229 | `present` | Present |
| 230 | 230 | *empty* | *empty* |
| 231 | 231 | `string_lights` | String Lights |
| 232 | 232 | `gingerbread` | Gingerbread |
| 233 | 233 | `wreath` | Wreath |
| 234 | 234 | `pumpkin` | Pumpkin |
| 235 | 235 | `jack_o_lantern` | Jack o'Lantern |
| 236 | 236 | `cobweb` | Cobweb |
| 237 | 237 | `gravestone` | Gravestone |
| 238 | 238 | `dead_log` | Dead Log |
| 239 | 239 | `spooky_glow` | Spooky Glow |
| 240 | 240 | *empty* | *empty* |
| 241 | 241 | `felt_red` | Red Felt |
| 242 | 242 | `felt_green` | Green Felt |
| 243 | 243 | `gold_trim` | Gold Trim |
| 244 | 244 | `chip_stack` | Chip Stack |
| 245 | 245 | `slot_machine` | Slot Machine |
| 246 | 246 | `neon` | Yellow Neon Light |
| 247 | 247 | `checker_floor` | Checker Floor |
| 248 | 248 | `jelly_red` | Red Jelly |
| 249 | 249 | `jelly_green` | Bouncy Jelly |
| 250 | 250 | `jelly_blue` | Blue Jelly |
| 251 | 251 | `cloud` | Cloud |
| 252 | 252 | `rain_cloud` | Rain Cloud |
| 253 | 253 | `silver_lining` | Silver Lining |
| 254 | 254 | `fire_block` | Fire |
| 255 | 255 | `silver_chest` | Silver Chest |
<!-- END ZERO-DATA TABLE -->

## Additional names selected by nonzero data

The probe executes all 64 data values for each ID in 0–255 and selects one
representative state for each additional record with both name fields present
that was not already selected by any data-zero row. These 35 entries plus
the 211 named data-zero entries account for the 246 records with both name
fields in this bounded reconstruction. This is **not** a list of all data
values selecting each name, a proof that the states are valid in gameplay,
or a complete list of all existing blocks. It does not cover IDs above 255,
special definitions, or names possibly changed by later initialization.

<!-- BEGIN ADDITIONAL-NAMES TABLE -->
| Block ID | Example data | Definition index | Token | Display name |
|---:|---:|---:|---|---|
| 6 | 1 | 317 | `maple_planks` | Maple Planks |
| 6 | 2 | 318 | `redwood_planks` | Redwood Planks |
| 6 | 3 | 319 | `mangrove_planks` | Mangrove Planks |
| 7 | 1 | 300 | `purple_maple_log` | Maple Log |
| 10 | 40 | 294 | `pink_torch` | Pink Torch |
| 10 | 48 | 295 | `orange_torch` | Orange Torch |
| 10 | 56 | 296 | `cyan_torch` | Cyan Torch |
| 46 | 4 | 323 | `spikes` | Spikes |
| 46 | 8 | 324 | `iron_bars` | Iron Bars |
| 46 | 12 | 325 | `chain` | Chain |
| 46 | 20 | 326 | `ladder` | Rope |
| 46 | 24 | 327 | `skull_post` | Skull on a Stake |
| 46 | 28 | 328 | `tnt_barrel` | Explosive Barrel |
| 48 | 7 | 301 | `moss_block` | Moss Block |
| 58 | 7 | 298 | `ash_block` | Ash Block |
| 76 | 24 | 302 | `heart_crystal` | Heart Crystal |
| 76 | 28 | 303 | `mana_crystal` | Mana Crystal |
| 80 | 2 | 320 | `pine_sapling` | Pine Sapling |
| 80 | 4 | 321 | `redwood_sapling` | Redwood Sapling |
| 80 | 6 | 322 | `mangrove_sapling` | Mangrove Sapling |
| 85 | 32 | 299 | `ash_pile` | Ash Pile |
| 98 | 6 | 297 | `burnt_log` | Burnt Log |
| 212 | 32 | 304 | `poppy` | Poppy |
| 212 | 33 | 305 | `emberspire` | Emberspire |
| 212 | 34 | 306 | `mintfrost` | Mintfrost |
| 212 | 35 | 307 | `velvet_spur` | Velvet Spur |
| 212 | 36 | 308 | `flower` | Flower |
| 212 | 37 | 309 | `oasis_crown` | Oasis Crown |
| 212 | 38 | 310 | `meadow_freckles` | Meadow Freckles |
| 212 | 39 | 311 | `duskcap` | Duskcap |
| 212 | 40 | 312 | `ambercap` | Ambercap |
| 212 | 41 | 313 | `peachplume` | Peachplume |
| 212 | 42 | 314 | `butter_ruffle` | Butter Ruffle |
| 212 | 43 | 315 | `nightbriar` | Nightbriar |
| 212 | 44 | 316 | `sunflower` | Sunflower |
<!-- END ADDITIONAL-NAMES TABLE -->

ID 46 data 4, 8, 12, 20, 24 and 28 select the six later records only
when the constructor-written global is supplied to the separate lookup.
If that global is zero, the same synthetic lookup for ID 46/data 4 selects
index 46 instead. The constructor writes the global before producing those
records; this is still an emulated result, not a live-world measurement.

## Other examples of nonzero data

These are synthetic executions of the lookup, using the reconstructed record
names; they do not demonstrate that every state can occur in gameplay.

| Block ID | Data | Selected definition |
|---:|---:|---|
| 6 | 0 | index 6: `planks` / Oak Planks |
| 6 | 1, 2, 3 | indices 317, 318, 319: Maple, Redwood, Mangrove Planks |
| 7 | 1, 2, 3 | indices 300, 89, 91: Maple, Redwood, Mangrove Log |
| 18 | 4 | index 260: Light Gray Pouch |
| 42 | 32–47, 50–52, 54–62 | special `0x141e82f70`: `cauldron` / Cauldron |
| 70 | 24–27 | special `0x141e82ef0`: `flint_nodule` / Loose Flint |
| 70 | 28–31 | special `0x141e82f30`: `ground_stick` / Fallen Sticks |
| 85 | 16–22 | special `0x141e82fb0`: `snow_block` / Snow Block |
| 118 | 0, 4 | index 118: `bed` / Bed |

For ID 6, the data 1–3 remapping is visible at `0x140347276`–`0x140347294`;
ID 70 and 85 special cases begin at `0x1403471c3`. Avoid assuming any
data value has the same name as data 0 without checking the model below.

## Water and other families

In the bounded 1207 lookup model, **all** data values 0–63 for block ID 53
select definition 53, `water`. Likewise ID 54 selects `lava` and ID 175
selects `icy_lava` for all 64 values. This checks **definition selection
only**: the game could still use the data bits or neighboring blocks to change
shape, rendering or behavior. It does not identify water heights, flow,
sources, waterfalls, valid states or any missing in-game variation. There are
31 numbered `water_0.png`–`water_30.png` and 43 numbered
`lava_0.png`–`lava_42.png` texture files in the installed assets (the same
31 water and 43 lava textures are present in 1602);
the filenames alone do not establish their use or mean 31 or 43 block types.

A separate emulated liquid query at `0x1407fbca0`, with its world-lookup call
stubbed to return the requested state, returns ID 53 or 54 and the data value
for 0–7; data 8–63 returns 8. This describes that one query, not complete
fluid behavior, actual flow levels or rendering. Icy lava is not covered by
this limited query probe. No literal `Swamp Water` block was established in
the available builds; color variations and named block variants are different
claims. The embedded shader also contains a marsh-water tint path; that is
evidence of a color treatment, not a separate block token or ID. Its runtime
selection and visible effect have not been independently verified.

There is also a **separate cauldron-water texture path**, not another
established water block ID. In 1207, the routine at `0x14095cdc0` looks up
`blocks/water_0` and, if available, generates tinted image variants for
indices 2–15 using a color table and registers names of the form
`blocks/cauldron_water_<index>` (`0x14095d1d3`–`0x14095d826`). A
separate name formatter maps selector 1 to `blocks/water_0` and other
selectors to the cauldron-water naming pattern (`0x1408cb210`). These are
static texture-generation observations; the mapping of cauldron contents to
selectors and their in-game appearance are unverified. They do not prove
additional placeable water IDs or state meanings. The item catalog separately
lists a Cauldron item, ID 617; that is an **item ID**, not a block ID.

The same modeled lookup does select **different named definitions** for some
other families. Examples below are representative data values, not all valid
states; the selected definitions and live gameplay remain unverified:

| Block ID | Examples of data and selected definitions |
|---:|---|
| 6 | 0 Oak Planks; 1 Maple, 2 Redwood, 3 Mangrove Planks |
| 7 | 0 Oak Log; 1 Maple, 2 Redwood, 3 Mangrove Log |
| 10 | 0 Torch; 8 Red, 16 Green, 24 Blue, 32 Purple, 40 Pink, 48 Orange, 56 Cyan Torch |
| 18 | 0 White Pouch; multiples of 4 through 60 select 15 other pouch colors |
| 46 | 0 Minecart; 4 Spikes, 8 Iron Bars, 12 Chain, 20 Rope, 24 Skull on a Stake, 28 Explosive Barrel |
| 48, 58 | data 7 selects Moss Block and Ash Block respectively |
| 76 | 0 Magma Crystal; 24 Heart Crystal, 28 Mana Crystal |
| 80 | 0 Oak Sapling; 2 Pine, 4 Redwood, 6 Mangrove Sapling |
| 85, 98 | data 32 selects Ash Pile; data 6 selects Burnt Log respectively |
| 212 | 0 Red Flower; data 32–44 select Poppy, Emberspire and other flowers through Sunflower |

## Full modeled lookup by data value

This table enumerates every u16 input, grouping data values that select the
same result. An entry for ID `n` and data `d` is the synthetic lookup of
`(n << 6) | d`; it does **not** establish that the state is placeable or valid.
The lookup uses the partial constructor's 329-entry count and late-base value,
not a measurement of the fully initialized game. The model gives 21,013
index-selected states, 43 special-definition states and 44,480 fallback states.
In particular, IDs 256–328 select indices within that synthetic bound and IDs
329–1023 fall back; this is not proof that those IDs exist or are usable.

For grouped empty rows, the ID and definition-index ranges correspond
positionally. A special address is outside the normal index array; its shown
name comes from the separate modeled constructor/copy described above.
*Fallback* means the lookup took the out-of-bound path
in this model, not necessarily that the state is empty or invalid in-game.
All names and mappings carry the reconstruction limitations above.

<!-- BEGIN ALL-DATA TABLE -->
| Block ID | Data values | Definition index / result | Token | Display name |
|---:|---|---|---|---|
| 0 | 0-63 | 0 | `air` | Air |
| 1 | 0-63 | 1 | `stone` | Stone |
| 2 | 0-63 | 2 | `cobble` | Cobblestone |
| 3 | 0-63 | 3 | `dirt` | Dirt |
| 4 | 0-63 | 4 | `grass` | Grass Block |
| 5 | 0-63 | 5 | `sand` | Sand |
| 6 | 0, 4-63 | 6 | `planks` | Oak Planks |
| 6 | 1 | 317 | `maple_planks` | Maple Planks |
| 6 | 2 | 318 | `redwood_planks` | Redwood Planks |
| 6 | 3 | 319 | `mangrove_planks` | Mangrove Planks |
| 7 | 0, 4-63 | 7 | `log` | Oak Log |
| 7 | 1 | 300 | `purple_maple_log` | Maple Log |
| 7 | 2 | 89 | `redwood_log` | Redwood Log |
| 7 | 3 | 91 | `mangrove_log` | Mangrove Log |
| 8 | 0-63 | 8 | `glass` | Glass |
| 9 | 0-63 | 9 | `bedrock` | Bedrock |
| 10 | 0-7 | 10 | `torch` | Torch |
| 10 | 8-15 | 256 | `red_torch` | Red Torch |
| 10 | 16-23 | 257 | `green_torch` | Green Torch |
| 10 | 24-31 | 258 | `blue_torch` | Blue Torch |
| 10 | 32-39 | 259 | `purple_torch` | Purple Torch |
| 10 | 40-47 | 294 | `pink_torch` | Pink Torch |
| 10 | 48-55 | 295 | `orange_torch` | Orange Torch |
| 10 | 56-63 | 296 | `cyan_torch` | Cyan Torch |
| 11 | 0-63 | 256 | `red_torch` | Red Torch |
| 12 | 0-63 | 257 | `green_torch` | Green Torch |
| 13 | 0-63 | 258 | `blue_torch` | Blue Torch |
| 14 | 0-63 | 259 | `purple_torch` | Purple Torch |
| 15 | 0-63 | 15 | `box` | Storage Pouch |
| 16 | 0-63 | 16 | `clay_pot` | Clay Pot |
| 17 | 0-63 | 17 | `crate` | Crate |
| 18 | 0-3 | 18 | `white_pouch` | White Pouch |
| 18 | 4-7 | 260 | `light_gray_pouch` | Light Gray Pouch |
| 18 | 8-11 | 261 | `gray_pouch` | Gray Pouch |
| 18 | 12-15 | 262 | `black_pouch` | Black Pouch |
| 18 | 16-19 | 263 | `brown_pouch` | Brown Pouch |
| 18 | 20-23 | 264 | `red_pouch` | Red Pouch |
| 18 | 24-27 | 265 | `orange_pouch` | Orange Pouch |
| 18 | 28-31 | 266 | `yellow_pouch` | Yellow Pouch |
| 18 | 32-35 | 267 | `lime_pouch` | Lime Pouch |
| 18 | 36-39 | 268 | `green_pouch` | Green Pouch |
| 18 | 40-43 | 269 | `cyan_pouch` | Cyan Pouch |
| 18 | 44-47 | 270 | `light_blue_pouch` | Light Blue Pouch |
| 18 | 48-51 | 271 | `blue_pouch` | Blue Pouch |
| 18 | 52-55 | 272 | `purple_pouch` | Purple Pouch |
| 18 | 56-59 | 273 | `magenta_pouch` | Magenta Pouch |
| 18 | 60-63 | 274 | `pink_pouch` | Pink Pouch |
| 19 | 0-63 | 260 | `light_gray_pouch` | Light Gray Pouch |
| 20 | 0-63 | 261 | `gray_pouch` | Gray Pouch |
| 21 | 0-63 | 262 | `black_pouch` | Black Pouch |
| 22 | 0-63 | 263 | `brown_pouch` | Brown Pouch |
| 23 | 0-63 | 264 | `red_pouch` | Red Pouch |
| 24 | 0-63 | 265 | `orange_pouch` | Orange Pouch |
| 25 | 0-63 | 266 | `yellow_pouch` | Yellow Pouch |
| 26 | 0-63 | 267 | `lime_pouch` | Lime Pouch |
| 27 | 0-63 | 268 | `green_pouch` | Green Pouch |
| 28 | 0-63 | 269 | `cyan_pouch` | Cyan Pouch |
| 29 | 0-63 | 270 | `light_blue_pouch` | Light Blue Pouch |
| 30 | 0-63 | 271 | `blue_pouch` | Blue Pouch |
| 31 | 0-63 | 272 | `purple_pouch` | Purple Pouch |
| 32 | 0-63 | 273 | `magenta_pouch` | Magenta Pouch |
| 33 | 0-63 | 274 | `pink_pouch` | Pink Pouch |
| 34 | 0-63 | 34 | `placed_backpack` | Backpack |
| 35 | 0-63 | 35 | `chest` | Chest |
| 36 | 0-63 | 36 | `campfire` | Campfire |
| 37 | 0-63 | 37 | `genie_chest` | Genie's Chest |
| 38 | 0-63 | 38 | `farmland` | Farmland |
| 39 | 0-63 | 39 | `wheat_crop` | Wheat Crop |
| 40 | 0-63 | 40 | `mushroom` | Mushroom |
| 41 | 0-63 | 41 | `workbench` | Workbench |
| 42 | 0-31, 48-49, 53, 63 | 42 | `anvil` | Anvil |
| 42 | 32-47, 50-52, 54-62 | special `0x141e82f70` | `cauldron` | Cauldron |
| 43 | 0-63 | 43 | `placed_lantern` | Lantern |
| 44 | 0-63 | 44 | `mob_ice` | Block of Ice |
| 45 | 0-63 | 45 | `rail` | Rail |
| 46 | 0-3, 32-39 | 46 | `minecart_model` | Minecart |
| 46 | 4-7 | 323 | `spikes` | Spikes |
| 46 | 8-11, 40-63 | 324 | `iron_bars` | Iron Bars |
| 46 | 12-19 | 325 | `chain` | Chain |
| 46 | 20-23 | 326 | `ladder` | Rope |
| 46 | 24-27 | 327 | `skull_post` | Skull on a Stake |
| 46 | 28-31 | 328 | `tnt_barrel` | Explosive Barrel |
| 47 | 0-63 | 47 | `bone_cage` | Bone Cage |
| 48 | 0-6, 8-63 | 48 | `mossy_cobble` | Mossy Cobblestone |
| 48 | 7 | 301 | `moss_block` | Moss Block |
| 49 | 0-63 | 49 | `canvas` | Canvas |
| 50 | 0-63 | 50 | `door` | Wooden Door |
| 51 | 0-63 | 51 | `portal_stand` | Portal Stand |
| 52 | 0-63 | 52 | `portal_stand_lit` | Portal Stand |
| 53 | 0-63 | 53 | `water` | Water |
| 54 | 0-63 | 54 | `lava` | Lava |
| 55 | 0-63 | 55 | `hardened_clay` | Hardened Clay |
| 56 | 0-63 | 56 | `clay` | Clay |
| 57 | 0-63 | 57 | `sandstone` | Sandstone |
| 58 | 0-6, 8-63 | 58 | `gravel` | Gravel |
| 58 | 7 | 298 | `ash_block` | Ash Block |
| 59 | 0-63 | 59 | `magma_stone` | Magma Stone |
| 60 | 0-63 | 60 | `blue_mushroom` | Blue Mushroom |
| 61 | 0-63 | 61 | `mud` | Mud |
| 62 | 0-63 | 62 | `giant_mushroom` | Giant Mushroom |
| 63 | 0-31 | 63 | `iron_ore` | Iron Ore |
| 63 | 32-63 | 275 | *empty* | *empty* |
| 64 | 0-31 | 64 | `gold_ore` | Gold Ore |
| 64 | 32-63 | 276 | *empty* | *empty* |
| 65 | 0-31 | 65 | `copper_ore` | Copper Ore |
| 65 | 32-63 | 277 | *empty* | *empty* |
| 66 | 0-63 | 66 | `mycelium` | Mycelium |
| 67 | 0-63 | 67 | `cave_foliage` | Cave Foliage |
| 68 | 0-63 | 68 | `vine` | Cave Vine |
| 69 | 0-63 | 69 | `mycelium_vine` | Mycelium Vine |
| 70 | 0-23 | 70 | `coal_ore` | Coal Ore |
| 70 | 24-27 | special `0x141e82ef0` | `flint_nodule` | Loose Flint |
| 70 | 28-31 | special `0x141e82f30` | `ground_stick` | Fallen Sticks |
| 70 | 32-63 | 278 | *empty* | *empty* |
| 71 | 0-63 | 71 | `purple_lichen` | Purple Lichen |
| 72 | 0-63 | 72 | `purple_mushroom` | Purple Mushroom |
| 73 | 0-63 | 73 | `giant_purple_mushroom` | Giant Purple Mushroom |
| 74 | 0-63 | 74 | `purple_vine` | Purple Vine |
| 75 | 0-63 | 75 | `purple_foliage` | Purple Foliage |
| 76 | 0-23, 32-55 | 76 | `magma_crystal` | Magma Crystal |
| 76 | 24-27, 56-59 | 302 | `heart_crystal` | Heart Crystal |
| 76 | 28-31, 60-63 | 303 | `mana_crystal` | Mana Crystal |
| 77 | 0-63 | 77 | `lichen_grass` | Lichen Grass |
| 78 | 0-6, 8-38, 40-46, 48-63 | 78 | `tree_log` | Log |
| 78 | 7, 39, 47 | 300 | `purple_maple_log` | Maple Log |
| 79 | 0-63 | 79 | `leaves` | Oak Leaves |
| 80 | 0-1, 8-9, 16-17, 24-25, 32-33, 40-41, 48-49, 56-57 | 80 | `sapling` | Oak Sapling |
| 80 | 2-3, 10-11, 18-19, 26-27, 34-35, 42-43, 50-51, 58-59 | 320 | `pine_sapling` | Pine Sapling |
| 80 | 4-5, 12-13, 20-21, 28-29, 36-37, 44-45, 52-53, 60-61 | 321 | `redwood_sapling` | Redwood Sapling |
| 80 | 6-7, 14-15, 22-23, 30-31, 38-39, 46-47, 54-55, 62-63 | 322 | `mangrove_sapling` | Mangrove Sapling |
| 81 | 0-63 | 81 | `short_grass` | Short Grass |
| 82 | 0-63 | 82 | `maple_leaves` | Purple Maple Leaves |
| 83 | 0-63 | 83 | `maple_sapling` | Maple Sapling |
| 84 | 0-63 | 84 | `magma_crystal_block` | Magma Crystal Block |
| 85 | 0-15, 23-31 | 85 | `snow_layer` | Snow |
| 85 | 16-22 | special `0x141e82fb0` | `snow_block` | Snow Block |
| 85 | 32-63 | 299 | `ash_pile` | Ash Pile |
| 86 | 0-63 | 86 | `snowy_grass` | Snowy Grass Block |
| 87 | 0-63 | 87 | `pine_leaves` | Pine Needles |
| 88 | 0-63 | 88 | `frost_grass` | Frosty Grass |
| 89 | 0-63 | 89 | `redwood_log` | Redwood Log |
| 90 | 0-63 | 90 | `redwood_leaves` | Redwood Leaves |
| 91 | 0-63 | 91 | `mangrove_log` | Mangrove Log |
| 92 | 0-63 | 92 | `hanging_vine` | Hanging Vine |
| 93 | 0-63 | 93 | `lily_pad` | Lily Pad |
| 94 | 0-63 | 94 | `lily_flower` | Flowering Lily Pad |
| 95 | 0-63 | 95 | `giant_lily_pad` | Giant Lily Pad |
| 96 | 0-63 | 96 | `wool` | Wool |
| 97 | 0-63 | 97 | `cactus` | Cactus |
| 98 | 0-5, 7-63 | 98 | `fallen_log` | Fallen Log |
| 98 | 6 | 297 | `burnt_log` | Burnt Log |
| 99 | 0-63 | 99 | `roots` | Roots |
| 100 | 0-63 | 100 | `ice` | Ice |
| 101 | 0-63 | 101 | `mushroom_cap` | Mushroom Cap |
| 102 | 0-63 | 102 | `snow_block` | Snow Block |
| 103 | 0-63 | 103 | *empty* | Oak Planks |
| 104 | 0-63 | 104 | `mushroom_stem` | Mushroom Stem |
| 105 | 0-63 | 105 | `stone_bricks` | Stone Bricks |
| 106 | 0-63 | 106 | `sandstone_bricks` | Sandstone Bricks |
| 107 | 0-63 | 107 | `polished_stone` | Polished Stone |
| 108 | 0-63 | 108 | `clay_bricks` | Clay Bricks |
| 109 | 0-63 | 109 | `campfire_out` | Campfire |
| 110 | 0-63 | 110 | `chest_back` | Chest |
| 111 | 0-63 | 111 | `wool_red` | Red Wool |
| 112 | 0-63 | 112 | `wool_blue` | Blue Wool |
| 113 | 0-63 | 113 | `wool_yellow` | Yellow Wool |
| 114 | 0-63 | 114 | `wool_green` | Green Wool |
| 115 | 0-63 | 115 | `wool_light_blue` | Light Blue Wool |
| 116 | 0-63 | 116 | `wool_purple` | Purple Wool |
| 117 | 0-63 | 117 | `wool_orange` | Orange Wool |
| 118 | 0-63 | 118 | `bed` | Bed |
| 119 | 0-63 | 119 | `chalkstone` | Chalkstone |
| 120 | 0-63 | 120 | `cinderstone` | Cinderstone |
| 121-124 | 0-63 | 121-124 | *empty* | *empty* |
| 125 | 0-63 | 125 | `cloudbloom` | Cloudbloom |
| 126 | 0-63 | 126 | `honeyreed` | Honeyreed |
| 127 | 0-63 | 127 | `glowsprout` | Glowsprout |
| 128 | 0-63 | 128 | `cinderfern` | Cinderfern |
| 129-143 | 0-31 | 129-143 | *empty* | *empty* |
| 129-143 | 32-63 | 279-293 | *empty* | *empty* |
| 144 | 0-63 | 144 | *empty* | *empty* |
| 145-163 | 0-63 | 275-293 | *empty* | *empty* |
| 164 | 0-63 | 164 | *empty* | *empty* |
| 165 | 0-63 | 165 | `glow_vine` | Glow Vine |
| 166 | 0-63 | 166 | `green_mushroom` | Green Mushroom |
| 167 | 0-63 | 167 | `giant_green_mushroom` | Giant Green Mushroom |
| 168 | 0-63 | 168 | `mycelium_leaves` | Mycelium Leaves |
| 169 | 0-63 | 169 | `cold_stone` | Cold Stone |
| 170 | 0-63 | 170 | `ice_stone` | Ice Stone |
| 171-172 | 0-63 | 171-172 | *empty* | *empty* |
| 173 | 0-63 | 173 | `pale_log` | Pale Log |
| 174 | 0-63 | 174 | `black_ice` | Black Ice |
| 175 | 0-63 | 175 | `icy_lava` | Icy Lava |
| 176 | 0-63 | 176 | `black_snow` | Black Snow |
| 177 | 0-63 | 177 | `crimson_stem` | Crimson Stem |
| 178 | 0-63 | 178 | `crimson_cap` | Crimson Leaves |
| 179 | 0-63 | 179 | `crimson_moss` | Crimson Moss |
| 180 | 0-63 | 180 | `sulfur` | Sulfur Block |
| 181 | 0-63 | 181 | `basalt` | Basalt |
| 182 | 0-63 | 182 | `keep_bricks` | Keep Bricks |
| 183 | 0-63 | 183 | `ember_bricks` | Ember Bricks |
| 184 | 0-63 | 184 | `rime_crystal_block` | Crystal Block |
| 185 | 0-63 | 185 | `bone_block` | Bone Block |
| 186 | 0-63 | 186 | `soot` | Soot |
| 187 | 0-63 | 187 | `red_cactus` | Red Cactus |
| 188 | 0-63 | 188 | `coral` | Coral |
| 189 | 0-63 | 189 | `coral_green` | Green Coral |
| 190 | 0-63 | 190 | `coral_blue` | Blue Coral |
| 191 | 0-63 | 191 | `coral_red` | Red Coral |
| 192 | 0-63 | 192 | `coral_yellow` | Yellow Coral |
| 193 | 0-63 | 193 | `coral_orange` | Orange Coral |
| 194 | 0-63 | 194 | `kelp` | Kelp |
| 195 | 0-63 | 195 | `seagrass` | Seagrass |
| 196 | 0-63 | 196 | `urchin` | Urchin |
| 197 | 0-63 | 197 | `coral_fan` | Coral Fan |
| 198 | 0-63 | 198 | `anemone` | Anemone |
| 199 | 0-63 | 199 | `blue_stone` | Blue Stone Bricks |
| 200 | 0-63 | 200 | `white_stone` | White Stone Bricks |
| 201 | 0-63 | 201 | `glass_red` | Red Stained Glass |
| 202 | 0-63 | 202 | `glass_blue` | Blue Stained Glass |
| 203 | 0-63 | 203 | `glass_yellow` | Yellow Stained Glass |
| 204 | 0-63 | 204 | `glass_green` | Green Stained Glass |
| 205 | 0-63 | 205 | `glass_purple` | Purple Stained Glass |
| 206 | 0-63 | 206 | `obsidian` | Obsidian |
| 207 | 0-63 | 207 | `wild_bloom` | Bloom |
| 208 | 0-63 | 208 | `wild_reed` | Reed |
| 209 | 0-63 | 209 | `wild_bell` | Bells |
| 210 | 0-63 | 210 | `wild_puff` | Puff |
| 211 | 0-63 | 211 | `flower_pink` | Pink Flower |
| 212 | 0-31, 45-47, 61-63 | 212 | `flower_red` | Red Flower |
| 212 | 32, 48 | 304 | `poppy` | Poppy |
| 212 | 33, 49 | 305 | `emberspire` | Emberspire |
| 212 | 34, 50 | 306 | `mintfrost` | Mintfrost |
| 212 | 35, 51 | 307 | `velvet_spur` | Velvet Spur |
| 212 | 36, 52 | 308 | `flower` | Flower |
| 212 | 37, 53 | 309 | `oasis_crown` | Oasis Crown |
| 212 | 38, 54 | 310 | `meadow_freckles` | Meadow Freckles |
| 212 | 39, 55 | 311 | `duskcap` | Duskcap |
| 212 | 40, 56 | 312 | `ambercap` | Ambercap |
| 212 | 41, 57 | 313 | `peachplume` | Peachplume |
| 212 | 42, 58 | 314 | `butter_ruffle` | Butter Ruffle |
| 212 | 43, 59 | 315 | `nightbriar` | Nightbriar |
| 212 | 44, 60 | 316 | `sunflower` | Sunflower |
| 213 | 0-63 | 213 | `candy_red` | Red Hard Candy |
| 214 | 0-63 | 214 | `candy_blue` | Blue Hard Candy |
| 215 | 0-63 | 215 | `candy_cane` | Candy Cane Block |
| 216 | 0-63 | 216 | `chocolate_block` | Chocolate Block |
| 217 | 0-63 | 217 | `gumdrop` | Gumdrop |
| 218 | 0-63 | 218 | `gumdrop_bush` | Gumdrop Bush |
| 219 | 0-63 | 219 | `candy_stick` | Candy Stick |
| 220 | 0-63 | 220 | `lollipop` | Lollipop Swirl |
| 221 | 0-63 | 221 | `sugar_block` | Sugar Block |
| 222 | 0-63 | 222 | `sponge_vanilla` | Vanilla Sponge |
| 223 | 0-63 | 223 | `sponge_chocolate` | Chocolate Sponge |
| 224 | 0-63 | 224 | `frosting_white` | Cream Frosting |
| 225 | 0-63 | 225 | `frosting_pink` | Strawberry Frosting |
| 226 | 0-63 | 226 | `frosting_chocolate` | Chocolate Frosting |
| 227 | 0-63 | 227 | `frosting_lemon` | Lemon Frosting |
| 228 | 0-63 | 228 | `frosting_mint` | Mint Frosting |
| 229 | 0-63 | 229 | `present` | Present |
| 230 | 0-63 | 230 | *empty* | *empty* |
| 231 | 0-63 | 231 | `string_lights` | String Lights |
| 232 | 0-63 | 232 | `gingerbread` | Gingerbread |
| 233 | 0-63 | 233 | `wreath` | Wreath |
| 234 | 0-63 | 234 | `pumpkin` | Pumpkin |
| 235 | 0-63 | 235 | `jack_o_lantern` | Jack o'Lantern |
| 236 | 0-63 | 236 | `cobweb` | Cobweb |
| 237 | 0-63 | 237 | `gravestone` | Gravestone |
| 238 | 0-63 | 238 | `dead_log` | Dead Log |
| 239 | 0-63 | 239 | `spooky_glow` | Spooky Glow |
| 240 | 0-63 | 240 | *empty* | *empty* |
| 241 | 0-63 | 241 | `felt_red` | Red Felt |
| 242 | 0-63 | 242 | `felt_green` | Green Felt |
| 243 | 0-63 | 243 | `gold_trim` | Gold Trim |
| 244 | 0-63 | 244 | `chip_stack` | Chip Stack |
| 245 | 0-63 | 245 | `slot_machine` | Slot Machine |
| 246 | 0-63 | 246 | `neon` | Yellow Neon Light |
| 247 | 0-63 | 247 | `checker_floor` | Checker Floor |
| 248 | 0-63 | 248 | `jelly_red` | Red Jelly |
| 249 | 0-63 | 249 | `jelly_green` | Bouncy Jelly |
| 250 | 0-63 | 250 | `jelly_blue` | Blue Jelly |
| 251 | 0-63 | 251 | `cloud` | Cloud |
| 252 | 0-63 | 252 | `rain_cloud` | Rain Cloud |
| 253 | 0-63 | 253 | `silver_lining` | Silver Lining |
| 254 | 0-63 | 254 | `fire_block` | Fire |
| 255 | 0-63 | 255 | `silver_chest` | Silver Chest |
| 256 | 0-63 | 256 | `red_torch` | Red Torch |
| 257 | 0-63 | 257 | `green_torch` | Green Torch |
| 258 | 0-63 | 258 | `blue_torch` | Blue Torch |
| 259 | 0-63 | 259 | `purple_torch` | Purple Torch |
| 260 | 0-63 | 260 | `light_gray_pouch` | Light Gray Pouch |
| 261 | 0-63 | 261 | `gray_pouch` | Gray Pouch |
| 262 | 0-63 | 262 | `black_pouch` | Black Pouch |
| 263 | 0-63 | 263 | `brown_pouch` | Brown Pouch |
| 264 | 0-63 | 264 | `red_pouch` | Red Pouch |
| 265 | 0-63 | 265 | `orange_pouch` | Orange Pouch |
| 266 | 0-63 | 266 | `yellow_pouch` | Yellow Pouch |
| 267 | 0-63 | 267 | `lime_pouch` | Lime Pouch |
| 268 | 0-63 | 268 | `green_pouch` | Green Pouch |
| 269 | 0-63 | 269 | `cyan_pouch` | Cyan Pouch |
| 270 | 0-63 | 270 | `light_blue_pouch` | Light Blue Pouch |
| 271 | 0-63 | 271 | `blue_pouch` | Blue Pouch |
| 272 | 0-63 | 272 | `purple_pouch` | Purple Pouch |
| 273 | 0-63 | 273 | `magenta_pouch` | Magenta Pouch |
| 274 | 0-63 | 274 | `pink_pouch` | Pink Pouch |
| 275-293 | 0-63 | 275-293 | *empty* | *empty* |
| 294 | 0-63 | 294 | `pink_torch` | Pink Torch |
| 295 | 0-63 | 295 | `orange_torch` | Orange Torch |
| 296 | 0-63 | 296 | `cyan_torch` | Cyan Torch |
| 297 | 0-63 | 297 | `burnt_log` | Burnt Log |
| 298 | 0-63 | 298 | `ash_block` | Ash Block |
| 299 | 0-63 | 299 | `ash_pile` | Ash Pile |
| 300 | 0-63 | 300 | `purple_maple_log` | Maple Log |
| 301 | 0-63 | 301 | `moss_block` | Moss Block |
| 302 | 0-63 | 302 | `heart_crystal` | Heart Crystal |
| 303 | 0-63 | 303 | `mana_crystal` | Mana Crystal |
| 304 | 0-63 | 304 | `poppy` | Poppy |
| 305 | 0-63 | 305 | `emberspire` | Emberspire |
| 306 | 0-63 | 306 | `mintfrost` | Mintfrost |
| 307 | 0-63 | 307 | `velvet_spur` | Velvet Spur |
| 308 | 0-63 | 308 | `flower` | Flower |
| 309 | 0-63 | 309 | `oasis_crown` | Oasis Crown |
| 310 | 0-63 | 310 | `meadow_freckles` | Meadow Freckles |
| 311 | 0-63 | 311 | `duskcap` | Duskcap |
| 312 | 0-63 | 312 | `ambercap` | Ambercap |
| 313 | 0-63 | 313 | `peachplume` | Peachplume |
| 314 | 0-63 | 314 | `butter_ruffle` | Butter Ruffle |
| 315 | 0-63 | 315 | `nightbriar` | Nightbriar |
| 316 | 0-63 | 316 | `sunflower` | Sunflower |
| 317 | 0-63 | 317 | `maple_planks` | Maple Planks |
| 318 | 0-63 | 318 | `redwood_planks` | Redwood Planks |
| 319 | 0-63 | 319 | `mangrove_planks` | Mangrove Planks |
| 320 | 0-63 | 320 | `pine_sapling` | Pine Sapling |
| 321 | 0-63 | 321 | `redwood_sapling` | Redwood Sapling |
| 322 | 0-63 | 322 | `mangrove_sapling` | Mangrove Sapling |
| 323 | 0-63 | 323 | `spikes` | Spikes |
| 324 | 0-63 | 324 | `iron_bars` | Iron Bars |
| 325 | 0-63 | 325 | `chain` | Chain |
| 326 | 0-63 | 326 | `ladder` | Rope |
| 327 | 0-63 | 327 | `skull_post` | Skull on a Stake |
| 328 | 0-63 | 328 | `tnt_barrel` | Explosive Barrel |
| 329-1023 | 0-63 | *fallback* | *unresolved* | *unresolved* |
<!-- END ALL-DATA TABLE -->

## Reproduce

Install Python packages `capstone` and `unicorn`, then on Windows:

```powershell
python -m _re.block_constructor_probe --exe "$env:APPDATA\Pebble\updates\2026121207\Pebble\Pebble.exe" --zero-data markdown
python -m _re.block_constructor_probe --exe "$env:APPDATA\Pebble\updates\2026121207\Pebble\Pebble.exe" --additional markdown
python -m _re.block_constructor_probe --exe "$env:APPDATA\Pebble\updates\2026121207\Pebble\Pebble.exe" --all-data markdown
python -m unittest _re.test_block_constructor_probe -v
```

The tool refuses other executable hashes; it is pinned to the 1207 binary and
does not run against 1602. Set `PEBBLE_1207_EXE` to another
copy of the same binary for the tests. The tests include hash rejection,
constructor and remapping checks, selected direct instruction/string checks,
volatile-register sensitivity for modeled calls (excluding RAX), and a
comparison with the tables above. They do not validate an actual game
session, all helper stubs, block placement, or live initialization across the
ID space.

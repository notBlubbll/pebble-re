# Items: 1602 -> 2001 re-derivation

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Target: build **2001** `Pebble.exe` (PE32+ x86-64, 54,460,928 bytes, SHA-256
`25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`, PE timestamp
2026-12-20 21:16:46 UTC), image base `0x140000000` (preferred base; every VA below is a
preferred-base VA). Baseline: build **1602** `Pebble.exe` (45,645,824 bytes, SHA-256
`ddda72d4...6f23bd`), the baseline of `docs/src/items/ITEMS.md`.

All VAs are `0x140000000`-based. The `.rdata` section is at VA `0x14267C000`
(raw `0x267A000`, size `0xAC3A00`) in 2001, so `VA = file_offset + 0x142002000` inside it.

## 0. Method

1. Parsed both PEs with `pefile` (Python 3.14, capstone/pefile present).
2. Located the item record array by its own invariant: `0x60`-byte records whose
   `+0x48` qword has `low16 == 0x100 + index` for a long consecutive run. Only one
   run qualifies in each binary.
   - 1602: file offset -> VA `0x14257CF40`, **494** records -> reproduces exactly the
     start VA and count documented in `ITEMS.md` §2.5.7 (`0x14257cf40`, ids 256-749).
     This validates the scanner against the published baseline.
   - 2001: VA `0x142DFEB00`, **500** records.
3. Per record read pointer/length pairs at `+0x08/+0x10` (token), `+0x18/+0x20`
   (equipment-slot string), `+0x28/+0x30` (kind/aux), `+0x38/+0x40`
   (source/category), `+0x48` (packed word, low 16 bits = item id).
4. Diffed every field of id `N` between builds (same id = same array index, verified by
   the low-word identity).

Display names are **not** a record field. They come from the concatenated name table
(`stickStickcoalCoal...`), scanned with a longest-token match. Boundaries in that
table are ambiguous by construction; the display column below is best-effort and
marked `?` when not recoverable. Token / slot / kind / source / id are exact.

## 1. Moved anchors (1602 -> 2001)

| what | 1602 | 2001 | evidence |
|---|---|---|---|
| item record table start (id 256) | `0x14257CF40` | **`0x142DFEB00`** | 0x60-stride, low16 = id; delta `+0x881BC0` |
| record count / id range | 494, 256-749 | **500, 256-755 (0x100-0x2F3)** | run length; next record at `0x142E0A680` has packed `0x14133AB60` (low16 `0xAB60`), not an item |
| item registry initializer | `0x140BDE4A0`-`0x140BEC6A6` (size `0xE206`) | **`0x141A3BAE0`-`0x141A4A329`** (size `0xE849`) | `.pdata` function; source map name `src_blocks_rs_1638_56` (locations in `src/items.rs`) |
| `item ids out of order` assertion | `0x14256BF9E` | **`0x142E806D6`** | literal; its only RIP-relative LEA xref is `0x141A49D66`, inside the function above |
| name table (`stickStick...`) | `0x1425689C8` | **`0x142E7E330`** | literal occurs once |
| first record token/descriptor pool | `0x1425689C8` | **`0x142DF59DE`** | `ptr08` of record 256 |

The 2001 record array is `0x142DFEB00 + (id - 256) * 0x60`; id 755 is at
`0x142E0A620`, the array ends at `0x142E0A680`.

## 2. Id space

- **2001 item id space is 256-755** (`0x100`-`0x2F3`), 500 records, contiguous.
- **No existing id moved**: every id 256-749 keeps its index, token (except the
  renames below) and record position relative to the array. The 6 additions are at the
  top end (750-755).
- No separate record run below 256 was found in `.rdata` (same limit as 1602: ids below
  256 are **unknown**, not proven absent).

## 3. 1602 -> 2001 diff

Counts: **added 6, removed 0, changed 39** records (field-level).

### 3.1 Added (ids 750-755)

Record VAs `0x142E0A440`..`0x142E0A620`. Verbatim descriptor pool at VA `0x142DF8AC0`:

```
beanstalkitem.BEAN_LEAFbean_leafitem.CLOUD_JELLYcloud_jellyitem.MAGIC_BEANmagic_beanitem.PUMPKIN_SEEDSpumpkin_seedsitem.KNIGHT_SHIELDstone_knight_shield
```

| id | token | kind | source | slot | packed word | name (best effort) |
|---|---|---|---|---|---|---|
| 750 (0x2ee) | `beanstalk` | Block | world | - | `0x1010000004002ee` | Beanstalk |
| 751 (0x2ef) | `bean_leaf` | Block | world | - | `0x1010000004002ef` | ? |
| 752 (0x2f0) | `cloud_jelly` | Food | loot | - | `0x1010000000102f0` | Cloud Jelly |
| 753 (0x2f1) | `magic_bean` | Block | mine | - | `0x1010000004002f1` | Magic Bean |
| 754 (0x2f2) | `pumpkin_seeds` | Seeds | craft,mine | - | `0x1010000004002f2` | ? |
| 755 (0x2f3) | `stone_knight_shield` | Shield | world | WearShield | `0x1010000000102f3` | ? |

### 3.2 Changed records (same id, different record content)

Retired tokens (token replaced by `retired_<id>`, source -> `legacy`, packed high bits
cleared). Verbatim pool text quoted:

- **557 (0x22d)**: `magic_dust` -> `retired_557`. At VA `0x142DF74FC`:
  `retired_557item.RED_SHELL...` (1602 token was `magic_dust`).
- **656 (0x290)**: `steel` -> `retired_656`. At `0x142DF7FC8`:
  `retired_656item.RETIRED_657retired_657...`
- **657 (0x291)**: `steel_block` -> `retired_657`, kind `Block` -> `None`.
- **659 (0x293)**: `wire` -> `retired_659`, kind `Block` -> `None`.
- **670 (0x29e)**: `magnetic_battery` -> `retired_670`, kind `Block` -> `None`.
- **676 (0x2a4)**: `creative_magnetic_battery` -> `retired_676`, kind `Block` -> `None`.

Renames / re-kinds:

- **625 (0x271)**: `magma_dust` -> `magic_dust`; source `craft` -> `craft,loot`.
  At `0x142DF7C60`: `item.MAGIC_DUSTmagic_dustitem.MAPLE_PLANKS...`.
  Net effect: the by-name id for `magic_dust` moved from **557 to 625**.
- **297 (0x129) `cape`**: slot string `Back,Accessory` -> `Back`.
- **640 (0x280) `snowman_scarf`**: slot `Armor(1)` -> `Armor(0)`.
- **489 `fire_jelly`** source `world` -> `loot`; **512-515** (torches) `world` -> `mine`;
  **550-552** (torches) `world` -> `mine`; **610 `water_jelly`**, **613 `string`**,
  **647 `soul`**, **648 `dark_soul`** `world` -> `loot`; **617 `cauldron`**
  `craft` -> `craft,mine`.
- **516-530 (colour pouches)**: packed high bit gained `0x100000000`
  (`0x100120001` -> `0x10100120001`), i.e. one extra flag bit; token/kind/source unchanged.
- **662 `steel_field`**, **664 `steel_machine`**: packed lost the `0x100000000` bit;
  source `legacy` -> `craft`.

### 3.3 Not found

- No removed item.
- No id renumbering anywhere in 256-749.
- No token change in 256-749 other than 557 and 625.

## 4. Ids our servers / mods rely on

Because the array is index-stable and nothing was renumbered, **every id 256-749 still
addresses the same item**. Specific checks:

| id | 1602 | 2001 | moved? |
|---|---|---|---|
| 609 | `wooden_sign` | `wooden_sign` (kind `Prop`, src `craft`, rec VA `0x142E06F60`) | no |
| 321 | `book` | `book` (rec VA `0x142E00360`) | no |
| 322 | `written_book` | `written_book` (rec VA `0x142E003C0`) | no |
| 500 | `magic_mirror` | `magic_mirror` | no |

- **By-name references**: `magic_dust` now resolves to 625 (was 557); `steel`,
  `steel_block`, `wire`, `magnetic_battery`, `creative_magnetic_battery` no longer
  exist as item tokens (656/657/659/670/676 are `retired_*`). Any server/mod that looks
  items up by those names must be updated or pinned to the numeric ids.
- **`_re/proxy.py`**: `DROP_MAX_ITEM = 65535`, so id 755 is inside the accepted range;
  `LIVE_CREATIVE_IDS` is a block/material id set (`1..45, ...`), unaffected by the item
  array. `ITEM_MAX_STACK` / `DROP_NAMES` are name->value tables outside the item array;
  they were not re-derived here.
- **summon-1602 / `.setslot` / chest-loot research**: these use the local handler and
  slot/field names, not the item array. No item id they reference was renumbered. I did
  not find a numeric item-id table in `mods/` (grep for `set_?slot`, `wooden_sign`,
  `written_book`); the authoritative statement is the index-stability above.
- **Hotbar items in the user's saves**: not inspected (saves root of the running game
  was off-limits). Since ids 256-749 are index-stable, any saved stack id <= 749 keeps
  its meaning; only ids >= 750 are new.

## 5. Assets (1602 -> 2001 tree diff)

2774 -> 3261 files (+491, -4). The 4 removals are music files relocated
(`music/day|dimension|dungeon|village` -> new folders). Item-relevant additions:

- `textures/items/`: `magic_bean.png`, `potion_fire_resistance.png`, `potion_poison.png`,
  `potion_resistance.png`, `potion_slow_fall.png`, `potion_water_breathing.png`,
  `snowball.png`.
- New `textures/icons/` tree (321 files), including `beanstalk.png`,
  `stone_knight_shield.png`, `golem_shield.png`, `heros_shield.png`, `wooden_sign.png`,
  `fishing_crate`/`uncommon`/`rare`/`epic`/`legendary_fishing_crate.png`,
  `conveyor_belt.png`, `gold_rail.png`, `boost_rail.png`, `gold_plate.png`,
  `iron_plate.png`, `magnetic_generator.png`, `magnetic_battery.png`, `wire.png`,
  `steel_field.png`, `steel_crusher.png`, `steel_assembler.png`, `steel_machine.png`,
  `furnace.png`, `spawner.png`, `trap_plate.png`, `creative_battery.png`,
  `creative_magnetic_battery.png`, `engine.png`, `core.png`, `steel_magnet.png`,
  `cushion*`, `backpack*`, `bed*`, `box*`, `glass*`, `wool*`, `clay_bricks*`.
- `models/`: `stone_knight.bbmodel`, `stone_knight_shield.bbmodel`,
  `magma_crystal.png`.
- `block_breaker.json`, `inventory.rgb`, `package-manifest.json`, `field_magnet.png`.

Many new icon files correspond to 2001 items whose record token is empty in the
table (the 531-549 and 392-487 runs) - icons are not proof of numeric ids.

## 6. Complete 2001 item table

Columns: id | token (exact record token, empty = no token string) | display name
(best effort from the concatenated name table; `?` = not recovered) | equipment-slot
string from the record | kind/aux | source/category string | record VA.

| id | token | display name | slot | kind | sources | record VA |
|---|---|---|---|---|---|---|
| 256 (0x100) | `stick` | Stick | - | None | craft,loot | 0x142DFEB00 |
| 257 (0x101) | `coal` | Coal | - | None | smelt,purchase,mine,loot | 0x142DFEB60 |
| 258 (0x102) | `apple` | ? | - | Food | purchase,loot | 0x142DFEBC0 |
| 259 (0x103) | `bread` | Breadpork_raw | - | Food | craft,purchase,loot | 0x142DFEC20 |
| 260 (0x104) | `porkchop` | Raw  | - | Food | purchase,loot | 0x142DFEC80 |
| 261 (0x105) | `cooked_porkchop` | Cooked  | - | Food | smelt,purchase,loot,campfire | 0x142DFECE0 |
| 262 (0x106) | `bone` | Bone | - | None | purchase,loot | 0x142DFED40 |
| 263 (0x107) | `arrow` | Arrow | - | None | craft,purchase,loot | 0x142DFEDA0 |
| 264 (0x108) | `bow` | Bow | - | Bow | craft,purchase,loot | 0x142DFEE00 |
| 265 (0x109) | `backpack` | Backpack | Back | Backpack | purchase,mine | 0x142DFEE60 |
| 266 (0x10a) | `quiver` | Quiverwood_pickaxe | Back | Quiver | purchase | 0x142DFEEC0 |
| 267 (0x10b) | `wooden_pickaxe` | Wooden Pickaxewood_axe | - | Tool | world | 0x142DFEF20 |
| 268 (0x10c) | `wooden_axe` | Wooden Axewood_shovel | - | Tool | world | 0x142DFEF80 |
| 269 (0x10d) | `wooden_shovel` | Wooden Shovelwood_sword | - | Tool | world | 0x142DFEFE0 |
| 270 (0x10e) | `wooden_sword` | Wooden Sword | - | Tool | world | 0x142DFF040 |
| 271 (0x10f) | `stone_pickaxe` | Stone Pickaxe | - | Tool | world | 0x142DFF0A0 |
| 272 (0x110) | `stone_axe` | Stone Axe | - | Tool | world | 0x142DFF100 |
| 273 (0x111) | `stone_shovel` | Stone Shovel | - | Tool | world | 0x142DFF160 |
| 274 (0x112) | `stone_sword` | Stone Sword | - | Tool | world | 0x142DFF1C0 |
| 275 (0x113) | `iron_ingot` | Iron Ingot | - | None | craft,smelt,mine,loot | 0x142DFF220 |
| 276 (0x114) | `leather` | Leather | - | None | loot | 0x142DFF280 |
| 277 (0x115) | `leather_helmet` | Leather Cap | Armor(0) | Armor | purchase | 0x142DFF2E0 |
| 278 (0x116) | `leather_chestplate` | Leather Tunic | Armor(1) | Armor | purchase | 0x142DFF340 |
| 279 (0x117) | `leather_leggings` | Leather Pants | Armor(2) | Armor | legacy | 0x142DFF3A0 |
| 280 (0x118) | `leather_boots` | Leather Boots | Armor(3) | Armor | purchase | 0x142DFF400 |
| 281 (0x119) | `iron_helmet` | Iron Helmet | Armor(0) | Armor | craft | 0x142DFF460 |
| 282 (0x11a) | `iron_chestplate` | Iron Chestplate | Armor(1) | Armor | craft | 0x142DFF4C0 |
| 283 (0x11b) | `iron_leggings` | Iron Leggings | Armor(2) | Armor | craft | 0x142DFF520 |
| 284 (0x11c) | `iron_boots` | Iron Boots | Armor(3) | Armor | craft | 0x142DFF580 |
| 285 (0x11d) | `bone_ring` | Bone  | Accessory | Ring | legacy | 0x142DFF5E0 |
| 286 (0x11e) | `potion_healing` | ? | - | Potion | purchase,loot | 0x142DFF640 |
| 287 (0x11f) | `potion_regeneration` | ? | - | Potion | loot | 0x142DFF6A0 |
| 288 (0x120) | `potion_swiftness` | ? | - | Potion | purchase,loot | 0x142DFF700 |
| 289 (0x121) | `potion_leaping` | ? | - | Potion | loot | 0x142DFF760 |
| 290 (0x122) | `potion_night_vision` | ? | - | Potion | purchase,loot | 0x142DFF7C0 |
| 291 (0x123) | `potion_strength` | ? | - | Potion | loot | 0x142DFF820 |
| 292 (0x124) | `shield` | ? | WearShield | Shield | purchase,loot | 0x142DFF880 |
| 293 (0x125) | `wooden_hoe` | Wooden Hoe | - | Tool | world | 0x142DFF8E0 |
| 294 (0x126) | `stone_hoe` | Stone Hoe | - | Tool | world | 0x142DFF940 |
| 295 (0x127) | `wheat_seeds` | Wheat Seeds | - | Seeds | purchase,loot | 0x142DFF9A0 |
| 296 (0x128) | `wheat` | Wheat | - | None | purchase | 0x142DFFA00 |
| 297 (0x129) | `cape` | ? | Back | Cape | purchase,supporter,web | 0x142DFFA60 |
| 298 (0x12a) | `lantern` | ? | - | Lantern | legacy | 0x142DFFAC0 |
| 299 (0x12b) | `` | ? | - | None | legacy | 0x142DFFB20 |
| 300 (0x12c) | `gold_coin` | Gold Coin | - | None | loot,web | 0x142DFFB80 |
| 301 (0x12d) | `old_coin_a` | ? | - | None | legacy | 0x142DFFBE0 |
| 302 (0x12e) | `old_coin_b` | ? | - | None | legacy | 0x142DFFC40 |
| 303 (0x12f) | `old_coin_c` | ? | - | None | legacy | 0x142DFFCA0 |
| 304 (0x130) | `coin_pouch` | Coin Pouch | - | None | purchase | 0x142DFFD00 |
| 305 (0x131) | `ring_of_magic` | Ring of Magic | Accessory | Ring | legacy | 0x142DFFD60 |
| 306 (0x132) | `ring_of_healing` | Ring of Healing | Accessory | Ring | legacy | 0x142DFFDC0 |
| 307 (0x133) | `speed_boots` | Speed Boots | Accessory | Armor | world | 0x142DFFE20 |
| 308 (0x134) | `book_of_healing` | Book of Healingpotion_mana | - | Spell | legacy | 0x142DFFE80 |
| 309 (0x135) | `mana_potion` | Mana Potion | - | Mana | purchase | 0x142DFFEE0 |
| 310 (0x136) | `wand` | _basic | - | Spell | world | 0x142DFFF40 |
| 311 (0x137) | `fire_wand` | Fire  | - | Spell | legacy | 0x142DFFFA0 |
| 312 (0x138) | `ice_wand` | Ice  | - | Spell | legacy | 0x142E00000 |
| 313 (0x139) | `` | ? | - | None | legacy | 0x142E00060 |
| 314 (0x13a) | `` | ? | - | None | legacy | 0x142E000C0 |
| 315 (0x13b) | `minecart` | ? | - | Minecart | craft,purchase | 0x142E00120 |
| 316 (0x13c) | `flint_and_steel` | Flint and Steel | - | Igniter | craft,purchase | 0x142E00180 |
| 317 (0x13d) | `` | ? | - | None | legacy | 0x142E001E0 |
| 318 (0x13e) | `` | ? | - | None | legacy | 0x142E00240 |
| 319 (0x13f) | `` | ? | - | None | legacy | 0x142E002A0 |
| 320 (0x140) | `magma_crystal` | Magic Crystal | - | Block | purchase,mine | 0x142E00300 |
| 321 (0x141) | `book` | ? | - | None | craft,purchase | 0x142E00360 |
| 322 (0x142) | `written_book` | Written  | - | None | world | 0x142E003C0 |
| 323 (0x143) | `retired_candle` | ? | - | None | legacy | 0x142E00420 |
| 324 (0x144) | `tool_rack` | Tool RackArmor StandStone  | - | Prop | legacy | 0x142E00480 |
| 325 (0x145) | `armor_stand` | ? | - | Prop | craft | 0x142E004E0 |
| 326 (0x146) | `statue` | ? | - | Prop | craft | 0x142E00540 |
| 327 (0x147) | `cushion` | _white | - | Prop | craft,purchase | 0x142E005A0 |
| 328 (0x148) | `blue_cushion` | Blue  | - | Prop | purchase | 0x142E00600 |
| 329 (0x149) | `green_cushion` | Green  | - | Prop | purchase | 0x142E00660 |
| 330 (0x14a) | `cream_cushion` | Cream  | - | Prop | world | 0x142E006C0 |
| 331 (0x14b) | `planter` | Planter | - | Prop | world | 0x142E00720 |
| 332 (0x14c) | `skybell` | Skybell | - | None | world | 0x142E00780 |
| 333 (0x14d) | `watering_can` | Wate | - | None | craft,purchase | 0x142E007E0 |
| 334 (0x14e) | `stone_furnace` | Furnace | - | Prop | craft | 0x142E00840 |
| 335 (0x14f) | `fishing_rod` | Fishing Rod | - | None | craft,purchase | 0x142E008A0 |
| 336 (0x150) | `heart_crystal` | Heart Crystal | - | None | world | 0x142E00900 |
| 337 (0x151) | `soul_crystal` | Soul Crystal | - | None | legacy | 0x142E00960 |
| 338 (0x152) | `` | ? | - | None | purchase | 0x142E009C0 |
| 339 (0x153) | `canvas` | Canvas | - | None | purchase | 0x142E00A20 |
| 340 (0x154) | `canvas_2x1` | Wide  | - | None | purchase | 0x142E00A80 |
| 341 (0x155) | `canvas_1x2` | Tall  | - | None | purchase | 0x142E00AE0 |
| 342 (0x156) | `canvas_2x2` | Large  | - | None | purchase | 0x142E00B40 |
| 343 (0x157) | `canvas_3x3` | Grand  | - | None | purchase | 0x142E00BA0 |
| 344 (0x158) | `canvas_3x2` | Long  | - | None | world | 0x142E00C00 |
| 345 (0x159) | `paper` | Paper | - | None | craft,purchase | 0x142E00C60 |
| 346 (0x15a) | `camera` | Camera | - | None | world | 0x142E00CC0 |
| 347 (0x15b) | `photo` | Photo | - | None | world | 0x142E00D20 |
| 348 (0x15c) | `map` | ? | - | None | world | 0x142E00D80 |
| 349 (0x15d) | `bucket` | Bucket | - | Bucket | craft,purchase | 0x142E00DE0 |
| 350 (0x15e) | `water_bucket` | Bucket of Water | - | Bucket | world | 0x142E00E40 |
| 351 (0x15f) | `lava_bucket` | Bucket of Lava | - | Bucket | world | 0x142E00EA0 |
| 352 (0x160) | `iron_pickaxe` | Iron Pickaxe | - | Tool | craft,purchase,supporter | 0x142E00F00 |
| 353 (0x161) | `iron_axe` | Iron Axe | - | Tool | craft | 0x142E00F60 |
| 354 (0x162) | `iron_shovel` | Iron Shovel | - | Tool | craft | 0x142E00FC0 |
| 355 (0x163) | `iron_sword` | Iron Sword | - | Tool | craft,purchase | 0x142E01020 |
| 356 (0x164) | `iron_hoe` | Iron Hoe | - | Tool | craft | 0x142E01080 |
| 357 (0x165) | `` | ? | - | None | legacy | 0x142E010E0 |
| 358 (0x166) | `` | ? | - | None | legacy | 0x142E01140 |
| 359 (0x167) | `` | ? | - | None | legacy | 0x142E011A0 |
| 360 (0x168) | `` | ? | - | None | legacy | 0x142E01200 |
| 361 (0x169) | `` | ? | - | None | legacy | 0x142E01260 |
| 362 (0x16a) | `` | ? | - | None | legacy | 0x142E012C0 |
| 363 (0x16b) | `` | ? | - | None | legacy | 0x142E01320 |
| 364 (0x16c) | `` | ? | - | None | legacy | 0x142E01380 |
| 365 (0x16d) | `` | ? | - | None | legacy | 0x142E013E0 |
| 366 (0x16e) | `` | ? | - | None | legacy | 0x142E01440 |
| 367 (0x16f) | `` | ? | - | None | legacy | 0x142E014A0 |
| 368 (0x170) | `` | ? | - | None | legacy | 0x142E01500 |
| 369 (0x171) | `` | ? | - | None | legacy | 0x142E01560 |
| 370 (0x172) | `` | ? | - | None | legacy | 0x142E015C0 |
| 371 (0x173) | `` | ? | - | None | legacy | 0x142E01620 |
| 372 (0x174) | `` | ? | - | None | legacy | 0x142E01680 |
| 373 (0x175) | `` | ? | - | None | legacy | 0x142E016E0 |
| 374 (0x176) | `` | ? | - | None | legacy | 0x142E01740 |
| 375 (0x177) | `` | ? | - | None | legacy | 0x142E017A0 |
| 376 (0x178) | `` | ? | - | None | legacy | 0x142E01800 |
| 377 (0x179) | `` | ? | - | None | legacy | 0x142E01860 |
| 378 (0x17a) | `` | ? | - | None | legacy | 0x142E018C0 |
| 379 (0x17b) | `` | ? | - | None | legacy | 0x142E01920 |
| 380 (0x17c) | `` | ? | - | None | legacy | 0x142E01980 |
| 381 (0x17d) | `` | ? | - | None | legacy | 0x142E019E0 |
| 382 (0x17e) | `` | ? | - | None | legacy | 0x142E01A40 |
| 383 (0x17f) | `` | ? | - | None | legacy | 0x142E01AA0 |
| 384 (0x180) | `` | ? | - | None | legacy | 0x142E01B00 |
| 385 (0x181) | `` | ? | - | None | legacy | 0x142E01B60 |
| 386 (0x182) | `` | ? | - | None | legacy | 0x142E01BC0 |
| 387 (0x183) | `sulfur` | ? | - | None | mine | 0x142E01C20 |
| 388 (0x184) | `` | ? | - | None | legacy | 0x142E01C80 |
| 389 (0x185) | `` | ? | - | None | legacy | 0x142E01CE0 |
| 390 (0x186) | `` | ? | - | None | legacy | 0x142E01D40 |
| 391 (0x187) | `` | ? | - | None | legacy | 0x142E01DA0 |
| 392 (0x188) | `` | ? | - | None | legacy | 0x142E01E00 |
| 393 (0x189) | `` | ? | - | None | legacy | 0x142E01E60 |
| 394 (0x18a) | `` | ? | - | None | legacy | 0x142E01EC0 |
| 395 (0x18b) | `` | ? | - | None | legacy | 0x142E01F20 |
| 396 (0x18c) | `` | ? | - | None | legacy | 0x142E01F80 |
| 397 (0x18d) | `` | ? | - | None | legacy | 0x142E01FE0 |
| 398 (0x18e) | `` | ? | - | None | legacy | 0x142E02040 |
| 399 (0x18f) | `` | ? | - | None | legacy | 0x142E020A0 |
| 400 (0x190) | `` | ? | - | None | legacy | 0x142E02100 |
| 401 (0x191) | `` | ? | - | None | legacy | 0x142E02160 |
| 402 (0x192) | `` | ? | - | None | legacy | 0x142E021C0 |
| 403 (0x193) | `` | ? | - | None | legacy | 0x142E02220 |
| 404 (0x194) | `` | ? | - | None | legacy | 0x142E02280 |
| 405 (0x195) | `` | ? | - | None | legacy | 0x142E022E0 |
| 406 (0x196) | `` | ? | - | None | legacy | 0x142E02340 |
| 407 (0x197) | `` | ? | - | None | legacy | 0x142E023A0 |
| 408 (0x198) | `` | ? | - | None | legacy | 0x142E02400 |
| 409 (0x199) | `` | ? | - | None | legacy | 0x142E02460 |
| 410 (0x19a) | `` | ? | - | None | legacy | 0x142E024C0 |
| 411 (0x19b) | `` | ? | - | None | legacy | 0x142E02520 |
| 412 (0x19c) | `` | ? | - | None | legacy | 0x142E02580 |
| 413 (0x19d) | `` | ? | - | None | legacy | 0x142E025E0 |
| 414 (0x19e) | `` | ? | - | None | legacy | 0x142E02640 |
| 415 (0x19f) | `` | ? | - | None | legacy | 0x142E026A0 |
| 416 (0x1a0) | `` | ? | - | None | legacy | 0x142E02700 |
| 417 (0x1a1) | `` | ? | - | None | legacy | 0x142E02760 |
| 418 (0x1a2) | `` | ? | - | None | legacy | 0x142E027C0 |
| 419 (0x1a3) | `` | ? | - | None | legacy | 0x142E02820 |
| 420 (0x1a4) | `` | ? | - | None | legacy | 0x142E02880 |
| 421 (0x1a5) | `` | ? | - | None | legacy | 0x142E028E0 |
| 422 (0x1a6) | `` | ? | - | None | legacy | 0x142E02940 |
| 423 (0x1a7) | `` | ? | - | None | legacy | 0x142E029A0 |
| 424 (0x1a8) | `` | ? | - | None | legacy | 0x142E02A00 |
| 425 (0x1a9) | `` | ? | - | None | legacy | 0x142E02A60 |
| 426 (0x1aa) | `` | ? | - | None | legacy | 0x142E02AC0 |
| 427 (0x1ab) | `` | ? | - | None | legacy | 0x142E02B20 |
| 428 (0x1ac) | `` | ? | - | None | legacy | 0x142E02B80 |
| 429 (0x1ad) | `` | ? | - | None | legacy | 0x142E02BE0 |
| 430 (0x1ae) | `` | ? | - | None | legacy | 0x142E02C40 |
| 431 (0x1af) | `` | ? | - | None | legacy | 0x142E02CA0 |
| 432 (0x1b0) | `` | ? | - | None | legacy | 0x142E02D00 |
| 433 (0x1b1) | `` | ? | - | None | legacy | 0x142E02D60 |
| 434 (0x1b2) | `` | ? | - | None | legacy | 0x142E02DC0 |
| 435 (0x1b3) | `` | ? | - | None | legacy | 0x142E02E20 |
| 436 (0x1b4) | `` | ? | - | None | legacy | 0x142E02E80 |
| 437 (0x1b5) | `` | ? | - | None | legacy | 0x142E02EE0 |
| 438 (0x1b6) | `` | ? | - | None | legacy | 0x142E02F40 |
| 439 (0x1b7) | `` | ? | - | None | legacy | 0x142E02FA0 |
| 440 (0x1b8) | `` | ? | - | None | world | 0x142E03000 |
| 441 (0x1b9) | `gold_ingot` | ? | - | None | craft,smelt,mine | 0x142E03060 |
| 442 (0x1ba) | `copper_ingot` | Copper Ingotingot_copper | - | None | craft,smelt,mine | 0x142E030C0 |
| 443 (0x1bb) | `` | ? | - | None | legacy | 0x142E03120 |
| 444 (0x1bc) | `` | ? | - | None | legacy | 0x142E03180 |
| 445 (0x1bd) | `` | ? | - | None | legacy | 0x142E031E0 |
| 446 (0x1be) | `` | ? | - | None | legacy | 0x142E03240 |
| 447 (0x1bf) | `` | ? | - | None | legacy | 0x142E032A0 |
| 448 (0x1c0) | `` | ? | - | None | legacy | 0x142E03300 |
| 449 (0x1c1) | `` | ? | - | None | legacy | 0x142E03360 |
| 450 (0x1c2) | `` | ? | - | None | legacy | 0x142E033C0 |
| 451 (0x1c3) | `` | ? | - | None | legacy | 0x142E03420 |
| 452 (0x1c4) | `` | ? | - | None | legacy | 0x142E03480 |
| 453 (0x1c5) | `` | ? | - | None | legacy | 0x142E034E0 |
| 454 (0x1c6) | `` | ? | - | None | legacy | 0x142E03540 |
| 455 (0x1c7) | `` | ? | - | None | legacy | 0x142E035A0 |
| 456 (0x1c8) | `` | ? | - | None | legacy | 0x142E03600 |
| 457 (0x1c9) | `` | ? | - | None | legacy | 0x142E03660 |
| 458 (0x1ca) | `` | ? | - | None | legacy | 0x142E036C0 |
| 459 (0x1cb) | `` | ? | - | None | legacy | 0x142E03720 |
| 460 (0x1cc) | `` | ? | - | None | legacy | 0x142E03780 |
| 461 (0x1cd) | `` | ? | - | None | legacy | 0x142E037E0 |
| 462 (0x1ce) | `` | ? | - | None | legacy | 0x142E03840 |
| 463 (0x1cf) | `` | ? | - | None | legacy | 0x142E038A0 |
| 464 (0x1d0) | `` | ? | - | None | legacy | 0x142E03900 |
| 465 (0x1d1) | `` | ? | - | None | legacy | 0x142E03960 |
| 466 (0x1d2) | `` | ? | - | None | legacy | 0x142E039C0 |
| 467 (0x1d3) | `` | ? | - | None | legacy | 0x142E03A20 |
| 468 (0x1d4) | `` | ? | - | None | legacy | 0x142E03A80 |
| 469 (0x1d5) | `` | ? | - | None | legacy | 0x142E03AE0 |
| 470 (0x1d6) | `` | ? | - | None | legacy | 0x142E03B40 |
| 471 (0x1d7) | `` | ? | - | None | legacy | 0x142E03BA0 |
| 472 (0x1d8) | `` | ? | - | None | legacy | 0x142E03C00 |
| 473 (0x1d9) | `` | ? | - | None | legacy | 0x142E03C60 |
| 474 (0x1da) | `` | ? | - | None | legacy | 0x142E03CC0 |
| 475 (0x1db) | `` | ? | - | None | legacy | 0x142E03D20 |
| 476 (0x1dc) | `` | ? | - | None | legacy | 0x142E03D80 |
| 477 (0x1dd) | `` | ? | - | None | legacy | 0x142E03DE0 |
| 478 (0x1de) | `` | ? | - | None | legacy | 0x142E03E40 |
| 479 (0x1df) | `` | ? | - | None | legacy | 0x142E03EA0 |
| 480 (0x1e0) | `` | ? | - | None | legacy | 0x142E03F00 |
| 481 (0x1e1) | `` | ? | - | None | legacy | 0x142E03F60 |
| 482 (0x1e2) | `` | ? | - | None | legacy | 0x142E03FC0 |
| 483 (0x1e3) | `` | ? | - | None | legacy | 0x142E04020 |
| 484 (0x1e4) | `` | ? | - | None | legacy | 0x142E04080 |
| 485 (0x1e5) | `` | ? | - | None | legacy | 0x142E040E0 |
| 486 (0x1e6) | `` | ? | - | None | legacy | 0x142E04140 |
| 487 (0x1e7) | `` | ? | - | None | legacy | 0x142E041A0 |
| 488 (0x1e8) | `jelly` | ? | - | Food | purchase,loot | 0x142E04200 |
| 489 (0x1e9) | `fire_jelly` | Fire  | - | Food | loot | 0x142E04260 |
| 490 (0x1ea) | `magic_key` | Magic Key | - | None | purchase | 0x142E042C0 |
| 491 (0x1eb) | `genie_bottle` | Dimensional Bottle | - | None | purchase | 0x142E04320 |
| 492 (0x1ec) | `genie_bottle_full` | ? | - | None | world | 0x142E04380 |
| 493 (0x1ed) | `grass_seeds` | Grass Seeds | - | Seeds | purchase | 0x142E043E0 |
| 494 (0x1ee) | `old_book` | Old  | - | None | legacy | 0x142E04440 |
| 495 (0x1ef) | `heros_shield` | Hero's  | WearShield | Shield | world | 0x142E044A0 |
| 496 (0x1f0) | `fairy_in_a_bottle` | Fairy in a Bottle | Accessory | None | world | 0x142E04500 |
| 497 (0x1f1) | `magic_dye` | Magic Dye | - | None | world | 0x142E04560 |
| 498 (0x1f2) | `sugar` | SugarWind Chime | - | Food | legacy | 0x142E045C0 |
| 499 (0x1f3) | `wind_chime` | ? | - | Prop | legacy | 0x142E04620 |
| 500 (0x1f4) | `magic_mirror` | Magic Mirror | - | None | purchase | 0x142E04680 |
| 501 (0x1f5) | `sporecap` | ? | - | Block | world | 0x142E046E0 |
| 502 (0x1f6) | `chocolate_bar` | Chocolate Bar | - | Food | loot | 0x142E04740 |
| 503 (0x1f7) | `neon_red` | Red Neon Light | - | Block | legacy | 0x142E047A0 |
| 504 (0x1f8) | `neon_green` | Green Neon Light | - | Block | legacy | 0x142E04800 |
| 505 (0x1f9) | `neon_blue` | Blue Neon Light | - | Block | legacy | 0x142E04860 |
| 506 (0x1fa) | `neon_purple` | Purple Neon Light | - | Block | legacy | 0x142E048C0 |
| 507 (0x1fb) | `lamp` | Lamp | - | Block | craft | 0x142E04920 |
| 508 (0x1fc) | `lamp_red` | Red  | - | Block | legacy | 0x142E04980 |
| 509 (0x1fd) | `lamp_green` | Green  | - | Block | legacy | 0x142E049E0 |
| 510 (0x1fe) | `lamp_blue` | Blue  | - | Block | legacy | 0x142E04A40 |
| 511 (0x1ff) | `lamp_purple` | ? | - | Block | legacy | 0x142E04AA0 |
| 512 (0x200) | `red_torch` | ? | - | Block | mine | 0x142E04B00 |
| 513 (0x201) | `green_torch` | ? | - | Block | mine | 0x142E04B60 |
| 514 (0x202) | `blue_torch` | ? | - | Block | mine | 0x142E04BC0 |
| 515 (0x203) | `purple_torch` | ? | - | Block | mine | 0x142E04C20 |
| 516 (0x204) | `light_gray_pouch` | ? | - | Block | world | 0x142E04C80 |
| 517 (0x205) | `gray_pouch` | ? | - | Block | world | 0x142E04CE0 |
| 518 (0x206) | `black_pouch` | ? | - | Block | world | 0x142E04D40 |
| 519 (0x207) | `brown_pouch` | ? | - | Block | world | 0x142E04DA0 |
| 520 (0x208) | `red_pouch` | ? | - | Block | world | 0x142E04E00 |
| 521 (0x209) | `orange_pouch` | ? | - | Block | world | 0x142E04E60 |
| 522 (0x20a) | `yellow_pouch` | ? | - | Block | world | 0x142E04EC0 |
| 523 (0x20b) | `lime_pouch` | ? | - | Block | world | 0x142E04F20 |
| 524 (0x20c) | `green_pouch` | ? | - | Block | world | 0x142E04F80 |
| 525 (0x20d) | `cyan_pouch` | ? | - | Block | world | 0x142E04FE0 |
| 526 (0x20e) | `light_blue_pouch` | ? | - | Block | world | 0x142E05040 |
| 527 (0x20f) | `blue_pouch` | ? | - | Block | world | 0x142E050A0 |
| 528 (0x210) | `purple_pouch` | ? | - | Block | world | 0x142E05100 |
| 529 (0x211) | `magenta_pouch` | ? | - | Block | world | 0x142E05160 |
| 530 (0x212) | `pink_pouch` | ? | - | Block | world | 0x142E051C0 |
| 531 (0x213) | `` | ? | - | Block | mine | 0x142E05220 |
| 532 (0x214) | `` | ? | - | Block | mine | 0x142E05280 |
| 533 (0x215) | `` | ? | - | Block | mine | 0x142E052E0 |
| 534 (0x216) | `` | ? | - | Block | mine | 0x142E05340 |
| 535 (0x217) | `` | ? | - | Block | mine | 0x142E053A0 |
| 536 (0x218) | `` | ? | - | Block | mine | 0x142E05400 |
| 537 (0x219) | `` | ? | - | Block | mine | 0x142E05460 |
| 538 (0x21a) | `` | ? | - | Block | mine | 0x142E054C0 |
| 539 (0x21b) | `` | ? | - | Block | mine | 0x142E05520 |
| 540 (0x21c) | `` | ? | - | Block | mine | 0x142E05580 |
| 541 (0x21d) | `` | ? | - | Block | mine | 0x142E055E0 |
| 542 (0x21e) | `` | ? | - | Block | mine | 0x142E05640 |
| 543 (0x21f) | `` | ? | - | Block | mine | 0x142E056A0 |
| 544 (0x220) | `` | ? | - | Block | legacy | 0x142E05700 |
| 545 (0x221) | `` | ? | - | Block | mine | 0x142E05760 |
| 546 (0x222) | `` | ? | - | Block | legacy | 0x142E057C0 |
| 547 (0x223) | `` | ? | - | Block | legacy | 0x142E05820 |
| 548 (0x224) | `` | ? | - | Block | legacy | 0x142E05880 |
| 549 (0x225) | `` | ? | - | Block | legacy | 0x142E058E0 |
| 550 (0x226) | `pink_torch` | ? | - | Block | mine | 0x142E05940 |
| 551 (0x227) | `orange_torch` | ? | - | Block | mine | 0x142E059A0 |
| 552 (0x228) | `cyan_torch` | ? | - | Block | mine | 0x142E05A00 |
| 553 (0x229) | `empty_bottle` | Empty Bottle | - | None | craft | 0x142E05A60 |
| 554 (0x22a) | `dungeon_map` | Dungeon  | - | None | world | 0x142E05AC0 |
| 555 (0x22b) | `small_key` | Small Key | - | None | world | 0x142E05B20 |
| 556 (0x22c) | `big_key` | Master Keymagma_dust | - | None | world | 0x142E05B80 |
| 557 (0x22d) | `retired_557` | ? | - | None | legacy | 0x142E05BE0 |
| 558 (0x22e) | `red_shell` | Red Shell | Armor(0) | Armor | world | 0x142E05C40 |
| 559 (0x22f) | `green_shell` | Green Shell | Armor(0) | Armor | world | 0x142E05CA0 |
| 560 (0x230) | `spike` | Spike | - | None | world | 0x142E05D00 |
| 561 (0x231) | `retired_red_shell_cart` | ? | - | None | legacy | 0x142E05D60 |
| 562 (0x232) | `retired_green_shell_cart` | ? | - | None | legacy | 0x142E05DC0 |
| 563 (0x233) | `burnt_log` | Burnt Log | - | Block | legacy | 0x142E05E20 |
| 564 (0x234) | `ash_block` | Ash Block | - | Block | world | 0x142E05E80 |
| 565 (0x235) | `ash_pile` | Ash Pile | - | Block | world | 0x142E05EE0 |
| 566 (0x236) | `bomb` | BombGolem  | - | None | legacy | 0x142E05F40 |
| 567 (0x237) | `golem_shield` | ? | WearShield | Shield | world | 0x142E05FA0 |
| 568 (0x238) | `mana_crystal` | ? | - | None | purchase | 0x142E06000 |
| 569 (0x239) | `magical_pencil` | Magical Pencil | - | None | purchase,quest | 0x142E06060 |
| 570 (0x23a) | `gold_chest` | Gold Chest | - | Block | mine | 0x142E060C0 |
| 571 (0x23b) | `trophy_gold` | Gold Trophy | - | Prop | supporter | 0x142E06120 |
| 572 (0x23c) | `trophy_silver` | Silver Trophy | - | Prop | world | 0x142E06180 |
| 573 (0x23d) | `trophy_copper` | Copper Trophy | - | Prop | world | 0x142E061E0 |
| 574 (0x23e) | `poppy` | ? | - | Block | legacy | 0x142E06240 |
| 575 (0x23f) | `emberspire` | ? | - | Block | legacy | 0x142E062A0 |
| 576 (0x240) | `mintfrost` | ? | - | Block | legacy | 0x142E06300 |
| 577 (0x241) | `velvet_spur` | ? | - | Block | legacy | 0x142E06360 |
| 578 (0x242) | `flower` | ? | - | Block | world | 0x142E063C0 |
| 579 (0x243) | `oasis_crown` | ? | - | Block | legacy | 0x142E06420 |
| 580 (0x244) | `meadow_freckles` | ? | - | Block | legacy | 0x142E06480 |
| 581 (0x245) | `duskcap` | ? | - | Block | legacy | 0x142E064E0 |
| 582 (0x246) | `ambercap` | ? | - | Block | legacy | 0x142E06540 |
| 583 (0x247) | `peachplume` | ? | - | Block | legacy | 0x142E065A0 |
| 584 (0x248) | `butter_ruffle` | ? | - | Block | legacy | 0x142E06600 |
| 585 (0x249) | `nightbriar` | ? | - | Block | legacy | 0x142E06660 |
| 586 (0x24a) | `sunflower` | ? | - | Block | world | 0x142E066C0 |
| 587 (0x24b) | `spikes` | ? | - | Block | craft | 0x142E06720 |
| 588 (0x24c) | `iron_bars` | Iron Bars | - | Block | legacy | 0x142E06780 |
| 589 (0x24d) | `retired_chain` | ? | - | None | legacy | 0x142E067E0 |
| 590 (0x24e) | `ladder` | RopeSkull on a Stake | - | Block | loot | 0x142E06840 |
| 591 (0x24f) | `skull_post` | ? | - | Block | legacy | 0x142E068A0 |
| 592 (0x250) | `explosive_barrel` | Explosive Barrel | - | Block | craft | 0x142E06900 |
| 593 (0x251) | `` | ? | - | None | legacy | 0x142E06960 |
| 594 (0x252) | `unlit_lantern` | Unlit  | - | Block | legacy | 0x142E069C0 |
| 595 (0x253) | `purple_maple_log` | Maple Log | - | Block | mine | 0x142E06A20 |
| 596 (0x254) | `moss_block` | Moss Block | - | Block | world | 0x142E06A80 |
| 597 (0x255) | `ring` |  Can | Accessory | Ring | world | 0x142E06AE0 |
| 598 (0x256) | `world_trim` | World Trim | - | Trim | world | 0x142E06B40 |
| 599 (0x257) | `flint` | Flint | - | None | world | 0x142E06BA0 |
| 600 (0x258) | `crude_pickaxe` | Crude Pickaxe | - | Tool | craft,purchase | 0x142E06C00 |
| 601 (0x259) | `crude_axe` | Crude Axe | - | Tool | craft,purchase | 0x142E06C60 |
| 602 (0x25a) | `bone_pickaxe` | Bone Pickaxe | - | Tool | craft,purchase | 0x142E06CC0 |
| 603 (0x25b) | `bone_axe` | Bone Axe | - | Tool | craft,purchase,loot | 0x142E06D20 |
| 604 (0x25c) | `copper_pickaxe` | Copper Pickaxe | - | Tool | craft | 0x142E06D80 |
| 605 (0x25d) | `copper_axe` | Copper Axe | - | Tool | craft | 0x142E06DE0 |
| 606 (0x25e) | `copper_shovel` | Copper Shovel | - | Tool | craft | 0x142E06E40 |
| 607 (0x25f) | `copper_sword` | Copper Sword | - | Tool | craft | 0x142E06EA0 |
| 608 (0x260) | `copper_hoe` | Copper Hoe | - | Tool | craft | 0x142E06F00 |
| 609 (0x261) | `wooden_sign` | Wooden Sign | - | Prop | craft | 0x142E06F60 |
| 610 (0x262) | `water_jelly` | Water  | - | Food | loot | 0x142E06FC0 |
| 611 (0x263) | `player_head` | Player Head | Armor(0) | None | world | 0x142E07020 |
| 612 (0x264) | `dungeon_chart` | Dungeon Chart | - | None | purchase | 0x142E07080 |
| 613 (0x265) | `string` | St | - | None | loot | 0x142E070E0 |
| 614 (0x266) | `reed` | Reed | - | Block | world | 0x142E07140 |
| 615 (0x267) | `canvas_2x3` | Tall  | - | None | world | 0x142E071A0 |
| 616 (0x268) | `canvas_1x3` | Tall  | - | None | world | 0x142E07200 |
| 617 (0x269) | `cauldron` | ? | - | Block | craft,mine | 0x142E07260 |
| 618 (0x26a) | `potion_fire_resistance` | ? | - | Potion | world | 0x142E072C0 |
| 619 (0x26b) | `potion_water_breathing` | ? | - | Potion | world | 0x142E07320 |
| 620 (0x26c) | `potion_poison` | ? | - | Potion | world | 0x142E07380 |
| 621 (0x26d) | `potion_resistance` | ? | - | Potion | world | 0x142E073E0 |
| 622 (0x26e) | `potion_slow_fall` | ? | - | Potion | world | 0x142E07440 |
| 623 (0x26f) | `message_bottle` | Message in a Bottle | - | None | world | 0x142E074A0 |
| 624 (0x270) | `snowball` | Snowball | - | None | world | 0x142E07500 |
| 625 (0x271) | `magic_dust` | Magic Dust | - | Block | craft,loot | 0x142E07560 |
| 626 (0x272) | `maple_planks` | Maple Planks | - | Block | craft,mine | 0x142E075C0 |
| 627 (0x273) | `redwood_planks` | Redwood Planks | - | Block | craft,mine | 0x142E07620 |
| 628 (0x274) | `mangrove_planks` | Mangrove Planks | - | Block | craft,mine | 0x142E07680 |
| 629 (0x275) | `pine_sapling` | Pine Sapling | - | Block | world | 0x142E076E0 |
| 630 (0x276) | `redwood_sapling` | Redwood Sapling | - | Block | world | 0x142E07740 |
| 631 (0x277) | `mangrove_sapling` | Mangrove Sapling | - | Block | world | 0x142E077A0 |
| 632 (0x278) | `santa_hat` | ? | Armor(0) | None | world | 0x142E07800 |
| 633 (0x279) | `reindeer_antlers` | ? | Armor(0) | None | world | 0x142E07860 |
| 634 (0x27a) | `christmas_jumper` | ? | Armor(1) | None | world | 0x142E078C0 |
| 635 (0x27b) | `elf_boots` | ? | Armor(3) | None | world | 0x142E07920 |
| 636 (0x27c) | `candy_cane_pickaxe` | ? | - | None | world | 0x142E07980 |
| 637 (0x27d) | `` | ? | - | None | legacy | 0x142E079E0 |
| 638 (0x27e) | `wizard_hat` | ? | Armor(0) | None | world | 0x142E07A40 |
| 639 (0x27f) | `snowman_hat` | ? | Armor(0) | None | world | 0x142E07AA0 |
| 640 (0x280) | `snowman_scarf` | ? | Armor(0) | None | world | 0x142E07B00 |
| 641 (0x281) | `snow_head` | ? | Armor(0) | None | world | 0x142E07B60 |
| 642 (0x282) | `snow_body` | ? | Armor(1) | None | world | 0x142E07BC0 |
| 643 (0x283) | `snow_boots` | ? | Armor(3) | None | world | 0x142E07C20 |
| 644 (0x284) | `christmas_bed` | _icon | - | Block | world | 0x142E07C80 |
| 645 (0x285) | `christmas_tree` | Christmas Tree | - | Prop | world | 0x142E07CE0 |
| 646 (0x286) | `village_chart` | Village Chart | - | None | world | 0x142E07D40 |
| 647 (0x287) | `soul` | Soul | - | None | loot | 0x142E07DA0 |
| 648 (0x288) | `dark_soul` | Dark  | - | None | loot | 0x142E07E00 |
| 649 (0x289) | `eyeball` | Eyeball | - | None | world | 0x142E07E60 |
| 650 (0x28a) | `gold_rail` | Gold Magnetic Rail | - | Block | craft | 0x142E07EC0 |
| 651 (0x28b) | `gold_cart` | Gold  | - | Minecart | legacy | 0x142E07F20 |
| 652 (0x28c) | `boost_rail` | Booster Rail | - | Block | legacy | 0x142E07F80 |
| 653 (0x28d) | `gold_plate` | Gold Pressure Plate | - | Block | world | 0x142E07FE0 |
| 654 (0x28e) | `furnace` | Copper  | - | Prop | craft | 0x142E08040 |
| 655 (0x28f) | `creative_battery` | Creative Steam Tank | - | Block | world | 0x142E080A0 |
| 656 (0x290) | `retired_656` | ? | - | None | legacy | 0x142E08100 |
| 657 (0x291) | `retired_657` | ? | - | None | legacy | 0x142E08160 |
| 658 (0x292) | `engine` | Magnetic  | - | Block | craft | 0x142E081C0 |
| 659 (0x293) | `retired_659` | ? | - | None | legacy | 0x142E08220 |
| 660 (0x294) | `core` | Magnetic Steel  | - | Block | craft | 0x142E08280 |
| 661 (0x295) | `steel_magnet` | Magnetic Steel Magnet | - | Block | legacy | 0x142E082E0 |
| 662 (0x296) | `steel_field` | Magnetic Steel Field Block | - | Block | craft | 0x142E08340 |
| 663 (0x297) | `conveyor_belt` | Conveyor Belt | - | Block | craft | 0x142E083A0 |
| 664 (0x298) | `steel_machine` | Magnetic Steel Machine | - | Block | craft | 0x142E08400 |
| 665 (0x299) | `steel_crusher` | Magnetic Steel Crusher | - | Block | craft | 0x142E08460 |
| 666 (0x29a) | `steel_assembler` | Magnetic Steel Assembler | - | Block | craft | 0x142E084C0 |
| 667 (0x29b) | `steel_furnace` | Magnetic Steel  | - | Prop | legacy | 0x142E08520 |
| 668 (0x29c) | `iron_plate` | Iron Pressure Plate | - | Block | legacy | 0x142E08580 |
| 669 (0x29d) | `magnetic_generator` | Magnetic Generator | - | Block | craft | 0x142E085E0 |
| 670 (0x29e) | `retired_670` | ? | - | None | legacy | 0x142E08640 |
| 671 (0x29f) | `copper_wrench` | Copper Wrench | - | None | craft | 0x142E086A0 |
| 672 (0x2a0) | `balloons` | Balloon Bundle | Accessory | None | world | 0x142E08700 |
| 673 (0x2a1) | `knight_head` | ? | Armor(0) | Prop | world | 0x142E08760 |
| 674 (0x2a2) | `gear_gem` | Common Gem | - | None | world | 0x142E087C0 |
| 675 (0x2a3) | `trap_plate` | Trap Plate | - | Block | craft | 0x142E08820 |
| 676 (0x2a4) | `retired_676` | ? | - | None | legacy | 0x142E08880 |
| 677 (0x2a5) | `spawner` | Spawner | - | Block | world | 0x142E088E0 |
| 678 (0x2a6) | `mage_wand` | Mage  | - | Spell | world | 0x142E08940 |
| 679 (0x2a7) | `eyeball_arrow` | ? | - | None | legacy | 0x142E089A0 |
| 680 (0x2a8) | `silver_sardine` | Silver Sardine | - | None | world | 0x142E08A00 |
| 681 (0x2a9) | `blue_mackerel` | Blue Mackerel | - | None | world | 0x142E08A60 |
| 682 (0x2aa) | `kelp_cod` | Kelp Cod | - | None | world | 0x142E08AC0 |
| 683 (0x2ab) | `sunfin_tuna` | Sunfin Tuna | - | None | world | 0x142E08B20 |
| 684 (0x2ac) | `coral_snapper` | Coral Snapper | - | None | world | 0x142E08B80 |
| 685 (0x2ad) | `river_perch` | River Perch | - | None | world | 0x142E08BE0 |
| 686 (0x2ae) | `brook_trout` | Brook Trout | - | None | world | 0x142E08C40 |
| 687 (0x2af) | `golden_carp` | Golden Carp | - | None | world | 0x142E08CA0 |
| 688 (0x2b0) | `whisker_catfish` | Whisker Catfish | - | None | world | 0x142E08D00 |
| 689 (0x2b1) | `reed_minnow` | Reed Minnow | - | None | world | 0x142E08D60 |
| 690 (0x2b2) | `mangrove_goby` | Mangrove Goby | - | None | world | 0x142E08DC0 |
| 691 (0x2b3) | `moss_guppy` | Moss Guppy | - | None | world | 0x142E08E20 |
| 692 (0x2b4) | `lily_gourami` | Lily Gourami | - | None | world | 0x142E08E80 |
| 693 (0x2b5) | `frost_char` | Frost Char | - | None | world | 0x142E08EE0 |
| 694 (0x2b6) | `snowwhite_dace` | Snowwhite Dace | - | None | world | 0x142E08F40 |
| 695 (0x2b7) | `oasis_pupfish` | Oasis Pupfish | - | None | world | 0x142E08FA0 |
| 696 (0x2b8) | `sandstripe_loach` | Sandstripe Loach | - | None | world | 0x142E09000 |
| 697 (0x2b9) | `redwood_salmon` | Redwood Salmon | - | None | world | 0x142E09060 |
| 698 (0x2ba) | `maple_darter` | Maple Darter | - | None | world | 0x142E090C0 |
| 699 (0x2bb) | `ember_koi` | Ember Koi | - | None | world | 0x142E09120 |
| 700 (0x2bc) | `ash_eel` | Ash Eel | - | None | world | 0x142E09180 |
| 701 (0x2bd) | `obsidian_grouper` | Obsidian Grouper | - | None | world | 0x142E091E0 |
| 702 (0x2be) | `cinder_bonefish` | Cinder  | - | None | world | 0x142E09240 |
| 703 (0x2bf) | `cloudray` | Cloudray | - | None | world | 0x142E092A0 |
| 704 (0x2c0) | `inkscale` | Inkscale | - | None | world | 0x142E09300 |
| 705 (0x2c1) | `fishing_crate` | Common Fishing Crate | - | Block | world | 0x142E09360 |
| 706 (0x2c2) | `uncommon_fishing_crate` | Uncommon Fishing Crate | - | Block | world | 0x142E093C0 |
| 707 (0x2c3) | `rare_fishing_crate` | Rare Fishing Crate | - | Block | world | 0x142E09420 |
| 708 (0x2c4) | `epic_fishing_crate` | Epic Fishing Crate | - | Block | world | 0x142E09480 |
| 709 (0x2c5) | `legendary_fishing_crate` | Legendary Fishing Crate | - | Block | world | 0x142E094E0 |
| 710 (0x2c6) | `green_jelly_bucket` | Bucket of Green  | - | Bucket | world | 0x142E09540 |
| 711 (0x2c7) | `blue_jelly_bucket` | Bucket of Blue  | - | Bucket | world | 0x142E095A0 |
| 712 (0x2c8) | `fire_jelly_bucket` | Bucket of Fire  | - | Bucket | world | 0x142E09600 |
| 713 (0x2c9) | `fishing_bait` | Fishing Bait | - | None | world | 0x142E09660 |
| 714 (0x2ca) | `moon_jellyfish` | Moon  | - | None | world | 0x142E096C0 |
| 715 (0x2cb) | `blackfin_tuna` | Blackfin Tuna | - | None | world | 0x142E09720 |
| 716 (0x2cc) | `silver_anchovy` | Silver Anchovy | - | None | world | 0x142E09780 |
| 717 (0x2cd) | `speckled_bream` | Speckled Bream | - | None | world | 0x142E097E0 |
| 718 (0x2ce) | `sunny_bluegill` | Sunny Bluegill | - | None | world | 0x142E09840 |
| 719 (0x2cf) | `rootfin_mullet` | Rootfin Mullet | - | None | world | 0x142E098A0 |
| 720 (0x2d0) | `glass_goby` | Glass Goby | - | None | world | 0x142E09900 |
| 721 (0x2d1) | `icebound_pike` | Icebound Pike | - | None | world | 0x142E09960 |
| 722 (0x2d2) | `snowcap_whitefish` | Snowcap Whitefish | - | None | world | 0x142E099C0 |
| 723 (0x2d3) | `dune_killifish` | Dune Killifish | - | None | world | 0x142E09A20 |
| 724 (0x2d4) | `fern_smelt` | Fern Smelt | - | None | world | 0x142E09A80 |
| 725 (0x2d5) | `sulfur_skate` | Sulfur Skate | - | None | world | 0x142E09AE0 |
| 726 (0x2d6) | `molten_bream` | Molten Bream | - | None | world | 0x142E09B40 |
| 727 (0x2d7) | `basalt_lamprey` | Basalt  | - | None | world | 0x142E09BA0 |
| 728 (0x2d8) | `caldera_sturgeon` | Caldera Sturgeon | - | None | world | 0x142E09C00 |
| 729 (0x2d9) | `furnace_angler` | Furnace Angler | - | None | world | 0x142E09C60 |
| 730 (0x2da) | `sootscale_gar` | Sootscale Gar | - | None | world | 0x142E09CC0 |
| 731 (0x2db) | `comet_dace` | Comet Dace | - | None | world | 0x142E09D20 |
| 732 (0x2dc) | `halo_koi` | Halo Koi | - | None | world | 0x142E09D80 |
| 733 (0x2dd) | `stratus_manta` | Stratus Manta | - | None | world | 0x142E09DE0 |
| 734 (0x2de) | `starlit_eel` | Starlit Eel | - | None | world | 0x142E09E40 |
| 735 (0x2df) | `rift_carp` | Rift Carp | - | None | world | 0x142E09EA0 |
| 736 (0x2e0) | `hollow_angler` | Hollow Angler | - | None | world | 0x142E09F00 |
| 737 (0x2e1) | `veil_puffer` | Veil Puffer | - | None | world | 0x142E09F60 |
| 738 (0x2e2) | `eclipse_trout` | ? | - | None | world | 0x142E09FC0 |
| 739 (0x2e3) | `uncommon_fishing_bait` | Uncommon Fishing Bait | - | None | world | 0x142E0A020 |
| 740 (0x2e4) | `rare_fishing_bait` | Rare Fishing Bait | - | None | world | 0x142E0A080 |
| 741 (0x2e5) | `epic_fishing_bait` | Epic Bait | - | None | world | 0x142E0A0E0 |
| 742 (0x2e6) | `legendary_fishing_bait` | ? | - | None | world | 0x142E0A140 |
| 743 (0x2e7) | `cooked_fish` | Cooked Fish | - | Food | world | 0x142E0A1A0 |
| 744 (0x2e8) | `grey_oak_log` | ? | - | Block | mine | 0x142E0A200 |
| 745 (0x2e9) | `grey_oak_planks` | Ash Planksash_planks | - | Block | craft,mine | 0x142E0A260 |
| 746 (0x2ea) | `grey_oak_sapling` | ? | - | Block | world | 0x142E0A2C0 |
| 747 (0x2eb) | `wayfarer_wand` | ? | - | None | craft | 0x142E0A320 |
| 748 (0x2ec) | `tool_handle` | Tool Handle | - | None | world | 0x142E0A380 |
| 749 (0x2ed) | `magnetic_ingot` | Magnetic Ingot | - | None | world | 0x142E0A3E0 |
| 750 (0x2ee) | `beanstalk` | ? | - | Block | world | 0x142E0A440 |
| 751 (0x2ef) | `bean_leaf` | ? | - | Block | world | 0x142E0A4A0 |
| 752 (0x2f0) | `cloud_jelly` | Cloud  | - | Food | loot | 0x142E0A500 |
| 753 (0x2f1) | `magic_bean` | Magic Bean | - | Block | mine | 0x142E0A560 |
| 754 (0x2f2) | `pumpkin_seeds` | ? | - | Seeds | craft,mine | 0x142E0A5C0 |
| 755 (0x2f3) | `stone_knight_shield` | ? | WearShield | Shield | world | 0x142E0A620 |

## 7. Confidence and gaps

**High confidence** (exact pointer/length reads, validated scanner):
- record array VA `0x142DFEB00`, 500 records, ids 256-755, stride `0x60`, end `0x142E0A680`;
- token, equipment-slot, kind and source fields per record;
- added 750-755; renames 557/625; retirements 656/657/659/670/676;
- no id renumbering in 256-749.

**Medium confidence:**
- the "registry initializer" is `0x141A3BAE0`-`0x141A4A329`: identified by the assertion
  xref `0x141A49D66` and `.pdata`, not by full HLIL reading (the shared `.bndb` was
  not yet available when this was written);
- display names: token-concatenation scan of the name table at `0x142E7E330`;
  boundaries are ambiguous, so trailing fragments appear (`Coal`, `Breadpork_raw`,
  `Raw `) and many entries are `?`.

**Gaps / not re-derived:**
- ids below 256 remain unknown;
- stack sizes, tool tiers, durability, food/heal values and per-item gameplay numbers
  are not in this `0x60` record (they live in other tables); not re-derived here;
- the material-family table (`src/metals.rs`, 54 rows) was not re-extracted;
- display names from the embedded lang JSON were not fully decoded (item names also
  exist in a large `"Key": "Key"` localisation blob);
- empty-token records (392-487, 531-549, 593, 637, ...) may still have meaning via the
  separate lookup field; empty does not prove unused.

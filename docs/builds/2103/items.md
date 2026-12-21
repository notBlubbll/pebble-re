# Items: 2001 -> 2103 re-derivation

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-21.

Target: build **2103** `Pebble.exe` (PE32+ x86-64, 54,910,976 bytes, SHA-256
`3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`, PE timestamp
2026-12-21 09:28:37 UTC), image base `0x140000000` (preferred base; every VA below is a
preferred-base VA). Baseline: build **2001** `Pebble.exe` (54,460,928 bytes, SHA-256
`25bc1854...`), itself documented against 1602 in
[`docs/builds/2001/items.md`](../2001/items.md).

All VAs are `0x140000000`-based. The 2103 `.rdata` section is at RVA `0x26DF000`
(raw `0x26DD800`), so inside it `VA = file_offset + 0x140001800` (2001:
`+0x140002000`).

## 0. Method

1. Parsed the PE with `pefile` and located the item record array by its own
   invariant: `0x60`-byte records whose `+0x48` qword has `low16 == 0x100 + index`
   for a long consecutive run.
   - 2001 reproduces `0x142DFEB00`, 500 records (the published baseline).
   - 2103 gives **`0x142EB7E38`**, 500 records. The 2103 array starts at an
     address that is 8 mod 16 (`...E38`), so a 16-byte-aligned scan misses it;
     the scan steps 8 bytes.
2. Per record read `+0x08/+0x10` (token), `+0x18/+0x20` (equipment-slot string),
   `+0x28/+0x30` (kind), `+0x38/+0x40` (source/category), `+0x48` (packed word,
   low 16 bits = item id).
3. Located the concatenated name table by the literal `stickStickcoalCoal`
   (2103 file `0x2730950` -> VA `0x142732150`; 2001 `0x142E7E330`).
4. Diffed every field of id `N` between builds (same id = same array index,
   verified by the low-word identity).

Display names are **not** a record field. They come from the concatenated name
table, whose boundaries are ambiguous by construction; the display column in
section 6 is carried over from the 2001 best-effort decode (see section 3.3).

## 1. Moved anchors (2001 -> 2103)

| what | 2001 | 2103 | evidence |
|---|---|---|---|
| item record table start (id 256) | `0x142DFEB00` | **`0x142EB7E38`** | 0x60 stride, low16 = id |
| record count / id range | 500, 256-755 | **500, 256-755 (0x100-0x2F3)** | run length |
| item registry initializer | `0x141A3BAE0`-`0x141A4A329` | **`0x1407D9BA0`-`0x1407E8434`** (.pdata, size `0xE894`) | `.pdata` RUNTIME_FUNCTION; source map entry `src_blocks_rs_1638_8` |
| `item ids out of order` assertion | `0x142E806D6` | **`0x142734459`** | literal; its only RIP-relative LEA xref is `0x1407E7E46`, inside the function above |
| name table (`stickStick...`) | `0x142E7E330` | **`0x142732150`** | literal occurs once |

The 2103 record array is `0x142EB7E38 + (id - 256) * 0x60`; id 755 is at
`0x142EB7E38 + 499*0x60 = 0x142EC3958` and the array ends at `0x142EC39B8`.

## 2. Id space

- **2103 item id space is 256-755** (`0x100`-`0x2F3`), 500 records, contiguous.
- **No id moved**: every id keeps its index, token, slot, kind and packed word
  relative to 2001 (section 3).
- Ids below 256 are not in this record run. The creative catalogue (section 4)
  does cover ids 1-755 and is the only static source for the low range.

## 3. 2001 -> 2103 diff

Counts: **added 0, removed 0, changed 2** records (field-level).

### 3.1 Added / removed

None. The 500 records 256-755 exist in both builds with the same tokens.

### 3.2 Changed records

Only two source/category strings changed; token, slot, kind and packed word are
identical for all 500 records:

| id | token | 2001 source | 2103 source |
|---|---|---|---|
| 564 (0x234) | `ash_block` | `world` | `world,mine` |
| 596 (0x254) | `moss_block` | `world` | `world,mine` |

### 3.3 Name table

The name table is the same length in both builds (the `0x1730`-byte window read
for the token scan). The textual edits are inserted lowercase token literals -
`apple` before `Apple`, `cape` before `Cape`, `book` before `Book`, `cushion`
before `Cushion`, `map` before `Map`, `rope` before `ladder`, `cauldron`
before `Cauldron`, extra `sapling` fragments - i.e. Rust literal de-duplication
splits rather than renamed display strings. The Title Case display strings carry
over, so the 2001 display names in section 6 are documented as unchanged
(medium confidence; the pool still cannot be segmented unambiguously).

No item token was renamed and no display string was withdrawn in the record
range. `magic_dust` remains id **625** (`0x271`); 557 remains `retired_557`;
656/657/659/670/676 remain `retired_*`.

## 4. Ids our servers / mods rely on

| id | 2001 | 2103 | moved? |
|---|---|---|---|
| 609 | `wooden_sign` | `wooden_sign` | no |
| 321 | `book` | `book` | no |
| 322 | `written_book` | `written_book` | no |
| 500 | `magic_mirror` | `magic_mirror` | no |
| 625 | `magic_dust` | `magic_dust` | no |
| 755 | `stone_knight_shield` | `stone_knight_shield` | no |

- `_re/proxy.py`: `DROP_MAX_ITEM = 65535`, so id 755 is inside the accepted
  range; `LIVE_CREATIVE_IDS` is a block/material id set, unaffected.
- The 2001 lesson still holds: anything that looks items up by the retired names
  (`steel`, `steel_block`, `wire`, `magnetic_battery`, `creative_magnetic_battery`)
  must use the numeric ids or the `retired_*` tokens.

### Creative catalogue

A second id-indexed table sits at **`0x142EB1E80`** (stride `0x60`, 755 entries,
ids 1-755). Entry `e` has its packed id word at `+0x50`, token ptr/len at
`+0x00/+0x08`, name ptr/len at `+0x10/+0x18`, kind ptr/len at `+0x30/+0x38`,
source ptr/len at `+0x40/+0x48`. Tokens are localisation keys (`block.COBBLE` /
`cobble` / `Block` for id 1, `item.STICK` at 255, `item.WIZARD_HAT` at 637).
The creative-inventory function `0x14046D8C0` indexes it as `T + id*0x60` and
reads the id word at `-0x10` (`0x14046DA2A`-`0x14046DA3A`). This table is also
what the `creative-unlocker` mod calls the "catalogue (755 entries, bound 0x2F4)".
By name, catalogue entry `e` matches registry id `e+2` (stick 254/256,
red_shell 556/558, maple_planks 624/626, wizard_hat 636/638); the stored id word
is `e+1`. The one-to-two id offset between the tables is unresolved and is not
used for any claim above.

### Creative-inventory hard denies

Function `0x14046D8C0`-`0x14046DD15` (.pdata size `0x455`); deny block
`0x14046DA15`. Two tests, both patched by `creative-unlocker`:

| site | 2103 code | ids denied |
|---|---|---|
| `0x14046DA55` | `lea eax,[r15-0x27D]` / `cmp eax,0x27` / `movabs rdx,0x8201580001` / `bt rdx,rax` / `jb deny` | **0x27D, 0x290, 0x291, 0x293, 0x295, 0x29E, 0x2A4** (bits 0,0x13,0x14,0x16,0x18,0x21,0x27) |
| `0x14046DA6C` | `cmp r15d,0x13A` / `je deny` | **0x13A** |

2001 used mask `0x1582001` over the same `0x27D..0x2A4` range (ids 0x27D, 0x28A,
0x290, 0x291, 0x293, 0x295) plus the same `0x13A`. **Diff: -0x28A, +0x29E,
+0x2A4.** Catalogue tokens: 0x13A `item.MINECART`, 0x27D `item.WIZARD_HAT`,
0x28A `item.GOLD_CART`, 0x290 `item.RETIRED_657`, 0x291 `item.ENGINE`,
0x293 `item.CORE`, 0x295 `item.STEEL_FIELD`, 0x29E `item.COPPER_WRENCH`,
0x2A4 `item.SPAWNER`.

## 5. Assets (2001 -> 2103 tree diff)

3261 -> 3261 files: added 0, removed 0, changed 2. Only the build strings:
`package-manifest.json` (`"build": 2026122001 -> 2026122103` and the
`shared-server.json` hash) and `shared-server.json` (`"build"`). No item texture
or model changed for 2103.

## 6. Complete 2103 item table

Columns: id | token (exact 2103 record token, empty = no token string) | display
name (carried from the 2001 decode; `?` = never recovered) | equipment-slot
string | kind | source/category | 2103 record VA.

| id | token | display name (carried from 2001) | slot | kind | sources | record VA |
|---|---|---|---|---|---|---|
| 256 (0x100) | `stick` | Stick | - | None | craft,loot | 0x142EB7E38 |
| 257 (0x101) | `coal` | Coal | - | None | smelt,purchase,mine,loot | 0x142EB7E98 |
| 258 (0x102) | `apple` | ? | - | Food | purchase,loot | 0x142EB7EF8 |
| 259 (0x103) | `bread` | Breadpork_raw | - | Food | craft,purchase,loot | 0x142EB7F58 |
| 260 (0x104) | `porkchop` | Raw  | - | Food | purchase,loot | 0x142EB7FB8 |
| 261 (0x105) | `cooked_porkchop` | Cooked  | - | Food | smelt,purchase,loot,campfire | 0x142EB8018 |
| 262 (0x106) | `bone` | Bone | - | None | purchase,loot | 0x142EB8078 |
| 263 (0x107) | `arrow` | Arrow | - | None | craft,purchase,loot | 0x142EB80D8 |
| 264 (0x108) | `bow` | Bow | - | Bow | craft,purchase,loot | 0x142EB8138 |
| 265 (0x109) | `backpack` | Backpack | Back | Backpack | purchase,mine | 0x142EB8198 |
| 266 (0x10a) | `quiver` | Quiverwood_pickaxe | Back | Quiver | purchase | 0x142EB81F8 |
| 267 (0x10b) | `wooden_pickaxe` | Wooden Pickaxewood_axe | - | Tool | world | 0x142EB8258 |
| 268 (0x10c) | `wooden_axe` | Wooden Axewood_shovel | - | Tool | world | 0x142EB82B8 |
| 269 (0x10d) | `wooden_shovel` | Wooden Shovelwood_sword | - | Tool | world | 0x142EB8318 |
| 270 (0x10e) | `wooden_sword` | Wooden Sword | - | Tool | world | 0x142EB8378 |
| 271 (0x10f) | `stone_pickaxe` | Stone Pickaxe | - | Tool | world | 0x142EB83D8 |
| 272 (0x110) | `stone_axe` | Stone Axe | - | Tool | world | 0x142EB8438 |
| 273 (0x111) | `stone_shovel` | Stone Shovel | - | Tool | world | 0x142EB8498 |
| 274 (0x112) | `stone_sword` | Stone Sword | - | Tool | world | 0x142EB84F8 |
| 275 (0x113) | `iron_ingot` | Iron Ingot | - | None | craft,smelt,mine,loot | 0x142EB8558 |
| 276 (0x114) | `leather` | Leather | - | None | loot | 0x142EB85B8 |
| 277 (0x115) | `leather_helmet` | Leather Cap | Armor(0) | Armor | purchase | 0x142EB8618 |
| 278 (0x116) | `leather_chestplate` | Leather Tunic | Armor(1) | Armor | purchase | 0x142EB8678 |
| 279 (0x117) | `leather_leggings` | Leather Pants | Armor(2) | Armor | legacy | 0x142EB86D8 |
| 280 (0x118) | `leather_boots` | Leather Boots | Armor(3) | Armor | purchase | 0x142EB8738 |
| 281 (0x119) | `iron_helmet` | Iron Helmet | Armor(0) | Armor | craft | 0x142EB8798 |
| 282 (0x11a) | `iron_chestplate` | Iron Chestplate | Armor(1) | Armor | craft | 0x142EB87F8 |
| 283 (0x11b) | `iron_leggings` | Iron Leggings | Armor(2) | Armor | craft | 0x142EB8858 |
| 284 (0x11c) | `iron_boots` | Iron Boots | Armor(3) | Armor | craft | 0x142EB88B8 |
| 285 (0x11d) | `bone_ring` | Bone  | Accessory | Ring | legacy | 0x142EB8918 |
| 286 (0x11e) | `potion_healing` | ? | - | Potion | purchase,loot | 0x142EB8978 |
| 287 (0x11f) | `potion_regeneration` | ? | - | Potion | loot | 0x142EB89D8 |
| 288 (0x120) | `potion_swiftness` | ? | - | Potion | purchase,loot | 0x142EB8A38 |
| 289 (0x121) | `potion_leaping` | ? | - | Potion | loot | 0x142EB8A98 |
| 290 (0x122) | `potion_night_vision` | ? | - | Potion | purchase,loot | 0x142EB8AF8 |
| 291 (0x123) | `potion_strength` | ? | - | Potion | loot | 0x142EB8B58 |
| 292 (0x124) | `shield` | ? | WearShield | Shield | purchase,loot | 0x142EB8BB8 |
| 293 (0x125) | `wooden_hoe` | Wooden Hoe | - | Tool | world | 0x142EB8C18 |
| 294 (0x126) | `stone_hoe` | Stone Hoe | - | Tool | world | 0x142EB8C78 |
| 295 (0x127) | `wheat_seeds` | Wheat Seeds | - | Seeds | purchase,loot | 0x142EB8CD8 |
| 296 (0x128) | `wheat` | Wheat | - | None | purchase | 0x142EB8D38 |
| 297 (0x129) | `cape` | ? | Back | Cape | purchase,supporter,web | 0x142EB8D98 |
| 298 (0x12a) | `lantern` | ? | - | Lantern | legacy | 0x142EB8DF8 |
| 299 (0x12b) | `` | ? | - | None | legacy | 0x142EB8E58 |
| 300 (0x12c) | `gold_coin` | Gold Coin | - | None | loot,web | 0x142EB8EB8 |
| 301 (0x12d) | `old_coin_a` | ? | - | None | legacy | 0x142EB8F18 |
| 302 (0x12e) | `old_coin_b` | ? | - | None | legacy | 0x142EB8F78 |
| 303 (0x12f) | `old_coin_c` | ? | - | None | legacy | 0x142EB8FD8 |
| 304 (0x130) | `coin_pouch` | Coin Pouch | - | None | purchase | 0x142EB9038 |
| 305 (0x131) | `ring_of_magic` | Ring of Magic | Accessory | Ring | legacy | 0x142EB9098 |
| 306 (0x132) | `ring_of_healing` | Ring of Healing | Accessory | Ring | legacy | 0x142EB90F8 |
| 307 (0x133) | `speed_boots` | Speed Boots | Accessory | Armor | world | 0x142EB9158 |
| 308 (0x134) | `book_of_healing` | Book of Healingpotion_mana | - | Spell | legacy | 0x142EB91B8 |
| 309 (0x135) | `mana_potion` | Mana Potion | - | Mana | purchase | 0x142EB9218 |
| 310 (0x136) | `wand` | _basic | - | Spell | world | 0x142EB9278 |
| 311 (0x137) | `fire_wand` | Fire  | - | Spell | legacy | 0x142EB92D8 |
| 312 (0x138) | `ice_wand` | Ice  | - | Spell | legacy | 0x142EB9338 |
| 313 (0x139) | `` | ? | - | None | legacy | 0x142EB9398 |
| 314 (0x13a) | `` | ? | - | None | legacy | 0x142EB93F8 |
| 315 (0x13b) | `minecart` | ? | - | Minecart | craft,purchase | 0x142EB9458 |
| 316 (0x13c) | `flint_and_steel` | Flint and Steel | - | Igniter | craft,purchase | 0x142EB94B8 |
| 317 (0x13d) | `` | ? | - | None | legacy | 0x142EB9518 |
| 318 (0x13e) | `` | ? | - | None | legacy | 0x142EB9578 |
| 319 (0x13f) | `` | ? | - | None | legacy | 0x142EB95D8 |
| 320 (0x140) | `magma_crystal` | Magic Crystal | - | Block | purchase,mine | 0x142EB9638 |
| 321 (0x141) | `book` | ? | - | None | craft,purchase | 0x142EB9698 |
| 322 (0x142) | `written_book` | Written  | - | None | world | 0x142EB96F8 |
| 323 (0x143) | `retired_candle` | ? | - | None | legacy | 0x142EB9758 |
| 324 (0x144) | `tool_rack` | Tool RackArmor StandStone  | - | Prop | legacy | 0x142EB97B8 |
| 325 (0x145) | `armor_stand` | ? | - | Prop | craft | 0x142EB9818 |
| 326 (0x146) | `statue` | ? | - | Prop | craft | 0x142EB9878 |
| 327 (0x147) | `cushion` | _white | - | Prop | craft,purchase | 0x142EB98D8 |
| 328 (0x148) | `blue_cushion` | Blue  | - | Prop | purchase | 0x142EB9938 |
| 329 (0x149) | `green_cushion` | Green  | - | Prop | purchase | 0x142EB9998 |
| 330 (0x14a) | `cream_cushion` | Cream  | - | Prop | world | 0x142EB99F8 |
| 331 (0x14b) | `planter` | Planter | - | Prop | world | 0x142EB9A58 |
| 332 (0x14c) | `skybell` | Skybell | - | None | world | 0x142EB9AB8 |
| 333 (0x14d) | `watering_can` | Wate | - | None | craft,purchase | 0x142EB9B18 |
| 334 (0x14e) | `stone_furnace` | Furnace | - | Prop | craft | 0x142EB9B78 |
| 335 (0x14f) | `fishing_rod` | Fishing Rod | - | None | craft,purchase | 0x142EB9BD8 |
| 336 (0x150) | `heart_crystal` | Heart Crystal | - | None | world | 0x142EB9C38 |
| 337 (0x151) | `soul_crystal` | Soul Crystal | - | None | legacy | 0x142EB9C98 |
| 338 (0x152) | `` | ? | - | None | purchase | 0x142EB9CF8 |
| 339 (0x153) | `canvas` | Canvas | - | None | purchase | 0x142EB9D58 |
| 340 (0x154) | `canvas_2x1` | Wide  | - | None | purchase | 0x142EB9DB8 |
| 341 (0x155) | `canvas_1x2` | Tall  | - | None | purchase | 0x142EB9E18 |
| 342 (0x156) | `canvas_2x2` | Large  | - | None | purchase | 0x142EB9E78 |
| 343 (0x157) | `canvas_3x3` | Grand  | - | None | purchase | 0x142EB9ED8 |
| 344 (0x158) | `canvas_3x2` | Long  | - | None | world | 0x142EB9F38 |
| 345 (0x159) | `paper` | Paper | - | None | craft,purchase | 0x142EB9F98 |
| 346 (0x15a) | `camera` | Camera | - | None | world | 0x142EB9FF8 |
| 347 (0x15b) | `photo` | Photo | - | None | world | 0x142EBA058 |
| 348 (0x15c) | `map` | ? | - | None | world | 0x142EBA0B8 |
| 349 (0x15d) | `bucket` | Bucket | - | Bucket | craft,purchase | 0x142EBA118 |
| 350 (0x15e) | `water_bucket` | Bucket of Water | - | Bucket | world | 0x142EBA178 |
| 351 (0x15f) | `lava_bucket` | Bucket of Lava | - | Bucket | world | 0x142EBA1D8 |
| 352 (0x160) | `iron_pickaxe` | Iron Pickaxe | - | Tool | craft,purchase,supporter | 0x142EBA238 |
| 353 (0x161) | `iron_axe` | Iron Axe | - | Tool | craft | 0x142EBA298 |
| 354 (0x162) | `iron_shovel` | Iron Shovel | - | Tool | craft | 0x142EBA2F8 |
| 355 (0x163) | `iron_sword` | Iron Sword | - | Tool | craft,purchase | 0x142EBA358 |
| 356 (0x164) | `iron_hoe` | Iron Hoe | - | Tool | craft | 0x142EBA3B8 |
| 357 (0x165) | `` | ? | - | None | legacy | 0x142EBA418 |
| 358 (0x166) | `` | ? | - | None | legacy | 0x142EBA478 |
| 359 (0x167) | `` | ? | - | None | legacy | 0x142EBA4D8 |
| 360 (0x168) | `` | ? | - | None | legacy | 0x142EBA538 |
| 361 (0x169) | `` | ? | - | None | legacy | 0x142EBA598 |
| 362 (0x16a) | `` | ? | - | None | legacy | 0x142EBA5F8 |
| 363 (0x16b) | `` | ? | - | None | legacy | 0x142EBA658 |
| 364 (0x16c) | `` | ? | - | None | legacy | 0x142EBA6B8 |
| 365 (0x16d) | `` | ? | - | None | legacy | 0x142EBA718 |
| 366 (0x16e) | `` | ? | - | None | legacy | 0x142EBA778 |
| 367 (0x16f) | `` | ? | - | None | legacy | 0x142EBA7D8 |
| 368 (0x170) | `` | ? | - | None | legacy | 0x142EBA838 |
| 369 (0x171) | `` | ? | - | None | legacy | 0x142EBA898 |
| 370 (0x172) | `` | ? | - | None | legacy | 0x142EBA8F8 |
| 371 (0x173) | `` | ? | - | None | legacy | 0x142EBA958 |
| 372 (0x174) | `` | ? | - | None | legacy | 0x142EBA9B8 |
| 373 (0x175) | `` | ? | - | None | legacy | 0x142EBAA18 |
| 374 (0x176) | `` | ? | - | None | legacy | 0x142EBAA78 |
| 375 (0x177) | `` | ? | - | None | legacy | 0x142EBAAD8 |
| 376 (0x178) | `` | ? | - | None | legacy | 0x142EBAB38 |
| 377 (0x179) | `` | ? | - | None | legacy | 0x142EBAB98 |
| 378 (0x17a) | `` | ? | - | None | legacy | 0x142EBABF8 |
| 379 (0x17b) | `` | ? | - | None | legacy | 0x142EBAC58 |
| 380 (0x17c) | `` | ? | - | None | legacy | 0x142EBACB8 |
| 381 (0x17d) | `` | ? | - | None | legacy | 0x142EBAD18 |
| 382 (0x17e) | `` | ? | - | None | legacy | 0x142EBAD78 |
| 383 (0x17f) | `` | ? | - | None | legacy | 0x142EBADD8 |
| 384 (0x180) | `` | ? | - | None | legacy | 0x142EBAE38 |
| 385 (0x181) | `` | ? | - | None | legacy | 0x142EBAE98 |
| 386 (0x182) | `` | ? | - | None | legacy | 0x142EBAEF8 |
| 387 (0x183) | `sulfur` | ? | - | None | mine | 0x142EBAF58 |
| 388 (0x184) | `` | ? | - | None | legacy | 0x142EBAFB8 |
| 389 (0x185) | `` | ? | - | None | legacy | 0x142EBB018 |
| 390 (0x186) | `` | ? | - | None | legacy | 0x142EBB078 |
| 391 (0x187) | `` | ? | - | None | legacy | 0x142EBB0D8 |
| 392 (0x188) | `` | ? | - | None | legacy | 0x142EBB138 |
| 393 (0x189) | `` | ? | - | None | legacy | 0x142EBB198 |
| 394 (0x18a) | `` | ? | - | None | legacy | 0x142EBB1F8 |
| 395 (0x18b) | `` | ? | - | None | legacy | 0x142EBB258 |
| 396 (0x18c) | `` | ? | - | None | legacy | 0x142EBB2B8 |
| 397 (0x18d) | `` | ? | - | None | legacy | 0x142EBB318 |
| 398 (0x18e) | `` | ? | - | None | legacy | 0x142EBB378 |
| 399 (0x18f) | `` | ? | - | None | legacy | 0x142EBB3D8 |
| 400 (0x190) | `` | ? | - | None | legacy | 0x142EBB438 |
| 401 (0x191) | `` | ? | - | None | legacy | 0x142EBB498 |
| 402 (0x192) | `` | ? | - | None | legacy | 0x142EBB4F8 |
| 403 (0x193) | `` | ? | - | None | legacy | 0x142EBB558 |
| 404 (0x194) | `` | ? | - | None | legacy | 0x142EBB5B8 |
| 405 (0x195) | `` | ? | - | None | legacy | 0x142EBB618 |
| 406 (0x196) | `` | ? | - | None | legacy | 0x142EBB678 |
| 407 (0x197) | `` | ? | - | None | legacy | 0x142EBB6D8 |
| 408 (0x198) | `` | ? | - | None | legacy | 0x142EBB738 |
| 409 (0x199) | `` | ? | - | None | legacy | 0x142EBB798 |
| 410 (0x19a) | `` | ? | - | None | legacy | 0x142EBB7F8 |
| 411 (0x19b) | `` | ? | - | None | legacy | 0x142EBB858 |
| 412 (0x19c) | `` | ? | - | None | legacy | 0x142EBB8B8 |
| 413 (0x19d) | `` | ? | - | None | legacy | 0x142EBB918 |
| 414 (0x19e) | `` | ? | - | None | legacy | 0x142EBB978 |
| 415 (0x19f) | `` | ? | - | None | legacy | 0x142EBB9D8 |
| 416 (0x1a0) | `` | ? | - | None | legacy | 0x142EBBA38 |
| 417 (0x1a1) | `` | ? | - | None | legacy | 0x142EBBA98 |
| 418 (0x1a2) | `` | ? | - | None | legacy | 0x142EBBAF8 |
| 419 (0x1a3) | `` | ? | - | None | legacy | 0x142EBBB58 |
| 420 (0x1a4) | `` | ? | - | None | legacy | 0x142EBBBB8 |
| 421 (0x1a5) | `` | ? | - | None | legacy | 0x142EBBC18 |
| 422 (0x1a6) | `` | ? | - | None | legacy | 0x142EBBC78 |
| 423 (0x1a7) | `` | ? | - | None | legacy | 0x142EBBCD8 |
| 424 (0x1a8) | `` | ? | - | None | legacy | 0x142EBBD38 |
| 425 (0x1a9) | `` | ? | - | None | legacy | 0x142EBBD98 |
| 426 (0x1aa) | `` | ? | - | None | legacy | 0x142EBBDF8 |
| 427 (0x1ab) | `` | ? | - | None | legacy | 0x142EBBE58 |
| 428 (0x1ac) | `` | ? | - | None | legacy | 0x142EBBEB8 |
| 429 (0x1ad) | `` | ? | - | None | legacy | 0x142EBBF18 |
| 430 (0x1ae) | `` | ? | - | None | legacy | 0x142EBBF78 |
| 431 (0x1af) | `` | ? | - | None | legacy | 0x142EBBFD8 |
| 432 (0x1b0) | `` | ? | - | None | legacy | 0x142EBC038 |
| 433 (0x1b1) | `` | ? | - | None | legacy | 0x142EBC098 |
| 434 (0x1b2) | `` | ? | - | None | legacy | 0x142EBC0F8 |
| 435 (0x1b3) | `` | ? | - | None | legacy | 0x142EBC158 |
| 436 (0x1b4) | `` | ? | - | None | legacy | 0x142EBC1B8 |
| 437 (0x1b5) | `` | ? | - | None | legacy | 0x142EBC218 |
| 438 (0x1b6) | `` | ? | - | None | legacy | 0x142EBC278 |
| 439 (0x1b7) | `` | ? | - | None | legacy | 0x142EBC2D8 |
| 440 (0x1b8) | `` | ? | - | None | world | 0x142EBC338 |
| 441 (0x1b9) | `gold_ingot` | ? | - | None | craft,smelt,mine | 0x142EBC398 |
| 442 (0x1ba) | `copper_ingot` | Copper Ingotingot_copper | - | None | craft,smelt,mine | 0x142EBC3F8 |
| 443 (0x1bb) | `` | ? | - | None | legacy | 0x142EBC458 |
| 444 (0x1bc) | `` | ? | - | None | legacy | 0x142EBC4B8 |
| 445 (0x1bd) | `` | ? | - | None | legacy | 0x142EBC518 |
| 446 (0x1be) | `` | ? | - | None | legacy | 0x142EBC578 |
| 447 (0x1bf) | `` | ? | - | None | legacy | 0x142EBC5D8 |
| 448 (0x1c0) | `` | ? | - | None | legacy | 0x142EBC638 |
| 449 (0x1c1) | `` | ? | - | None | legacy | 0x142EBC698 |
| 450 (0x1c2) | `` | ? | - | None | legacy | 0x142EBC6F8 |
| 451 (0x1c3) | `` | ? | - | None | legacy | 0x142EBC758 |
| 452 (0x1c4) | `` | ? | - | None | legacy | 0x142EBC7B8 |
| 453 (0x1c5) | `` | ? | - | None | legacy | 0x142EBC818 |
| 454 (0x1c6) | `` | ? | - | None | legacy | 0x142EBC878 |
| 455 (0x1c7) | `` | ? | - | None | legacy | 0x142EBC8D8 |
| 456 (0x1c8) | `` | ? | - | None | legacy | 0x142EBC938 |
| 457 (0x1c9) | `` | ? | - | None | legacy | 0x142EBC998 |
| 458 (0x1ca) | `` | ? | - | None | legacy | 0x142EBC9F8 |
| 459 (0x1cb) | `` | ? | - | None | legacy | 0x142EBCA58 |
| 460 (0x1cc) | `` | ? | - | None | legacy | 0x142EBCAB8 |
| 461 (0x1cd) | `` | ? | - | None | legacy | 0x142EBCB18 |
| 462 (0x1ce) | `` | ? | - | None | legacy | 0x142EBCB78 |
| 463 (0x1cf) | `` | ? | - | None | legacy | 0x142EBCBD8 |
| 464 (0x1d0) | `` | ? | - | None | legacy | 0x142EBCC38 |
| 465 (0x1d1) | `` | ? | - | None | legacy | 0x142EBCC98 |
| 466 (0x1d2) | `` | ? | - | None | legacy | 0x142EBCCF8 |
| 467 (0x1d3) | `` | ? | - | None | legacy | 0x142EBCD58 |
| 468 (0x1d4) | `` | ? | - | None | legacy | 0x142EBCDB8 |
| 469 (0x1d5) | `` | ? | - | None | legacy | 0x142EBCE18 |
| 470 (0x1d6) | `` | ? | - | None | legacy | 0x142EBCE78 |
| 471 (0x1d7) | `` | ? | - | None | legacy | 0x142EBCED8 |
| 472 (0x1d8) | `` | ? | - | None | legacy | 0x142EBCF38 |
| 473 (0x1d9) | `` | ? | - | None | legacy | 0x142EBCF98 |
| 474 (0x1da) | `` | ? | - | None | legacy | 0x142EBCFF8 |
| 475 (0x1db) | `` | ? | - | None | legacy | 0x142EBD058 |
| 476 (0x1dc) | `` | ? | - | None | legacy | 0x142EBD0B8 |
| 477 (0x1dd) | `` | ? | - | None | legacy | 0x142EBD118 |
| 478 (0x1de) | `` | ? | - | None | legacy | 0x142EBD178 |
| 479 (0x1df) | `` | ? | - | None | legacy | 0x142EBD1D8 |
| 480 (0x1e0) | `` | ? | - | None | legacy | 0x142EBD238 |
| 481 (0x1e1) | `` | ? | - | None | legacy | 0x142EBD298 |
| 482 (0x1e2) | `` | ? | - | None | legacy | 0x142EBD2F8 |
| 483 (0x1e3) | `` | ? | - | None | legacy | 0x142EBD358 |
| 484 (0x1e4) | `` | ? | - | None | legacy | 0x142EBD3B8 |
| 485 (0x1e5) | `` | ? | - | None | legacy | 0x142EBD418 |
| 486 (0x1e6) | `` | ? | - | None | legacy | 0x142EBD478 |
| 487 (0x1e7) | `` | ? | - | None | legacy | 0x142EBD4D8 |
| 488 (0x1e8) | `jelly` | ? | - | Food | purchase,loot | 0x142EBD538 |
| 489 (0x1e9) | `fire_jelly` | Fire  | - | Food | loot | 0x142EBD598 |
| 490 (0x1ea) | `magic_key` | Magic Key | - | None | purchase | 0x142EBD5F8 |
| 491 (0x1eb) | `genie_bottle` | Dimensional Bottle | - | None | purchase | 0x142EBD658 |
| 492 (0x1ec) | `genie_bottle_full` | ? | - | None | world | 0x142EBD6B8 |
| 493 (0x1ed) | `grass_seeds` | Grass Seeds | - | Seeds | purchase | 0x142EBD718 |
| 494 (0x1ee) | `old_book` | Old  | - | None | legacy | 0x142EBD778 |
| 495 (0x1ef) | `heros_shield` | Hero's  | WearShield | Shield | world | 0x142EBD7D8 |
| 496 (0x1f0) | `fairy_in_a_bottle` | Fairy in a Bottle | Accessory | None | world | 0x142EBD838 |
| 497 (0x1f1) | `magic_dye` | Magic Dye | - | None | world | 0x142EBD898 |
| 498 (0x1f2) | `sugar` | SugarWind Chime | - | Food | legacy | 0x142EBD8F8 |
| 499 (0x1f3) | `wind_chime` | ? | - | Prop | legacy | 0x142EBD958 |
| 500 (0x1f4) | `magic_mirror` | Magic Mirror | - | None | purchase | 0x142EBD9B8 |
| 501 (0x1f5) | `sporecap` | ? | - | Block | world | 0x142EBDA18 |
| 502 (0x1f6) | `chocolate_bar` | Chocolate Bar | - | Food | loot | 0x142EBDA78 |
| 503 (0x1f7) | `neon_red` | Red Neon Light | - | Block | legacy | 0x142EBDAD8 |
| 504 (0x1f8) | `neon_green` | Green Neon Light | - | Block | legacy | 0x142EBDB38 |
| 505 (0x1f9) | `neon_blue` | Blue Neon Light | - | Block | legacy | 0x142EBDB98 |
| 506 (0x1fa) | `neon_purple` | Purple Neon Light | - | Block | legacy | 0x142EBDBF8 |
| 507 (0x1fb) | `lamp` | Lamp | - | Block | craft | 0x142EBDC58 |
| 508 (0x1fc) | `lamp_red` | Red  | - | Block | legacy | 0x142EBDCB8 |
| 509 (0x1fd) | `lamp_green` | Green  | - | Block | legacy | 0x142EBDD18 |
| 510 (0x1fe) | `lamp_blue` | Blue  | - | Block | legacy | 0x142EBDD78 |
| 511 (0x1ff) | `lamp_purple` | ? | - | Block | legacy | 0x142EBDDD8 |
| 512 (0x200) | `red_torch` | ? | - | Block | mine | 0x142EBDE38 |
| 513 (0x201) | `green_torch` | ? | - | Block | mine | 0x142EBDE98 |
| 514 (0x202) | `blue_torch` | ? | - | Block | mine | 0x142EBDEF8 |
| 515 (0x203) | `purple_torch` | ? | - | Block | mine | 0x142EBDF58 |
| 516 (0x204) | `light_gray_pouch` | ? | - | Block | world | 0x142EBDFB8 |
| 517 (0x205) | `gray_pouch` | ? | - | Block | world | 0x142EBE018 |
| 518 (0x206) | `black_pouch` | ? | - | Block | world | 0x142EBE078 |
| 519 (0x207) | `brown_pouch` | ? | - | Block | world | 0x142EBE0D8 |
| 520 (0x208) | `red_pouch` | ? | - | Block | world | 0x142EBE138 |
| 521 (0x209) | `orange_pouch` | ? | - | Block | world | 0x142EBE198 |
| 522 (0x20a) | `yellow_pouch` | ? | - | Block | world | 0x142EBE1F8 |
| 523 (0x20b) | `lime_pouch` | ? | - | Block | world | 0x142EBE258 |
| 524 (0x20c) | `green_pouch` | ? | - | Block | world | 0x142EBE2B8 |
| 525 (0x20d) | `cyan_pouch` | ? | - | Block | world | 0x142EBE318 |
| 526 (0x20e) | `light_blue_pouch` | ? | - | Block | world | 0x142EBE378 |
| 527 (0x20f) | `blue_pouch` | ? | - | Block | world | 0x142EBE3D8 |
| 528 (0x210) | `purple_pouch` | ? | - | Block | world | 0x142EBE438 |
| 529 (0x211) | `magenta_pouch` | ? | - | Block | world | 0x142EBE498 |
| 530 (0x212) | `pink_pouch` | ? | - | Block | world | 0x142EBE4F8 |
| 531 (0x213) | `` | ? | - | Block | mine | 0x142EBE558 |
| 532 (0x214) | `` | ? | - | Block | mine | 0x142EBE5B8 |
| 533 (0x215) | `` | ? | - | Block | mine | 0x142EBE618 |
| 534 (0x216) | `` | ? | - | Block | mine | 0x142EBE678 |
| 535 (0x217) | `` | ? | - | Block | mine | 0x142EBE6D8 |
| 536 (0x218) | `` | ? | - | Block | mine | 0x142EBE738 |
| 537 (0x219) | `` | ? | - | Block | mine | 0x142EBE798 |
| 538 (0x21a) | `` | ? | - | Block | mine | 0x142EBE7F8 |
| 539 (0x21b) | `` | ? | - | Block | mine | 0x142EBE858 |
| 540 (0x21c) | `` | ? | - | Block | mine | 0x142EBE8B8 |
| 541 (0x21d) | `` | ? | - | Block | mine | 0x142EBE918 |
| 542 (0x21e) | `` | ? | - | Block | mine | 0x142EBE978 |
| 543 (0x21f) | `` | ? | - | Block | mine | 0x142EBE9D8 |
| 544 (0x220) | `` | ? | - | Block | legacy | 0x142EBEA38 |
| 545 (0x221) | `` | ? | - | Block | mine | 0x142EBEA98 |
| 546 (0x222) | `` | ? | - | Block | legacy | 0x142EBEAF8 |
| 547 (0x223) | `` | ? | - | Block | legacy | 0x142EBEB58 |
| 548 (0x224) | `` | ? | - | Block | legacy | 0x142EBEBB8 |
| 549 (0x225) | `` | ? | - | Block | legacy | 0x142EBEC18 |
| 550 (0x226) | `pink_torch` | ? | - | Block | mine | 0x142EBEC78 |
| 551 (0x227) | `orange_torch` | ? | - | Block | mine | 0x142EBECD8 |
| 552 (0x228) | `cyan_torch` | ? | - | Block | mine | 0x142EBED38 |
| 553 (0x229) | `empty_bottle` | Empty Bottle | - | None | craft | 0x142EBED98 |
| 554 (0x22a) | `dungeon_map` | Dungeon  | - | None | world | 0x142EBEDF8 |
| 555 (0x22b) | `small_key` | Small Key | - | None | world | 0x142EBEE58 |
| 556 (0x22c) | `big_key` | Master Keymagma_dust | - | None | world | 0x142EBEEB8 |
| 557 (0x22d) | `retired_557` | ? | - | None | legacy | 0x142EBEF18 |
| 558 (0x22e) | `red_shell` | Red Shell | Armor(0) | Armor | world | 0x142EBEF78 |
| 559 (0x22f) | `green_shell` | Green Shell | Armor(0) | Armor | world | 0x142EBEFD8 |
| 560 (0x230) | `spike` | Spike | - | None | world | 0x142EBF038 |
| 561 (0x231) | `retired_red_shell_cart` | ? | - | None | legacy | 0x142EBF098 |
| 562 (0x232) | `retired_green_shell_cart` | ? | - | None | legacy | 0x142EBF0F8 |
| 563 (0x233) | `burnt_log` | Burnt Log | - | Block | legacy | 0x142EBF158 |
| 564 (0x234) | `ash_block` | Ash Block | - | Block | world,mine | 0x142EBF1B8 |
| 565 (0x235) | `ash_pile` | Ash Pile | - | Block | world | 0x142EBF218 |
| 566 (0x236) | `bomb` | BombGolem  | - | None | legacy | 0x142EBF278 |
| 567 (0x237) | `golem_shield` | ? | WearShield | Shield | world | 0x142EBF2D8 |
| 568 (0x238) | `mana_crystal` | ? | - | None | purchase | 0x142EBF338 |
| 569 (0x239) | `magical_pencil` | Magical Pencil | - | None | purchase,quest | 0x142EBF398 |
| 570 (0x23a) | `gold_chest` | Gold Chest | - | Block | mine | 0x142EBF3F8 |
| 571 (0x23b) | `trophy_gold` | Gold Trophy | - | Prop | supporter | 0x142EBF458 |
| 572 (0x23c) | `trophy_silver` | Silver Trophy | - | Prop | world | 0x142EBF4B8 |
| 573 (0x23d) | `trophy_copper` | Copper Trophy | - | Prop | world | 0x142EBF518 |
| 574 (0x23e) | `poppy` | ? | - | Block | legacy | 0x142EBF578 |
| 575 (0x23f) | `emberspire` | ? | - | Block | legacy | 0x142EBF5D8 |
| 576 (0x240) | `mintfrost` | ? | - | Block | legacy | 0x142EBF638 |
| 577 (0x241) | `velvet_spur` | ? | - | Block | legacy | 0x142EBF698 |
| 578 (0x242) | `flower` | ? | - | Block | world | 0x142EBF6F8 |
| 579 (0x243) | `oasis_crown` | ? | - | Block | legacy | 0x142EBF758 |
| 580 (0x244) | `meadow_freckles` | ? | - | Block | legacy | 0x142EBF7B8 |
| 581 (0x245) | `duskcap` | ? | - | Block | legacy | 0x142EBF818 |
| 582 (0x246) | `ambercap` | ? | - | Block | legacy | 0x142EBF878 |
| 583 (0x247) | `peachplume` | ? | - | Block | legacy | 0x142EBF8D8 |
| 584 (0x248) | `butter_ruffle` | ? | - | Block | legacy | 0x142EBF938 |
| 585 (0x249) | `nightbriar` | ? | - | Block | legacy | 0x142EBF998 |
| 586 (0x24a) | `sunflower` | ? | - | Block | world | 0x142EBF9F8 |
| 587 (0x24b) | `spikes` | ? | - | Block | craft | 0x142EBFA58 |
| 588 (0x24c) | `iron_bars` | Iron Bars | - | Block | legacy | 0x142EBFAB8 |
| 589 (0x24d) | `retired_chain` | ? | - | None | legacy | 0x142EBFB18 |
| 590 (0x24e) | `ladder` | RopeSkull on a Stake | - | Block | loot | 0x142EBFB78 |
| 591 (0x24f) | `skull_post` | ? | - | Block | legacy | 0x142EBFBD8 |
| 592 (0x250) | `explosive_barrel` | Explosive Barrel | - | Block | craft | 0x142EBFC38 |
| 593 (0x251) | `` | ? | - | None | legacy | 0x142EBFC98 |
| 594 (0x252) | `unlit_lantern` | Unlit  | - | Block | legacy | 0x142EBFCF8 |
| 595 (0x253) | `purple_maple_log` | Maple Log | - | Block | mine | 0x142EBFD58 |
| 596 (0x254) | `moss_block` | Moss Block | - | Block | world,mine | 0x142EBFDB8 |
| 597 (0x255) | `ring` |  Can | Accessory | Ring | world | 0x142EBFE18 |
| 598 (0x256) | `world_trim` | World Trim | - | Trim | world | 0x142EBFE78 |
| 599 (0x257) | `flint` | Flint | - | None | world | 0x142EBFED8 |
| 600 (0x258) | `crude_pickaxe` | Crude Pickaxe | - | Tool | craft,purchase | 0x142EBFF38 |
| 601 (0x259) | `crude_axe` | Crude Axe | - | Tool | craft,purchase | 0x142EBFF98 |
| 602 (0x25a) | `bone_pickaxe` | Bone Pickaxe | - | Tool | craft,purchase | 0x142EBFFF8 |
| 603 (0x25b) | `bone_axe` | Bone Axe | - | Tool | craft,purchase,loot | 0x142EC0058 |
| 604 (0x25c) | `copper_pickaxe` | Copper Pickaxe | - | Tool | craft | 0x142EC00B8 |
| 605 (0x25d) | `copper_axe` | Copper Axe | - | Tool | craft | 0x142EC0118 |
| 606 (0x25e) | `copper_shovel` | Copper Shovel | - | Tool | craft | 0x142EC0178 |
| 607 (0x25f) | `copper_sword` | Copper Sword | - | Tool | craft | 0x142EC01D8 |
| 608 (0x260) | `copper_hoe` | Copper Hoe | - | Tool | craft | 0x142EC0238 |
| 609 (0x261) | `wooden_sign` | Wooden Sign | - | Prop | craft | 0x142EC0298 |
| 610 (0x262) | `water_jelly` | Water  | - | Food | loot | 0x142EC02F8 |
| 611 (0x263) | `player_head` | Player Head | Armor(0) | None | world | 0x142EC0358 |
| 612 (0x264) | `dungeon_chart` | Dungeon Chart | - | None | purchase | 0x142EC03B8 |
| 613 (0x265) | `string` | St | - | None | loot | 0x142EC0418 |
| 614 (0x266) | `reed` | Reed | - | Block | world | 0x142EC0478 |
| 615 (0x267) | `canvas_2x3` | Tall  | - | None | world | 0x142EC04D8 |
| 616 (0x268) | `canvas_1x3` | Tall  | - | None | world | 0x142EC0538 |
| 617 (0x269) | `cauldron` | ? | - | Block | craft,mine | 0x142EC0598 |
| 618 (0x26a) | `potion_fire_resistance` | ? | - | Potion | world | 0x142EC05F8 |
| 619 (0x26b) | `potion_water_breathing` | ? | - | Potion | world | 0x142EC0658 |
| 620 (0x26c) | `potion_poison` | ? | - | Potion | world | 0x142EC06B8 |
| 621 (0x26d) | `potion_resistance` | ? | - | Potion | world | 0x142EC0718 |
| 622 (0x26e) | `potion_slow_fall` | ? | - | Potion | world | 0x142EC0778 |
| 623 (0x26f) | `message_bottle` | Message in a Bottle | - | None | world | 0x142EC07D8 |
| 624 (0x270) | `snowball` | Snowball | - | None | world | 0x142EC0838 |
| 625 (0x271) | `magic_dust` | Magic Dust | - | Block | craft,loot | 0x142EC0898 |
| 626 (0x272) | `maple_planks` | Maple Planks | - | Block | craft,mine | 0x142EC08F8 |
| 627 (0x273) | `redwood_planks` | Redwood Planks | - | Block | craft,mine | 0x142EC0958 |
| 628 (0x274) | `mangrove_planks` | Mangrove Planks | - | Block | craft,mine | 0x142EC09B8 |
| 629 (0x275) | `pine_sapling` | Pine Sapling | - | Block | world | 0x142EC0A18 |
| 630 (0x276) | `redwood_sapling` | Redwood Sapling | - | Block | world | 0x142EC0A78 |
| 631 (0x277) | `mangrove_sapling` | Mangrove Sapling | - | Block | world | 0x142EC0AD8 |
| 632 (0x278) | `santa_hat` | ? | Armor(0) | None | world | 0x142EC0B38 |
| 633 (0x279) | `reindeer_antlers` | ? | Armor(0) | None | world | 0x142EC0B98 |
| 634 (0x27a) | `christmas_jumper` | ? | Armor(1) | None | world | 0x142EC0BF8 |
| 635 (0x27b) | `elf_boots` | ? | Armor(3) | None | world | 0x142EC0C58 |
| 636 (0x27c) | `candy_cane_pickaxe` | ? | - | None | world | 0x142EC0CB8 |
| 637 (0x27d) | `` | ? | - | None | legacy | 0x142EC0D18 |
| 638 (0x27e) | `wizard_hat` | ? | Armor(0) | None | world | 0x142EC0D78 |
| 639 (0x27f) | `snowman_hat` | ? | Armor(0) | None | world | 0x142EC0DD8 |
| 640 (0x280) | `snowman_scarf` | ? | Armor(0) | None | world | 0x142EC0E38 |
| 641 (0x281) | `snow_head` | ? | Armor(0) | None | world | 0x142EC0E98 |
| 642 (0x282) | `snow_body` | ? | Armor(1) | None | world | 0x142EC0EF8 |
| 643 (0x283) | `snow_boots` | ? | Armor(3) | None | world | 0x142EC0F58 |
| 644 (0x284) | `christmas_bed` | _icon | - | Block | world | 0x142EC0FB8 |
| 645 (0x285) | `christmas_tree` | Christmas Tree | - | Prop | world | 0x142EC1018 |
| 646 (0x286) | `village_chart` | Village Chart | - | None | world | 0x142EC1078 |
| 647 (0x287) | `soul` | Soul | - | None | loot | 0x142EC10D8 |
| 648 (0x288) | `dark_soul` | Dark  | - | None | loot | 0x142EC1138 |
| 649 (0x289) | `eyeball` | Eyeball | - | None | world | 0x142EC1198 |
| 650 (0x28a) | `gold_rail` | Gold Magnetic Rail | - | Block | craft | 0x142EC11F8 |
| 651 (0x28b) | `gold_cart` | Gold  | - | Minecart | legacy | 0x142EC1258 |
| 652 (0x28c) | `boost_rail` | Booster Rail | - | Block | legacy | 0x142EC12B8 |
| 653 (0x28d) | `gold_plate` | Gold Pressure Plate | - | Block | world | 0x142EC1318 |
| 654 (0x28e) | `furnace` | Copper  | - | Prop | craft | 0x142EC1378 |
| 655 (0x28f) | `creative_battery` | Creative Steam Tank | - | Block | world | 0x142EC13D8 |
| 656 (0x290) | `retired_656` | ? | - | None | legacy | 0x142EC1438 |
| 657 (0x291) | `retired_657` | ? | - | None | legacy | 0x142EC1498 |
| 658 (0x292) | `engine` | Magnetic  | - | Block | craft | 0x142EC14F8 |
| 659 (0x293) | `retired_659` | ? | - | None | legacy | 0x142EC1558 |
| 660 (0x294) | `core` | Magnetic Steel  | - | Block | craft | 0x142EC15B8 |
| 661 (0x295) | `steel_magnet` | Magnetic Steel Magnet | - | Block | legacy | 0x142EC1618 |
| 662 (0x296) | `steel_field` | Magnetic Steel Field Block | - | Block | craft | 0x142EC1678 |
| 663 (0x297) | `conveyor_belt` | Conveyor Belt | - | Block | craft | 0x142EC16D8 |
| 664 (0x298) | `steel_machine` | Magnetic Steel Machine | - | Block | craft | 0x142EC1738 |
| 665 (0x299) | `steel_crusher` | Magnetic Steel Crusher | - | Block | craft | 0x142EC1798 |
| 666 (0x29a) | `steel_assembler` | Magnetic Steel Assembler | - | Block | craft | 0x142EC17F8 |
| 667 (0x29b) | `steel_furnace` | Magnetic Steel  | - | Prop | legacy | 0x142EC1858 |
| 668 (0x29c) | `iron_plate` | Iron Pressure Plate | - | Block | legacy | 0x142EC18B8 |
| 669 (0x29d) | `magnetic_generator` | Magnetic Generator | - | Block | craft | 0x142EC1918 |
| 670 (0x29e) | `retired_670` | ? | - | None | legacy | 0x142EC1978 |
| 671 (0x29f) | `copper_wrench` | Copper Wrench | - | None | craft | 0x142EC19D8 |
| 672 (0x2a0) | `balloons` | Balloon Bundle | Accessory | None | world | 0x142EC1A38 |
| 673 (0x2a1) | `knight_head` | ? | Armor(0) | Prop | world | 0x142EC1A98 |
| 674 (0x2a2) | `gear_gem` | Common Gem | - | None | world | 0x142EC1AF8 |
| 675 (0x2a3) | `trap_plate` | Trap Plate | - | Block | craft | 0x142EC1B58 |
| 676 (0x2a4) | `retired_676` | ? | - | None | legacy | 0x142EC1BB8 |
| 677 (0x2a5) | `spawner` | Spawner | - | Block | world | 0x142EC1C18 |
| 678 (0x2a6) | `mage_wand` | Mage  | - | Spell | world | 0x142EC1C78 |
| 679 (0x2a7) | `eyeball_arrow` | ? | - | None | legacy | 0x142EC1CD8 |
| 680 (0x2a8) | `silver_sardine` | Silver Sardine | - | None | world | 0x142EC1D38 |
| 681 (0x2a9) | `blue_mackerel` | Blue Mackerel | - | None | world | 0x142EC1D98 |
| 682 (0x2aa) | `kelp_cod` | Kelp Cod | - | None | world | 0x142EC1DF8 |
| 683 (0x2ab) | `sunfin_tuna` | Sunfin Tuna | - | None | world | 0x142EC1E58 |
| 684 (0x2ac) | `coral_snapper` | Coral Snapper | - | None | world | 0x142EC1EB8 |
| 685 (0x2ad) | `river_perch` | River Perch | - | None | world | 0x142EC1F18 |
| 686 (0x2ae) | `brook_trout` | Brook Trout | - | None | world | 0x142EC1F78 |
| 687 (0x2af) | `golden_carp` | Golden Carp | - | None | world | 0x142EC1FD8 |
| 688 (0x2b0) | `whisker_catfish` | Whisker Catfish | - | None | world | 0x142EC2038 |
| 689 (0x2b1) | `reed_minnow` | Reed Minnow | - | None | world | 0x142EC2098 |
| 690 (0x2b2) | `mangrove_goby` | Mangrove Goby | - | None | world | 0x142EC20F8 |
| 691 (0x2b3) | `moss_guppy` | Moss Guppy | - | None | world | 0x142EC2158 |
| 692 (0x2b4) | `lily_gourami` | Lily Gourami | - | None | world | 0x142EC21B8 |
| 693 (0x2b5) | `frost_char` | Frost Char | - | None | world | 0x142EC2218 |
| 694 (0x2b6) | `snowwhite_dace` | Snowwhite Dace | - | None | world | 0x142EC2278 |
| 695 (0x2b7) | `oasis_pupfish` | Oasis Pupfish | - | None | world | 0x142EC22D8 |
| 696 (0x2b8) | `sandstripe_loach` | Sandstripe Loach | - | None | world | 0x142EC2338 |
| 697 (0x2b9) | `redwood_salmon` | Redwood Salmon | - | None | world | 0x142EC2398 |
| 698 (0x2ba) | `maple_darter` | Maple Darter | - | None | world | 0x142EC23F8 |
| 699 (0x2bb) | `ember_koi` | Ember Koi | - | None | world | 0x142EC2458 |
| 700 (0x2bc) | `ash_eel` | Ash Eel | - | None | world | 0x142EC24B8 |
| 701 (0x2bd) | `obsidian_grouper` | Obsidian Grouper | - | None | world | 0x142EC2518 |
| 702 (0x2be) | `cinder_bonefish` | Cinder  | - | None | world | 0x142EC2578 |
| 703 (0x2bf) | `cloudray` | Cloudray | - | None | world | 0x142EC25D8 |
| 704 (0x2c0) | `inkscale` | Inkscale | - | None | world | 0x142EC2638 |
| 705 (0x2c1) | `fishing_crate` | Common Fishing Crate | - | Block | world | 0x142EC2698 |
| 706 (0x2c2) | `uncommon_fishing_crate` | Uncommon Fishing Crate | - | Block | world | 0x142EC26F8 |
| 707 (0x2c3) | `rare_fishing_crate` | Rare Fishing Crate | - | Block | world | 0x142EC2758 |
| 708 (0x2c4) | `epic_fishing_crate` | Epic Fishing Crate | - | Block | world | 0x142EC27B8 |
| 709 (0x2c5) | `legendary_fishing_crate` | Legendary Fishing Crate | - | Block | world | 0x142EC2818 |
| 710 (0x2c6) | `green_jelly_bucket` | Bucket of Green  | - | Bucket | world | 0x142EC2878 |
| 711 (0x2c7) | `blue_jelly_bucket` | Bucket of Blue  | - | Bucket | world | 0x142EC28D8 |
| 712 (0x2c8) | `fire_jelly_bucket` | Bucket of Fire  | - | Bucket | world | 0x142EC2938 |
| 713 (0x2c9) | `fishing_bait` | Fishing Bait | - | None | world | 0x142EC2998 |
| 714 (0x2ca) | `moon_jellyfish` | Moon  | - | None | world | 0x142EC29F8 |
| 715 (0x2cb) | `blackfin_tuna` | Blackfin Tuna | - | None | world | 0x142EC2A58 |
| 716 (0x2cc) | `silver_anchovy` | Silver Anchovy | - | None | world | 0x142EC2AB8 |
| 717 (0x2cd) | `speckled_bream` | Speckled Bream | - | None | world | 0x142EC2B18 |
| 718 (0x2ce) | `sunny_bluegill` | Sunny Bluegill | - | None | world | 0x142EC2B78 |
| 719 (0x2cf) | `rootfin_mullet` | Rootfin Mullet | - | None | world | 0x142EC2BD8 |
| 720 (0x2d0) | `glass_goby` | Glass Goby | - | None | world | 0x142EC2C38 |
| 721 (0x2d1) | `icebound_pike` | Icebound Pike | - | None | world | 0x142EC2C98 |
| 722 (0x2d2) | `snowcap_whitefish` | Snowcap Whitefish | - | None | world | 0x142EC2CF8 |
| 723 (0x2d3) | `dune_killifish` | Dune Killifish | - | None | world | 0x142EC2D58 |
| 724 (0x2d4) | `fern_smelt` | Fern Smelt | - | None | world | 0x142EC2DB8 |
| 725 (0x2d5) | `sulfur_skate` | Sulfur Skate | - | None | world | 0x142EC2E18 |
| 726 (0x2d6) | `molten_bream` | Molten Bream | - | None | world | 0x142EC2E78 |
| 727 (0x2d7) | `basalt_lamprey` | Basalt  | - | None | world | 0x142EC2ED8 |
| 728 (0x2d8) | `caldera_sturgeon` | Caldera Sturgeon | - | None | world | 0x142EC2F38 |
| 729 (0x2d9) | `furnace_angler` | Furnace Angler | - | None | world | 0x142EC2F98 |
| 730 (0x2da) | `sootscale_gar` | Sootscale Gar | - | None | world | 0x142EC2FF8 |
| 731 (0x2db) | `comet_dace` | Comet Dace | - | None | world | 0x142EC3058 |
| 732 (0x2dc) | `halo_koi` | Halo Koi | - | None | world | 0x142EC30B8 |
| 733 (0x2dd) | `stratus_manta` | Stratus Manta | - | None | world | 0x142EC3118 |
| 734 (0x2de) | `starlit_eel` | Starlit Eel | - | None | world | 0x142EC3178 |
| 735 (0x2df) | `rift_carp` | Rift Carp | - | None | world | 0x142EC31D8 |
| 736 (0x2e0) | `hollow_angler` | Hollow Angler | - | None | world | 0x142EC3238 |
| 737 (0x2e1) | `veil_puffer` | Veil Puffer | - | None | world | 0x142EC3298 |
| 738 (0x2e2) | `eclipse_trout` | ? | - | None | world | 0x142EC32F8 |
| 739 (0x2e3) | `uncommon_fishing_bait` | Uncommon Fishing Bait | - | None | world | 0x142EC3358 |
| 740 (0x2e4) | `rare_fishing_bait` | Rare Fishing Bait | - | None | world | 0x142EC33B8 |
| 741 (0x2e5) | `epic_fishing_bait` | Epic Bait | - | None | world | 0x142EC3418 |
| 742 (0x2e6) | `legendary_fishing_bait` | ? | - | None | world | 0x142EC3478 |
| 743 (0x2e7) | `cooked_fish` | Cooked Fish | - | Food | world | 0x142EC34D8 |
| 744 (0x2e8) | `grey_oak_log` | ? | - | Block | mine | 0x142EC3538 |
| 745 (0x2e9) | `grey_oak_planks` | Ash Planksash_planks | - | Block | craft,mine | 0x142EC3598 |
| 746 (0x2ea) | `grey_oak_sapling` | ? | - | Block | world | 0x142EC35F8 |
| 747 (0x2eb) | `wayfarer_wand` | ? | - | None | craft | 0x142EC3658 |
| 748 (0x2ec) | `tool_handle` | Tool Handle | - | None | world | 0x142EC36B8 |
| 749 (0x2ed) | `magnetic_ingot` | Magnetic Ingot | - | None | world | 0x142EC3718 |
| 750 (0x2ee) | `beanstalk` | ? | - | Block | world | 0x142EC3778 |
| 751 (0x2ef) | `bean_leaf` | ? | - | Block | world | 0x142EC37D8 |
| 752 (0x2f0) | `cloud_jelly` | Cloud  | - | Food | loot | 0x142EC3838 |
| 753 (0x2f1) | `magic_bean` | Magic Bean | - | Block | mine | 0x142EC3898 |
| 754 (0x2f2) | `pumpkin_seeds` | ? | - | Seeds | craft,mine | 0x142EC38F8 |
| 755 (0x2f3) | `stone_knight_shield` | ? | WearShield | Shield | world | 0x142EC3958 |

## 7. Confidence and gaps

**High confidence** (exact pointer/length reads):
- record array `0x142EB7E38`, 500 records, ids 256-755, stride `0x60`, end
  `0x142EC39B8`;
- token, slot, kind and source per record; only 564 and 596 changed source;
- no id renumbering, no token change, packed words identical.

**Medium confidence:**
- display names carried over from 2001: the name pool is the same length and
  the edits are lowercase-token insertions, but boundaries remain ambiguous;
- the catalogue/registry id offset (section 4).

**Gaps / not re-derived:**
- ids below 256 in the item registry (only the creative catalogue covers them);
- stack sizes, tool tiers, durability, food values (other tables);
- the material-family table (`src/metals.rs`) and the embedded lang JSON.

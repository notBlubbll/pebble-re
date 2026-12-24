# Numeric item type IDs for build 2026121207 - deep static re-derivation

Scope: numeric item type id `<->` canonical id token / display name only. No slots, no live
client, no captures, no saved state. `docs/ITEMS.md` and `_re/item_catalog.py` were NOT edited.

## Executive summary

- Target verified: `%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe`,
  40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
- The item record array built by `sub_1410ad700` (VA `0x1410ad700`) is an array of **7 qwords
  (stride 0x38)**. The prior 57-candidate extractor only tracked one base spelling; tracking
  every record-base spelling and both store styles raises the recovered set to **193 numeric
  ids** (up from 57), of which **173 have a record-derived display name** that is not a
  repeated-name suspect.
- The first registration loop assigns **`id = 256 + record_index`** verbatim in the HLIL:
  `i_8[var_2d0_71 * 7 + 5].w = var_2d0_71.w + 0x100` (HLIL line 2119 of `sub_1410ad700`).
  This is why ids are dense and monotonic over 256..356 (fully contiguous, 101 ids).
- Large id ranges are **reservations with empty names**, not items: 357..487 is exactly the
  material-family loop (`r13_5 = r13_4.w + 0x165`, HLIL line 2173) which pushes records with
  `id ptr = 1, len = 0`. Independent confirmation: the name literal has **zero** lowercase
  tokens between `iron_hoe` (356) and `jelly` (488).
- Not claimed complete. Later ranges (512..552, 574..586, 601..606, 632..643, >649) are
  only partly resolved; see Limitations.

## Method and tooling

- Capstone 5.0.7 (system Python 3.14) disassembly of `.text` bounded by `.pdata`
  `0x1410ad700..0x1410b94aa` (same bounds as `_re/item_catalog.py`).
- Binary Ninja 5.3.9757 headless via `_re/bnlib.py` (`open_session`, update_analysis=True),
  HLIL of `sub_1410ad700` (907 s analysis, 4,470 HLIL lines). BN supplies the cross-branch
  dataflow the old register tracker lacked; capstone is used for exact instruction bytes/VAs.
- Static read-only extraction only. No process was attached, started or modified.

## Record layout (verified cross-check: HLIL and disassembly agree)

For record index `k`, `i_8` is the record array; each record is 7 qwords:

| offset | field | evidence |
|---|---|---|
| +0x00 | id string ptr | `i_8[k*7]` |
| +0x08 | id string len | `i_8[k*7+1]` |
| +0x10 | display-name ptr | `i_8[k*7+2]` |
| +0x18 | display-name len | `i_8[k*7+3]` |
| +0x20 | flag byte | `i_8[k*7+4].b` |
| +0x22 | extra word | `*(&i_8[k*7] + 0x22) = 0` |
| +0x28 | packed id qword: u16 id at +0x28, u16 at +0x2a, u16 at +0x2c, u16 at +0x2e | `i_8[k*7+5].w`, `*(&i_8[k*7]+0x2a)`, `+0x2e` |
| +0x30 | u16 registry-lookup result | `i_8[k*7+6].w` |

The canonical item id is the **low u16 of the qword at +0x28**. `+0x30` is the result of a
*separate* lookup: `sub_141e5d5e0` formats a key string first, then `sub_140e8a9a0` looks it up
(HLIL lines 2190-2204). It is a second id space and must not be used as the item id.

## Verified representative records (instruction excerpts, exact VAs, 1207)

1. `stick` = 256 (record 0, fixed-block style)
   - `0x1410aea71 lea rax, [rip + 0x1155980]` -> `[rbx]` = id literal `stick`
     (`0x1410aea78 mov qword ptr [rbx], rax`)
   - `0x1410aea83 lea rax, [rip + 0x1155973]` -> `[rbx+0x10]` = `Stick`
   - `0x1410aea9e movabs rax, 0x1000000400100`
   - `0x1410aeaa8 mov qword ptr [rbx + 0x28], rax`  (low word = 0x100 = 256)
2. `porkchop` = 260 (record 4)
   - `0x1410aebf2 movabs rax, 0x1000000400104`
   - `0x1410aebfc mov qword ptr [rbx + 0x108], rax`  (`0x108 = 4*0x38 + 0x28`)
   - id literal is `porkchop`, display `Raw Porkchop`; `pork_raw` in the literal is an alias.
3. `iron_helmet` = 281 (record 25)
   - `0x1410af377 movabs rax, 0x100a500010119`
   - `0x1410af381 mov qword ptr [rbx + 0x5a0], rax`  (`0x5a0 = 25*0x38 + 0x28`, low word 0x119)
4. `magic_mirror` = 500 (vector-push style; corroborates `docs/ITEMS.md` §2.5.3)
   - `0x1410b474a movabs rdx, 0x10000000101f4`
   - `0x1410b4754 mov qword ptr [rax + rcx + 0x28], rdx`
5. Reservation record (empty name) inside the material loop
   - HLIL lines 2196-2204: `i_8[var_2d0_71 * 7] = var_f8_1.q; i_8[...+1] = r14_9;
     i_8[...+2] = rbp_2; i_8[...+3] = r12_1; ... i_8[...+5].w = r13_5`
   - HLIL line 2173: `r13_5 = r13_4.w + 0x165` (0x165 = 357)
   - The id/name pointers are the Rust empty-`&str` sentinel `1` with length `0`, i.e. these
     ids are reserved but unnamed.

## Recovered numeric mapping (canonical id token | display name)

Strong contiguous block 256..356 (every id present; `id = 256 + record_index`):

```
256 stick Stick | 257 coal Coal | 258 apple Apple | 259 bread Bread
260 porkchop Raw Porkchop | 261 cooked_porkchop Cooked Porkchop | 262 bone Bone
263 arrow Arrow | 264 bow Bow | 265 backpack Backpack | 266 quiver Quiver
267 wooden_pickaxe Wooden Pickaxe | 268 wooden_axe Wooden Axe
269 wooden_shovel Wooden Shovel | 270 wooden_sword Wooden Sword
271 stone_pickaxe Stone Pickaxe | 272 stone_axe Stone Axe
273 stone_shovel Stone Shovel | 274 stone_sword Stone Sword
275 iron_ingot Iron Ingot | 276 leather Leather
277 leather_helmet Leather Cap | 278 leather_chestplate Leather Tunic
279 leather_leggings Leather Pants | 280 leather_boots Leather Boots
281 iron_helmet Iron Helmet | 282 iron_chestplate Iron Chestplate
283 iron_leggings Iron Leggings | 284 iron_boots Iron Boots
285 bone_ring Bone Ring | 286 potion_healing Potion of Healing
287 potion_regeneration | 288 potion_swiftness | 289 potion_leaping
290 potion_night_vision | 291 potion_strength
292 shield Shield | 293 wooden_hoe Wooden Hoe | 294 stone_hoe Stone Hoe
295 wheat_seeds Wheat Seeds | 296 wheat Wheat | 297 cape Cape | 298 lantern Lantern
300 gold_coin Gold Coin | 301 old_coin_a | 302 old_coin_b | 303 old_coin_c
304 coin_pouch Coin Pouch | 305 ring_of_magic | 306 ring_of_healing
307 speed_boots Speed Boots | 308 book_of_healing Book of Healing
309 mana_potion Mana Potion | 310 wand Wand
311 fire_wand Fire Wand | 312 ice_wand Ice Wand
315 minecart Minecart | 316 flint_and_steel Flint and Steel
320 magma_crystal | 321 book Book | 322 written_book Written Book | 323 candle Candle
324 tool_rack Tool Rack | 325 armor_stand Armor Stand | 326 statue Stone Statue
327 cushion Cushion | 328 blue_cushion | 329 green_cushion | 330 cream_cushion
331 planter Planter | 332 skybell Skybell | 333 watering_can Watering Can
334 furnace Furnace | 335 fishing_rod Fishing Rod | 336 heart_crystal Heart Crystal
337 soul_crystal Soul Crystal | 339 canvas Canvas | 340 canvas_2x1 | 341 canvas_1x2
342 canvas_2x2 | 343 canvas_3x3 | 344 canvas_3x2
345 paper Paper | 346 camera Camera | 347 photo Photo | 348 map Map | 349 bucket Bucket
350 water_bucket Bucket of Water | 351 lava_bucket Bucket of Lava
352 iron_pickaxe | 353 iron_axe | 354 iron_shovel | 355 iron_sword | 356 iron_hoe
```

(Ids 299, 313, 314, 317-319, 338 have no resolved name; 310/325/326 resolved from the

table-derived display and are lower confidence. `297 cape` and `298 lantern` share literals

with the `Inventory` field run, which is why a table-only pointer filter dropped them.)

Later resolved ids (record-derived unless noted): 488 jelly, 489 fire_jelly, 490 magic_key,
491 genie_bottle, 492 genie_bottle_full, 493 grass_seeds, 494 old_book, 495 heros_shield,
496 fairy_in_a_bottle, 497 magic_dye, 498 sugar, 499 wind_chime, 500 magic_mirror,
501 sporecap, 502 chocolate_bar, 503-506 neon_red/green/blue/purple, 507-511 lamp/_red/_green/_blue/_purple,
553 empty_bottle, 554 dungeon_map, 555 small_key, 556 big_key, 557 magic_dust, 558 red_shell,
559 green_shell, 560 spike, 561 retired_red_shell_cart, 562 retired_green_shell_cart,
563 burnt_log, 564 ash_block, 565 ash_pile, 566 bomb, 567 golem_shield, 568 mana_crystal,
569 magical_pencil, 570 gold_chest, 571 trophy_gold, 572 trophy_silver, 573 trophy_copper,
587 spikes, 588 iron_bars, 589 chain, 590 ladder (display `Rope`), 591 skull_post,
592 explosive_barrel, 594 unlit_lantern, 595 purple_maple_log, 596 moss_block, 597 ring,
609-631 and 644-649 (partial, see the machine-readable dump).

## Reserved (unnamed) ranges - evidence, not items

- **357..487**: material-family loop. Base `0x165` (HLIL 2173), plus `0x188` (2259) and
  `0x1b8` (2357). Records store id/name sentinel `1`/len `0`. The name literal contains no
  lowercase token between `iron_hoe` and `jelly`, so none of these ids is a named item.
- **574..586**: later loop `i_8[rbp_10 * 7 + 5].w = r14_15.w + 0x23e` (HLIL 3443, base 574).
- **512..552**: mostly reserved. Between `lamp_purple` (511) and `empty_bottle` (553) the
  literal has only four named tokens (`torch_pink`, `torch_orange`, `torch_cyan`,
  `empty_jar`), while the id span is 41 wide. Which four ids they occupy is not proven.

## Aliases vs canonical names

The literal groups several lowercase tokens under one display name (25 such groups). The
record id field decides the canonical token; the other token is a legacy alias. Examples
resolved by records: `porkchop` canonical / `pork_raw` alias (260); `cooked_porkchop` /
`pork_cooked` (261); `wooden_pickaxe` / `wood_pickaxe` (267); `wooden_hoe` / `wood_hoe` (293);
`water_bucket` / `bucket_water` (350); `lava_bucket` / `bucket_lava` (351);
`heros_shield` / `hero_shield` (495); `fairy_in_a_bottle` / `fairy_bottle` (496);
`mana_potion` / `potion_mana` (309); `fire_wand` / `wand_fire` / `wand_basic` (311);
`ice_wand` / `wand_ice` (312); `ladder` / `rope` (590); `burnt_log` / retired shell cart
tokens (563). Groups that merge unrelated items (e.g. the `torch_*` / `empty_jar` /
`empty_bottle` run) are tokenisation artefacts of the concatenated literal and are not
alias evidence.

## Limitations / unverified

- `unverified: 512..552, 574..586, 601..606, 632..643 and ids > 649` - not fully enumerated.
  Some are reservation loops, some are records whose packed id is computed at runtime.
- 8 rows are repeated-name suspects because a name register was reused across records
  (e.g. 551/552 show `Chocolate Bar...`). Some repeats are legitimate (`old_coin_a/b/c`
  all display `Gold Coin`, `genie_bottle_full` displays `Genie Bottle`). Namelen was not
  recovered for every record, so a name may be a longer literal truncated heuristically.
- The meaning of the packed sub-words at `+0x2a`/`+0x2c`/`+0x2e` is not established; only
  the low u16 is the item id.
- The `+0x30` lookup id is not the item id; its semantics are unverified.
- The exact meaning of the flag at `+0x20` is unknown.

## Proposed algorithm for a complete extraction (reproducible)

1. Open the pinned 1207 exe headless with `_re/bnlib.py` and take HLIL of `sub_1410ad700`.
2. Model `i_8` as `T[record][7]`. Treat every `i_8[E * 7 + f] = V` as a write to a symbolic
   record index `E`; for constant `E`, resolve immediately (this is what the merged extractor
   does, giving 193 ids).
3. Unroll loops by evaluating the running record counter: `var_2d0_71` equals the number of
   records appended so far, and the first loop sets `id = var_2d0_71 + 0x100`, so at each
   iteration `record_index = id - 256`. For later loops, propagate the counter through
   `+= 1` statements (or read the SSA value of the counter from MLIL).
4. Resolve id/name strings from the literal at their exact token offsets (`scan_token_offsets`)
   and truncate by the stored lengths (`+0x08`, `+0x18`).
5. Cross-check every pair: (a) `id` must be strictly increasing in emission order
   (the binary asserts `item ids out of order`, VA `0x142205a38`); (b) `id = 256 + k` in the
   first loop; (c) the display name must be the Title token following the canonical id token
   in the literal. Drop pairs failing any check.
6. Records with `id ptr = 1 && len = 0` are reservations: report them as reserved, never
   as named items.

## Reproduction artefacts

- Capstone-based record extractor and HLIL grouping/merge scripts were developed as
  throw-away scripts under `%LOCALAPPDATA%\Temp\opencode\` during this task; they are not
  committed. The algorithm above is self-contained.
- Binary Ninja HLIL was generated with `_re/bnlib.py` (`open_session`, `decompile(0x1410ad700)`).

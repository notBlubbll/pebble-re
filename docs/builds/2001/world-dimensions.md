# World, world size, dimensions and book generation - build 2001 documentation pass

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

- New build: `Pebble.exe` 2001, 54,460,928 bytes (51.9 MB), image base `0x140000000`,
  SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`
  (`Pebble.exe (build 2001 install)`).
- Baseline: build 1602, 45,645,824 bytes, SHA-256
  `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`
  (`Pebble.exe (build 1602 baseline)`).
- Baselines re-read: `docs/src/world/WORLD.md`, `docs/src/world/WORLD_SIZE.md`,
  `docs/src/dims/BOOK_GENERATION.md`, `docs/src/dims/BOOK_TITLES.json` (3712 titles),
  `docs/protocol/FORMATS.md` (1.5 `book` records, 1.6 `home_layout`, PBW1).
- Method: `pefile` (sections, image base) + `capstone` (disassembly) on both PEs, the
  `.pdata` function table (49,617 functions in 1602; parsed the same way for 2001),
  the 1602 Rust source map `_re/rust_source_map.json` and the shared 2001 map
  `bn-2001/rust_source_map_2001.json`, plus exact byte/string matching. No Binary Ninja
  analysis was needed; the shared `.bndb` had not been produced during this pass, so no
  decompilation-dependent claim is included.
- All VAs below are preferred-base VAs (`0x140000000`); RVA = VA - `0x140000000`.
  "1602" addresses are the documented baseline addresses.

## 1. 1602 -> 2001 diff

| # | feature | 1602 | 2001 | evidence |
|---|---|---|---|---|
| 1 | **world/terrain version written for a newly built world** | `0x21` = **33** | `0x27` = **39** | 1602 selector `0x14171F579 mov dword ptr [rsp + 0x20], 0x21` ... `0x14171F592 mov dword ptr [rsi + 0x1738], 0x21`; 2001 selector `0x140CD0FEF mov dword ptr [rsp + 0x28], 0x27` ... `0x140CD100A mov dword ptr [rsi + 0x1828], 0x27` |
| 2 | **World size field** | `World+0x1724` | `World+0x1814` (+0xF0) | same getter, 108 instructions and function size `0x165` in both: 1602 `0x1416FBA01 mov esi, dword ptr [rcx + 0x1724]`; 2001 `0x140CA91D1 mov esi, dword ptr [rcx + 0x1814]` |
| 3 | horizontal-wrap flag | `World+0x173F` | `World+0x1830` | 1602 `0x1416FB9E7 cmp byte ptr [rcx + 0x173F], 0`; 2001 `0x140CA91B7 cmp byte ptr [rcx + 0x1830], 0` |
| 4 | second wrap flag | `World+0x1740` | `World+0x1831` | 1602 `0x1416FBB07 cmp byte ptr [rcx + 0x1740], 0`; 2001 `0x140CA92D7 cmp byte ptr [rcx + 0x1831], 0` |
| 5 | chunk-section vector (len, ptr) | `World+0x0`, `World+0x8` | `World+0xAC8`, `World+0xAD0` | 1602 `0x1416FBAF4 mov rax, qword ptr [rcx + 8]`; 2001 `0x140CA9289 mov rdx, qword ptr [rcx + 0xad0]` / `0x140CA9295 mov rdx, qword ptr [rcx + 0xac8]` |
| 6 | **layout widths** | mode0 78, mode1 24, mode2 156, mode3 156 chunks | **unchanged** 78 / 24 / 156 / 156 | 2001 builder `0x140CCCF80`: `0x140CCCFFB mov edx, 0x4e`, `0x140CCD0FE mov edx, 0x9c`, `0x140CCD14F mov r8d, 0x9c`, `0x140CCD2C7 mov edx, 0x18`, `0x140CCD840 mov edx, 0x18` |
| 7 | default network world | streamed = 156 chunks = 2496 blocks | **unchanged** 2496 blocks | same immediates; selector still reads `PEBBLE_LAYOUT` (`0x142722D82`, ref `0x140CD0F26`) and compares `streamed`/`normal` |
| 8 | PBW1 horizontal-size limit | `S` in 1..256 | **unchanged** 1..256 | 2001 `0x14157E02C cmp dword ptr [rbp], 0x31574250`, `0x14157E03C lea eax, [rsi - 1]`, `0x14157E03F cmp eax, 0xff`, `0x14157E044 ja` |
| 9 | vertical extent | y < 128 | **unchanged** y < 128 | 2001 getter `0x140CA91C4 cmp r10d, 0x80` / `jae` (same as 1602 `0x1416FB9F4`) |
| 10 | built-in dimension pack | 8 entries | **identical** (3333-byte JSON) | 1602 file `0x2560468` VA `0x142561C68`; 2001 file `0x2DE1E00` VA `0x142DE3E00`; both SHA-256 `dc44adeffa3631e97b9d0cbe3ba460fa7515fb99b8d0d661156380aa8ba03492` |
| 11 | `Dim` save record | 27 elements | **27 elements, same field list** | 1602 `0x142657423`; 2001 `0x142DEEBB3` `struct Dim with 27 elements`; field pool `0x142732159` |
| 12 | `Terrain` record | 16 elements | **16 elements, same fields** | 1602 `0x1426586EB`; 2001 `0x142DF002B` `struct Terrain with 16 elements` |
| 13 | `Book` record | 20 elements | **21 elements** | 1602 `0x142657560`; 2001 `0x142DEECF0` `struct Book with 21 elements`; the adjacent field pool changes `visited` (1602) -> `dungeon_maps` (2001) |
| 14 | title word lists | 16 adjectives + 12 nouns | **identical** | 1602 tables `0x142649F58` / `0x14264A078`; 2001 `0x1426CF020` / `0x1426CF168` - same words, same order |
| 15 | 16 world-name strings | Golden Meadow ... Pale Harbour | **identical** | the 174-byte blob `Golden MeadowThe Quiet Deep...Pale Harbour` occurs exactly once in each: 1602 VA `0x14262D4C2`, 2001 VA `0x1426CEC1A` |
| 16 | 300-row terrain preset JSON | **absent** as JSON (only 3 preset names as unrelated strings) | **still absent** as JSON; but all 300 names and all 30 group names now occur in the localization catalogs | 1602: 3/300 names, 0/30 groups, 0 ids. 2001: 300/300 names, 30/30 groups, 0 `world-...` ids; a name occurs 6 times (e.g. `Pillar Forest` and `Primary Landforms`, English plus five translated catalogs), e.g. `"Pillar Forest": "Pillar Forest"` at VA `0x1427D47C5` |
| 17 | dimension/source modules | `dims/lab/ruins.rs` present | `dims/lab/ruins.rs` gone; `dims/gear_stats.rs`, `dims/hell_geology.rs` added | 2001 Rust map: `src/dims/gear_stats.rs`, `src/dims/hell_geology.rs`; 1602 map: `src/dims/lab/ruins.rs` |
| 18 | `src/worldgen.rs` | 1 function, `0x1406E31F0-0x1406E688E` | 1 function, `0x140827200-0x1408289B0` | both maps label `src/worldgen.rs` line 47 |

Not changed by string evidence: the realm/dimension kind pool `SkyHellVoidHallOverworldDim`,
the `DimensionInfo`/`Welcome`/`Joined` field strings (`home_size` still present), the
dimension-pack error messages and `PEBBLE_OLD_TERRAIN`. `PEBBLE_LAYOUT` still exists.

## 2. Complete 2001 tables (docs' formats)

### 2.1 Terrain versions and presets (WORLD.md sections 1 and 3)

The world version field (the value the save's `Dim.terrain_version` migrates through) is
stored in the `World` at `+0x1828` in 2001 (`+0x1738` in 1602) and is set to **39 (0x27)**
when the layout selector builds a world:

```
140cd0fea: mov byte ptr [rsp + 0x30], 0
140cd0fef: mov dword ptr [rsp + 0x28], 0x27
140cd0ff7: mov byte ptr [rsp + 0x20], 0
140cd0ffc: mov rcx, rsi
140cd0fff: mov rdx, rdi
140cd1002: mov r8d, ebx
140cd1005: call 0x140cccf80
140cd100a: mov dword ptr [rsi + 0x1828], 0x27
```

It is a version, not a size: 1602 `world.rs` compares the same field against many
thresholds, e.g. `_re/decompiled/rust/src/world.rs.c:140695 if (*(rsi + 0x1738) u>= 0x21)`,
`:111461 ... u> 0x13`, `:167540 ... u>= 7`, `:171688 ... u>= 0xc`. The `0x21` (33)
threshold is exactly the 1602 default. In 2001 the default becomes 39. Existing worlds keep
the value stored in their `Dim.terrain_version`; the wire `terrain` integer is unchanged in
type and the mapping to the 300 preset rows remains unproven (unchanged gap).

The 300-preset JSON table is still not present in the 2001 binary (`"category":"terrain"`,
`"parameters"` and every `world-...` id: 0 occurrences; none of the 300 `parameters`
strings occur either). What changed is that the localization catalogs now contain the
UI names. The roster itself is unchanged from `_re/extracted/embedded_tables.jsonl`
(30 groups x 10):

| # | group | # | group |
|---|---|---|---|
| 1 | Primary Landforms | 16 | Cavern Networks |
| 2 | Island Arrangements | 17 | Cave Entrances |
| 3 | Continents and Land Boundaries | 18 | Cavern Interiors |
| 4 | Mountain Silhouettes | 19 | Subterranean Rock and Drainage |
| 5 | Valleys and Canyons | 20 | Rivers and Watersheds |
| 6 | Pillars and Stone Towers | 21 | Coastal Forms |
| 7 | Plateaus and Terraces | 22 | Seas and Water Layouts |
| 8 | Arches and Overhangs | 23 | Wetlands and Inland Water |
| 9 | Crater and Basin Shapes | 24 | Ice and Snow Forms |
| 10 | Erosion and Ground Texture | 25 | Volcanic Terrain |
| 11 | Striped Surfaces | 26 | Biome Scale and Assignment |
| 12 | Cellular Patterns | 27 | Biome Edges and Transitions |
| 13 | Curved Patterns and Motifs | 28 | Elevation and Exposure Biomes |
| 14 | Rock Layers and Material Distribution | 29 | Traversal Surfaces |
| 15 | Crystal and Stone Geometry | 30 | Terrain Transformations and Seams |

### 2.2 Dimension pack (WORLD.md section 4)

`{ "version": 1, "chance": 0.25, "dimensions": [ ... ] }`, byte-identical in both builds
(2001 VA `0x142DE3E00`, RVA `0x2DE3E00`, file `0x2DE1E00`):

| id | weight | kind | notes |
|---|---|---|---|
| statue-garden | 3 | overworld | statue scatter, time dusk/dawn/noon |
| liminal-statues | 2 | overworld | grid statues, haze 1, no structures/tree leaves |
| tiny-islands | 3 | void | scatter islands + trees |
| floating-tree-grid | 2 | void | grid oak trees |
| bare-woods | 2 | overworld | leafless trees, haze 1 |
| grey-city | 2 | void | structure grid, `fog_distance` 150 |
| sky-stilts | 2 | overworld | (entry unchanged) |
| violet-isles | 2 | sky | (entry unchanged) |

Loader messages unchanged (`chance must be between 0 and 1`, `pack version .. is not one
this game reads (1)`, `the built-in dimension pack must be valid`).

### 2.3 Dimension, terrain and book records (FORMATS.md section 1.5)

`Dim` - 27 fields, identical in 1602 and 2001 (2001 metadata VA `0x142DEEBB3`,
field pool `0x142732159`):

`key name seed kind gravity day hour sky fog poison ocean lands form extras ores mix mobs
beds haze weather flavour sets haunted recipe custom original_version terrain_version`

`Terrain` - 16 fields, identical (2001 VA `0x142DF002B`):

`pattern solids block_grid biome_cells biomes relief noise_cells octaves persistence ridge
mountains cave cave_roof_patches cave_scale trees structures`

`Book` - 21 fields in 2001 (20 in 1602). From the serde field pool next to the label:
`list`, `came`, `lurkers_seen`, **`dungeon_maps` (new)**, `camera`, `return_doors`, `bed`,
`lost`, `book_destinations`, `elapsed_ticks`, `realm_ticks`, `trim_rewards`, `explored`,
`pencil_quest`, `greeter`, `goblin_warned`, `achievements`, `primitive_surface`,
`field_atlas`, `favourites` - **`visited` is gone**. (The pool is shared by the generated
serde code; the counts match 20 -> 21 exactly with this one-for-one change.)

`PlayerSave` went from 39 to 43 elements (2001 field pool `0x142720629`; the concatenated
pool contains new tokens such as `work_id`, `entities`, `work_pages`, `balloon_posts`,
`carvings`, `fence_lines`, `leads`, `awaiting_respawn`, `surface_style`). Individual field
boundaries in that concatenated pool are not delimited, so the exact four added fields are
not claimed here. This is save-format work shared with other features, recorded because it
sits in the same serde region.

### 2.4 Book title vocabulary (BOOK_GENERATION.md / BOOK_TITLES.json)

The two built-in word lists are unchanged (2001 tables at `0x1426CF020` and
`0x1426CF168`; each entry is a Rust `&str` `(ptr,len)` record):

- adjective/first word (16): `Rainworn Dimming Mossback Hushed Lantern Thistle Amberlit
  Driftwood Willow Saltmarsh Cinder Bramble Foxglove Kestrel Hollowell Larkspur`
- noun/second word (12): `Reach Isles Hollow Vale Shallows Heights Wilds Marches Steppe
  Fells Barrows Expanse`

Both builds also carry the synonym lists `cube cubes cubic square squares` (2001 file
offset `0x2E24AC8`) and `sphere spheres ball balls orb orbs planet planets`.

The 16 built-in world names are unchanged: `Golden Meadow, The Quiet Deep, Ember Hollow,
Mosslight, Rosewater, Glass Tundra, Violet Hour, Saltwind, Old Orchard, Lantern Marsh,
Starfall, Coral Shelf, Thistledown, Copper Dunes, Frogsong, Pale Harbour`.

**BOOK_TITLES.json cannot be regenerated from a binary.** `_re/book_title_inventory.py`
builds it by scanning captured proxy logs (`_re/captures/session-*.log` + `handshake.log`)
and `_re/export_book_titles.py` only strips non-title metadata. No build-2001 captures
exist, so the build-2001 inventory is the same 3712-title list (the captures are
unchanged). A fresh scan today is *not* a build diff: the captures directory now holds
149 logs / 12.6 GB versus the 87 logs the published inventory came from, so it would only
add player-created titles. The binary-side vocabulary that feeds generated names is
identical, so the generated title space is also identical (16 x 12 = 192
`The <first> <second>` combinations, plus the `old book ...` form).

## 3. Did the documented world/Hall functions and offsets move?

Yes - almost everything moved because `.text` grew from 36,319,088 to 39,719,184 bytes
and `.rdata` from 6,112,688 to 11,286,736 bytes. Mappings below are from `.pdata`
boundaries plus instruction-level comparison (same instruction count and mnemonic
multiset unless noted).

| item | 1602 | 2001 | evidence |
|---|---|---|---|
| World constructor | `0x1416FBB50-0x1416FF9A8` (`0x3E58`) | `0x140CA9320-0x140CAD455` (`0x4135`) | PBW1 loader call site moved from `0x14172BEB5` to `0x14157E054`; same S argument |
| World section getter (size/wrap/read) | `0x1416FB9E0-0x1416FBB45` (`0x165`) | `0x140CA91B0-0x140CA9315` (`0x165`) | 108 instructions, identical mnemonics; only displacements `0x1724->0x1814`, `0x173F->0x1830`, `0x1740->0x1831`, sections `0->0xAC8/0xAD0` |
| World section accessor | `0x1417009F0-0x141700ADB` (`0xEB`) | `0x140CB02B0-0x140CB039B` (`0xEB`) | 63 instructions, identical mnemonic multiset |
| Streamed section accessor | `0x1400F1180-0x1400F12BE` (`0x13E`) | **unverified** | source-map candidate `0x140118A10-0x14011902C` is a 358-instruction function, not instruction-equivalent to the 90-instruction 1602 accessor |
| Baked Hall template builder | `0x14118BF30-0x14118C90B` (`0x9DB`) | `0x140DDD020-0x140DDD9FB` (`0x9DB`) | 576 instructions, identical mnemonics; stack frame `0x17F8 -> 0x18E8` (+0xF0), matching the World growth |
| Hall template parent function | `0x141185810` | `0x140DD6900` | first 48 bytes identical |
| Hall preview / S builder | `0x1410D7F40-0x1410DB41D` (`0x34DD`) | `0x140835790-0x1408395A3` (`0x3E13`) | two independent 26-byte chunks match inside the 2001 function (medium confidence) |
| Hall destination -> world | `0x140199F30-0x14019A18A` (`0x25A`) | `0x1401E3780-0x1401E39DA` (`0x25A`) | same function size and three matching chunks (medium-high) |
| Layout selector | `0x14171F4E0-0x14171F60B` (`0x12B`) | `0x140CD0F10-0x140CD1036` (`0x126`) | both reference `PEBBLE_LAYOUT`; 81 instructions each |
| Layout width builder | `0x14171BF00-0x14171DF8B` (`0x208B`) | `0x140CCCF80-0x140CCF9C5` (`0x2A45`) | same width immediates (item 6 in the diff) |
| PBW1 loader (containing function) | `0x14172B890-0x14172DA93` | `0x14157DA40-0x14157F297` | both contain the `PBW1` magic check and the constructor call |
| Block-state cell helper | `0x1416995F0-0x1416997A2` (`0x1B2`) | `0x140C45F00-0x140C460B2` (`0x1B2`) | 126 instructions, identical mnemonics and non-address immediates; called from the loader loop |
| second cell helper | `0x1416997B0-0x141699946` (`0x196`) | `0x140C460C0-0x140C46256` (`0x196`) | 118 instructions, identical mnemonics and non-address immediates |

Offsets: the `World` struct grew. The getter shows the size field at `+0x1814`,
wrap flags at `+0x1830`/`+0x1831`, version at `+0x1828`, and the chunk-section
vector at `+0xAC8`/`+0xAD0`; in 1602 these are `+0x1724`, `+0x173F`, `+0x1740`,
`+0x1738`, `+0x0`/`+0x8`. The Hall template builder's stack frame is exactly
`0xF0` bytes larger, which agrees with the `+0xF0` shift seen after the section vector.

## 4. Confidence and gaps

High confidence:
- Version default 33 -> 39 and the `+0xF0` World shift (direct disassembly, same code shape).
- Dimension pack byte-identical; `Dim`/`Terrain` schemas unchanged; title word lists and the
  16 world names unchanged; layout widths and PBW1 size limit unchanged.
- Hall template builder mapping (identical function size, instruction multiset, stack delta).

Medium confidence:
- Hall preview builder (`0x140835790`) and destination->world (`0x1401E3780`): based on chunk
  matches and matching `.pdata` sizes, not on a decompiled cross-check.
- `Book` 20 -> 21 with `dungeon_maps` replacing `visited`: inferred from the shared serde
  metadata pool and the exact element-count arithmetic.

Unverified / gaps:
- The 2001 value **39** is the version written for new worlds; whether the official server
  has migrated existing worlds to 39 (or accepts it) is a server-side question - the client
  still reads any stored `terrain_version`, and no 2001 save or capture is available.
- The `terrain` wire integer -> preset row mapping (300 rows) is still unproven.
- Where the 300-preset table (ids + parameters) lives remains unknown in both builds; 2001
  only adds its names to the localization catalogs.
- `home_size` -> layout mode link is still unproven (`arg3` source not traced in 2001).
- Streamed section accessor `0x1400F1180` has no verified 2001 address.
- Exact book-title generation rules are still not established; only the word lists are.

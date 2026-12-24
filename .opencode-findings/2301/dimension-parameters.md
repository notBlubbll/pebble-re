# Dimension parameters — the complete record parameter space (2301)

Build 2301 (`%TEMP%\opencode\Pebble-2301\Pebble\Pebble.exe`, SHA-256 `ec7ed143…a119d9`).
Static analysis + read-only corpus. Status tags: **OBSERVED** (bytes/table/disasm in the 2301
exe), **INFERRED** (deduced from names/corpus, not proven by the compare chain), **CORPUS**
(read from `znw_pb-server/worlds/hub/hub_portals.json`), **DOC** (existing repo docs).

## 10-line summary

1. The record is Rust struct **`Dim` (27 fields)** (serde metadata `struct Dim with 27 elements`
   @ `0x142e1d296`; FIELDS table `0x142dcaf50`), parsed by a hand-written JSON parser at
   **`0x1412d4330`** (key→index mapper `0x140cfa7b0`, jump table `0x142e1a688`).
2. 12 fields are **required** (missing → error): key, name, seed, kind, gravity, day, hour,
   sky, fog, poison, ocean, lands. 11 int flags default to 0/false; recipe, custom,
   original_version, terrain_version are optional (terrain_version default 1).
3. Enums are externally tagged serde enums: unit variant = JSON string (`"Natural"`),
   payload variant = `{"Variant":{...}}`; complete variant lists come from `.rdata`
   `(ptr,len)` tables + the generated compare-chain functions.
4. **`kind`** (`DimKind`, 6): Sky, Hell, Void, Hall, Hub, Overworld (corpus uses 4; Hall/Hub
   never appear in the corpus).
5. **`terrain.pattern`** (13): Natural, Stripes, FoldedStripes, CrossingStripes, FaultedStripes,
   ContourStripes, VerticalStripes, WaterlineStripes, TicTacToe, IslandGrid, HollowMoons, Plates,
   Spiral.
6. Floats are **f32** (gravity/day/hour, relief/ridge/persistence/cave_scale); only
   `palette.Coordinated.hue` is f64. Integers: seed u64, trim u32, terrain_version u32,
   most flags u8.
7. The wire numeric **`terrain`** (`joined.terrain`, `welcome.home_terrain`, `info.terrain`,
   `Dim.terrain_version`) is the **world terrain version** (`World+0x1858`), not a preset index.
   2301 writes **39** for a newly built world; older values 8, 9, 33 exist; the code gates on it
   (`cmp eax,5; jbe` at `0x14121cc18`, many compares in the legacy fill).
8. Corpus: **8** records (not ~100): kind Sky 2 / Overworld 3 / Void 1 / Hell 2; pattern
   Natural 4 / Stripes 2 / CrossingStripes 2; caves Labyrinth 3 / Chambers 1 / Narrow 1 /
   Pockets 2 / Honeycomb 1.
9. 2103 vs 2301: every Dim/Recipe/Terrain/enum variant table is **byte-for-byte the same list**
   (same names, same order, same counts); only the addresses moved.
10. Realm kinds on the wire (`joined.realm`, internally tagged `Realm`): only **home**,
    **hall**, **dimension** (3 variants, table `0x142e55ea0`, compare chain `0x14086c7b0`);
    home={owner}, hall unit, dimension={key}. No lab/custom/edit/test/void/zhub realm kind.
11. Legacy terrain numbers: thresholds at 6, 7, 9, 12, 13, 14, 17, 18, 19, 20, 22, 23, 28,
    29, 34, 35 (`[reg+0x194]`); no upper bound → any value ≥ 35 (incl. 39) behaves like Home.

---

## 1. CORPUS statistics — `hub_portals.json` (8 records)

File: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\worlds\hub\hub_portals.json`
(`"dimensions"[i]["record"]`; 8 records). `hub_template_full.json.gz` is a cell template, not
records. "absent" = key missing from the JSON object; "null" = explicit JSON null.

### Top-level `Dim` fields (CORPUS)

| field | JSON type | present | values / range |
|---|---|---|---|
| key | string | 8/8 | `r-b3e62f…` (8 distinct, prefix `r-`) |
| name | string | 8/8 | 8 distinct titles |
| seed | u64 | 8/8 | 12963100263276315892 .. 12963101341634288621 |
| kind | enum | 8/8 | Sky 2, Overworld 3, Void 1, Hell 2 |
| gravity | f32 | 8/8 | 0.5915305 .. 1.7065207 (6 distinct) |
| day | f32 | 8/8 | 0.0 .. 3.9898727 (5 distinct) |
| hour | f32 | 8/8 | 3000.0 .. 18000.0 (5 distinct) |
| sky | [f32;3] | 8/8 | 7 distinct triples |
| fog | [f32;3] | 8/8 | 7 distinct triples |
| poison | bool | 8/8 | true 2, false 6 |
| ocean | bool | 8/8 | false 8 |
| lands | [int] | 8/8 | 8 distinct lists, length 2–4 (e.g. `[12,5,4]`, `[12,8]`) |
| form | u8 | 8/8 | 0 (7), 4 (1) |
| extras | int | 8/8 | 0 (8) |
| ores | u8 | 8/8 | 0 (6), 3 (2) |
| mix | u8 | 8/8 | 0 (8) |
| mobs | u8 | 8/8 | 0 (6), 1 (1), 2 (1) |
| beds | u8 | 8/8 | 0 (5), 1 (3) |
| haze | u8 | 8/8 | 0 (6), 1 (2) |
| weather | u8 | 8/8 | 0 (8) |
| flavour | u8 | 8/8 | 0 (8) |
| sets | u8 | 8/8 | 0 (8) |
| haunted | bool | 8/8 | true 2, false 6 |
| recipe | object | 8/8 | §Recipe |
| custom | object | 1/8 | record 2 only (dimension-pack entry) |
| original_version | u32 | 2/8 | 8 (1), 9 (1) — both on terrain_version=33 records |
| terrain_version | u32 | 8/8 | 8 (6), 33 (2) |

### `recipe` (CORPUS)

| field | JSON type | present | values |
|---|---|---|---|
| version | int | 8/8 | 1 |
| liminal | — | 0/8 | never present in corpus (absent → default) |
| palette | enum | 8/8 | Coordinated 6, Free 2 |
| terrain | object | 8/8 | §Terrain |
| daylight | object | 8/8 | `{start, speed}` |
| weather | object | 8/8 | `{phases, offset_ticks}` |
| atmosphere | object | 5/8 | absent in 3 |
| surfaces | enum | 3/8 | Glass 1, Crystal 2 (absent in 5) |
| poison_air | bool | 8/8 | true 2 |
| ambient | enum | 8/8 | None 5, Embers 1, OutlineFish 1, Butterflies 1 |
| mobs | object | 8/8 | §MobRules |
| world_rules | object | 8/8 | §WorldRules |
| gravity_flip_ticks | null | 8/8 | null in all 8 |
| slow_breath_at_rest | bool | 8/8 | true 1 |
| trim | u32 | 8/8 | 52209537 .. 3984010597 |
| materials | object | 8/8 | `{stone, accent, wood, ore:[2]}` |
| loot | object | 8/8 | `{family, quantity}` |
| deal | enum | 8/8 | Wild 3, Loose 3, Themed 2 (`"Ember"`, `"Giants"`) |
| burns | bool | 1/8 | true (record 7); absent in 7 |

`palette`: `Coordinated` = `{hue: f64, scheme}` — hue 0.0137..0.9375 (6 distinct), scheme
Monochrome 4, Complementary 2; `Free` = unit string. (Natural never in corpus.)
`daylight`: start 3000..18000 (= top-level hour), speed 0.0..3.9898727 (= top-level day).
`weather`: offset_ticks 2177..21704; phases = 8 distinct lists of `{phase, ticks}` with
phases Clear, Cloudy, Rain, Snow, Thunder, PoisonRain, `{"PotionRain":"Healing"}`.
`fog`: Clear 1 (string); `Light{reach}` 3 (reach 116/100/88); `Heavy{reach}` 1 (reach 26);
`Banks{cell,reach,seed}` 3 (cell 52..101, reach 28..38, seed u64).
`materials`: stone 60204..62317, accent 60152..64038, wood 59952..62000 (8 distinct each);
ore [2] 57414..59788.
`loot`: family null 2, Sky 1, Dungeon 3, Hell 1, Village 1; quantity Normal 7, Stacks 1.
`world_rules`: silk_harvest true 3, drop_blocks true 4, liquid_up true 2, cave_low_gravity
true 2, lightning.daylight false 8, lightning.from_void false 8, lightning.target Ordinary 7
/ NearPlayer 1.
`mobs`: only null 7 / "Skeleton" 1; hostile_pigs true 1; pose Upright 7 / Inverted 1; winged
false 8; quiet_arrival true 1; solitary true 1; reverse_walkers true 2; sunlit_hoppers false
8; big_jelly true 1.

### `recipe.terrain` (CORPUS)

| field | JSON type | present | values / range |
|---|---|---|---|
| pattern | enum | 8/8 | Natural 4, Stripes 2, CrossingStripes 2 |
| solids | null | 8/8 | null (8) |
| block_grid | null | 8/8 | null (8) |
| biome_cells | u8 | 8/8 | 4..24 (5 distinct) |
| biomes | enum | 8/8 | Natural 8 |
| relief | f32 | 8/8 | 3.6803 .. 25.5166 (mean 14.86) |
| noise_cells | u8 | 8/8 | 6..20 (4 distinct) |
| octaves | u8 | 8/8 | 2..6 (5 distinct) |
| persistence | f32 | 8/8 | 0.30096537 .. 0.5982917 |
| ridge | f32 | 8/8 | 0.0 .. 1.0 (4 distinct) |
| mountains | enum | 8/8 | Natural 8 |
| caves | enum | 8/8 | Labyrinth 3, Chambers 1, Narrow 1, Pockets 2, Honeycomb 1 |
| cave_roof_patches | null | 8/8 | null (8) |
| cave_scale | f32 | 8/8 | 0.6733396 .. 1.4732165 |
| trees | enum | 8/8 | Natural 8 |
| structures | enum | 8/8 | None 5, Scattered 2, Dense 1 |

`pattern`: `Natural` (4); `Stripes{bands:156, along_x:bool}` (2); `CrossingStripes{width:7..9,
cross:2}` (2).
`caves`: `Labyrinth` (3), `Chambers` (1), `Narrow` (1); `Pockets{diameter:12..14, wall:2..3}` (2);
`Honeycomb{radius:6, joins:65}` (1).

### `custom` (CORPUS, 1/8 — record 2 "Beryl Harbor", terrain_version 33)

`{id:"tiny-islands", kind:"void", weight:3, sky:["#9fc4ff","#ffc7a8","#b9f2d0"], fog:"#dfe8ff",
time:"noon", day_speed:[0,1], place:[{thing:"island", layout:"scatter", height:[40,130],
radius:[2,4], spacing:[9,14]}, {thing:"tree", layout:"scatter", height:[40,130],
spacing:[18,26], species:["oak","maple","pine"]}]}`. It is the dimension-pack entry (DOC
WORLD.md §4); the built-in pack's fields also include `fog_distance`, `haze`, `form`, `trees`,
`structures` (DOC).

---

## 2. Schema reference — `Dim` (27 fields, struct size 0x180)

Parser `0x1412d4330`; key→index mapper `0x140cfa7b0` (length-switch + inline compares);
field jump table `0x142e1a688` (28 entries: 0..26 fields, 27 = unknown-field error). Duplicate
keys are rejected ("duplicate field `x`"); missing required keys error with the field name
(`0x142e1d228` "key" etc.). Types are the parse helpers called in the value blocks.

| # | field | JSON type | required | absent / default | parser / evidence |
|---|---|---|---|---|---|
| 0 | key | string | **yes** | error | `0x1412b6e20` string; dup check `cmp [rsp+0x28],-1` |
| 1 | name | string | **yes** | error | `0x1412b6e20`; dup `cmp rbp,-1` |
| 2 | seed | u64 | **yes** | error | `0x141273de0` (digits, returns 64-bit) |
| 3 | kind | enum Kind | **yes** | error | `0x140cef770`/`0x140cfae60`; sentinel 0xff |
| 4 | gravity | f32 | **yes** | error | `0x14129f810` (movss) |
| 5 | day | f32 | **yes** | error | `0x14129f810` |
| 6 | hour | f32 | **yes** | error | `0x14129f810` |
| 7 | sky | array[3] f32 | **yes** | error | `0x1412b4040` |
| 8 | fog | array[3] f32 | **yes** | error | `0x1412b4040` |
| 9 | poison | bool | **yes** | error | `0x1412b2b10`; sentinel 2 |
| 10 | ocean | bool | **yes** | error | `0x1412b2b10` |
| 11 | lands | array of int | **yes** | error | `0x1412b22f0` (vec parser; element width INFERRED) |
| 12 | form | u8 | no | 0 | `0x14129f6a0` |
| 13 | extras | u16/i16 | no | 0 | `0x141273b00` (range < 0x10000, sign handled) |
| 14 | ores | u8 | no | 0 | `0x14129f6a0` |
| 15 | mix | u8 | no | 0 | `0x14129f6a0` |
| 16 | mobs | u8 | no | 0 | `0x14129f6a0` |
| 17 | beds | u8 | no | 0 | `0x14129f6a0` |
| 18 | haze | u8 | no | 0 | `0x14129f6a0` |
| 19 | weather | u8 | no | 0 | `0x14129f6a0` |
| 20 | flavour | u8 | no | 0 | `0x14129f6a0` |
| 21 | sets | u8 | no | 0 | `0x14129f6a0` |
| 22 | haunted | bool | no | false | `0x1412b2b10` |
| 23 | recipe | Option\<Recipe\> | no | None | `0x140a21330` (null → None; copies 0xb8-byte Recipe) |
| 24 | custom | Option\<Custom\> | no | None | `0x140a1f130` (dimension-pack entry parser) |
| 25 | original_version | Option\<u32\> | no | None/0 | `0x140a23650` (null → None; tag 2→0) |
| 26 | terrain_version | u32 | no | 1 | `0x141273c70`; `test [rsp+0x108]; cmovne [rsp+0x3a0]; else 1` @ `0x1412d7293` |

Notes:
- Missing-required checks @ `0x1412d5d91..0x1412d5e26` + `0x1412d6aec` + `0x1412d6b0c`
  (key, name, seed, kind, gravity, day, hour, sky, fog, poison, ocean, lands).
- Default-0 block @ `0x1412d6b18..0x1412d6c20` (form, extras, ores, mix, mobs, beds, haze,
  weather, flavour, sets, haunted).
- `recipe` sentinel -2 → -1 (None) @ `0x1412d6c20`; `custom` sentinel 0xfe → 0xff @
  `0x1412d724e`; `original_version` tag 2 → 0 @ `0x1412d727c`.
- Array form `[...]` is accepted for structs too (`if (r8_1 == 0x5b)` seq visitor) — all
  struct parsers accept positional JSON arrays (OBSERVED in Terrain/Dim HLIL).

## 3. `Recipe` (20 fields; FIELDS `0x142dcba10`, metadata "struct Recipe with 20 elements")

Parser `0x141311c80` (twin `0x1413988e0`); key mapper `0x140cfb7d0`; jump table `0x142e1aa64`.

| # | field | JSON type | absent | notes |
|---|---|---|---|---|
| 0 | version | int (u8 INFERRED) | default | corpus 1 |
| 1 | liminal | enum Liminal | default | 4-variant table `0x142dcc408`; parser `0x140cf8650` (called once from Recipe parser; field attribution INFERRED — only field without another type) |
| 2 | palette | enum Palette | default | |
| 3 | terrain | Terrain struct | default | parser `0x141315940` (twin `0x14139c5a0`) |
| 4 | daylight | Daylight | default | `{start: f32, speed: f32}` |
| 5 | weather | Weather | default | `{phases: [WeatherStep], offset_ticks}` |
| 6 | atmosphere | Option\<Atmosphere\> | absent in corpus 3/8 | `{sky:[3]u8, clouds:[3]u8, void: VoidSky}` |
| 7 | fog | FogProfile enum | — (present 8/8) | |
| 8 | surfaces | Option\<Surfaces\> | absent 5/8 | table `0x1427558c0` (16) |
| 9 | poison_air | bool | — | |
| 10 | ambient | Ambient enum | — | table `0x142dcaa80` (8) |
| 11 | mobs | MobRules (9 fields) | — | FIELDS `0x142ef90e8` |
| 12 | world_rules | WorldRules (5 fields) | — | FIELDS `0x142ef8ff0` |
| 13 | gravity_flip_ticks | Option\<?\> | null 8/8 | type unknown (name suggests ticks: Option\<u32\> INFERRED) |
| 14 | slow_breath_at_rest | bool | — | |
| 15 | trim | u32 | — | values > i32::MAX |
| 16 | materials | Materials | — | `{stone, accent, wood, ore:[2]}` (FIELDS `0x142dcae68`) |
| 17 | loot | Loot | — | `{family: Option\<LootFamily\>, quantity: LootQuantity}` |
| 18 | deal | Deal enum | — | `{Themed(Theme), Wild, Loose}` |
| 19 | burns | bool | absent 7/8 | default false |

(`struct Atmosphere with ...`: FIELDS `0x142dcb810` = `sky, clouds, void`; `struct Daylight with
2 elements` @ `0x142e1e728`; `struct Weather with 2 elements` @ `0x142e1e538`; `struct
WeatherStep with 2 elements` @ `0x142e1e758` FIELDS `0x142dcc3c8` = `phase, ticks`.)

## 4. `Terrain` (16 fields; FIELDS `0x142dcc0c8`, metadata @ `0x142e1e6f3`)

Parser `0x141315940`; key mapper `0x140cfc190`; jump table `0x142e1aab8` (17 entries).

| # | field | JSON type | parser helper | corpus |
|---|---|---|---|---|
| 0 | pattern | Pattern enum | `0x140cf3de0` (switch 13) | Natural 4, Stripes 2, CrossingStripes 2 |
| 1 | solids | Option\<SolidSpacing\> | `0x140a21010` | null 8 |
| 2 | block_grid | Option\<GridSpacing\> | `0x140a20cf0` | null 8 |
| 3 | biome_cells | u8 | `0x14129f6a0` | 4..24 |
| 4 | biomes | Biomes enum | `0x140cf5870` | Natural 8 |
| 5 | relief | f32 | `0x14129f810` | 3.68..25.52 |
| 6 | noise_cells | u8 | `0x14129f6a0` | 6..20 |
| 7 | octaves | u8 | `0x14129f6a0` | 2..6 |
| 8 | persistence | f32 | `0x14129f810` | 0.30..0.60 |
| 9 | ridge | f32 | `0x14129f810` | 0..1 |
| 10 | mountains | MountainStyle enum | `0x140cf4ad0` | Natural 8 |
| 11 | caves | Caves enum | `0x140cf6260` | 5 variants seen |
| 12 | cave_roof_patches | Option\<?\> | `0x140a23110` | null 8 |
| 13 | cave_scale | f32 | `0x14129f810` | 0.67..1.47 |
| 14 | trees | Trees enum | `0x140cf6850` | Natural 8 |
| 15 | structures | Structures enum | `0x140cf6c60` | None 5, Scattered 2, Dense 1 |

`SolidSpacing` FIELDS `0x142dcbfb8` (4): `cell, minimum_size, maximum_size, altitude_spread`.
`GridSpacing` FIELDS `0x142dcc018` (2): `horizontal, vertical`. (Types not in corpus — INFERRED
numbers.)

## 5. Sub-structs

**MobRules** (9, FIELDS `0x142ef90e8`, metadata @ `0x142e1ec98`): `only: Option\<MobOnly\>`,
`hostile_pigs: bool`, `pose: Pose`, `winged: bool`, `quiet_arrival: bool`, `solitary: bool`,
`reverse_walkers: bool`, `sunlit_hoppers: bool`, `big_jelly: bool`.

**WorldRules** (FIELDS `0x142ef8ff0`): `silk_harvest: bool`, `drop_blocks: bool`,
`liquid_up: bool`, `cave_low_gravity: bool`, `lightning: LightningRules`.
**LightningRules**: `daylight: bool`, `from_void: bool`, `target: LightningTarget`.

**Materials** (FIELDS `0x142dcae68`): `stone, accent, wood` (int, corpus 59952..64038),
`ore: [2] int` (57414..59788).

**Loot** (FIELDS `0x142755a38`): `family: Option\<LootFamily\>`, `quantity: LootQuantity`.

**Custom** (dimension-pack entry, parsed by `0x140a1f130`; corpus + DOC): `id: string`,
`kind: string` (`overworld`/`void`/`sky` lowercase), `weight: int`, `sky` (color string or
array of 1–3 hex colors), `fog: string`, `fog_distance` (opt), `haze` (opt), `time: string`
(`noon`/`dusk`/…), `day_speed: [f32;2]`, `form`, `trees`, `structures`, `place: [{thing:
"island"|"tree"|…, layout: "scatter"|"grid"|…, height:[min,max], radius:[min,max],
spacing:[min,max], species:[string]}]`.

---

## 6. Enums — every variant and payload (2301)

Source of names: `(ptr,len)` serde VARIANTS tables in `.rdata` (OBSERVED). Payload field names:
per-variant FIELDS `(ptr,len)` tables (`0x142dccc80…` region) and `struct variant X::Y with N
elements` descriptors (OBSERVED where cited); corpus payloads marked CORPUS. "compare chain"
= generated variant-identifier function disassembled (OBSERVED).

| enum (type) | variants (declaration order) | payload | evidence |
|---|---|---|---|
| **DimKind** (`kind`) | Sky, Hell, Void, Hall, Hub, Overworld (6) | unit | table `0x142dcb328`; compare chain `0x140cfae60` (all 6 names inline) |
| **Pattern** (`terrain.pattern`) | Natural, Stripes, FoldedStripes, CrossingStripes, FaultedStripes, ContourStripes, VerticalStripes, WaterlineStripes, TicTacToe, IslandGrid, HollowMoons, Plates, Spiral (13) | Natural, VerticalStripes, WaterlineStripes unit; Stripes{bands, along_x}; FoldedStripes{width, folds, bend}; CrossingStripes{width, cross}; FaultedStripes{width, seams, offset}; ContourStripes{pitch}; TicTacToe{repeats, rotation}; IslandGrid{step, lift}; HollowMoons{span, crust, openings}; Plates{thickness, clearance}; Spiral{turns, arms, width, rise, clockwise} | table `0x142dcbc58`; parse switch `0x140cf3de0` 13 cases → field tables `0x142dccc80…`; descriptors (Stripes 2, FoldedStripes 3, CrossingStripes 2, FaultedStripes 3, ContourStripes 1, VerticalStripes 1, TicTacToe 2, IslandGrid 2, HollowMoons 3, Plates 2, Spiral 5) |
| **MountainStyle** (`terrain.mountains`) | Natural, Sawtooth, Ripples, Crossed (4) | Natural unit; Sawtooth{period, rise}; Ripples{period, arc}; Crossed{width, bearing} | table `0x142dcbd50`; field tables `0x142dcce20..0x142dcce7f`; descriptors 2/2/2 |
| **Biomes** (`terrain.biomes`) | Natural, Pockets, Patchwork, SuperRegions, ClimateLanes, VerticalStack, CaveLevels, Checkerboard (8) | Natural unit; Pockets(2), Patchwork(1), SuperRegions(1), ClimateLanes(2), VerticalStack(1), CaveLevels(1), Checkerboard(1) | table `0x142dcbdf8`; descriptors; adjacent field-name pool `width, threshold, cells, length, width, band, size` @ `0x142dcce80..` (exact per-variant mapping NOT split — INFERRED: Pockets{width,threshold}, Patchwork{?}, SuperRegions{cells}, ClimateLanes{length,?}, VerticalStack{band}, CaveLevels{?}, Checkerboard{size}) |
| **Caves** (`terrain.caves`) | Narrow, Chambers, Labyrinth, Pockets, Honeycomb (5) | Narrow, Chambers, Labyrinth unit; Pockets{diameter, wall}; Honeycomb{radius, joins} | table `0x142dcbeb0`; field tables `0x142dccef0..0x142dccf2f`; descriptors (Pockets 2, Honeycomb 2); corpus Pockets{diameter,wall}, Honeycomb{radius,joins} |
| **Trees** (`terrain.trees`) | Natural, Rainbow, Inverted (3) | unit | table `0x142dcbf10` |
| **Structures** (`terrain.structures`) | None, Scattered, Dense (3) | unit | table `0x142dcbf50` |
| **FogProfile** (`recipe.fog`) | Legacy, Clear, Light, Heavy, Banks (5) | Legacy, Clear unit; Light{reach}; Heavy{reach}; Banks{cell, reach, seed} | table `0x142dcb8e0`; descriptors Light 1, Heavy 1, Banks 3; corpus Light{reach}, Heavy{reach}, Banks{cell,reach,seed} |
| **Palette** (`recipe.palette`) | Natural, Coordinated, Free (3) | Natural, Free unit; Coordinated{hue: f64, scheme: ColorScheme} | table `0x142dcb950`; descriptor `Palette::Coordinated` 2; field table hue, scheme |
| **ColorScheme** (`palette.scheme`) | Analogous, Complementary, Monochrome (3) | unit | table `0x142dcb9a0`; corpus Monochrome/Complementary |
| **VoidSky** (`recipe.atmosphere.void`) | Classic, Empty, Curved, Fixed, Changing (5) | Classic, Empty, Curved unit; Fixed (1 field, `hue` INFERRED); Changing{hue, period_seconds} | table `0x142dcb870`; descriptor `VoidSky::Changing` 2; strings `hue period_seconds` @ `0x142dcb84x` (Fixed's field not separately split — INFERRED) |
| **WeatherPhase** (`weather.phases[].phase`) | Clear, Cloudy, Rain, Snow, Thunder, PoisonRain, FireRain, PotionRain (8) | all unit except PotionRain{effect: PotionEffect} (newtype) | table `0x142dcc238`; corpus `{"PotionRain":"Healing"}` |
| **PotionEffect** (PotionRain payload) | Healing, Regeneration, Swiftness, Leaping, NightVision, Strength, Mana, FireResistance, Confusion, Levitation (10) | unit | table `0x142dcc318`; corpus Healing |
| **Ambient** (`recipe.ambient`) | None, Dust, Embers, Spores, Stardust, AirFish, OutlineFish, Butterflies (8) | unit | table `0x142dcaa80`; corpus None/Embers/OutlineFish/Butterflies |
| **Surfaces** (`recipe.surfaces`) | Normal, Glass, Crystal, Jelly, Liquid, Ice, Flowing, Potion, Time, Dissolves, Breaks, Corrupted, Fertile, Wavy, Particle, Burns (16) | unit | table `0x1427558c0`; corpus Glass/Crystal |
| **LootFamily** (`loot.family`) | Overworld, Dungeon, Village, Hell, Sky (5) | unit | table `0x142755a38` (after family,quantity); corpus Dungeon/Sky/Hell/Village |
| **LootQuantity** (`loot.quantity`) | Normal, Stacks, Single (3) | unit | table `0x1427559f0`; corpus Normal/Stacks |
| **Theme** (Themed payload) | Storm, Featherlight, Topsy, Glasswork, Blight, Ember, Dream, Stillness, Giants (9) | unit | table `0x142e44a58`, count 9 passed by compare chain `0x1413f4c90`; corpus Ember/Giants |
| **Deal** (`recipe.deal`) | Themed, Wild, Loose (3) | Themed(Theme) newtype; Wild, Loose unit | same table region (entries 9..11); compare chain `0x1413f4c90` handles Theme only; corpus `{"Themed":"Ember"}` |
| **Liminal** (`recipe.liminal`, attribution INFERRED) | Natural, Backrooms, ArcadeAtrium, ReplicaGrid (4) | unit | table `0x142dcc408`; parser `0x140cfc740`/`0x140cf8650` called from Recipe parser |
| **Pose** (`mobs.pose`) | Upright, Sideways, Inverted (3) | unit | table `0x142ef9208`; corpus Upright/Inverted |
| **MobOnly** (`mobs.only`) | Pig, Skeleton (2) | unit (wrapped in Option: null = none) | table `0x142ef91e8`; corpus Skeleton |
| **LightningTarget** (`lightning.target`) | Ordinary, NearPlayer, Player (3) | unit | table `0x142ef90a8`; corpus Ordinary/NearPlayer |

Never in corpus: Kind Hall/Hub; Palette Natural; FogProfile Legacy; VoidSky all; Pattern 11 of
13 variants; MountainStyle Sawtooth/Ripples/Crossed; Biomes 7 of 8; Caves no (all 5 seen);
Trees Rainbow/Inverted; WeatherPhase FireRain; PotionEffect 9 of 10; Ambient 4 of 8;
Surfaces 14 of 16; LootFamily Overworld; LootQuantity Single; Theme 7 of 9; Deal Themed seen,
Theme only Ember/Giants; Liminal all; Pose Sideways; MobOnly Pig; LightningTarget Player.

---

## 7. The numeric terrain kind (`terrain` / `home_terrain` / `terrain_version`)

- `joined {seed, terrain}`, `welcome {home_seed, home_terrain}`, `info {key,title,seed,terrain}`
  and `Dim.terrain_version` are the **same number**: the world's **terrain version**
  (DOC FORMATS.md §1.5/1.7, WORLD.md; `info.terrain == record.terrain_version` in the corpus).
- Stored in the World at **`World+0x1858`** in 2301 (OBSERVED; 2001 had `+0x1828`, offsets.md
  drift `0x1828→0x1858`).
- A newly built world gets **39 (0x27)**: `mov dword [rsp+0x28], 0x27` / `call 0x141935e80` /
  `mov dword [rsi+0x1858], 0x27` at `0x141939e84..0x141939ea4` (OBSERVED, same as 2001). This is
  the normal Home's `home_terrain = 39`.
- It is **not** an index into a preset table: the 300-row terrain-preset JSON is not in the
  binary (DOC content.md §8); the number is a monotonic version. The client compares it against
  thresholds (see §11 for the legacy fill; e.g. `cmp eax,5; jbe` @ `0x14121cc18` in
  `src/terrain/streaming.rs:84`).
- Parser: `Dim.terrain_version` = u32 (`0x141273c70`), absent → default **1** (`0x1412d7293`).
  No range check/clamp observed in the parser. `info.terrain`/`joined.terrain` are sent as
  plain integers; `home_terrain` is a u32 field of the welcome struct.
- Corpus values: 8 (6 records), 33 (2 records, also carrying `original_version` 8/9).

---

## 8. What a server may freely author

- **No key-format validation** in the record parser: `key` is any JSON string (corpus `r-…`,
  examples `book-…`, `flat-…`); `name` any string.
- **Unknown enum variant** → the whole record is **rejected** (parse error): the variant
  compare chains call `unknown_variant` with the table (e.g. `0x1409fa9c0` at `0x140cfaf05`,
  `0x1409fa9c0` at `0x140cfbab0`); the error lists the valid variants.
- **Unknown struct key** → rejected with `unknown field … expected struct X with N elements`
  (Dim jump-table slot 27 → `0x1412d49c1`; Terrain slot 16 → `0x141315b7b`).
- **Duplicate key** → rejected ("duplicate field").
- **Missing required field** → rejected ("missing field X").
- **Out-of-range numbers**: `u8` fields reject > 255; `extras` rejects ≥ 0x10000; f32 parses
  any float; no semantic clamp/validation in the parser (e.g. `ridge` is not clamped to 0..1
  by the record parser; any f32 accepted). `trim` is u32 (0..4294967295); `seed` is u64.
- **Absent optional fields**: allowed — 11 int flags default 0, bools false, `recipe` /
  `custom` / `original_version` None, `terrain_version` 1. Real corpus records already omit
  `recipe.atmosphere`, `recipe.surfaces`, `recipe.burns`, `recipe.liminal` and `Dim.custom`.
- **Enums are externally tagged**: `"Unit"` or `{"Variant":{...}}`; struct payloads also accept
  a positional array (`[a,b]`) because the same seq visitor is generated (OBSERVED in HLIL).
- `version` (recipe) and `original_version`/`terrain_version` are stored as sent; no
  cross-check against a constant in the parser (terrain_version gates downstream behaviour
  only).

---

## 9. 2103 vs 2301

- The `(ptr,len)` FIELDS/VARIANTS tables are identical in content and order (compared by
  scanning the 2103 exe the same way):
  - Dim 27 fields; Recipe 20; Terrain 16; Weather 2; Daylight 2; WeatherStep 2; MobRules 9;
    WorldRules 5; Materials 4; Loot 2; SolidSpacing 4; GridSpacing 2; Atmosphere 3.
  - Kind 6 (Sky Hell Void Hall Hub Overworld); VoidSky 5; FogProfile 5 (Legacy Clear Light
    Heavy Banks); Palette 3; Pattern 13; MountainStyle 4; Biomes 8; Caves 5; Trees 3;
    Structures 3; WeatherPhase 8; PotionEffect 10; Ambient 8; Surfaces 16; LootFamily 5;
    LootQuantity 3; Theme 9; Deal 3; Liminal 4; Pose 3; MobOnly 2; LightningTarget 3.
- No variant was added, removed or renamed between 2103 and 2301; `kind`, `pattern`,
  `mountains`, `caves`, `trees`, `structures` are the same lists.
- The generated enum variant-identifier functions (the compare chains that call
  `unknown_variant` with the VARIANTS table) have **identical code size** in both builds
  (2103 → 2301): Kind 215→215, Pattern 591→591, MountainStyle 183→183, Biomes 397→397,
  Caves 247→247, Trees 155→155, Structures 158→158, FogProfile 219→219, Liminal 230→230,
  WeatherPhase 324→324, Ambient 337→337, LootQuantity 141→141, Theme 391→391, Dim fields
  613→613. So the enum parsers are the same code, only relocated.
- `offset_drift 2103 2301` matched 24,370 function pairs.

---

## 10. Realm kinds on the wire (addendum A)

The `realm` object (in `joined`, `welcome.player.realm`, `join`, `blocks_changed`, …) is the
internally-tagged enum **`Realm`**: `{"kind":"<variant>", ...fields}`.

- String run `0x142e53478`: `Realmhomehalldimensioninternally tag…` (the tag is the `kind`
  field; `internally tagged enum Realm` OBSERVED).
- VARIANTS table **`0x142e55ea0` = [home, hall, dimension] (3)** (OBSERVED; `(ptr,len)` table).
- Compare chain **`0x14086c7b0..0x14086ca7b`** (715 bytes): len 4 → inline 4-byte compares
  against `"home"` / `"hall"` (`0x142e5347d`, `0x142e53481`); the unknown-variant path calls
  `0x1409fa9c0` with the 3-entry table (`0x14086c84d`, `0x14086c927`); the third variant is
  `dimension` (len 9). Only these 3 names are accepted.
- Payloads: serde descriptors `struct variant Realm::Home with 1 element` @ `0x14272e870` and
  `struct variant Realm::Dimension with 1 element` @ `0x14272fde0`; Hall is a unit variant.
  Field names (DOC FORMATS.md:121, SERVER_LIST.md:226/230, WORLD.md:90):
  - `home` → `{owner: <player id>}` (1 field)
  - `hall` → `{}` (no fields)
  - `dimension` → `{key: <dimension key>}` (1 field)

**No other realm kind exists on the wire** — no `lab`, `custom`, `edit`, `test`, `void` or
`zhub` realm variant (the `lab` is a dimension-side concept inside the dims/recipe generator,
not a realm kind). The client sends `join {"realm":{"kind":"home","owner":"<own id>"}}` and
`{"realm":{"kind":"dimension","key":"…"}}` / `{"kind":"hall"}`.

---

## 11. Legacy terrain numbers (addendum B)

The terrain number (the `terrain` u32 of the world-source descriptor, copied to
`NoiseSet+0x194` by `0x14106fde0` at `0x141070dcb`) is compared **inline** in the legacy
generator and its feature passes. Full list of every `[reg+0x194]` read in the generator call
graph (roots `0x1412258c0`, `0x14110c370`, `0x141079920`, `0x14121ed80`, `0x141091360` + all
callees, depth 2; capstone scan of 266 functions; 0x1400c68b1 in `artgame.rs` is an unrelated
`[+0x194]` and is excluded). Source-map names corrected by -0x1000 (map VA = true + 0x1000).

**Values tested: 6, 7, 9, 12, 13, 14, 17, 18, 19, 20, 22, 23, 28, 29, 34, 35.**
Every compare is a threshold (`>=` / `<` / `<=`) or flag (`setae/setb/cmovae`) — no equality
test, no upper bound, no clamp. The highest threshold is **35**.

### Per-site table (OBSERVED)

| site | function (stage) | value | test / branch | effect seen in disasm |
|---|---|---|---|---|
| 0x14103ba41 | 0x14103b880 | 22 | `jae 0x14103ba76` | terrain ≥ 22 branch |
| 0x14104ad03 | 0x14104ace0 terrain/banks.rs:67 | 35 | `jb 0x14104baba` | terrain < 35 skip |
| 0x14104bc7b | 0x14104bc10 terrain.rs | 12 | `jb 0x14104e44e` | terrain < 12 old path |
| 0x14104bd53 | 0x14104bc10 | 29 | `jb 0x14104be11` | < 29 |
| 0x14104bdea | 0x14104bc10 | 28 | `jbe 0x14104be11` | ≤ 28 (same split as 29) |
| 0x14104d3cd | 0x14104bc10 | 29 | load `[r15+0x194]`; `cmp edi,0x1d` | ≥ 29 path |
| 0x14104e8b3 | 0x14104e890 ocean.rs:73 | 14 | `jb 0x141050288` | < 14 skip |
| 0x14104e93a | 0x14104e890 | 29 | `jb 0x14104f419` | < 29 |
| 0x14104f6df | 0x14104e890 | 29 | `jb 0x14104f7fd` | < 29 |
| 0x1410503ce | 0x141050390 relief.rs:87 | 13 | `jb 0x1410509c0` | < 13 skip |
| 0x141050ee5 | 0x141050ed0 | 23 | `jb 0x1410512bb` | < 23 |
| 0x141054681 | 0x1410544a0 relief.rs:1213 | 22 | `cmp` | ≥ 22 gate |
| 0x141057ac0 | 0x1410555d0 | 12 | `jbe 0x141057c75` | ≤ 12 |
| 0x14105894d | 0x1410555d0 | 35 | `cmovae r8d, 0xc3` | ≥ 35 → 195, else old value |
| 0x14105c997 | 0x14105c780 | 22 | `cmp` | ≥ 22 gate |
| 0x14105da8e | 0x14105cfb0 | 20 | load; `cmp eax,0x14` | ≥ 20 gate |
| 0x14105dedc | 0x14105cfb0 | 19 | `cmp` | 19 gate |
| 0x14105f8f5 | 0x14105cfb0 | 9 | load; `cmp eax,9` | 9 gate |
| 0x141061ac7 | 0x141060e50 terrain.rs | 19 | `jbe 0x141061b70` | ≤ 19 |
| 0x14106290f | 0x141060e50 | 20 | `jb 0x1410629d7` | < 20 |
| 0x141062a18 | 0x141060e50 | 19 | `jbe 0x141063185` | ≤ 19 |
| 0x141063f19 | 0x141060e50 | 20 | `jb 0x1410646e5` | < 20 |
| 0x1410647fd | 0x141060e50 | 22 | `jbe 0x141064838` | ≤ 22 |
| 0x14106e632 | 0x14106ced0 terrain.rs | 13 | `jb 0x14106e663` | < 13 |
| 0x14106e701 | 0x14106ced0 | 13 | `jb 0x14106e710` | < 13 |
| 0x14106ef25 | 0x14106eed0 | 12 | load; `cmp eax,0xc` | 12 gate |
| 0x141070dcb | 0x14106fde0 NoiseSet::new | — | `mov [rdi+0x194], eax` | the store of the number |
| 0x141075bdd | 0x141074f90 terrain.rs:1300 | 6 | `ja 0x141075c10` | `r13w=0x3f` (63) default; `> 6` path |
| 0x141075bfd | 0x141074f90 | 7 | `jb 0x141075c41` | `r13w=0x40` (64) + 2nd float const; `< 7` path |
| 0x14107dde5 | 0x141079920 pattern stage | 12 | `jb 0x14107f6ee` | < 12 skips the newer pattern/cavebiome stage |
| 0x1410818cb | 0x14107fdc0 terrain.rs | 19 | load; `cmp eax,0x13` | 19 gate |
| 0x14108209b | 0x14107fdc0 | 23 | load; `cmp eax,0x17` | 23 gate |
| 0x141082117 | 0x14107fdc0 | 34 | `jbe 0x141082b48` | ≤ 34 |
| 0x1410823f6 | 0x14107fdc0 | 23 | `jb 0x141082620` | < 23 |
| 0x141082613 | 0x14107fdc0 | 23 | `jae 0x141082403` | ≥ 23 |
| 0x141082c09 | 0x14107fdc0 | 35 | `jb 0x141080620` | < 35 |
| 0x1410834b6 | 0x14107fdc0 | 29 | `jae 0x141080620` | ≥ 29 |
| 0x141083697 | 0x14107fdc0 | 34 | `jbe 0x1410850ee` | ≤ 34 |
| 0x141084063 | 0x14107fdc0 | 35 | `jae 0x141084076` | ≥ 35 |
| 0x141085547 | 0x141085310 terrain.rs | 12 | `jb 0x141085662` | < 12 |
| 0x141085654 | 0x141085310 | 12 | `jae 0x141085555` | ≥ 12 |
| 0x14108573f | 0x141085310 | 20 | `setae al` | flag terrain ≥ 20 |
| 0x141085866 | 0x141085310 | 19 | load; `cmp eax,0x13` | 19 gate |
| 0x14108636c | 0x141085310 | 12 | load; `cmp eax,0xc` | 12 gate |
| 0x14108663d | 0x141085310 | 22 | `jbe 0x141086698` | ≤ 22 |
| 0x141086787 | 0x141085310 | 23 | load; `cmp eax,0x17` | 23 gate |
| 0x141087cfe/d22/d56/d84/da0/ea3 | 0x141086eb0 terrain.rs | 19 | 6× load; `cmp eax,0x13` | 19 gate |
| 0x141087f22 | 0x141086eb0 | 12 | load; `cmp eax,0xc` | 12 gate |
| 0x141089ac8 | 0x141086eb0 | 35 | `jb 0x141089c02` | < 35 |
| 0x14108b358 | 0x141086eb0 | 20 | `jb 0x14108b3d3` | < 20 |
| 0x14108b878 | 0x141086eb0 | 35 | load; `cmp eax,0x23` | 35 gate |
| 0x14108bad0 | 0x141086eb0 | 19 | `jbe 0x14108a51b` | ≤ 19 |
| 0x14108be26 | 0x141086eb0 | 20 | `jb 0x14108cc5d` | < 20 |
| 0x14108bf8c | 0x141086eb0 | 23 | `cmp` | 23 gate |
| 0x14108c63d | 0x141086eb0 | 35 | load; `cmp eax,0x23` | 35 gate |
| 0x14108ca1f | 0x141086eb0 | 34 | `jbe 0x14108cbe9` | ≤ 34 |
| 0x14108e1a8 | 0x14108e080 terrain.rs | 22 | load; `cmp r14d,0x16` | 22 gate |
| 0x14108f4b2 | 0x14108e080 | 13 | `jb 0x14108fa5a` | < 13 |
| 0x14109fb2c | 0x141091360 fill | 35 | `setae r8b; setb dl` | flags terrain ≥ 35 / < 35 |
| 0x1410a7e05 | 0x141091360 | 34 | `jbe 0x1410a7eba` | ≤ 34 |
| 0x1410a887e | 0x141091360 | 20 | `jb 0x1410a96b0` | < 20 |
| 0x1410a96ca | 0x141091360 | 35 | `jb 0x1410aede5` | < 35 |
| 0x1410b1143 | 0x141091360 | 19 | `jbe 0x1410b1f70`; else `call 0x141035db0` | ≤ 19 skip vs call |
| 0x1410b2200 | 0x141091360 | 22 | `setb cl; shl ecx,5; lea r8d,[rcx+0x40]; add ecx,0x3f` | **terrain < 22 → base height r8d = 0x60 (96), ecx = 0x5f; terrain ≥ 22 → base height 0x40 (64), ecx = 0x3f** |
| 0x1410b2893 | 0x141091360 | 7 | `jae 0x1410b3553` | ≥ 7 |
| 0x1410b418c | 0x141091360 | 22 | `cmovae r9d, 0x1e` | **terrain ≥ 22 → r9d = 0x1e (30), else 0x28 (40)** |
| 0x1410dbde6 | 0x1410dbd80 mineshaft/drifts.rs | 17 | `setae al`; AND with `r9d in 0x3c..0x7f` | mineshaft drift only when terrain ≥ 17 and height 60..126 |
| 0x1410dbee9 | 0x1410dbd80 | 17 | `jb 0x1410dbf64` | < 17 |
| 0x1410dbf58 | 0x1410dbd80 | 18 | `setae al` | flag terrain ≥ 18 |
| 0x141224858 | 0x14121fd80 terrain.rs | 22 | `jbe 0x141224951` | ≤ 22 |

### Value → meaning summary (INFERRED from the gates; all OBSERVED sites above)

The number is a **cumulative feature-version**: a world at version V runs the branches for
every threshold ≤ V. Normal Home = 39 → all gates pass.

| terrain value | what changes (as far as the disassembly shows) |
|---|---|
| ≤ 6 / 7 | terrain.rs:1300 picks `r13w = 0x3f` (63) vs `0x40` (64) and one of two float constants (height boundary) |
| 9 | gate in 0x14105cfb0 (`cmp eax, 9`) |
| ≥ 12 | pattern/cave-biome stage runs (`0x141079920`: `< 12` skips it); several terrain.rs/relief gates flip at 12 |
| ≥ 13 | relief.rs:87 and terrain.rs gates flip at 13 |
| ≥ 14 | ocean.rs:73 gate flips at 14 |
| ≥ 17 / ≥ 18 | mineshaft drifts enabled at 17 (with height 60..126) and 18 |
| ≥ 19 / ≥ 20 | terrain.rs passes and the fill's `call 0x141035db0` (fill: `jbe 19` skips the call) |
| ≥ 22 | **fill base height switches 0x60 (96, for < 22) → 0x40 (64, for ≥ 22)**; `r9d` 0x28 → 0x1e; many terrain.rs gates |
| ≥ 23 | terrain.rs gates (0x14107fdc0, 0x141086eb0, 0x141050ed0) |
| ≥ 29 (≤ 28) | banks/ocean/terrain.rs gates (`cmp 0x1c jbe` = `< 29`, `cmp 0x1d jb` = `< 29`, `jae 29`) |
| ≥ 35 (≤ 34) | highest gates: banks.rs:67, 0x1410555d0 (`cmovae 0xc3`), 0x14107fdc0, 0x141086eb0, fill (`setae r8b`), 0x1410a7e05, 0x1410a96ca |

**Free numbers for a marker:** the legacy generator has no compare above 35 and no equality
test, so every value **≥ 35** (including 39) is behaviourally identical in the legacy fill
and its feature passes — e.g. 36..2^32−1 are free except that the server should avoid 39 if
it wants to distinguish a normal Home. Values 6..34 select different feature sets; 0..5 are
below every gate. The dims/recipe generator does not read `+0x194` at all (pipeline report
§1.3: the recipe path uses `Terrain`/`recipe`, not the terrain number).

---

## 12. Address table (2301)

| item | VA |
|---|---|
| `struct Dim with 27 elements` / FIELDS | `0x142e1d296` / `0x142dcaf50` |
| `struct Recipe with 20 elements` / FIELDS | `0x142e1b…` / `0x142dcba10` |
| `struct Terrain with 16 elements` / FIELDS | `0x142e1e6f3` / `0x142dcc0c8` |
| Dim key→index mapper | `0x140cfa7b0` |
| Dim field jump table | `0x142e1a688` (28 dwords, base-relative) |
| **parse_Dim** | **`0x1412d4330`** |
| **parse_Recipe** (twins) | **`0x141311c80`**, `0x1413988e0` |
| **parse_Terrain** (twins) | **`0x141315940`**, `0x14139c5a0` |
| Terrain key→index mapper / jump table | `0x140cfc190` / `0x142e1aab8` (17) |
| **parse_Pattern** (twins) | **`0x140cf3de0`**, `0x140cf41e0` |
| Pattern variant identifier | `0x140cfbab0` (table `0x142dcbc58`) |
| Kind variant identifier | `0x140cfae60` (table `0x142dcb328`) |
| Theme/Deal variant identifier | `0x1413f4c90` (table `0x142e44a58`) |
| Liminal variant identifier | `0x140cfc740` (table `0x142dcc408`); wrapper `0x140cf8650` |
| enum parse wrappers | trees `0x140cf6850`, caves `0x140cf6260`, biomes `0x140cf5870`, structures `0x140cf6c60`, mountains `0x140cf4ad0` |
| `Option<Recipe>` parser | `0x140a21330` |
| `Option<Custom>` / dimension-pack entry parser | `0x140a1f130` |
| `Option<u32>` (original_version) parser | `0x140a23650` |
| string parser / u8 parser / f32 parser / bool parser | `0x1412b6e20` / `0x14129f6a0` / `0x14129f810` / `0x1412b2b10` |
| u16 parser (`extras`) / u32 parser (`terrain_version`) / u64 parser (`seed`) | `0x141273b00` / `0x141273c70` / `0x141273de0` |
| sky/fog array parser / lands vec parser | `0x1412b4040` / `0x1412b22f0` |
| Dim serializer | `0x140ceecd0` |
| Dim/Recipe/Terrain expecting helpers | `0x140cef190`, `0x140cf2dc0`, `0x140cf7640` |
| `World.terrain_version` write (new world = 39) | `0x141939ea4` |
| `World.terrain_version` read/threshold (`cmp eax,5; jbe`) | `0x14121cc12` / `0x14121cc18` |
| Realm VARIANTS table [home, hall, dimension] | `0x142e55ea0` |
| Realm compare chain / unknown-variant path | `0x14086c7b0..0x14086ca7b` / `0x14086c84d`, `0x14086c927` |
| `Realm::Home` / `Realm::Dimension` descriptors | `0x14272e870` / `0x14272fde0` |
| `NoiseSet+0x194` store (terrain number) | `0x141070dcb` (in `0x14106fde0`) |
| terrain-number compare sites | see §11 (53 direct + 30 load-then-cmp sites) |

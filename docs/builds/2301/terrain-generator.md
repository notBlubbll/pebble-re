# Terrain generator (build 2301)

Static reverse engineering of the client's world generator in the 2301 image
(`%TEMP%\opencode\Pebble-2301\Pebble\Pebble.exe`, SHA-256 `ec7ed143…a119d9`), done on
2026-12-24. 2103 has the same generator functions and the same enum tables; only addresses
moved (section 9).

Three detailed reports hold the evidence (decompiled lines, digests, corpus tables); this page
is the map:

- `.opencode-findings/2301/terrain-generator-pipeline.md` - the generator, stage by stage
- `.opencode-findings/2301/dimension-parameters.md` - every field and enum of a dimension record
- `.opencode-findings/2301/flat-world-strategy.md` - flat-world analysis and decision

Status tags used throughout: **OBSERVED** (bytes / disassembly / decompile in the exe),
**INFERRED** (deduced, not proven by the code), **CORPUS** (read from real records).

## 1. Summary

1. The client has **three generators**, chosen by a *world-source descriptor*:
   the **legacy seed generator** (Homes; `seed` + a numeric terrain *version*), the
   **dims/recipe generator** (dimension records), and a **built-in flat builder** (the
   dimension lab and previews).
2. The numeric `terrain` of a Home is the **world terrain version**, not a preset index. 39 is
   what a new world gets; the generator compares it against thresholds (section 3.4).
3. Homes are 156×156 chunks of noise on a torus, generated chunk by chunk inside a 12×12-chunk
   window: height grid → pattern → a single monolithic fill → ~20 feature passes → tidy.
4. Dimension records are strict: 27 top-level fields (12 required), 13 terrain patterns, 6
   kinds; an unknown variant or key rejects the whole record (section 7).
5. **No record and no terrain number makes flat terrain** - both generators are noise-driven
   and the dimension height has a base-noise term no parameter removes (section 8.1).
6. The client **already contains a complete flat world builder** - it is the client's private
   **Test world**, which the debug overlay calls **"Superflat"** (section 8.2). No realm record
   selects it, but the `switch_test_realm` → `test_realm_changing` handshake does (section
   8.3). Using it is the recommended route for a flat Creative Home.

## 2. Generator dispatch

The generator never sees the `joined` frame or a record directly. It sees a descriptor copied
into the World at `+0x900` (0x1c0 bytes) - OBSERVED in `0x14179bb00` and `0x141731030`:

| offset | type | meaning |
|---|---|---|
| +0x00 | u64 | tag: `-1` = legacy seed world; anything else = dims descriptor |
| +0x08 | u64 | seed (the generator masks it to 48 bits) |
| +0x10 | u32 | terrain number (terrain version) |
| +0x14 | u8 | flag byte (6th argument of the legacy generator) |

```
if (tag == -1) generate_chunk_legacy(&result, seed, terrain, cx, cz, flag, 0);   // 0x1412258c0
else            generate_chunk_dims(&result, &desc, cx, cz, ...);               // 0x141203d10
```

Two callers reach both: the chunk-probe wrapper `0x141731030` and the big stream wrapper
`0x14179bb00`. The legacy generator additionally runs on a worker job
(`0x14160d2d0` → `0x1415083b0` → `0x14121d4c0` → `0x1412258c0`).

## 3. The legacy seed generator (Homes)

### 3.1 Per-chunk pipeline - `0x1412258c0(out, seed, terrain, cx, cz, flag, probe)`

OBSERVED call order (decompile of `0x1412258c0`):

| # | call | stage |
|---|---|---|
| 1 | `0x14106fde0(&world_noise, seed, 156, 1, terrain)` | world `NoiseSet` on a 156×156-chunk torus |
| 2 | `0x14106fde0(&local_noise, seed, 12, 0, terrain)` | local `NoiseSet` |
| 3 | `0x14106fde0(&chunk_noise, seed ^ K1·wx ^ K2·wz, 12, 0, terrain)` | per-chunk salted set (`wx = cx mod 156`, `wz = cz mod 156`) |
| 4 | `0x14121e9a0` | chunk origin / base struct |
| 5 | `0x14121ed80` | **height / relief grid** for the 12-chunk window (15 octaves via `0x1410512f0`) |
| 6 | `0x1410ce3a0` → `0x141079920` | biome cells → **pattern stage** (skipped when `terrain < 12`) |
| 7 | `0x141091360` | **terrain fill** - one 150,904-byte function that writes every terrain block |
| 8 | `0x14116b4e0` ×4 | post-fill passes |
| 9 | spawn camp, beach spawn, caves, trees, rocks, … | feature passes |
| 10 | `0x140d43b70` and siblings | structures; mineshaft geology / drifts / trestles |
| 13 | `0x14121adc0` | streaming post-pass |
| 16 | `0x14104e890` | ocean mask |
| 19 | `0x140e80820` | **tidy** (final cleanup) |
| 21 | `0x1412258c0(…, probe = 1)` | recursive call for the neighbouring chunk (seam features) |

The result is copied into a **0x1988-byte chunk result** (`memcpy 0x1868` at `0x1412289bc`).
The fill `0x141091360` is too large for the decompiler; its phases were grouped from its 934
calls: setup → column/height pass → surface materials → mineshaft pre-pass → terrain stages A
and B → caves and cave biomes (`0x1410cf050`) → relief (`0x1410555d0`) → foliage / ore / detail
→ terrain stage C → ocean (`0x1410d5f60`) → shore / beach / fishing → final detail pass.
Every block write goes through `0x141923c50` (section write) or `0x1419256b0` (`set_block`).

### 3.2 Height - `0x1410512f0`

Per octave: noise samples blended by a smoothstep → amplitude × −2.4 → added to a base →
clamped to `[min, 127]` → **linearly interpolated through a 128-entry relief curve table**
(`arg4[floor] .. arg4[floor+1]`). OBSERVED.

### 3.3 Noise - `src/noise.rs`

- **Java-Random Perlin.** `Noise::new` (`0x1410c2a10`) shuffles a 256-entry permutation table
  with the `java.util.Random` LCG (`state = state·0x5DEECE66D + 0xB mod 2^48`).
- Seed scramble: `(seed & 0xFFFF_FFFF_FFFF) ^ 0x5DEECE66D` - **only the low 48 bits of a world
  seed affect terrain** (the bit-63 marker of the flat-world work is therefore inert).
- A `NoiseSet` (`0x14106fde0`) holds 11 `Vec<Noise>` of lengths 16, 16, 8, 4, 4, 10, 16, 8, 4,
  4, 2 (92 instances); it stores the seed at `+0x118/+0x120`, the size in blocks at `+0x188`,
  the centre offset at `+0x18c` and the **terrain number at `+0x194`**.
- Per-feature seeds are salted (`^0x3a7e`, `^0x3a7f`, `^0x5deece66d`, `0x50fcbed73 ^ seed`, …).

### 3.4 What the terrain number does

It is compared against **thresholds** in the fill and the passes (never for equality, no upper
bound). OBSERVED compare sites in `dimension-parameters.md` §11:

| terrain version | effect |
|---|---|
| 6 / 7 | `terrain.rs:1300` picks 63 or 64 and one of two float constants |
| 9 | gate in `0x14105cfb0` |
| ≥ 12 | pattern / cave-biome stage runs (`< 12` skips it) |
| ≥ 13, ≥ 14 | relief / terrain.rs gates; ocean gate |
| ≥ 17, ≥ 18 | mineshaft drifts enabled (≥ 17 also needs height 60..126) |
| ≥ 19, ≥ 20 | terrain.rs passes; `≤ 19` skips one call in the fill |
| ≥ 22 | **fill base height 96 below, 64 from here up**; many terrain.rs gates |
| ≥ 23, ≥ 29 | terrain.rs gates; banks / ocean gates |
| ≥ 35 | the newest behaviour (banks.rs:67, fill `cmovae`) |
| any ≥ 35 | identical - 39 (a new Home) is not special |

## 4. The dims/recipe generator (dimensions)

`0x141203d10(out, desc, cx, cz, …)` (`src/dims/streaming.rs:83`) - OBSERVED call order:
record build `0x140d675c0` → `World::new` → **recipe resolution `0x140d13000`** (a 0x98-byte
`Terrain` parameter struct) → cave biomes `0x141264940` → `0x140d59c60` → dimension pack
`0x1411f8b70` → rich `0x1411d47c0` → `0x140db7330` → **custom `0x1411fba50`** →
lab/regions `0x140ea4910` → lab/hallway `0x1417c0b00` → `0x141260730` → `0x140b1b9d0` → …

- `kind` selects a builder through a jump table at `0x142e080e0` on `desc+0x175`: 0 →
  `0x140d675c0`, 1 → `0x140d6ded0` (Hell), 2 → `0x140d6c1f0`, 3 → `0x141208328`, 4 →
  `0x1417b7430` (Overworld). The mapping from the six `kind` variants to these indices is not
  fully determined; `void` gives no base terrain.
- The Overworld height function `0x141715cb0` → `0x14188d120`: an octave loop over `octaves`
  (u8, min(·, 6); **0 gives NaN**), `noise_cells` (u8, `max(1, ·) << octave`), `persistence`
  (f32, clamped to [0, 1]), `ridge` (blend `n + ridge·(0.6 − 1.6|n| − n)`), then `mountains`,
  then `clamp01(0.55 + norm)·shape + relief·norm` **plus a base-noise term** (seeds `0x2ad` /
  `0x2ae`). That last term is why no parameter yields a constant height.
- `terrain.solids` is `SolidSpacing{minimum_size, maximum_size, altitude_spread}` and
  `terrain.block_grid` is `GridSpacing{horizontal, vertical}` - feature spacing, not literal
  blocks. Neither offers a block palette.
- The Hall is a dims realm built by the lab modules (`lab/regions.rs`, `lab/hallway.rs`).

## 5. World data layout

| item | value |
|---|---|
| `World` struct | 0x1868 bytes; `size` u32 @+0x1844, sections ptr @+0xac8, len @+0xad0, descriptor @+0x900 |
| world size | `size` chunks per side (`size << 4` blocks) |
| world height | **128 blocks** (y 0..127, 8 sections of 16) |
| sections | `size·size·8` slots × 32 bytes; slot = `(z·size + x)·8 + y` |
| section slot | layer 0 = blocks, layer 1 = light / aux |
| block layer | `kind: u8` (0 = uniform with `state: u16`, 1 = full with 4096 `u16`), cell order `(x&15) \| ((z&15)<<4) \| ((y&15)<<8)` |
| block state | `u16`: **block id = state >> 6**, low 6 bits = metadata |
| known states | bedrock `0x240` (id 9), stone `0x40` (1), dirt `0xc0` (3), grass `0x100` (4) |
| chunk result | **0x1988 bytes** = `World` (0x1868) + 0x120 metadata; blocks are final right before the copy |

## 6. Threading and hooks

The generator is thread-agnostic: it takes `seed` / `terrain` / chunk coordinates as
arguments and touches only its own stack, a loadbar span global and std thread-locals. A hook
that needs the per-world context reads it from the arguments (`rdx` seed, `r8d` terrain of
`0x1412258c0`; the descriptor at `World+0x900`) or sets a thread-local at the entry of the same
call. The worker-pool size was not determined.

## 7. Dimensions: the complete parameter space

From `dimension-parameters.md`. Record parser `0x1412d4330` (key mapper `0x140cfa7b0`, jump
table `0x142e1a688`); the record is the Rust struct **`Dim` with 27 fields**.

**Realm kinds on the wire** (`joined.realm`, the `join` frames): only **`home`** (`{owner}`),
**`hall`**, **`dimension`** (`{key}`). No lab, custom or test realm exists.

**`Dim` (27 fields).** Required: `key`, `name`, `seed` (u64), `kind`, `gravity`, `day`,
`hour` (f32), `sky` and `fog` (`[f32; 3]`), `poison`, `ocean` (bool), `lands` (int list).
Optional with defaults: the u8 flags `form`, `extras`, `ores`, `mix`, `mobs`, `beds`, `haze`,
`weather`, `flavour`, `sets` (0), `haunted` (false), `custom`, `original_version`,
`terrain_version` (u32, default 1).

**`recipe` (20 fields)**: `version`, `liminal`, `palette`, `terrain`, `daylight{start, speed}`,
`weather{phases[{phase, ticks}], offset_ticks}`, `atmosphere{sky, clouds, void?}`,
`surfaces`, `poison_air`, `ambient`, `mobs{only, hostile_pigs, pose, winged, quiet_arrival,
solitary, reverse_walkers, sunlit_hoppers, big_jelly}`, `world_rules{silk_harvest, drop_blocks,
liquid_up, cave_low_gravity, lightning{daylight, from_void, target}}`,
`gravity_flip_ticks`, `slow_breath_at_rest`, `trim` (u32), `materials{stone, accent, wood,
ore[]}`, `loot{family, quantity}`, `deal`, `burns`.

**`recipe.terrain` (16 fields)**: `pattern`, `solids`, `block_grid`, `biome_cells`, `biomes`,
`relief`, `noise_cells`, `octaves`, `persistence`, `ridge`, `mountains`, `cave_roof_patches`,
`cave_scale`, `trees`, `structures` (floats are f32).

**Every enum** (OBSERVED from the serde variant tables in `.rdata`):

| enum | variants (payload) |
|---|---|
| `kind` | `Sky`, `Hell`, `Void`, `Hall`, `Hub`, `Overworld` |
| `terrain.pattern` | `Natural`; `Stripes{bands, along_x}`; `FoldedStripes{width, folds, bend}`; `CrossingStripes{width, cross}`; `FaultedStripes{width, seams, offset}`; `ContourStripes{pitch}`; `VerticalStripes`; `WaterlineStripes`; `TicTacToe{repeats, rotation}`; `IslandGrid{step, lift}`; `HollowMoons{span, crust, openings}`; `Plates{thickness, clearance}`; `Spiral{turns, arms, width, rise, clockwise}` |
| `terrain.mountains` | `Natural`; `Sawtooth{period, rise}`; `Ripples{period, arc}`; `Crossed{width, bearing}` |
| `terrain.biomes` | `Natural`, `Pockets`, `Patchwork`, `SuperRegions`, `ClimateLanes`, `VerticalStack`, `CaveLevels`, `Checkerboard` |
| `terrain.caves` | `Narrow`, `Chambers`, `Labyrinth`; `Pockets{diameter, wall}`; `Honeycomb{radius, joins}` |
| `terrain.trees` | `Natural`, `Rainbow`, `Inverted` |
| `terrain.structures` | `None`, `Scattered`, `Dense` |
| `recipe.palette` | `Natural`; `Coordinated{hue: f64, scheme}`; `Free` - scheme `Analogous`, `Complementary`, `Monochrome` |
| `recipe.fog` | `Legacy`, `Clear`; `Light{reach}`; `Heavy{reach}`; `Banks{cell, reach, seed}` |
| void sky | `Classic`, `Empty`, `Curved`, `Fixed`, `Changing{hue, period_seconds}` |
| weather phase | `Clear`, `Cloudy`, `Rain`, `Snow`, `Thunder`, `PoisonRain`, `FireRain`, `PotionRain{effect}` - effect `Healing`, `Regeneration`, `Swiftness`, `Leaping`, `NightVision`, `Strength`, `Mana`, `FireResistance`, `Confusion`, `Levitation` |
| `recipe.ambient` | `None`, `Dust`, `Embers`, `Spores`, `Stardust`, `AirFish`, `OutlineFish`, `Butterflies` |
| `recipe.surfaces` | `Normal`, `Glass`, `Crystal`, `Jelly`, `Liquid`, `Ice`, `Flowing`, `Potion`, `Time`, `Dissolves`, `Breaks`, `Corrupted`, `Fertile`, `Wavy`, `Particle`, `Burns` |
| `loot` | family `Overworld`, `Dungeon`, `Village`, `Hell`, `Sky`; quantity `Normal`, `Stacks`, `Single` |
| `recipe.deal` | `Themed(theme)`, `Wild`, `Loose` - theme `Storm`, `Featherlight`, `Topsy`, `Glasswork`, `Blight`, `Ember`, `Dream`, `Stillness`, `Giants` |
| `recipe.liminal` | `Natural`, `Backrooms`, `ArcadeAtrium`, `ReplicaGrid` |
| `mobs` / rules | pose `Upright`, `Sideways`, `Inverted`; only `Pig`, `Skeleton`; lightning target `Ordinary`, `NearPlayer`, `Player` |

**Authoring rules** (what a server may send):

- No key-format validation; `key` and `name` are any string.
- **Unknown enum variant, unknown struct key, duplicate key or missing required field reject the
  whole record.**
- `u8` fields reject values above 255; floats accept anything; there is no semantic clamp.
- Enums are externally tagged: `"Unit"` or `{"Variant": {...}}`; struct payloads also accept a
  positional array.
- `terrain_version` is stored as sent and only gates generator behaviour.
- Corpus (`worlds/hub/hub_portals.json`, 8 records): kinds Sky 2 / Overworld 3 / Void 1 / Hell 2;
  patterns Natural / Stripes / CrossingStripes; all five caves; `terrain_version` 8 (6) and 33
  (2).

## 8. Flat worlds

### 8.1 No record is flat (route A - fails)

OBSERVED in both generators: the legacy height is noise through a relief curve; the dims
Overworld height keeps a base-noise term when `relief` is 0. None of the 13 patterns is a flat
mode; `solids` / `block_grid` are spacing options; `kind: void` gives an empty world, not a
floor. `octaves: 0` produces NaN.

### 8.2 The client's own flat builder - "Superflat"

OBSERVED in `src/worldgen.rs` (2301; 2103 addresses in brackets):

| function | 2301 | 2103 | what it does |
|---|---|---|---|
| `flat_world(out, size)` | `0x1407fbeb0` | `0x14132b700` | bedrock y=0, stone y=1..63, air y=64..127; sections 0 and 3 full from a static template, 1 and 2 uniform stone, 4..7 uniform air |
| `flat_world_with_features(out, size, seed)` | `0x1407fd660` | `0x14132ceb0` | the same, then 14 features scattered around the centre at y=64 (the dimension lab base) |
| chunk-result wrapper | `0x1417aa3a0` | `0x141ac1490` | wraps `flat_world(&world, 12)` into the 0x1988 chunk-result layout |

The client's own name for such worlds is **Superflat**: the debug overlay `0x140047400` prints
`Biome: Superflat` by default and only switches to `Unclassified` / a biome name for a legacy
seed world (`*(client+0x29e0) == -1`) or to `Dimension` for a record world.

The lab is part of the dimensions feature: the Dimensions tab says `No dimensions yet - Throw a
signed book into a portal`, lists dimensions `by {author}` with favourites, and shows
`Dimension palette · {place}`. Two wire frames belong to it: `ClientMessage::BuildCarry`
(3 fields) and `ServerMessage::LabCarry` (2 fields).

### 8.3 What selects the flat builder

**Verdict - not selectable through a realm record.** The flat builder is the client's own
**private Test world** and its world-preview generator:

- The debug overlay prints `Superflat` iff `(client+0xaf44 == 1 && client+0xaf38 != 0)` or
  `(client+0xaf40 == 1 && realm id == ".creative-test:00000000000000000000003026121811")` - a
  compile-time 47-byte constant (`0x142e5ed40`) compared byte for byte in five places. No
  `joined`-frame field feeds that id or those flags.
- The Test world is toggled client-locally by the stock **`/test`** command (handler
  `0x1403ff380` case 5 → `0x1401a2960`; help text `… /test switches between your private Test
  world and your current realm`), the homes menu (`0x140463f70`) and the art screen
  (`0x1402200d0`). Test-realm state lives at `client+0xaf38 / 0xaf40 / 0xaf44`.
- `src/multiplayer/test_realm.rs` (`0x1401a22f0`) handles the server's **`TestRealm`** message
  (ServerMessage variant 0x142) and `TestRealmRejected`; the realm id stays client-side.
- Callers of the builder: the world-preview / quick-cross job (`0x141509f60`, flat branch when
  `request+0x1c != 0` → `0x1417aa3a0` ← `0x14160e6e0` ← `0x14151eea0` ← `0x14173e120`, called
  from `quick_cross.rs` and `world.rs:371`) and the preview generator `0x141935e80` →
  `0x1407fd660` ← `0x140d79ea0` (`dims.rs:2771`, loading screen). `flat_world` takes `size` as a
  parameter (any size in chunks); only the wrapper hard-codes 12.

**The wire protocol that reaches it (already in this project):** the client sends a batch of
`switch_test_realm` frames (snapshot pages); the server answers `test_realm_changing` after the
last page (or `test_realm_rejected`), and the client switches into its private Test world. The
stock client refuses `/test` with `The private test realm is only available to the server
owner.` (owner gate `0x1401a2970` on 2301); our `test-realm` mod skips that gate. The C#
server implements the handshake behind profile flag **`TestRealm`** (default off:
`HandleSwitchTestRealm`, `GameServer.Features.cs`); the Python server behind
`PEBBLE_MOD_TEST_REALM=1`. The official server rejects everyone but its owner.

**Not yet observed:** a real client entering its Test world on our server - what the world
looks like, whether it is creative mode, how its edits are stored (the snapshot pages are
currently discarded), and the return path.

### 8.4 Routes, ranked

| route | idea | verdict |
|---|---|---|
| **D (recommended)** | make the Creative Home the client's own **private Test world** (the Superflat world) through the existing `switch_test_realm` → `test_realm_changing` handshake (server flag `TestRealm`, client mod `test-realm`) | the game's own client-generated flat creative world; no new generator code - needs one live run to see what it gives |
| D′ | if the Test world cannot be used as a home: a hook that **redirects the generator call** into `flat_world` / the wrapper for the marked Creative Home (at the dims generator boundary: `0x141203d10`, callers `0x141731085`, `0x14179c6e0`, recursive `0x141206898`) | structurally clean - the builder writes the engine's canonical World and the same 0x1988 chunk result |
| B | the round-4 mod fixed: seed bit 63 as marker, post-generation flatten moved to the **dims** generator | works, but rewrites blocks after every feature pass ran |
| C | the server-streamed template (`flat = "stream"`) | shipped fallback; finite 128×128; needs no mod |
| A | record-only parameters | impossible (§8.1) |

### 8.5 Recommended steps

1. **Live-test route D first.** Lab with `TestRealm` on, one real client, type `//test` (the
   double slash reaches the stock `/test` through the slash-prefix mod). Watch for the
   `switch_test_realm` batch, the `test_realm_changing` reply, then the client's frames from
   the Test world; capture the game's own screenshot. Record: flat or not, game mode, what the
   snapshot pages contain, how `/test` returns.
2. If the Test world is a usable home: wire `/enter-creative` to it (the restriction already
   limits a creative player to the Hub and one realm), decide where the snapshot pages are
   stored, and turn `TestRealm` on.
3. Otherwise implement D′: replace the post-generation flatten in `mods/flat_world` with a
   generator-boundary redirect (marker = seed bit 63, inert for the 48-bit noise).
4. Align the ground level whichever route is used: the builder tops out at stone y=63 (feet
   y=64) while the streamed template has grass at y=64 (feet y=65).
5. Keep `flat = "stream"` as the default until the live proof passes.

### 8.6 Why the round-4 mod did not work

OBSERVED in the 11:31 live run: the Creative Home is a **dimension record**
(`custom.kind: "overworld"`, `terrain: 8`), so the client generates it with the **dims
generator** and its kind-4 builder `0x1417b7430`. The mod had hooked the legacy Home generator
(`0x1412258c0` / `0x141091360`), which is never called for that realm - its hooks never fired,
and the screenshots showed ordinary dimension hills.

## 9. 2103 versus 2301

Every generator function has the same size in both builds (noise, pattern, fill, tidy, recipe,
flat builder - table in `terrain-generator-pipeline.md` §6), and every enum table is the same
list. Only addresses moved; the only struct-field changes are `World.size 0x1814 → 0x1844` and
`World.wrap 0x1830 → 0x1860` (`offsets.md`).

## 10. Address table (2301)

| role | 2301 |
|---|---|
| chunk-probe wrapper / big stream wrapper | `0x141731030` / `0x14179bb00` |
| legacy per-chunk generator | `0x1412258c0` |
| legacy whole-world generator | `0x14110c370` (top level `0x1410f8780`) |
| `Noise::new` / `NoiseSet::new` | `0x1410c2a10` / `0x14106fde0` |
| height grid / per-octave height | `0x14121ed80` / `0x1410512f0` |
| biome cells / pattern stage | `0x1410ce3a0` / `0x141079920` |
| terrain fill | `0x141091360` |
| cave biomes / relief / ocean | `0x1410cf050` / `0x1410555d0` / `0x1410d5f60` |
| structures / tidy / streaming post | `0x140d43b70` / `0x140e80820` / `0x14121adc0` |
| set_block / get_block | `0x1419256b0` / `0x1410c60b0` |
| dims generator / recipe resolution / custom | `0x141203d10` / `0x140d13000` / `0x1411fba50` |
| Overworld height | `0x141715cb0` → `0x14188d120` |
| flat builder / with features / wrapper | `0x1407fbeb0` / `0x1407fd660` / `0x1417aa3a0` |
| debug overlay ("Superflat") | `0x140047400` |
| record parser / recipe / terrain / pattern | `0x1412d4330` / `0x141311c80` / `0x141315940` / `0x140cf3de0` |
| realm kind compare chain | `0x14086c7b0` |

## 11. Not determined

- The per-octave weight formula of the legacy height (`persistence`'s numeric application).
- The worker-pool size and spawn site of the legacy job.
- The mapping of the six `kind` variants to the five dims builder indices.
- The exact field mapping of the `Biomes` payloads and `VoidSky::Fixed`'s field.
- The wire fields of `TestRealm`, `BuildCarry` and `LabCarry`, and what the `switch_test_realm`
  snapshot pages contain.
- A live run of the private Test world on our server (what it looks like, its game mode, the
  return path).
- The meaning of each terrain-version gate beyond the branch and constants shown.

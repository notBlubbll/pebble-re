# World generation and world data

Current target: `Pebble.exe` build `2026121602`, SHA256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`
(45,645,824 bytes, image base `0x140000000`; PE32+ x86-64, Rust, stripped).
Earlier analysis in this document targeted SHA256
`5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`; those offsets and
observations are kept as historical unless a section says they were re-derived for
`2026121602`. The game is closed-source; everything below is recovered
from the shipped binary, the extracted content tables and captured protocol frames.
`offset 0x…` means a **file offset into `Pebble.exe`** unless stated otherwise.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001` (`Pebble.exe`, 54,460,928 bytes) writes **world/terrain
version `0x27` (39)** for a newly built world (1602: `0x21` = 33) and the
`World` struct grew by **`0xF0`** (`World+0x1724` -> `+0x1814` size,
`+0x1738` -> `+0x1828` version, `+0x173F/0x1740` -> `+0x1830/0x1831` wrap flags,
section vector `+0x0/+0x8` -> `+0xAC8/+0xAD0`). Layout widths (78/24/156/156),
the default 2496-block network world, the vertical limit (y < 128) and the
PBW1 horizontal limit (1..256) are **unchanged**. The built-in dimension pack
is **byte-identical**, `Dim` (27) and `Terrain` (16) are unchanged, and `Book`
grew from 20 to **21** elements (`dungeon_maps` replaces `visited`).
Function moves, evidence and gaps: [`docs/builds/2001/world-dimensions.md`](../../builds/2001/world-dimensions.md).

## 1. A world is a function of `seed` + `terrain`

Every message that hands a player a world carries the same two values:

| frame | fields | evidence |
|---|---|---|
| `welcome` | `home_seed`, `home_terrain` (plus `mirror`) | `_re/captures/handshake.log:7` |
| `joined` | `seed`, `terrain` (plus `revision`, `editable`) | `_re/captures/handshake.log:60` |
| `dimension_directory` / `dimension_added` entry | `seed`, `terrain` (plus `key`, `title`, `custom`) | `_re/captures/handshake.log:19`, `_re/captures/session-20261212-224756.log:1389` |

Sanitized shapes based on `_re/captures/handshake.log:7` and `:60`; the seed
below is synthetic, not the captured world seed:

```json
"home_seed":42,"home_terrain":8,"mirror":false
```

and:

```json
"seed":42,"terrain":8,"revision":57,"editable":true
```

The serde field runs in the binary match: `version player reconnect home_seed home_terrain
mirror` for `Welcome` (`offset 0x2146c38`) and `realm seed terrain revision editable` for
`Joined` (`offset 0x2148100`). `DimensionInfo` has five fields including `key`, `title`,
`terrain` and `custom` (`offset 0x21452e5`); frames also carry `seed`.

The terrain generator itself is parameterised by a `Terrain` record with 16 fields
(`offset 0x1f37c70`):

```
pattern solids block_grid biome_cells biomes relief noise_cells octaves persistence
ridge mountains cave cave_roof_patches cave_scale trees structures
```

That is a noise/octave-based procedural generator (octaves, persistence, ridge, cave
scales, biome cells), not a stored voxel map. The client can rebuild a world from the key
alone: the in-game help says

- `Use /new world to regenerate the current seed.` (`offset 0x1f1abdf`)
- `/new [world] regenerate the current world from the same seed and start with a fresh
  inventory` (`offset 0x1f1c196`)

For backward compatibility the client also keeps old generator output behind an
environment switch: `PEBBLE_OLD_TERRAIN` (`_re/extracted/panic_anchors.txt:500`), and the
saved dimension record carries a `terrain_version` field (`offset 0x1f36bf2`).

## 2. Why a realm needs only a small overlay

The server does not ship the world. It ships the key (`seed`+`terrain`), an edit-set
version (`revision`) and the edits themselves:

- `joined` carries `revision` and `editable` (`_re/captures/handshake.log:60`).
- The block snapshot for the whole home world is
  `block_snapshot_cells` with `"revision":57 … "complete":true`
  (`_re/captures/handshake.log:78`). Its `cells` payload decodes to **273 bytes** of a
  packed cell stream (see §5), not a voxel dump.
- Later changes arrive as `blocks_changed` with only the changed cells
  (synthetic ID and coordinates):

```json
{"type":"blocks_changed","realm":{"kind":"home","owner":"…"},"revision":61,
 "by":"<player-id>","edits":[{"position":[1,2,3],"state":2503}]}
```

(`_re/captures/session-20261212-224756.log:1395`)

- The client uploads edits with `edit_blocks` (synthetic coordinates):

```json
{"type": "edit_blocks", "realm": {"kind": "home", "owner": "…"},
 "edits": [{"position": [1, 2, 3], "state": 3206}, {"position": [1, 3, 3], "state": 3222}]}
```

(`_re/captures/server-20261212-231041.log:376`)

- Upload is batched and must be confirmed. The client warns:
  `Pebble could not confirm all realm edits before disconnecting. wait briefly between
  realm block batches` (`_re/extracted/panic_anchors.txt:263`, `src/multiplayer/realms.rs`).

The client binary contains a save layer referencing block data and edit files. From
`_re/extracted/panic_anchors.txt:257` (`src/save.rs`):

```
player.json  load: blocks dungeons.json boxes.json portals.json bombs.json
```

and `_re/extracted/panic_anchors.txt:260`:

```
load: player, mobs dims.json shops.json menus.json
```

with `edits.json`, `props.json`, `carts.json`, `boats.json` alongside. Blocks are stored
compressed as `world.bin.gz` (`_re/extracted/panic_anchors.txt:92`,
`_re/extracted/panic_anchors.txt:557`: `gz.tmp (in the background) gzip + write the blocks`).

These client save paths do not establish the official server's internal files or
persistence implementation. In the sampled multiplayer session the base world
is built from `(seed, terrain)` and server messages supply an edit overlay and
its `revision`; other per-realm state has separate message families.

## 3. Terrain presets

The client embeds a JSON array of **300 terrain presets** at `offset 0x20cb008` through
`offset 0x20d860a`. Each row is:

```json
{"id":"world-pillar-forest","name":"Pillar Forest","category":"terrain",
 "group":"Pillars and Stone Towers","parameters":"pillar diameter 3–11, cluster density 6–16 per region"}
```

(quoted from the table; the same 300 rows are in `_re/extracted/embedded_tables.jsonl`).
The array parses as valid JSON with exactly 300 rows, all `"category":"terrain"`; they are
organised as 30 groups × 10 presets. Group order and first-row offsets:

| # | group | offset | # | group | offset |
|---|---|---|---|---|---|
| 1 | Primary Landforms | 0x20cb00e | 16 | Cavern Networks | 0x20d18f7 |
| 2 | Island Arrangements | 0x20cb64d | 17 | Cave Entrances | 0x20d1fd0 |
| 3 | Continents and Land Boundaries | 0x20cbd22 | 18 | Cavern Interiors | 0x20d2703 |
| 4 | Mountain Silhouettes | 0x20cc47b | 19 | Subterranean Rock and Drainage | 0x20d2e09 |
| 5 | Valleys and Canyons | 0x20ccb64 | 20 | Rivers and Watersheds | 0x20d35cf |
| 6 | Pillars and Stone Towers | 0x20cd217 | 21 | Coastal Forms | 0x20d3cf4 |
| 7 | Plateaus and Terraces | 0x20cd8f5 | 22 | Seas and Water Layouts | 0x20d4373 |
| 8 | Arches and Overhangs | 0x20cdfb6 | 23 | Wetlands and Inland Water | 0x20d4ac7 |
| 9 | Crater and Basin Shapes | 0x20ce6a8 | 24 | Ice and Snow Forms | 0x20d51f0 |
| 10 | Erosion and Ground Texture | 0x20cedfe | 25 | Volcanic Terrain | 0x20d58e3 |
| 11 | Striped Surfaces | 0x20cf530 | 26 | Biome Scale and Assignment | 0x20d5faa |
| 12 | Cellular Patterns | 0x20cfbfe | 27 | Biome Edges and Transitions | 0x20d674d |
| 13 | Curved Patterns and Motifs | 0x20d02d5 | 28 | Elevation and Exposure Biomes | 0x20d6ef7 |
| 14 | Rock Layers and Material Distribution | 0x20d09d4 | 29 | Traversal Surfaces | 0x20d76e3 |
| 15 | Crystal and Stone Geometry | 0x20d11c5 | 30 | Terrain Transformations and Seams | 0x20d7e1f |

Named families requested in the brief, verbatim from the table:

- **Pillars and Stone Towers** (`offset 0x20cd217`): Pillar Forest, Monolith Field,
  Hoodoo Clusters, Leanstone Towers, Forked Spires, Honeycomb Columns, Column Gates,
  Stacked Cairns, Broken Needles, Curtain Columns.
- **Valleys and Canyons** (`offset 0x20ccb64`): Slot-Canyon Maze, Hanging Valley,
  Braided Gorge, Reversed Valley, Terrace Canyon, Suture Chasms, Half-Pipe Valley,
  Blind-End Gorges, Crisscross Arroyo, Box Canyon Arcade.
- **Primary Landforms** (`offset 0x20cb00e`): Cubes, Spheres, Skyblock, 3D Block Grid,
  Cave-Only, Tic-Tac-Toe Islands, Island Grid, Unbroken Land, Hollow Moons, Stone Canopy.

The `parameters` strings are descriptive ranges (e.g. Monolith Field: `slab height
12–36, interval 16–45 blocks`); no generator parameters are encoded in the row.

A second, smaller table sits at `offset 0x20f7500`: 44 `(name pointer, name length, small
integer)` records over a concatenated `world-…` name blob at `offset 0x20f7138`. Its
integers are `0x100…0x700` for the first five entries and then `0x1…0x28` (with `0x1f`
missing). What consumes this table is **unverified**.

The wire `terrain` value is a plain integer and behaves like the saved record's
`terrain_version`, not like a row index. The older handshake sample contains
`8`; a later transparent 1207 home join used `9`, and the isolated local home
uses `8`. A Dec-13 capture lists `book-b3e62f942ad25dab` ("Ruukoto", seed
`12963100890852646315`) with `terrain:8`, while the Dec-20 capture lists the
same key, seed and custom pack entry with `terrain:33`: the official server
migrated existing worlds instead of resampling them. Every `terrain` in the
Dec-18 and Dec-20 captures is `33` (older captures also show `2`, `4`, `5`,
`6`, `8` and `9`), and a Dec-20 player save records `terrain_version:33` on all
65 `book` entries. Which preset a given integer selects is **unverified** —
nothing captured proves that terrain value 8 is the ninth row of the 300-row
table. Our servers treat `33` as the current version for new worlds and keep
the stored version of an existing world.

Source modules behind this (from `_re/extracted/source_modules.txt`): `src/terrain.rs`
(line 691), `src/terrain/beach_spawn.rs` (692), `src/terrain/spawn_camp.rs` (693),
`src/terrain/streaming.rs` (694), and the dimension system `src/dims.rs` (238) with
`src/dims/{cache,custom,deck,discovered,forms,hell_crystals,hub,mats,recipe,rich,skylands,
streaming,themes,world_rules}.rs` (239–252).

## 4. Dimensions and realm kinds

A realm reference is an internally tagged enum with tag `kind`:

```
Realm kind home hall dimension
```

(`offset 0x212af78`, `internally tagged enum Realm`). Variants in serde metadata:
`Realm::Home with 1 element` (`offset 0x2146cb0`) and `Realm::Dimension with 1 element`
(`offset 0x2148148`). Captured shapes:

- `{"kind":"hall"}` — the lobby/Hallway (`_re/captures/handshake.log:7`)
- `{"kind":"home","owner":"<player id>"}` (`_re/captures/handshake.log:60`)
- `{"kind":"dimension","key":"book-0123456789abcdef"}` (synthetic key;
  shape observed in `_re/captures/handshake.log:9`)

Dimension keys observed are `book-` followed by 16 hex digits. The book/dimension UI says
`No dimensions yet Throw a signed book into a portal`
(`_re/extracted/panic_anchors.txt:269`, `src/dimtab.rs`).

Dimension messages and fields:

| message | direction | shape |
|---|---|---|
| `dimension_directory` | server | `{"dimensions":[DimensionInfo, …]}` (`_re/captures/handshake.log:19`; `ServerMessage::DimensionDirectory with 1 element`, `offset 0x2149058`) |
| `dimension_entries` | server | `{"request":1,"dimensions":[…]}` (`_re/captures/handshake.log:58`; 2 elements, `offset 0x2148638`) |
| `dimension_added` | server | `{"dimension":DimensionInfo}` (`_re/captures/session-20261212-224756.log:1389`; 1 element) |
| `lookup_dimensions` | client | `{"request":1,"names":["book-…", …]}` (`_re/captures/handshake.log` frame 1562) |
| `realms` | server | `{"dimensions":["book-…", …]}` (`_re/captures/handshake.log:18`) |
| `dimension_about` | server | 3 elements incl. `about` (`offset 0x2146af5`) |

Commands (from the embedded help text):

- `/new dimension [seed]` — `enter a dimension, with an optional numeric seed`
  (`offset 0x1f1c196`)
- `/new dimension pack <id> [seed]` — `enter a dimension dealt that dimension-pack entry`
- `/dim <random | seed number | legacy words | hub | hall | home>`
  (`offset 0x1f1bbf3`), `Use /dim random or /dim seed <number>.`
- `/new dungeon [seed]`, `/new village [seed]`, `/new boss stone_knights [seed]`,
  `/new loot <table> <tier>`

The built-in dimension pack is embedded as JSON at `offset 0x211d458`:

```json
{ "version": 1, "chance": 0.25, "dimensions": [ … ] }
```

It has 8 entries: `statue-garden`, `liminal-statues`, `tiny-islands`,
`floating-tree-grid`, `bare-woods`, `grey-city`, `sky-stilts`, `violet-isles` (each with
`weight`, `kind` (`overworld`/`void`/`sky`), sky/fog/time and `place` rules). The `custom`
object echoed by the server is exactly such an entry
(`_re/captures/handshake.log:19`, `_re/captures/session-20261212-224756.log:1389`).
The pack loader validates it: `chance must be between 0 and 1`, `a pack holds at most ..
dimensions`, `pack version .. is not one this game reads (1)`, `the pack is over .. KB.`,
`the built-in dimension pack must be valid` (`offset 0x211d3b8`–`0x211e18b`,
`src/dimension_pack.rs`).

The saved dimension record `Dim` is a 26-field struct; among the visible field names are
`key kind gravity hour fog poison ocean extras ores mix beds haze flavourset haunted
recipe custom terrain_version` (`offset 0x1f36bf2`). The `/dim` command's feedback names
the same knobs: `pull`, `day`, `lands`, `ores`, `mix`, `mobs`, `beds`, `haze`
(`offset 0x1f1bbf3`). Themes are enumerated next to `src/dims/themes.rs`:
`candy christmas halloween casino jelly cloud` (`_re/extracted/panic_anchors.txt:350`,
`_re/extracted/source_modules.txt:251`).

The Hallway is the social hub: the help text says `visit the Hallway and its discovered
worlds` (`offset 0x1f1c49e`), and `src/dims/hub.rs`, `src/dims/discovered.rs` exist
(`_re/extracted/source_modules.txt:245`, `:242`). `hub` is a `/dim` destination distinct
from `hall` and `home` (`offset 0x1f1bbf3`).

### World types and Hall visual type

There are three different notions of "world type" in the client:

1. **Terrain presets** — the 300 embedded JSON rows described in section 3
   (`_re/extracted/embedded_tables.jsonl`), arranged in 30 groups of 10
   (`Primary Landforms`, `Island Arrangements`, `Pillars and Stone Towers`,
   `Cavern Networks`, `Volcanic Terrain`, `Elevation and Exposure Biomes`,
   etc.). The wire `terrain` integer in `welcome`/`joined`/`DimensionInfo`
   selects the procedural generator parameters; captured values include `6`,
   `8` and `9`, but the integer-to-row mapping is not proven.
2. **Dimension pack kinds** — the embedded pack at file offset `0x2189338` in
   the 1207 build has `kind` values `overworld`, `void` and `sky`, plus visual
   fields `sky` (solid or gradient colors), `fog`, `fog_distance`, `haze`,
   `time`, `day_speed`, `form`, `trees`, `structures` and `place`. The eight
   built-in pack entries are `statue-garden` (overworld), `liminal-statues`
   (overworld), `tiny-islands` (void), `floating-tree-grid` (void),
   `bare-woods` (overworld), `grey-city` (void), `sky-stilts` (overworld) and
   `violet-isles` (sky). A dimension's server-echoed `DimensionInfo.custom`
   object is one of these entries; the saved `Dim` record also carries knobs
   such as `hour`, `fog`, `haze`, `gravity`, `flavourset`, `recipe` and
   `terrain_version`, and the themes are `candy`, `christmas`, `halloween`,
   `casino`, `jelly`, `cloud`.
3. **Realm kinds** — `home`, `hall` and `dimension`. The Hall is not a
   `DimensionInfo`/`Dim` entry: `joined` for `{"kind":"hall"}` carries
   `seed:null`, no `terrain` field and no `custom` object. Its floor, arches,
   podium and static portals are hardcoded in the client (see section 5), and
   the server only supplies an edit overlay plus `realm_props` and
   `clock`/`blocks_changed` frames.

Consequently, changing a **dimension's** visual type/background is supported by
the normal protocol through `DimensionInfo.custom` (`kind`, `sky`, `fog`,
`haze`, `time`, `day_speed`, `fog_distance`, ...). Changing the **Hall's**
terrain/background type is not exposed by any captured Hall message: there is
no Hall `custom`/`terrain` field, and the base Hall template is client-side.
The proxy's local `/hub-template` override (see [`PROXY.md`](../../server/PROXY.md)) can
replace Hall cells and therefore paint a custom hub, and the proxy can still
override `clock` time/ticks; truly changing Hall's sky/fog/haze rendering would
require either a client-side patch or experimentally rewriting realm/dimension
metadata (unverified).

## 5. Block states and the block wire format

**Cell model.** A block cell is a `position` triple plus one integer `state`
(synthetic coordinates):

```json
{"position":[1,2,3],"state":2503}
```

(`_re/captures/session-20261212-224756.log:1395`; the same shape is used in `edit_blocks`,
`blocks_changed` and `block_snapshot_*`). `state` is a single packed block-state id (values
seen: 2499–2503, 3205–3222). Build 1207's modeled lookup splits it into
`block_id = state >> 6` and `data = state & 63`; see [BLOCKS.md](../blocks/BLOCKS.md) for
the reconstruction's limits. `BlockEdit` has 3
fields including `material` (`offset 0x21455e8`), though captured edits only send
`position` and `state`.

**Client → server**

- `get_blocks {realm, after}` (`_re/captures/server-20261212-231041.log:171`)
- `get_block_snapshot {realm}` (`_re/captures/handshake.log`, frame at 22:40:20.584)
- `edit_blocks {realm, edits}` (`_re/captures/server-20261212-231041.log:376`)
- `block_flush_page`, `complete` (message catalog, `docs/protocol/PROTOCOL.md:95`)

**Server → client**

- `blocks` (4 fields), `block_snapshot_page` (4 fields, includes `complete`),
  `block_snapshot_cells` (4 fields: `realm`, `revision`, `cells`, `complete`),
  `blocks_changed` (4 fields: `realm`, `revision`, `by`, `edits`),
  `block_flush_update_page` (5 fields), `blocks_rejected`, `blocks_flushed`,
  `block_flush_rejected`
  (serde metadata at `offset 0x214666d`; catalog `docs/protocol/PROTOCOL.md:125-129`).

Snapshot frame shape (`_re/captures/handshake.log:78`; payload redacted):

```json
{"type":"block_snapshot_cells","realm":{"kind":"home","owner":"…"},
 "revision":57,"cells":"<base64>","complete":true}
```

**`revision`** is the world edit-set version: it is sent on join (57 in
`_re/captures/handshake.log:60`), returned with the snapshot (57, same frame), and
increases across observed `blocks_changed` messages. In a sampled home-realm
segment, frames containing two edits often increased it by one: a separate
increment per cell is not supported. General batching and monotonicity rules
remain unverified. `complete` is a
boolean on snapshot frames (`true` in `_re/captures/handshake.log:78`), and `by` carries the
editing player's id (the realm owner in the capture).
`RealmPeekPage` exposes `home_size`, `revision`, `unchanged`, `edits` among its 7 fields
(`offset 0x214562f`).

**`cells` payload.** `cells` is standard base64. Decoded, it is **not gzip and not zlib**.
Ordinary cells in the later real-server capture match seven-byte little-endian records
`<HHBH` (x, z, y, state); for example, the synthetic bytes `01 00 02 00 03 04 00`
encode `position:[1,3,2], state:4`. Earlier varint interpretation was incorrect.
Extended cells set bit 7 (`0x80`) of the y byte: clear it to recover y, then read a
two-byte little-endian extension after `state` (observed `0xffde` / `0xffdf`). The
private captured 5389-byte Hall snapshot decodes as 755 cells (52 extended, bounds
x 16..93, y 64..77, z 39..90, sorted by x/y/z); a live official Hall snapshot on
2026-12-15 (revision 1351) returned 5410 bytes / 758 cells (52 extended) for the
same area, so clients should accept both forms. The emulator does not support
material-bearing edits.

**Hall base template.** The Hall snapshot is an edit overlay, not the complete
Hall world. In a local probe the 1207 client received `joined` for
`{"kind":"hall"}` with `seed:null` and an empty `block_snapshot_cells` payload,
and still rendered the Hall floor (`checker_floor`) and built-in Hall
architecture. In the official 2026-12-15 17:05 capture, 52,026 of 52,341
sampled Hall poses standing at `y=65` had no explicit cell in the snapshot at
their floor coordinate. The base Hall template (floor, arches/portal frames,
leaderboard podium, static Hall portals) is therefore client-side in the 1207
build. Block-for-block emulation for the real client is reliable when the
official snapshot bytes are replayed unchanged (including the 52 extended
cells); an alternative client must reproduce the hardcoded base template as
well.

**Hall portal previews use the same Hall world, section by section.** The
portal preview (`sub_140196e40`, `src/multiplayer/portal_preview.rs:121`, range
`0x140196E40..0x140199C64`) draws a Hall-kind destination from the client's
Hall world - it never sends `peek_realm` for `{"kind":"hall"}`. It works on
16x16x16 sections and reads them only through `sub_1400f1180` (section-column
presence) and `sub_1417009f0` (the 32-byte section record: uniform state, or a
pointer to 4096 `u16` block states). Because the preview and the real Hall share
that world, OUR Hub cells (the server base snapshot) only reach the preview if
the preview's section source is overridden; the `hub-preview` native mod does
exactly that (see [`NATIVE_MODS.md`](../../tooling/NATIVE_MODS.md)). `/hall`
never runs the preview function, so it keeps the official template.

**Live Hall snapshot limits (1207 client).** Snapshot probes show the Hall
world accepts cells only inside x/z `0..127` and y `1..127`; a cell at y=0 or
x/z>=128 resets the connection. Cells must be ordered by x/y/z across the
whole snapshot (an unsorted page also resets it). Block id 9 (bedrock) and
block ids >=304 (poppy/sunflower etc.) reset the connection as snapshot
cells; block id 212 data 32 (poppy) is a safe flower state. The local
`minecraft_import.py --fit-hall` option resamples a larger Minecraft map into
this 128x128x127 Hall box, sorts cells, clears the base Hall box y=60..90 and
remaps those unsafe states. The Hall's dark lighting is a client-side
dimension effect independent of `/time`; the archived `full-illumination` mod
(off by default, opt in with `--archived`) patches
the embedded terrain WGSL light curve to full brightness only for the Hall
(`g.extra.y < -0.5 && g.fog.z > 5.0`), leaving Home/normal dimensions on the
original curve.

Gzip does appear elsewhere in the pipeline: `progress` page `data` is base64 gzip
(`_re/get_progress_pages.py:24`), and saved blocks are written as `world.bin.gz`
(`_re/extracted/panic_anchors.txt:92`, `:557`).

### Block registry changes (build 2026121602)

The 1602 block registry is now mapped in [BLOCKS.md](../blocks/BLOCKS.md) and
`_re/block_names.py`: **331 records**, vector global `0x1422a4ac0`, lookup
`0x1403ef090`, with the late-base global `0x142b5f208 = 325`. New tokens/IDs
include `conveyor` (217), `magnet` (218), `iron_block` (**221**, state
`14144`), `assembly_table` (233), `steam_battery` (239), `pressure_plate` (240),
`magnetic_switch` (241), `magnetic_fuse` (242), `gold_block` (243),
`copper_pipe` (244), `copper_operator` (245), `copper_block` (247) and
`crusher` (253). **ID 220 is an empty placeholder**; ID 221 is `iron_block`
(replacing the 1207 Sugar Block). Display renames include `genie_chest` (37) ->
Dimensional Chest, `magma_crystal` (76) -> Magnetic Crystal,
`magma_crystal_block` (84) -> Magnetic Crystal Block and `jelly_red` (248) ->
Liquid Jelly. `grey_oak_planks`/Ash Planks is record 320 (selected by ID 6
data 4) and `grey_oak_sapling`/Ash Sapling is record 324 (ID 80 data 8); the
late records 325-330 are correspondingly shifted (see BLOCKS.md). The 1207
tokens `wreath`, `checker_floor`, `jelly_blue`, `silver_lining` and others are
now empty placeholders; the full removed list is in BLOCKS.md.

Live local tests also showed that the test client ignored `blocks_changed`
frames whose `by` equals the sender's own id when no `edit_blocks` batch was
pending; WorldEdit now sends `by: ""` so server-initiated edits apply. Some
new 1602 record states were still not visually applied by the local client
(its assets tree lacks e.g. `lab_iron`/`belt_0` textures); lookup vs
renderability is noted in BLOCKS.md.

## 6. Structures, dungeons, villages, portals

**Dungeons.** The client has a full dungeon subsystem:
`src/dungeon/{arena,build,draw,gates,knights,layout,mapview,mist,mod,play,victory,view}.rs`
(`_re/extracted/source_modules.txt:258-270`). Dungeon map view labels:
`master key room treasure room trapped hallway floating hallway intersection floating
intersection corridor library garden dining hall catacomb rest room locked treasure room`
(`_re/extracted/panic_anchors.txt:188`, `src/dungeon/mapview.rs`), plus
`Small keys Boss key Explored only Floor charted`. `/new dungeon <type> [seed]` accepts
`keep|tower|hill|cave|small|catacombs` (`offset 0x1f1df7d`); a Stone Knights boss arena is
entered with `/new boss stone_knights [seed]` (`offset 0x1f1b6ec`). Dungeon state is part
of the world save (`dungeons.json`, `_re/extracted/panic_anchors.txt:257`) and the
protocol has `dungeon` client messages and `dungeon_prize` server messages
(`docs/protocol/PROTOCOL.md:113`, `:136`).

**Villages.** `src/villages.rs` (5 anchors) and `src/player_villages.rs` exist
(`_re/extracted/source_modules.txt:756`, `:588`). `/new village <type> [seed]` accepts
`plain|frog|snow|ruin` (`offset 0x1f1dfd8`). `/structure
<dungeon|catacombs|campsite|hovel|ruin|wizard|farmstead|cache|watchtower|goblin_tower|
settlement|goblin_settlement|cave_settlement|goblin_cave_settlement|stones[0-5][_cave|_sea]>
[seed]` places a named structure (`offset 0x1f1ba20`). A `village chart` item exists
(`_re/extracted/panic_anchors.txt:164`).

**Portals.** A sanitized `portal_opened` frame shape (synthetic ID and coordinates):

```json
{"type":"portal_opened","portal":{"id":123,"tint":[150,150,162],
 "shape":{"kind":"stand","stands":[[1,2,3]],"axis":1}},"fresh":false}
```

(`_re/captures/session-20261212-224756.log:1214`). `PortalShape` variants include
`Stand` (2 fields `stands axis`, `offset 0x2146d42`), `Wand` (3, `offset 0x21481d0`) and
`Drawn` (5, `offset 0x214880d`). `Portal` itself has 13 fields including `stands colour dest book bare
closing shut` (`offset 0x1f37292`). Related messages: `home_portal_opened`,
`home_portal_rejected`, `portal_stroke`, `portal_closed`, `portal_lead`
(`docs/protocol/PROTOCOL.md:106-107`, `:124`). Modules: `src/portals.rs`, `src/portal_inspect.rs`,
`src/portalcombat.rs`, `src/portalwand/pencil.rs`
(`_re/extracted/source_modules.txt:590`, `:591`, `:594`, `:597`). Uncharted portals display as
`Uncharted Dimension` (`_re/extracted/panic_anchors.txt:95`), and dimensions themselves
are created by throwing a signed book into a portal (`_re/extracted/panic_anchors.txt:269`).

**Hall portal metadata.** Official Hall sessions in the captured logs contain no
`portal_opened` or `portal_lead` messages, so the static Hall portals are part
of the client-side Hall template rather than server-sent portal frames. The
server does return Hall exit shapes in `portal_lead` messages for portals in
other realms that lead to the Hall. Across all captured logs these are:

- a drawn portal centered at `[53.5, 67.0, 82.5]`, normal `[1, 0, 0]`, up
  `[0, 1, 0]`, width 24, rows
  `[32256, 262080, 524256, 1048560, 2097144, 4194300, 8388606, 8388606,
  8388606, 16777215, 16777215, 16777215, 16777215, 16777215, 16777215,
  8388606, 8388606, 8388606, 4194300, 2097144, 1048560, 524256, 262080, 32256]`;
- a stand portal at `[[64, 65, 64]]`, axis 1;
- a stand portal at `[[67, 64, 64]]`, axis 1.

The Hall snapshot contains no `portal_stand` block IDs; the portal positions are
metadata/template data, not cells. Replaying those exit shapes keeps portal
links compatible with the 1207 client; `portal_opened` does not need to be sent
for the Hall's built-in portals.

**Placed portals are server-owned realm objects.** The client announces its
portals with `portal_opened`/`portal_lead` and removes them with
`portal_closed`; the official server keeps them per realm, relays them to the
other players and, when a client enters a realm, replays the other players'
portals to it (never its own - see `docs/protocol/PROTOCOL.md`, "Placed
portals"). The client also keeps its own copy in the progress save
(`stand_portals`, and `portal_origins` for Hall door links;
`docs/protocol/FORMATS.md`), but that copy is only as fresh as the last
progress upload. Both local servers now persist the announced portals per realm
(`STATE/<realm>/portals.json`, `dbo.world_portals`) and replay the other
players' portals on a realm entry, so a portal survives a relog or reconnect
even when the client's save predates it.

**Structures in dimensions.** The dimension pack's `place` rules place
`pillar`, `statue`, `tree`, `island` and `structure` objects; structure names include
`watchtower`, `ruin`, `wizard`, `stones`, `cache`, `campsite` (`offset 0x211d458`).

### New creatures and mob tables (build 2026121602)

The 1602 model-key table (VA `0x1425A6F58`, file offset `0x25A5758`, 159 entries)
adds `horse` and `deer`, with installed `horse.bbmodel`/`deer.bbmodel` and `horse_*`/
`deer_*` sounds; `deer_doe` and `deer_buck` appear only as variant names. The
death-cause table (VA `0x14255FCD0`, file offset `0x255E4D0`, 43 entries) adds
`dwarf` at index 3 (after `red_skeleton`), shifting every later 1207 index by +1.
The binary also contains `src/models/dwarf.rs` and `dwarf_talk_1..5` sounds, but no
`dwarf.bbmodel` was found, so the dwarf model is **UNKNOWN**. `src/mawkin.rs`,
`src/dimmobs/paintling.rs` and `src/dimmobs/kin.rs` exist with no model key found;
`paintling` is 1602 mob kind 26, while `mawkin` and `kin` remain **UNKNOWN**.
The 1207 36-entry summon-completion table is absent in 1602, but the 27 current
monster mob kinds `0..26` are recovered from the mob-kind name getter at
`0x140C79D10` (jump table `0x14258EDDC`; see `docs/src/entities/ENTITIES.md`). There is no
snowman mob kind in that enum: `snowman` is model key 11 and a separate
snowfolk entity (`snowmen`/`snowman_rooms` fields; runtime 0x90-byte records
in the client vector at `0x10A58`, kind `+0x8C`, variant `+0x8D`, position
`+0x78`). The 1602 reports do not
establish any new dimension or dimension-pack entry; §4 remains the dimension
reference.

## 7. Client-side vs server-side

| data | side | evidence |
|---|---|---|
| base terrain, biomes, caves, trees, structures from `(seed, terrain)` | client (regenerated) | `seed`+`terrain` in `joined`/`welcome`; `/new world` regenerates from seed (`offset 0x1f1c196`); `Terrain` 16-field generator record (`offset 0x1f37c70`) |
| edit overlay: `{position, state}` list + `revision` | server (persisted and served) | `block_snapshot_cells` (`revision`, `complete`) `_re/captures/handshake.log:78`; `blocks_changed` `_re/captures/session-20261212-224756.log:1395`; `edit_blocks` upload `_re/captures/server-20261212-231041.log:376` |
| per-realm save files: blocks, `edits.json`, `dungeons.json`, `boxes.json`, `portals.json`, `bombs.json`, `dims.json`, `shops.json`, `menus.json`, `carts.json`, `boats.json`, `props.json`, `player.json` | server (save layer) | `_re/extracted/panic_anchors.txt:257`, `:260` |
| dimension directory (`book-<hex>` keys, titles, seeds, terrain, custom pack entry) | server | `dimension_directory` `_re/captures/handshake.log:19`; save layer `dims.json` |
| realm membership / who is where (`roster`) | server | `_re/captures/handshake.log:9` |
| `editable` flag, test realms, mirror | server | `_re/captures/handshake.log:60`; `mirror` in `welcome`; `switch_test_realm` / `test_realm_changing` messages (`docs/protocol/PROTOCOL.md:99`, `:130`) |
| portal geometry and tint (`portal_opened`) | client-reported | `_re/captures/session-20261212-224756.log:1214` (C>S) |
| Hall base floor/architecture/static portals | client (hardcoded 1207 template) | empty-snapshot local probe still renders `checker_floor` + Hall podium; 52,026/52,341 sampled `y=65` official poses stand over coordinates absent from the snapshot; no `portal_opened`/`portal_lead` messages in Hall sessions |
| Hall edit overlay (decorations, holes, extended cells) | server | live `block_snapshot_cells` 758 cells / 5410 bytes at revision 1351 |
| signs, chests, furnaces, bed claims, vehicles, hung pictures, realm props | server | message catalog `docs/protocol/PROTOCOL.md:96-100`, `:127-140`; live 1602 sign flow (`get_signs`/`edit_sign`/`sign_changed`, deletion via `sign:null`) and persisted chest/vehicle payloads (`docs/protocol/PROTOCOL.md` Signs and Vehicles sections) |

The client regenerates the base world locally. In the observed multiplayer flow,
block edits travel as `{position, state}` changes with server revisions, while
player progress is uploaded separately. The official server's complete authority
and validation rules are not established by those observations.

## 8. World extent and horizontal wrapping (build 2026121207)

The following observations are from a **different build** than the main
document: installed `2026121207`, SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
They are static findings and isolated emulation, not live movement or
multiplayer tests.

- In the `PBW1` world-data loader, `0x1412c1af6` reads a 32-bit size `S`,
  `0x1412c1af9`–`0x1412c1b01` rejects values outside `1..256`, and
  `0x1412c1b16` passes `S` to the world constructor, which stores it at
  `World+0xc74` (`0x1407d2e5d`). The writer stores that field at
  `0x1412c2c1b`–`0x1412c2c33`.
  This is a limit of that loader, **not** a proven global limit on every
  generated or server-backed world.
- A particular `PEBBLE_LAYOUT=streamed` layout branch passes `S=156` to the
  world constructor and enables the byte at `World+0xc8f`
  (`0x141288ec7`–`0x141288f09`, `0x14128501b`–`0x14128502a`). The layout
  selector compares the environment value `streamed` and selects mode 3 at
  `0x14128de44`–`0x14128de75`; mode 3 leads to that branch. One caller copies
  the resulting world to `Client+0x88f0` (`0x14020af21`–`0x14020af70`), so
  its size and flag align with `Client+0x9564` and `Client+0x957f`. This
  **does not establish** that the network field `home_size: "streamed"`
  selects that layout.
- A separate routine called at `0x14023c30a` adjusts the client player X/Z
  position when `Client+0x957f == 1` (`0x1401cddc0`–`0x1401ce155`). With
  `L = Client+0x9564 * 16`, it adds `L` when an axis is negative and subtracts
  `L` when it is at least `L`. For `S=156`, that is a 2496-block period.
  It also shifts companion coordinate fields and positions in an array; their
  full gameplay meaning is not established. It applies at most **one** period
  per call, not arbitrary mathematical modulo. The routine does not alter Y.
  Hash-pinned, synthetic execution checks are in `_re/test_world_wrap.py`
  (`python -m unittest _re.test_world_wrap`; optional `unicorn` package).
  This is evidence of conditional client coordinate wrapping, not a live
  walk-around test or proof that all worlds use it.
- In a rendering-related path, the enabled byte at `Client+0x957f` selects a
  horizontal position adjustment (`0x140004abd`–`0x140004b48`). It shifts a
  position `O` to `O + roundf((P - O) / L) * L`, with `P` taken from the
  player-position fields and `L = Client+0x9564 * 16`. For the layout above,
  `L` is 2496 blocks. This chooses a nearby **periodic rendered image**; it
  is distinct from the player-coordinate adjustment above. Continuity of
  terrain, entities, edits and collisions across the seam remains unverified.
- The local coordinate-teleport handler at `0x140077e75`–`0x140077f0b` clamps
  X and Z using `[0.5, S*16 - 0.5]` and Y using `[1, 250]`. It then applies
  `floorf(value) + 0.5` to X and Z before storing the position. These are
  teleport bounds, not proof of the build-height limit or of vertical wrapping.
- The local block getter `0x1402df2b0` and the setter `0x1407d5c70`, called by
  the normal `/setblock` path, each reject block coordinates with Y outside
  `0..127` in their initial bounds checks. This is more restrictive than the
  teleport clamp, but it establishes bounds only for these inspected paths,
  not the behavior of every world format, server or other block operation.
- When `World+0xc8f` is **nonzero**, the setter normalizes X and Z modulo
  `S*16` after its initial checks (`0x1407d5d32`–`0x1407d5d97`). The getter
  calculates chunk indices using X and Z modulo S in chunks, retaining the
  low four bits within each chunk (`0x1402df2c0`–`0x1402df31a`,
  `0x1402df3aa`–`0x1402df3c8`). For equivalent coordinates, the getter
  computes the same local array indices and the setter supplies the same
  normalized coordinates to later stages. Note the setter/getter use a
  **nonzero** flag test; the separate player-coordinate routine above requires
  the flag to equal **1**.
  `_re/test_world_block_bounds.py` checks the bounds and index/normalization
  with the exact build and synthetic state, stopping before an array access or
  actual write. This does not establish that seam edits synchronize online or
  that all collision and gameplay paths use these accessors.

The observed ordinary snapshot format in section 5, `<HHBH`, uses a **one-byte
Y field**; that observation does not establish the range of other packet or
world formats. Overall vertical build height, a complete in-game walk around
the seam, and the numeric meaning of the `home_size` network values remain
open questions.


## 9. PBW1 world chunk format (build 2026121207)

The offline `world.bin.gz` block blob is gzip-compressed **PBW1** data. The
serializer is `sub_1412c2ac0` and the loader is `sub_1412c15e0` in the 1207
Windows build; the same build-2026121207 code is present in the Mac binary.

### Header

```text
offset  size  field
     0     4  magic "PBW1" (little-endian dword 0x31574250)
     4     4  u32 S = horizontal world size in 16-block chunks (1..256)
```

The world is always `S * 16` blocks wide and deep and **8 vertical chunks**
(128 blocks) high. There is no separate height field and no seed/terrain field
in the file.

### Chunk records

After the 8-byte header are exactly `S * S * 8` chunk records, in this order:

```text
chunk_index = (z_chunk * S + x_chunk) * 8 + y_chunk
x_chunk = (chunk_index / 8) % S
z_chunk = (chunk_index / 8) / S
y_chunk = chunk_index % 8
```

Each record begins with one flag byte:

```text
flag 0x00: uniform chunk
  +0x01  u16 state   (whole 16x16x16 chunk is this block state)

flag 0x01: full chunk (any nonzero flag is treated as full)
  +0x01  0x2000 bytes = 4096 little-endian u16 block states
```

States use the same 16-bit packing as snapshots/edits:
`block_id = state >> 6`, `data = state & 63`.

Inside a full chunk the 4096 states are in cell order:

```text
cell_index = x_local + 16 * z_local + 256 * y_local
```

so x is the low nibble, z the next nibble, and y the high bits. There are no
per-chunk coordinates, palettes, light fields, or RLE; the only compression in
PBW1 is the uniform-chunk record, and the surrounding file is gzip-compressed.
The loader migrates each state through `sub_1412c28c0(state, terrain_version)`;
the version value comes from the surrounding save/dimension record.

In memory each chunk slot is 32 bytes (two 16-byte `ChunkData` layers). PBW1
writes and reads only the first (block-state) layer; the second 16-byte slot is
not serialized and the loader initializes it to zero. The public block getter
`0x1402df2b0` reads the first layer. This is a complete world block dump, not
an edit overlay; network realms still use `block_snapshot_cells` edits over
client-generated terrain, while `world.bin.gz` is the offline/full-world path.

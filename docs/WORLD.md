# World generation and world data

Target: `Pebble.exe` SHA256 `5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`
(PE32+ x86-64, Rust, stripped). The game is closed-source; everything below is recovered
from the shipped binary, the extracted content tables and captured protocol frames.
`offset 0x…` means a **file offset into `Pebble.exe`** unless stated otherwise.

## 1. A world is a function of `seed` + `terrain`

Every message that hands a player a world carries the same two values:

| frame | fields | evidence |
|---|---|---|
| `welcome` | `home_seed`, `home_terrain` (plus `mirror`) | `_re/captures/handshake.log:7` |
| `joined` | `seed`, `terrain` (plus `revision`, `editable`) | `_re/captures/handshake.log:60` |
| `dimension_directory` / `dimension_added` entry | `seed`, `terrain` (plus `key`, `title`, `custom`) | `_re/captures/handshake.log:19`, `_re/captures/session-20261212-224756.log:1389` |

Verbatim from `_re/captures/handshake.log:7`:

```json
"home_seed":10090746429497901987,"home_terrain":8,"mirror":false
```

and `_re/captures/handshake.log:60`:

```json
"seed":10090746429497901987,"terrain":8,"revision":57,"editable":true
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
  packed varint stream (see §5) — 39 compact records, not a voxel dump.
- Later changes arrive as `blocks_changed` with only the changed cells:

```json
{"type":"blocks_changed","realm":{"kind":"home","owner":"…"},"revision":61,
 "by":"b1fa4218b9051db29b355a396563d9bd","edits":[{"position":[107,65,337],"state":2503}]}
```

(`_re/captures/session-20261212-224756.log:1395`)

- The client uploads edits with `edit_blocks`:

```json
{"type": "edit_blocks", "realm": {"kind": "home", "owner": "…"},
 "edits": [{"position": [77, 65, 312], "state": 3206}, {"position": [77, 66, 312], "state": 3222}]}
```

(`_re/captures/server-20261212-231041.log:376`)

- Upload is batched and must be confirmed. The client warns:
  `Pebble could not confirm all realm edits before disconnecting. wait briefly between
  realm block batches` (`_re/extracted/panic_anchors.txt:263`, `src/multiplayer/realms.rs`).

The save layer on the server keeps both block data and an edit file. From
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

So: base world = regenerated locally from `(seed, terrain)`; persisted world = the edit
overlay plus its `revision`, plus the auxiliary per-realm files.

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

The wire `terrain` value is a plain integer; every captured frame has `8`
(`_re/captures/handshake.log:7`, `:60`, and every dimension entry). Which preset a given
integer selects is **unverified** — the 300-row table is the only recovered ordering, and
nothing captured proves that index 8 is its ninth row.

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
- `{"kind":"dimension","key":"book-b3e62fc583de6059"}` (`_re/captures/handshake.log:9`)

Dimension keys observed are `book-` followed by 16 hex digits, e.g.
`book-b3e62fe2ab994b32`. The book/dimension UI says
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

## 5. Block states and the block wire format

**Cell model.** A block cell is a `position` triple plus one integer `state`:

```json
{"position":[107,65,337],"state":2503}
```

(`_re/captures/session-20261212-224756.log:1395`; the same shape is used in `edit_blocks`,
`blocks_changed` and `block_snapshot_*`). `state` is a single packed block-state id (values
seen: 2499–2503, 3205–3222); its internal bit layout is **unverified**. `BlockEdit` has 3
fields including `material` (`offset 0x21455e8`), though captured edits only send
`position` and `state`.

**Client → server**

- `get_blocks {realm, after}` (`_re/captures/server-20261212-231041.log:171`)
- `get_block_snapshot {realm}` (`_re/captures/handshake.log`, frame at 22:40:20.584)
- `edit_blocks {realm, edits}` (`_re/captures/server-20261212-231041.log:376`)
- `block_flush_page`, `complete` (message catalog, `PROTOCOL.md:95`)

**Server → client**

- `blocks` (4 fields), `block_snapshot_page` (4 fields, includes `complete`),
  `block_snapshot_cells` (4 fields: `realm`, `revision`, `cells`, `complete`),
  `blocks_changed` (4 fields: `realm`, `revision`, `by`, `edits`),
  `block_flush_update_page` (5 fields), `blocks_rejected`, `blocks_flushed`,
  `block_flush_rejected`
  (serde metadata at `offset 0x214666d`; catalog `PROTOCOL.md:125-129`).

Example snapshot frame (`_re/captures/handshake.log:78`):

```json
{"type":"block_snapshot_cells","realm":{"kind":"home","owner":"…"},
 "revision":57,"cells":"QwBdAUGDDEMAXQFCkwxI…","complete":true}
```

**`revision`** is the world edit-set version: it is sent on join (57 in
`_re/captures/handshake.log:60`), returned with the snapshot (57, same frame), and bumped
for every accepted change (`blocks_changed` 61 → 62 → 63 in
`_re/captures/session-20261212-224756.log:1395`, `:1449`, `:1582`). `complete` is a
boolean on snapshot frames (`true` in `_re/captures/handshake.log:78`), and `by` carries the
editing player's id (the realm owner in the capture).
`RealmPeekPage` exposes `home_size`, `revision`, `unchanged`, `edits` among its 7 fields
(`offset 0x214562f`).

**`cells` payload.** `cells` is standard base64. Decoded, it is **not gzip and not zlib**
(checked against the captured samples: first bytes `43 00 5d …` / `3c 00 40 …`; gzip magic
is absent and `zlib.decompress` fails at every window size). It is a packed LEB128-style
varint stream: the 273-byte home snapshot decodes to 234 varints, exactly 39 records of 6
varints, e.g. `(67, 0, 93, 1, 65, 1539)`, `(67, 0, 93, 1, 66, 1555)`. The exact field
layout of those six values is **unverified**.

Gzip does appear elsewhere in the pipeline: `progress` page `data` is base64 gzip
(`_re/get_progress_pages.py:24`), and saved blocks are written as `world.bin.gz`
(`_re/extracted/panic_anchors.txt:92`, `:557`).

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
(`PROTOCOL.md:113`, `:136`).

**Villages.** `src/villages.rs` (5 anchors) and `src/player_villages.rs` exist
(`_re/extracted/source_modules.txt:756`, `:588`). `/new village <type> [seed]` accepts
`plain|frog|snow|ruin` (`offset 0x1f1dfd8`). `/structure
<dungeon|catacombs|campsite|hovel|ruin|wizard|farmstead|cache|watchtower|goblin_tower|
settlement|goblin_settlement|cave_settlement|goblin_cave_settlement|stones[0-5][_cave|_sea]>
[seed]` places a named structure (`offset 0x1f1ba20`). A `village chart` item exists
(`_re/extracted/panic_anchors.txt:164`).

**Portals.** A captured `portal_opened` frame:

```json
{"type":"portal_opened","portal":{"id":9223372036854775808,"tint":[150,150,162],
 "shape":{"kind":"stand","stands":[[353,75,137]],"axis":1}},"fresh":false}
```

(`_re/captures/session-20261212-224756.log:1214`). `PortalShape` variants include
`Stand` (2 fields `stands axis`, `offset 0x2146d42`), `Wand` (3, `offset 0x21481d0`) and
`Drawn` (5, `offset 0x214880d`). `Portal` itself has 13 fields including `stands colour dest book bare
closing shut` (`offset 0x1f37292`). Related messages: `home_portal_opened`,
`home_portal_rejected`, `portal_stroke`, `portal_closed`, `portal_lead`
(`PROTOCOL.md:106-107`, `:124`). Modules: `src/portals.rs`, `src/portal_inspect.rs`,
`src/portalcombat.rs`, `src/portalwand/pencil.rs`
(`_re/extracted/source_modules.txt:590`, `:591`, `:594`, `:597`). Uncharted portals display as
`Uncharted Dimension` (`_re/extracted/panic_anchors.txt:95`), and dimensions themselves
are created by throwing a signed book into a portal (`_re/extracted/panic_anchors.txt:269`).

**Structures in dimensions.** The dimension pack's `place` rules place
`pillar`, `statue`, `tree`, `island` and `structure` objects; structure names include
`watchtower`, `ruin`, `wizard`, `stones`, `cache`, `campsite` (`offset 0x211d458`).

## 7. Client-side vs server-side

| data | side | evidence |
|---|---|---|
| base terrain, biomes, caves, trees, structures from `(seed, terrain)` | client (regenerated) | `seed`+`terrain` in `joined`/`welcome`; `/new world` regenerates from seed (`offset 0x1f1c196`); `Terrain` 16-field generator record (`offset 0x1f37c70`) |
| edit overlay: `{position, state}` list + `revision` | server (persisted and served) | `block_snapshot_cells` (`revision`, `complete`) `_re/captures/handshake.log:78`; `blocks_changed` `_re/captures/session-20261212-224756.log:1395`; `edit_blocks` upload `_re/captures/server-20261212-231041.log:376` |
| per-realm save files: blocks, `edits.json`, `dungeons.json`, `boxes.json`, `portals.json`, `bombs.json`, `dims.json`, `shops.json`, `menus.json`, `carts.json`, `boats.json`, `props.json`, `player.json` | server (save layer) | `_re/extracted/panic_anchors.txt:257`, `:260` |
| dimension directory (`book-<hex>` keys, titles, seeds, terrain, custom pack entry) | server | `dimension_directory` `_re/captures/handshake.log:19`; save layer `dims.json` |
| realm membership / who is where (`roster`) | server | `_re/captures/handshake.log:9` |
| `editable` flag, test realms, mirror | server | `_re/captures/handshake.log:60`; `mirror` in `welcome`; `switch_test_realm` / `test_realm_changing` messages (`PROTOCOL.md:99`, `:130`) |
| portal geometry and tint (`portal_opened`) | client-reported | `_re/captures/session-20261212-224756.log:1214` (C>S) |
| signs, chests, furnaces, bed claims, vehicles, hung pictures, realm props | server | message catalog `PROTOCOL.md:96-100`, `:127-140` |

The client is authoritative for nothing persistent: it regenerates the base world locally,
but every durable change travels as an `{position, state}` edit that the server versions
with `revision` and stores alongside the realm's other save files.

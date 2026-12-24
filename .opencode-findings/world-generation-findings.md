# World generation and world data — task findings

Deliverable: `docs/WORLD.md` (357 lines), committed as `0242498 docs: world generation and world data`
and present in `origin/main` of https://github.com/notBlubbll/pebble-re. No exe/assets committed;
README.md and other docs untouched.

## Evidence base
- `_re/extracted/embedded_tables.jsonl` — 4500 embedded rows: 2500 ore, 1000 gear, 1000 `world-*`
  rows; of the latter 300 are terrain presets (category `terrain`) and 700 are world modifiers
  (350 `gameplay` + 350 `ecology`).
- `_re/extracted/panic_anchors.txt` (line 257/260 save files, 263 realm edit confirmation,
  269 signed book→portal, 500 PEBBLE_OLD_TERRAIN, 509 world modifier catalog, 557 world.bin.gz).
- `_re/captures/handshake.log` (welcome :7, joined :60, dimension_directory :19, realms :18,
  roster :9, block_snapshot_cells :78) and `_re/captures/session-20261212-224756.log`
  (blocks_changed :1395, dimension_added :1389, portal_opened :1214).
- `Pebble.exe` file offsets (raw string/table extraction; BN strings used where noted):
  terrain preset JSON array 0x20cb008–0x20d860a (300 rows, 30 groups × 10);
  44-entry (name ptr,len,flag) table 0x20f7500 over blob 0x20f7138;
  dimension pack JSON 0x211d458 (8 entries); serde field runs Welcome 0x2146c38,
  Joined 0x2148100, DimensionInfo 0x21452e5, Realm enum 0x212af78, Terrain params 0x1f37c70.

## Key results
- A world key is `(seed, terrain)`: carried by `welcome` (`home_seed`,`home_terrain`), `joined`
  (`seed`,`terrain`,`revision`,`editable`) and every `DimensionInfo` (`key`,`title`,`seed`,
  `terrain`,`custom`).
- Client regenerates the base world locally (help: `/new world` regenerates from the same seed);
  server stores only the edit overlay `{position, state}` + `revision` (snapshot for the whole home
  world = 273 decoded bytes / 39 six-varint records; `blocks_changed` carries `by`+`revision`).
- Realm enum is internally tagged `kind` with variants `home` (owner), `hall`, `dimension` (key);
  dimension keys are `book-<16 hex>`.
- 300 terrain presets in 30 named groups (all 30 group names and file offsets tabulated in the doc,
  including Pillars and Stone Towers and Valleys and Canyons full member lists). The mapping from
  the wire integer `terrain` (always 8 in captures) to a preset row is unverified.
- `cells` is base64 of a packed LEB128-style varint stream, NOT gzip/zlib/deflate in the captures
  (verified by failed decompression at all window sizes); gzip is used for `progress` page `data`
  and for on-disk `world.bin.gz`.
- Dimensions: `dimension_directory`/`dimension_entries`/`dimension_added` messages, built-in pack
  validation strings, `/new dimension [seed]`, `/new dimension pack <id> [seed]`,
  `/dim <random|seed number|legacy words|hub|hall|home>`.
- Structures: `src/dungeon/*` (13 modules), `/new dungeon keep|tower|hill|cave|small|catacombs`,
  `/new village plain|frog|snow|ruin`, `/structure …`, `dungeons.json` in the save layer, portal
  shapes Stand/Wand/Drawn.

## Gaps (explicitly marked unverified in the doc)
- `terrain` integer → preset row mapping.
- Internal bit layout of the block `state` id.
- Field layout of the six varints per `cells` record.
- Consumer of the 44-entry `world-*` table.

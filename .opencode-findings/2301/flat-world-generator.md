# Flat world generator for Creative Home - round 3

## Question
Can the player's Creative Home (`flat-<owner id>`) become truly flat terrain on the client?

## What round 3 did
- Used the Rust source maps (`_re/rust_source_map_2301.json`, `_re/rust_module_map_2301.json`) and BN on the 2301 exe.
- Static analysis of the `FlatTerrain` debug name, realm deserializer, and terrain pattern enum.
- Implemented Route 3: server-streamed flat template for the Creative Home (cells file + HubMap), proven by 660/660 znw tests.

## Static findings

### (a) Terrain pattern / kind / custom.kind accepted values
- The built-in dimension pack (`.rdata` `0x142df1fc3`) contains only `overworld`, `void`, `sky`. The realm deserializer reads `key seed kind gravity day hour sky fog poison ocean lands extras ores mix mobs beds haze weather flavour sets haunted recipe custom original_version terrain_version`. No field selects a flat generator.
- `custom` field run (`.rdata`): `sky form fog time day_speed gravity haze mob_size ocean poison fog_distance` + `id kind weight trees structures place`. `custom.kind`/`custom.form` are sky/terrain-shape names, not a flat generator.
- The `NormalSmallOnlineWideStreamedVillageDungeonMineFlatTerrain` name run (`0x142ee593f`) is used ONLY by the debug/display serializer at `0x1418480b0` (a jump-table dispatch on `*arg1` over `0x142ed8ab0`, 9 entries). `tools.bn.xrefs` to the string is empty; no generation dispatch references it. `bn.xrefs(0x142ee593f)` returns empty. There is no code path from a realm record to this discriminant.
- Hub records ship `"pattern":"Natural"` and the client accepts it; `recipe.terrain.pattern` uses a different (larger) enum whose first variant is `Natural`. The built-in pack enum (`Backrooms/Arcade/Atrium/Replica/Grid` at `0x142dcabf1`) is a separate, smaller one. Full enumeration of the recipe.terrain.pattern match arms was not recovered (serde is stripped and no xrefs to the kind strings); the claim "no Natural/Flat variant" is corrected: `Natural` is accepted.

### (b) Flat terrain generation code in the client
- Searched the Rust source map for modules whose path contains terrain/generat/flat/worldgen/biome/chunk/dimension: `src/worldgen.rs` (1 function, VA `0x1407fbeb0`), `src/terrain.rs` (50 functions), `src/chunk_stream.rs`, `src/world/streamed.rs`, `src/dims/streaming.rs`, `src/terrain/streaming.rs`, `src/dimension_pack.rs`, `src/cavebiomes.rs`, `src/cavebiomes/dimension.rs`. None is a flat generator selected by a record field. `src/worldgen.rs` at `0x1407fbeb0` allocates a buffer and fills it with a repeated pattern (`0x0240`); it is not a flat-terrain selector.
- No `FlatTerrain` constructor or `flat` module exists in the source map. The only `FlatTerrain` reference is the debug name above.

### (c) Where a realm record turns into blocks
- Realm deserializer at 2103 `0x140ceecd0` (drift map: `python -m _re.offset_drift`). No field selects a flat generator.
- Blocks are delivered to the client via server-streamed snapshots: `get_block_snapshot`/`get_blocks` -> `block_snapshot_cells` pages, and `peek_realm` -> `realm_peek` with edits. Base cells come from `BaseCells(realm)` in znw (`GameServer.World.cs`): hub/hall/arena/home use HubMaps; dimensions returned empty. The Creative Home is a dimension (`flat-<id>`), so it returned no blocks and the client saw void.

## Empirical (live lab)
Route 3 is the closest real alternative: a server-streamed FLAT template for the Creative Home using the same mechanism the Hall uses (HubMap + cells file + get_block_snapshot/peek_realm pages). The Hall's 128x128 cells file format is reused; a committed generator produces a bounded flat world with layers (grass/dirt/stone) at y 58-64. The client now receives real flat blocks for the Creative Home.

- znw change: added `CreativeHomeCellsFile` config (default `worlds/creative/creative_home_cells.txt`), `_creativeHome` HubMap loaded in GameServer, `BaseCells`/`CurrentBlockCell`/`BaseBlockCell` handle Creative Home dimensions, generated `worlds/creative/creative_home_cells.txt` (128x128 x 7 layers = 114688 cells).
- Tests: 660 passed, 0 failed (`ZNW_TEST_DATABASE=znwtest_flat3`).
- Landed: znw origin/main `38c75a2`.

## Conclusion
No realm-record field reachable from the wire selects a flat generator; `form` does not matter; the client contains no flat generator selectable by record. Route 1 (no hook) is unavailable. Route 2 (native hook) would require locating a terrain-generator dispatch that does not exist in 2301. Route 3 (server-streamed flat template) is delivered: the player stands on real flat blocks in the Creative Home.

## Addresses
- FlatTerrain debug name: `0x142ee593f`, match `0x1418480b0`, jump table `0x142ed8ab0`, sole caller `0x141585e8e`.
- Realm deserializer: 2103 `0x140ceecd0`.
- Built-in pack: `0x142df1fc3` (overworld/void/sky).
- Pattern enum (built-in pack): `0x142dcabf1`.
- Rust source map modules: src/worldgen.rs (1 fn), src/terrain.rs (50 fns), etc.
- znw: GameServer.World.cs BaseCells ~840, CurrentBlockCell/BaseBlockCell ~920/950.

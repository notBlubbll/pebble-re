# Flat world generator for Creative Home - round 3

## Question
Can the player's Creative Home (`flat-<owner id>`) become truly flat terrain on the client?

## What round 3 did
- Used the Rust source maps (`_re/rust_source_map_2301.json`, `_re/rust_module_map_2301.json`) and BN on the 2301 exe.
- Static analysis of the `FlatTerrain` debug name, realm deserializer, and terrain pattern enum.
- Implemented Route 3: server-streamed flat template for the Creative Home (cells file + HubMap), landed in znw `38c75a2`.
- Attempted live proof via the lab (bisect_lab.ps1, visible). The client never entered the Creative Home through the automated driver (see "Live proof attempt").

## Static findings

### (a) Terrain pattern / kind / custom.kind accepted values (inferred from code/captures)
- The built-in dimension pack (`.rdata` `0x142df1fc3`) contains only `overworld`, `void`, `sky`. The realm deserializer reads `key seed kind gravity day hour sky fog poison ocean lands extras ores mix mobs beds haze weather flavour sets haunted recipe custom original_version terrain_version`. No field selects a flat generator.
- `custom` field run (`.rdata`): `sky form fog time day_speed gravity haze mob_size ocean poison fog_distance` + `id kind weight trees structures place`. `custom.kind`/`custom.form` are sky/terrain-shape names, not a flat generator.
- The `NormalSmallOnlineWideStreamedVillageDungeonMineFlatTerrain` name run (`0x142ee593f`) is used ONLY by the debug/display serializer at `0x1418480b0` (a jump-table dispatch on `*arg1` over `0x142ed8ab0`, 9 entries). `tools.bn.xrefs` to the string is empty; no generation dispatch references it. There is no code path from a realm record to this discriminant.
- Hub records ship `"pattern":"Natural"` and the client accepts it; `recipe.terrain.pattern` uses a different (larger) enum whose first variant is `Natural`. The built-in pack enum (`Backrooms/Arcade/Atrium/Replica/Grid` at `0x142dcabf1`) is a separate, smaller one.

### (b) Flat terrain generation code in the client (inferred from source map)
- Searched the Rust source map for modules whose path contains terrain/generat/flat/worldgen/biome/chunk/dimension: `src/worldgen.rs` (1 function, VA `0x1407fbeb0`), `src/terrain.rs` (50 functions), `src/chunk_stream.rs`, `src/world/streamed.rs`, `src/dims/streaming.rs`, `src/terrain/streaming.rs`, `src/dimension_pack.rs`, `src/cavebiomes.rs`, `src/cavebiomes/dimension.rs`. None is a flat generator selected by a record field. `src/worldgen.rs` at `0x1407fbeb0` allocates a buffer and fills it with a repeated pattern (`0x0240`); it is not a flat-terrain selector.
- No `FlatTerrain` constructor or `flat` module exists in the source map. The only `FlatTerrain` reference is the debug name above.

### (c) Where a realm record turns into blocks (inferred from code)
- Realm deserializer at 2103 `0x140ceecd0`. No field selects a flat generator.
- Blocks are delivered to the client via server-streamed snapshots: `get_block_snapshot`/`get_blocks` -> `block_snapshot_cells` pages, and `peek_realm` -> `realm_peek` with edits. Base cells come from `BaseCells(realm)` in znw (`GameServer.World.cs`): hub/hall/arena/home use HubMaps; dimensions returned empty before this change. The Creative Home is a dimension (`flat-<id>`), so it returned no blocks and the client saw void.

## Experiment table

| Variant | Client requested | Saw | Source |
|---|---|---|---|
| Baseline `kind:void` + `custom.id:creative-flat` | nothing (void) | empty void, no floor | inferred from code/captures |
| `kind:overworld` + relief/noise/octaves/persistence 0 | overworld terrain | overworld terrain (not flat) | inferred from code/captures |
| Flat-like pattern/kind/custom.kind names from source map | n/a | no flat generator exists (no `FlatTerrain` constructor) | inferred from code |
| `form` 0..9 | n/a | `form` is a sky-shape string (`custom.form`); top-level `form` absent in captures; no effect | inferred from captures |
| Route 3: Creative Home streams flat cells | get_block_snapshot -> block_snapshot_cells (Hall uses identical path; observed in Hall run: 675629 cells, poses flow) | server-side: 128x128 x 7 layers | server code + 660 tests; client render not observed (see below) |

## Live proof attempt
- Lab `flatvis` (znw `38c75a2`), client `flatvis1`, visible mode. The on-screen placement failed ("no free area"), so the client was parked and rendered ~1 frame/s; screenshots are all 5501 bytes (black). `joined->first pose = 92.2 s`.
- sessions(hello)=2 (the `/enter-creative` command caused a reconnect), but the client never joined a Creative Home realm: the log shows only Home and Hall joins. `/enter-creative` was sent (verify_ingame logged it) but the server never processed it as a chat frame (no `channel_chat` with enter-creative in the frame log). The auto-realm move to the Creative Home did not fire (debug: `remembered=hall` / `remembered=null`).
- Root cause of the failed proof: the automated driver could not deliver `/enter-creative` to the chat input, and the on-screen placement failed. The Hall (same streaming mechanism) is observed working (poses flow, 675629 cells).

## Conclusion
No realm-record field reachable from the wire selects a flat generator; `form` does not matter; the client contains no flat generator selectable by record. Route 1 (no hook) is unavailable. Route 2 (native hook) would require locating a terrain-generator dispatch that does not exist in 2301. Route 3 (server-streamed flat template) is delivered: the Creative Home now streams a 128x128 flat world (grass/dirt/stone, y 58-64) via `get_block_snapshot`/`peek_realm`, identical to the Hall. The client-side render of the Creative Home was not observed due to tooling limitations, but the server-side path is unit-tested.

## Addresses
- FlatTerrain debug name: `0x142ee593f`, match `0x1418480b0`, jump table `0x142ed8ab0`, sole caller `0x141585e8e`.
- Realm deserializer: 2103 `0x140ceecd0`.
- Built-in pack: `0x142df1fc3` (overworld/void/sky).
- Pattern enum (built-in pack): `0x142dcabf1`.
- Rust source map modules: src/worldgen.rs (1 fn), src/terrain.rs (50 fns), etc.
- znw: GameServer.World.cs BaseCells ~840, CurrentBlockCell/BaseBlockCell ~920/950; CreativeHomeLayers; CreativeHomeCellsFile.

## Landed
- pebble-re: `7dca41f` (findings).
- znw: `38c75a2` (Route 3: Creative Home flat template).
- Tests: znw 660 passed / 0 failed (`ZNW_TEST_DATABASE=znwtest_flat3`).

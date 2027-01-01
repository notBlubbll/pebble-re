# 2801 native constants audit - flat_world, hub_backdrop, hub_preview

The per-build values the 2801 manifests of `flat_world` and `hub_backdrop` set.
Rule for both mods: a value is a manifest `slots` key read by the Rust handler
through an exported `AtomicU64`, and **slot 0 means the 2301 constant** (the
2301 manifests carry none of these keys, so the 2301 behaviour is unchanged).

## flat_world (`native/manifest-2801.json` slots)

| slot / constant | 2301 | 2801 | evidence |
|---|---:|---:|---|
| world size | 0x1844 | **0x1784** | `_re/offset_drift_2801.json` (353 sites) |
| world sections ptr / len | 0xac8 / 0xad0 | **0x8a8 / 0x8b0** | the 2801 finish and writer functions and the stream generator |
| world spawn | 0x1948 | **0x1888** | the superflat wrapper stores x/y at `rsp+0x18c8` = `rsp+0x40+0x1888` |
| full-world stack offset | 0x3e8 | **0x3b8** | `lea r8,[rsp+0x3b8]` in the 2801 whole-world generator |
| full seed stack offset | 0x210 | **0x1e0** | `mov [rsp+0x1e0],r14` at `0x141a81805` (2301 `mov [rsp+0x210],r14` at `0x14110c42a`) |
| stream world stack offset | 0x2208 | **0x2128** | 2801 stream generator reads the World at `rsp+0x2128` |
| dims world stack offset | - | **0x280** | 2801 dims generator hand-off `lea rdx,[rsp+0x280]` |
| descriptor seed | 0x140 | **0x190** | read at descriptor `+0x190` in the 2801 dims generator `0x141ac9870` |
| descriptor kind | 0x175 | **0x1c5** | `_re/offset_drift_2801.json` (11 sites) |
| descriptor tag / legacy seed / key ptr / key len | 0x00 / 0x08 / 0x20 / 0x28 | unchanged | 2801 dispatcher `0x141fad241` / `0x141fad26a` |
| client descriptor | 0x29e0 | **0xfd00** | drift map (36 sites) |
| client test flag | 0xaf40 | **0xb4d0** | drift map |
| client realm tag / ptr / len | 0xb510 / 0xb520 / 0xb528 | **0x40d0 / 0x40e0 / 0x40e8** | drift map (74 / 31 / 31 sites) |
| client critter vec length | 0x18938 | **0x19bd8** | same `mov reg,[rsi+..]; test; je` shape in the 2801 tick `0x1403d5ca4` |
| allocator / deallocator | 0x141ae8c60 / 0x141ae8c70 | **0x14228f830 / 0x14228f840** | `0x14228f830 jmp 0x142d43e10`, `0x14228f840 jmp 0x142d43e80` |
| allocator (realloc, 2301 `0x141ae8ca0`) | - | 0x14228f870 | `0x14228f870` is a `ret` shim on 2801 |
| superflat World mode | 0 (`rsi` = the World) | **0x40** (`rsp+0x40`) | the 2801 wrapper's World copy; `rsi` is the wrapper's own object there |
| no-creatures site | 0x14035cd52 | **0x1403fd156** | the tick's critter update call |
| critter tick callee | 0x1403001c0 | **0x1403a0190** | call target at `0x1403fd156` (function `0x1403a0190..0x1403a98c9`) |

## hub_backdrop (`native/manifest-2801.json` slots)

| slot / constant | 2301 | 2801 | evidence |
|---|---:|---:|---|
| finish function | 0x141912e10 | **0x141007860** | call target at the `cells` hook; reads world `+0x8a8` / `+0x8b0` (2301 `+0xac8` / `+0xad0`) |
| writer function | 0x141923c50 | **0x141003150** | same `(world, &cell, state)` writer; world size `+0x1784`, wrap flag `+0x17a5` (2301 `+0x1844` / `+0x1860`) |
| apply function | 0x140202250 | **0x14026e530** | `(client, effect id)` jump-table dispatch (0x142e78328) |
| spawn offset | 0x19ffc | **0x1bd6c** | 2801 title init `*(v8 + 0x1bd6c)` (2301 `0x140065cd0` twin `0x1400739d0`) |
| camera offset | 0x164bc | **0x17154** | same title init function |
| joined-Hall Plan builder | - | **0x141ffbd00** (range `0x141ffbd00..0x141ffe679`) | kind-3/Hall branch of dims dispatch `0x140c37f80` and Hall join jobs `0x141eb04d0` / `0x141eb41e0`; 2301 twin `0x140db1780` (4,519 cells). Reads the gzip JSON `Plan` at **0x1436db3cc** (length `0xcdf4`, SHA-256 `196d69a1e62bdb72c0069bae1b2e190483966e6dee86c3ddcc3cf2f84ecb9c78`) |
| `hub_backdrop.hall_plan` | - | **0x141ffbe63** (`e8e87200ff`, `call 0x141003150`; resume `0x141ffbe68`) | the Plan builder's main cell-writer call (151,332 calls in the live trace); handler returns `ACTION_RETURN`, skipping the stock cell write. Since 2027-01-01: zeroes the six extra lengths only when our Plan was not delivered (`plan_extras_should_clear(delivered, cleared)`); when our Plan was delivered and carries cells (`PLAN_CELLS != 0`) returns `ACTION_CALL_ORIGINAL` with continuation slot `PEBBLE_ORIGINAL_HUB_BACKDROP_HALL_PLAN` = live `PEBBLE_HUB_BACKDROP_WRITE` (0 -> `0x141003150`) |
| `hub_backdrop.hall_plan_lights` | - | **0x141ffc618** (`e8336b00ff`, `call 0x141003150`; resume `0x141ffc61d`) | the Plan builder's second cell-writer call (17 calls); handler returns `ACTION_RETURN` |
| realm kind (not used for these hooks) | 0xb510 | **0x40d0** | at `0x141ffbd00` entry the client is still in the previous realm (`client+0x40d0 == 0`, traced live); the new hooks are 2801-only instead of gating on this field at build time |
| decoded Plan struct `g_142dd3238` | - | **0x142dd3238** | slot `PEBBLE_HUB_BACKDROP_PLAN_DATA`; 8 Vecs `(cap,ptr,len)` at +0x00..+0xbf (states +0x00, cells +0x18, colours +0x30, coloured +0x48, props +0x60, arts +0x78, pictures +0x90, walls +0xa8), lo +0xc0, size +0xcc, init flag +0xd8. `hub_backdrop.hall_plan` zeroes the six extra lengths (+0x40/+0x58/+0x70/+0x88/+0xa0/+0xb8) only when no Plan was delivered |
| 2301 Hall template builder | 0x140db1780 | **0x141ffbd00** (replaced) | 2301 code template = 4,519 unique cells, 4,545 writes, bounds x15..93 y63..69 z35..93, canonical hash `ef62bc538e23789f2aeb07a26e6be5d600f398be1069414ea21651b74c4e63fb` |
| 2301 template table | - | **hall_2301_cells.bin** | HUBP v1, 4,519 cells, 587 runs, 2,461 bytes; generated by `mods/hub_backdrop/tools/export_hall_2301_cells.py` from `tools/hall_2301_template_cells.json` |
| 2801 2301-template placement | - | **client+0x10af0** world, layer sizes +0x1784 / +0x8a8 / +0x8b0 | `hub_backdrop.frame`, once realm kind at `client+0x40d0` is 1 for 10 frames; `place_hall_layout_with(HALL_2301_TABLE, Some(HALL_POI_STANDS), ...)` writes template cells only at air positions (template `0xCC0` skipped), then the stands table as `0xD00` over any state; stores `_HALL_CELLS` and `_HALL_STANDS` |
| `hub_backdrop.hall_portal_stands` | - | **0x1403b434f** (`e85c08c500`, `call 0x141004bb0`; resume `0x1403b4354`) | 2801 only: skips the realm-enter loop's stock Portal Stand writes at the 2801 Plan ring (17 positions x45..83 y65..67 z82..97) |
| `hub_backdrop.hall_plan_data` | - | **0x141c1570f** (`e8bc9ce7fe`, `call 0x140a8f3d0`; resume `0x141c15714`) | 2801 only: flate2 gzip decoder construction in the Plan loader closure `0x141c15680..0x141c158d6`; handler writes our gzip Plan ptr/len into the 48-byte input descriptor at `(*ctx).rdx`, leaves the client decode buffer ptr/cap untouched, stores live `0x140a8f3d0` in continuation slot `PEBBLE_ORIGINAL_HUB_BACKDROP_HALL_PLAN_DATA` and returns `ACTION_CALL_ORIGINAL`; counters `PEBBLE_HUB_BACKDROP_PLAN_DELIVERIES` / `_PLAN_CELLS` / `_PLAN_PROPS` / `_PLAN_PICTURES` / `_PLAN_WALLS` / `_PLAN_ARTS` / `_PLAN_STANDS` |
| Plan decoder slot | - | **0x140a8f3d0** | slot `PEBBLE_HUB_BACKDROP_PLAN_DECODE` (0 = the constant `HALL_PLAN_DECODE_VA_2801`) |
| our gzip JSON Plan | - | **hall_plan_2801.json.gz** | 1,656 bytes, SHA-256 `dd725ae7a04085b03f58477a045ec494fd97c68d70a8b5300ef45839c115640d`; decompressed JSON 12,025 bytes, SHA-256 `45f0a4083f08ca41817e28a372a2a8ee97a2d5088bd1df0c616e1cb967f6af9b`; meta `cells=0 props=36 pictures=16 walls=0 arts=10 portal_stands=17 gzip_bytes=1656 json_bytes=12025`; built by `mods/hub_backdrop/tools/build_hall_plan_2801.py` from `worlds/hub/hall_pois_2801.json` |
| Portal Stand table | - | **hall_poi_stands.bin** | HUBP v1, 17 cells, 17 runs, 96 bytes, state `0xCC0` (written live as `0xD00`); default = the 17 state-`0xCC0` cells of `hall_2301_template_cells.json` |

## hub_preview

Ported to 2801 on 2026-12-31: five slots (`PEBBLE_HUB_PREVIEW_START`,
`PEBBLE_HUB_PREVIEW_END`, `PEBBLE_HUB_PREVIEW_WORLD_COLUMN`,
`PEBBLE_HUB_PREVIEW_WORLD_COLUMN_NEAR`, `PEBBLE_HUB_PREVIEW_WORLD_SECTION`) carry
the 2801 values `0x140254610`, `0x14025798F`, `0x140155600`, `0x1416DE7B0`,
`0x141003090` (0 = the 1602 constant); see
[`native-hooks-znw-preview.md`](native-hooks-znw-preview.md).

## Verification

Current (2027-01-01, after `hub_backdrop.hall_plan_data`):

- `cargo test --release hub_backdrop`: **24 passed** (0 failed; `483 filtered out`; `contract` 0 passed, 2 filtered).
- `python -m _re.native_check --hook hub_backdrop.cells@2801 --hook hub_backdrop.frame@2801 --hook hub_backdrop.hall_plan@2801 --hook hub_backdrop.hall_plan_lights@2801 --hook hub_backdrop.hall_portal_stands@2801 --hook hub_backdrop.hall_plan_data@2801 --hook hub_backdrop.hall_layout@2801`: **result: PASS** (7 hook ids; cells 2 cases, frame 6, the four 2801 hook handlers 2 each, hall_layout 1). The 2301 run `--hook hub_backdrop.cells --hook hub_backdrop.frame` is also **result: PASS**.
- Launcher dry run `--native-mods all` on 2801: exit 0, `Verified 131 patches from 21 mod(s), skipped 1`, `caves 2801: 23 runtime-verified, 0 proposed`, `native: 59 hooks from 24 mods; byte patches: 131`.
- `python -m unittest _re.test_build_2801`: `Ran 10 tests in 9.988s` / `OK`, exit 0 (expected native hook count 58 -> 59).
- Generator `--check`: exit 0, `build_hall_plan_2801: all 4 generated files match the build`; position probe (effective world, support below or on an adjacent block): exit 0, `checked 21 Sign props at y in (65, 66): 21 OK, 0 FAIL`.
- Live 2801 run with the new Plan hook: not done in this pass.

Earlier record (2026-12-31, before the Plan delivery hook):

- `cargo test --release hub_backdrop`: **16 passed** (0 failed).
- `cargo test --release flat_world`: 33 passed.
- `_re.native_check --hook hub_backdrop.cells@2801 --hook hub_backdrop.frame@2801 --hook hub_backdrop.hall_plan@2801 --hook hub_backdrop.hall_plan_lights@2801 --hook hub_backdrop.hall_portal_stands@2801`: **result: PASS** (all five hook ids; the skip hooks compare `action`, `hook_va`, `manifest_original`, `exe_original` from the 2801 exe, `counter_delta`).
- Launcher dry run `--native-mods all` on 2801: exit 0, `Verified 131 patches from 21 mod(s), skipped 1`, `caves 2801: 23 runtime-verified, 0 proposed`, `native: 57 hooks from 23 mods; byte patches: 131`.
- Live 2801 run (`verify_ingame --build 2801 --native-mods all --duration 60 --json`, fresh account `halltpl2801`): PASS; counters `PLAN_SKIPS=151332`, `PLAN_LIGHT_SKIPS=17`, `STAND_SKIPS=17`, `HALL_PLACES=1`, `HALL_CELLS=1151`; world dump has 17 `0xD00` at the 2301 ring and 0 at the new 2801 ring.
- The flat_world 2801 entries are part of the final sweep.

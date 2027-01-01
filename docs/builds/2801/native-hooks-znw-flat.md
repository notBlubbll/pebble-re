# 2801 native hook table - flat_world, hub_backdrop, hub_preview

The three znw native-only mods (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\<mod>\native`),
ported from build 2301 to build 2801 (`2026122801`):
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`.
Every `original` was read from the 2801 exe at the 2801 VA. The per-build
offsets are manifest `slots` keys ("slot 0 = the 2301 constant"), listed in
[`native-constants-znw-flat.md`](native-constants-znw-flat.md).

## flat_world (9 hooks, `native/manifest-2801.json`)

| hook | 2301 VA | 2801 VA | 2801 original | resume / skip | evidence |
|---|---:|---:|---:|---:|---|
| `flat_world.seed_stream` | 0x1412258c0 | **0x141ae9270** | `415741564155` | 0x141ae9276 | streaming generator `0x141ae9270..0x141aeceff`, shape twin of 2301 `0x1412258c0..0x14122951f` (mnemonic 8-gram overlap 0.89) |
| `flat_world.flatten_full` | 0x14110ddeb | **0x141a82c6b** | `488b942488010000` (`mov rdx,[rsp+0x188]`) | 0x141a82c73 | whole-world generator `0x141a81750..0x141a842ec`; the terrain fill call is `0x1419cbf40` at `0x141a82c66` |
| `flat_world.flatten_stream` | 0x1412289bc | **0x141aec353** | `488db42460080000` (`lea rsi,[rsp+0x860]`) | 0x141aec35b | in the streaming generator; the drift candidate `0x14156d993` is a false match inside an unrelated function |
| `flat_world.dims_flatten` | 0x1412080cf | **0x141ace843** | `488d942480020000` (`lea rdx,[rsp+0x280]`) | 0x141ace84b | dims generator `0x141ac97f0..0x141ad02a1`; the World hand-off (`mov r8d,0x17a8; mov rcx,rsi; call 0x142dcbf20`) |
| `flat_world.biome_plain` | 0x141046430 | **0x1419851a0** | `415656575553` | 0x1419851a6 | biome sampler, exact shape match (451 instructions); seed offset `+0x50` and the result stores `+0/+4/+8` are unchanged |
| `flat_world.no_creatures` | 0x14035cd52 | **0x1403fd156** | `e83530faff` (`call 0x1403a0190`) | 0x1403fd15b | the critter update call in the sim tick `0x1403d5970..0x140413049`; `rcx = rdi = client` at `0x1403fd153` |
| `flat_world.superflat_size` | 0x1417aa3ba | **0x141eaffa0** | `ba0c000000` (`mov edx,0xc`) | 0x141eaffa5 | superflat wrapper `0x141eaff70..0x141eb01ec`; the builder call is `0x141a93690` |
| `flat_world.superflat_header` | 0x1417aa496 | **0x141eb009e** | `48b8070000000c000000` | 0x141eb00a8 | the header pair is stored at `[rsp+0x18c0]` |
| `flat_world.superflat_centre` | 0x1417aa4b7 | **0x141eb00c1** | `c78424d01800000000cd42` (11 bytes) | 0x141eb00cc | the spawn x/y are at `[rsp+0x18c8]` and z at `[rsp+0x18d0]`; the World copy is at `rsp+0x40` and `rsi` is the wrapper's own object, so the 2801 handler writes through the `SUPERFLAT_WORLD` slot (`0x40`) instead of `rsi` |

## hub_backdrop (6 hooks, `native/manifest-2801.json`)

| hook | 2301 VA | 2801 VA | 2801 original | resume | evidence |
|---|---:|---:|---:|---:|---|
| `hub_backdrop.cells` | 0x140d8db8f | **0x140c4b04f** | `e80cc83b00` (`call 0x141007860`) | 0x140c4b054 | world generator `0x140c4a870..0x140c4b24b` (2301 `0x140d8d3b0..0x140d8dd8b`, same size `0x9db`) |
| `hub_backdrop.frame` | 0x140377330 | **0x14041a820** | `4157415641554154` | 0x14041a828 | player-update function entry `0x14041a820..0x14041fec8`; the drift candidate `0x14041a840` is mid-instruction (inside the `movaps` at `0x14041a83a`). On 2801 it also writes `hall_2301_cells.bin` into `client+0x10AF0` once the realm kind (`+0x40D0`) is Hall (1) for 10 frames and writes the Portal Stand table `hall_poi_stands.bin` as `0xD00`, then calls finish `0x141007860` |
| `hub_backdrop.hall_plan` | - | **0x141ffbe63** | `e8e87200ff` (`call 0x141003150`) | 0x141ffbe68 | 2801 only: the main cell-writer call in the joined-Hall Plan builder `0x141ffbd00..0x141ffe679` (the embedded gzip JSON `Plan` at `0x1436db3cc`, length `0xcdf4`, 151,332 cells). While our Plan was NOT delivered (`hub_backdrop.hall_plan_data` did not run), the handler `pebble_handler_hub_backdrop_hall_plan` zeroes the six Plan extra Vec lengths at `0x142dd3238` (+0x40 colours, +0x58 coloured, +0x70 props, +0x88 arts, +0xA0 pictures, +0xB8 walls) and returns `ACTION_RETURN`, so no stock Plan extras are built and the stock Plan cells are never written. When our Plan WAS delivered, the extras are ours (kept); the handler returns `ACTION_RETURN` while our Plan has 0 cells (default) and `ACTION_CALL_ORIGINAL` (continuation slot = live `0x141003150`) when it carries cells |
| `hub_backdrop.hall_plan_lights` | - | **0x141ffc618** | `e8336b00ff` (`call 0x141003150`) | 0x141ffc61d | 2801 only: the Plan builder's second cell-writer call (Portal Stand / light cells, 17 calls). `pebble_handler_hub_backdrop_hall_plan_lights` returns `ACTION_RETURN` |
| `hub_backdrop.hall_portal_stands` | - | **0x1403b434f** | `e85c08c500` (`call 0x141004bb0`) | 0x1403b4354 | 2801 only: the realm-enter loop in `0x1403b24c0` that writes stock Portal Stand cells (`0xCC0`, upgraded to `0xD00` by `0x140bc7420`) at the 2801 Plan's 17 stand positions (x45..83 y65..67 z82..97). `pebble_handler_hub_backdrop_hall_portal_stands` returns `ACTION_RETURN` |
| `hub_backdrop.hall_plan_data` | - | **0x141c1570f** | `e8bc9ce7fe` (`call 0x140a8f3d0`) | 0x141c15714 | 2801 only: the flate2 gzip decoder construction inside the Plan loader closure `0x141c15680..0x141c158d6`. The handler `pebble_handler_hub_backdrop_hall_plan_data` writes our generated gzip Plan (`hall_plan_2801.json.gz`, pointer and length) into the 48-byte decoder input descriptor at `(*ctx).rdx` (leaving the client's decode buffer ptr/cap untouched), records the Plan counters, stores the live `0x140a8f3d0` in the continuation slot and returns `ACTION_CALL_ORIGINAL`. The builder then builds our props/pictures/walls/arts/cells from `worlds/hub/hall_pois_2801.json` (see [`hall-poi-placement.md`](hall-poi-placement.md)) |

All four 2801-only hooks (`hall_plan`, `hall_plan_lights`,
`hall_portal_stands`, `hall_plan_data`) are 2801 only (`manifest-2801.json`,
`"builds": ["2801"]`); the 2301 base manifests do not carry them. The
title-screen backdrop generator is a different function (`0x140d8d3b0` /
`0x140c4a870`, `hub_backdrop.cells`); the 2801 Plan builder runs at join while
`client+0x40d0` is still 0, so the hooks are not gated on the realm kind at
build time. `ACTION_RETURN` (0) makes the `Entry::Call` trampoline `ret` to the
resume address without running the call
(`mods/native/pebble_native/src/trampoline.rs`); `ACTION_CALL_ORIGINAL` (1)
jumps to the address stored in the hook's continuation slot. The 2301 template
table is `mods/hub_backdrop/native/hall_2301_cells.bin` (4,519 cells, 587 runs,
2,461 bytes), generated by `tools/export_hall_2301_cells.py` from
`tools/hall_2301_template_cells.json`; at placement, cells are written only at
air positions (server snapshot cells win) and the 17 Portal Stand cells
(`hall_poi_stands.bin`, default the 2301 ring) are written as `0xD00` over
existing cells to match live 2301. Counters:
`PEBBLE_HUB_BACKDROP_PLAN_SKIPS`, `PEBBLE_HUB_BACKDROP_PLAN_LIGHT_SKIPS`,
`PEBBLE_HUB_BACKDROP_STAND_SKIPS`, `PEBBLE_HUB_BACKDROP_HALL_PLACES`,
`PEBBLE_HUB_BACKDROP_HALL_CELLS`, `PEBBLE_HUB_BACKDROP_HALL_STANDS`,
`PEBBLE_HUB_BACKDROP_PLAN_DELIVERIES`, `PEBBLE_HUB_BACKDROP_PLAN_CELLS`,
`PEBBLE_HUB_BACKDROP_PLAN_PROPS`, `PEBBLE_HUB_BACKDROP_PLAN_PICTURES`,
`PEBBLE_HUB_BACKDROP_PLAN_WALLS`, `PEBBLE_HUB_BACKDROP_PLAN_ARTS`,
`PEBBLE_HUB_BACKDROP_PLAN_STANDS`.

Slots: `PEBBLE_HUB_BACKDROP_FINISH` `0x141007860`, `PEBBLE_HUB_BACKDROP_WRITE`
`0x141003150`, `PEBBLE_HUB_BACKDROP_APPLY` `0x14026e530`,
`PEBBLE_HUB_BACKDROP_SPAWN` `0x1bd6c`, `PEBBLE_HUB_BACKDROP_CAMERA` `0x17154`,
`PEBBLE_HUB_BACKDROP_PLAN_DATA` `0x142dd3238`,
`PEBBLE_HUB_BACKDROP_REALM` `0x40d0`, `PEBBLE_HUB_BACKDROP_WORLD` `0x10af0`,
`PEBBLE_HUB_BACKDROP_HALL_KIND` `1`,
`PEBBLE_HUB_BACKDROP_PLAN_DECODE` `0x140a8f3d0`.
The stock menu spawn (17.5, 65, 128.5), the camera offset (-3, 2, 0), effect id 4
and the 200-frame cadence are unchanged on 2801.

## hub_preview

The five section hooks (`section_count`, `section_draw`, `section_block`,
`section_fog_near`, `section_fog_far`) were ported to 2801 on 2026-12-31 and
`native/manifest-2801.json` now lists them; the full table is in
[`native-hooks-znw-preview.md`](native-hooks-znw-preview.md). In short: the
preview function is `0x140254610..0x14025798F`, the column accessor
`0x140155600` (and an identical copy at `0x1416DE7B0`), the sites
`0x140254EC7`, `0x140255230`, `0x1402552D1` (the record lookup is inlined on
2801, so this one is a mid-function jump hook with resume `0x1402552D8` and
skip `0x1402552F8`), `0x140255B9B` and `0x140255B00`.

## Verification (2027-01-01, after `hub_backdrop.hall_plan_data`)

- `cargo test --release hub_backdrop`: **24 passed, 0 failed** (`483 filtered out`; `contract` 0 passed, 2 filtered); exit 0.
- `python -m _re.native_check --hook hub_backdrop.cells@2801 --hook hub_backdrop.frame@2801 --hook hub_backdrop.hall_plan@2801 --hook hub_backdrop.hall_plan_lights@2801 --hook hub_backdrop.hall_portal_stands@2801 --hook hub_backdrop.hall_plan_data@2801 --hook hub_backdrop.hall_layout@2801`: **result: PASS** (cells 2 cases, frame 6, hall_plan 2, hall_plan_lights 2, hall_portal_stands 2, hall_plan_data 2, hall_layout 1). The 2301 run `--hook hub_backdrop.cells --hook hub_backdrop.frame` is also `result: PASS` (exit 0).
- Launcher dry run `--native-mods all` on 2801: exit 0, `Verified 131 patches from 21 mod(s), skipped 1`, `caves 2801: 23 runtime-verified, 0 proposed`, `native: 59 hooks from 24 mods; byte patches: 131`.
- `python -m unittest _re.test_build_2801`: `Ran 10 tests in 9.988s` / `OK`, exit 0 (expected native hook count 58 -> 59).
- Generator `python mods/hub_backdrop/tools/build_hall_plan_2801.py --check` (znw_pb-server): exit 0, `build_hall_plan_2801: all 4 generated files match the build`; delivered gzip 1,656 bytes SHA-256 `dd725ae7a04085b03f58477a045ec494fd97c68d70a8b5300ef45839c115640d`, JSON 12,025 bytes SHA-256 `45f0a4083f08ca41817e28a372a2a8ee97a2d5088bd1df0c616e1cb967f6af9b`.
- Position probe `python mods/hub_backdrop/tools/check_hall_poi_positions.py` (effective world: Hub map + 2301 template + Portal Stand table; support below or on an adjacent block): exit 0, `checked 21 Sign props at y in (65, 66): 21 OK, 0 FAIL`.
- Live 2801 run with the new Plan hook: not done in this pass; it is a separate step. See [`hall-poi-placement.md`](hall-poi-placement.md).

### Earlier record (2026-12-31, before the Plan delivery hook)

- `cargo test --release hub_backdrop`: **16 passed, 0 failed** (`469 filtered out`; `contract` 0 passed, 2 filtered); exit 0.
- `cargo test --release flat_world`: 33 passed, 0 failed.
- `python -m _re.native_check --hook hub_backdrop.cells@2801 --hook hub_backdrop.frame@2801 --hook hub_backdrop.hall_plan@2801 --hook hub_backdrop.hall_plan_lights@2801 --hook hub_backdrop.hall_portal_stands@2801`: **result: PASS** (cells 2 cases, frame 6, hall_plan 2, hall_plan_lights 2, hall_portal_stands 2; the skip hooks compare `action`, `hook_va`, `manifest_original`, `exe_original` from the 2801 exe, and `counter_delta`).
- Launcher dry run `--native-mods all` on 2801: exit 0, `Verified 131 patches from 21 mod(s), skipped 1`, `caves 2801: 23 runtime-verified, 0 proposed`, `native: 57 hooks from 23 mods; byte patches: 131`.
- `python -m unittest _re.test_build_2801`: `Ran 10 tests in 8.596s` / `OK`, exit 0.
- Live 2801 run (`verify_ingame --build 2801 --native-mods all --duration 60 --json`, fresh account `halltpl2801`): PASS, 57 hooks injected; live counters `PLAN_SKIPS=151332`, `PLAN_LIGHT_SKIPS=17`, `STAND_SKIPS=17`, `HALL_PLACES=1`, `HALL_CELLS=1151`; final world dump has 17 `0xD00` Portal Stand cells at the 2301 ring and none at the new 2801 ring. See [`hub-layout-2801.md`](hub-layout-2801.md).
- The flat_world 2801 native checks and the full dry run are part of the final sweep.

## Changed files (znw_pb-server)

- `mods/flat_world/native/manifest-2801.json` (new), `mod.rs`, `native_check.py`
- `mods/hub_backdrop/native/manifest-2801.json`, `mod.rs`, `native_check.py`, `README.md`
- `mods/hub_backdrop/native/hall_2301_cells.bin` (new), `mods/hub_backdrop/tools/export_hall_2301_cells.py` (new), `mods/hub_backdrop/tools/hall_2301_template_cells.json` (new)
- 2027-01-01 (Hall POI placement): `worlds/hub/hall_pois_2801.json` (new), `mods/hub_backdrop/tools/build_hall_plan_2801.py` (new), `mods/hub_backdrop/tools/check_hall_poi_positions.py` (new), `mods/hub_backdrop/native/hall_plan_2801.json.gz` (new), `mods/hub_backdrop/native/hall_plan_2801.json` (new), `mods/hub_backdrop/native/hall_plan_2801.meta` (new), `mods/hub_backdrop/native/hall_poi_stands.bin` (new), `mods/hub_backdrop/native/mod.rs`, `manifest-2801.json`, `native_check.py`, `README.md`, `mods/hub_backdrop/README.md`
- `mods/hub_preview/native/manifest-2801.json` (new)
- pebble-re: `_re/test_build_2801.py`, `.gitignore`, `docs/builds/2801/hub-layout-2801.md`, `docs/builds/2801/README.md`, `docs/builds/2801/hall-poi-placement.md` (new), `native-hooks-znw-flat.md`, `native-constants-znw-flat.md`

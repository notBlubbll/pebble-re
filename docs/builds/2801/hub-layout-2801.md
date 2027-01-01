# Our Hub layout on build 2801: cause, 2301-template placement and verification

> **Update (2027-01-01):** the "No 2301 sign/stand prop replication on 2801"
> gap below is now closed by delivering our own generated gzip JSON `Plan`
> through the 2801-only hook `hub_backdrop.hall_plan_data`. The Plan placement
> file, generator, hook, counters and verification are in
> [`hall-poi-placement.md`](hall-poi-placement.md). The sections below record
> the earlier state (stock Plan suppressed, 2301 template cells placed).

Date: 2026-12-31. Scope: the 2801 client's joined `hall` world in OUR Hub on
`znw_pb-server` (dev server `127.0.0.1:28444`). Builds (all VAs are preferred-base
VAs, image base `0x140000000`):

| build | exe | bytes | SHA-256 |
|---|---|---:|---|
| 2301 | `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` | 54,808,064 | `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9` |
| 2801 | `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe` | 64,183,808 | `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2` |

## 1. Cause

- **The 2801 joined-Hall placer is `0x141FFBD00..0x141FFE679`.** It reads the
  embedded gzip JSON `Plan` at VA **`0x1436DB3CC`** (length `0xCDF4` = 52,724 bytes,
  SHA-256 `196d69a1e62bdb72c0069bae1b2e190483966e6dee86c3ddcc3cf2f84ecb9c78`;
  decompressed 346,225 bytes, SHA-256
  `9642f48add2bcc303cedb825387b349b7bfd92633fce75bfc1e29080ef8e132b`) and
  writes **151,332 non-air cells** (x 1..126, y 40..105, z 0..126) through the
  2801 cell writer `0x141003150` at two call sites:
  - `0x141FFBE63`: `e8e87200ff` (`call 0x141003150`) - main cell loop (151,332
    calls in the live trace);
  - `0x141FFC618`: `e8336b00ff` (`call 0x141003150`) - Portal Stand / light
    cells (17 calls).
  It also places 116 props (42 Sign, 46 Cushion, 19 Crystal, 7 Trophy, 2
  ChristmasTree), 36 pictures, 58 walls and 10 arts, and sets the arrival pose
  `(64.5, 65, 77.5)`.
- **The title-screen backdrop is a different function.** `hub_backdrop.cells` at
  `0x140C4B04F` sits in `0x140C4A870..0x140C4B24B` (2301 twin
  `0x140D8D3B0..0x140D8DD8B`, same `0x9DB` size, 6,984 cells: floor `0x1AC0` x
  11..230 / z 121..135, carpet `0x1D00`, border `0x1A40`, pillars `0x1A8`, 31
  portal pairs `0x380`, lights `0xCC0`). It is called only from the title
  constructors (`0x1400739D0` on 2801, `0x140065CD0` on 2301).
  `0x140D6DED0` is **not** this generator: it is the kind-1 dims generator
  (`0x140D6DED0..0x140D792E9`, 2801 twin `0x140C2A120..0x140C3582A`), whose
  writer calls pass states `0xDC0`/`0xD80`.
- **Order relative to `block_snapshot_cells`.** The Plan builder runs while the
  client's realm field `client+0x40D0` is still `0` (the previous realm); the
  realm switches to Hall (`1`) after the world is built. The server's
  `block_snapshot_cells` (675,629 cells for `hall_cells.txt`, plus the arena
  overlay, arena ruins and `dbo.world_edits`) is applied and wins at every
  position it covers. Live 2801 before-fix final-world dump (layers y 63..69):
  37,694 non-air cells, all at positions present in the server snapshot;
  34,479 matched the base snapshot and 3,215 matched the 5,051 `dbo.world_edits`
  rows for `realm_key='hall'`. The Plan survived where the server sends no cell
  (**29,780 Plan cells**: 9,047 at y 40..47, 18,129 at y 48..63, 1,862 at y
  80..95, 742 at y 96..105) and as objects (props, pictures, walls, arts).
- **The 2801 Plan's new Portal Stand ring is also written by a second path.**
  The realm-enter loop in `0x1403B24C0` writes Portal Stand blocks at the 2801
  Plan's 17 stand positions (x 45..83, y 65..67, z 82..97) through
  `set_block_with_light 0x141004BB0` at **`0x1403B434F`** (`e85c08c500`,
  `call 0x141004BB0`), state `0xCC0`, then `0x140BC7420` upgrades them to
  `0xD00`. This happens even when the Plan cell-writer hooks skip the Plan's own
  cells.
- **2301 reference.** 2301 has no Plan blob. `0x140DB1780..0x140DB3EEF` (kind 3
  of `0x140D79EA0`, `src/dims/hub.rs`) writes **4,545 cell writes -> 4,519
  unique positions** at x 15..93, y 63..69, z 35..93 with 11 states:
  `0x1A40` Stone Bricks 2,518; `0x1AC0` Polished Stone 1,830; `0x1A8` Oak Planks
  68; `0x340` Blue Torch 38; `0xCC0` Portal Stand 17; `0x3D90` Yellow Neon Light
  14; `0x1C40` Yellow Wool 8; `0x1800` Wool 8; `0x1D40` Orange Wool 8; `0x180`
  Oak Planks 6; `0x900` Campfire 4. It also places 8 sign records via
  `0x140DB1410` and 3 "Richest players" stand signs via `0x140DB0E90`. Live 2301
  ends with the 17 Portal Stand cells at the 2301 ring (x 53..75, y 65, z 37..91)
  as `0xD00`; the other template cells are covered by the server snapshot. The
  canonical hash of the 2301 template cells (`x,y,z,state\n` sorted) is
  `ef62bc538e23789f2aeb07a26e6be5d600f398be1069414ea21651b74c4e63fb`.
  - 2301 vs 2801 built-in template: 3,852 common positions, 1,523 same state,
    2,329 different, 667 only 2301, 147,480 only 2801 (see
    [`hall-template.md`](hall-template.md)).
- **No 2301 sign/stand prop replication on 2801 (documented gap - CLOSED
  2027-01-01).** The 2301 sign builder `0x140DB1410` has no identical 2801
  twin: its record constants (`0x40D`, `0x1010000`) occur in the unrelated
  small function `0x141E15E70` on 2801, and the 2301 "Richest players" text
  builder `0x140DB0E90` is replaced by the data-driven Plan (2801 has no
  `Richest players` strings; the Plan's signs are `Top guild` / `This week`).
  Reproducing the 0x140DB1410/0x140DB0E90 prop records would mean
  reconstructing the 2301 0xd8-byte prop records and the 2801 world prop-list
  insertion; that was not done. Instead the gap is closed by the 2801-only hook
  `hub_backdrop.hall_plan_data`, which hands the client's own flate2 decoder a
  generated gzip JSON `Plan` (built by
  `znw_pb-server/mods/hub_backdrop/tools/build_hall_plan_2801.py` from
  `znw_pb-server/worlds/hub/hall_pois_2801.json`): the 2301 signs and richest
  stands, the stock leaderboard board, vendor signs and 16 Museum pictures are
  Plan data now, so no 2301 prop record has to be reconstructed. Server-driven
  `signs`, `player_heads`, `hung_pictures` and `realm_props` are separate
  message handlers and keep working. See
  [`hall-poi-placement.md`](hall-poi-placement.md).

## 2. The fix (client-side, 2801 only)

All in znw_pb-server `mods\hub_backdrop\native\` (`manifest-2801.json` only; the
2301 base manifests are untouched). Each hook is `Entry::Call`; returning
`ACTION_RETURN` (0) makes the trampoline `add rsp, 0xD8; ret` to the resume
address without running the call (`mods/native/pebble_native/src/trampoline.rs`).

| hook | 2801 site | original | resume | handler / counter |
|---|---:|---|---:|---|
| `hub_backdrop.hall_plan` | `0x141FFBE63` | `e8e87200ff` (`call 0x141003150`) | `0x141FFBE68` | `pebble_handler_hub_backdrop_hall_plan` / `PEBBLE_HUB_BACKDROP_PLAN_SKIPS` |
| `hub_backdrop.hall_plan_lights` | `0x141FFC618` | `e8336b00ff` (`call 0x141003150`) | `0x141FFC61D` | `pebble_handler_hub_backdrop_hall_plan_lights` / `PEBBLE_HUB_BACKDROP_PLAN_LIGHT_SKIPS` |
| `hub_backdrop.hall_portal_stands` | `0x1403B434F` | `e85c08c500` (`call 0x141004BB0`) | `0x1403B4354` | `pebble_handler_hub_backdrop_hall_portal_stands` / `PEBBLE_HUB_BACKDROP_STAND_SKIPS` |

1. **Stock Plan cells skipped** at the two `0x141003150` call sites in
   `0x141FFBD00`.
2. **Stock Plan props/pictures/walls/arts suppressed:** on its first call,
   `hub_backdrop.hall_plan` zeroes the six extra Vec lengths of the decoded Plan
   struct at `0x142DD3238`: `+0x40` colours, `+0x58` coloured, `+0x70` props,
   `+0x88` arts, `+0xA0` pictures, `+0xB8` walls. States (`+0x00`) and cells
   (`+0x18`) are untouched. This stops the 116 props, 36 pictures, 58 walls and
   10 arts of the stock 2801 Plan; it does not touch the client's separate
   `signs` / `player_heads` / `hung_pictures` / `realm_props` message handlers.
3. **2801 static Portal Stand ring suppressed** by `hub_backdrop.hall_portal_stands`
   at `0x1403B434F`.
4. **2301 template cells written at the 2301 positions:** `hub_backdrop.frame`
   waits until `client+0x40D0 == 1` (Hall) for 10 frames, then writes the
   embedded **`hall_2301_cells.bin`** table (4,519 cells, 587 runs, 2,461 bytes,
   HUBP v1) through the 2801 cell writer into the live world at `client+0x10AF0`,
   then calls the finish routine `0x141007860`. Generated by
   `mods\hub_backdrop\tools\export_hall_2301_cells.py` from
   `mods\hub_backdrop\tools\hall_2301_template_cells.json` (the emulated 2301
   `0x140DB1780` write stream).
   - **Snapshot precedence:** a template cell is written only where the current
     world state is air (0); every non-air server snapshot cell (base, arena,
     DB edits) wins. The **17 Portal Stand cells** are the deliberate exception:
     they are written as `0xD00` at the 2301 ring positions even over an
     existing server cell, because the live 2301 client also ends with `0xD00`
     at exactly those 17 positions (its `0xCC0` template stands are converted by
     the client's portal-stand pass). In the final live run this produced
     `HALL_CELLS = 1151` = 1,134 air positions + 17 Portal Stand overrides.
   - Slots in `manifest-2801.json`: `PEBBLE_HUB_BACKDROP_WRITE = 0x141003150`,
     `PEBBLE_HUB_BACKDROP_FINISH = 0x141007860`,
     `PEBBLE_HUB_BACKDROP_PLAN_DATA = 0x142DD3238`,
     `PEBBLE_HUB_BACKDROP_REALM = 0x40D0`,
     `PEBBLE_HUB_BACKDROP_WORLD = 0x10AF0`,
     `PEBBLE_HUB_BACKDROP_HALL_KIND = 1`, plus the existing spawn/camera/apply
     slots. All new hooks and slots are 2801-only; 2301 has no entry.
   - A realm-kind gate at the Plan builder is impossible: live trace at
     `0x141FFBD00` entry and at the cell writes shows `client+0x40D0 == 0`; the
     kind becomes Hall only after the world is built. The title screen does not
     call `0x141FFBD00` (it calls `0x140C4A870`), so the title screen is
     unchanged.
5. **What stays:** our Hub from the server's `block_snapshot_cells` (including
   `worlds/hub/hall_cells.txt`, `hub_arena_cells.txt`, arena ruins and
   `dbo.world_edits`), server-driven `portal_opened`/`portal_lead` (per-player
   Home portals and `hub_preview`), `signs`, `player_heads`, `hung_pictures` and
   `realm_props`, and the title-screen `hub_backdrop.cells` Hub replacement.
6. **What is suppressed:** the 2801 Plan's 151,332 cells, its 17-cell ring, and
   its 116 props / 36 pictures / 58 walls / 10 arts.

Counters: `PEBBLE_HUB_BACKDROP_PLAN_SKIPS`,
`PEBBLE_HUB_BACKDROP_PLAN_LIGHT_SKIPS`, `PEBBLE_HUB_BACKDROP_STAND_SKIPS`,
`PEBBLE_HUB_BACKDROP_HALL_PLACES`, `PEBBLE_HUB_BACKDROP_HALL_CELLS` (plus the
existing `_INJECTS`, `_CELLS`, `_FIXES`, `_NV`).

## 3. Verification

All commands were run in pebble-re
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` with
`PEBBLE_EXTRA_MODS = C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`.

### 3.1 Rust unit tests and build

```
cargo test --release hub_backdrop
```
(cwd `mods\native\pebble_native`)

```
running 16 tests
...
test result: ok. 16 passed; 0 failed; 0 ignored; 0 measured; 469 filtered out; finished in 0.01s

running 0 tests
test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out; finished in 0.00s
```
Exit code 0. New tests: `the_2801_hall_template_is_the_2301_code_template`,
`clearing_plan_extras_zeroes_only_the_six_extra_lengths`,
`world_state_reads_uniform_and_full_sections`,
`placing_the_2301_template_respects_existing_world_cells`,
`the_2801_manifest_carries_the_hall_template_slots` (plus the earlier
hall_plan tests).

`cargo build --release` in `mods\native\pebble_native`: `Finished release
profile [optimized] target(s) in 6.90s`, exit 0.

### 3.2 Native differential check

```
python -m _re.native_check --hook hub_backdrop.cells@2801 --hook hub_backdrop.frame@2801 --hook hub_backdrop.hall_plan@2801 --hook hub_backdrop.hall_plan_lights@2801 --hook hub_backdrop.hall_portal_stands@2801
```

```
hub_backdrop.cells@2801: 2 case(s), compare ['hash', 'writes', 'cells'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
hub_backdrop.frame@2801: 6 case(s), compare ['flags', 'spawn', 'camera'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
hub_backdrop.hall_plan@2801: 2 case(s), compare ['action', 'hook_va', 'manifest_original', 'exe_original', 'counter_delta'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
hub_backdrop.hall_plan_lights@2801: 2 case(s), compare ['action', 'hook_va', 'manifest_original', 'exe_original', 'counter_delta'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
hub_backdrop.hall_portal_stands@2801: 2 case(s), compare ['action', 'hook_va', 'manifest_original', 'exe_original', 'counter_delta'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
result: PASS
```
All cases PASS; exit code 0. The three skip hooks matched the manifest VAs/originals and the raw 2801 exe bytes (`e8e87200ff` at `0x141FFBE63`, `e8336b00ff` at `0x141FFC618`, `e85c08c500` at `0x1403B434F`).

### 3.3 Launcher dry run (2801, `--native-mods all`)

```
python -m mods.clientside.src.launcher --dry-run --build 2801 --game "C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe" --native-mods all
```

```
Verified 131 patches from 21 mod(s), skipped 1
caves 2801: 23 runtime-verified, 0 proposed
native: 57 hooks from 23 mods; byte patches: 131
```
`hub_backdrop` hook lines:
```
native hook hub_backdrop.cells at 0x140C4B04F -> PEBBLE_TRAMP_HUB_BACKDROP_CELLS (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.frame at 0x14041A820 -> PEBBLE_TRAMP_HUB_BACKDROP_FRAME (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.hall_plan at 0x141FFBE63 -> PEBBLE_TRAMP_HUB_BACKDROP_HALL_PLAN (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.hall_plan_lights at 0x141FFC618 -> PEBBLE_TRAMP_HUB_BACKDROP_HALL_PLAN_LIGHTS (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.hall_portal_stands at 0x1403B434F -> PEBBLE_TRAMP_HUB_BACKDROP_HALL_PORTAL_STANDS (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
```
Exit code 0; `Nothing written; no game process started.` `_re\test_build_2801.py`
was updated from 56 to 57.

`python -m unittest _re.test_build_2801`:
```
Ran 10 tests in 8.596s

OK
```
Exit code 0.

### 3.4 Live 2801 run (one game at a time under `%LOCALAPPDATA%\Temp\opencode\game-launch.lock`, lock removed afterwards)

Command (fresh account `halltpl2801`; the requested `v2801hall9` account
auto-joins the Hall from its saved location before `.hub` and cannot produce a
post-command `joined`):

```
python -m mods.clientside.src.verify_ingame --build 2801 --game 'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe' --user halltpl2801 --duration 60 --server-log-dir 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\runtime\logs' --json --native-mods all --shots C:\Users\User\AppData\Local\Temp\opencode\hallfix-shots-final
```

Result (exit code 0):
```
verify: joined {'kind': 'hall'} at 19:57:24.881; watching 60s
PASS (fast mode)
  client alive after 64s: True
  joined 19:57:24.881 S>C 110: {"type":"joined","realm":{"kind":"hall"},"seed":null,"revision":12789,"editable":false,"home_size":"streamed"}
  poses_moving from account after join: 442, max gap 2.6s, last 19:58:28.594
  server close lines after join: 0
  chat command attempts: {'.hub': 1}
  chat commands delivered: {'.hub': True}
  new crash dumps: none
  launcher: Started Pebble.exe pid 19252 (memory: 131 patches from 21 mod(s))
  launcher: native: injected pebble_native.dll at 0x7fff5ef60000 (57 hook(s), thunk page 0x7ff774350000)
```
JSON evidence:
```
"pass": true,
"reason": "",
"user": "halltpl2801",
"poses": 442,
"max_gap": 2.639,
"new_dumps": [],
```
Final DLL counters and Plan lengths sampled live through Frida (no hooks; read of exports and `0x142dd3238`):
```
"PEBBLE_HUB_BACKDROP_PLAN_SKIPS": "151332",
"PEBBLE_HUB_BACKDROP_PLAN_LIGHT_SKIPS": "17",
"PEBBLE_HUB_BACKDROP_STAND_SKIPS": "17",
"PEBBLE_HUB_BACKDROP_HALL_PLACES": "1",
"PEBBLE_HUB_BACKDROP_HALL_CELLS": "1151",
"PEBBLE_HUB_BACKDROP_INJECTS": "1",
"PEBBLE_HUB_BACKDROP_CELLS": "315724",
"plan_init": 0,
"plan_lengths": ["0", "0", "0", "0", "0", "0"],
"kind": 1,
"states": {"70,64,64": 387, "64,65,64": 3328, "53,65,41": 3328, "45,67,86": 0, "15,64,72": 6720, "100,64,16": 0}
```
`HALL_CELLS = 1151` is the predicted 1,134 air positions + 17 Portal Stand overrides.
The final world dump (`%LOCALAPPDATA%\Temp\opencode\hallfix\final_2801_fixed_world.json`,
layers y 63..69):
- `0xD00` (Portal Stand) count **17**, at the 2301 ring exactly:
  `(53,65,41) (53,65,46) (53,65,82) (53,65,87) (55,65,37) (55,65,91) (61,65,37)
  (61,65,91) (64,65,64) (67,65,37) (67,65,91) (73,65,37) (73,65,91) (75,65,41)
  (75,65,46) (75,65,82) (75,65,87)`;
- the new 2801 Plan ring is gone (`0xD00` count is 17, all at the 2301 ring;
  `(45,67,86)` is 0);
- all 4,519 template positions are present; `(15,64,72)` = `0x1A40` (a template
  air position that was written), `(70,64,64)` = 387 (server DB edit preserved),
  `(100,64,16)` = 0 (a 2801 Plan cell that is not written);
- compared with the earlier 2301 live dump:
  37,668 common positions, all 37,668 with the same state, 1,147 additional
  non-air cells on 2801 (template cells written where 2301's snapshot had air),
  24 cells only in the earlier 2301 dump.

Server log for `halltpl2801`: `joined` at 19:57:24.881, `signs` revision 603,
`portal_opened`/`portal_lead` pairs (players `a4baae40...`, `133c890e...`,
`ed1d7e1b...`, e.g. stand `[[69,65,65]]`), `hung_pictures` revision 0 entries
`[]`, `realm_props` entries `[]`.

### 3.5 Screenshots

- **2801 before the fix** (`%LOCALAPPDATA%\Temp\opencode\hallfix-shots-2801-all-before\`,
  user `v2801hall2`, `--native-mods all`): `145142-021s.png` shows the stock 2801
  Museum building and the `Museum straight on` sign over our Hub.
- **2301 reference** (`%LOCALAPPDATA%\Temp\opencode\hallfix-shots-2301-90\`,
  user `v2301hall7`, `--native-mods all --duration 80`): `160301-042s.png`,
  `160312-053s.png`, `160323-064s.png`, `160333-075s.png` show our Hub (green/cyan
  floor, portals, snowman, trees) and no 2801 Museum/Market sign or trophy board.
  (Shots 000s-021s are still the Home world; the 2301 client takes ~40 s after
  `joined` to switch to the Hall.)
- **2801 final** (`%LOCALAPPDATA%\Temp\opencode\hallfix-shots-final\`, user
  `halltpl2801`, 57 hooks): `195727-000s.png` shows the `The Hallway` /
  `Time stands still` arrival; `195738-010s.png` .. `195821-053s.png` show our
  Hub's lake, forest and server-built crystal/glass content, with no stock 2801
  Museum/Market building, sign or portal-stand block in view.
  - **Caveat:** another concurrent automation (the dot-command test) sent `.c`
    to the same client at 19:57:55 / 19:58:00 / 19:58:03 and moved the player
    off the spawn plaza, so the final screenshots do not show the 2301 ring from
    the camera. The ring placement and removal of the new ring are proven by the
    world dump and the live counters above, not by the camera.
- The earlier 2801 after-fix run (`hallfix-shots-2801-after/`, user
  `v2801hall14`, before adding `hall_portal_stands`) showed the Hub without the
  2801 Museum building; that run still had the new ring in memory, which is why
  `hub_backdrop.hall_portal_stands` was added.

## 4. Unresolved / unverified

- **2301 sign/stand props are not replicated on 2801 (gap).** The 2301 template's
  8 sign records and 3 "Richest players" stands come from `0x140DB1410` /
  `0x140DB0E90`; no cheap 2801 twin exists (section 1). Server-driven `signs`,
  `player_heads`, `hung_pictures` and `realm_props` are untouched and continue to
  work.
- **`/hall` on 2801** uses the same `0x141FFBD00` Plan builder and `0x1403B24C0`
  loop, so it also loses the 2801 stock cells, extras and new ring and receives
  the 2301 template at air positions. Not tested live (`hub.realHallCellsFile` is
  null in `profiles/dev.json`).
- **2301 after this change** was not re-run live; 2301 has no entry for the new
  hooks, the base manifests are unchanged, and the native checks include only the
  2801 new hooks.
- **Live screenshots** of the final run were disturbed by a concurrent automation
  (`.c`, moved player); the world dump and counters are the authoritative live
  evidence for the final ring/stands.
- **`v2801hall9`** could not be used for the live run because its saved location
  is already the Hall; `halltpl2801` was used.
- Nothing was committed.

## 5. Changed files

znw_pb-server (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server`):

- `mods/hub_backdrop/native/mod.rs`
- `mods/hub_backdrop/native/manifest-2801.json`
- `mods/hub_backdrop/native/native_check.py`
- `mods/hub_backdrop/native/README.md`
- `mods/hub_backdrop/native/hall_2301_cells.bin` (new)
- `mods/hub_backdrop/tools/export_hall_2301_cells.py` (new)
- `mods/hub_backdrop/tools/hall_2301_template_cells.json` (new)

pebble-re (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`):

- `_re/test_build_2801.py` (expected native hook count 56 -> 57)
- `docs/builds/2801/hub-layout-2801.md`
- `docs/builds/2801/native-hooks-znw-flat.md`
- `docs/builds/2801/native-constants-znw-flat.md`

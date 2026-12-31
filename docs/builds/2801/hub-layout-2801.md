# Our Hub layout on build 2801: cause and fix

Date: 2026-12-31. Scope: the 2801 client's joined `hall` world in OUR Hub on
`znw_pb-server` (dev server `127.0.0.1:28444`). Builds (all VAs are preferred-base
VAs, image base `0x140000000`):

| build | exe | bytes | SHA-256 |
|---|---|---:|---|
| 2301 | `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` | 54,808,064 | `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9` |
| 2801 | `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe` | 64,183,808 | `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2` |

## 1. Direct answer

- **Cause.** The 2801 client builds the joined Hall base from a **new embedded gzip
  JSON `Plan`** at VA `0x1436DB3CC` (length `0xCDF4` = 52,724 bytes, SHA-256
  `196d69a1e62bdb72c0069bae1b2e190483966e6dee86c3ddcc3cf2f84ecb9c78`; decompressed
  346,225 bytes, SHA-256
  `9642f48add2bcc303cedb825387b349b7bfd92633fce75bfc1e29080ef8e132b`) instead of the
  2301 code-built Hall template. The builder is
  **`0x141FFBD00..0x141FFE679`** (kind-3/Hall branch of the dims world builder
  `0x140C37F80`, and called from Hall join jobs `0x141EB04D0` / `0x141EB41E0`). It
  writes **151,332 non-air cells** (bounds x 1..126, y 40..105, z 0..126) through the
  2801 cell writer `0x141003150` at two call sites:
  - **`0x141FFBE63`**: `e8e87200ff` (`call 0x141003150`) - main cell loop, 151,332
    calls in the live trace;
  - **`0x141FFC618`**: `e8336b00ff` (`call 0x141003150`) - Portal Stand / light
    cells, 17 calls.
- **The title-screen backdrop is not the culprit.** `hub_backdrop.cells` at
  `0x140C4B04F` sits in `0x140C4A870..0x140C4B24B` (2301 twin
  `0x140D8D3B0..0x140D8DD8B`, same `0x9DB` size, 6,984 cells: floor `0x1AC0`,
  carpet `0x1D00`, border `0x1A40`, pillars `0x1A8`, 31 portal pairs `0x380`,
  lights `0xCC0`). That generator runs only from the title constructor (`0x1400739D0`
  on 2801, `0x140065CD0` on 2301) and is not called on join. `0x140D6DED0` (named in
  the `hub_backdrop` README as the joined-realm Hall generator) is the kind-1 dims
  generator (`0x140D6DED0..0x140D792E9`, 2801 twin `0x140C2A120..0x140C3582A`), not
  the aisle generator: its writer calls pass states `0xDC0`/`0xD80`, not the Hall
  constants. The actual 2801 joined-Hall writer is `0x141FFBD00`.
- **Order relative to `block_snapshot_cells`.** The Plan builder runs when the
  client processes `joined` while the client's realm field `+0x40D0` is still `0`
  (the previous realm) - measured live at `0x141FFBD00` entry and at the first cell
  writes. The server's `block_snapshot_cells` (our Hub) is applied and **wins at every
  position the server sends a cell for**. In the 2801 before-fix final-world dump
  (layers y 63..69, 37,694 non-air cells) every cell was at a position present in
  the server snapshot, 34,479 matched the base snapshot and the remaining 3,215
  matched the 5,051 `dbo.world_edits` rows for `realm_key = 'hall'`. The Plan
  survives:
  - wherever the server sends no cell: **29,780 Plan cells** are not in
    `worlds/hub/hall_cells.txt` + `hub_arena_cells.txt` (9,047 at y 40..47, 18,129
    at y 48..63, 1,862 at y 80..95, 742 at y 96..105);
  - as objects: the Plan's **116 props** (42 Sign, 46 Cushion, 19 Crystal, 7 Trophy,
    2 ChristmasTree), **36 pictures**, **58 walls** and **10 arts** are not cells, so
    the server snapshot cannot overwrite them. Those are the stock Museum/Market signs
    and the trophy boards the user sees.
- **2301 reference.** 2301 has no `Plan` blob. Its joined Hall is code-built by
  `0x140DB1780..0x140DB3EEF` (kind 3 of `0x140D79EA0`, source module
  `src/dims/hub.rs`): **4,545 cell writes -> 4,519 unique positions**, bounds
  x 15..93, y 63..69, z 35..93, 11 block states (`0x1A40` Stone Bricks 2,518;
  `0x1AC0` Polished Stone 1,830; `0x1A8` Oak Planks 68; `0x340` Blue Torch 38;
  `0xCC0` Portal Stand 17; `0x3D90` Yellow Neon Light 14; `0x1C40` Yellow Wool 8;
  `0x1800` Wool 8; `0x1D40` Orange Wool 8; `0x180` Oak Planks 6; `0x900` Campfire 4),
  plus 8 sign records via `0x140DB1410` and 3 "Richest players" stand signs via
  `0x140DB0E90`. All 4,519 positions are covered by our server snapshot (and the
  live 2301 final world dump layers 63..69 matched the 2801 dump: 37,668 common
  positions, 37,647 same state). The 2301 client's arrival pose is
  `(67.5, 65, 64.5, yaw -pi/2)` from `0x142DC6AC0`; 2801 sets `(64.5, 65, 77.5)`
  (`0x4282000042810000` / `0x429b0000`), after which the Hub landing puts the
  player at `DefaultHubSpawn` `(70.7053, 65, 64.4698, yaw +pi/2)` (the 2801 run
  logged the `(64.5, 65, 77.5)` arrival first, then `(70.7053, 65, 64.4698)`).
  - Comparison numbers (2301 built-in vs 2801 built-in): 3,852 common positions,
    1,523 same state, 2,329 different state, 667 only 2301, 147,480 only 2801
    (see also [`hall-template.md`](hall-template.md) sections 1.3-1.4 and 2).

## 2. The fix (client-side, 2801 only)

In znw_pb-server `mods\hub_backdrop\native\`:

1. **`manifest-2801.json`** adds two `Entry::Call` hooks (both
   `"builds": ["2801"]`, `"default": true`):
   - `hub_backdrop.hall_plan` at **`0x141FFBE63`**, original `e8e87200ff`, resume
     `0x141FFBE68`, trampoline `PEBBLE_TRAMP_HUB_BACKDROP_HALL_PLAN`;
   - `hub_backdrop.hall_plan_lights` at **`0x141FFC618`**, original `e8336b00ff`,
     resume `0x141FFC61D`, trampoline
     `PEBBLE_TRAMP_HUB_BACKDROP_HALL_PLAN_LIGHTS`.
   The base `manifest.json` and `manifest-2301.json` are untouched: 2301 has no
   entry for either hook and keeps its behaviour byte-for-byte.
2. **`mod.rs`** adds the handlers `pebble_handler_hub_backdrop_hall_plan` and
   `pebble_handler_hub_backdrop_hall_plan_lights`. Both return **`ACTION_RETURN`**
   (0), which for an `Entry::Call` hook makes the trampoline `add rsp, 0xD8; ret`
   back to the resume address without executing the cell-writer call (see
   `mods/native/pebble_native/src/trampoline.rs`; the constant is `ACTION_RETURN = 0`
   in `mods/native/pebble_native/src/lib.rs`). The handlers increment the diagnostic
   counters `PEBBLE_HUB_BACKDROP_PLAN_SKIPS` and
   `PEBBLE_HUB_BACKDROP_PLAN_LIGHT_SKIPS`. Each has its own
   `pebble_trampoline!` glue (original slots
   `PEBBLE_ORIGINAL_HUB_BACKDROP_HALL_PLAN` /
   `PEBBLE_ORIGINAL_HUB_BACKDROP_HALL_PLAN_LIGHTS`, both never used because the
   handlers always return `ACTION_RETURN`).
   - Constants added: `HALL_PLAN_HOOK_ID`, `HALL_PLAN_LIGHTS_HOOK_ID`,
     `HALL_PLAN_BUILDER_VA_2801 = 0x141FFBD00`,
     `HALL_PLAN_BLOB_VA_2801 = 0x1436DB3CC`, `HALL_PLAN_VA_2801 = 0x141FFBE63`,
     `HALL_PLAN_ORIGINAL_2801`, `HALL_PLAN_RESUME_VA_2801 = 0x141FFBE68`,
     `HALL_PLAN_LIGHTS_VA_2801 = 0x141FFC618`, `HALL_PLAN_LIGHTS_ORIGINAL_2801`,
     `HALL_PLAN_LIGHTS_RESUME_VA_2801 = 0x141FFC61D`.
   - Why no realm-kind gate: at `0x141FFBD00` entry and at the cell writes the live
     client's `+0x40D0` is `0`, not `1`; the client switches to Hall only after the
     world is built. The hooks are therefore 2801-only and apply to every
     2801 Hall-template build (this also covers `/hall` on 2801). The title screen
     does not call `0x141FFBD00` at all (it calls `0x140C4A870`), so its behaviour is
     unchanged.
   - Test fix: `the_2801_offsets_serve_the_same_frame_handler` allocated
     `CAMERA_OFFSET_2801 + 12` (0x17160) but writes to `SPAWN_OFFSET_2801`
     (0x1BD6C), an out-of-bounds host write that crashed the test binary once with
     `0xC0000005`; it now allocates
     `SPAWN_OFFSET_2801.max(CAMERA_OFFSET_2801) + 12`.
3. **`native_check.py`** adds `hub_backdrop.hall_plan@2801` and
   `hub_backdrop.hall_plan_lights@2801`. Each runs two cases (a register `Context`
   and a null context), calls the exported Rust handler via ctypes, and compares
   `action`, `hook_va`, `manifest_original` (read from `manifest-2801.json`),
   `exe_original` (read from the 2801 exe at that VA) and `counter_delta`.

### What stays and what is suppressed (deliberate)

- **Suppressed:** all 151,332 stock 2801 Plan cell writes (main loop and
  Portal Stand/light cells). No stock 2801 Museum/Market/portal-stand cells are
  written into our Hall.
- **Kept:** the Plan's props, pictures, walls and arts are built by the rest of
  `0x141FFBD00` and are **deliberately left in place** per the user's decision:
  they are what the vendor's signs, leaderboard heads and trophies are made of, and
  the user wants those to stay.
- **Kept:** our own Hub from the server's `block_snapshot_cells`
  (`worlds/hub/hall_cells.txt` + `hub_arena_cells.txt` + arena ruins + DB edits),
  the server-driven `portal_opened` / `portal_lead` (our dynamic per-player Home
  portals and previews through `hub_preview`), `signs`, `player_heads`,
  `hung_pictures` and `realm_props`. The title screen (`hub_backdrop.cells` at
  `0x140C4B04F`) still replaces the stock menu aisle with our Hub.

## 3. Verification

All commands were run in pebble-re
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` with
`PEBBLE_EXTRA_MODS = C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`.

### 3.1 Rust unit tests

```
cargo test --release hub_backdrop
```
(cwd `mods\native\pebble_native`)

```
running 11 tests
test extra_native_mods::hub_backdrop::tests::a_bad_table_writes_nothing ... ok
test extra_native_mods::hub_backdrop::tests::a_frame_moves_the_spawn_then_refreshes ... ok
test extra_native_mods::hub_backdrop::tests::the_2801_constants_are_self_consistent ... ok
test extra_native_mods::hub_backdrop::tests::the_2801_hall_plan_constants_are_self_consistent ... ok
test extra_native_mods::hub_backdrop::tests::the_2801_hall_plan_handlers_skip_the_stock_writes ... ok
test extra_native_mods::hub_backdrop::tests::the_2801_hall_plan_hooks_are_2801_only ... ok
test extra_native_mods::hub_backdrop::tests::the_2801_manifest_carries_the_sites_and_slots ... ok
test extra_native_mods::hub_backdrop::tests::injection_blanks_then_writes_in_order ... ok
test extra_native_mods::hub_backdrop::tests::the_2801_offsets_serve_the_same_frame_handler ... ok
test extra_native_mods::hub_backdrop::tests::the_stock_spawn_is_moved_and_vision_refreshes_on_a_cadence ... ok
test extra_native_mods::hub_backdrop::tests::table_is_the_hub ... ok

test result: ok. 11 passed; 0 failed; 0 ignored; 0 measured; 469 filtered out; finished in 0.01s

running 0 tests
test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out; finished in 0.00s
```
Exit code 0.

### 3.2 Native differential check

```
python -m _re.native_check --hook hub_backdrop.hall_plan@2801 --hook hub_backdrop.hall_plan_lights@2801 --hook hub_backdrop.cells@2801 --hook hub_backdrop.frame@2801
```

```
hub_backdrop.hall_plan@2801: 2 case(s), compare ['action', 'hook_va', 'manifest_original', 'exe_original', 'counter_delta'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
hub_backdrop.hall_plan_lights@2801: 2 case(s), compare ['action', 'hook_va', 'manifest_original', 'exe_original', 'counter_delta'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
hub_backdrop.cells@2801: 2 case(s), compare ['hash', 'writes', 'cells'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
hub_backdrop.frame@2801: 6 case(s), compare ['flags', 'spawn', 'camera'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
result: PASS
```
All cases PASS; exit code 0. The new hooks matched the manifest VAs/originals and the raw 2801 exe bytes (`e8e87200ff` at `0x141FFBE63`, `e8336b00ff` at `0x141FFC618`).

### 3.3 Launcher dry run (2801, `--native-mods all`)

```
python -m mods.clientside.src.launcher --dry-run --build 2801 --game "C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe" --native-mods all
```

```
Verified 131 patches from 21 mod(s), skipped 1
caves 2801: 23 runtime-verified, 0 proposed
native: 56 hooks from 23 mods; byte patches: 131
```
`hub_backdrop` hook lines:
```
native hook hub_backdrop.cells at 0x140C4B04F -> PEBBLE_TRAMP_HUB_BACKDROP_CELLS (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.frame at 0x14041A820 -> PEBBLE_TRAMP_HUB_BACKDROP_FRAME (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.hall_plan at 0x141FFBE63 -> PEBBLE_TRAMP_HUB_BACKDROP_HALL_PLAN (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.hall_plan_lights at 0x141FFC618 -> PEBBLE_TRAMP_HUB_BACKDROP_HALL_PLAN_LIGHTS (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
```
Exit code 0; `Nothing written; no game process started.`

### 3.4 Live 2801 run (one game at a time under `%LOCALAPPDATA%\Temp\opencode\game-launch.lock`, lock removed afterwards)

The requested `--user v2801hall9` could not produce a valid run because that test
account's server save now has its last location in the Hall: on attempt 1 sign-in
failed three times (transient), and on attempt 2 the client auto-joined the Hall
*before* the `.hub` command:

```
16:52:00.866 S>C 110: {"type":"joined","realm":{"kind":"hall"},"seed":null,"revision":12789,"editable":false,"home_size":"streamed"}
16:52:17.011 C>S 51: {"type":"channel_chat","text":".hub","global":true}
16:52:17.012 S>C 61: {"type":"error","message":"\u0001\u00027Already in the Hub."}
```
so verify (which requires a `joined` after the command) reported
`RuntimeError: no joined frame for the Hall`. The successful run therefore used a
fresh account, same command and flags:

```
python -m mods.clientside.src.verify_ingame --build 2801 --game 'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe' --user v2801hall14 --duration 60 --server-log-dir 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\runtime\logs' --json --native-mods all --shots C:\Users\User\AppData\Local\Temp\opencode\hallfix-shots-2801-after
```

Result:
```
verify: joined {'kind': 'hall'} at 16:55:16.945; watching 60s
PASS (fast mode)
  client alive after 63s: True
  joined 16:55:16.945 S>C 110: {"type":"joined","realm":{"kind":"hall"},"seed":null,"revision":12789,"editable":false,"home_size":"streamed"}
  poses_moving from account after join: 540, max gap 0.6s, last 16:56:20.112
```
JSON evidence:
```
"pass": true,
"reason": "",
"user": "v2801hall14",
"poses": 540,
"max_gap": 0.585,
"new_dumps": [],
```
Launcher lines of that run (56 hooks injected, both new hooks installed):
```
launcher: Started Pebble.exe pid 8716 (memory: 131 patches from 21 mod(s))
launcher: native: injected pebble_native.dll at 0x7fff66540000 (56 hook(s), thunk page 0x7ff6deee0000)
launcher: native: hook hub_backdrop.hall_plan at 0x7ff6d8edbe63 -> thunk 0x7ff6deee0270 -> trampoline 0x7fff66542d90
launcher: native: hook hub_backdrop.hall_plan_lights at 0x7ff6d8edc618 -> thunk 0x7ff6deee0280 -> trampoline 0x7fff66542e60
```
Server log for `v2801hall14` (joined 16:55:16.945): server sent `joined`, `signs` revision 603, three `portal_opened` / `portal_lead` pairs (players `a4baae40...`, `133c890e...`, `ed1d7e1b...`, e.g. stand `[[69,65,65]]`), then `hung_pictures` revision 0 entries `[]` and `realm_props` entries `[]` in reply to the client's join requests.

### 3.5 Screenshot comparison

- **2301 reference** (`%LOCALAPPDATA%\Temp\opencode\hallfix-shots-2301-90\`, user `v2301hall7`,
  `--native-mods all --duration 80`): `160301-042s.png`, `160312-053s.png`,
  `160323-064s.png`, `160333-075s.png` show our Hub at the Hub spawn: the Hub's
  green/cyan floor, trees/mountains, the white round portal and the snowman/sign
  area; no 2801 Museum/Market sign or 2801 trophy board. (Shots 000s-021s are still
  the Home world: the 2301 client takes ~40 s after `joined` to switch to the Hall.)
- **2801 before the fix** (`%LOCALAPPDATA%\Temp\opencode\hallfix-shots-2801-all-before\`,
  user `v2801hall2`, `--native-mods all`): `145142-021s.png` shows the stock 2801
  Museum building with the `Museum straight on` sign and stock structures over our
  Hub.
- **2801 after the fix** (`%LOCALAPPDATA%\Temp\opencode\hallfix-shots-2801-after\`,
  user `v2801hall14`): `165520-000s.png` shows the `The Hallway` / `Between the
  worlds · Time stands still` arrival; `165530-010s.png`, `165541-021s.png`,
  `165552-032s.png`, `165603-043s.png` and `165613-053s.png` show our Hub floor and
  Hub trees/mountains, the purple portal frame on the right at the server's
  `portal_opened` stand `[[69,65,65]]` (sent at 16:55:16.946), and the white round
  portal on the left. No stock 2801 Museum/Market building or stock portal-stand
  block appears in these captures; the 17 stock Plan Portal Stand cells (state
  `0xD00`, x 45..83, z 82..97) are among the writes of the skipped main call site.
  The Plan's props, pictures, walls and arts are intentionally still present, so a
  stock sign/trophy prop may exist off-camera; the captures cover the spawn view
  only.

## 4. Unresolved / unverified

- **Counters in the live process** (`PEBBLE_HUB_BACKDROP_PLAN_SKIPS`,
  `_PLAN_LIGHT_SKIPS`) were verified through the DLL in `native_check`, and the live
  launcher log proves both hooks were installed; the counter values were not read
  from the live process (no second game launch was made because the task allowed one
  live run and another agent was waiting for the game lock).
- **Plan props/pictures/walls/arts remain by design.** Some stock signs/trophies or
  pictures may therefore still appear in our Hub; that is the requested trade-off
  (the user wants the vendor's signs, leaderboard heads and trophies kept), but the
  whole 128x128 world was not visually inspected - only the spawn view was captured.
- **`/hall` on 2801** also goes through `0x141FFBD00`, so its stock cells are
  suppressed too (only props remain, plus whatever real-Hall overlay is configured).
  This was not tested live; `hub.realHallCellsFile` is null in `profiles/dev.json`.
- **2301 after the change** was not re-run live; 2301 is protected statically: the
  new hook ids and VAs exist only in `manifest-2801.json`, the 2301 manifests are
  unchanged, and `native_check` passes the base 2301 entries.
- **`v2801hall9`** could not be used for the live run because its saved location is
  already the Hall (see 3.4); the successful run used `v2801hall14`.
- Nothing was committed.

## 5. Changed files

znw_pb-server (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server`):

- `mods/hub_backdrop/native/mod.rs`
- `mods/hub_backdrop/native/manifest-2801.json`
- `mods/hub_backdrop/native/native_check.py`
- `mods/hub_backdrop/native/README.md` (new)

pebble-re (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`):

- `docs/builds/2801/hub-layout-2801.md` (new)
- `docs/builds/2801/native-hooks-znw-flat.md`
- `docs/builds/2801/native-constants-znw-flat.md`

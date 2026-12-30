# The title screen's Hall: how the 2301 client builds its menu backdrop, and how it became OUR Hub

2026-12-30. User: "every game launch starts the weird hall dimension during loading, we just want to skip it" and,
with a screenshot of the menu: "THIS SCENE should automatically load OUR structure". Result: znw native mod
`hub_backdrop` (znw `459d042`, default on for 2301); the menu shows the Hub's spawn plateau, forest and cliffs,
lit, with the stock aisle gone (launcher proof, capture `hub-backdrop-proof-menu.png`).

## What the menu draws (2301)

- Title constructor `0x140065cd0..0x140067217` (`src/title.rs`), called at start from `0x140320ec0`
  (`call` at `0x1403293c2`, `rsi` = client) and on "Leave to Title Screen" from `0x1402fef10` (`0x1402ff8fb`).
  Timeline: 4.1 s after start, 155 ms, window at 4.3 s (`startup-timeline-run1.log`).
- The backdrop is not the Hall generator of joined realms (`0x140d6ded0`, `dims.rs:1633`; never called before
  sign-in) but the menu's own: `0x140d8d3b0..0x140d8dd8b` (`0x9db` - the old "Baked Hall template builder").
  It writes 6,984 cells through the client's cell writer `0x141923c50(world, &{x:i32,y:i32,z:i32}, state:u16 in r8w)`:
  floor `0x1ac0` x 11..230 / z 122..134 at y=64, border `0x1a40` (y 61..64), carpet `0x1d00` z 127..129,
  pillars `0x1a8` (y 65..66), portals `0x380` at y=67, 31 pairs at x = 16, 23, ... 226 on z = 125 and 131,
  lights `0xcc0` - then its only `call 0x141912e10` at `0x140d8db8f` (bytes `e8 7c 52 b8 00`) finishes the world.
  That world is `memcpy`'d into the client (`+0x3a80`, 0x1868 bytes); it is also the "startup Hall world" of
  Hub portal previews (`docs/builds/2001/portal-preview-research.md`: "built and meshed at startup").
- The menu view is the client's own spawn field `client+0x19ffc` (f32 x/y/z = `(17.5, 65, 128.5)`), the camera
  at `client+0x164bc` = `(14.5, 67, 128.5)` (spawn + (-3, +2, 0)), both static. Time of day is the f64 at
  `client+0x19c50` (the `/day` path: `0x1404025c8..0x1404025f1`, 24000 per day, `/day` = 1000); the menu holds
  18000 - irrelevant for brightness: the Hall runs at a fixed midnight anyway (`HubClock.HallTime`).
- Only one candidate runs per frame on the title screen: the per-frame update `0x140377330` (about 40/s,
  `rcx` = the live client; state `client+0x19fb8` = 2, realm `client+0xb510` = -1 there).
- The in-game Hub is lit by Night Vision (`hub_night_vision`: effect apply `0x140202250(client, 4)`), not by the
  clock; one application lasts 8 s on a pristine client.

## The mod (znw `mods/hub_backdrop`)

| hook | entry | site | effect |
|---|---|---|---|
| `hub_backdrop.cells` | `call` | `0x140d8db8f` | blanks the stock aisle (air over x 8..233, y 60..68, z 120..136 = 34,578 writes), then 315,724 Hub cells through `0x141923c50` into `rcx`; continues to the real finish (a `call` entry fills its continuation slot itself) |
| `hub_backdrop.frame` | `function` | `0x140377330` (`4157415641554154`, resume `0x140377338`) | stock menu spawn -> Hub spawn `(70.7053, 65, 64.4698)` and camera; Night Vision every 200 frames while the spawn field holds the Hub spawn |

Data: `hub_backdrop_cells.bin` = `worlds/hub/hall_cells.txt` + `hub_arena_cells.txt` (the server's Hub snapshot
sources), non-air, `HUBP` v1 runs, 117,626 bytes (`tools/export_hub_backdrop_cells.py --check` for staleness).
Our map is the complete 128x128 Hall at x,z 0..127, y 48..127 (361k air cells dropped; the blank covers the stock).

## Evidence

- Frida prototype (`%LOCALAPPDATA%\Temp\opencode\user-launch\frame_proto.py`, `frame.js`): same two hooks,
  315,780 cells in 771 ms (JS), NV refreshed 5x in 16 s, lit Hub 19 s on (`frame-proto-menu.png`).
- Launcher proof (`hub_backdrop_proof.py`): both hooks installed among 46; counters read from the injected DLL
  `INJECTS 1, CELLS 315724, FIXES 1, NV 5` in 14 s; capture `hub-backdrop-proof-menu.png`.
- `python -m _re.native_check --all`: 14,803 PASS / 0 FAIL (24 new). `cargo test --release`: 396 passed
  (incl. 5 unit tests of the mod; also fixed `entry_landing`'s manifest test, whose `\"` format strings kept the
  crate's tests from compiling).

## Facts worth keeping

- `HUBP` run deltas are measured from the FIRST key of the previous run (the reader keeps that key); a first
  version of the Rust reader added them to the run's end - the check caught it (same cell count, other cells).
- `xrefs_rip` on a source-map "function" address can return nothing: those keys are mid-function panic sites.
  Resolve the enclosing `.pdata` function first (`fnlabel.py` in the user-launch dir).
- The sampler misread a relocated image: classify rips by the live base (`Process.getModuleByName(...).base`),
  not the file's preferred base. Also `Interceptor.attach` on a mid-function address (the `0x140066cd0` panic
  site) crashed the client at +1 - hook real `.pdata` starts only.
- A `call` entry's continuation slot is written by the handler, not the launcher (`back_command.rs`).

## Open

- Hub portal previews (the other consumer of the startup Hall world) now render OUR backdrop from wherever
  their camera stands - the stock Hall spawn `(17.5, 65, 128.5)` lies just outside our map (z = 128). Not
  looked at in-game yet; if it shows the map's edge, the fix is a floor/platform there or moving that camera.
- Player edits are not in the table (authored Hub only). Regenerate when the Hub files change.

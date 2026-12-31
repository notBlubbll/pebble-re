# arena_keep_inventory: position read as three f32 (mirrors hub_arena_pvp)

## Files changed
All in `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\arena_keep_inventory\native\`:

- `mod.rs`
  - Module doc: replaced the "`f64 x` at `client+0x19EF4`, `f64 y` at `+8`, `f32 z` at `+0x14`" description with three `f32` at `+0`/`+4`/`+8` (previous frame at `+0xc..+0x14`, velocity at `+0x18`), and added the position-layout paragraph copied from `hub_arena_pvp` (including the `0x140351a7f` / `0x140351a88` / `0x140351a69` loads and the 2026-12-31 history note).
  - Constants:
    ```rust
    pub const POS_OFFSET: usize = 0x19EF4;
    /// The position: three `f32`, x, y and z in a row.
    pub const POS_X: usize = 0x0;
    pub const POS_Y: usize = 0x4;
    pub const POS_Z: usize = 0x8;
    ```
  - `feet`: now reads three `f32` (`u32` bits read, `f32::from_bits(...) as f64`) via `[word(POS_X), word(POS_Y), word(POS_Z)]`, identical to `hub_arena_pvp::feet`.
  - Test helper `client_in_hub`: lays out the image as the game does - three `f32` at `POS+0/+4/+8`, then the previous frame's position and velocity as `7.25 * (index + 1)` at `POS+0xc..+0x2c` (same pattern as `hub_arena_pvp`'s `client`).
  - New test `the_position_is_three_f32_and_the_old_reading_never_found_the_arena`: builds a Hall client with feet `[15.5, 65.0, 112.5]`, asserts the old `f64 x`/`f64 y`/`f32 z@+0x14` reading is NOT inside the box, asserts the three-f32 reading IS inside, asserts `(POS_X, POS_Y, POS_Z) == (0, 4, 8)`, and asserts the raw 12 bytes equal the little-endian `f32` bytes of 15.5, 65.0, 112.5.
  - Everything else kept: hook sites, `pvp-arena` key rule, both hooks, the box bounds.
- `native_check.py`
  - Docstring updated to describe the three-`f32` layout.
  - `_hub_client`: now packs `<f` x/y/z at `POS + index*4` and fills the six following floats (`+0xC..+0x28`) with `7.25 * (index + 1)`; no more `<d` at +0/+8 and `<f` at +0x14.
- `README.md`
  - The "the arena in the Hub" section now says three `f32` at `+0`/`+4`/`+8` instead of `f64 x`/`f64 y`/`f32 z@+0x14`.
  - Added the section "The bug of 2026-12-28..31": "2026-12-31: the position layout fixed (three f32, as hub_arena_pvp); first seen live ..." including the 00:19 death at (17, 65, 108), the gravestone, "Your things are where you fell.", and the Copper Sword + 64 items uploaded into the grave.

## Box bounds
`arena_keep_inventory` already had the same box as `hub_arena_pvp`:
`ARENA_MIN = [1.0, 65.0, 98.0]`, `ARENA_MAX = [31.0, 69.0, 127.0]`.
No bound change was needed; its README states the same min `[1, 65, 98]` / max `[31, 69, 127]`.

## Build and test
The requested command form
`powershell -ExecutionPolicy Bypass -File _re\cargo_sdkless.ps1 -ExtraMods ... -CargoArgs test,arena_keep_inventory`
passed `test,arena_keep_inventory` as one string (`error: no such command: 'test,arena_keep_inventory'`), and the script itself overwrites `CARGO_TARGET_DIR` with its own default unless `-TargetDir` is given (it does NOT honor an inherited `CARGO_TARGET_DIR`). I invoked the script directly with `-TargetDir C:\Users\User\AppData\Local\Temp\opencode\pebble-native-keepinv-build` and `-CargoArgs test,arena_keep_inventory`. Last lines:

```
test extra_native_mods::arena_keep_inventory::tests::a_null_client_is_the_stock_game ... ok
...
test extra_native_mods::arena_keep_inventory::tests::the_position_is_three_f32_and_the_old_reading_never_found_the_arena ... ok
...
test extra_native_mods::arena_keep_inventory::tests::without_a_frame_the_stock_action_is_kept ... ok

test result: ok. 19 passed; 0 failed; 0 ignored; 0 measured; 380 filtered out; finished in 0.01s

     Running tests\contract.rs (...)
running 0 tests

test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out; finished in 0.00s

target dir: C:\Users\User\AppData\Local\Temp\opencode\pebble-native-keepinv-build
EXIT=0
```

A release build into the same separate target dir also succeeded (`BUILD_EXIT=0`),
producing `C:\Users\User\AppData\Local\Temp\opencode\pebble-native-keepinv-build\release\pebble_native.dll` (557,568 bytes).

## Differential check (native_check)
Running `python -m _re.native_check --hook arena_keep_inventory.no_grave --hook arena_keep_inventory.no_drain`
with `PEBBLE_EXTRA_MODS` set tried to rebuild the release DLL in `mods\native\pebble_native\target\release`
and failed exactly as predicted because the running game locks it:

```
error: failed to remove file `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\mods\native\pebble_native\target\release\pebble_native.dll`
Caused by:
  Access is denied. (os error 5)
mods.clientside.src.native_mods.NativeModError: cargo build --release failed in C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\mods\native\pebble_native
```

`native_check.py` has no layout argument or env; it takes `--dll`. Results with `--dll`:

- Requested hooks (`no_grave`, `no_drain`) against the pre-existing on-disk DLL
  (`mods\native\pebble_native\target\release\pebble_native.dll`, built 2026-12-30 23:56):
  **PASS = 97, FAIL = 0, exit 0** (96 field checks + `result: PASS`; these two hooks only exercise the realm-key rule, so the old DLL still passes them).
- Same two hooks against the freshly built DLL in the separate target dir:
  **PASS = 97, FAIL = 0, exit 0**.
- Extra Hub-position hooks (`no_grave_hub`, `no_drain_hub`, `any`) against the old DLL:
  **PASS = 83, FAIL = 15, exit 1** (`result: FAIL (15 field mismatch(es))`) - the old f64/f32 layout never found the arena.
- Extra Hub-position hooks against the freshly built DLL:
  **PASS = 99, FAIL = 0, exit 0** - the new three-f32 layout passes.

The release DLL on disk at `mods\native\pebble_native\target\release\pebble_native.dll` was NOT replaced (locked by the running game); the launcher will still load the old code until the game is closed and a release build is made into that target dir.

## Commit (znw_pb-server)
- `git add mods/arena_keep_inventory` only (the three files above), committed, not pushed.
- Commit: `f8cc32d` - "arena_keep_inventory: read the position as three f32 (as hub_arena_pvp)"
- Diff summary: 3 files changed, 105 insertions(+), 24 deletions(-)
  - `mods/arena_keep_inventory/native/README.md` | 22 ++++++-
  - `mods/arena_keep_inventory/native/mod.rs` | 82 +++++++++++++++++++++-
  - `mods/arena_keep_inventory/native/native_check.py` | 25 ++++++--

# hub_speed: no speed boost inside OUR Hub's PvP arena

**Commit:** `828b8ed208909ac5f931c44519ae6d29c602ec7e` in `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server` (`hub_speed: no speed boost inside the Hub arena (2301)`), not pushed.

## Files changed
- `mods/hub_speed/native/mod.rs` — stat handler scales `xmm0` by `1.0` when realm kind is Hall (`1`) and the player's feet are inside the arena box; `FACTOR` / `LAST_REALM` still updated exactly as before. Added `POS_X/Y/Z`, `POS_OFFSET_2301 = 0x19EF4`, `ARENA_MIN = [1,65,98]`, `ARENA_MAX = [31,69,127]`; `AtomicU64` slots `PEBBLE_HUB_SPEED_POS`, `PEBBLE_HUB_SPEED_ARENA_MIN_X/Y/Z`, `PEBBLE_HUB_SPEED_ARENA_MAX_X/Y/Z`; `Arena`, `arena_of`, `arena`, `in_arena(feet, min, max)`, `feet` (three f32 via read_unaligned/cast/f32::from_bits->f64), `in_arena_at`, `stat_store_factor`; new test seam `pebble_test_hub_speed_stat_arena`; 6 new unit tests.
- `mods/hub_speed/native/manifest.json` — `hub_speed.stat` slots added (2103 entry).
- `mods/hub_speed/native/manifest-2301.json` — `hub_speed.stat` slots added (2301 entry; all values per task: POS `"0x19EF4"`, bounds as numbers `1/65/98`, `31/69/127`).
- `mods/hub_speed/native/native_check.py` — new case `Hall, feet inside the box -> xmm0 unchanged, FACTOR kept`; expected = assembly stub result with the native-only arena override; native runner uses the new arena seam when the DLL exports it (falls back to the 4-arg seam on an old DLL, producing a clean FAIL).
- `mods/hub_speed/native/README.md` — new dated section `2026-12-31: no boost in the arena` (rule, slots table, fail-closed, checks, unverified).

## Fail-closed behaviour
Zero `PEBBLE_HUB_SPEED_POS`, zero bound, min not below its max, null context or null client -> `arena()`/`arena_of()` return `None` or the handler returns before scaling, so today's behaviour (boost applies) is kept.

## Build and tests
- Rust: `& .\_re\cargo_sdkless.ps1 -TargetDir "$env:LOCALAPPDATA\Temp\opencode\pebble-native-speed-build" -ExtraMods 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods' -CargoArgs test,hub_speed`
  - `test result: ok. 13 passed; 0 failed; 0 ignored; 0 measured; 392 filtered out`
  - (The script ignores a pre-set `CARGO_TARGET_DIR` unless `-TargetDir` is passed, so `-TargetDir` was used to build into the requested separate target dir.)
- Python mod tests: pytest is not installed (`No module named pytest`); ran `test_hub_speed.py` directly:
  - `Ran 13 tests in 0.225s` / `OK`
- `native_check` with the newly built debug DLL (`--dll ...\pebble-native-speed-build\debug\build\pebble_native\0ac17c2ef623de84\out\pebble_native.dll`, `--hook hub_speed.stat --hook hub_speed.chat`, `PEBBLE_EXTRA_MODS` set):
  - `hub_speed.stat: 15 case(s)` all PASS including the new case (`stored 1065353216 == 1065353216`, `factor 1073741824 == 1073741824`), `hub_speed.chat: 24 case(s)` all PASS, `result: PASS`, exit 0.
- `native_check` with the existing release DLL on disk (`mods\native\pebble_native\target\release\pebble_native.dll`, pre-change; passing `--dll`):
  - all 14 old stat cases PASS; new case FAILs on `stored` (`expected 1065353216`, `native 1073741824`) and `factor` PASSes (`1073741824`); `hub_speed.chat` 24 cases PASS; `result: FAIL (1 field mismatch(es))`. This is the anticipated pre-change DLL failure.
- The exact command without `--dll` (`& $py -m _re.native_check --hook hub_speed.stat --hook hub_speed.chat`) failed before running any case: `native_mods.build_dll()` runs `cargo build --release` and cannot replace the locked release DLL (`failed to remove file ...\mods\native\pebble_native\target\release\pebble_native.dll`, Access is denied (os error 5)). Reported plainly rather than worked around.
- Manifest load check through `native_mods.load_manifest(build=...)`: both 2103 and 2301 `hub_speed.stat` entries expose all eight slots with the expected values.

## Unverified
- How often the game re-stores the speed stat (the hook site runs on the game's own schedule - at least each realm change, most likely every tick); the boost may linger for a moment after stepping into the arena until the next store.
- No live in-game test in the arena was run.

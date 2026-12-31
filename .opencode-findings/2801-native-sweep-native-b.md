# 2801 native sweep - instant_pickup, intro_skip, v_trigger (native-b)

## Changed files

- `_re/native_checks/instant_pickup.py` - added `instant_pickup.mine_ground_item@2801` (18 cases, tag `0xB3`, `0xB4` harvest / `0xB5` throw / `0xAC` drop / `0x94` pass-through) and `instant_pickup.addresses@2801` (2801 manifest, exe bytes, DLL exports).
- `_re/native_checks/intro_skip.py` - added `intro_skip.escape@2801` (69 frame cases) and `intro_skip.addresses@2801` (2801 manifest, exe bytes, DLL exports).
- `docs/builds/2801/native-hooks-native-b.md` (new)
- `docs/builds/2801/native-constants-native-b.md` (new)
- Build artifact only (not committed): `mods/native/pebble_native/target/release/pebble_native.dll`. No Rust source or manifest changed.

## DLL build

- `cargo build --release` with `PEBBLE_EXTRA_MODS=C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`: exit 0, `Finished \`release\` profile [optimized] target(s) in 5.25s`.
- `pebble_native.dll`: 586,240 bytes, SHA-256 `7BFA314616C821A284D560A20E53FF1540EB3A26D66C3F6AFA3F7DDBEB92134E`.
- LastWriteTime: 12/31/2026 6:23:53 AM right after the build; 12/31/2026 6:24:36 AM after `native_mods.build_dll()` refreshed it during the native check (same bytes/hash).

## Test / sweep totals

- `cargo test --release`: first parallel run crashed mid-suite with `error: test failed, to rerun pass \`--lib\`` / `Caused by: process didn't exit successfully: ...\pebble_native-23a1f88d0cb19fe4.exe (exit code: 0xc0000005, STATUS_ACCESS_VIOLATION)`. Not reproduced: next single-threaded run and three consecutive default runs all: `test result: ok. 468 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.14s` (lib), `test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s` (contract), `test result: ok. 0 passed; 0 failed; 1 ignored; 0 measured; 0 filtered out; finished in 0.00s` (doc-tests, `src\trampoline.rs` line 49 ignored).
- `cargo test --release --test contract`: `test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s`.
- `python -m _re.native_check` (full sweep): 184 registered hook entries, 20,997 field comparisons PASS, `result: FAIL (6 field mismatch(es))`. All 6 mismatches are in another mod's 2801 entries: `flat_world.superflat_centre@2801`, `flat_world.superflat_header@2801`, `flat_world.superflat_size@2801`, fields `size_others` and `header_others` each (values truncated by the harness as `(34, 68, 85,`). Every entry of our three mods PASSes: `instant_pickup.mine_ground_item@2301` (16 cases), `instant_pickup.addresses@2301` (1), `instant_pickup.mine_ground_item@2801` (18), `instant_pickup.addresses@2801` (1), `intro_skip.escape` (69), `intro_skip.addresses` (1), `intro_skip.escape@2801` (69), `intro_skip.addresses@2801` (1), `v_trigger.vanish` (60). Focused run of those 9 entries: `result: PASS` (1,439 field comparisons).
- `python -m unittest _re.test_native_mods.Build2801OverrideTests`: `Ran 5 tests in 0.208s` - `OK`.
- `python -m unittest _re.test_native_mods`: `Ran 76 tests in 2.055s` - `FAILED (failures=11, skipped=1)`; all 11 failures are `ProfileSaveSitesTests.test_every_profile_save_hook_matches_the_executable` for `profile_save.*` (`capture`, `send`, `probe.checkpoint_worker`, `probe.connection_worker`, `probe.checkpoint`, `probe.journal`, `probe.save_worker`, `probe.journal_live`, `probe.guard`, `probe.journal_file_a`, `probe.journal_file_b`); skip: `skipped v-trigger: no table for build 2103`.
- Launcher dry run 2801 (`--dry-run --game <2801 exe> --native-mods all`): exit 0, `native: 49 hooks from 22 mods; byte patches: 131`; lists `instant_pickup.mine_ground_item at 0x1402075D2 -> PEBBLE_TRAMP_INSTANT_PICKUP_2801` and `intro_skip.escape at 0x14041CCD7 -> PEBBLE_TRAMP_INTRO_SKIP_2801`; `v_trigger.vanish` is absent (1602 only).

## Unresolved / notes

- Full-sweep native_check failures are in `flat_world` 2801 check entries (not owned by / not edited in this sweep); reported only.
- `cargo test` intermittent parallel STATUS_ACCESS_VIOLATION on the first run was not reproduced in 4 subsequent runs (1 single-threaded + 3 default).
- `v_trigger` has no 2801 manifest: its 1602 site `0x14006cf7c` has no evidenced 2801 twin (2801 bytes `100506e0df02f30f118424dc00000048`).
- `docs/builds/2801/native-constants-native-b.md` documents the 2801 constants with exe/decompile evidence.

# hub_arena_pvp.scan — the fourth hook

## Verified bytes (2301 exe)

File: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`
SHA-256: `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`
Image base: `0x140000000` (pefile `get_offset_from_rva(va - 0x140000000)`):

| VA | bytes |
|---|---|
| `0x14038269B` (hook, 6 bytes) | `0f84fbfeffff` — `je rel32` (rel = -0x105, taken = `0x14038259C`, fall-through = `0x1403826A1`) |
| `0x140382698` | `4084f6` — `test sil,sil` |
| `0x14038268B` | `80ba20b7000000` — `cmp byte [rdx+0xb720],0` |
| `0x140382692` | `0f8596feffff` — `jne rel32`; rel = -0x16a, taken = `0x14038252E` |
| `0x14038266C` | `488b5424` — start of `mov rdx,[rsp+0x50]` |
| `0x1403826A1` | `488b8424` — fall-through (target path) |
| `0x14038259C` | `488b8424` — taken (Hall name check / no target) |

Note on the task text: it listed `0f 85 95 fe ff ff` at `0x140382692`; the exe has
`0f 85 96 fe ff ff`. The target is `0x14038252E` either way? No — with 0x96 the rel is
-0x16a and `0x140382698 - 0x16a = 0x14038252E`, matching the documented `jne 0x14038252e`;
0x95 would have targeted `0x14038252D`. The exe's bytes are `0f 85 96 fe ff ff`.
The hook site's own bytes `0f84fbfeffff` match the task exactly.

## Changes (znw_pb-server, commit 7cba3cd)

- `mods/hub_arena_pvp/native/mod.rs`:
  - module doc: "The four sites", new "**The scan gate** - the shot update
    `0x14037d1a0`" section with the disassembly (including the verified `0f 85 96`),
    the live numbers (Home 60/s, Hub 0), and the `rdx` client note; "The hooks"
    updated for the scan hook.
  - constants `SCAN_ID`, `SCAN_VA = 0x14038269B`, `SCAN_ORIGINAL = [0F 84 FB FE FF FF]`,
    `SCAN_RESUME = 0x1403826A1`, `SCAN_SKIP = 0x1403826A1`, `SCAN_TAKEN = 0x14038259C`.
  - exports `PEBBLE_SLED_HUB_ARENA_PVP_SCAN`, `PEBBLE_SKIP_HUB_ARENA_PVP_SCAN`,
    `PEBBLE_TRAMP_HUB_ARENA_PVP_SCAN`; extern `pebble_tramp_hub_arena_pvp_scan`;
    `crate::pebble_jmp_trampoline!(...)`; `scan_client(ctx)` reads `(*ctx).rdx`;
    `pebble_handler_hub_arena_pvp_scan(ctx, _rsi)`.
  - `pebble_test_hub_arena_pvp_action`: hook 3 reads `rdx`; doc says "3: the scan gate, rdx".
  - `registry()` appends the fourth `Hook` (id `hub_arena_pvp.scan`).
  - tests: new `the_scan_takes_the_client_from_rdx` (Hall inside box -> ACTION_SKIP,
    plaza -> ACTION_CONTINUE, Dimension -> ACTION_CONTINUE, null `rdx`/ctx ->
    ACTION_CONTINUE, `rsi`/`r15` ignored, and the seam hook 3 inside vs plaza);
    `without_the_slots_every_site_answers_the_stock_game` covers scan;
    `the_registry_lends_god_mode_the_arena_rule` covers scan;
    `registry_displaces_exactly_the_four_branches` checks len 4, order, `SCAN_ORIGINAL`,
    `SCAN_TAKEN`, `SCAN_RESUME`; `the_seams_agree_with_the_rule` loops hooks 0..4.
- `mods/hub_arena_pvp/native/manifest.json`, `manifest-2301.json`: appended the
  `hub_arena_pvp.scan` entry (`hook_va` `0x14038269B`, `original` `0f84fbfeffff`,
  `resume_va`/`skip_va` `0x1403826A1`, exports `..._SCAN`, slots, `exclude_patches: []`,
  `builds: ["2301"]`, description of the scan gate). Both JSON parse cleanly and are
  identical.
- `mods/hub_arena_pvp/native/native_check.py`: doc notes rdx (`+0x20`), `CTX_RDX = 0x20`,
  `_context(..., rdx=0)` sets it, `native_no_slots` too, hook list gains
  `hub_arena_pvp.scan`.
- `mods/hub_arena_pvp/native/README.md`: file table (four hooks), "The four sites" with
  the scan-gate subsection and disassembly, four-hook table row
  `| hub_arena_pvp.scan | 0x14038269B | 0f 84 fb fe ff ff (je) | 0x1403826A1 | 0x14038259C |`,
  jcc paragraph, checks command list, "live proof" bullet dated 2026-12-30 23:5x
  (proof with hook pending).
- `mods/hub_arena_pvp/README.md`: hook list updated to four, scan-gate bullet added.

Diff stat: 6 files changed, 310 insertions(+), 50 deletions(-).

## Tests

Command:
`cd C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble; & _re\cargo_sdkless.ps1 -ExtraMods 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods' -CargoArgs test,hub_arena_pvp`

Last lines:
```
running 14 tests
test extra_native_mods::hub_arena_pvp::tests::a_position_that_is_not_a_number_is_nowhere ... ok
test extra_native_mods::hub_arena_pvp::tests::only_the_hall_kind_has_the_arena ... ok
test extra_native_mods::hub_arena_pvp::tests::the_box_is_half_open_and_holds_the_arena ... ok
test extra_native_mods::hub_arena_pvp::tests::registry_displaces_exactly_the_four_branches ... ok
test extra_native_mods::hub_arena_pvp::tests::the_position_is_three_f32_and_the_old_reading_never_found_the_arena ... ok
test extra_native_mods::hub_arena_pvp::tests::the_client_is_read_where_the_slots_say ... ok
test extra_native_mods::hub_arena_pvp::tests::the_receiver_takes_the_client_from_r9 ... ok
test extra_native_mods::hub_arena_pvp::tests::the_registry_lends_god_mode_the_arena_rule ... ok
test extra_native_mods::hub_arena_pvp::tests::the_seams_agree_with_the_rule ... ok
test extra_native_mods::hub_arena_pvp::tests::the_scan_takes_the_client_from_rdx ... ok
test extra_native_mods::hub_arena_pvp::tests::the_sender_takes_the_client_from_rsi_minus_the_realm_offset ... ok
test extra_native_mods::hub_arena_pvp::tests::the_slots_describe_the_arena_and_fail_closed ... ok
test extra_native_mods::hub_arena_pvp::tests::the_target_takes_the_client_from_r15 ... ok
test extra_native_mods::hub_arena_pvp::tests::without_the_slots_every_site_answers_the_stock_game ... ok

test result: ok. 14 passed; 0 failed; 0 ignored; 0 measured; 384 filtered out; finished in 0.00s
```
(Then `contract`: `0 passed; 0 failed; 2 filtered out`.)

## Launcher DLL build — BLOCKED by the running game

`& _re\cargo_sdkless.ps1 -LauncherTarget -ExtraMods '...\znw_pb-server\mods' -CargoArgs build,--release` failed with:
```
error: failed to remove file
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\mods\native\pebble_native\target\release\pebble_native.dll`
Caused by:
    Access is denied. (os error 5)
```
The user's running `Pebble` process (PID 30160, started 12/30/2026 10:56) holds that DLL. The
launcher-target DLL was NOT updated: its LastWriteTime is still `12/30/2026 22:17:05`
and it has no SCAN exports (old build).

To verify the code compiles in release and its exports, the same source was built into a
private target dir:
`& _re\cargo_sdkless.ps1 -TargetDir 'C:\Users\User\AppData\Local\Temp\opencode\pebble-native-scan-build' -ExtraMods '...\znw_pb-server\mods' -CargoArgs build,--release`
-> `Finished \`release\` profile [optimized] target(s) in 6.82s`,
`C:\Users\User\AppData\Local\Temp\opencode\pebble-native-scan-build\release\pebble_native.dll`
(558080 bytes, 12/30/2026 23:56).

Exports matching `SCAN` (case-sensitive filter asked in the task) in that DLL:
`['PEBBLE_SKIP_HUB_ARENA_PVP_SCAN', 'PEBBLE_SLED_HUB_ARENA_PVP_SCAN', 'PEBBLE_TRAMP_HUB_ARENA_PVP_SCAN']`
— the handler `pebble_handler_hub_arena_pvp_scan` is lowercase and only appears in a
case-insensitive filter: `['PEBBLE_SKIP_HUB_ARENA_PVP_SCAN', 'PEBBLE_SLED_HUB_ARENA_PVP_SCAN', 'PEBBLE_TRAMP_HUB_ARENA_PVP_SCAN', 'pebble_handler_hub_arena_pvp_scan']`.
The `pebble_tramp_hub_arena_pvp_scan` function is not an exported symbol for ANY hook
(sender/receiver/target also export only SLED, SKIP, TRAMP, handler) — the macro keeps it
internal and `PEBBLE_TRAMP_*` holds its address.

## native_check

Run from `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` with
`PEBBLE_EXTRA_MODS=C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`, against the
freshly built private-target DLL (`--dll`, since the launcher-target DLL is locked/old):
```
hub_arena_pvp.sender: 18 case(s), compare ['action'] [PEBBLE_EXTRA_MODS: mods/hub_arena_pvp/native/native_check.py]
hub_arena_pvp.receiver: 18 case(s), compare ['action'] [PEBBLE_EXTRA_MODS: mods/hub_arena_pvp/native/native_check.py]
hub_arena_pvp.target: 18 case(s), compare ['action'] [PEBBLE_EXTRA_MODS: mods/hub_arena_pvp/native/native_check.py]
hub_arena_pvp.scan: 18 case(s), compare ['action'] [PEBBLE_EXTRA_MODS: mods/hub_arena_pvp/native/native_check.py]
result: PASS
```
73 lines ending in `PASS` (72 cases + the `result: PASS` line), 0 FAIL; all four hooks PASS.
(Verified separately: `PASS count: 73`, `FAIL count: 0`; the 72 case rows are
`PASS`, the extra line is `result: PASS`.)

## Step 4 cleanup

`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\mods\native\pebble_native\target\release\deps`
does not exist, so there were no `pebble_native-*.exe/.pdb` test binaries to delete.
Free space on C: before 20.92 GB, nothing deleted (unchanged).

## Commit

`git log --oneline -1`: `7cba3cd hub_arena_pvp.scan: let the target search run in the arena (2301)`
`git status --short`: clean (no output). Not pushed.

## Deviations / unverified

- Launcher-target DLL update is blocked by the user's running game (Access denied, os error 5);
  no game was launched or stopped. The source builds clean in release into a temp target dir and
  the exports are verified there. Re-run `_re\cargo_sdkless.ps1 -LauncherTarget -CargoArgs build,--release`
  after the game closes.
- native_check was run against the temp-built DLL, not the launcher-target path, for the same reason.
- Prompt's `0f 85 95` at `0x140382692` is `0f 85 96` in the exe (target still `0x14038252e`).
- Live in-game proof of the scan hook is pending (not claimed).

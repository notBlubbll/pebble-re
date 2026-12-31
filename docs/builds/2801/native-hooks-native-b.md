# 2801 native hook table - instant_pickup, intro_skip, v_trigger

Port of the native hooks of `instant_pickup` and `intro_skip` from build 2301
(`2026122301`) to build 2801 (`2026122801`), plus the `v_trigger` status.
Target build 2801:
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`.

Every `original` below was read from the 2801 exe with pefile at the 2801 VA.
The hooks keep their 2301 ids and are selected for 2801 through
`manifest/instant_pickup-2801.json` and `manifest/intro_skip-2801.json`
(`"builds": ["2801"]`), which replace the 2301 manifests for that build. The
2301 manifests, the 2301 Rust constants and `v_trigger.json` stay untouched.

## Hook table

`2301 VA` is the 2301 pin; `drift` is `docs/builds/2801/drift.md`; `2801 bytes`
is the displaced stream at the 2801 VA.

| mod | hook | 2301 VA | drift | 2801 VA | 2801 bytes | function | evidence |
|---|---|---:|---|---:|---|---|---|
| instant_pickup | `instant_pickup.mine_ground_item` | 0x1401b0808 | `not_found` | **0x1402075d2** | `488d8e10100000` (`lea rcx,[rsi+0x1010]`, 7 bytes) | 0x140205450..0x140207c66 (`src/multiplayer/ground_items.rs`; 2301 `sub_1401aea00` 0x1401aea00..0x1401b0d59) | 2301 original `488d8ed0530000` (`lea rcx,[rsi+0x53d0]`), resume 0x1401b080f (`4889da` = `mov rdx,rbx`), queue call 0x1401b0812 -> 0x14079e380, skip 0x1401b0817 (`84c0` = `test al,al`; `0f8435020000` = `je 0x1401b0a54`). 2801: hook `488d8e10100000` = `lea rcx,[rsi+0x1010]`; resume **0x1402075d9** `4889fa` = `mov rdx,rdi`; queue call **0x1402075dc** `e86fd43001` -> **0x141514a50**; skip **0x1402075e1** `84c0` = `test al,al` then `0f8469030000` = `je 0x140207952`. Registers: `rsi` = client, `r14` = ground-item index; message pointer is `rdi` on 2801 (2301 `rbx`), selected by manifest slot `PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER = 0x1` (`MESSAGE_REGISTER_RDI`). Decompile `_re/decompiled/zword/2801/ground_items_2801.c`: tag `0xb3` built at line 1046, `sub_141514a50(rcx + 0x1010, ...)` at line 1076, entry fields `0x750`/`0xb8a`/`0xb7c` at lines 450/592/731/1116. Manifest `manifest/instant_pickup-2801.json`; exports `PEBBLE_ORIGINAL_INSTANT_PICKUP_2801`, `PEBBLE_SKIP_INSTANT_PICKUP_2801`, `PEBBLE_TRAMP_INSTANT_PICKUP_2801`. |
| intro_skip | `intro_skip.escape` | 0x14037a7c4 | `ambiguous` (candidates 0x142d021f4, 0x142cf8a86, 0x142ce7eeb) | **0x14041ccd7** | `498b47104885c0` (`mov rax,[r15+0x10]; test rax,rax`, 7 bytes) | 0x14041a820..0x14041fec8 (player update; 2301 0x140377330..0x14037c6a2) | 2301 original `488b842480000000` (`mov rax,[rsp+0x80]`), resume 0x14037a7cc, skip 0x14037b29c. 2801: hook `498b47104885c0` = `mov rax,[r15+0x10]; test rax,rax`; resume **0x14041ccde** `0f8460160000` = `je 0x14041e344`; Pause loop at 0x14041ccea `803c1172` (`cmp byte [rcx+rdx],0x72`), 0x14041ccee `0f84d0150000` (`je 0x14041e2c4`), 0x14041ccf4 `48ffc24839d0` (`inc rdx; cmp rax,rdx`), 0x14041ccfa `75ee` (`jne 0x14041ccea`), 0x14041ccfc `e943160000` (`jmp 0x14041e344`); skip **0x14041e344** gate `488b8c24801f0000` (`mov rcx,[rsp+0x1f80]`), `4883f9ff` (`cmp rcx,-1`), `0f95c0` (`setne al`), `848424d23b0000` (`test byte [rsp+0x3bd2],al`), `7441` (`je 0x14041e39d`); Pause store 0x14041e33c `c68424d23b000001` (`mov byte [rsp+0x3bd2],1`); skipped path `488d9424701f0000` (`lea rdx,[rsp+0x1f70]`), `41b8681c0000` (`mov r8d,0x1c68`), call 0x1401bf0d0. Frame slots: intro 0x1f70, stand 0x1f80, skipped 0x3bd2 (`intro+0x1c62`), intro size 0x1c68, elapsed 0x78, game state 0x1bd1c; game pointer in `ctx.rsi` (`FRAME_GAME = 0`). Decompile `_re/decompiled/zword/2801/newworld_intro_2801.c` lines 114/121 (game state), 306 (`+0x1f70`), 1109-1111 (gate), 3085-3107 (Pause loop). Manifest `manifest/intro_skip-2801.json`; exports `PEBBLE_ORIGINAL_INTRO_SKIP_2801`, `PEBBLE_SKIP_INTRO_SKIP_2801`, `PEBBLE_TRAMP_INTRO_SKIP_2801`. |
| v-trigger | `v_trigger.vanish` | 0x14006cf7c (1602 pin) | `not_found` | none | none | n/a | **No 2801 manifest and no 2801 constants:** the base manifest `manifest/v_trigger.json` is `"builds": ["1602"]` (hook `0x14006CF7C`, original `4183bc2428830000ff0f84ad120000`), and the 1602 site has no evidenced 2801 twin. The bytes at 0x14006cf7c are `100506e0df02f30f118424dc00000048` on 2801 (2301: `000000488b4c2468e8e7bca7014889f1`), not the displaced `cmp dword [r12+0x8328],-1; je`. `src/mods/v_trigger.rs` has no `_2801` constants or handler. The build-agnostic seam check `v_trigger.vanish` still passes 60 cases against the DLL. |

## Hook metadata written in the 2801 manifests

| field | `instant_pickup.mine_ground_item` | `intro_skip.escape` |
|---|---|---|
| file | `manifest/instant_pickup-2801.json` | `manifest/intro_skip-2801.json` |
| mod | `instant_pickup` | `intro_skip` |
| hook_va | `0x1402075D2` | `0x14041CCD7` |
| original | `488d8e10100000` | `498b47104885c0` |
| entry | `jmp` | `jmp` |
| resume_va | `0x1402075D9` | `0x14041CCDE` |
| skip_va | `0x1402075E1` | `0x14041E344` |
| original_export | `PEBBLE_ORIGINAL_INSTANT_PICKUP_2801` | `PEBBLE_ORIGINAL_INTRO_SKIP_2801` |
| skip_export | `PEBBLE_SKIP_INSTANT_PICKUP_2801` | `PEBBLE_SKIP_INTRO_SKIP_2801` |
| trampoline_export | `PEBBLE_TRAMP_INSTANT_PICKUP_2801` | `PEBBLE_TRAMP_INTRO_SKIP_2801` |
| slots | `{"PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER": "0x1"}` | - |
| exclude_patches | `[]` | `[]` |
| builds | `["2801"]` | `["2801"]` |

## Verification / sweep totals (2026-12-31)

- `cargo build --release` (with `PEBBLE_EXTRA_MODS=C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`):
  exit 0, `Finished \`release\` profile [optimized] target(s) in 5.25s`.
  `mods\native\pebble_native\target\release\pebble_native.dll`: 586,240 bytes,
  SHA-256 `7BFA314616C821A284D560A20E53FF1540EB3A26D66C3F6AFA3F7DDBEB92134E`.
  The DLL timestamp was 12/31/2026 6:23:53 AM right after that build and
  12/31/2026 6:24:36 AM after `native_mods.build_dll()` refreshed it during the
  native check (same bytes/hash).
- `cargo test --release` (whole crate):
  - **first run crashed mid-suite** (parallel harness):
    `error: test failed, to rerun pass \`--lib\`` /
    `Caused by: process didn't exit successfully: ...\pebble_native-23a1f88d0cb19fe4.exe (exit code: 0xc0000005, STATUS_ACCESS_VIOLATION)`.
    Not reproducible: the next run single-threaded
    (`cargo test --release -- --test-threads=1`) and **three consecutive default
    runs** all passed:
    `test result: ok. 468 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.14s`
    (lib), `test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s`
    (contract), `test result: ok. 0 passed; 0 failed; 1 ignored; 0 measured; 0 filtered out; finished in 0.00s`
    (doc-tests, `src\trampoline.rs` line 49 ignored).
- `cargo test --release --test contract`: `test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s`.
- `python -m _re.native_check` (full sweep, 184 registered hook entries,
  20,997 field comparisons PASS, 6 FAIL):
  `result: FAIL (6 field mismatch(es))`.
  All 6 mismatches are in another mod's 2801 check entries, not these three:
  `flat_world.superflat_centre@2801`, `flat_world.superflat_header@2801` and
  `flat_world.superflat_size@2801`, fields `size_others` and `header_others`
  each (expected vs native shown truncated by the harness as `(34, 68, 85,`).
  Every entry of these mods PASSes: `instant_pickup.mine_ground_item@2301`
  (16 cases), `instant_pickup.addresses@2301` (1),
  `instant_pickup.mine_ground_item@2801` (18),
  `instant_pickup.addresses@2801` (1), `intro_skip.escape` (69),
  `intro_skip.addresses` (1), `intro_skip.escape@2801` (69),
  `intro_skip.addresses@2801` (1), `v_trigger.vanish` (60).
  Focused run of those 9 entries: `result: PASS` (1,439 field comparisons).
- `python -m unittest _re.test_native_mods.Build2801OverrideTests`: `Ran 5 tests in 0.208s` - `OK`.
- `python -m unittest _re.test_native_mods`: `Ran 76 tests in 2.055s` -
  `FAILED (failures=11, skipped=1)`. All 11 are
  `ProfileSaveSitesTests.test_every_profile_save_hook_matches_the_executable`
  for `profile_save.*` (`capture`, `send`, `probe.checkpoint_worker`,
  `probe.connection_worker`, `probe.checkpoint`, `probe.journal`,
  `probe.save_worker`, `probe.journal_live`, `probe.guard`,
  `probe.journal_file_a`, `probe.journal_file_b`); the skip is
  `skipped v-trigger: no table for build 2103`.
- Launcher dry run against 2801
  (`python -m mods.clientside.src.launcher --dry-run --game <2801 exe> --native-mods all`,
  with `PEBBLE_EXTRA_MODS` set): exit 0, `native: 49 hooks from 22 mods; byte patches: 131`;
  `native hook instant_pickup.mine_ground_item at 0x1402075D2 -> PEBBLE_TRAMP_INSTANT_PICKUP_2801`
  and `native hook intro_skip.escape at 0x14041CCD7 -> PEBBLE_TRAMP_INTRO_SKIP_2801`
  are listed; `v_trigger.vanish` is not (1602 only).

## Changed files (this sweep)

- `_re/native_checks/instant_pickup.py` - added `instant_pickup.mine_ground_item@2801`
  (18 cases, tag `0xB3`, 0xB4/0xB5/0xAC/0x94 pass-through) and
  `instant_pickup.addresses@2801` (2801 manifest + bytes + exported constants).
- `_re/native_checks/intro_skip.py` - added `intro_skip.escape@2801` (69 cases)
  and `intro_skip.addresses@2801` (2801 manifest + bytes + exported constants).
- `docs/builds/2801/native-hooks-native-b.md` (new, this file)
- `docs/builds/2801/native-constants-native-b.md` (new)
- Build artifact (not committed): `mods/native/pebble_native/target/release/pebble_native.dll`.
  No Rust source or manifest was changed.

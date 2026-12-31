# hub_arena_pvp.no_mine — the fifth client hook (2301)

Repo: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server`, branch `main`, base `828b8ed`
-> commit `c0c2c8e` ("hub_arena_pvp.no_mine: no mining motion in the arena (2301)"), not pushed.

## Verified bytes (pefile, from the 2301 exe)

Exe: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`
SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`, ImageBase `0x140000000`.

```
0x14038B931  0f8400080000     je 0x14038c137            (rel = 0x800; 0x14038B937 + 0x800 = 0x14038C137)
0x14038B92A  80b95c350000ff   cmp byte ptr [rcx+0x355c], 0xff
0x14038B925  488b4c2450       mov rcx, qword ptr [rsp+0x50]
0x14038B937  488b842470       (fall-through: block-hit path, call 0x14032c3b0 at 0x14038b96e)
0x14038C137  0fb681069b0100   movzx eax, byte ptr [rcx+0x19b06]   (the taken target)
```

All match the task's expected bytes, so the work went on.

## Diff summary (`git diff HEAD~1 --stat`)

```
 mods/hub_arena_pvp/README.md                 |  26 ++-
 mods/hub_arena_pvp/native/README.md          |  75 ++++++---
 mods/hub_arena_pvp/native/manifest-2301.json |  26 +++
 mods/hub_arena_pvp/native/manifest.json      |  26 +++
 mods/hub_arena_pvp/native/mod.rs              | 243 ++++++++++++++++++++++++---
 mods/hub_arena_pvp/native/native_check.py    |  19 ++-
 6 files changed, 356 insertions(+), 59 deletions(-)
```

mod.rs:
- constants `NO_MINE_ID` ("hub_arena_pvp.no_mine"), `NO_MINE_VA` 0x14038B931,
  `NO_MINE_ORIGINAL` `[0F,84,00,08,00,00]`, `NO_MINE_RESUME` 0x14038B937,
  `NO_MINE_SKIP` 0x14038C137, `NO_MINE_TAKEN` 0x14038C137.
- statics `PEBBLE_SLED_HUB_ARENA_PVP_NO_MINE`, `PEBBLE_SKIP_HUB_ARENA_PVP_NO_MINE` (AtomicU64),
  `PEBBLE_TRAMP_HUB_ARENA_PVP_NO_MINE`, extern `pebble_tramp_hub_arena_pvp_no_mine`,
  `crate::pebble_jmp_trampoline!(...)` for it.
- `no_mine_client(ctx)` -> `(*ctx).rcx as *const u8` (null ctx -> null);
  `pebble_handler_hub_arena_pvp_no_mine(ctx, _rsi)`:
  `lend_god_mode_the_rule(); let action = decide_at(ctx, no_mine_client(ctx)); note(action); action.trampoline_action()`.
- registry: fifth `Hook { id: NO_MINE_ID, hook_va: NO_MINE_VA, original: NO_MINE_ORIGINAL,
  entry: Entry::Jmp { resume: NO_MINE_RESUME, skip: NO_MINE_SKIP }, trampoline_export: "PEBBLE_TRAMP_HUB_ARENA_PVP_NO_MINE", exclude_patches: &[] }`.
- seam `pebble_test_hub_arena_pvp_action`: hook 4 reads `ctx.rcx` (hooks 0..3 unchanged: rsi-realm, r9, r15, rdx);
  doc comment updated ("4: the no-mine site, `rcx`").
- module doc: "The five sites" + "**The mining site** - the shot update `0x14037d1a0`:" section quoting the
  disassembly; "The hooks" section documents that the arena action here is the TAKEN target (skip_va != resume_va).
- tests: new `the_no_mine_takes_the_client_from_rcx`; `without_the_slots_every_site_answers_the_stock_game`
  and `the_seams_agree_with_the_rule` (loop `0..5u32`) cover hook 4; `the_registry_lends_god_mode_the_arena_rule`
  covers the no_mine loan and `NO_MINE_ID`; `registry_displaces_exactly_the_four_branches` renamed to
  `registry_displaces_exactly_the_five_branches` (len 5, skip != resume only for NO_MINE_ID, taken == NO_MINE_TAKEN
  == 0x14038C137, NO_MINE_SKIP 0x14038C137 != NO_MINE_RESUME 0x14038B937, NO_MINE_ORIGINAL pinned).

manifest.json / manifest-2301.json: fifth entry `hub_arena_pvp.no_mine`, `hook_va` "0x14038B931",
`original` "0f8400080000", `entry` "jmp", `resume_va` "0x14038B937", `skip_va` "0x14038C137",
exports `..._NO_MINE`, the same slots, `"exclude_patches": []`, `"builds": ["2301"]`, description naming the
site. Both files valid JSON and identical (`json.loads` -> 5 entries, `a == b` True).

native_check.py: `CTX_RCX = 0x18` added, `_context(rsi, r9, r15=0, rdx=0, rcx=0)` packs rcx, normal runners
pass the client in all five registers, docstring and `native_no_client` updated, `hub_arena_pvp.no_mine`
added to the HOOKS list. No change to the expected model (Hall inside the box -> SKIP 3, otherwise CONTINUE 2).

## Test totals

`& .\_re\cargo_sdkless.ps1 -TargetDir "$env:LOCALAPPDATA\Temp\opencode\pebble-native-nomine-build"
-ExtraMods 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods' -CargoArgs test,hub_arena_pvp`
last lines:

```
running 15 tests
...
test result: ok. 15 passed; 0 failed; 0 ignored; 0 measured; 391 filtered out; finished in 0.00s
```

(15 = the previous 14 + `the_no_mine_takes_the_client_from_rcx`.)

## Release build and DLL exports

`& .\_re\cargo_sdkless.ps1 -TargetDir "$env:LOCALAPPDATA\Temp\opencode\pebble-native-nomine-build"
-ExtraMods 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods' -CargoArgs build,--release`
-> `Finished `release` profile [optimized] target(s) in 4.27s`.

DLL: `C:\Users\User\AppData\Local\Temp\opencode\pebble-native-nomine-build\release\pebble_native.dll`
(560,640 bytes, LastWriteTime 12/31/2026 01:46:22 AM).

pefile export table:
- `PEBBLE_SLED_HUB_ARENA_PVP_NO_MINE`: True
- `PEBBLE_SKIP_HUB_ARENA_PVP_NO_MINE`: True
- `PEBBLE_TRAMP_HUB_ARENA_PVP_NO_MINE`: True
- `pebble_handler_hub_arena_pvp_no_mine`: True
- `pebble_tramp_hub_arena_pvp_no_mine` exported: False (same as the other four hooks' internal tramp symbols)

The launcher-side manifest check (`native_mods.load_manifest(build='2301')`, 65 hooks total) accepts all
five hub_arena_pvp hooks as `entry jmp` with:
`hub_arena_pvp.no_mine jmp 0x14038B931 0x14038B937 0x14038C137 0f8400080000`.

## native_check result

Run from `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` with
`$env:PEBBLE_EXTRA_MODS='C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'` and `--dll` pointing at
the fresh release DLL above:

```
python -m _re.native_check --dll <dll> --hook hub_arena_pvp.sender --hook hub_arena_pvp.receiver --hook hub_arena_pvp.target --hook hub_arena_pvp.scan --hook hub_arena_pvp.no_mine
```

Output: 5 hook headers, 18 case(s) each, 90 case lines all `PASS`, 0 `FAIL`, last line `result: PASS`
(101 lines total; the 91st match of `PASS$` is the final `result: PASS` line).

```
hub_arena_pvp.sender: 18 case(s), compare ['action'] [PEBBLE_EXTRA_MODS: mods/hub_arena_pvp/native/native_check.py]
hub_arena_pvp.receiver: 18 case(s), compare ['action'] [PEBBLE_EXTRA_MODS: mods/hub_arena_pvp/native/native_check.py]
hub_arena_pvp.target: 18 case(s), compare ['action'] [PEBBLE_EXTRA_MODS: mods/hub_arena_pvp/native/native_check.py]
hub_arena_pvp.scan: 18 case(s), compare ['action'] [PEBBLE_EXTRA_MODS: mods/hub_arena_pvp/native/native_check.py]
hub_arena_pvp.no_mine: 18 case(s), compare ['action'] [PEBBLE_EXTRA_MODS: mods/hub_arena_pvp/native/native_check.py]
result: PASS
```

Also run with the three auxiliary specs per hook (`_no_slots`, `_no_client`, `_null_context`): 20 hook
entries, 105 case lines all PASS, 0 FAIL, `result: PASS`. For `hub_arena_pvp.no_mine` inside the arena the
expected/native action is 3 (SKIP); on the plaza, other kinds, NaN/inf, no slots, zero rcx or null context
it is 2 (CONTINUE).

## Unverified / notes

- `unverified`: in-game live proof with the hook installed — the game was not launched (the user's game holds
  `mods\native\pebble_native\target\release\pebble_native.dll`). README's Live proof bullet says
  "found by research; proof with the hook installed pending" (2026-12-31 01:3x).
- `unverified`: the launcher loading the new manifest into a running game; only the static
  `native_mods.load_manifest(build='2301')` / `hook_entry` validation was run in Python.
- `python -m _re.test_native_mods` (run with the extra mods env): 71 tests, 11 failures, all in
  `test_every_profile_save_hook_matches_the_executable` (build 2103 profile_save bytes at 0x141344880) —
  unrelated to hub_arena_pvp and pre-existing.
- The C# test suite (`tests/ZnwPbServer.Tests/HubArenaPureTests.cs`) was not run; it only reads the
  manifests' `slots` per hook and both manifest files keep the same slots.

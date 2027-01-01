# 2801 native hook: lookup_guard.null_identity

Recorded 2027-01-01. A 2801-only native hook that guards the client's table-lookup
routine `0x1407FEAA0..0x1407FED03` against a null key-object identity word.

| field | value |
|---|---|
| build | 2801 (`2026122801`) |
| exe | `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe` |
| SHA-256 | `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2` |
| size | 64,183,808 bytes |
| image base | `0x140000000` |
| hook id | `lookup_guard.null_identity` |
| hook VA | `0x1407FEAA0` |
| resume VA | `0x1407FEAA8` |

## The crash

- Windows Application Error: `0xc0000005` at fault offset `0x7FEAFF` (VA `0x1407FEAFF`), then `0xc000041d`, inside the client's table-lookup routine `0x1407FEAA0..0x1407FED03` (611 bytes).
- About 6 to 22 s after the client enters the Hall at sign-in as account `test` (the launcher's autologin account); a fresh guest account that starts in a Home never crashed that day.
- Today's launcher launches: 22:01 crash, 22:13 crash, 00:42 crash, 19:47 fine; an isolated-profile sign-in as `test` crashed at 22:16 and survived at 00:35.
- Dump scan (`C:\Users\User\AppData\Local\Temp\opencode\2801-ladder\dump_stack.py` on the dump the task names `C:\Users\User\AppData\CrashDumps\Pebble.exe.21952.dmp`; the dumps on this machine are in `C:\Users\User\AppData\Local\CrashDumps`): return address `0x140499D34`, call site `0x140499D2F`, inside the server-message dispatch function `0x140473BF0..0x1404AFBB9` (Rust source map function `src_blocks_rs_1650_3`, locations `multiplayer.rs:1914` / `items.rs:1323` / `blocks.rs:1650` / `echo.rs:71`). Registers at the fault: `rax=0`, `rcx=1`, `rdx=0x25931d0110`, `r13=0x25931cebd0`, `r14=0`, `r15=0`.
- Caller setup (from the 2801 disassembly at `0x140499CA0..`): `rcx = lea [rsp+0x930]` (sret result), `rdx = lea [rsp+0x1800]` = `{ begin: [rdi+0xdc10], end: begin + [rdi+0xdc18]*0x38, key: &[rsp+0x2c0] }`, then `call 0x1407feaa0` at `0x140499d2f`; there is no null test before the call.

## The routine (`0x1407FEAA0..0x1407FED03`)

- Zword signature: `struct s_1407feaa0_3 *sub_1407feaa0(struct s_1407feaa0_3 *rcx, uint64_t *rdx)`.
- `rcx` is a 24-byte result struct (three qwords); `rdx` is the table/key struct: `[rdx]` = table begin, `[rdx+8]` = table end, `[rdx+0x10]` = the key object.
- The REAL 2801 disassembly (read with `python _re\disx_window.py <exe> 0x1407FEA80 0x290`):

```
1407feaa0  push     r15
1407feaa2  push     r14
1407feaa4  push     r13
1407feaa6  push     r12
1407feaa8  push     rsi
1407feaa9  push     rdi
1407feaaa  push     rbp
1407feaab  push     rbx
1407feaac  sub      rsp, 0x68
1407feab0  movaps   xmmword ptr [rsp + 0x50], xmm6
1407feab5  mov      rsi, rcx
1407feab8  mov      r12, qword ptr [rdx]
1407feabb  mov      r15, qword ptr [rdx + 8]
1407feabf  cmp      r12, r15
1407feac2  je       0x1407fec97
1407feac8  mov      r13, qword ptr [rdx + 0x10]
1407feacc  add      r12, 0x38
1407fead0  jmp      0x1407feaee
1407feae0  cmp      r12, r15
1407feae3  lea      r12, [r12 + 0x38]
1407feae8  je       0x1407fec97
1407feaee  cmp      byte ptr [r12 - 6], 1
1407feaf4  jne      0x1407feae0
1407feaf6  mov      rax, qword ptr [r13]
1407feafa  mov      rcx, qword ptr [r12 - 0x38]
1407feaff  cmp      rcx, qword ptr [rax]
1407feb02  jne      0x1407feae0
...
1407fec97  mov      qword ptr [rsi], 0
1407fec9e  mov      qword ptr [rsi + 8], 4
1407feca6  mov      qword ptr [rsi + 0x10], 0
1407fecae  mov      rax, rsi
1407fecb1  movaps   xmm6, xmmword ptr [rsp + 0x50]
1407fecb6  add      rsp, 0x68
1407fecba  pop      rbx
1407fecbb  pop      rbp
1407fecbc  pop      rdi
1407fecbd  pop      rsi
1407fecbe  pop      r12
1407fecc0  pop      r13
1407fecc2  pop      r14
1407fecc4  pop      r15
1407fecc6  ret
```

- Semantics: an empty table (`*rdx == *(rdx+8)`) jumps to `0x1407fec97` and writes three qwords `[rsi]=0`, `[rsi+8]=4`, `[rsi+0x10]=0` (rsi = entry `rcx`), then `mov rax, rsi` at `0x1407fecae` and returns `rax = rcx`. A non-empty table walks 0x38-byte entries from `[rdx]` to `[rdx+8]`; entries whose tag byte `[r12-6] != 1` are skipped. For a tag-1 entry it uses `r13 = [rdx+0x10]` (loaded once at `0x1407feac8`, never changed by the loop), `rax = [r13]` (`0x1407feaf6`), `rcx = [r12-0x38]` (`0x1407feafa`) and compares `rcx` with `[rax]` at `0x1407feaff`.
- **Which pointer is null:** the dump has `rdx = 0x25931d0110`, `r13 = [rdx+0x10] = 0x25931cebd0` (NOT null) and `rax = [r13] = 0`, so the fault is the null dereference `[rax]` at `0x1407feaff` of the key object's first qword `*(*(rdx+0x10))`. A null `*(rdx+0x10)` would fault one instruction earlier, at `0x1407feaf6` (`mov rax, [r13]`), and the guard checks that too. Note the brief's `*(rdx+0x10)` wording vs this dump evidence: the guard handles both.
- Supporting probe evidence: `lookup_probe.py` on a surviving sign-in logged 900 lookup calls, `ident = [rdx+0x10]` constant `0xd729dce4d0` and 0 null identities (`probe-test\probe.log`: `lookup calls logged: 900, with a null identity: 0`) - it did not read `[[rdx+0x10]]`, which is the word that is null in the crash.
- Note the correction: the task brief gave `original` `4157415641554156`; the actual bytes at `0x1407FEAA0` are `4157415641554154` (`push r15; push r14; push r13; push r12`; `41 54` = `push r12`). Confirmed against the SHA-256-verified exe; resume `0x1407FEAA8` = `56575553` (`push rsi; push rdi; push rbp; push rbx`).

## The hook

- Mod `lookup_guard`, hook id `lookup_guard.null_identity`, file `mods/native/pebble_native/src/mods/lookup_guard.rs`, registered in `src/mods/mod.rs` (`pub mod lookup_guard;`, `hooks.extend(lookup_guard::registry());`).
- Manifest: `mods/native/pebble_native/manifest/lookup_guard-2801.json` and the identical base `manifest/lookup_guard.json`. `native_mods.manifest_sources` only considers `X-2801.json` as an override of an existing base `X.json`, and `build.rs` merges only base manifests into the generated `manifest.json` read by the `every_registered_hook_is_described_in_the_manifest` test; on other builds `"builds": ["2801"]` hides the hook via `hook_applies`.
- Manifest fields: `hook_va` `0x1407FEAA0`, `original` `4157415641554154`, `entry` `function`, `resume_va` `0x1407FEAA8`, `original_export` `PEBBLE_ORIGINAL_LOOKUP_GUARD_2801`, `trampoline_export` `PEBBLE_TRAMP_LOOKUP_GUARD_2801`, `exclude_patches` `[]`, `builds` `["2801"]`, `default` `true`. `default: true` is inert on a plain launch because `native_mods.default_ids` requires the hook's `mod` (`lookup_guard`) to be in the Python-mod roster and no such Python mod exists; the hook is selected by `--native-mods all` or by naming `lookup_guard.null_identity`.
- Handler `pebble_handler_lookup_guard(ctx: *mut Context, _client: *mut u8) -> u32`:
  - `ctx == null` -> `ACTION_CALL_ORIGINAL`;
  - `decide(table)` rules in order: (1) null table -> NotFound; (2) `[table+0x10] == 0` -> NotFound; (3) empty table (`[table] == [table+8]`) -> Pass (stock returns not-found at `0x1407fec97` before reading the key object, so it cannot fault); (4) `[[table+0x10]] == 0` -> NotFound; (5) otherwise Pass;
  - NotFound: `write_not_found(rcx)` writes the three qwords `[rcx]=0`, `[rcx+8]=4`, `[rcx+0x10]=0`; sets `(*ctx).rax = (*ctx).rcx`; increments `PEBBLE_LOOKUP_GUARD_DBG_NULL`; returns `ACTION_RETURN` (0). No framework extension was needed: the shared trampoline (`src/trampoline.rs`) restores `rax` from `Context::rax` (`mov rax, [rsp+0x50]`) before its `ret` (the same mechanism `tests/contract/example_mod.rs:40` shows);
  - Pass: increments `PEBBLE_LOOKUP_GUARD_DBG_PASSED`; returns `ACTION_CALL_ORIGINAL` (1); the trampoline jumps to the launcher-built continuation sled (`original` + `jmp 0x1407FEAA8`), so arguments and return value are the stock ones.
- Exports: `PEBBLE_ORIGINAL_LOOKUP_GUARD_2801` (sled slot), `PEBBLE_TRAMP_LOOKUP_GUARD_2801` (trampoline), `PEBBLE_LOOKUP_GUARD_DBG_NULL`, `PEBBLE_LOOKUP_GUARD_DBG_PASSED`, `PEBBLE_LOOKUP_GUARD_HOOK_VA_2801`, `PEBBLE_LOOKUP_GUARD_RESUME_VA_2801`, `PEBBLE_LOOKUP_GUARD_KEY_OFFSET_2801`.
- Test seam: `pebble_test_lookup_guard(result, table, out_rax) -> u32`, runs the real handler with `rcx=result`, `rdx=table`, `rax=TEST_SEED_RAX` (`0xDEADBEEFCAFE1234`) and stores the resulting `ctx.rax` in `*out_rax`.
- Native check: `_re/native_checks/lookup_guard.py` defines `lookup_guard.null_identity@2801` (9 cases: null table; null key pointer; null key word; valid key; empty table + valid key; empty table + null key pointer; null table/null key pointer/null key word with a dirty result; compares action, rax, result, null_delta, passed_delta) and `lookup_guard.addresses@2801` (manifest/Rust/exe tie: original, resume, `mov r13,[rdx+0x10]` `4c8b6a10`, `mov rax,[r13]` `498b4500`, `cmp rcx,[rax]` `483b08`, not-found stores `48c70600000000` / `48c7460804000000` / `48c7461000000000` and `mov rax,rsi` `4889f0`).

## Checks (2027-01-01)

- `cargo test --release lookup_guard` (crate dir, PEBBLE_EXTRA_MODS set): `test result: ok. 11 passed; 0 failed; 0 ignored; 0 measured; 488 filtered out; finished in 0.01s` (and contract `test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out; finished in 0.00s`).
- `cargo test --release --lib`: `test result: ok. 499 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.28s` (baseline 488 + 11 new tests).
- `cargo build --release`: `Finished \`release\` profile [optimized] target(s) in 12.17s`; `mods/native/pebble_native/target/release/pebble_native.dll` 602,624 bytes.
- `python -m _re.native_check --hook lookup_guard.null_identity@2801`: `lookup_guard.null_identity@2801: 9 case(s), compare ('action', 'rax', 'result', 'null_delta', 'passed_delta') [pebble-re: _re/native_checks/lookup_guard.py]`, 45 rows PASS, `result: PASS`.
- `python -m _re.native_check --hook lookup_guard.addresses@2801`: `result: PASS` (hook `5377092256` = `0x1407FEAA0`, resume `5377092264` = `0x1407FEAA8`, key_offset `16`).
- Launcher dry run `--dry-run --game <2801 exe> --native-mods all` (PEBBLE_EXTRA_MODS set): exit 0; `Verified 131 patches from 21 mod(s), skipped 1`; `native: 58 hooks from 24 mods; byte patches: 131`; `native hook lookup_guard.null_identity at 0x1407FEAA0 -> PEBBLE_TRAMP_LOOKUP_GUARD_2801 (omits: none) [pebble-re: manifest/lookup_guard-2801.json]`. (Before this hook the same command gave `native: 57 hooks from 23 mods; byte patches: 131`.)
- Launcher dry run with the 53-hook list (`native-mods-52.txt` + `,lookup_guard.null_identity`, i.e. without the five `hub_preview.*` hooks): `Verified 131 patches from 21 mod(s), skipped 1`; `native: 53 hooks from 23 mods; byte patches: 131`; the lookup_guard hook line at the end.
- `python -m unittest _re.test_build_2801`: `Ran 10 tests in 20.552s`, `OK` (`_re/test_build_2801.py` hook count bumped 57 -> 58).
- `python -m unittest _re.test_native_mods`: `Ran 77 tests in 8.355s`, `FAILED (failures=2, skipped=1)`; both failures are pre-existing and unrelated: `ProfileSaveSitesTests.test_every_profile_save_hook_matches_the_executable` and `...test_the_profile_save_group_selects_all_eleven_hooks` (`AssertionError: 6 != 11 : build 2801: expected 11 profile_save hooks`); skipped because `v-trigger` has no table for build 2103.

## Live verification (2027-01-01)

Three sign-ins as `test` on the isolated profile `%TEMP%\opencode\sign-test\saves`
with the 53-hook list (`C:\Users\User\AppData\Local\Temp\opencode\user-launch\native-mods-53.txt`
= `native-mods-52.txt` + `,lookup_guard.null_identity`; the five `hub_preview.*`
hooks are not in it). Each run used
`C:\Users\User\AppData\Local\Temp\opencode\2801-ladder\sign_account_counters.py`
(`sign_account.py` plus Frida reads of the two counters before closing), waited
45 s after sign-in and then queried the Windows Application Error log for
Pebble.exe.

| run | start | `survived 45 s` | `PEBBLE_LOOKUP_GUARD_DBG_NULL` | `PEBBLE_LOOKUP_GUARD_DBG_PASSED` | Application Error events |
|---|---|---|---|---|---|
| 1 | 02:38:25.978 | True | 6.8 s: 1; 23.1 s: 8; 45.4 s: 38; 52.6 s final: 48 | 6.8 s: 528; 23.1 s: 1492; 45.4 s: 2589; 52.6 s final: 2906 | none (`run1-events.log` empty) |
| 2 | 02:41:02.014 | True | 6.2 s: 0; 23.6 s: 9; 45.2 s: 37; 50.5 s final: 44 | 6.2 s: 355; 23.6 s: 1264; 45.2 s: 2316; 50.5 s final: 2628 | none (`run2-events.log` empty) |
| 3 | 02:43:23.181 | True | 7.5 s: 12; 23.5 s: 35; 44.9 s: 68; 50.2 s final: 73 | 7.5 s: 462; 23.5 s: 1355; 44.9 s: 2562; 50.2 s final: 2862 | none (`run3-events.log` empty) |

The guard fired in every run (`PEBBLE_LOOKUP_GUARD_DBG_NULL` rose to 38, 37 and
68 by the 45 s mark and 48, 44 and 73 at the final sample) and the client stayed
alive for the whole 45 s, with no new Application Error event and no new crash
dump. The installed hook line in the run 1 and run 2 launcher logs is
`native: hook lookup_guard.null_identity at 0x7ff6fa6eeaa0 -> thunk
0x7ff701ef0340 -> trampoline 0x7fff560282c0 -> sled 0x7ff701ef0600`; run 3
injected at `0x7fff5ab20000` with trampoline `0x7fff5ab282c0` (same thunk and
sled).

Before the three recorded runs, one attempt at 02:33:59 failed in the sign-in
form with `the sign-in form produced account "teest", not "test"` (a bglogin
error, no Application Error event); it was retried after the throwaway profile
was cleared (`run1-attempt1-fail.log`).

The dev server `ZnwPbServer.exe --profile profiles\dev.json` (PID 4052) was
started for the runs and left listening on 127.0.0.1:28444. Logs:
`C:\Users\User\AppData\Local\Temp\opencode\2801-ladder\lookup-live\run{1,2,3}.log`
and `run{1,2,3}-events.log`.

## Changed files

- `mods/native/pebble_native/src/mods/lookup_guard.rs` (new)
- `mods/native/pebble_native/src/mods/mod.rs` (edited)
- `mods/native/pebble_native/manifest/lookup_guard.json` (new base, identical entry)
- `mods/native/pebble_native/manifest/lookup_guard-2801.json` (new)
- `_re/native_checks/lookup_guard.py` (new)
- `_re/test_build_2801.py` (57 -> 58)
- `docs/builds/2801/native-hooks-lookup-guard.md` (new)
- `docs/builds/2801/README.md`
- `docs/builds/2801/verification.md`
- `docs/tooling/NATIVE_MODS.md`

`mods/native/pebble_native/manifest.json` is the generated (gitignored) merge and
`target/release/pebble_native.dll` the build artifact.

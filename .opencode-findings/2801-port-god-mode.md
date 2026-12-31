# 2801 port - god-mode (damage + chat)

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes.

## Changed files

- `mods/clientside/src/god_mode_1207.py` - `_2801_SHA256`, `_H2801`, `_STUB_2801`,
  `make_stub_2801`, `make_chat_jump_2801`, `make_damage_jump_2801`,
  `BUILDS["2801"]`; `_build_stub` now emits `h["CHAT_ORIGINAL"].hex()`.
- `mods/native/pebble_native/manifest/god_mode-2801.json`
- `mods/native/pebble_native/manifest/god_mode_chat-2801.json`
- `mods/native/pebble_native/src/mods/god_mode.rs`
- `mods/native/pebble_native/src/mods/god_mode_chat.rs`
- `_re/native_checks/god_mode.py`
- `_re/native_checks/god_mode_chat.py`
- `_re/test_god_mode_1207.py`
- `docs/builds/2801/pins-chat-b.md`
- `docs/builds/2801/native-hooks-chat-b.md`

## Ported values (all originals read from the 2801 exe)

- `god_mode.damage`: 0x140306950 -> **0x1403AA330** (`415741564155`, resume
  0x1403AA336, function 0x1403AA330..0x1403ACB86, frame 0x2D8); drift candidate
  0x1403aa320 is a 2-byte `ud2` function and is not used. Realm 0xB510 -> 0x40D0.
- `god_mode.chat`: 0x140078FC6 -> **0x14008A466** (`488d8424a0010000`,
  `lea rax,[rsp+0x1a0]`, resume 0x14008A46E, skip/epilogue 0x14008A808);
  function 0x14008A310..0x14008CA0D; client in `rbx` (0x14008A384), no
  `[rsp+0x70]` write; printer 0x1403C5F60; max health 0x1401084A0; health
  0x19F48 -> 0x1BCAC.
- Stub: 0x142626CD0 -> **0x142DCD850** (`text_padding` 0x142DCD4D0 + 0x380),
  flag 0x142DCD9EB; 417-byte stub. Local rows table 0x142E392B4 -> 0x14372DE5C
  at +0/+0x10/+0x20. Shared router 0x143419F38 -> 0x143D05E64.
- 2801 chat client slot: manifest `slots`
  `{"PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT": "0x28"}` (JmpContext rbx);
  `register_at` in `god_mode_chat.rs` fails closed on 0/unknown/null.
- `_build_stub` replay: 2801 emits `lea rax,[rsp+0x1a0]`; 2001/2103/2301 stub
  SHA-256 hashes are unchanged.

## Test results

- `python -m _re.test_god_mode_1207`: Ran 36 tests, OK (exit 0).
- `python -m _re.test_native_mods` (PEBBLE_EXTRA_MODS set): Ran 71 tests,
  FAILED (failures=11), all `profile_save.*` (known unrelated).
- `cargo test --release god_mode` with PEBBLE_EXTRA_MODS set: **34 passed; 0
  failed** (exit 0). Same 34 pass with empty extras in a separate target dir.
- `python -m _re.native_check` for all god_mode checks (1602/2103/2301/2801):
  result PASS, 1916 PASS lines, 0 FAIL.
- `verify_sites` on the two 2801 hooks: 2; `check_displaced` both ok; slot
  export present.
- Launcher dry run (brief command, `--native-mods all`): fails only at other
  groups' hooks `chat_notice.dispatch` and `hub_potlings.immune`; no god_mode
  row named.

## Unresolved / unverified

- Game not launched; no live 2801 verification.
- `text_padding` and `rdata_padding` are still `status="proposed"` and
  `RUNTIME_VERIFIED["2801"]` is empty (runtime cave audit pending).
- Full launcher dry run blocked by other groups' 2801 hooks.

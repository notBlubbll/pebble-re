# 2801 native hook table - styled-chat-format and summon-1602

Target build 2801 (`2026122801`):
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`.

## styled-chat-format

`mods/native/pebble_native/manifest/styled_chat_format-2801.json` (override,
`builds: ["2801"]`, `default: true` like 2301). Rust: `_2801` constants,
`pebble_handler_styled_chat_format_2801`, `PEBBLE_TRAMP_STYLED_CHAT_FORMAT_2801`,
`PEBBLE_STYLED_{ALLOC,DEALLOC,REALLOC}_VA_2801` in
`mods/native/pebble_native/src/mods/styled_chat.rs`.

| hook | 2301 VA | 2801 VA | entry | 2801 original | resume | trampoline | how found |
|---|---:|---:|---|---:|---:|---|---|
| `styled_chat_format.format` | 0x14038dd46 | **0x1404344c6** | call | `e8557a9902` (`call 0x142dcbf20` = memcpy) | **0x1404344cb** | `PEBBLE_TRAMP_STYLED_CHAT_FORMAT_2801` | 2801 entry-append function `0x140434280..0x1404345f2`: `add ecx,[rsi+0x1a978]; lea rdx,[rsp+0x40]; mov r8d,0xb8; call 0x142dcbf20; lea rdx,[r12+1]` (`styled_entry_2801.c:51-54`); drift candidate 0x1404344c6 |

Rust constants checked against the 2801 exe:

- `HOOK_VA_2801 = 0x1404344C6`, `ORIGINAL_2801 = e8557a9902`, `RESUME_VA_2801 = 0x1404344CB`
- `ALLOC_2801 = 0x14228F830` (`-> 0x142D43E10`), `DEALLOC_2801 = 0x14228F840` (`-> 0x142D43E80`), `REALLOC_2801 = 0x14228F850` (`-> 0x142D43EB0`)

The gradient style/colour hooks, printer trampoline, from-name cap patches and
color-parse patch stay Python (see [`pins-styled.md`](pins-styled.md)).

## summon-1602 - parked on 2801

`mods/native/pebble_native/manifest/summon_1602-2801.json` keeps the hook id
`summon_1602.dot_s` with `"builds": ["2801"]` and `"explicit_only": true` and
**no `hook_va` / `original` / `resume_va`**: an explicit parked entry.
`--native-mods all` skips it; naming it fails in `native_mods.hook_entry`
(`entry 'jmp' needs resume_va, skip_va, original_export, skip_export`) instead
of patching the wrong code. `mods/native/pebble_native/src/mods/summon.rs`
keeps its existing constants (the mod has no active native hook on 2301 either:
the base manifest is `builds: ["1602"]` and slash-prefix's local rows own the
entry). `_re/native_checks/summon.py` is unchanged.

Why not the drift candidate:

- the drift report says `summon_1602.dot_s 0x14003fb7c moved -> 0x14004b6dc
  (unique normalized match with +-16-byte context)`.
- `0x14004b6dc` is not the 2801 twin of `mov rcx,r15; mov rdx,rdi` before the
  dispatcher call. `sub_14004b6d0` is
  `push rsi; push rdi; sub rsp,0x48; mov rsi,rcx; lea rdi,[rsp+0x28]; mov rcx,rdi; call 0x14151dba0; mov rcx,rdi; mov rdx,rsi; call 0x141562a10; test rax,rax ...`
  and `0x14004b6dc` (`24 28`) is byte 3 of the `lea rdi,[rsp+0x28]` at
  `0x14004b6d9`.
- To un-park: find the real 2801 chat-chain site with the
  `mov rcx,r15; mov rdx,rdi` + dispatcher call shape, add `_2801`
  constants/handler/trampoline to `summon.rs`, and fill `hook_va` / `original`
  / `resume_va` / `skip_va` in the manifest.

## Verification

- `python -m _re.test_styled_chat_1207`: 14 tests, OK.
- `python -m _re.test_summon_1602`: 23 tests, OK.
- `cargo test -j 2 --release`: 441 passed, 0 failed; contract 2 passed.
- `python -m _re.native_check --hook styled_chat_format.format@2801 --hook styled_chat_format.addresses@2801`: 36 cases + 1 address case, PASS.
- launcher dry run with only the pebble-re mods: `Verified 103 patches from 13 mod(s)`, `native: 12 hooks from 6 mods`, with `styled_chat_format.format at 0x1404344C6 -> PEBBLE_TRAMP_STYLED_CHAT_FORMAT_2801`.

# 2301 native hook table

Ported by the native-hooks agent from the 2103 roster (18 hooks in
`--native-mods all`, plus the explicit-only `profile_save.*` group, which is
documented as pending).  2301 exe: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`,
SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
54,808,064 bytes, ImageBase `0x140000000`.

Every `original` below was read from the 2301 exe at the 2301 VA (except
`look.command`, whose hook lives inside the slash-prefix stub written at launch -
its `original` is the generated scan bytes, verified by importing
`slash_prefix_1207._LOCAL_SCAN_2301`: offset 0x5B = `e9 14 00 00 00`).
`jmp`/`function` entries pass `native_mods.check_displaced` (launcher dry run).

| hook | 2103 VA | 2301 VA | entry | 2301 original | resume | skip | how found |
|---|---:|---:|---|---:|---:|---:|---|
| `back_command.chat` | 0x14007899F | **0x140078F1F** | jmp | `84c00f8541040000` | 0x140078F27 | 0x140079368 | drift `moved` (unique); jne target = 2301 epilogue |
| `god_mode.damage` | 0x1403079B0 | **0x140306950** | function | `415741564155` | 0x140306956 | - | drift `moved` (8 matches, k-mer 7/10); identical prologue + 0x3E8 frame |
| `god_mode.chat` | 0x140078A46 | **0x140078FC6** | jmp | `488d842490010000` | 0x140078FCE | 0x140079368 | drift `moved` (unique); same `lea` before the mark hook |
| `hub_portal.record_a` | 0x1402FC922 | **0x1402FB77C** | jmp | `c70068616c6c` | 0x1402FB782 | 0x1402FB782 | drift `ambiguous` (8 generic hits); same portal-block function as B, A > B, continuation `mov rax,[rsp+0x48]; mov [rsp+0x650],rax` = 2103 A's, and `lea r8,[rsp+0x640]` feeds the call at 0x1402FB7FD |
| `hub_portal.record_b` | 0x1402FA102 | **0x1402F8EE2** | jmp | `c70068616c6c` | 0x1402F8EE8 | 0x1402F8EE8 | drift `moved` (k-mer 3/10); continuation `e9c7000000; mov r12,-1` = 2103 B's, len word later passed as `lea rcx/rdx,[rsp+0x140]` |
| `hub_portal.preview_hall` | 0x1404835B1 | **0x140481D83** | jmp | `813968616c6c` | 0x140481D89 | 0x140481D8F | drift `ambiguous`; right after the resolver call at 0x140481D6B (resolver = 2301 twin 0x1401E83E0 of 2103 0x1401E9660), same `cmp [rcx],"hall"; je; mov rdx,[rsp+X]; test; je; mov rcx,[rsp+X+8]; mov r8d,1; call` block |
| `look.command` | 0x143246C9B | **0x14322C45B** | jmp | `e914000000` | 0x14322C460 | 0x140079368 | scan stub 2301 = `pdata_padding` 0x14322C390 + 0x70 = 0x14322C400; identical scan code to 2103, hook at +0x5B, miss router at 0x14322C474 |
| `slash_prefix.router` | 0x14007898B | **0x140078F0B** | jmp | `4889c64889d7` | 0x140078F11 | 0x140078FC6 | drift `moved` (unique) |
| `slash_prefix.tick` | 0x1403434EF | **0x14034281F** | jmp | `498b8f50190000` | 0x140342826 | 0x140342826 | drift `not_found`; the anchored speed sequence 0x140342803 (`mov rcx,r15; mov dl,1; call; movss [r15+0x19F90],xmm0; movss [r15+0x19F94],xmm1; mov rcx,[r15+0x1950]`) |
| `styled_chat_format.format` | 0x14038EB06 | **0x14038DD46** | call | `e855762902` | 0x14038DD4B | - | drift `moved` (k-mer 5/10); entry-copy call, same chat Vec code 0x14038DD34 |
| `tp_command.chat` | 0x140078982 | **0x140078F02** | jmp | `4885d20f845d040000` | 0x140078F0B | 0x140079368 | drift `moved` (unique); je target = 2301 epilogue |
| `chat_notice.dispatch` | 0x1403D4C51 | **0x1403D3E31** | jmp | `4c8bac24d8000000` | 0x1403D3E39 | 0x1403D2612 | drift `ambiguous`; same arm load + `cmp [r13],-1` + `mov r15/r12/rsi,[rsp+0x258/0x260/0x268]` (2103 0x268/0x270/0x278); skip block is the exact 2103 skip-loop twin (frame +0x20) |
| `hub_night_vision.hall_effect` | 0x1403434E6 | **0x140342816** | jmp | `f3410f118f949f0100` | 0x14034281F | 0x14034281F | drift `not_found`; `movss [r15+0x19F94],xmm1` right after the speed-stat store |
| `hub_online_list_style.self_name` | 0x1400B9B29 | **0x1400B99C9** | call | `e8d233bd00` | 0x1400B99CE | - | drift `moved` (k-mer 3/10); call target 0x140C8CDA0 |
| `hub_snowman.hall_gate` | 0x142E3C660 | **0x1427188A0** | function | 64 zero bytes | 0x1427188E0 | - | `rdata_markers` cave (pins) + 0x88; the cave is zero |
| `hub_snowman.rightclick` | 0x14038CB42 | **0x14038BD72** | call | `e829674000` | 0x14038BD77 | - | drift `moved` (k-mer 4/10); call target 0x1407924A0 |
| `hub_speed.chat` | 0x14007899A | **0x140078F1A** | jmp | `e861643800` | 0x140078F1F | 0x140079368 | drift `moved` (unique); call target 0x1403FF380 |
| `hub_speed.stat` | 0x1403434DD | **0x14034280D** | jmp | `f3410f1187909f0100` | 0x140342816 | 0x140342816 | drift `not_found`; `movss [r15+0x19F90],xmm0` before the night-vision store |

`profile_save.capture`, `.send` and the five `.probe.*` hooks are explicit-only
on 2103 and are still being repaired there; another agent owns
`profile_save.rs` / `profile_save.json`, so they are **pending**, not ported.

## Client-field constants ported

2103 -> 2301, per `docs/tooling/OFFSETS.md` "Client field shifts (2103 -> 2301)"
and the 2301 hub fields.  Each file carries its own `_2301` table; the 2103
tables are untouched.

| file | fields |
|---|---|
| `back_command.rs` | DeathOrigin 0x197A0 / realm len 0x197B0 / ptr 0x197B8; current realm tag 0x29E0, ptr 0x2A00, len 0x2A08; position 0x19EF4, previous 0x19F00, velocity 0x19F0C; health 0x19F48, hurt 0x19F50, dead 0x19FB0; fly cap/toggle 0x1A541/0x1A542; kill frame arg offset 0x40 |
| `god_mode.rs` | realm 0xB510; flag = god stub 0x142E68755 + 0x19B |
| `god_mode_chat.rs` | health 0x19F48; flag 0x142E688F0; max-health 0x1400E93F0; printer 0x14032B0A0 |
| `hub_portal.rs` | realm 0xB510; client stack slot 0x40 |
| `look.rs` | yaw 0x19F18, pitch 0x19F1C, position 0x19EF4; client/site slots 0x1434211BA / 0x1434211C2; send cleanup 0x140050318 |
| `slash_prefix.rs` | realm 0xB510, key ptr/len 0xB520/0xB528; position 0x19EF4, previous 0x19F00, velocity 0x19F0C, yaw 0x19F18, pitch 0x19F1C; helper data 0x142E39324 (+0x00/+0x0C/+0x0E) |
| znw `hub_speed` | creative 0xFB9C, realm 0xB510, printer 0x14032B0A0 |
| znw `hub_night_vision` | realm 0xB510, apply 0x140202250 |
| znw `hub_snowman` | realm 0xB510, actor vector 0x18A90, player 0x19EF4, spawn 0x140793970 |
| znw `chat_notice` | message String 0x258/0x260/0x268, client 0x40, table 0x142718818, printer 0x14032B0A0, dealloc 0x141AE8C70 |
| znw `hub_online_list_style` | name-style 0x140C8CDA0, colour globals 0x1434211E8/0x1434211EC |

## Verification

- 2301 dry run: `Verified 153 patches from 19 mod(s), skipped 1` (no native).
  With `--native-mods all`: **`native: 18 hooks from 12 mods; byte patches: 122`**.
  The 122 (not 153/148) is the 153 plan minus every patch the 18 hooks
  supersede; the pins agent's 148 was measured when only the eleven
  pebble-re hooks had 2301 manifests.
- 2103 dry run stays `Verified 122 patches from 19 mod(s), skipped 1`
  (`--native-mods all`: `native: 18 hooks from 12 mods`, `Verified 115`).
- `cargo test -j 2 --release` (with `PEBBLE_EXTRA_MODS`): 222 passed, 0 failed.
- `python -m unittest _re.test_native_mods`: 62 tests OK without
  `PEBBLE_EXTRA_MODS`. With the znw extra root set, one pre-existing test
  (`test_fallback_decoder_agrees_with_capstone_on_the_merged_manifest`,
  hook `hub_snowman.hall_gate` on **2103**) errors: the 64 zero displaced bytes
  cannot be decoded by the minimal fallback decoder. That manifest is
  unchanged by this port and the failure reproduces on the 2103 data.
- `python -m _re.native_check --all`: PASS for the existing 1602/2103 checks.
  No 2301-specific differential case was added to the check files; the 2301
  handlers are covered by the crate unit tests and the documented-address
  tests.

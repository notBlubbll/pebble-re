# Build 2001 offsets documentation pass

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

- 2001: `Pebble.exe` 25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816, 54,460,928 bytes, image base 0x140000000, .pdata 53,740 functions, SizeOfImage 0x33F7000.
- 1602 baseline: `Pebble.exe` ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd, 45,645,824 bytes, .pdata 49,617 functions, SizeOfImage 0x2B8F000.
- All VAs are preferred-base (0x140000000) VAs; RVA = VA - 0x140000000.

## Method

1. Exact-bytes-at-site relocation: disassemble the 1602 site with Capstone, build a masked pattern (every disp32 and rel32, and in a second pass every imm32, wildcarded; opcodes/ModRM/imm8 kept), search the 2001 VA space, require a unique hit.
2. Function fingerprint: normalize each .pdata function's instruction stream (registers -> `r`, hex -> `i`), match 5-gram multisets of the 1602 function against size-compatible 2001 functions, then align the two token streams with difflib and map an anchor through its matching block (only blocks >= 5 instructions are accepted).
3. Clone disambiguation: Rust duplicates monomorphized functions, so exact-byte or hash matches were accepted only if the direct-caller count and function size agreed with 1602 (this rejected false hits for `chat.formatter`, `slash.mode_apply`, `creative_inventory.function`, `block.constructor_start`).

## Summary counts (documented patch/gate/function anchors)

| status | count |
|---|---:|
| unchanged bytes | 0 |
| moved, same bytes | 4 |
| moved, bytes changed | 36 |
| not found | 26 |
| **total** | **66** |

Client fields: 13/17 re-derived. Sections, tables and the creative-gate block are reported separately below.

## PE layout (2001)

| Section | VA | VirtualSize | RawSize | RawPtr | Cave VA | Spare |
|---|---|---:|---:|---:|---:|---:|
| .text | 0x140001000 | 0x25E1110 | 0x25E1200 | 0x400 | 0x1425E2110 | 0xF0 |
| .data | 0x1425E3000 | 0x98940 | 0x98A00 | 0x25E1600 | 0x14267B940 | 0xC0 |
| .rdata | 0x14267C000 | 0xAC38D0 | 0xAC3A00 | 0x267A000 | 0x14313F8D0 | 0x130 |
| .pdata | 0x143140000 | 0x9D710 | 0x9D800 | 0x313DA00 | 0x1431DD710 | 0xF0 |
| .xdata | 0x1431DE000 | 0x1E7B54 | 0x1E7C00 | 0x31DB200 | 0x1433C5B54 | 0xAC |
| .bss | 0x1433C6000 | 0x5C0 | 0x0 | 0x0 | 0x1433C65C0 | n/a |
| .idata | 0x1433C7000 | 0x52FC | 0x5400 | 0x33C2E00 | 0x1433CC2FC | 0x104 |
| .tls | 0x1433CD000 | 0x10 | 0x200 | 0x33C8200 | 0x1433CD010 | 0x1F0 |
| .rsrc | 0x1433CE000 | 0xE580 | 0xE600 | 0x33C8400 | 0x1433DC580 | 0x80 |
| .reloc | 0x1433DD000 | 0x197E0 | 0x19800 | 0x33D6A00 | 0x1433F67E0 | 0x20 |

- `SizeOfHeaders = 0x400`, `FileAlignment = 0x200`, `SectionAlignment = 0x1000`, `SizeOfImage = 0x33F7000`, `CheckSum = 0x33F892A`, `DllCharacteristics = 0x160` (ASLR + high-entropy VA, as in 1602).
- Every section grew except .tls and .rsrc: .text +0x33E1A0 virtual bytes, .data +0x1590, .rdata +0x4EF320, .pdata +0xC144, .xdata +0x2C514, .bss +0x60, .idata +0xA0, .reloc +0x104C. Section order and names are unchanged.
- .text spare 0xF0, .data 0xC0, .rdata 0x130, .pdata 0xF0, .xdata 0xAC, .idata 0x104, .tls 0x1F0, .rsrc 0x80, .reloc 0x20. The .reloc raw end is 0x33F0200 and SizeOfImage is 0x33F7000, so the mapped-zero tail is 0x33F0200..0x33F7000 (0x6E00 bytes); the .reloc cave is 0x1433F67E0.

## Patch and hook sites

| name | 1602 VA | 1602 bytes | 2001 VA | 2001 bytes | status | confidence | evidence |
|---|---|---|---|---|---|---|---|
| `chat.slash_hook` | 0x14003FB58 | - | UNKNOWN | - | not found | none | no unique pattern; no reliable alignment (func_score=0.705) |
| `chat.tp_hook` | 0x14003FB60 | - | UNKNOWN | - | not found | none | no unique pattern; no reliable alignment (func_score=0.705) |
| `chat.god_hook` | 0x14003FB6D | - | UNKNOWN | - | not found | none | no unique pattern; no reliable alignment (func_score=0.705) |
| `chat.speed_hook` | 0x14003FB72 | - | UNKNOWN | - | not found | none | no unique pattern; no reliable alignment (func_score=0.705) |
| `chat.summon_dot_hook` | 0x14003FB7C | - | UNKNOWN | - | not found | none | no unique pattern; no reliable alignment (func_score=0.705) |
| `chat.summon_dot_resume` | 0x14003FB87 | - | UNKNOWN | - | not found | none | no unique pattern; no reliable alignment (func_score=0.705) |
| `chat.slash_target` | 0x1400416A9 | - | UNKNOWN | - | not found | none | Best candidate 0x1400793BA: the only direct call to the relocated dispatcher in 2001 (1602 had 4 callers; the chat one was 0x1400416B4). The block shape differs: the 2001 call returns bool in al and the '/' test (cmp byte [rsi],0x2f at 0x1400793C7) comes AFTER the call. |
| `chat.tp_offline` | 0x140041696 | - | UNKNOWN | - | not found | none | Chat submit path refactored; no reliable site. |
| `chat.tp_connected` | 0x14003FB6D | - | UNKNOWN | - | not found | none | Chat submit path refactored; no reliable site. |
| `chat.formatter` | 0x14071B1A0 | `56 57 55` ... | 0x1417E3320 | `56 57 55` ... | moved, same bytes | anchor (function fingerprint + caller count) | 179-insn normalized hash shared by 10 clones; direct callers 146 (1602) vs 147 here. The first candidate 0x14251B5D0 has only 12 callers and is a clone. |
| `chat.epilogue` | 0x140046DB7 | - | UNKNOWN | - | not found | none | Chat submit path refactored; no reliable site. |
| `chat.printer` | 0x1402C37B0 | `41 57 41` ... | 0x1403243D0 | `41 57 41` ... | moved, same bytes | unique pattern | unique pattern (constants exact) |
| `chat.unavailable_emitter` | 0x14006EC8A | `48 8d 15` ... | 0x1403F9499 | `48 8d 15` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 20 insns in matched function 0x1403F6350 |
| `dispatcher.entry` | 0x14006CF30 | `41 57 41` ... | 0x1403F6350 | `41 57 41` ... | moved, same bytes | unique pattern | unique pattern (constants exact) |
| `dispatcher.v_hook` | 0x14006CF7C | - | UNKNOWN | - | not found | none | Only a 3-instruction alignment block at 0x1403F6598 (low confidence, below the 5-insn bar). |
| `dispatcher.v_connected` | 0x14006CF8B | - | UNKNOWN | - | not found | none | Only a 3-instruction alignment block at 0x1403F65A5 (low confidence). |
| `dispatcher.v_offline` | 0x14006E238 | - | UNKNOWN | - | not found | none | No alignment block in the relocated dispatcher. |
| `dispatcher.epilogue` | 0x14006E870 | - | UNKNOWN | - | not found | none | No alignment block in the relocated dispatcher. |
| `dispatcher.v_done` | 0x14006ECD5 | `41 b8 01` ... | UNKNOWN | - | not found | none | Best exact-pattern hit 0x1400797F7 lies outside the relocated dispatcher (0x1403F6350..0x1403F9615) and is rejected; no alignment block covers the site. |
| `summon.hook` | 0x14006D98F | `0f 85 40` ... | 0x1403F71B6 | `0f 85 83` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 90 insns in matched function 0x1403F6350 |
| `tp.teleport_routine` | 0x14006F1C0 | `41 57 41` ... | 0x14007C050 | `41 57 41` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 123 insns in matched function 0x14007C050 |
| `god.damage_hook` | 0x1402A2BD0 | `41 57 41` ... | 0x140300760 | `41 57 41` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 31 insns in matched function 0x140300760 |
| `god.damage_resume` | 0x1402A2BD6 | `41 54 56` ... | 0x140300766 | `41 54 56` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 31 insns in matched function 0x140300760 |
| `heal.max_health` | 0x1400CF400 | - | UNKNOWN | - | not found | none | No function match (best 5-gram overlap 0.11). The two relocated 1602 callers now call different targets (0x1409E0A60 and 0x1400E96C0), so the getter has no converged candidate; likely inlined. |
| `speed.stat_hook` | 0x1402D92A9 | `f3 0f 11` ... | 0x14033B86D | `f3 41 0f` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 23 insns in matched function 0x140329000 |
| `speed.stat_resume` | 0x1402D92B1 | `f3 0f 11` ... | 0x14033B876 | `f3 41 0f` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 23 insns in matched function 0x140329000 |
| `tick.hook` | 0x1402D92B9 | - | UNKNOWN | - | not found | none | Site not inside an alignment block of the huge matched function 0x140329000. |
| `tick.resume` | 0x1402D92C1 | - | UNKNOWN | - | not found | none | Site not inside an alignment block of the huge matched function 0x140329000. |
| `slash.mode_apply` | 0x14031E5D0 | `41 57 41` ... | 0x140387750 | `41 57 41` ... | moved, bytes changed | anchor (function fingerprint + caller count) | 1602 fn 196 insns / 8 callers; here 196 insns / 10 callers, 23-insn aligned block at the site. Exact-byte hit 0x141D47DA0 is a 94-insn clone (1 caller). |
| `v.send` | 0x1406BF720 | - | UNKNOWN | - | not found | none | No function match (best overlap 0.10 at 0x141E471B0, not credible). The send wrapper was not identified. |
| `chat_notice.hook` | 0x140341AA1 | `48 8b 84` ... | 0x1403E7870 | `48 8b 84` ... | moved, bytes changed | unique pattern | unique pattern (constants exact). NOTE: the port uses **0x1403CC65B** (`mov rax,[rsp+0x108]`, the arm that consumes the decoded message `String`; resume 0x1403CC663) - 0x1403E7870 is the connection-status path with the same instruction shape, not the chat-notice arm. |
| `chat_notice.resume` | 0x140341AA9 | `83 38 ff` ... | 0x1403E7878 | `83 38 ff` ... | moved, bytes changed | derived (hook + instruction length) | superseded by the note above: the 2001 resume is 0x1403CC663 (hook 0x1403CC65B + 8). |
| `chat_notice.continuation` | 0x14033E290 | `48 8b 94` ... | 0x1403CABC5 | `48 8b bc` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 7 insns in matched function 0x1403C6E40 |
| `styled_chat.hook` | 0x14031E4A6 | `49 8d 54` ... | 0x14038761B | `49 8d 54` ... | moved, bytes changed | unique pattern | unique pattern (constants exact) |
| `styled_chat.resume` | 0x14031E4AB | `49 89 96` ... | 0x140387620 | `49 89 96` ... | moved, bytes changed | unique pattern | unique pattern (constants exact) |
| `styled_chat.color_gate` | 0x140B90578 | - | UNKNOWN | - | not found | none | Function matched weakly (0.568 at 0x140D8EB80); site unmapped. |
| `chat_channels.branch` | 0x140047CFD | - | UNKNOWN | - | not found | none | Chat submit path was refactored (see chat.slash_target); no reliable site. |
| `pose_motion.branch` | 0x1403B786D | - | UNKNOWN | - | not found | none | 25-instruction builder has no 2001 counterpart (best overlap 0.0). |

## Unlock and mirror gates

| name | 1602 VA | 1602 bytes | 2001 VA | 2001 bytes | status | confidence | evidence |
|---|---|---|---|---|---|---|---|
| `unlock.operator_block_creative` | 0x14006D25D | `75 47 80` ... | 0x1403F690F | `75 48 80` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 16 insns in matched function 0x1403F6350 |
| `unlock.operator_block_flag` | 0x14006D266 | `74 3e 48` ... | 0x1403F6918 | `74 3f 48` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 16 insns in matched function 0x1403F6350 |
| `unlock.day_night_creative` | 0x14006D532 | `74 30 eb` ... | 0x1403F6ECB | `74 2e eb` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 25 insns in matched function 0x1403F6350 |
| `unlock.time_weather_mode` | 0x14006D562 | `74 31 41` ... | 0x1403F6EF9 | `74 2d 80` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 25 insns in matched function 0x1403F6350 |
| `unlock.time_weather_permission` | 0x14006D56D | `75 26 48` ... | 0x1403F6F02 | `75 24 48` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 25 insns in matched function 0x1403F6350 |
| `unlock.visit_mirror` | 0x14006D8EF | `0f 84 e0` ... | 0x1403F710D | `0f 84 2c` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 90 insns in matched function 0x1403F6350 |
| `unlock.local_dispatch_in_test_realm` | 0x14006D58F | `0f 84 cf` ... | 0x1403F6F22 | `0f 84 d8` ... | moved, bytes changed | unique pattern | unique pattern (constants exact) |
| `unlock.time_set_permission` | 0x1400E4984 | - | UNKNOWN | - | not found | none | time.set_function relocated to 0x140102B30 but the permission gate site has no alignment block. |
| `tpa.home_mirror_gate` | 0x14006E1F7 | `74 19 49` ... | 0x1403F7FEB | `74 18 48` ... | moved, bytes changed | anchor (two aligned sites agree) | je at 0x1403F7FEB (74 18) after `cmp dword [rbx+0x6DC0],1` at 0x1403F7FE4; 1602 was je 0x14006E212 (74 19) after `cmp [r12+0x8570],1`. The branch and the compare site aligned to the same block independently. |
| `tpa.handler_mirror_gate` | 0x1400E655E | `74 0a 4d` ... | 0x14010447E | `74 0a 4d` ... | moved, bytes changed | unique pattern | unique pattern (constants exact) |
| `tpa.send_helper_mirror_gate` | 0x1400E6A72 | `75 18 48` ... | 0x140104992 | `75 18 48` ... | moved, bytes changed | unique pattern | unique pattern (constants exact) |
| `visit.helper_mirror_gate` | 0x1400E6C1D | `80 b9 68` ... | 0x140104B3D | `80 b9 b8` ... | moved, bytes changed | unique pattern | unique pattern (constants exact) |
| `friends.panel_flag` | 0x14036DDAE | - | UNKNOWN | - | not found | none | Function matched at 0.845 (`0x1403FE870..0x14040AF52` per .pdata; HLIL at 0x1403FE870 renders the "Social" panel) but the site has no alignment block. A later note proposed `0x1403FF870..0x14040BF52`; that range is +0x1000 at both ends and is not a .pdata function boundary, so it is kept as an open disagreement, not applied. |
| `friends.panel_gate` | 0x1403717CB | - | UNKNOWN | - | not found | none | Same function as `friends.panel_flag`; site has no alignment block. |
| `test_realm.owner_gate` | 0x14016B790 | `75 14 48` ... | 0x14019FFB0 | `75 14 48` ... | moved, bytes changed | unique pattern | unique pattern (constants exact) |

## Functions

| name | 1602 VA | 1602 bytes | 2001 VA | 2001 bytes | status | confidence | evidence |
|---|---|---|---|---|---|---|---|
| `tpa.handler` | 0x1400E6540 | `41 57 41` ... | 0x140104460 | `41 57 41` ... | moved, bytes changed | unique pattern | unique pattern (constants exact) |
| `tpa.send_helper` | 0x1400E6A40 | `41 57 41` ... | 0x140104960 | `41 57 41` ... | moved, bytes changed | unique pattern | unique pattern (immediates masked) |
| `visit.helper` | 0x1400E6C10 | `41 57 41` ... | 0x140104B30 | `41 57 41` ... | moved, bytes changed | unique pattern | unique pattern (constants exact) |
| `test_realm.function` | 0x14016B780 | `41 56 56` ... | 0x14019FFA0 | `41 56 56` ... | moved, bytes changed | unique pattern | unique pattern (constants exact) |
| `time.set_function` | 0x1400E4610 | `41 57 41` ... | 0x140102B30 | `41 57 41` ... | moved, bytes changed | anchor (function match + token alignment) | Aligned at 0x140102B34, snapped to the .pdata start 0x140102B30; the relocated /time call site at 0x1403F7A71 calls 0x140102B30. |
| `creative_inventory.function` | 0x1403B70E0 | `41 57 41` ... | 0x140462620 | `41 57 41` ... | moved, bytes changed | anchor (function fingerprint + caller count) | 274 insns / 3 callers (1602: 246 / 3); deny block and 22 gate branches re-derived inside. Exact-byte hit 0x140FEDD90 is 615 insns. |
| `creative_inventory.range_check` | 0x1403B71CB | `41 8d 87` ... | 0x140462765 | `8d 83 0c` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 5 insns in matched function 0x140462620 |
| `creative_inventory.early_gate` | 0x1403B7119 | `74 13 0f` ... | 0x14046266F | `74 22 0f` ... | moved, bytes changed | anchor (function match + token alignment) | aligned block of 6 insns in matched function 0x140462620 |
| `creative_inventory.hard_deny_minecart` | 0x1403B722D | - | UNKNOWN | - | not found | none | Not in an alignment block, but the id 0x13A/0x27D compares are visible in the 2001 function (see creative gates section). |
| `creative_inventory.hard_deny_wizard_hat` | 0x1403B7236 | `74 a4 48` ... | 0x1404627CC | `74 a7 48` ... | moved, bytes changed | guessed (positional) | 0x1404627CC is the 21st branch to the deny block; the 1602 site 0x1403B7236 is the 19th. The 0x27D compare (`lea eax,[r15-0x27d]` at 0x1404627A9) is in the same block, so this is a plausible but unproven mapping. |
| `item.registry_init_start` | 0x140BDE4A0 | `41 57 41` ... | 0x141A3BAE0 | `41 57 41` ... | moved, same bytes | unique pattern | unique pattern (constants exact) |
| `item.registry_init_end` | 0x140BEC6A6 | `66 2e 0f` ... | 0x141A4A329 | `0f 1f 80` ... | moved, bytes changed | derived (.pdata end of mapped function) | 1602 0x140BEC6A6 is exactly the .pdata end of the registry function; the 2001 function 0x141A3BAE0 ends at 0x141A4A329. |
| `block.constructor_start` | 0x140814980 | `41 57 41` ... | 0x140CE5E10 | `41 57 41` ... | moved, bytes changed | anchor (function fingerprint + caller count) | 16165 insns vs 15647 (1.03x), 1 caller. Exact-byte hit 0x141CE54B0 is a 3683-insn clone. |

## Client fields

| field | 1602 | 2001 | status | confidence | evidence |
|---|---:|---:|---|---|---|
| connection/parser state | 0x8328 | UNKNOWN | not found | none | no unique site |
| creative/operator mode | 0xB550 | 0xB354 | moved, bytes changed | anchor (function match + token alignment) | movzx eax, byte ptr [rbx + 0xb354] at 0x1403F6906 |
| operator flag | 0xB552 | 0xB357 | moved, bytes changed | anchor (function match + token alignment) | cmp byte ptr [rbx + 0xb357], 0 at 0x1403F6911 |
| operator/creative latch | 0xB553 | 0xB358 | moved, bytes changed | anchor (function match + token alignment) | cmp byte ptr [rdx + 0xb358], 0 at 0x140462759 |
| time permission | 0x8130 | 0x6912 | moved, bytes changed | anchor (function match + token alignment) | cmp byte ptr [rbx + 0x6912], 1 at 0x1403F6EFB |
| Magic Mirror capability | 0x8568 | 0x6DB8 | moved, bytes changed | anchor (three relocated gates agree) | cmp byte ptr [rcx+0x6db8],0/1 at 0x140104477 (/tpa handler), 0x14010498B (/tpa send), 0x140104B3D (/visit helper) |
| home mirror state / realm discriminant | 0x8570 | 0x6DC0 | moved, bytes changed | anchor (two aligned sites agree) | cmp dword ptr [rbx+0x6dc0],1 at 0x1403F7FE4, immediately before the relocated /home je |
| test owner | 0x8030 | 0x67F0 | moved, bytes changed | unique pattern | cmp byte ptr [rcx + 0x67f0], 1 at 0x14019FFA9 |
| fly capability | 0x14DF5 | 0x1A3E9 | moved, bytes changed | anchor (function match + token alignment) | mov byte ptr [rsi + 0x1a3e9], al at 0x14038778F |
| spectator flag | 0xB551 | UNKNOWN | not found | none | no unique site |
| speed stat (companion +4) | 0x145EC (+0x145F0) | 0x19E38 | moved, bytes changed | anchor (function match + token alignment) | movss dword ptr [r15 + 0x19e38], xmm0 at 0x14033B86D |
| health | 0x145A4 | 0x19DF0 | moved, bytes changed | anchor (function match + token alignment) | sub dword ptr [rsi + 0x19df0], ebp at 0x140302C07 |
| chat-channel latch | 0xB982 | UNKNOWN | not found | none | no unique site |
| pose-motion latch | 0xB94A | UNKNOWN | not found | none | no unique site |
| coins | 0x12F68 | 0xD6E8 | moved, bytes changed | anchor (function match + token alignment) | mov eax, dword ptr [rsi + 0xd6e8] at 0x14023D175 |
| spawn point (canonical) | 0x1474C | 0x19EA4 | moved, bytes changed | unique pattern | mov qword ptr [r12 + 0x19ea4], rax at 0x14006716F |
| spawn point (respawn anchor) | 0x14404 | 0x19CAC | moved, bytes changed | unique pattern | movsd xmm0, qword ptr [rsi + 0x19cac] at 0x14010E400 |
| field.spawn_point+8 | 0x14754 | 0x19EAC | moved, bytes changed | unique pattern | mov dword ptr [r12 + 0x19eac], eax at 0x14006717D (after the 0x19EA4 qword store) |
| field.spawn_point_respawn+8 | 0x1440C | 0x19CB4 | moved, bytes changed | unique pattern | movss xmm1, dword ptr [rsi + 0x19cb4] at 0x14010E40C |

## Tables, catalogues and data anchors

| anchor | 1602 VA | 2001 VA | status | confidence | evidence |
|---|---|---|---|---|---|
| `table.multiplayer` (13) | 0x1425119F8 | UNKNOWN | not found | none | no consistent 16-byte (ptr,len) table in 2001: pointer voting over all 13 entries found no base. The command literals still exist but are no longer NUL-terminated separate strings ("/help" has 19 hits, "/leaderboard" 13); only "/clearchat" is still NUL-terminated. |
| `table.death_cause` (43) | 0x14255FCD0 | UNKNOWN | not found | none | pointer voting found no base (max 2 votes) |
| `table.model_keys` (159) | 0x1425A6F58 | UNKNOWN | not found | none | pointer voting found no base (max 4 votes, 0 entries verify) |
| `table.mob_rules` (9) | 0x142532C70 | UNKNOWN | not found | none | pointer voting found no base |
| `table.item_names` | 0x1425689C8 | UNKNOWN | not found | none | marker literal `stickStickcoalCoalappleApple` absent in 2001 |
| `slash.clearchat_string` | 0x1425119E8 | 0x1426ADE31 / 0x14276E3E2 | ambiguous | multiple occurrences | `/clearchat\0` occurs twice; neither is adjacent to a relocated multiplayer table (the table is gone) |
| `full_illumination.curve` | 0x1425F6FAB | 0x142E8B186 | moved, same bytes | unique pattern | the 161-byte WGSL curve text is byte-identical and unique |

## Creative inventory (re-derived in 2001)

- 1602 function 0x1403B70E0..0x1403B74D0, deny block 0x1403B71DC, 23 branches to it.
- 2001 function 0x140462620..0x140462A75, deny block **0x140462775**, 22 branches to it.
- Range check at 0x140462765: `lea eax,[rbx-0x2F4]; movzx eax,ax; cmp eax,0xFD0D; jae continue` -> item_count **755** (1602: 749, bound 750). The catalogue base comes from `lea r8,[rip+0x29963C8]` at 0x140462789; the instruction ends at 0x140462790, so the base is **0x142DF8B58** (an earlier note said 0x1426FB958 - that value is the displacement added to the wrong base), 0x60-byte records (id word at record-0x10).
- The first nine branches are in the same order and of the same kind as the documented gates 1-9:

| # | 1602 | 2001 |
|---|---:|---:|
| 1 | 0x1403B7135 | 0x14046269E |
| 2 | 0x1403B7142 | 0x1404626AB |
| 3 | 0x1403B714F | 0x1404626B8 |
| 4 | 0x1403B715C | 0x1404626C5 |
| 5 | 0x1403B7168 | 0x1404626D5 |
| 6 | 0x1403B7174 | 0x1404626E5 |
| 7 | 0x1403B7180 | 0x1404626F5 |
| 8 | 0x1403B7189 | 0x1404626FE |
| 9 | 0x1403B7192 | 0x140462707 |

- The documented gates 13 (`[+0x651B] == 0`) and 14 (`[+0xB553] == 0`) correspond to the 2001 branches at 0x140462757 (`cmp byte [rdx+0x4BB8],0; je`) and 0x140462760 (`cmp byte [rdx+0xB358],0; je`), independently confirming field 0xB553 -> 0xB358. Gates 10-12 were reordered; the positional mapping stops being exact there.
- Full 2001 branch list to the deny block: 0x14046269E, 0x1404626AB, 0x1404626B8, 0x1404626C5, 0x1404626D5, 0x1404626E5, 0x1404626F5, 0x1404626FE, 0x140462707, 0x14046271C, 0x14046272B, 0x14046273C, 0x140462745, 0x14046274E, 0x140462757, 0x140462760, 0x140462798, 0x1404627A0, 0x1404627A7, 0x1404627C3, 0x1404627CC, 0x1404627E2.

## Reference addresses

| name | 1602 VA | 1602 bytes | 2001 VA | 2001 bytes | status | confidence | evidence |
|---|---|---|---|---|---|---|---|
| `chat.tp_offline_target` | 0x140041696 | - | UNKNOWN | - | not found | none |  |
| `chat.printer_cmp` | 0x1402C37CC | - | UNKNOWN | - | not found | none |  |
| `chat.formatter_call_1602` | 0x14071B1A0 | - | UNKNOWN | - | not found | none |  |
| `dispatcher.test_realm_predicate` | 0x1406C4600 | `31 c0 83` ... | 0x141A053A0 | `31 c0 83` ... | moved, same bytes | unique pattern |  |
| `dispatcher.creative_test_helper` | 0x1406C4060 | - | UNKNOWN | - | not found | none |  |
| `dispatcher.early_helper` | 0x1406C57E0 | - | UNKNOWN | - | not found | none |  |
| `dispatcher.v_offline_candidate` | 0x14006E238 | - | UNKNOWN | - | not found | none |  |
| `time.set_call_site` | 0x14006DE0E | `e8 fd 67` ... | 0x1403F7A71 | `e8 ba b0` ... | moved, bytes changed | unique pattern |  |
| `time.set_deny_target` | 0x1400E49B7 | `48 8d 15` ... | 0x140102DFD | `48 8d 15` ... | moved, bytes changed | unique pattern |  |
| `world.spawn_init` | 0x14005E2EF | `48 8b 06` ... | 0x14006716F | `48 8b 06` ... | moved, bytes changed | unique pattern |  |
| `world.realm_copy_spawn` | 0x140251866 | - | UNKNOWN | - | not found | none |  |
| `world.respawn_pref` | 0x1400ED226 | `f2 0f 10` ... | 0x14010E400 | `f2 0f 10` ... | moved, bytes changed | unique pattern |  |
| `world.join_spawn_write` | 0x140253D26 | - | UNKNOWN | - | not found | none |  |
| `economy.coins_deduction` | 0x1401E885C | - | UNKNOWN | - | not found | none |  |
| `heal.caller_3239d4` | 0x1403239D4 | `e8 27 ba` ... | 0x140AB0A06 | `e8 55 00` ... | moved, bytes changed | unique pattern |  |
| `heal.caller_06c71c` | 0x14006C71C | `e8 df 2c` ... | 0x140078A9C | `e8 1f 0c` ... | moved, bytes changed | unique pattern |  |
| `movement.speed_compute` | 0x1402B7310 | `56 57 55` ... | 0x140315872 | `56 57 55` ... | moved, bytes changed | unique pattern |  |
| `client.mode_apply_call` | 0x140344102 | - | UNKNOWN | - | not found | none |  |
| `client.spectator_write` | 0x1403440F2 | - | UNKNOWN | - | not found | none |  |
| `client.creative_writer` | 0x140343F54 | - | UNKNOWN | - | not found | none |  |
| `client.latch_writer` | 0x14034E717 | - | UNKNOWN | - | not found | none |  |
| `client.mirror_writer_pbfrtv` | 0x14034C3F0 | - | UNKNOWN | - | not found | none |  |
| `client.test_owner_writer_pbtest` | 0x14034F807 | - | UNKNOWN | - | not found | none |  |
| `client.pose_latch_writer` | 0x14034F649 | - | UNKNOWN | - | not found | none |  |
| `client.chat_channel_writer` | 0x1403417FD | - | UNKNOWN | - | not found | none |  |
| `client.chat_printer_chatvec` | 0x1402C39AA | - | UNKNOWN | - | not found | none |  |
| `snowfolk.push_helper` | 0x1400DAD00 | `41 57 41` ... | 0x1400F7710 | `41 57 41` ... | moved, bytes changed | unique pattern |  |
| `actor.constructor` | 0x140B85350 | `41 57 41` ... | 0x140A52350 | `41 57 41` ... | moved, same bytes | unique pattern |  |
| `mob.spawn_routine` | 0x140CD6670 | - | UNKNOWN | - | not found | none |  |
| `mob.kind_getter` | 0x140C79D10 | - | UNKNOWN | - | not found | none |  |
| `mob.kind_jump_table` | 0x14258EDDC | - | UNKNOWN | - | not found | none |  |
| `pose.motion_packer` | 0x1403B74D0 | - | UNKNOWN | - | not found | none |  |
| `pose.builder` | 0x1403B7830 | - | UNKNOWN | - | not found | none |  |
| `alloc.free_1777b20` | 0x141777B20 | `e9 0b 2e` ... | 0x141AA4430 | `e9 8b 46` ... | moved, bytes changed | unique pattern |  |
| `dispatcher.conn_success_branch` | 0x1403B7100 | - | UNKNOWN | - | not found | none |  |
| `help.compare` | 0x14006D821 | `b8 2f 68` ... | 0x1403F7044 | `b8 2f 68` ... | moved, bytes changed | unique pattern |  |
| `help.printer` | 0x14006DFD8 | - | UNKNOWN | - | not found | none |  |
| `help.operator_lines` | 0x1403B6FD0 | `56 48 83` ... | 0x140462480 | `56 48 83` ... | moved, bytes changed | unique pattern |  |
| `chat_notice.tag_store` | 0x14062F356 | - | UNKNOWN | - | not found | none |  |
| `chat_notice.shared_arm` | 0x140353338 | `48 8d 84` ... | 0x1403F52CB | `48 8d 84` ... | moved, bytes changed | unique pattern |  |
| `chat_notice.repoll_bad` | 0x14033E27D | - | UNKNOWN | - | not found | none | Exact-pattern hit 0x1401E704D is outside the relocated chat_notice function; rejected. |
| `creative.inventory_check_call` | 0x1406BF720 | - | UNKNOWN | - | not found | none |  |
| `creative.caller_shop` | 0x1400D9D61 | - | UNKNOWN | - | not found | none |  |
| `creative.caller_ui` | 0x140229EC9 | `e8 12 d2` ... | 0x1402922DE | `e8 3d 03` ... | moved, bytes changed | unique pattern |  |
| `creative.caller_transfer` | 0x14026A29B | - | UNKNOWN | - | not found | none |  |
| `str.magic_mirror_home` | 0x1423693DD | - | UNKNOWN | - | ambiguous | multiple occurrences | the literal still exists: 7 hits of "Magic Mirror: /home" in 2001 .rdata; not a unique anchor any more |
| `str.magic_mirror_item` | 0x14256A452 | - | UNKNOWN | - | ambiguous | multiple occurrences | "Magic Mirror" occurs many times in 2001 |
| `str.summon_gear_desc` | 0x14238E967 | - | UNKNOWN | - | ambiguous | multiple occurrences | "summon" occurs twice in 2001 (0x1426B5ECD, 0x14276E4E4) |
| `str.unknown_command` | 0x14235EBC6 | - | 0x1426A5859 | - | moved, same bytes | unique pattern |  |
| `const.speed_add` / `const.speed_clamp` | 0x14234E274 / 0x14234E29C | (float) | UNKNOWN | - | ambiguous | multiple occurrences | 4-byte float constants, not unique in either build |

## Notable facts for the 2001 documentation

- The dispatcher moved to **0x1403F6350** (function 0x1403F6350..0x1403F9615, 2657 instructions vs 1795) and is now called directly from exactly one site, 0x1400793BA.
- The chat-submit path was refactored: in 1602 the '/' test at 0x14003FB72 jumps to the slash target 0x1400416A9 which calls the dispatcher at 0x1400416B4. In 2001 the dispatcher call at 0x1400793BA returns a bool in `al`, and the '/' test (`cmp byte ptr [rsi], 0x2f`, 0x1400793C7) happens after the call. The 1602 hook cluster's exact instruction shapes (`cmp byte [r15], 0x2f`, the `[+0x8328]` compare) do not survive as byte patterns, so those hook sites are reported UNKNOWN rather than guessed.
- 12/15 unlock/mirror gates were relocated; all six relocated creative gates and the /visit gate stay inside the relocated dispatcher, so the dispatcher-level patch family is still addressable.
- Struct layout changed substantially: `creative_mode` 0xB550 -> 0xB354, `operator_flag` 0xB552 -> 0xB357, `latch` 0xB553 -> 0xB358, `time_permission` 0x8130 -> 0x6912, `test_owner` 0x8030 -> 0x67F0, `health` 0x145A4 -> 0x19DF0, `speed stat` 0x145EC -> 0x19E38, `coins` 0x12F68 -> 0xD6E8, `spawn point` 0x1474C -> 0x19EA4, `respawn spawn` 0x14404 -> 0x19CAC.
- The .rdata string tables (`multiplayer`, `death_cause`, `model_keys`, `mob_rules`) no longer exist as 16-byte (pointer, length) arrays; the strings survive but scattered. Any tool that reads them by table must be rewritten against 2001.
- The creative inventory is at 0x140462620 with deny block 0x140462775 and 22 gate branches (1602: 0x1403B70E0 / 0x1403B71DC / 23 branches), and the catalogue now has 755 entries.

## Confidence and gaps

- `unique pattern` rows: the masked byte pattern matched exactly once in the 2001 image. High confidence, but a match is still a byte match: check the disassembly in the evidence column before patching.
- `anchor (...)` rows: function-level identification plus a sequence alignment block of >= 5 instructions. Medium confidence; the VA is right when the function match is right, and the function match is corroborated by caller counts or by a unique pattern elsewhere in the same function.
- Not established: the whole chat hook cluster (13 anchors), the friends-panel gates, `tick.*`, `v.send`, `heal.max_health`, `pose_motion.branch`, `chat_channels.branch`, `styled_chat.color_gate`, `time.set_permission`, `dispatcher.v_hook/v_connected/v_offline/epilogue/v_done`, and the 1602 reference writers at 0x14034xxxx. For those the 2001 build either recompiled the code beyond byte/sequence recognition or outlined/inlined it.
- The mask wildcards disp32/imm32, so field offsets inside relocated instructions are recovered separately (see the fields table) and are only trusted where the exact instruction shape matched.
- String-reference overlap between functions could not be used as a validator: the 1602 xref index was built with the 2001 .data lower bound, so 1602 .rdata references were not indexed.

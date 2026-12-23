# 2301 native constants audit

Every `_2301` constant in the native Rust sources (pebble-re
`mods/native/pebble_native/src/mods/*.rs`, znw `mods/*/native/*.rs`) checked
against the Python 2301 table of the same mod, plus the cave-derived values
against `mods/clientside/src/caves.py`.  The 2103 tables are untouched.

Legend for "covered": the `@2301` differential entry that exercises the
constant, or the address assertion that compares it with the Python table.

## pebble-re

| constant | file:line | value | Python row | covered |
|---|---|---:|---|---|
| `HOOK_VA_2301` (back) | `back_command.rs:923` | 0x140078F1F | `_B2301["CHAT_HOOK"]` | `back_command.chat@2301` (hook_va/original compared) |
| `ORIGINAL_2301` | `back_command.rs:925` | `84c00f8541040000` | `_B2301["CHAT_ORIGINAL"]` | same |
| `RESUME_VA_2301` | `back_command.rs:928` | 0x140078F27 | `_B2301["CHAT_RESUME"]` | assembly resumes there |
| `EPILOGUE_VA_2301` | `back_command.rs:930` | 0x140079368 | `_B2301["EPILOGUE"]` | stub router target in the oracle |
| `PRINTER_VA_2301` | `back_command.rs:932` | 0x14032B0A0 | `_B2301["PRINTER"]` | print fake in the oracle |
| `DAMAGE_RESUME_VA_2301` | `back_command.rs:935` | 0x140306956 | `_B2301["DAMAGE_RESUME"]` | damage fields compared |
| `CLIENT_STACK_OFFSET_2301` | `back_command.rs:937` | 0x70 | stub's client slot | handler reads the client from it in every case |
| `DEATH_POS_2301` .. `FLY_TOGGLE_2301` | `back_command.rs:179-192` | see table | `_B2301` rows of the same names | snap/kill cases (position/previous/velocity/fly compared) |
| `HOOK_VA_2301` (god) | `god_mode.rs:71` | 0x140306950 | `_H2301["DAMAGE_HOOK"]` | `god_mode.damage@2301` |
| `RESUME_VA_2301` | `god_mode.rs:73` | 0x140306956 | `_H2301["DAMAGE_RESUME"]` | same |
| `REALM_OFFSET_2301` | `god_mode.rs:76` | 0xB510 | `_H2301["REALM_OFFSET"]` | same (+ Hall cases) |
| `STUB_VA_2301` | `god_mode.rs:80` | 0x142626CD0 | `_H2301["STUB_ADDRESS"]` | `god_mode.flag-address` |
| `FLAG_VA_2301` | `god_mode.rs:86` | `STUB_VA_2301 + FLAG_OFFSET` | `_H2301["STUB_ADDRESS"] + FLAG_OFFSET` | `god_mode.flag-address` |
| `HOOK_VA_2301` (chat) | `god_mode_chat.rs:94` | 0x140078FC6 | `_H2301["CHAT_HOOK"]` | `god_mode.chat@2301` |
| `ORIGINAL_2301` | `god_mode_chat.rs:95` | `488d842490010000` | `_H2301["CHAT_ORIGINAL"]` | same |
| `RESUME_VA_2301` | `god_mode_chat.rs:98` | 0x140078FCE | `_H2301["CHAT_NEXT"]` | same |
| `EPILOGUE_VA_2301` | `god_mode_chat.rs:100` | 0x140079368 | `_H2301["EPILOGUE"]` | same |
| `MAX_HEALTH_VA_2301` | `god_mode_chat.rs:103` | 0x1400E93F0 | `_H2301["MAX_HEALTH"]` | `.heal` case |
| `PRINTER_VA_2301` | `god_mode_chat.rs:105` | 0x14032B0A0 | `_H2301["PRINTER"]` | print cases |
| `HEALTH_OFFSET_2301` | `god_mode_chat.rs:107` | 0x19F48 | `_H2301["HEALTH_OFFSET"]` | `.heal` case |
| `CLIENT_STACK_OFFSET_2301` | `god_mode_chat.rs:114` | 0x70 | stub's client slot | every command case |
| `HOOK_VA_2301` (look) | `look.rs:84` | `LOCAL_SCAN_VA_2301 + 0x5B` | `_H2301["LOCAL_SCAN_ADDRESS"] + 0x5B` | `look.address@2301` |
| `LOCAL_SCAN_VA_2301` | `look.rs:78` | 0x14322C400 | `_H2301["LOCAL_SCAN_ADDRESS"]` | `look.address@2301` |
| `RESUME_VA_2301` | `look.rs:89` | hook + 5 | - | `look.command@2301` |
| `SLOT_CLIENT_2301` | `look.rs:104` | `TLS_PADDING_VA_2301 + 0x1AA` | `_H2301["SLOT_CLIENT"]` | `look.address@2301` |
| `SLOT_SITE_2301` | `look.rs:106` | `TLS_PADDING_VA_2301 + 0x1B2` | `_H2301["SLOT_SITE"]` | `look.address@2301` |
| `TLS_PADDING_VA_2301` | `look.rs:102` | 0x143421010 | `caves.cave("2301","tls_padding")` | `look.address@2301` |
| `YAW_OFFSET_2301` / `PITCH_OFFSET_2301` / `POSITION_OFFSET_2301` | `look.rs:96-99` | 0x19F18 / 0x19F1C / 0x19EF4 | `_H2301["YAW"/"PITCH"/"POSITION"]` | `look.command@2301` (yaw/pitch compared) |
| `EPILOGUE_VA_2301` | `look.rs:91` | 0x140079368 | `_H2301["EPILOGUE"]` | skip target of the handler |
| `SEND_CLEANUP_VA_2301` | `look.rs:94` | 0x140050318 | no table (client code) | masked 2103 twin match (only rel32 differ) |
| `PRINTER_VA_2301` | `look.rs:108` | 0x14032B0A0 | `_H2301["PRINTER"]` | reply cases |
| `HOOK_VA_2301` (styled) | `styled_chat.rs:89` | 0x14038DD46 | `_2301["HOOK"] - 5` | `styled_chat_format.format@2301` asserts it |
| `ORIGINAL_2301` | `styled_chat.rs:91` | `e855762902` | - (call target 0x1426253A0) | same |
| `RESUME_VA_2301` | `styled_chat.rs:93` | 0x14038DD4B | `_2301["HOOK"]` | same |
| `ALLOC_2301` | `styled_chat.rs:95` | 0x141AE8C60 | `_2301["ALLOC"]` (fixed, see below) | `styled_chat_format.addresses@2301` |
| `DEALLOC_2301` | `styled_chat.rs:97` | 0x141AE8C70 | `_2301["DEALLOC"]` | `styled_chat_format.addresses@2301` |
| `REALLOC_2301` | `styled_chat.rs:99` | 0x141AE8C80 | documented HeapReAlloc thunk | `styled_chat_format.addresses@2301` |
| `HOOK_VA_2301` (tp) | `tp_command.rs:113` | 0x140078F02 | `_TP2301["HOOK"]` | `tp_command.chat@2301` (hook_va/original compared) |
| `ORIGINAL_2301` | `tp_command.rs:115` | `4885d20f845d040000` | `_TP2301["ORIGINAL"]` | same |
| `RESUME_VA_2301` | `tp_command.rs:118` | 0x140078F0B | `_TP2301["FALL"]` | pass cases |
| `EPILOGUE_VA_2301` | `tp_command.rs:120` | 0x140079368 | `_TP2301["EPILOGUE"]` | empty/consumed cases |
| `TELEPORT_VA_2301` | `tp_command.rs:122` | 0x14007BBC0 | `_TP2301["TELEPORT"]` | coordinate cases |
| `PRINTER_VA_2301` | `tp_command.rs:124` | 0x14032B0A0 | `_TPP2301["PRINTER"]` | reply cases |
| `ROUTER_HOOK_2301` | `slash_prefix.rs:675` | 0x140078F0B | `_H2301["REPLACE_HOOK"]` | `slash_prefix.router@2301` (asserted) |
| `ROUTER_RESUME_2301` | `slash_prefix.rs:678` | 0x140078F11 | `_H2301["REPLACE_RESUME"]` | same |
| `CHAT_PATH_2301` | `slash_prefix.rs:680` | 0x140078FC6 | `_H2301["CHAT_PATH"]` | hit cases |
| `TICK_HOOK_2301` / `TICK_RESUME_2301` / `TICK_ORIGINAL_2301` | `slash_prefix.rs:682-685` | 0x14034281F / 0x140342826 / `498b8f50190000` | `_H2301["TICK_HOOK"/"TICK_RESUME"/"TICK_ORIGINAL"]` | `slash_prefix.tick@2301` (asserted) |
| `HELPER_DATA_2301` | `slash_prefix.rs:690` | 0x142E39324 | `_H2301["HELPER_DATA_ADDRESS"]` | tick cases (pending/flag compared) |
| `HALL_SPAWN_OFFSET_2301` / `PENDING_OFFSET_2301` / `HUB_FLAG_OFFSET_2301` | `slash_prefix.rs:691-693` | 0x00 / 0x0C / 0x0E | `_H2301_DATA` | tick cases |
| `REALM_OFFSET_2301` .. `PITCH_OFFSET_2301` | `slash_prefix.rs:695-703` | see table | `_H2301` rows of the same names | tick cases (pos/prev/vel/yaw/pitch compared) |
| `HOOK_A_2301`/`HOOK_B_2301` | `hub_portal.rs:112,115` | 0x1402FB77C / 0x1402F8EE2 | no table (client code) | `hub_portal.record_*@2301` (assembly block from the exe) |
| `LEN_SLOT_A_2301` / `LEN_SLOT_B_2301` | `hub_portal.rs:114,117` | 0x640 / 0x140 | no table | same (length word asserted in the oracle) |
| `CLIENT_SLOT_2301` | `hub_portal.rs:111` | 0x40 | no table | same (client written at [rsp+0x40]) |
| `REALM_OFFSET_2301` | `hub_portal.rs:110` | 0xB510 | OFFSETS table row | record cases (home vs others) |
| `HOOK_C_2301`/`RESUME_C_2301`/`SKIP_C_2301` | `hub_portal.rs:118-120` | 0x140481D83 / 0x140481D89 / 0x140481D8F | no table | `hub_portal.preview_hall@2301` (action only) |

## znw

The znw native modules carry no `_2301` Rust constants: every per-build number
is a manifest `slots` entry.  The slots were checked against the mod's Python
2301 table:

| slot | manifest | Python 2301 row | covered |
|---|---:|---|---|
| `PEBBLE_HUB_SPEED_CREATIVE` | 0xFB9C | `CREATIVE_OFFSET` | `hub_speed.chat@2301` cases |
| `PEBBLE_HUB_SPEED_REALM` | 0xB510 | `REALM_OFFSET` | `hub_speed.stat@2301` cases |
| `PEBBLE_HUB_SPEED_PRINTER` | 0x14032B0A0 | `PRINTER` | print cases |
| `PEBBLE_HUB_NIGHT_VISION_REALM` | 0xB510 | `REALM_OFFSET` | `hub_night_vision` 2301 cases |
| `PEBBLE_HUB_NIGHT_VISION_APPLY` | 0x140202250 | `APPLY_EFFECT` | apply-call cases |
| `PEBBLE_HUB_NIGHT_VISION_INTERVAL` / `_CALLS` | 400 / 1 | the 2301 stub (`mov word [r11],400`, one call) | refresh cases |
| `PEBBLE_HUB_ONLINE_LIST_STYLE_NAME` | 0x140C8CDA0 | `NAME_STYLE_VA` | `hub_online_list_style` 2301 cases |
| `..._MAIN` / `..._SHADOW` | 0x1434211E8 / EC | `GLOBALS_VA` / +4 | same |
| `PEBBLE_HUB_SNOWMAN_GATE_REALM` / `_VECTOR` / `_PLAYER` / `_SPAWN` | 0xB510 / 0x18A90 / 0x19EF4 / 0x140793970 | the 2301 `build_table` rows | `hub_snowman.hall_gate` (hook_va compared too) |
| `PEBBLE_HUB_SNOWMAN_RIGHTCLICK_SPEECH` | 0x1407924A0 | `ACTOR_SPEECH` | `hub_snowman.rightclick` (hook_va compared too) |
| `PEBBLE_CHAT_NOTICE_MSG_CAP/_PTR/_LEN` | 0x258/0x260/0x268 | `MSG_CAP/MSG_PTR/MSG_LEN` | `chat_notice.dispatch` 2301 cases |
| `PEBBLE_CHAT_NOTICE_CLIENT_SLOT` | 0x40 | `CLIENT_SLOT` | same |
| `PEBBLE_CHAT_NOTICE_MOB_LEN` | 0x4E0 | `MOB_VEC_LEN_OFFSET` | killall case |
| `PEBBLE_CHAT_NOTICE_TABLE` | 0x142718818 | `EXT_MARKER_TABLE` (`rdata_markers`) | claim cases |
| `PEBBLE_CHAT_NOTICE_PRINTER` | 0x14032B0A0 | `PRINTER` | print cases |
| `PEBBLE_CHAT_NOTICE_DEALLOC` | 0x141AE8C70 | `DEALLOC` (fixed, see below) | `chat_notice.dispatch` compare fields `dealloc`/`printer`/`table` |
| `PEBBLE_CHAT_NOTICE_SKIP_R13_SLOT` | 0xd8 | `ARM_SLOT` | every case (hook loads r13 from it) |

## Cave-dependent constants and the two Python-table findings

1. **god-mode flag**: was `0x142E68755 + 0x19B` (first cave); after the audit
   the stub is `text_padding + 0x380` = 0x142626CD0. `god_mode.rs` now derives
   `FLAG_VA_2301` from `STUB_VA_2301 + FLAG_OFFSET` and exports it;
   `god_mode.flag-address` compares it with the Python table per build.
2. **look**: `HOOK_VA_2301` is now `LOCAL_SCAN_VA_2301 + 0x5B` and the two data
   slots are `TLS_PADDING_VA_2301 + 0x1AA/0x1B2`; `look.address@2301` compares
   the DLL's exported values with `slash_prefix_1207._H2301`.
3. **hub_snowman / chat_notice**: the manifest hook VAs and the marker-table
   slot are cave-placed absolute values; `hub_snowman` now compares `hook_va`
   against the Python `build_table` (which derives from `caves.py`), and the
   chat-notice table slot is the same `rdata_markers` base the oracle uses.
4. **Allocator thunks (found here, fixed 2026-12-23).** The 2301 allocator
   family is:
   - `0x141AE8C60 -> 0x14259D290`: `GetProcessHeap` + `HeapAlloc` (alloc)
   - `0x141AE8C70 -> 0x14259D300`: `GetProcessHeap` + `HeapFree` (dealloc)
   - `0x141AE8C80 -> 0x14259D330`: `GetProcessHeap` + `HeapReAlloc` (realloc)

   the same order as 2103's `0x141AE7E30/E40/E50` (traced to HeapAlloc /
   HeapFree / HeapReAlloc). `styled_chat_1207._2301["ALLOC"]` and
   `chat_notice_1602`'s 2301 `DEALLOC` both held `0x141AE8C80`, so a
   Python-only launch passed alloc/dealloc arguments to HeapReAlloc. Both
   tables now hold `0x141AE8C60` / `0x141AE8C70`; the baked 2301 stub and helper
   hex of chat_notice were re-linked to the dealloc thunk as well (the table
   alone did not change the baked bytes). New guards:
   `styled_chat_format.addresses@2301` compares the DLL's exported
   ALLOC/DEALLOC/REALLOC with the table, `chat_notice.dispatch` compares the
   manifest `dealloc`/`printer`/`table` with the Python table, and the unit
   tests assert the stub/helper call targets equal `DEALLOC` and that the
   allocator triple is three distinct, 0x10-spaced entries.

# 2801 native hook table - chat_notice, hub_potlings, hub_snowman, hub_signs

Target build 2801 (`2026122801`):
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`. Ported from 2301
(`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`).

## Hooks

| mod | hook | 2301 VA | 2801 VA | entry | 2801 original | resume | skip | evidence |
|---|---|---:|---:|---|---:|---:|---:|---|
| chat_notice | `chat_notice.dispatch` | 0x1403d3e31 | **0x14048061b** | jmp | `488b842468010000` (`mov rax,[rsp+0x168]`) | 0x140480623 | 0x140476358 | the 2801 server-message dispatch function `0x140473bf0..0x1404afbb9` (2301 `0x1403ce880..0x1403fef17`); the displaced register is volatile `rax`, so no register is replayed (`PEBBLE_CHAT_NOTICE_SKIP_R13_SLOT = 0x0`) |
| hub_potlings | `hub_potlings.immune` | 0x140ce211f | - | - | - | - | - | retired on 2801 too (`manifest-2801.json` is `[]`, as on 2301) |
| hub_snowman | `hub_snowman.hall_gate` | 0x1427188a0 | **0x143744780** | data pin | zero bytes | - | - | `rdata_markers` `0x1437446f8` + 0x88 (the same slack, bracketed by the strings `TSEUGBP` and `test-guest.json`) |
| hub_snowman | `hub_snowman.rightclick` | 0x14038bd72 | **0x1404322af** | jmp | `e8cca20a01` (`call 0x1414dc580`) | 0x1404322b4 | - | the 2801 actor speech call (2301 `0x140778070`'s twin is `0x1414dc580`) |

Slots the 2801 manifests set (0 or absent = the 2301 constant):

| slot | 2301 | 2801 |
|---|---:|---:|
| `PEBBLE_CHAT_NOTICE_REALM_KIND` | 0xb510 | 0x40d0 |
| `PEBBLE_CHAT_NOTICE_MOB_LEN` | 0x4e0 | 0x4e0 (unchanged) |
| `PEBBLE_CHAT_NOTICE_MSG_CAP` / `MSG_PTR` / `MSG_LEN` | 0x258 / 0x260 / 0x268 | 0x2c8 / 0x2d0 / 0x2d8 |
| `PEBBLE_CHAT_NOTICE_TABLE` / `PRINTER` / `DEALLOC` | 0x142718818 / 0x14032b0a0 / 0x141ae8c70 | 0x1437446f8 / 0x1403c5f60 / 0x14228f840 |
| `PEBBLE_HUB_SNOWMAN_ACTOR_STRIDE` | 0x2f0 | 0x2c8 |
| `PEBBLE_HUB_SNOWMAN_ACTOR_KIND` | 0x2e2 | 0x2ba |
| `PEBBLE_HUB_SNOWMAN_GATE_LIVE` | 0x190 | 0x168 |
| `PEBBLE_HUB_SNOWMAN_GATE_WALK_OFFSET` | 0x2dc | 0x2b4 |

## hub_snowman and hub_signs byte patches

| mod | patch | 2301 VA | 2801 VA | 2801 bytes | evidence |
|---|---|---:|---:|---|---|
| hub_snowman | snowman-immune | 0x14038b582 | **0x140430e2c** | `e88f630701` (`call 0x1414a71c0`) | preceded on 2801 by the bounds check `cmp r14,[rcx+0x19dd0]; imul rcx,r14,0x2c8; add rcx,[rdx+0x19dc8]` |
| hub_snowman | snowman-rightclick-nop | 0x14038bd72 | **0x1404322af** | `e8cca20a01` | resume `0x1404322b4`; actor speech `0x1414dc580` |
| hub_snowman | marker-10, 13, 14, 15 | 0x142718818 / 830 / 838 / 840 | `rdata_markers` `0x1437446f8` + the 2301 row offsets | 8-byte rows | the same 0x140-byte table |
| hub_snowman | snowman-gate | 0x1427188a0 | **0x143744780** | 64-byte gate | `rdata_markers` + 0x88 |
| hub_snowman | snowman-handler | 0x142ed5950 | **0x1437459c8** | 150-byte handler | `rdata_block` `0x143745391` + 0x637 |
| hub_snowman | steer-handler | text_padding + 0xb0 | **0x142dcd580** | 677-byte handler | `text_padding` `0x142dcd4d0` + 0xb0 |
| hub_snowman | rightclick-stub | 0x142ed58f6 | **0x14374596e** | 60-byte stub | `rdata_block` + 0x5dd |
| hub_snowman | immune-stub | 0x142ed5a20 | **0x143745a98** | 37-byte stub | `rdata_block` + 0x707 |
| hub_signs | hall-signs-realm | 0x140c79466 | **0x141c31006** | `48c74610ffffffff` -> `48c7461001000000` | 2801 sign initializer `0x141c30df0..0x141c31242` (2301 `0x140c79300..0x140c795b7`), same prologue and field sequence |
| hub_signs | hall-signs-request | 0x140c7946e | **0x141c31026** | `c7464802000000` -> `c7464800000000` | the request field moved from `[rsi+0x30]` to `[rsi+0x48]`; the 2801 init block has three extra zero stores at `+0x30/+0x38/+0x40` |

hub_snowman client fields, 2301 -> 2801: realm kind `0xb510 -> 0x40d0`, actor
vector / ptr / len `0x18a90/0x18a98/0x18aa0 -> 0x19dc0/0x19dc8/0x19dd0`, player
position `0x19ef4 -> 0x1bc50`; actor constructor `0x140793970 -> 0x1414dda00`.
The actor record has stride `0x2c8` (2301 `0x2f0`) and is shifted by `-0x28`
as a whole (instruction-for-instruction comparison of the two constructors):
kind `0x2e2 -> 0x2ba`, live `0x190 -> 0x168`, walk `0x2dc -> 0x2b4`, id `0x2d8 -> 0x2b0`,
position `0x194 -> 0x16c`, yaw `0x1a0 -> 0x178`, home `0x218 -> 0x1f0`,
steer target `0x230/0x234/0x238 -> 0x208/0x20c/0x210`, timers `0x224/0x228 -> 0x1fc/0x200`,
state `0x2ec -> 0x2c4`.

## Verification (2026-12-31)

- znw tests: hub_snowman 120 tests OK (34 skipped for absent older builds);
  hub_signs 7 tests OK (3 skipped), including the real 2801 exe test.
- `cargo test --release hub_snowman`: 30 passed; `hub_signs`: 7 passed.
- `_re.native_check`: `hub_snowman.rightclick` 42 cases, `hub_snowman.hall_gate` 40 cases
  (2301 and 2801), `chat_notice.dispatch` 260 cases, `hub_potlings.immune` 10 cases: PASS.
- Launcher dry run with only these hooks on 2801: `Verified 137 patches from 19 mod(s)`,
  `native: 2 hooks from 1 mods`; the full run: `Verified 131 patches from 21 mod(s)`,
  `native: 49 hooks from 22 mods`.

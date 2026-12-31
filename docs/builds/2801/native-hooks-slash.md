# 2801 native hook table - slash-prefix family, sprint, hub_portal, look

Target build 2801 (`2026122801`):
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`. Every `original` was read from the
2801 exe at the 2801 VA except `look.command`, whose site is inside the
slash-prefix scan stub written at launch.

## slash-prefix (`manifest/slash_prefix-2801.json`, `src/mods/slash_prefix.rs`)

| hook | 2301 VA | 2801 VA | entry | 2801 original | resume | skip | how found |
|---|---:|---:|---|---:|---:|---:|---|
| `slash_prefix.router` | 0x140078F0B | **0x14008A3AB** | jmp | `4889c64889d7` | 0x14008A3B1 | 0x14008A466 | chat-submit function moved as a block, 2301 `0x140078E70` -> 2801 `0x14008A310` (delta `+0x114A0`, identical pseudocode); skip = the chat path (`lea rax,[rsp+0x1a0]`) |
| `slash_prefix.tick` | 0x14034281F | **0x1403E629D** | jmp | `498b8f489b0100` (`mov rcx,[r15+0x19b48]`) | 0x1403E62A4 | 0x1403E62A4 | drift `not_found`; anchored on the stat sequence `call 0x1403c0040` at `0x1403E6286` then `movss [r15+0x1bcf4],xmm0; movss [r15+0x1bcf8],xmm1` in the sim tick `0x1403D5970..0x140413049` |

Both export `*_2801` names (`PEBBLE_TRAMP_SLASH_PREFIX_ROUTER_2801`,
`PEBBLE_TRAMP_SLASH_PREFIX_TICK_2801`). Rust constants: `ROUTER_*_2801`,
`TICK_*_2801`, `HELPER_DATA_2801 = 0x14372DECC`, `TICK_LAYOUT_2801`, and the
client offsets `0x40D0 / 0x40E0 / 0x40E8 / 0x1BC50 / 0x1BC5C / 0x1BC68 / 0x1BC74 / 0x1BC78`.

## The scan stub layout that `look.command` lives in

The local-command scan stub is written into the `.pdata` cave family at launch;
`look.command` hooks it, so its 2801 site follows from the cave map:

| item | 2801 VA | note |
|---|---:|---|
| local scan (`_LOCAL_SCAN_2801`) | 0x143ACD9D0 | `pdata_padding` (`0x143ACD960`) + 0x70 |
| `look.command` hook | 0x143ACDA2B | scan + 0x5B; `original` `e914000000` (the generated scan bytes) |
| miss router | 0x143ACDA44 | `pdata_padding` + 0xE4 |
| local table | 0x14372DE5C | `rdata_padding`, 7 rows of 16 bytes |
| helper data block | 0x14372DECC | `rdata_padding` + 0x70 |
| chat epilogue (skip) | 0x14008A808 | 2301 `0x140079368` + `0x114A0` |
| send cleanup | 0x14005F673 | 2301 `0x14004d243`'s function |

## sprint (`manifest/sprint-2801.json`, `src/mods/sprint.rs`)

| hook | 2301 VA | 2801 VA | 2801 original | resume | evidence |
|---|---:|---:|---:|---:|---|
| `sprint.speed` | 0x140342808 | **0x1403E6286** | `e8b59dfdff` (`call 0x1403c0040`) | 0x1403E628B | drift `moved`; followed by `movss [r15+0x1bcf4],xmm0; movss [r15+0x1bcf8],xmm1` |
| `sprint.walk` | 0x140078301 | **0x1400897A5** | `f30f10057b25de02` (`movss xmm0,[rip+0x2de257b]`) | 0x1400897AD | constant `0x142e6bd28` = 4.4f; walking function `0x140087f30..0x140089c6f`, client in `rsi` |
| `sprint.fly` | 0x1403489CC | **0x1403E852D** | `f30f100d1b9ba902` (`movss xmm1,[rip+0x2a99b1b]`) | 0x1403E8535 | constant `0x142e82050` = 1/60; client is in `rax` on 2801 (`rdi` on 2301), the handler ignores it |

Slots: forward offset `0x3370 -> 0x10250`, realm kind `0xB510 -> 0x40D0`.

## hub_portal (`manifest/hub_portal-2801.json`, `src/mods/hub_portal.rs`)

| hook | 2301 VA | 2801 VA | 2801 original | resume / skip | evidence |
|---|---:|---:|---:|---:|---|
| `hub_portal.record_a` | 0x1402FB77C | **0x14038CC91** | `c70068616c6c` | 0x14038CC97 | portal-block function `0x140381500..0x14038de29`; len slot `[rsp+0x7a0]`; client slot `[rsp+0x40]`; realm `client+0x40D0` |
| `hub_portal.record_b` | 0x1402F8EE2 | **0x140389D92** | `c70068616c6c` | 0x140389D98 | same function; len slot `[rsp+0x140]` |
| `hub_portal.preview_hall` | 0x140481D83 | **0x140298A14** | `813968616c6c` | 0x140298A1A / 0x140298A20 | function `0x1402987c0..0x140299e1c`; resolver call `0x140257d40` at `0x1402989fc` (the same `0x18` before the compare as on 2301); identical `hall` block |

## look (`manifest/look-2801.json`, `src/mods/look.rs`)

| hook | 2301 VA | 2801 VA | 2801 original | resume | skip |
|---|---:|---:|---:|---:|---|
| `look.command` | 0x14322C45B | **0x143ACDA2B** | `e914000000` | 0x143ACDA30 | 0x14008A808 |

Supporting constants: `EPILOGUE_VA_2801 = 0x14008A808` (the same `movaps` epilogue
block with the frame shifted +0xB0), `PRINTER_VA_2801 = 0x1403C5F60`
(instruction-signature twin of 2301 `0x14032B0A0`, 187 instructions),
`SEND_CLEANUP_VA_2801 = 0x140060380` (twin of the 2301 instruction at
`0x140050317`), TLS slots `0x143D0D1BA` / `0x143D0D1C2` (`tls_padding`
`0x143D0D010` + 0x1AA / + 0x1B2), position `0x1BC50`, yaw `0x1BC74`,
pitch `0x1BC78`. Pre-existing 2301 quirk left untouched:
`SEND_CLEANUP_VA_2301 = 0x140050318` is one byte into the `lea` at `0x140050317`.

## Verification

- `cargo test --release` in the pebble-re native crate: 418 passed at the time of
  the sprint/hub_portal/look port, 21 `slash_prefix` tests.
- `_re/native_checks`: `sprint.speed@2801` (19 cases), `sprint.walk@2801` (11),
  `sprint.fly@2801` (11) PASS; `slash_prefix.router@2801` and `slash_prefix.tick@2801` PASS.
- `native_mods.verify_sites` on the pristine 2801 image passes for the six non-cave
  hooks of sprint and hub_portal; `look.command` can only be checked against the
  stub the plan writes.
- `hub_portal.*@2801` and `look.*@2801` native checks had not been run when the
  agent stopped; they are part of the final check run.

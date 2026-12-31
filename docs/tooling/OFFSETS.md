# Client offsets and re-harvesting

Address map for the clientside mods and the documented RE catalogues, plus the
procedure for re-deriving every anchor after a Pebble update.

> **Current build (since 2026-12-31): 2801 (`2026122801`)** is the default build
> (`DEFAULT_ID = "2801"` in `mods/clientside/src/builds.py`). Its addresses,
> client-field shifts and Hub-mod fields are in
> [`## Build 2801 offsets`](#build-2801-offsets) below; 2301 stays registered and
> fully ported (`--build 2301`).

All addresses in the 1602 baseline sections are **image-base VAs** for build
`2026121602` (`Pebble.exe`, image base `0x140000000`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
45,645,824 bytes). Mod filenames still end `*_1207.py`; per-build tables select the
constants (`BUILDS` / `builds.py`).

ASLR is enabled (`DllCharacteristics = 0x160`: `DYNAMIC_BASE` and
`HIGH_ENTROPY_VA`), so a runtime patch must use the RVA/VA with the loaded image
base, or RIP-relative addressing inside injected stubs. The launcher applies
patches by RVA and verifies original bytes, so the addresses below must be
regenerated whenever the executable changes.

## Build identity and PE layout

Target installed client:
`D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe`.
PE32+ (x86-64), `SizeOfHeaders = 0x400`, `FileAlignment = 0x200`,
`SectionAlignment = 0x1000`, `SizeOfImage = 0x2B8F000`, `CheckSum = 0x2B8933F`.
`cave = VA + VirtualSize`, `spare = SizeOfRawData - VirtualSize`; every spare
region listed below was read and is zero.

The per-build cave map (every stub/cave family with its 1602 and 2001 address)
lives in `mods/clientside/src/caves.py`; [UPDATING.md](UPDATING.md#the-2001-cave-map)
renders the 2001 table. The build registry (SHA-256 -> build id) is
`mods/clientside/src/builds.py`. Builds 1602, 2001, 2103, 2301 and 2801 are
registered, and **2801 is the current default** (`DEFAULT_ID = "2801"`). The 1602 /
2001 / 2103 / 2301 sections below are kept as history; the current build's layout
is [`## Build 2801 offsets`](#build-2801-offsets).

| Section | VA | VirtualSize | RawSize | RawPtr | Cave VA | Spare |
|---|---|---:|---:|---:|---:|---:|
| .text | 0x140001000 | 0x22A2F70 | 0x22A3000 | 0x400 | 0x1422A3F70 | 0x90 |
| .data | 0x1422A4000 | 0x973B0 | 0x97400 | 0x22A3400 | 0x14233B3B0 | 0x50 |
| .rdata | 0x14233C000 | 0x5D45B0 | 0x5D4600 | 0x233A800 | 0x1429105B0 | 0x50 |
| .pdata | 0x142911000 | 0x915CC | 0x91600 | 0x290EE00 | 0x1429A25CC | 0x34 |
| .xdata | 0x1429A3000 | 0x1BB640 | 0x1BB800 | 0x29A0400 | 0x142B5E640 | 0x1C0 |
| .bss | 0x142B5F000 | 0x560 | 0 | 0 | 0x142B5F560 | n/a (mapped zero, no raw data) |
| .idata | 0x142B60000 | 0x525C | 0x5400 | 0x2B5BC00 | 0x142B6525C | 0x1A4 |
| .tls | 0x142B66000 | 0x10 | 0x200 | 0x2B61000 | 0x142B66010 | 0x1F0 |
| .rsrc | 0x142B67000 | 0xE580 | 0xE600 | 0x2B61200 | 0x142B75580 | 0x80 |
| .reloc | 0x142B76000 | 0x18794 | 0x18800 | 0x2B6F800 | 0x142B8E794 | 0x6C |

- Header slack: `0x400 - 0x318 = 0xE8` zero bytes at VA `0x140000318` (the
  historical `/v` stub lives here).
- The file ends at `0x2B88000`, the raw end of `.reloc`. The image maps up to
  RVA `0x2B8F000`, so `0x2B8E800..0x2B8F000` (`cave.reloc_tail`, 0x800 bytes) is
  a **mapped zero tail that is not file-backed**. `pbmod.apply_mods` addresses
  patches there by VA with zero `original` bytes and extends its result for
  `--copy`; memory mode writes the mapped zero tail directly and marks its page
  `PAGE_EXECUTE_READWRITE`. `pbmod.make_copy_loadable` rounds the `.reloc`
  raw size to `FileAlignment` and marks the section executable+writable so
  on-disk patched copies load and run the tail stubs.
- The full stub set does not fit in file-backed caves alone; the mapped tail is
  what makes the 1602 allocation fit. See `cave.reloc_tail`.

## Build 2001 offsets

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001`: `Pebble.exe` 54,460,928 bytes, image base `0x140000000`,
`.pdata` 53,740 functions, `SizeOfImage = 0x33F7000` (1602: 49,617 functions,
`0x2B8F000`). The method was exact-bytes-at-site relocation plus normalized
function fingerprints; no full 2001 decompilation was needed. Full table with
per-row evidence and caveats: [`docs/builds/2001/offsets.md`](../builds/2001/offsets.md).
The chat-submit chain layout and the command-family anchors are in
[`docs/builds/2001/commands-anchors.md`](../builds/2001/commands-anchors.md);
the shared Binary Ninja pack (source map, name pools, key functions) is summarised in
[`docs/builds/2001/analysis-pack.md`](../builds/2001/analysis-pack.md).

### PE layout (2001)

| Section | VA | VirtualSize | RawSize | RawPtr | Cave VA |
|---|---|---:|---:|---:|---:|
| .text | 0x140001000 | 0x25E1110 | 0x25E1200 | 0x400 | 0x1425E2110 |
| .data | 0x1425E3000 | 0x98940 | 0x98A00 | 0x25E1600 | 0x14267B940 |
| .rdata | 0x14267C000 | 0xAC38D0 | 0xAC3A00 | 0x267A000 | 0x14313F8D0 |
| .pdata | 0x143140000 | 0x9D710 | 0x9D800 | 0x313DA00 | 0x1431DD710 |
| .xdata | 0x1431DE000 | 0x1E7B54 | 0x1E7C00 | 0x31DB200 | 0x1433C5B54 |
| .bss | 0x1433C6000 | 0x5C0 | 0x0 | 0x0 | 0x1433C65C0 |
| .idata | 0x1433C7000 | 0x52FC | 0x5400 | 0x33C2E00 | 0x1433CC2FC |
| .tls | 0x1433CD000 | 0x10 | 0x200 | 0x33C8200 | 0x1433CD010 |
| .rsrc | 0x1433CE000 | 0xE580 | 0xE600 | 0x33C8400 | 0x1433DC580 |
| .reloc | 0x1433DD000 | 0x197E0 | 0x19800 | 0x33D6A00 | 0x1433F67E0 |

`SizeOfHeaders = 0x400`, `FileAlignment = 0x200`, `SectionAlignment = 0x1000`,
`CheckSum = 0x33F892A`, `DllCharacteristics = 0x160`. Every section grew except
`.tls` and `.rsrc` (`.text` +0x33E1A0, `.rdata` +0x4EF320).

### Summary of the 66 documented anchors

| status | count |
|---|---:|
| unchanged bytes | 0 |
| moved, same bytes | 4 |
| moved, bytes changed | 36 |
| not found | 26 |

### Relocated anchors (selected, high confidence)

| name | 1602 | 2001 |
|---|---:|---:|
| `dispatcher.entry` | 0x14006CF30 | **0x1403F6350** |
| `chat.formatter` | 0x14071B1A0 | **0x1417E3320** |
| `tp.teleport_routine` | 0x14006F1C0 | **0x14007C050** (the analysis pack proposes 0x14007A310, but .pdata puts that inside the chat-submit function; open disagreement) |
| `god.damage_hook` / resume | 0x1402A2BD0 / 0x1402A2BD6 | **0x140300760 / 0x140300766** |
| `speed.stat_hook` / resume | 0x1402D92A9 / 0x1402D92B1 | **0x14033B86D / 0x14033B876** |
| `slash.mode_apply` | 0x14031E5D0 | **0x140387750** |
| `chat_notice.hook` / resume | 0x140341AA1 / 0x140341AA9 | **0x1403CC65B / 0x1403CC663** (the port's arm; an earlier pass matched 0x1403E7870 / 0x1403E7878, which is the connection-status path with the same instruction shape) |
| `styled_chat.hook` / resume | 0x14031E4A6 / 0x14031E4AB | **0x14038761B / 0x140387620** |
| `hub_snowman.rightclick` hook / callee | 0x14031C544 / 0x140B83E80 | **0x140385652 / 0x140A51E50** (same guard chain; `rcx` = client+0x18C38 actor vector header, `rdx` = actor index, `r8` = out event Vec; callee panics at `snowfolk.rs:778` on index >= len) |
| `summon.hook` | 0x14006D98F | **0x1403F71B6** |
| `time.set_function` | 0x1400E4610 | **0x140102B30** |
| `creative_inventory.function` | 0x1403B70E0 | **0x140462620** (catalogue now 755 entries) |
| `item.registry_init_start` | 0x140BDE4A0 | **0x141A3BAE0** |
| `block.constructor_start` | 0x140814980 | **0x140CE5E10** |
| `test_realm.owner_gate` | 0x14016B790 | **0x14019FFB0** |
| `full_illumination.curve` | 0x1425F6FAB | **0x142E8B186** |

### Client field shifts (complete)

| field | 1602 | 2001 |
|---|---:|---:|
| connection/parser state | 0x8328 | UNKNOWN (the command port reports 0x6B08 from the damage + mode_apply alignments - open disagreement) |
| creative/operator mode | 0xB550 | 0xB354 |
| operator flag | 0xB552 | 0xB357 |
| operator/creative latch | **0xB553** | **0xB358** |
| time permission | 0x8130 | 0x6912 |
| Magic Mirror capability | **0x8568** | **0x6DB8** |
| home mirror state / realm discriminant | **0x8570** | **0x6DC0** |
| test owner | 0x8030 | 0x67F0 |
| fly capability | 0x14DF5 | 0x1A3E9 |
| fly capability 2 | 0x14DF6 | 0x1A3EA |
| spectator flag | 0xB551 | UNKNOWN |
| speed stat (companion +4) | 0x145EC (+0x145F0) | 0x19E38 (+0x19E3C) |
| health | 0x145A4 | 0x19DF0 |
| hurt cooldown | 0x145AC | 0x19DF8 |
| dead | 0x1460C | 0x19E58 |
| fly toggle | 0x1460B | 0x19E57 |
| chat-channel latch | 0xB982 | UNKNOWN |
| pose-motion latch | 0xB94A | UNKNOWN |
| coins | 0x12F68 | 0xD6E8 |
| spawn point (canonical) | 0x1474C / 0x14754 | 0x19EA4 / 0x19EAC |
| spawn point (respawn anchor) | 0x14404 / 0x1440C | 0x19CAC / 0x19CB4 |
| position | 0x14550 | 0x19D9C |
| previous position | 0x1455C | 0x19DA8 |
| velocity | 0x14568 | 0x19DB4 |
| yaw | 0x14574 | 0x19DC0 |
| pitch | 0x14578 | 0x19DC4 |
| online roster ptr / count | 0xAC00 / 0xAC08 | 0xB730 / 0xB738 (cap 0xB728) |
| roster record stride | 0x50 | 0x50 |
| roster name ptr / len (record-relative) | +0x40 / +0x48 | +0x40 / +0x48 (cap +0x38) |
| roster id ptr / len (record-relative) | +0x28 / +0x30 | +0x28 / +0x30 (cap +0x20) |
| dimension directory ptr / count | - | 0xD9B8 / 0xD9C0 (cap 0xD9B0), 0x180-byte records |

The struct was reordered, so these are per-field moves, not one delta. The lower
rows (position through the roster) come from the command port; see
[`docs/builds/2001/commands-anchors.md`](../builds/2001/commands-anchors.md#client-fields-2001-used-by-the-family).


### Client field shifts (2103)

2103 keeps the 2001 struct shape with smaller per-group moves. Every row below
was paired field-by-field between the 2001 and 2103 pseudocode of the same
function (Tarnish decompiles of the player damage/death function and the
chat-submit function), never by assuming one delta:

| field | 2001 | 2103 | evidence |
|---|---:|---:|---|
| realm discriminant (god-mode / hub-speed) | 0x6DC0 | **0x6D00** | same `cmp dword [..],1` block in the damage function, `-0xC0` |
| creative/operator mode (hub-speed) | 0xB354 | **0xB294** | `movzx eax, byte [rbx+..]` at 2001 `0x1403F6906` / 2103 `0x140400666`, same `cmp al,1; jne` block (`-0xC0`) |
| position | 0x19D9C | **0x19D3C** | same expressions in the damage function (`-0x60`) |
| previous position | 0x19DA8 | **0x19D48** | idem |
| velocity | 0x19DB4 | **0x19D54** | idem |
| health | 0x19DF0 | **0x19D90** | same damage subtraction and `< 1` test |
| hurt cooldown | 0x19DF8 | **0x19D98** | same store of `0x3f000000` |
| dead | 0x19E58 | **0x19DF8** | same early `!= 0` return and final `= 1` |
| fly capability | 0x1A3E9 | **0x1A389** | same guard in the damage function (`-0x60`) |
| fly toggle | 0x1A3EA | **0x1A38A** | idem |
| speed stat (companion +4) | 0x19E38 (+0x19E3C) | **0x19DD8 (+0x19DDC)** | same `movss [r15+..],xmm0` / `xmm1` pair after the speed helper (`0x1403434DD`) |
| DeathOrigin position | 0x19648 | **0x195E8** | same record write in the damage function (`-0x60`) |
| DeathOrigin realm len/tag | 0x19658 | **0x195F8** | idem |
| DeathOrigin realm ptr | 0x19660 | **0x19600** | idem |
| current realm tag | 0xEB50 | **0xE780** | same `Option` test before the key conversion |
| current realm key cap/ptr/len | 0xEB68/0xEB70/0xEB78 | **0xE798/0xE7A0/0xE7A8** | the header at 0xE798 is passed to the key conversion; the 2001 doc's cap/ptr/len layout gives the other two (`-0x3D0`) |

The realm discriminant is `0x6D00` on 2103. An earlier entities pass proposed
`0x84B0` as an "unverified candidate" by applying the 1602 value's (`0x8570`)
region shift; that is rejected: the 2001 value was `0x6DC0`, and `0x6D00`
appears in the realm instruction itself (`cmp dword [rbx+0x6D00],1` at
`0x140401D44`, `cmp dword [r15+0x6D00],1` in the chat chain, and the damage
function), matching `0x6DC0` in the 2001 twins.

Chat-family fields (this port; full evidence in
`.opencode-findings/2103/port-chat.md`):

| field | 2001 | 2103 | evidence |
|---|---:|---:|---|
| chat Vec (cap/ptr/len) | 0x19200/08/10 | **0x19108/10/18** | styled-chat append `0x14038E8C0` |
| chat-channel latch | 0xC959 | **0xC969** | `cmp byte [rdi+0xC969],0` at `0x14004F083` |
| connection | 0x6B08 | **0x6A48** | dispatcher `0x140400C64` (same `cmp dword [rax],-1` block) |
| mob container | 0x4C0 | 0x4C0 | spawner caller `0x14013D3DE` |
| mob registry | 0xFBF0 | **0xF820** | same caller |



### Remote players and realms (2001)

This build lays `Vec`-like fields out as **cap, ptr, len** (the destructor frees
`free(ptr, capacity, align)`), so a header at `X` has its pointer at `X+8` and
its length at `X+0x10`. Full evidence:
[`docs/builds/2001/remote-players.md`](../builds/2001/remote-players.md).

| structure | field | offset |
|---|---|---|
| online player roster (`client+0xB728`) | record stride | 0x50 |
| | id header (cap / ptr / len) | +0x20 / +0x28 / +0x30 |
| | name header (cap / ptr / len) | +0x38 / +0x40 / +0x48 |
| dimension directory (`client+0xD9B0`) | record stride | 0x180 |
| | watched-pose Vec (cap / ptr / len) | +0x00 / +0x08 / +0x10 |
| | key header (cap / ptr / len) | +0x18 / +0x20 / +0x28 |
| | name header (cap / ptr / len) | +0x30 / +0x38 / +0x40 |
| | `Vec<u64>` header (cap / ptr / len) | +0x60 / +0x68 / +0x70 |
| | option tag byte | +0x120 |

The remote-player pose entry list (the 1602 `client+0x1180` analogue) is **not
established** for 2001 yet; `.tp <player>` reports it as unavailable on this
build.

### Command-family fields (2001 decompilation)

Established from the 2001 Ghidra/Binary Ninja decompilation during the command
family port (damage/death `0x140300760`, chat submit `0x140079310`).

| field | 1602 | 2001 | evidence |
|---|---:|---:|---|
| position / previous / velocity | 0x14550 / 0x1455C / 0x14568 | 0x19D9C / 0x19DA8 / 0x19DB4 | teleport routine alignment; damage function |
| DeathOrigin record (position) | 0x13E40 | 0x19648 | damage `0x140300760` saves position and realm; cleared to `-2` at `0x1403D1F35` |
| DeathOrigin realm tag/len | 0x13E50 | 0x19658 | same block: `[rbx+0x19658] = rsi_26` (cloned realm length) |
| DeathOrigin realm pointer | 0x13E58 | 0x19660 | same block: `[rbx+0x19660] = var_388` (cloned realm pointer) |
| current realm Option tag | 0x1CC0 | 0xEB50 | `/home` gate `cmp qword [rbx+0xeb50], -1`; damage function drops/resets it |
| current realm key pointer | 0x1CE0 | 0xEB70 | Hall check `*(int*)[param_2+0xeb70] == 'hall'` |
| current realm key length | 0x1CD8 | 0xEB78 | Hall check `[param_2+0xeb78] == 4`; clone helper reads `arg+0x10` |
| health | 0x145A4 | 0x19DF0 | damage function |
| hurt cooldown | 0x145AC | 0x19DF8 | damage entry `movss xmm0,[rsi+0x19df8]` |
| dead flag | 0x1460C | 0x19E58 | damage entry `cmp byte [rcx+0x19e58],0` |
| fly capability / second guard | 0x14DF5 / 0x14DF6 | 0x1A3E9 / 0x1A3EA | damage entry guards |
| online roster pointer / count | 0xAC00 / 0xAC08 | 0xB730 / 0xB738 | `.tpa` handler `0x140104460`; 0x50-byte records, name `+0x40/+0x48` |



### Not found (26 anchors)

The whole chat hook cluster (`slash_hook`, `tp_hook`, `god_hook`, `speed_hook`,
`summon_dot_hook/resume`, `slash_target`, `tp_offline/connected`, `epilogue`),
`friends.panel_flag/gate`, `tick.hook/resume`, `v.send`, `heal.max_health`,
`pose_motion.branch`, `chat_channels.branch`, `styled_chat.color_gate`,
`time.set_permission`, `dispatcher.v_hook/v_connected/v_offline/epilogue/v_done`,
and most 1602 reference writers at `0x14034xxxx`. The chat-submit path was
refactored (in 1602 the `/` test jumps to a slash target that calls the
dispatcher; in 2001 the dispatcher call returns a bool and the `/` test comes
after it). The `.rdata` string tables (`multiplayer`, `death_cause`,
`model_keys`, `mob_rules`) were not found as 16-byte `(ptr,len)` arrays by
pointer voting.

### Disagreements between findings (both values kept)

| thing | one finding | the other finding |
|---|---|---|
| `death_cause` table base | OFFSETS.md: UNKNOWN (no pointer-voting base) | `entities.md`: **0x1427029C8** (exact table decode, 43 entries) |
| `model_keys` table base | OFFSETS.md: UNKNOWN | `entities.md`: **0x14273AD60** (159 entries) |
| `mob_rules` table base | OFFSETS.md: UNKNOWN | `entities.md`: **0x142E59468** (9 entries) |
| `multiplayer` command table | OFFSETS.md: UNKNOWN (no consistent table) | `entities.md`: **0x14276E3F0** (12 entries) |
| mob spawner | OFFSETS.md: `mob.spawn_routine` UNKNOWN | `entities.md`: **0x140ABBF00** (prologue/vector-append match) |
| mob kind getter | OFFSETS.md: UNKNOWN | `entities.md`: **0x140A481F0** |
| `unlock.day_night_creative` | OFFSETS.md: **0x1403F6ECB** (aligned block) | drift.md: 0x1403F6EC5 (k-mer vote 2/10) |
| `unlock.time_weather_permission` | OFFSETS.md: **0x1403F6F02** | drift.md: 0x1403F6F06 |
| `unlock.visit_mirror` | OFFSETS.md: **0x1403F710D** | drift.md: 0x1403F7128 |
| `unlock.local_dispatch_in_test_realm` | OFFSETS.md: **0x1403F6F22** | drift.md: 0x1403F6F28 |
| `time.set_permission` | OFFSETS.md: UNKNOWN | drift.md: 0x14016F0C2 (moved candidate) |
| `god.damage_hook` | OFFSETS.md: **0x140300760** | drift.md: 0x140300750 |
| `tpa.home_mirror_gate` | OFFSETS.md: **0x1403F7FEB** | drift.md: ambiguous (0x1400014EC, ...) |

The drift report's candidates come from normalized byte matching with a k-mer
vote; OFFSETS.md's values come from masked exact patterns or aligned instruction
blocks. Neither is upgraded here: confirm in the 2001 disassembly before
patching.

## Build 2103 offsets

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-21.

Build `2026122103`: `Pebble.exe` 54,910,976 bytes, image base `0x140000000`,
`SizeOfImage = 0x3464000`. The command-chain port re-derived every anchor it
uses; the full sheet is
[`docs/builds/2103/commands-anchors.md`](../builds/2103/commands-anchors.md) and
the cave map is [`docs/builds/2103/caves.md`](../builds/2103/caves.md).

### PE layout (2103)

| Section | VA | VirtualSize | RawSize | RawPtr |
|---|---|---:|---:|---:|
| .text | 0x140001000 | 0x2644970 | 0x2644A00 | 0x400 |
| .data | 0x142646000 | 0x98940 | 0x98A00 | 0x2644E00 |
| .rdata | 0x1426DF000 | 0xAC8890 | 0xAC8A00 | 0x26DD800 |
| .pdata | 0x1431A8000 | 0x9EC40 | 0x9EE00 | 0x31A6200 |
| .xdata | 0x143247000 | 0x1EB868 | 0x1EBA00 | 0x3245000 |
| .bss | 0x143433000 | 0x5E0 | 0 | 0 |
| .idata | 0x143434000 | 0x5318 | 0x5400 | 0x3430A00 |
| .tls | 0x14343A000 | 0x10 | 0x200 | 0x3435E00 |
| .rsrc | 0x14343B000 | 0xE580 | 0xE600 | 0x3436000 |
| .reloc | 0x14344A000 | 0x19990 | 0x19A00 | 0x3444600 |

### Relocated anchors (2103)

| name | 2001 | 2103 |
|---|---:|---:|
| `chat.submit` | 0x140079310 | **0x1400788F0** |
| `chat.main_hook` / resume | 0x14007938D / 0x140079392 | **0x14007896D / 0x140078972** |
| `chat.epilogue` | 0x140079808 | **0x140078DE8** |
| `chat.display` | 0x140079466 | **0x140078A46** |
| `chat.trimmer` | 0x1417E3320 | **0x1414DC850** |
| `chat.printer` | 0x1403243D0 | **0x14032BDB0** |
| `chat.formatter` | 0x1425BF3F0 | **0x142622C60** |
| `dispatcher.entry` | 0x1403F6350 | **0x1404000B0** |
| `slash.mode_apply` | 0x140387750 | **0x14038EC40** |
| `tchat.slash_test` | 0x14004D9AC | **0x14004CE90** |
| `tchat.chain_call` | 0x14004D9BF | **0x14004CEA3** |
| `tchat.plain_chat` | 0x14004DE90 | **0x14004D371** |
| `tchat.cleanup` | 0x14004FF78 | **0x14004F45F** |
| `chat.send_site` | 0x14004FBB5 | **0x14004F083** |
| `speed.stat_hook` / tick | 0x14033B86D / 0x14033B87F | **0x1403434DD / 0x1403434EF** |
| `slash.clearchat_string` | 0x1426ADE31 | **0x142710E39** |

### Command-family client fields (2001 -> 2103)

| field | 2001 | 2103 |
|---|---:|---:|
| position | 0x19D9C | 0x19D3C |
| previous position | 0x19DA8 | 0x19D48 |
| velocity | 0x19DB4 | 0x19D54 |
| yaw | 0x19DC0 | 0x19D60 |
| pitch | 0x19DC4 | 0x19D64 |
| spawn point / z | 0x19EA4 / 0x19EAC | 0x19E44 / 0x19E4C |
| respawn point / z | 0x19CAC / 0x19CB4 | 0x19C4C / 0x19C54 |
| realm discriminant | 0x6DC0 | 0x6D00 |
| coins | 0xD6E8 | 0xD6F8 |
| fly capability (1/2) | 0x1A3E9 / 0x1A3EA | 0x1A389 / 0x1A38A |
| fly toggle | 0x19E57 | 0x19DF7 |

Each field is evidence-backed individually (instruction alignment on `mode_apply`
and the chat-submit chain, or an exact wildcard byte pattern); the struct is not
one uniform shift.

### Hub-mod fields (2001 -> 2103)

| field | 2001 | 2103 | evidence |
|---|---:|---:|---|
| NPC actor vector cap / ptr / len | 0x18C38 / 0x18C40 / 0x18C48 | 0x18868 / 0x18870 / 0x18878 | proximity scan `0x1400F7A24` reads `[rcx+0x18878]` len and `[rcx+0x18870]` ptr, stride 0x2F0 |
| mob container / ptr / len | 0x4C0 / 0x4D8 / 0x4E0 | 0x4C0 / 0x4D8 / 0x4E0 | the client's own drop `0x1405AB841` reads `[client+0x420]` (2001 `0x1405A1F71`) |
| mob registry | 0xFBF0 | 0xF820 | `add rdx,0xf820` in `0x1400E6640` (2001 `0x1400E67F0`: `add rdx,0xfbf0`) |

### Hub-mod anchors (2103)

| anchor | 2001 | 2103 |
|---|---:|---:|
| NPC actor constructor | 0x140A52350 | 0x140798900 |
| actor-hit (damage) | 0x140A48730 | 0x14077D030 |
| actor speech (right-click) | 0x140A51E50 | 0x140797430 |
| mob spawner | 0x140ABBF00 | 0x140B8D950 |
| mob record destructor | 0x14060F7F0 | 0x140618CA0 |
| damage function | 0x140300760 | 0x1403079B0 |
| snowman immune hook | 0x140384E62 | 0x14038C352 |
| snowman right-click hook | 0x140385652 | 0x14038CB42 |
| Hall sign-sync stores | 0x140926376 / 0x14092637E | 0x140E37686 / 0x140E3768E |

The 0x360 mob record keeps its 2001 field offsets (mob kind +0x356,
y/z +0x1D4/+0x1D8, id +0x338). The 0x2F0 NPC actor record keeps its STRIDE
and some tail bytes (kind +0x2E2, walk +0x2DC), but on 2103 its fields moved
inside the record (`docs/builds/2103/mob-ai-snowfolk.md`): physics position
+0x1EC/+0x1F4, velocity +0x204/+0x20C, vertical +0x208, yaw +0x210/+0x214,
home +0x218/+0x220, state +0x2EC. The 1602/2001 position +0x194 and yaw +0x1A0
are the 2103 anchor / look fields instead, and +0x190 is a constructor-zeroed
dword the 2103 AI does not read.

## Build 2301 offsets

> Derived from the 2301 exe SHA-256 `ec7ed143...`, 2026-12-23.

Build `2026122301`: `Pebble.exe` 54,808,064 bytes, image base `0x140000000`,
`SizeOfImage = 0x344B000`, PE timestamp 1798014926 (2026-12-23 08:35:26 UTC).
The cave map is [`docs/builds/2301/caves.md`](../builds/2301/caves.md) and the
port table [`docs/builds/2301/pins.md`](../builds/2301/pins.md).

### PE layout (2301)

| Section | VA | VirtualSize | RawSize | RawPtr |
|---|---|---|---:|---:|---:|
| .text | 0x140001000 | 0x2625950 | 0x2625A00 | 0x400 |
| .data | 0x142627000 | 0x98940 | 0x98A00 | 0x2625E00 |
| .rdata | 0x1426C0000 | 0xACC810 | 0xACCA00 | 0x26BE800 |
| .pdata | 0x14318D000 | 0x9F390 | 0x9F400 | 0x318B200 |
| .xdata | 0x14322D000 | 0x1ECEB8 | 0x1ED000 | 0x322A600 |
| .bss | 0x14341A000 | 0x5E0 | 0 | 0 |
| .idata | 0x14341B000 | 0x52FC | 0x5400 | 0x3417600 |
| .tls | 0x143421000 | 0x10 | 0x200 | 0x341CA00 |
| .rsrc | 0x143422000 | 0xE580 | 0xE600 | 0x341CC00 |
| .reloc | 0x143431000 | 0x19AF0 | 0x19C00 | 0x342B200 |

### Relocated anchors (2301)

| name | 2103 | 2301 | how |
|---|---:|---:|---|
| `chat.submit` | 0x1400788F0 | **0x140078E70** | normalized match (+0x580) |
| `chat.main_hook` / resume | 0x14007896D / 0x140078972 | **0x140078EED / 0x140078EF2** | call target at the hook |
| `chat.epilogue` | 0x140078DE8 | **0x140079368** | je target at the hook |
| `chat.trimmer` | 0x1414DC850 | **0x140B96480** | call target at the hook |
| `chat.printer` | 0x14032BDB0 | **0x14032B0A0** | identical prologue |
| `dispatcher.entry` | 0x1404000B0 | **0x1403FF380** | unique normalized match |
| `slash.mode_apply` | 0x14038EC40 | **0x14038DE80** | identical prologue |
| `tchat.slash_test` | 0x14004CE90 | **0x14004D230** | normalized match (+0x3A0) |
| `tchat.chain_call` | 0x14004CEA3 | **0x14004D243** | normalized match |
| `tchat.plain_chat` | 0x14004D371 | **0x14004D711** | +0x3A0 |
| `tchat.cleanup` | 0x14004F45F | **0x14004F7FF** | +0x3A0 |
| `chat.send_site` | 0x14004F083 | **0x14004F423** | +0x3A0 |
| `speed.stat_hook` / tick | 0x1403434DD / 0x1403434EF | **0x14034280D / 0x14034281F** | anchored instruction sequence |
| `slash.clearchat_string` | 0x142710E39 | **0x1426F2339** | string anchor |
| `tp.teleport_routine` | 0x14007B640 | **0x14007BBC0** | identical prologue |
| `summon.spawn` | 0x140B8D950 | **0x140AEB110** | identical prologue |
| `summon.send` | 0x1407A1AF0 | **0x14079E380** | identical prologue |

### Client field shifts (2103 -> 2301)

The struct grew again and its blocks moved by different amounts. Each row was
proven at its own instruction; never carry one delta to another block.

| field | 2103 | 2301 | evidence |
|---|---:|---:|---|
| player block (position) | 0x19D3C | **0x19EF4** | +0x1B8; `movss xmm7,[rcx+0x19EFC]` in the pose builder, hub tick sequence |
| previous position | 0x19D48 | **0x19F00** | +0x1B8 (same block) |
| velocity | 0x19D54 | **0x19F0C** | +0x1B8 (same block) |
| yaw | 0x19D60 | **0x19F18** | `movss xmm8,[rcx+0x19F18]` |
| pitch | 0x19D64 | **0x19F1C** | +0x1B8 (same block) |
| speed stat pair | 0x19DD8 / 0x19DDC | **0x19F90 / 0x19F94** | `movss [r15+0x19F90],xmm0` / `xmm1` after the speed helper |
| health | 0x19D90 | **0x19F48** | `sub dword [rsi+0x19F48],ebp` @ 0x140308DF7 |
| hurt cooldown | 0x19D98 | **0x19F50** | `movss xmm0,[rsi+0x19F50]` @ 0x1403069C1 |
| dead | 0x19DF8 | **0x19FB0** | `cmp byte [rcx+0x19FB0],0` @ 0x1403069B4 |
| DeathOrigin position | 0x195E8 | **0x197A0** | `lea rdi,[rbx+0x197A0]` @ 0x140309A51 |
| DeathOrigin realm len / ptr | 0x195F8 / 0x19600 | **0x197B0 / 0x197B8** | `mov rdx,[rbx+0x197B0]`, `movups [rbx+0x197B8],xmm0` |
| current realm Option tag | 0xE780 | **0x29E0** | `cmp qword [rsi+0x29E0],-1` @ 0x1403099DE |
| current realm key ptr / len | 0xE7A0 / 0xE7A8 | **0x2A00 / 0x2A08** | `mov rax,[rcx+0x2A00]` @ 0x140043A4A |
| chat Vec cap / ptr / len | 0x19108 / 0x19110 / 0x19118 | **0x192C0 / 0x192C8 / 0x192D0** | `add rcx,[r14+0x192C8]` @ 0x14038DD34 |
| fly capability / toggle | 0x1A389 / 0x1A38A | **0x1A541 / 0x1A542** | `cmp byte [rsi+0x1A541],0` @ 0x1403069F9 |
| mirror capability (`.tpa`, /visit, friends) | 0x6CF8 | **0xB508** | +0x4810; `cmp byte [rbx+0xB508],0` @ 0x140400136, unique masked hits |
| home mirror state / realm discriminant | 0x6D00 | **0xB510** | `cmp dword [rbx+0xB510],1` @ 0x140401014 |
| test owner byte / ptr / latch | 0x6730 / 0x6728 / 0x6735 | **0xAF40 / 0xAF38 / 0xAF45** | `cmp byte [rcx+0xAF40],1` @ 0x1401A2969 |
| creative/operator mode | 0xB294 | **0xFB9C** | +0x4908; `movzx eax,[rbx+0xFB9C]` @ 0x1403FF936 |
| creative latch | 0xB295 | **0xFB9D** | `cmp byte [rdx+0xFB9D],1` |
| operator flag | 0xB297 | **0xFB9F** | `cmp byte [rbx+0xFB9F],0` @ 0x1403FF941 |
| creative extra | 0xB298 | **0xFBA0** | `cmp byte [rdx+0xFBA0],0` |
| time permission | 0x6852 | **0xB062** | `cmp byte [rbx+0xB062],1` @ 0x1403FFF2B |
| connection object | 0x6A48 | **0xB258** | `lea rax,[rdx+0xB258]` @ 0x14046C7E2 |
| creative gate 4 field | 0xBFA8 | **0x108E0** | `cmp byte [rdx+0x108E0],0` |
| creative gate 5 field | 0x6F28 | **0xB768** | `mov rax,[rdx+0xB768]` |
| creative gate 6 field | 0x6EE8 | **0xB728** | `mov rax,[rdx+0xB728]` |
| creative gate 7 field | 0x6F08 | **0xB748** | `mov rax,[rdx+0xB748]` |
| creative gate 14 field | 0x6EE0 | **0xB720** | `cmp byte [rdx+0xB720],1` |
| creative gate 15 field | 0x4AF8 | **0x92D8** | `cmp byte [rdx+0x92D8],0` |
| pose-motion latch | 0xC69A | **0x10FD2** | `cmp byte [rcx+0x10FD2],0` in the pose builder (+0x4938) |
| chat-channel latch | 0xC969 | **0x112A2** | `cmp byte [rdi+0x112A2],0` @ 0x14004F423 (+0x4938) |
| spawn point / z | 0x19E44 / 0x19E4C | **0x19FFC / 0x1A004** | +0x1B8 (player block) |
| respawn point / z | 0x19C4C / 0x19C54 | **0x19E04 / 0x19E0C** | +0x1B8 (player block) |
| fly toggle byte | 0x19DF7 | **0x19FAF** | +0x1B8 (player block) |
| coins | 0xD6F8 | **0x1958** | same 0xD6F0-block shift +0x4260 |
| realm key ptr / len | 0x6D10 / 0x6D18 | **0xB520 / 0xB528** | `cmp dword [rsi+0xB510],-1; lea rcx,[rsi+0xB510] ... [rsi+0xB520]` |
| mob container / ptr / len | 0x4C0 / 0x4D8 / 0x4E0 | **0x4C0 / 0x4D8 / 0x4E0** | unchanged at the mob spawner/drop callsite |
| mob registry | 0xF820 | **0x3A80** | `lea rdx,[rbx+0x3A80]` passed to the spawner and to 0x1419256B0 (2103 0xF820 / 0x141A4DA10); below the container, re-check when summon is exercised |
| critter collection | 0x186E8 | **0x18910** | `cmp byte [r9+0x1A541],0; jne; lea rcx,[r9+0x18910]` (2103 `[r9+0x186E8]`) |

Open (not yet proven): the 2301 ClientMessage `Ping` discriminant (inherited
0x69) and the `hub-speed`/`hub-night-vision` state words in `.bss` (cave, pending
the runtime audit).

### Hub-mod fields (2103 -> 2301)

| field | 2103 | 2301 | evidence |
|---|---:|---:|---|
| mob container / ptr / len | 0x4C0 / 0x4D8 / 0x4E0 | OPEN | pending the hub-mod port |
| mob registry | 0xF820 | OPEN | pending the hub-mod port |
| NPC actor vector | 0x18868/70/78 | OPEN | not read by the current mod roster |

## Build 2801 offsets

> Derived from the 2801 exe SHA-256 `bd189af2...`, 2026-12-31. **2801 is the
> default build since 2026-12-31** (`DEFAULT_ID = "2801"` in
> `mods/clientside/src/builds.py`); 2301 stays registered and fully ported
> (`--build 2301`).

Build `2026122801`: `Pebble.exe` 64,183,808 bytes, image base `0x140000000`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
PE timestamp 1798602158 (2026-12-30 03:42:38 UTC). A plain launch takes the
updater copy
`C:\Users\User\AppData\Roaming\Pebble\updates\2026122801\Pebble\Pebble.exe`
(working copy
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`;
release zip `C:\Users\User\Downloads\Pebble-Windows-x64_2026122801.zip`).

Sources: the cave map [`docs/builds/2801/caves.md`](../builds/2801/caves.md), the
2301 -> 2801 displacement audit
[`docs/builds/2801/offsets.md`](../builds/2801/offsets.md) (`_re/offset_drift.py`,
20,402 aligned function pairs, 3,499,454 instructions, 4,388 distinct old
displacements; JSON `_re/offset_drift_2801.json`), the ladder record
[`docs/builds/2801/verification.md`](../builds/2801/verification.md), and the
per-group pin / hook / constant tables `docs/builds/2801/pins-*.md`,
`native-hooks-*.md` and `native-constants-*.md`. Every 2801 address below is
quoted from those files with its evidence.

### PE layout (2801)

From [`docs/builds/2801/caves.md`](../builds/2801/caves.md) ("Section spares of
the 2801 image", lines 45-57). `SizeOfImage = 0x3D3C000` (last section `.reloc`
at `0x143D1D000` + VirtualSize `0x1E61C`, page-aligned end `0x143D3C000`),
`SizeOfHeaders = 0x400`, PE timestamp 1798602158 (2026-12-30 03:42:38 UTC).

| Section | VA | VirtualSize | RawSize | spare / notes |
|---|---:|---:|---:|---|
| `.headers` | `0x140000318` (slack) | - | - | `0xE8` spare; `0x140000318..0x140000400`, SizeOfHeaders `0x400` |
| `.text` | `0x140001000` | `0x2DCC4D0` | `0x2DCC600` | `0x130 + 0xA00` tail; zero run `0x142DCD4D0..0x142DCE000` (`0xB30`) |
| `.data` | `0x142DCE000` | `0x9A770` | `0x9A800` | `0x90 + 0x800` tail; zero run `0x142E68761..0x142E69000` |
| `.rdata` | `0x142E69000` | `0xBAFFD0` | `0xBB0000` | `0x30`; raw end = mapped end `0x143A19000`; many zero runs |
| `.pdata` | `0x143A19000` | `0xB4960` | `0xB4A00` | `0xA0 + 0x600` tail; zero run starts at `0x143ACD960` |
| `.xdata` | `0x143ACE000` | `0x237DE4` | `0x237E00` | `0x1C + 0x200` tail; zero run `0x143D05DE1..0x143D06000` |
| `.bss` | `0x143D06000` | `0x640` | `0` | page `0x1000`; mapped zero, no raw data |
| `.idata` | `0x143D07000` | `0x52FC` | `0x5400` | `0x104 + 0xC00` tail; zero run `0x143D0C2FA..0x143D0D000` |
| `.tls` | `0x143D0D000` | `0x10` | `0x200` | `0x1F0`; zero run covers the whole page |
| `.rsrc` | `0x143D0E000` | `0xE580` | `0xE600` | `0x80`; zero run continues to page end (`0xA80`) |
| `.reloc` | `0x143D1D000` | `0x1E61C` | `0x1E800` | `0x1E4 + 0x800` tail; zero run starts at `0x143D3B61C` |

The 23 cave families and their runtime audit (23 of 23 families read zero) are in
[`docs/builds/2801/caves.md`](../builds/2801/caves.md),
[`docs/builds/2801/cave-audit.md`](../builds/2801/cave-audit.md) and
[`docs/builds/2801/cave-audit-pass1.md`](../builds/2801/cave-audit-pass1.md).

### Relocated anchors (2801)

Every row is 2301 VA -> 2801 VA with the evidence line quoted. The common chat
block moved by `+0x114A0` (`docs/builds/2801/verification.md:54`, "chat-submit
function `0x140078E70 -> 0x14008A310` (+0x114A0 as a block)"); other blocks moved
by different amounts.

| anchor | 2301 VA | 2801 VA | evidence |
|---|---:|---:|---|
| chat-submit function | `0x140078E70` | **`0x14008A310`** (range `0x14008A310..0x14008CA0D`, frame `0x5E8 -> 0x698`) | `docs/builds/2801/verification.md:54` "chat-submit function `0x140078E70 -> 0x14008A310` (+0x114A0 as a block)"; `docs/builds/2801/pins-chat-b.md:50` "0x14008A310..0x14008CA0D (`sub_14008a310`, chat-submit)" and "frame `sub rsp,0x698` (2301 `0x5E8`)" |
| chat text String slot / argument store | `[rsp+0x190]` / `[rsp+0x3c0]` | **`[rsp+0x1a0]` / `[rsp+0x420]`** | `docs/builds/2801/verification.md:55-56` "the text String slot `[rsp+0x190] -> [rsp+0x1a0]`, the argument store `[rsp+0x3c0] -> [rsp+0x420]`" |
| chat.epilogue | `0x140079368` | **`0x14008A808`** | `docs/builds/2801/pins-slash.md:74` "`EPILOGUE` \| 0x14008a808 \| 2301 `0x140079368`"; `docs/builds/2801/native-hooks-chat.md:44` "`0x14008a808 movaps xmm6,[rsp+0x5f0]`; `+0x114A0` from 2301" |
| slash-prefix `HOOK` | `0x140078EED` | **`0x14008A38D`** | `docs/builds/2801/pins-slash.md:54` "`e80e1da801` (`call 0x141b0c0a0`)"; `docs/builds/2801/pins-slash.md:65` "`HOOK` \| 0x14008a38d \| `e80e1da801` (`call 0x141b0c0a0` = TRIM)" |
| chat.trimmer (that call's target) | `0x140B96480` | **`0x141B0C0A0`** | 2301 `docs/tooling/OFFSETS.md:418` "`chat.trimmer` \| 0x1414DC850 \| **0x140B96480** \| call target at the hook"; 2801 `docs/builds/2801/pins-slash.md:54` "`e80e1da801` (`call 0x141b0c0a0`)" |
| slash-prefix `RESUME` | - | **`0x14008A392`** | `docs/builds/2801/pins-slash.md:66` "`RESUME` \| 0x14008a392" |
| slash-prefix `REPLACE_HOOK` / `slash_prefix.router` / slash-we-replace-hook | `0x140078F0B` | **`0x14008A3AB`** | `docs/builds/2801/pins-slash.md:39` "`4889c64889d7` \| chat-submit"; `docs/builds/2801/native-hooks-slash.md:14` "`slash_prefix.router` \| 0x140078F0B \| **0x14008A3AB** \| jmp \| `4889c64889d7`" |
| slash-prefix `REPLACE_RESUME` | - | **`0x14008A3B1`** | `docs/builds/2801/pins-slash.md:68` "`REPLACE_RESUME` \| 0x14008a3b1" |
| tp_command.chat hook | `0x140078F02` | **`0x14008A3A2`** | `docs/builds/2801/pins-chat.md:72` "original `4885d20f845d040000`; patch `e919bb800390909090` (9 bytes)" |
| back_command.chat hook | `0x140078F1F` | **`0x14008A3BF`** | `docs/builds/2801/pins-chat.md:81` "original `84c00f8541040000`; patch `e9afa19203909090` (8 bytes)" |
| god_mode.chat hook | `0x140078FC6` | **`0x14008A466`** | `docs/builds/2801/pins-chat-b.md:50` "`488d8424a0010000` (`lea rax,[rsp+0x1a0]`)" |
| god_mode.chat resume | - | **`0x14008A46E`** | `docs/builds/2801/pins-chat-b.md:50` "`0x14008a46e mov [rsp+0x420],rax`" |
| hub_speed.chat hook | `0x140078F1A` | **`0x14008A3BA`** | `docs/builds/2801/pins-znw-style.md:39` "`e8615c4200` (`call 0x1404B0020`)" |
| dispatcher.entry / dispatch-decline-hook | `0x1403FF380` | **`0x1404B0020`** (range `0x1404B0020..0x1404B35A9`) | `docs/builds/2801/pins-slash.md:36` "`415741564155` \| `0x1404b0020..0x1404b35a9`"; `docs/builds/2801/pins-slash.md:69` "`DISPATCHER` \| 0x1404b0020 \| the call is at `0x14008a3ba`" |
| dispatcher replay | - | **`0x1404B0026`** | `docs/builds/2801/pins-slash.md:70` "`DISPATCH_REPLAY` \| 0x1404b0026" |
| routing function | `0x140049BB0..0x1400540D4` | **`0x140056BE0..0x1400655C8`** | `docs/builds/2801/pins-slash.md:79` "Routing function, 2301 `0x140049bb0..0x1400540d4` -> 2801 `0x140056be0..0x1400655c8`:" |
| `ROUTE_HOOK` / chat-route-hook | `0x14004D230` | **`0x14005A964`** | `docs/builds/2801/pins-slash.md:30` "`41803c242f0f8572020000` \| routing function `0x140056be0..0x1400655c8`"; `docs/builds/2801/pins-slash.md:83` "the text pointer is in `r12` (2301 `r14`)" |
| `ROUTE_COMMAND` | - | **`0x14005A96F`** | `docs/builds/2801/pins-slash.md:84` "`hook + 0xB` (the `cmp` is one byte longer than on 2301)" |
| `ROUTE_CHAT` | - | **`0x14005ABE1`** | `docs/builds/2801/pins-slash.md:85` "`ROUTE_CHAT` \| 0x14005abe1" |
| `DECLINE_CALL_HOOK` / decline-call-hook | `0x14004D243` | **`0x14005A978`** | `docs/builds/2801/pins-slash.md:34` "`e893f90200` \| routing function"; `docs/builds/2801/pins-slash.md:86` "`e893f90200` (`call 0x14008a310`)" |
| `SEND_HOOK` / `SEND_RESUME` | - | **`0x14005F3C9` / `0x14005F3D0`** | `docs/builds/2801/pins-slash.md:87-88` "`80bf98e3000000` (`cmp byte [rdi+0xe398],0`)" / "`SEND_RESUME` \| 0x14005f3d0" |
| `DECLINE_CLEANUP` / `SEND_CLEANUP` | - | **`0x14005F673`** | `docs/builds/2801/pins-slash.md:89` "`DECLINE_CLEANUP` / `SEND_CLEANUP` \| 0x14005f673" |
| chat-channels send branch | `0x14004F42A` | **`0x14005F3D0`** | `docs/builds/2801/pins-slash.md:55` "`0f84ec340000` \| routing function" |
| chat.printer | `0x14032B0A0` | **`0x1403C5F60`** | `docs/builds/2801/pins-slash.md:75` "`PRINTER` \| 0x1403c5f60 \| 2301 `0x14032b0a0`"; `docs/builds/2801/native-hooks-chat.md:43` "2301/2801 chat-submit both call it; `chat_printer_2801.c`" |
| slash.mode_apply | `0x14038DE80` | **`0x140434600`** | `docs/builds/2801/pins-slash.md:76` "`MODE_APPLY` \| 0x140434600"; 2301 `docs/tooling/OFFSETS.md:421` "identical prologue" |
| slash.clearchat_string | `0x1426F2339` | **`0x142EA29D9`** | `docs/builds/2801/pins-slash.md:77` "`CLEARCHAT_STR` \| 0x142ea29d9"; 2301 `docs/tooling/OFFSETS.md:428` "string anchor" |
| allocator thunks (alloc / dealloc / realloc) | `0x141AE8C60` / `0x141AE8C70` / `0x141AE8C80` | **`0x14228F830` / `0x14228F840` / `0x14228F850`** | `docs/builds/2801/verification.md:66-67` "allocator thunks `0x141AE8C60/C70/C80 -> 0x14228F830/840/850`, printer `0x14032B0A0 -> 0x1403C5F60`, dealloc `0x141AE8C70 -> 0x14228F840`" |
| allocator thunk targets (alloc / dealloc / realloc) | - | **`0x142D43E10` / `0x142D43E80` / `0x142D43EB0`** | `docs/builds/2801/pins-styled.md:49-51` "`0x14228f830 -> 0x142d43e10` / `0x14228f840 -> 0x142d43e80` / `0x14228f850 -> 0x142d43eb0`" |
| god_mode.damage / damage-death function | `0x140306950` | **`0x1403AA330`** (range `0x1403AA330..0x1403ACB86`, frame `0x3E8 -> 0x2D8`, resume `0x1403AA336`) | `docs/builds/2801/pins-chat-b.md:51` "0x1403AA330..0x1403ACB86 (0x2856) `sub_1403aa330`"; `docs/builds/2801/pins-chat.md:140` "damage function frame \| 0x3E8 \| 0x2D8 \| `0x1403aa33c sub rsp,0x2d8`" |
| heal.max_health getter | `0x1400E93F0` | **`0x1401084A0`** | `docs/builds/2801/native-hooks-chat.md:46` "`MAX_HEALTH_VA_2801`; `max_health_candidate_2801.c`; same prologue shape and `sub rsp,0x128` frame" |
| tp.teleport_routine | `0x14007BBC0` | **`0x14008D080`** | `docs/builds/2801/native-hooks-chat.md:45` "`tp_command.rs` `TELEPORT_VA_2801`; `teleport_2801.c`" |
| shared handler router / local-command-router | `0x143419F38` | **`0x143D05E64`** (`xdata_padding` `0x143D05DE4` + 0x80) | `docs/builds/2801/pins-chat.md:86-88` "`_SHARED_ROUTER_2801 = 0x143D05E64` (`slash_prefix_1207._H2801["SHARED_ROUTER_ADDRESS"]`, `xdata_padding` 0x143D05DE4 + 0x80)"; `docs/builds/2801/native-hooks-chat.md:48` |
| slash main stub | `0x143419EB8` | **`0x143D05DE4`** | `docs/builds/2801/pins-slash.md:18` "`xdata_padding` +0" |
| chat-route-stub | `0x143419F52` | **`0x143D05E7E`** | `docs/builds/2801/pins-slash.md:29` "`xdata_padding` +0x9a" |
| local-command-scan | `0x14322C400` | **`0x143ACD9D0`** | `docs/builds/2801/pins-slash.md:26` "`pdata_padding` +0x70" |
| local-miss-router | `0x14322C474` | **`0x143ACDA44`** | `docs/builds/2801/pins-slash.md:27` "`pdata_padding` +0xe4" |
| look.command hook | `0x14322C45B` | **`0x143ACDA2B`** | `docs/builds/2801/native-hooks-slash.md:59` "`look.command` \| 0x14322C45B \| **0x143ACDA2B** \| `e914000000` \| 0x143ACDA30" |
| local table (`LOCAL_TABLE_ADDRESS`) | `0x142E392B4` | **`0x14372DE5C`** | 2301 `docs/builds/2301/pins.md:105` "cave slot `rdata_padding` 0x142e392b4 + 0x50"; 2801 `docs/builds/2801/pins-styled.md:90` "`LOCAL_TABLE_ADDRESS 0x14372de5c`" |
| helper data block | `0x142E39324` | **`0x14372DECC`** | `docs/builds/2801/native-hooks-slash.md:33` "`rdata_padding` + 0x70" |
| sim tick (fixed-step) | entry `0x14032FCF0` | **`0x1403D5970..0x140413049`** | `docs/builds/2801/native-hooks-znw-style.md:31` "`0x1403D5970..0x140413049` (fixed-step simulation tick)" and "`superflat_plain.quiet_tick` \| 0x14032FCF0"; `docs/builds/2801/pins-slash.md:53` "sim tick `0x1403d5970..0x140413049`" |
| slash_prefix.tick hook | `0x14034281F` | **`0x1403E629D`** | `docs/builds/2801/pins-slash.md:53` "`498b8f489b0100` \| sim tick `0x1403d5970..0x140413049`"; `docs/builds/2801/native-hooks-slash.md:15` "`498b8f489b0100` (`mov rcx,[r15+0x19b48]`)" |
| hub_speed.stat hook | `0x14034280D` | **`0x1403E628B`** | `docs/builds/2801/pins-znw-style.md:40` "`f3410f1187f4bc0100` (`movss [r15+0x1BCF4],xmm0`)" |
| hub_night_vision.hall_effect hook | `0x140342816` | **`0x1403E6294`** | `docs/builds/2801/pins-znw-style.md:35` "`f3410f118ff8bc0100` (`movss [r15+0x1BCF8],xmm1`)" |
| sprint.speed | `0x140342808` | **`0x1403E6286`** | `docs/builds/2801/native-hooks-slash.md:41` "`e8b59dfdff` (`call 0x1403c0040`)" |
| sprint.walk | `0x140078301` | **`0x1400897A5`** | `docs/builds/2801/native-hooks-slash.md:42` "`f30f10057b25de02` (`movss xmm0,[rip+0x2de257b]`)" |
| sprint.fly | `0x1403489CC` | **`0x1403E852D`** | `docs/builds/2801/native-hooks-slash.md:43` "`f30f100d1b9ba902` (`movss xmm1,[rip+0x2a99b1b]`)" |
| player update function | `0x140377330..0x14037C6A2` | **`0x14041A820..0x14041FEC8`** | `docs/builds/2801/native-hooks-native-b.md:24` "0x14041a820..0x14041fec8 (player update; 2301 0x140377330..0x14037c6a2)"; `docs/builds/2801/native-hooks-znw-flat.md:30` "player-update function entry `0x14041a820..0x14041fec8`" |
| intro_skip.escape hook | `0x14037A7C4` | **`0x14041CCD7`** | `docs/builds/2801/native-hooks-native-b.md:24` "hook `498b47104885c0` = `mov rax,[r15+0x10]; test rax,rax`" |
| instant_pickup.mine_ground_item hook | `0x1401B0808` | **`0x1402075D2`** | `docs/builds/2801/native-hooks-native-b.md:23` "`488d8e10100000` (`lea rcx,[rsi+0x1010]`, 7 bytes)" |
| instant_pickup.pickup_fn | `0x1402EE0F0` | **`0x14037CAF0`** | `docs/builds/2801/native-constants-native-b.md:19` "same 0x8f1-byte function as 2301 `sub_1402ee0f0`" |
| summon.send / queue | `0x14079E380` | **`0x141514A50`** | `docs/builds/2801/native-constants-native-b.md:17` "2801 exe `e86fd43001` at `0x1402075dc`"; `docs/builds/2801/pins-styled.md:73` "send/queue `0x141514a50`" |
| mob spawner | `0x140AEB110` | **`0x1411BAC70`** | `docs/builds/2801/pins-znw-markers-a.md:44` "mob spawner / record drop \| 0x140aeb110 / 0x14061e7f0 \| 0x1411bac70 / 0x140774a00"; `docs/builds/2801/pins-styled.md:70` "mob spawner `0x1411bac70`" |
| mob record drop | `0x14061E7F0` | **`0x140774A00`** | `docs/builds/2801/pins-znw-markers-a.md:44` "mob spawner / record drop \| 0x140aeb110 / 0x14061e7f0 \| 0x1411bac70 / 0x140774a00" |
| critter spawner | - | **`0x14213D410`** | `docs/builds/2801/pins-styled.md:74` "critter spawner `0x14213d410`" |
| actor speech | `0x140778070` | **`0x1414DC580`** | `docs/builds/2801/native-hooks-znw-markers.md:16` "the 2801 actor speech call (2301 `0x140778070`'s twin is `0x1414dc580`)" |
| actor constructor | `0x140793970` | **`0x1414DDA00`** | `docs/builds/2801/native-hooks-znw-markers.md:48` "actor constructor `0x140793970 -> 0x1414dda00`" |
| hub_snowman.hall_gate data pin | `0x1427188A0` | **`0x143744780`** | `docs/builds/2801/native-hooks-znw-markers.md:15` "`rdata_markers` `0x1437446f8` + 0x88" |
| hub_snowman.rightclick hook | `0x14038BD72` | **`0x1404322AF`** | `docs/builds/2801/native-hooks-znw-markers.md:16` "`e8cca20a01` (`call 0x1414dc580`) \| 0x1404322B4" |
| hub_snowman.immune hook | `0x14038B582` | **`0x140430E2C`** | `docs/builds/2801/native-hooks-znw-markers.md:35` "`e88f630701` (`call 0x1414a71c0`)" |
| hub_snowman.handler | `0x142ED5950` | **`0x1437459C8`** | `docs/builds/2801/native-hooks-znw-markers.md:39` "`rdata_block` `0x143745391` + 0x637" |
| hub_snowman.steer-handler | text_padding + 0xB0 | **`0x142DCD580`** | `docs/builds/2801/native-hooks-znw-markers.md:40` "`text_padding` `0x142dcd4d0` + 0xb0" |
| hub_snowman.rightclick-stub | `0x142ED58F6` | **`0x14374596E`** | `docs/builds/2801/native-hooks-znw-markers.md:41` "`rdata_block` + 0x5dd" |
| hub_snowman.immune-stub | `0x142ED5A20` | **`0x143745A98`** | `docs/builds/2801/native-hooks-znw-markers.md:42` "`rdata_block` + 0x707" |
| hub_signs sign initializer | `0x140C79300..0x140C795B7` | **`0x141C30DF0..0x141C31242`** | `docs/builds/2801/native-hooks-znw-markers.md:43` "2801 sign initializer `0x141c30df0..0x141c31242` (2301 `0x140c79300..0x140c795b7`), same prologue and field sequence" |
| hub_signs.hall-signs-realm | `0x140C79466` | **`0x141C31006`** | `docs/builds/2801/native-hooks-znw-markers.md:43` "`48c74610ffffffff` -> `48c7461001000000`" |
| hub_signs.hall-signs-request | `0x140C7946E` | **`0x141C31026`** | `docs/builds/2801/native-hooks-znw-markers.md:44` "`c7464802000000` -> `c7464800000000`" |
| hub_potlings stub | `0x143127A08` | **`0x1439B4878`** | `docs/builds/2801/pins-znw-markers-a.md:23` "`rdata_potlings` + 0 \| zero run `0x3cc`" |
| hub_potlings spawn-stub | `0x1434203E4` | **`0x143D0C3E4`** | `docs/builds/2801/pins-znw-markers-a.md:27` "`idata_padding` `0x143d0c2fc` + 0xe8" |
| hub_potlings markers | `0x142718820` / `0x142718828` / `0x142718848` | **`0x143744700` / `0x143744708` / `0x143744728`** | `docs/builds/2801/pins-znw-markers-a.md:24-26` "`rdata_markers` + 0x08" / "+ 0x10" / "+ 0x30" |
| chat_notice.dispatch hook | `0x1403D3E31` | **`0x14048061B`** | `docs/builds/2801/native-hooks-znw-markers.md:13` "`488b842468010000` (`mov rax,[rsp+0x168]`)" |
| chat_notice dispatch function | `0x1403CE880..0x1403FEF17` | **`0x140473BF0..0x1404AFBB9`** | `docs/builds/2801/native-hooks-znw-markers.md:13` "the 2801 server-message dispatch function `0x140473bf0..0x1404afbb9` (2301 `0x1403ce880..0x1403fef17`)" |
| chat_notice stub / helper / marker table / marker ret | `0x142ED5F08` / `0x142ED5890` / `0x142718818` / `0x142718898` | **`0x143748968` / `0x143745908` / `0x1437446F8` / `0x143744778`** | `docs/builds/2801/pins-znw-markers-a.md:18-21` "`rdata_chat_notice` `0x1437488d8` + 0x90" / "`rdata_block` `0x143745391` + 0x577" / "`rdata_markers` + i*8" / "`rdata_markers` + 0x80" |
| chat_notice printer / dealloc | `0x14032B0A0` / `0x141AE8C70` | **`0x1403C5F60` / `0x14228F840`** | `docs/builds/2801/pins-znw-markers-a.md:42` "printer / deallocator \| 0x14032b0a0 / 0x141ae8c70 \| 0x1403c5f60 / 0x14228f840" |
| hub_arena_pvp.sender | `0x14036B088` | **`0x14039DCED`** | `docs/builds/2801/native-hooks-znw-arena-a.md:20` "`0f8500160000` (`jne 0x14039F2F3`)" |
| hub_arena_pvp.receiver | `0x14010C087` | **`0x14013C040`** | `docs/builds/2801/native-hooks-znw-arena-a.md:21` "`4183fb01752a` (`cmp r11d,1; jne 0x14013C070`)" |
| hub_arena_pvp.target | `0x14010AB29` | **`0x14013AE29`** | `docs/builds/2801/native-hooks-znw-arena-a.md:22` "`833e01740d` (`cmp dword ptr [rsi],1; je 0x14013AE3B`)" |
| hub_arena_pvp.scan | `0x14038269B` | **`0x140426657`** | `docs/builds/2801/native-hooks-znw-arena-a.md:23` "`0f84fbfeffff` (`je 0x140426558`)" |
| hub_arena_pvp.no_mine | `0x14038B931` | **`0x14043143E`** | `docs/builds/2801/native-hooks-znw-arena-a.md:24` "`0f847f070000` (`je 0x140431BC3`)" |
| shot update function | `0x14037D1A0` | **`0x140420C00..0x140433975`** | `docs/builds/2801/native-hooks-znw-arena-a.md:23-24` "`0x140420C00..0x140433975` (2301 shot update `0x14037D1A0`)" |
| arena_keep_inventory.no_grave | `0x14030A124` | **`0x1403AC1D8`** | `docs/builds/2801/native-hooks-znw-arena-b.md:23` "`e8a3edccff` (`call 0x14007af80`)" |
| arena_keep_inventory.no_drain | `0x14030A192` | **`0x1403AC1E5`** | `docs/builds/2801/native-hooks-znw-arena-b.md:24` "`488d8c24a0000000` (`lea rcx,[rsp+0xa0]`)" |
| creative_keep_inventory.test_entry | `0x1403BD96E` | **`0x14046237A`** | `docs/builds/2801/native-hooks-znw-arena-b.md:25` "`e8a162f5ff` (`call 0x1403b8620`)" |
| creative_keep_inventory.restore | `0x1403BEDB9` | **`0x1404633EF`** | `docs/builds/2801/native-hooks-znw-arena-b.md:26` "`418bb5e8be0100` (`mov esi,[r13+0x1bee8]`)" |
| entry_landing.place | `0x1403150F3` | **`0x1403B94E6`** | `docs/builds/2801/native-hooks-znw-arena-a.md:25` "`8b8424d8310000` (`mov eax,[rsp+0x31d8]`)" |
| entry_landing.facing | `0x1403151FC` | **`0x1403B95F9`** | `docs/builds/2801/native-hooks-znw-arena-a.md:26` "`c78774bc0100db0f4940` (`mov dword [rdi+0x1bc74],0x40490fdb`)" |
| flat_world.seed_stream | `0x1412258C0` | **`0x141AE9270`** (range `0x141AE9270..0x141AECEFF`) | `docs/builds/2801/native-hooks-znw-flat.md:15` "streaming generator `0x141ae9270..0x141aeceff`, shape twin of 2301 `0x1412258c0..0x14122951f` (mnemonic 8-gram overlap 0.89)" |
| flat_world.flatten_full | `0x14110DDEB` | **`0x141A82C6B`** (function `0x141A81750..0x141A842EC`) | `docs/builds/2801/native-hooks-znw-flat.md:16` "whole-world generator `0x141a81750..0x141a842ec`; the terrain fill call is `0x1419cbf40` at `0x141a82c66`" |
| flat_world.flatten_stream | `0x1412289BC` | **`0x141AEC353`** | `docs/builds/2801/native-hooks-znw-flat.md:17` "`488db42460080000` (`lea rsi,[rsp+0x860]`)" |
| flat_world.dims_flatten | `0x1412080CF` | **`0x141ACE843`** (dims generator `0x141AC97F0..0x141AD02A1`) | `docs/builds/2801/native-hooks-znw-flat.md:18` "dims generator `0x141ac97f0..0x141ad02a1`" |
| flat_world.biome_plain | `0x141046430` | **`0x1419851A0`** | `docs/builds/2801/native-hooks-znw-flat.md:19` "biome sampler, exact shape match (451 instructions)" |
| flat_world.no_creatures | `0x14035CD52` | **`0x1403FD156`** | `docs/builds/2801/native-hooks-znw-flat.md:20` "the critter update call in the sim tick `0x1403d5970..0x140413049`" |
| flat_world.superflat_size | `0x1417AA3BA` | **`0x141EAFFA0`** (wrapper `0x141EAFF70..0x141EB01EC`) | `docs/builds/2801/native-hooks-znw-flat.md:21` "superflat wrapper `0x141eaff70..0x141eb01ec`; the builder call is `0x141a93690`" |
| flat_world.superflat_header | `0x1417AA496` | **`0x141EB009E`** | `docs/builds/2801/native-hooks-znw-flat.md:22` "`48b8070000000c000000`" |
| flat_world.superflat_centre | `0x1417AA4B7` | **`0x141EB00C1`** | `docs/builds/2801/native-hooks-znw-flat.md:23` "`c78424d01800000000cd42` (11 bytes)" |
| hub_backdrop.cells hook | `0x140D8DB8F` | **`0x140C4B04F`** (generator `0x140C4A870..0x140C4B24B`) | `docs/builds/2801/native-hooks-znw-flat.md:29` "world generator `0x140c4a870..0x140c4b24b` (2301 `0x140d8d3b0..0x140d8dd8b`, same size `0x9db`)" |
| hub_backdrop.frame hook | `0x140377330` | **`0x14041A820`** | `docs/builds/2801/native-hooks-znw-flat.md:30` "player-update function entry `0x14041a820..0x14041fec8`" |
| hub_backdrop finish / writer / apply | `0x141912E10` / `0x141923C50` / `0x140202250` | **`0x141007860` / `0x141003150` / `0x14026E530`** | `docs/builds/2801/native-constants-znw-flat.md:36-38` "finish function \| 0x141912e10 \| **0x141007860**" / "writer function \| 0x141923c50 \| **0x141003150**" / "apply function \| 0x140202250 \| **0x14026e530**" |
| portal-block function hooks (record_a / record_b) | `0x1402FB77C` / `0x1402F8EE2` | **`0x14038CC91` / `0x140389D92`** (2801 function `0x140381500..0x14038DE29`) | `docs/builds/2801/native-hooks-slash.md:51-52` "portal-block function `0x140381500..0x14038de29`" |
| hub_portal.preview_hall | `0x140481D83` | **`0x140298A14`** (2801 function `0x1402987C0..0x140299E1C`) | `docs/builds/2801/native-hooks-slash.md:53` "function `0x1402987c0..0x140299e1c`; resolver call `0x140257d40` at `0x1402989fc`" |
| styled_chat_format.format hook | `0x14038DD4B` (native call `0x14038DD46`) | **`0x1404344CB`** (native call `0x1404344C6`) | `docs/builds/2801/pins-styled.md:34` "`498d542401` \| `0x140434280..0x1404345f2`"; `docs/builds/2801/native-hooks-styled.md:18` "`e8557a9902` (`call 0x142dcbf20` = memcpy) \| **0x1404344cb**" |
| styled chat entry-append function | `0x14038DB00` (entry builder) | **`0x140434280..0x1404345F2`** | `docs/builds/2801/pins-styled.md:34` "`0x140434280..0x1404345f2`"; 2301 `mods/clientside/PATCHES.md:822` "right before the entry builder `0x14038DB00`" |
| styled_chat color-parse | `0x140D2C2E8` | **`0x14216BDA6`** | `docs/builds/2801/pins-styled.md:35` "`7518` (`jne`) \| `0x14216b4a0..0x14216c50b`" |
| gradient-style-hook | `0x140C8D2FE` | **`0x141A366BE`** | `docs/builds/2801/pins-styled.md:36` "`c744247000000000` \| `0x141a36160..0x141a36c5b`" |
| gradient-color-hook | `0x1406B7EE6` | **`0x14083B986`** | `docs/builds/2801/pins-styled.md:37` "`c644242eff` \| `0x14083b8b0..0x14083ba79`" |
| styled name-limit hooks 1..4 | `0x1403DCED9` / `0x1403DD15B` / `0x1403DD418` / `0x1403DD9F9` | **`0x140484BD3` / `0x140484983` / `0x14048501D` / `0x140485D4A`** | `docs/builds/2801/pins-styled.md:40-43` "`mov qword [rsp+0x940],0x18`; imm patched to 0x40; limiter 0x14169be60" |
| styled name limiter | `0x14144D370` | **`0x14169BE60`** | `docs/builds/2801/pins-styled.md:40` "limiter 0x14169be60"; 2301 `mods/clientside/PATCHES.md:822` "limiter `0x14144D370`" |
| styled printer-plain-style | `0x14032B2AF` | **`0x1403C616F`** | `docs/builds/2801/pins-styled.md:44` "`e8ac5da002` \| `0x1403c5f60..0x1403c623c`" |
| styled printer-trampoline | `0x142ED5EE2` | **`0x143748942`** | `docs/builds/2801/pins-styled.md:45` "`rdata_chat_notice` 0x1437488d8 + 0x6a" |
| hub_online_list_style call-hook | `0x1400B99C9` | **`0x1400CB280`** | `docs/builds/2801/pins-znw-style.md:27` "`e8dbae9601` (`call 0x141A36160`)" |
| hub_online_list_style name-style routine | `0x140C8CDA0` | **`0x141A36160`** | `docs/builds/2801/pins-znw-style.md:27` "its target `0x141A36160` is the 2801 twin of the 2301 name-style `0x140C8CDA0`" |
| hub_online_list_style main-color / shadow-color | `0x140C8D1E7` / `0x140C8D25C` | **`0x141A365A7` / `0x141A3661C`** | `docs/builds/2801/pins-znw-style.md:28-29` "`418daeffffff00` (`lea ebp,[r14+0xffffff]`)" / "`4181ce3f3f3f00` (`or r14d,0x3f3f3f`)" |
| hub_night_vision stub | `0x1426BF948` | **`0x142E68778`** | `docs/builds/2801/pins-znw-style.md:34` "no .pdata function (data_padding + 8) \| 2801 `data_padding` + 8; 61-byte stub" |
| hub_night_vision max-effect-duration | `0x1426CD028` | **`0x142E78324`** | `docs/builds/2801/pins-znw-style.md:33` "`0x142E78324` is `00000041` = 8.0f, the 2801 twin of the 2301 constant" |
| hub_speed stub | `0x143421010` | **`0x143D0D010`** | `docs/builds/2801/pins-znw-style.md:38` "file offset `0x3D08E10`" |
| superflat_plain.park_setup_creative | `0x1401D3B50` | **`0x14023F940`** | `docs/builds/2801/native-hooks-znw-style.md:28` "The 2801 park setup entry `0x14023F940`" |
| superflat_plain.wipe_test_world | `0x1417BED3A` | **`0x14200B55A`** | `docs/builds/2801/native-hooks-znw-style.md:29` "`4883bc242016000000` (`cmp qword [rsp+0x1620],0`)" |
| superflat_plain.quiet_test_realm | `0x1403BDA61` | **`0x140462469`** | `docs/builds/2801/native-hooks-znw-style.md:30` "`e8d2d4ddff` (`call 0x14023F940`)" |
| superflat_plain.plain-flat-builder | `0x1407FD660` | **`0x141A94F90`** | `docs/builds/2801/pins-znw-style.md:41` "`415741564155` (`push r15; push r14; push r13`) \| `0x141A94F90..0x141A96D20`" |
| superflat_plain.no-back-sign | `0x1417BEEF6` | **`0x14200B716`** | `docs/builds/2801/pins-znw-style.md:42` "`48c786a817000001000000` (`mov qword [rsi+0x17A8],1`)" |
| creative-inventory function | `0x14046C6F0` | **`0x140523D50`** (deny block `0x140523EA5`, catalogue `0x1437199B0`, 815 entries) | `docs/builds/2801/pins-unlock.md:114` "The 2801 function at 0x140523d50 has the same shape as 2301's 0x14046c6f0 (deny block 0x140523ea5)" |
| test-realm handler / owner gate | `0x1401A2960` / `0x1401A2970` | **`0x1401F13A0` / `0x1401F13B0`** | `docs/builds/2801/pins-unlock.md:100` "`7514` \| `0x1401f13a0..0x1401f1528` \| 2801 /test handler `cmp byte [rcx+0xb4d0],1; jne` at 0x1401f13a9/0x1401f13b0" |
| test-realm-owner-pong | `0x1403E645C` | **`0x14048F6CC`** | `docs/builds/2801/pins-unlock.md:101` "`48b904005453455442504839c8`" |
| tpa-unlocker: tpa-mirror-gate | `0x1401053CE` | **`0x140133EFE`** | `docs/builds/2801/pins-unlock.md:102` "`740a` \| `0x140133ee0..0x14013421c`" |
| tpa-unlocker: tpa-send-helper-mirror-gate | `0x1401058E2` | **`0x140134412`** | `docs/builds/2801/pins-unlock.md:103` "`7518` \| `0x1401343e0..0x1401345ae`" |
| tpa-unlocker: visit-helper-mirror-gate | `0x140105A8D` | **`0x1401345BD`** | `docs/builds/2801/pins-unlock.md:104` "`80b9c8400000017522`" |
| tpa-unlocker: home-mirror-gate | `0x14040101B` | **`0x1404B1FA5`** | `docs/builds/2801/pins-unlock.md:105` "`7418` \| `0x1404b0020..0x1404b35a9`" |
| tpa-unlocker: friends-panel-mirror-flag | `0x14040EC9C` | **`0x1404C0F19`** | `docs/builds/2801/pins-unlock.md:106` "`0fb6b8c8400000` \| `0x1404b9f40..0x1404c5302`" |
| tpa-unlocker: friends-panel-mirror-gate | `0x14041223B` | **`0x1404C385B`** | `docs/builds/2801/pins-unlock.md:107` "`80b8c840000000` \| `0x1404b9f40..0x1404c5302`" |
| pose-motion branch | `0x1403FF174` | **`0x1404AFE14`** | `docs/builds/2801/pins-slash.md:56` "`742a` \| `0x1404afbc0..0x1404aff60`" |
| no-splash hide-splash-window | `0x140CCD936` | **`0x141E412D6`** | `docs/builds/2801/pins-unlock.md:110` "`41b900008090` \| `0x141e41200..0x141e419c3`" |
| auto-reconnect retry-never-expires | `0x1403D1756` | **`0x140475317`** | `docs/builds/2801/pins-unlock.md:108` "`766c` \| `0x140473bf0..0x1404afbb9`" |
| auto-reconnect disconnect-never-expires | `0x1403ED398` | **`0x140497206`** | `docs/builds/2801/pins-unlock.md:109` "`7664` \| `0x140473bf0..0x1404afbb9`" |

### Client field shifts (2301 -> 2801)

The struct grew again and its blocks moved by different amounts (the
[`docs/builds/2801/offsets.md`](../builds/2801/offsets.md) "Moves" table, 20,402
aligned function pairs). Support is the number of aligned sites at which
`_re/offset_drift.py` saw the old displacement move to the new one; fields
marked "instruction" were not covered by the drift map and come from the 2801
instruction / decompile named in the evidence.

| field | 2301 | 2801 | delta / support | evidence |
|---|---:|---:|---|---|
| local player position (x, y, z) | 0x19EF4 | **0x1BC50** | +0x1D5C / 55 sites | `docs/builds/2801/offsets.md:66` "`movss xmm0, dword ptr [rcx + 0x19ef4]` at 0x140038b3d -> `movss xmm0, dword ptr [rcx + 0x1bc50]` at 0x14004388d"; `docs/builds/2801/pins-chat.md:130` "`moves` support 55; `0x1403aa4ab movss xmm8,[rsi+0x1bc50]`" |
| previous position | 0x19F00 | **0x1BC5C** | +0x1D5C / 8 sites | `docs/builds/2801/offsets.md:797` "`mov qword ptr [rsi + 0x19f00], rax` at 0x14007b94a -> `mov qword ptr [rsi + 0x1bc5c], rax` at 0x14008ce0a" |
| velocity | 0x19F0C | **0x1BC68** | +0x1D5C / 8 sites | `docs/builds/2801/offsets.md:799` "`mov qword ptr [rsi + 0x19f0c], 0` at 0x14007b95d -> `mov qword ptr [rsi + 0x1bc68], 0` at 0x14008ce1d" |
| yaw | 0x19F18 | **0x1BC74** | +0x1D5C / 13 sites | `docs/builds/2801/offsets.md:500` "`movss xmm9, dword ptr [rdx + 0x19f18]` at 0x14007d3db -> `movss xmm9, dword ptr [rdx + 0x1bc74]` at 0x14008e56b" |
| pitch | 0x19F1C | **0x1BC78** | +0x1D5C / 9 sites | `docs/builds/2801/offsets.md:727` "`movss xmm11, dword ptr [rdx + 0x19f1c]` at 0x14007d3d2 -> `movss xmm11, dword ptr [rdx + 0x1bc78]` at 0x14008e562" |
| speed stat / companion | 0x19F90 / 0x19F94 | **0x1BCF4 / 0x1BCF8** | instruction | `docs/builds/2801/native-hooks-znw-style.md:41-42` "speed stat (`movss [r15+X], xmm0`) \| 0x19F90 \| 0x1BCF4" / "companion / night-vision stat (`movss [r15+X], xmm1`) \| 0x19F94 \| 0x1BCF8" |
| health | 0x19F48 | **0x1BCAC** | +0x1D64 / 9 sites | `docs/builds/2801/offsets.md:728` "`mov eax, dword ptr [rsi + 0x19f48]` at 0x14007b5a8 -> `mov eax, dword ptr [rsi + 0x1bcac]` at 0x14008ca68" |
| hurt cooldown | 0x19F50 | **0x1BCB4** | 3 sites | `docs/builds/2801/offsets.md:1566` "`movss xmm0, dword ptr [rsi + 0x19f50]` at 0x14007b8f1 -> `movss xmm0, dword ptr [rsi + 0x1bcb4]` at 0x14008cdb1" |
| dead | 0x19FB0 | **0x1BD14** | 27 sites | `docs/builds/2801/offsets.md:232` "`movzx eax, byte ptr [rbx + 0x19fb0]` at 0x14005afa9 -> `movzx eax, byte ptr [rbx + 0x1bd14]` at 0x14006c6c9" |
| spawn point / z | 0x19FFC / 0x1A004 | **0x1BD6C / 0x1BD74** | 2 sites each | `docs/builds/2801/offsets.md:2018-2019` "`movsd xmm1, qword ptr [rdi + 0x19ffc]` at 0x140067484 -> `movsd xmm1, qword ptr [rdi + 0x1bd6c]` at 0x140075034" / "`addss xmm0, dword ptr [rdi + 0x1a004]` ... -> `[rdi + 0x1bd74]`" |
| respawn point / z | 0x19E04 / 0x19E0C | **0x1BB1C / 0x1BB24** | 2 sites each | `docs/builds/2801/offsets.md:2006-2007` "`movsd xmm1, qword ptr [rdx + 0x19e04]` ... -> `[rdx + 0x1bb1c]`" / "`movss xmm0, dword ptr [rdx + 0x19e0c]` ... -> `[rdx + 0x1bb24]`" |
| fly capability | 0x1A541 | **0x1C299** | 29 sites | `docs/builds/2801/offsets.md:221` "`movzx ebx, byte ptr [rsi + 0x1a541]` at 0x14007b591 -> `movzx ebx, byte ptr [rsi + 0x1c299]` at 0x14008ca51" |
| fly toggle | 0x1A542 | **0x1C29A** | 20 sites | `docs/builds/2801/offsets.md:319` "`mov byte ptr [rsi + 0x1a542], 1` at 0x14007b935 -> `mov byte ptr [rsi + 0x1c29a], 1` at 0x14008cdf5" |
| flying byte | 0x19FAF | **0x1BD13** | 5 sites | `docs/builds/2801/offsets.md:1140` "`mov byte ptr [rsi + 0x19faf], 1` at 0x14007b93c -> `mov byte ptr [rsi + 0x1bd13], 1` at 0x14008cdfc" |
| realm kind / home mirror state | 0xB510 | **0x40D0** | 74 sites | `docs/builds/2801/offsets.md:46` "`cmp dword ptr [rax + 0xb510], -1` at 0x14003b323 -> `cmp dword ptr [rax + 0x40d0], -1` at 0x1400468f3"; `docs/builds/2801/verification.md:62` "realm kind `0xB510 -> 0x40D0`" |
| mirror capability (`.tpa`, `/visit`, friends) | 0xB508 | **0x40C8** | 3 sites | `docs/builds/2801/offsets.md:1541` "`cmp byte ptr [rcx + 0xb508], 0` at 0x1401053c7 -> `cmp byte ptr [rcx + 0x40c8], 0` at 0x140133ef7" |
| realm key ptr | 0xB520 | **0x40E0** | 31 sites | `docs/builds/2801/offsets.md:177` "`mov rax, qword ptr [rsi + 0xb520]` at 0x14010155d -> `mov rax, qword ptr [rsi + 0x40e0]` at 0x14012c70d" |
| realm key len | 0xB528 | **0x40E8** | 31 sites | `docs/builds/2801/offsets.md:178` "`mov rdx, qword ptr [rsi + 0xb528]` at 0x140101564 -> `mov rdx, qword ptr [rsi + 0x40e8]` at 0x14012c714" |
| current realm Option tag | 0x29E0 | **0xFD00** | 36 sites | `docs/builds/2801/offsets.md:130` "`cmp qword ptr [rcx + 0x29e0], -1` at 0x1400437da -> `cmp qword ptr [rcx + 0xfd00], -1` at 0x14005035a" |
| current realm key ptr | 0x2A00 | **0xFD20** | 24 sites | `docs/builds/2801/offsets.md:248` "`mov rax, qword ptr [rcx + 0x2a00]` at 0x1400437f8 -> `mov rax, qword ptr [rcx + 0xfd20]` at 0x140050378" |
| current realm key len | 0x2A08 | **0xFD28** | 24 sites | `docs/builds/2801/offsets.md:249` "`mov r8, qword ptr [rcx + 0x2a08]` at 0x1400437e8 -> `mov r8, qword ptr [rcx + 0xfd28]` at 0x140050368" |
| DeathOrigin position | 0x197A0 | **0x100B8** | instruction / decompile | `docs/builds/2801/pins-chat.md:122` "2801 DeathOrigin writer 0x1400520E0, `death_origin_2801.c:31`; stock `/back` reader `stock_back_2801.c:264-271`" |
| DeathOrigin realm len | 0x197B0 | **0x10090** | instruction / decompile | `docs/builds/2801/pins-chat.md:123` "`death_origin_2801.c:28`; `stock_back_2801.c:264-270`" |
| DeathOrigin realm ptr | 0x197B8 | **0x10098** | instruction / decompile | `docs/builds/2801/pins-chat.md:124` "`death_origin_2801.c:29`; `stock_back_2801.c:270` memcmp" |
| DeathOrigin realm third word | - | **0x100A0** | instruction / decompile | `docs/builds/2801/pins-chat.md:125` "`stock_back_2801.c:269` compares `[rdx+0x100A0]` with current realm length `[rdx+0xFD28]`" |
| DeathOrigin float / byte fields | - | **0x100C4 / 0x100C8 / 0x100CC** | instruction / decompile | `docs/builds/2801/pins-chat.md:126` "`death_origin_2801.c:32-35` (not read by the stub)" |
| test owner byte | 0xAF40 | **0xB4D0** | 1 site | `docs/builds/2801/offsets.md:2510` "`cmp byte ptr [rcx + 0xaf40], 1` at 0x1401a2969 -> `cmp byte ptr [rcx + 0xb4d0], 1` at 0x1401f13a9" |
| test owner neighbours | 0xAF41 / 0xAF43 | **0xB4D1 / 0xB4D3** | instruction | `docs/builds/2801/pins-unlock.md:57-58` "creative gate field \| 0xAF41 \| 0xB4D1" / "creative gate field \| 0xAF43 \| 0xB4D3" |
| creative mode | 0xFB9C | **0xD814** | 1 site | `docs/builds/2801/offsets.md:2575` "`cmp byte ptr [rcx + 0xfb9c], 0` at 0x14046c555 -> `cmp byte ptr [rcx + 0xd814], 0` at 0x140523bb5" |
| creative latch | 0xFB9D | **0xD815** | 5 sites (`_re/offset_drift_2801.json`) | `docs/builds/2801/pins-unlock.md:44` "creative latch \| 0xFB9D \| 0xD815" |
| operator flag | 0xFB9F | **0xD817** | 1 site (`_re/offset_drift_2801.json`) | `docs/builds/2801/pins-unlock.md:45` "operator_flag \| 0xFB9F \| 0xD817" |
| creative gate tail | 0xFBA0 | **0xD818** | instruction | `docs/builds/2801/pins-unlock.md:46` "0xD818 (instruction `0x140523E89 cmp [rdx+0xD818],0`)" |
| time permission | 0xB062 | **0x3DEA** | 2 sites | `docs/builds/2801/offsets.md:1903` "`cmp byte ptr [rcx + 0xb062], 1` at 0x140103741 -> `cmp byte ptr [rcx + 0x3dea], 1` at 0x1402176d1" |
| creative gate 4 field | 0x108E0 | **0x77A8** | instruction | `docs/builds/2801/pins-unlock.md:53` "creative gate field \| 0x108E0 \| 0x77A8" |
| creative gate 5 field | 0xB768 | **0xB758** | instruction | `docs/builds/2801/pins-unlock.md:54` "creative gate field \| 0xB768 \| 0xB758" |
| creative gate 6 field | 0xB728 | **0x4300** | instruction | `docs/builds/2801/pins-unlock.md:55` "creative gate field \| 0xB728 \| 0x4300" |
| creative gate 7 field | 0xB748 | **0x4320** | instruction | `docs/builds/2801/pins-unlock.md:56` "creative gate field \| 0xB748 \| 0x4320" |
| creative gate 14 field | 0xB720 | **0x42F8** | instruction | `docs/builds/2801/pins-unlock.md:59` "creative gate field \| 0xB720 \| 0x42F8" |
| creative gate 15 field | 0x92D8 | **0x3C58** | 13 sites | `docs/builds/2801/offsets.md:499` "`cmp byte ptr [rcx + 0x92d8], 0` at 0x140105d13 -> `cmp byte ptr [rcx + 0x3c58], 0` at 0x1401348f3" |
| connection object | 0xB258 | **0x3EC0** | 90 sites | `docs/builds/2801/offsets.md:39` "`cmp dword ptr [rsi + 0xb258], -1` at 0x1400465b1 -> `cmp dword ptr [rsi + 0x3ec0], -1` at 0x140053681" |
| inventory base | 0x1570 | **0x19750** | 31 sites | `docs/builds/2801/offsets.md:176` "`lea rax, [rsi + 0x1570]` at 0x140003e38 -> `lea rax, [rsi + 0x19750]` at 0x1400045d8" |
| `Inventory` size | 0x400 | **0x418** | instruction | `docs/builds/2801/native-constants-znw-arena-b.md:71` "2801 `mov r8d,0x418` at `0x1404633e1`" |
| mob registry | 0x3A80 | **0x10AF0** | 98 sites | `docs/builds/2801/offsets.md:38` "`lea r15, [r8 + 0x3a80]` at 0x14003e268 -> `lea r15, [r8 + 0x10af0]` at 0x140049888" |
| mob record stride | 0x360 | **0x390** | 12 sites | `docs/builds/2801/offsets.md:433` "`lea r14, [rdi + 0x360]` at 0x140033828 -> `lea r14, [rdi + 0x390]` at 0x14003d708" |
| mob kind | 0x356 | **0x37F** | 51 sites | `docs/builds/2801/offsets.md:89` "`movzx ebx, byte ptr [rax + 0x356]` at 0x140076846 -> `movzx ebx, byte ptr [rax + 0x37f]` at 0x140087ce6" |
| mob id | 0x338 | **0x360** | 33 sites | `docs/builds/2801/offsets.md:117` "`cmp dword ptr [rax + 0x338], edx` at 0x14007682f -> `cmp dword ptr [rax + 0x360], edx` at 0x140087ccf" |
| mob y | 0x1D4 | **0x1F8** | 39 sites | `docs/builds/2801/offsets.md:110` "`movss xmm2, dword ptr [rdi + 0x1d4]` at 0x14003385d -> `movss xmm2, dword ptr [rdi + 0x1f8]` at 0x14003d73d" |
| mob z | 0x1D8 | **0x1FC** | 94 sites | `docs/builds/2801/offsets.md:35` "`subss xmm0, dword ptr [rax + 0x1d8]` at 0x1400024be -> `subss xmm0, dword ptr [rax + 0x1fc]` at 0x1400032de" |
| actor record stride | 0x2F0 | **0x2C8** | 6 sites; whole record shifted -0x28 | `docs/builds/2801/offsets.md:487` "`lea rax, [rdi + 0x2f0]` at 0x1405edcd3 -> `lea rax, [rdi + 0x2c8]` at 0x140734f13"; `docs/builds/2801/native-hooks-znw-markers.md:49-50` "stride `0x2c8` (2301 `0x2f0`) and is shifted by `-0x28` as a whole" |
| actor record fields | see Hub-mod fields below | **-0x28 each** | - | `docs/builds/2801/native-hooks-znw-markers.md:51-54` "kind `0x2e2 -> 0x2ba`, live `0x190 -> 0x168`, walk `0x2dc -> 0x2b4`, id `0x2d8 -> 0x2b0`, position `0x194 -> 0x16c`, yaw `0x1a0 -> 0x178`, home `0x218 -> 0x1f0`, steer target `0x230/0x234/0x238 -> 0x208/0x20c/0x210`, timers `0x224/0x228 -> 0x1fc/0x200`, state `0x2ec -> 0x2c4`" |
| actor vector cap / ptr / len | 0x18A90 / 0x18A98 / 0x18AA0 | **0x19DC0 / 0x19DC8 / 0x19DD0** | 2 / 6 / 6 sites | `docs/builds/2801/offsets.md:1984` "`lea rax, [rcx + 0x18a90]` at 0x1403761f4 -> `lea rax, [rcx + 0x19dc0]` at 0x140419584"; `:988` "`[rdi + 0x18a98]` ... -> `[rdi + 0x19dc8]`"; `:989` "`[rdi + 0x18aa0]` ... -> `[rdi + 0x19dd0]`" |
| chat Vec cap / ptr / len | 0x192C0 / 0x192C8 / 0x192D0 | **0x1A970 / 0x1A978 / 0x1A980** | 8 / 22 / 26 sites | `docs/builds/2801/offsets.md:796` "`lea rax, [rsi + 0x192c0]` at 0x14032b0fc -> `lea rax, [rsi + 0x1a970]` at 0x1403c5fbc"; `:270` "`[rsi + 0x192c8]` ... -> `[rsi + 0x1a978]`"; `:240` "`[rsi + 0x192d0]` ... -> `[rsi + 0x1a980]`" |
| `Dim.day` / `Dim.hour` / `Dim.kind` | 0x2B2C / 0x2B30 / 0x2B55 | **0xFE9C / 0xFEA0 / 0xFEC5** | instruction | `docs/builds/2801/native-hooks-znw-style.md:44` "`Dim.day` / `Dim.hour` / `Dim.kind` \| 0x2B2C / 0x2B30 / 0x2B55 \| 0xFE9C / 0xFEA0 / 0xFEC5" |
| realm time (f64) | 0x19C50 | **0x1B930** | 11 sites | `docs/builds/2801/native-hooks-znw-style.md:45` "realm time (f64) \| 0x19C50 \| 0x1B930" |
| weather phase / secondary | 0x1F44 / 0x1F45 | **0x1A844 / 0x1A845** | instruction | `docs/builds/2801/native-hooks-znw-style.md:46` "weather phase / secondary \| 0x1F44 / 0x1F45 \| 0x1A844 / 0x1A845" |
| world size (dims builder) | 0x1844 | **0x1784** | 353 sites | `docs/builds/2801/offsets.md:25` "`mov r9d, dword ptr [r8 + 0x1844]` at 0x140002be5 -> `mov r9d, dword ptr [r8 + 0x1784]` at 0x140003a15"; `docs/builds/2801/native-constants-znw-flat.md:12` "world size \| 0x1844 \| **0x1784** \| `_re/offset_drift_2801.json` (353 sites)" |
| critter collection manager | 0x18910 | **0x19B68** | 1 site | `docs/builds/2801/offsets.md:2669` "`lea rcx, [rbx + 0x18910]` at 0x1402d2041 -> `lea rcx, [rbx + 0x19b68]` at 0x1403619f1" |
| critter vec length | 0x18938 | **0x19BD8** | instruction | `docs/builds/2801/native-constants-znw-flat.md:25` "client critter vec length \| 0x18938 \| **0x19bd8** \| same `mov reg,[rsi+..]; test; je` shape in the 2801 tick `0x1403d5ca4`" |
| ground items ptr / len | 0x18930 / 0x18938 | **0x19BD0 / 0x19BD8** | instruction | `docs/builds/2801/native-constants-native-b.md:25-26` "0x18930 \| **0x19bd0**" / "0x18938 \| **0x19bd8**" |
| ground entry stride | 0x408 | **0xB90** | instruction | `docs/builds/2801/native-constants-native-b.md:27` "`ground_items_2801.c:52,100,444,757` multiply index by `0xb90`" |
| ground entry skip | 0x3FE | **0xB8A** | instruction | `docs/builds/2801/native-constants-native-b.md:28` "`ground_items_2801.c:592,731` test `v85[0xb8a]`" |
| ground entry pending | 0x3FD | **0xB89** | instruction | `docs/builds/2801/native-constants-native-b.md:29` "`ground_items_2801.c:591` test `v85[0xb89]`" |
| ground entry old send | 0x3F0 | **0xB7C** | instruction | `docs/builds/2801/native-constants-native-b.md:30` "`ground_items_2801.c:450` test `v85[0xb7c]`" |
| ground entry entity id | 0x168 | **0x750** | instruction | `docs/builds/2801/native-constants-native-b.md:31` "`ground_items_2801.c:450,1116` read/write `+0x750`" |
| ground items channel offset | 0x53D0 | **0x1010** | 27 sites | `docs/builds/2801/native-constants-native-b.md:32` "CLIENT_CHANNEL_OFFSET \| 0x53d0 \| **0x1010**" |
| forward offset (sprint) | 0x3370 | **0x10250** | 1 site | `docs/builds/2801/native-hooks-slash.md:45` "Slots: forward offset `0x3370 -> 0x10250`, realm kind `0xB510 -> 0x40D0`." |
| stance / camera byte | 0x1A55B | **0x1C2B4** | 4 sites | `docs/builds/2801/offsets.md:1302` "`cmp byte ptr [rdi + 0x1a55b], 0` at 0x1400e86ee -> `cmp byte ptr [rdi + 0x1c2b4], 0` at 0x1401072de" |
| pose-motion latch | 0x10FD2 | **0xE1C2** | 1 site | `docs/builds/2801/offsets.md:2628` "`cmp byte ptr [rcx + 0x10fd2], 0` at 0x1403ff16d -> `cmp byte ptr [rcx + 0xe1c2], 0` at 0x1404afe0d" |
| chat-channels latch | 0x112A2 | **0xE398** | instruction | `docs/builds/2801/pins-slash.md:99` "chat-channels latch `0x112a2 -> 0xe398`" |
| styled chat style write slot | 0x68 | **0x70** | instruction | `docs/builds/2801/pins-styled.md:56` "style write slot `0x70`, style slot `0x1f0` (2301: `0x68` / `0x1f0`)" |
| styled chat name-cap disp (site 4) | 0x420 | **0x3D00** | instruction | `docs/builds/2801/pins-styled.md:43` "disp 0x3d00 (2301: 0x420)" |
| keep-inventory realm key ptr / len (cap at 0x4108) | 0xB538 / 0xB540 | **0x4110 / 0x4118** | instruction | `docs/builds/2801/native-constants-znw-arena-b.md:43-44` "`KEY_PTR_OFFSET` \| 0xb538 -> 0x4110" / "`KEY_LEN_OFFSET` \| 0xb540 -> 0x4118" |

Fields that did NOT move (confirmed by the 2801 instructions / pin tables):

| field | address on both 2301 and 2801 | evidence |
|---|---:|---|
| mob Vec container / ptr / len | 0x4C0 / 0x4D8 / 0x4E0 | `docs/builds/2801/pins-znw-markers-a.md:36` "mob container / ptr / len \| 0x4c0 / 0x4d8 / 0x4e0 \| **unchanged** (`0x4c0` / `0x4d8` / `0x4e0`)"; `:46-47` "The mob Vec header did not move on 2801. The drift report's `0x4d8 -> 0x590` and `0x4e0 -> 0x598` rows are float fields, not the Vec." The 2801 spawn caller reads `0x14017fcf3 lea rcx,[rbx+0x4c0]`, `0x14017fd0c mov rdx,[rbx+0x4e0]`, `0x14017fd1c mov rcx,[rbx+0x4d8]` |
| mob Vec length (`PEBBLE_CHAT_NOTICE_MOB_LEN`) | 0x4E0 | `docs/builds/2801/native-hooks-znw-markers.md:23` "`PEBBLE_CHAT_NOTICE_MOB_LEN` \| 0x4e0 \| 0x4e0 (unchanged)" |
| flat_world descriptor tag / legacy seed / key ptr / key len | 0x00 / 0x08 / 0x20 / 0x28 | `docs/builds/2801/native-constants-znw-flat.md:21` "descriptor tag / legacy seed / key ptr / key len \| 0x00 / 0x08 / 0x20 / 0x28 \| unchanged \| 2801 dispatcher `0x141fad241` / `0x141fad26a`" |
| `Inventory` hotbar Vec header (main cap / ptr / len) | 0x00 / 0x08 / 0x10 | `docs/builds/2801/native-constants-znw-arena-b.md:72` "`MAIN_CAP` / `MAIN_PTR` / `MAIN_LEN` \| 0x00 / 0x08 / 0x10 \| - \| unchanged \| the hotbar Vec header at the start of Inventory" |
| `Stack` size / id / count | 0x20 / 0x14 / 0x16 | `docs/builds/2801/native-constants-znw-arena-b.md:73-74` "`STACK_BYTES` \| 0x20 \| - \| unchanged" / "`STACK_N` \| 0x16 \| - \| unchanged (const-asserted) \| id at `+0x14`, count at `+0x16`" |
| arena box, Hall kind, grave none, arena key | `[1,65,98]` / `[31,69,127]`, `1`, `0`, `pvp-arena` | `docs/builds/2801/native-constants-znw-arena-b.md:49-50` "`ARENA_MIN` / `ARENA_MAX` \| `[1,65,98]` / `[31,69,127]` \| same" / "`HALL_KIND` / `GRAVE_NONE` / `ARENA_KEY` \| 1 / 0 / `pvp-arena` \| same" |
| ClientMessage layout (tag / stack / item id / count / cell / state) | 0x00 / 0x60 / 0x14 / 0x16 / 0xA0 / 0xAC | `docs/builds/2801/native-constants-native-b.md:33-34` "`MSG_TAG_OFFSET` / `MSG_STACK_OFFSET` / `STACK_ITEM_ID_OFFSET` / `STACK_COUNT_OFFSET` \| 0x00 / 0x60 / 0x14 / 0x16 \| **same**" / "`MSG_CELL_OFFSET` / `MSG_STATE_OFFSET` \| 0xa0 / 0xac \| **same**" |
| player position sub-offsets (x / y / z) | +0 / +4 / +8 | `docs/builds/2801/native-constants-znw-arena-b.md:48` "x/y/z at +0/+4/+8 unchanged (three f32)" |
| biome sampler seed offset / result stores | +0x50 / +0 / +4 / +8 | `docs/builds/2801/native-hooks-znw-flat.md:19` "seed offset `+0x50` and the result stores `+0/+4/+8` are unchanged" |
| hub_backdrop stock menu spawn / camera offset / effect id / cadence | `(17.5, 65, 128.5)` / `(-3, 2, 0)` / `4` / `200` frames | `docs/builds/2801/native-hooks-znw-flat.md:35-36` "The stock menu spawn (17.5, 65, 128.5), the camera offset (-3, 2, 0), effect id 4 and the 200-frame cadence are unchanged on 2801." |
| gradient style slot | 0x1F0 | `docs/builds/2801/pins-styled.md:56` "style write slot `0x70`, style slot `0x1f0` (2301: `0x68` / `0x1f0`)" |
| PE header patch offsets | `0x1400001fc`, `0x1400001d4`, `0x140000224`, `0x14000024c`, `0x140000280`, `0x14000029c`, `0x1400002a8`, `0x1400002c4`, `0x1400002d0`, `0x1400002ec`, `0x140000314` | `docs/builds/2801/pins-slash.md:16-25` "xdata-executable \| 0x14000024c \| unchanged", "pdata-executable \| 0x140000224 \| unchanged", "idata-executable \| 0x14000029c \| unchanged", "map-rsrc-padding \| 0x1400002d0 \| unchanged", "rsrc-executable \| 0x1400002ec \| unchanged"; `docs/builds/2801/pins-znw-style.md:31,36-37` "data-executable \| off 0x1D4 \| unchanged", "map-tls-padding \| off 0x2A8 \| unchanged", "tls-executable \| off 0x2C4 \| unchanged"; `docs/builds/2801/pins-znw-markers-a.md:17` "reloc-executable \| 0x140000314 \| unchanged"; `docs/builds/2801/pins-styled.md:31` "rdata-executable \| 0x1400001fc \| unchanged" |

Realm key length moved on 2801: client realm key len `0xB528 -> 0x40E8` (31 sites),
current realm Option key len `0x2A08 -> 0xFD28` (24 sites), DeathOrigin realm
len `0x197B0 -> 0x10090`, keep-inventory `HEAD_LEN_OFFSET 0xB528 -> 0x40E8`
and `KEY_LEN_OFFSET 0xB540 -> 0x4118`. The only unchanged length at a Vec is
the mob Vec length `0x4E0` above.

### Hub-mod fields (2301 -> 2801)

#### Arena (`hub_arena_pvp`) and keep-inventory (`arena_keep_inventory`, `creative_keep_inventory`)

| item | 2301 | 2801 | evidence |
|---|---:|---:|---|
| `hub_arena_pvp.sender` hook | 0x14036B088 | **0x14039DCED** | `docs/builds/2801/native-hooks-znw-arena-a.md:20` "`0f8500160000` (`jne 0x14039F2F3`)" |
| `hub_arena_pvp.receiver` hook | 0x14010C087 | **0x14013C040** | `docs/builds/2801/native-hooks-znw-arena-a.md:21` "`4183fb01752a` (`cmp r11d,1; jne 0x14013C070`)" |
| `hub_arena_pvp.target` hook | 0x14010AB29 | **0x14013AE29** | `docs/builds/2801/native-hooks-znw-arena-a.md:22` "`833e01740d` (`cmp dword ptr [rsi],1; je 0x14013AE3B`)" |
| `hub_arena_pvp.scan` hook | 0x14038269B | **0x140426657** | `docs/builds/2801/native-hooks-znw-arena-a.md:23` "`0f84fbfeffff` (`je 0x140426558`)" |
| `hub_arena_pvp.no_mine` hook | 0x14038B931 | **0x14043143E** | `docs/builds/2801/native-hooks-znw-arena-a.md:24` "`0f847f070000` (`je 0x140431BC3`)" |
| client register per hook (sender / receiver / target / scan / no_mine) | `rsi = client+0xB510` (0x38) / `r9` (0x50) / `r15` (0x80) / `rdx` (0x20) / `rcx` (0x18) | **`rdi = client+0x40D0` (0x40) / `rcx` (0x18) / `r15` (0x80) / `rdx` (0x20) / `rcx` (0x18)** | `docs/builds/2801/native-hooks-znw-arena-a.md:35-40` "`hub_arena_pvp.sender` \| `rsi = client + 0xB510` \| `rdi = client + 0x40D0`", "`hub_arena_pvp.receiver` \| `r9` \| `rcx`" |
| receiver shape | dispatcher case `0x1b` inline at `0x14010C087` | 2801 helper `0x14013BF60` called from dispatcher `0x14013CD40` case `0x1c` at `0x14013CFEB`; hook displaces `41 83 fb 01 75 2a`, non-Hall target `0x14013C070`, continuation `0x14013C046` | `docs/builds/2801/native-hooks-znw-arena-a.md:21` "split the 2301 dispatcher case 0x1b into the helper `0x14013BF60`"; `:61-76` |
| realm kind | 0xB510 | **0x40D0** | `docs/builds/2801/offsets.md:46` (74 sites) |
| position | 0x19EF4 | **0x1BC50** | `docs/builds/2801/offsets.md:66` (55 sites) |
| health | 0x19F48 | **0x1BCAC** | `docs/builds/2801/offsets.md:728` (9 sites) |
| dead | 0x19FB0 | **0x1BD14** | `docs/builds/2801/offsets.md:232` (27 sites) |
| hurt timer | 0x19F50 | **0x1BCB4** | `docs/builds/2801/offsets.md:1566`; `docs/builds/2801/native-constants-znw-arena-a.md:41` "hurt timer `0x19F50 -> 0x1BCB4`" |
| editable field | 0xB720 | **0x42F8** | `docs/builds/2801/native-constants-znw-arena-a.md:40` "editable `0xB720 -> 0x42F8` (8)" |
| stance / camera byte | 0x1A55B | **0x1C2B4** | `docs/builds/2801/native-constants-znw-arena-a.md:41-42` "stance/camera byte `0x1A55B -> 0x1C2B4` (4)" |
| realm key ptr / len | 0xB520 / 0xB528 | **0x40E0 / 0x40E8** | `docs/builds/2801/native-constants-znw-arena-a.md:42-43` "realm key ptr/len `0xB520/0xB528 -> 0x40E0/0x40E8` (31 each)" |
| key ptr / len (keep-inventory) | 0xB538 / 0xB540 | **0x4110 / 0x4118** (cap `0x4108`) | `docs/builds/2801/native-constants-znw-arena-b.md:43-44` "2801 realm-key setter `0x140456080` ... writes cap/ptr/len at `+0x4108/+0x4110/+0x4118`" |
| arena_keep_inventory.no_grave | 0x14030A124 | **0x1403AC1D8** | `docs/builds/2801/native-hooks-znw-arena-b.md:23` "`e8a3edccff` (`call 0x14007af80`)" |
| arena_keep_inventory.no_drain | 0x14030A192 | **0x1403AC1E5** | `docs/builds/2801/native-hooks-znw-arena-b.md:24` "`488d8c24a0000000` (`lea rcx,[rsp+0xa0]`)" |
| `NO_GRAVE_MODE` | 0 (write dword 0 at `[rsp+0x190]`) | **1** (`PEBBLE_ARENA_KEEP_INVENTORY_NO_GRAVE_MODE = 0x1`, clear `al`) | `docs/builds/2801/native-constants-znw-arena-b.md:30-31` "mode 0 writes here \| 2301 `lea rcx,[rsp+0x190]` at `0x14030a114`" / "the 2801 handler clears `al` (`ctx.rax &= !0xff`)" |
| `DRAINED_AT` | 0x100 | **0xA0** | `docs/builds/2801/native-constants-znw-arena-b.md:35,41` "`DRAINED_AT_2301` \| 0x100 \| slot 0 offset" / "`DRAINED_AT_2801` \| 0xa0 \| `PEBBLE_ARENA_KEEP_INVENTORY_DRAINED_AT` = `0xa0`" |
| creative_keep_inventory.test_entry | 0x1403BD96E | **0x14046237A** | `docs/builds/2801/native-hooks-znw-arena-b.md:25` "`e8a162f5ff` (`call 0x1403b8620`)" |
| creative_keep_inventory restore | 0x1403BEDB9 | **0x1404633EF** | `docs/builds/2801/native-hooks-znw-arena-b.md:26` "`418bb5e8be0100` (`mov esi,[r13+0x1bee8]`)" |
| creative_keep_inventory restore client register | `r12` (JmpContext 0x68) | **`r13` (slot `0x70`)** | `docs/builds/2801/native-hooks-znw-arena-b.md:26` "`PEBBLE_CREATIVE_KEEP_INVENTORY_RESTORE_CLIENT_SLOT = 0x70` (slot 0 = `r12`)" |
| creative_keep_inventory dealloc thunk | 0x141AE8C70 | **0x14228F840** | `docs/builds/2801/native-constants-znw-arena-b.md:75` "`GAME_DEALLOC_VA` \| 0x141ae8c70 -> 0x14228f840" |
| client inventory base | 0x1570 | **0x19750** | `docs/builds/2801/native-constants-znw-arena-b.md:70` "`CLIENT_INVENTORY` \| 0x1570 -> 0x19750" |
| inventory size | 0x400 | **0x418** | `docs/builds/2801/native-constants-znw-arena-b.md:71` "2801 `mov r8d,0x418` at `0x1404633e1`" |

#### Snowman actor record (`hub_snowman`)

| field | 2301 | 2801 | delta | evidence |
|---|---:|---:|---:|---|
| record stride | 0x2F0 | **0x2C8** | -0x28 | `docs/builds/2801/native-hooks-znw-markers.md:49-50` "The actor record has stride `0x2c8` (2301 `0x2f0`) and is shifted by `-0x28` as a whole (instruction-for-instruction comparison of the two constructors)" |
| kind | 0x2E2 | **0x2BA** | -0x28 | `docs/builds/2801/native-hooks-znw-markers.md:51` "kind `0x2e2 -> 0x2ba`" |
| live | 0x190 | **0x168** | -0x28 | same, `:51` "live `0x190 -> 0x168`" |
| walk | 0x2DC | **0x2B4** | -0x28 | same, `:51` "walk `0x2dc -> 0x2b4`" |
| id | 0x2D8 | **0x2B0** | -0x28 | same, `:51` "id `0x2d8 -> 0x2b0`" |
| position | 0x194 | **0x16C** | -0x28 | same, `:52` "position `0x194 -> 0x16c`" |
| yaw | 0x1A0 | **0x178** | -0x28 | same, `:52` "yaw `0x1a0 -> 0x178`" |
| home | 0x218 | **0x1F0** | -0x28 | same, `:52` "home `0x218 -> 0x1f0`" |
| steer target (x / y / z) | 0x230 / 0x234 / 0x238 | **0x208 / 0x20C / 0x210** | -0x28 | same, `:53` "steer target `0x230/0x234/0x238 -> 0x208/0x20c/0x210`" |
| timers | 0x224 / 0x228 | **0x1FC / 0x200** | -0x28 | same, `:53` "timers `0x224/0x228 -> 0x1fc/0x200`" |
| state | 0x2EC | **0x2C4** | -0x28 | same, `:54` "state `0x2ec -> 0x2c4`" |
| actor vector cap / ptr / len | 0x18A90 / 0x18A98 / 0x18AA0 | **0x19DC0 / 0x19DC8 / 0x19DD0** | - | `docs/builds/2801/native-hooks-znw-markers.md:47-48` "actor vector / ptr / len `0x18a90/0x18a98/0x18aa0 -> 0x19dc0/0x19dc8/0x19dd0`" |
| actor constructor | 0x140793970 | **0x1414DDA00** | - | `docs/builds/2801/native-hooks-znw-markers.md:48` "actor constructor `0x140793970 -> 0x1414dda00`" |
| manifest slots | `PEBBLE_HUB_SNOWMAN_ACTOR_STRIDE` 0x2f0, `..._ACTOR_KIND` 0x2e2, `..._GATE_LIVE` 0x190, `..._GATE_WALK_OFFSET` 0x2dc | **0x2c8, 0x2ba, 0x168, 0x2b4** | - | `docs/builds/2801/native-hooks-znw-markers.md:26-29` "`PEBBLE_HUB_SNOWMAN_ACTOR_STRIDE` \| 0x2f0 \| 0x2c8", "`PEBBLE_HUB_SNOWMAN_ACTOR_KIND` \| 0x2e2 \| 0x2ba", "`PEBBLE_HUB_SNOWMAN_GATE_LIVE` \| 0x190 \| 0x168", "`PEBBLE_HUB_SNOWMAN_GATE_WALK_OFFSET` \| 0x2dc \| 0x2b4" |
| right-click hook / immune hook | 0x14038BD72 / 0x14038B582 | **0x1404322AF / 0x140430E2C** | - | `docs/builds/2801/native-hooks-znw-markers.md:16,35` "`hub_snowman.rightclick` \| 0x14038bd72 \| **0x1404322af**" / "snowman-immune \| 0x14038b582 \| **0x140430e2c**" |
| actor speech callee | 0x140778070 | **0x1414DC580** | - | `docs/builds/2801/native-hooks-znw-markers.md:16` "the 2801 actor speech call (2301 `0x140778070`'s twin is `0x1414dc580`)" |

#### Potlings mob record (`hub_potlings`)

| field | 2301 | 2801 | evidence |
|---|---:|---:|---|
| record stride | 0x360 | **0x390** | `docs/builds/2801/offsets.md:433` (12 sites); `docs/builds/2801/pins-znw-markers-a.md:37` "record stride / kind / id \| 0x360 / 0x356 / 0x338 \| 0x390 / 0x37f / 0x360" |
| kind | 0x356 | **0x37F** | `docs/builds/2801/offsets.md:89` (51 sites) |
| id | 0x338 | **0x360** | `docs/builds/2801/offsets.md:117` (33 sites) |
| y / z | 0x1D4 / 0x1D8 | **0x1F8 / 0x1FC** | `docs/builds/2801/pins-znw-markers-a.md:38` "record y / z \| 0x1d4 / 0x1d8 \| 0x1f8 / 0x1fc" |
| mob registry | 0x3A80 | **0x10AF0** | `docs/builds/2801/offsets.md:38` (98 sites); `docs/builds/2801/pins-znw-markers-a.md:35` "registry \| 0x3a80 \| 0x10af0" |
| mob Vec container / ptr / len | 0x4C0 / 0x4D8 / 0x4E0 | **unchanged** `0x4C0 / 0x4D8 / 0x4E0` | `docs/builds/2801/pins-znw-markers-a.md:36` "**unchanged** (`0x4c0` / `0x4d8` / `0x4e0`)" |
| mob spawner | 0x140AEB110 | **0x1411BAC70** | `docs/builds/2801/pins-znw-markers-a.md:44` "mob spawner / record drop \| 0x140aeb110 / 0x14061e7f0 \| 0x1411bac70 / 0x140774a00" |
| per-record drop | 0x14061E7F0 | **0x140774A00** | same, `:44` |
| spawn caller | 0x14013DE30..0x14013ED03 | **0x14017F760..0x14018066A** | `docs/builds/2801/pins-znw-markers-a.md:48` "The 2801 spawn caller (`0x14017f760..0x14018066a`, the twin of 2301 `0x14013de30..0x14013ed03`)" |
| dispatch hook / resume / next message | 0x1403D3E31 / 0x1403D3E39 / 0x1403D2612 | **0x14048061B / 0x140480623 / 0x140476358** | `docs/builds/2801/pins-znw-markers-a.md:39` "dispatch hook / resume / next message \| 0x1403d3e31 / 0x1403d3e39 / 0x1403d2612 \| 0x14048061b / 0x140480623 / 0x140476358" |
| message cap / ptr / len | 0x258 / 0x260 / 0x268 | **0x2C8 / 0x2D0 / 0x2D8** | `docs/builds/2801/pins-znw-markers-a.md:40` "message cap / ptr / len \| 0x258 / 0x260 / 0x268 \| 0x2c8 / 0x2d0 / 0x2d8" |
| client slot / arm slot / displaced register | 0x40 / 0xD8 / `r13` | **0x40 / 0x168 / `rax`** (`SKIP_R13_SLOT` is 0) | `docs/builds/2801/pins-znw-markers-a.md:41` "client slot / arm slot / displaced register \| 0x40 / 0xd8 / `r13` \| 0x40 / 0x168 / `rax` (volatile, so `SKIP_R13_SLOT` is 0)" |
| hub_potlings.immune | 0x140CE211F (2301) | retired on 2801 too (`manifest-2801.json` = `[]`) | `docs/builds/2801/native-hooks-znw-markers.md:14` "retired on 2801 too (`manifest-2801.json` is `[]`, as on 2301)" |

#### Entry landing (`entry_landing`)

| field | 2301 | 2801 | evidence |
|---|---:|---:|---|
| place hook | 0x1403150F3 | **0x1403B94E6** | `docs/builds/2801/native-hooks-znw-arena-a.md:25` "`8b8424d8310000` (`mov eax,[rsp+0x31d8]`)" |
| place resume / function | - | **0x1403B94ED** / `0x1403B8620..0x1403BA581`, block `0x1403B94CA..0x1403B9603` | same, `:25` "`0x1403B94CA..0x1403B9603` (2301 world update `0x140314300`, block `0x1403150C7..0x140315206`)" |
| facing hook | 0x1403151FC | **0x1403B95F9** | same, `:26` "`c78774bc0100db0f4940` (`mov dword [rdi+0x1bc74],0x40490fdb`)" |
| facing resume / skip | - | **0x1403B9603** | same, `:26` "resume/skip `0x1403B9603 mov r14b,1`" |
| slot X / slot Z | 0x3350 / 0x3358 | **0x31D0 / 0x31D8** | `docs/builds/2801/native-constants-znw-arena-a.md:53` "`SLOT_X_2801` / `SLOT_Z_2801` \| `0x31D0` / `0x31D8` \| the landing slots (2301 `0x3350` / `0x3358`)" |
| realm kind | 0xB510 | **0x40D0** | `docs/builds/2801/native-constants-znw-arena-a.md:54` "`REALM_KIND_OFFSET_2801` \| `0x40D0`" |
| yaw | 0x19F18 | **0x1BC74** | `docs/builds/2801/native-constants-znw-arena-a.md:55` "`YAW_OFFSET_2801` \| `0x1BC74` \| drift: `0x19f18 -> 0x1bc74` (13 sites)" |
| facing value | - | **0x3FC90FDB** | `docs/builds/2801/native-hooks-znw-arena-a.md:26` "`PEBBLE_ENTRY_LANDING_FACING = 0x3FC90FDB`" |

### Not yet harvested / open on 2801

- **The user in game** (ladder rung 4) is open: "The user in game: every
  feature the live runs cannot see (the arena fight and keep-inventory, the
  sparring dummy's reactions as seen by a player, the styled chat as displayed,
  the online list, night vision, speed, signs, potlings, the backdrop)."
  (`docs/builds/2801/verification.md:28`, `:69-74`)
- **`hub_preview`**: the five section hooks (`section_count`, `section_draw`,
  `section_block`, `section_fog_near`, `section_fog_far`) are parked on 2801
  (as on 2001, 2103 and 2301): `native/manifest-2801.json` is `[]`
  (`docs/builds/2801/native-hooks-znw-flat.md:38-42`: "the five section hooks
  ... are parked and were not located on 2801").
- **`summon_1602.dot_s`**: parked on 2801; the drift candidate `0x14004B6DC` is
  byte 3 of the `lea rdi,[rsp+0x28]` at `0x14004b6d9`, not the chat-chain site
  (`docs/builds/2801/native-hooks-styled.md:40-48`).
- **`v_trigger.vanish`**: no 2801 manifest or constants; the base manifest is
  `"builds": ["1602"]` and the 1602 site has no evidenced 2801 twin
  (`docs/builds/2801/native-hooks-native-b.md:25`;
  `docs/builds/2801/native-constants-native-b.md:58-69`). Only mod skipped on
  2801 (`docs/builds/2801/verification.md:24`).
- **`profile_save.*`**: ported to 2301 and 2801 on 2026-12-31
  (`profile_save-2301.json` / `profile_save-2801.json`,
  `docs/builds/2801/native-hooks-profile-save.md`); still explicit-only -
  `--native-mods profile_save` - until a live run proves the capture and send
  hooks on 2801 (`docs/builds/2801/verification.md:78`).
- **Not in the source set at all (not yet harvested for 2801):** item / block /
  loot catalogue anchors, entity tables (mob-kind getter, death-cause, model
  keys, mob rules, multiplayer table) and any anchor not named above. The
  `docs/builds/2801/offsets.md` drift map covers 20,402 unique-signature
  function pairs only: "an offset that no matched function touches is `not
  covered` and must be found another way" (`docs/builds/2801/offsets.md:17-19`).
  The 2301 function ranges for the sim tick and the portal-block function are
  not recorded in the source files (their 2301 hook VAs are).
- **Full native sweep:** `python -m _re.native_check` (184 hook entries, 20,997
  field comparisons) first ended `result: FAIL (6 field mismatch(es))` - all 6
  in the `flat_world.superflat_*@2801` entries (`size_others`,
  `header_others`): the check's expected preserved-register tuple still
  hard-coded the 2301 dummy `rsp`. The expected model was made layout-aware
  (`znw mods/flat_world/native/native_check.py`), and the re-run of those
  entries and of the full sweep ended `result: PASS`
  (`docs/builds/2801/native-hooks-znw-flat.md`).

## Quick start after an update

```powershell
# explicit executable (the current default build's updater copy; 2301 was
# D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe)
python _re/harvest_offsets.py --exe "%APPDATA%\Pebble\updates\2026122801\Pebble\Pebble.exe" --json out.json

# default: newest %APPDATA%\Pebble\updates\<build>\Pebble\Pebble.exe (or PEBBLE_EXE)
python _re/harvest_offsets.py --json _re/harvested_<build>.json

# CI / current reference build: require the 1602 SHA-256 and every anchor
python _re/harvest_offsets.py --exe "D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe" --verify-1602
```

The harvester never patches the executable. It exits `0` when every anchor
resolves uniquely; with `--verify-1602` it also requires the SHA-256 to equal
`BUILD_1602_SHA256` and every anchor to match the 1602 reference values.
`--verify-1207` remains as a compatibility alias but now verifies the 1602 set.
Each anchor is reported `OK`, `CHANGED` (resolved uniquely but different from
the reference) or `ERROR` (pattern/table/function no longer resolves). On a new
build `CHANGED` is expected; `ERROR` names the locator that needs inspection.

The JSON report contains `build` (SHA-256, image base, size, every section's
VA/VirtualSize/raw size/cave VA/spare), `anchors` (value, expected 1602 value,
status, method, detail) and `tables` (VA, file offset, count, full decoded
entries).

### Applying a new harvest

1. Re-pin `SOURCE_SHA256`/`BUILD_SHA256` in the patchers and the
   `target_build` integer in `mods/clientside/src/build_pbmod.py`; update any
   hash-pinned tests. The launcher reads the Python mod definitions directly,
   so no `.pbmod` rebuild is needed; optional exports go to a fresh directory
   (`build_pbmod.py` refuses to overwrite existing `.pbmod` files).
2. Replace every VA/field offset from the report, using `cave.<section>` for
   stub bases; confirm the spare bytes still fit and remain zero before relying
   on a cave. `gold-stub` and `clear-stub` in `slash_prefix_1207.py` are
   `cave.idata + len(SPAWN_STUB)` and `+ len(GOLD_STUB)` (currently
   `0x142B65359` and `0x142B8EB00`).
3. Check fields embedded **inside stub byte arrays** (not just Python
   constants) and every baked relative call/jump displacement; rebuild or patch
   those whenever a target moves. Embedded fields include
   `slash_prefix_1207.py` (`field.spectator`, `field.coins`,
   `field.spawn_point`, `field.position`, `field.prev_position`,
   `field.velocity`, `field.cleared_state_offset`,
   `field.cleared_state_length`), `god_mode_1207.py` (`field.health`),
   `summon_1602.py` (mob container /
   registry / position offsets and spawn wrapper). The server-owned mods
   (chat_notice, hub_snowman, hub_speed, hub_night_vision, hub_online_list_style)
   live in `znw_pb-server/mods` (submodule `mods/znw`).
4. Re-run `--verify-1602`, the hash-pinned tests, and
   `mods\launch.cmd --dry-run` before shipping.

## Chat submit path and hooks

The connected chat-submit function is `.pdata` `0x14003A990..0x14004C614`.
The hook cluster is at `0x14003FB58`:

```text
0x14003fb58  48 8b bc 24 80 06 00 00   mov rdi, [rsp+0x680]        ; chat.slash_hook
0x14003fb60  83 b8 28 83 00 00 ff      cmp dword [rax+0x8328], -1  ; chat.tp_hook
0x14003fb67  0f 84 29 1b 00 00         je 0x140041696              ; chat.tp_offline
0x14003fb6d  48 85 ff                  test rdi, rdi               ; chat.tp_connected / chat.god_hook
0x14003fb70  74 0a                     je 0x14003fb7c
0x14003fb72  41 80 3f 2f               cmp byte [r15], 0x2f         ; chat.speed_hook
0x14003fb76  0f 84 2d 1b 00 00         je 0x1400416a9              ; chat.slash_target
0x14003fb7c  4c 89 f9                  mov rcx, r15                ; chat.summon_dot_hook
0x14003fb7f  48 89 fa                  mov rdx, rdi
0x14003fb82  e8 19 b6 6d 00            call 0x14071b1a0            ; chat.formatter
0x14003fb87  48 85 d2                  test rdx, rdx               ; chat.summon_dot_resume
0x14003fb8a  0f 84 27 72 00 00         je 0x140046db7              ; chat.epilogue
```

`field.connection_state = 0x8328` (1207: `0x39C8`) comes from the
`cmp dword [rax+0x8328], -1` displacement; the same compare appears in the
printer at `0x1402C37CC`.

### Hook sites: exact original bytes

| Hook | Site | Span | 1602 original bytes | Disassembly |
|---|---|---:|---|---|
| `chat.slash_hook` | 0x14003FB58 | 8 | `48 8B BC 24 80 06 00 00` | `mov rdi,[rsp+0x680]` |
| `chat.tp_hook` | 0x14003FB60 | 13 | `83 B8 28 83 00 00 FF 0F 84 29 1B 00 00` | `cmp dword [rax+0x8328],-1; je 0x140041696` |
| `chat.god_hook` | 0x14003FB6D | 5 | `48 85 FF 74 0A` | `test rdi,rdi; je 0x14003FB7C` |
| `chat.speed_hook` | 0x14003FB72 | 10 | `41 80 3F 2F 0F 84 2D 1B 00 00` | `cmp byte [r15],0x2F; je 0x1400416A9` |
| `chat.summon_dot_hook` | 0x14003FB7C | 11 | `4C 89 F9 48 89 FA E8 19 B6 6D 00` | `mov rcx,r15; mov rdx,rdi; call 0x14071B1A0` |

The mods replace each span with `E9 <rel32 to cave stub>` padded with `90` to
the span length (8 -> `E9` + 3x`90`, 13 -> `E9` + 8x`90`, 5 -> `E9`, 10 -> `E9` +
5x`90`, 11 -> `E9` + 6x`90`). The `rel32` depends on the stub address.

### Slash target and dispatcher entry

`chat.slash_target = 0x1400416A9` (1207: `0x14003B7A3`), 21 bytes:

```text
0x1400416a9  48 8b 4c 24 70   mov rcx, [rsp+0x70]
0x1400416ae  4c 89 fa         mov rdx, r15
0x1400416b1  49 89 f8         mov r8, rdi
0x1400416b4  e8 77 b8 02 00   call 0x14006cf30
0x1400416b9  e9 f9 56 00 00   jmp 0x140046db7
```

Bytes: `48 8B 4C 24 70 4C 89 FA 49 89 F8 E8 77 B8 02 00 E9 F9 56 00 00`.
`dispatcher.entry = 0x14006CF30` (1207: `0x1400685E0`).

## Command dispatcher and gates

`dispatcher.entry = 0x14006CF30`, `.pdata` `0x14006CF30..0x14006F1B1`. Adjacent
functions are separate helpers: `0x14006F1C0..0x14006F8F8` (teleport, below),
`0x14006F900..0x14006FF2B` and `0x14006FF30..0x14007039D`. The 1602 dispatcher
uses length-indexed jump tables, so it is much smaller than the 1207
`0x1400685E0..0x140073D0D` range.

### V-route hook

```text
0x14006cf7c  41 83 bc 24 28 83 00 00 ff   cmp dword [r12+0x8328], -1   ; dispatcher.v_hook
0x14006cf85  0f 84 ad 12 00 00            je 0x14006e238               ; dispatcher.v_offline
0x14006cf8b  49 8d 9c 24 f0 41 00 00      lea rbx, [r12+0x41f0]         ; dispatcher.v_connected
0x14006cf93  4d 8d b4 24 28 83 00 00      lea r14, [r12+0x8328]
```

Original hook bytes (15, longer than the 1207 13 because the compare uses `r12`
with a SIB/disp32 form):
`41 83 BC 24 28 83 00 00 FF 0F 84 AD 12 00 00`.
Replacement template: `E9 <rel32>` + 10x`90`; a port must preserve the full
9-byte compare and 6-byte `je` before testing for `/v`.

### Scalar gate patches

All bytes were read from the 1602 image.

| Patch | Site | Original | Replacement | Note |
|---|---:|---|---|---|
| operator-block-creative | 0x14006D25D | `75 47` | `90 90` | `jne` after `cmp al,1` |
| operator-block-flag | 0x14006D266 | `74 3E` | `90 90` | `je` after `cmp byte [rcx+0xB552],0` |
| day-night-creative | 0x14006D532 | `74 30` | `EB 30` | `je` -> `jmp`, target stays `0x14006D564` |
| time-weather-mode | 0x14006D562 | `74 31` | `90 90` | `je 0x14006D595` after `cmp [r12+0xB550],0` |
| time-weather-permission | 0x14006D56D | `75 26` | `90 90` | `jne 0x14006D595` after `cmp [r12+0x8130],1` |
| visit-mirror | 0x14006D8EF | `0F 84 E0 13 00 00` | `90 90 90 90 90 90` | `je 0x14006ECD5` after `cmp [r12+0x8568],0` |
| local-dispatch-in-test-realm | 0x14006D58F | `0F 84 CF 00 00 00` | `E9 D0 00 00 00 90` | `je 0x14006D664` -> `jmp 0x14006D664` |
| time-set-permission | 0x1400E4984 | `74 31` | `90 90` | `je 0x1400E49B7` after `test dil,dil` |
| home-mirror-gate | 0x14006E1F7 | `74 19` | `EB 19` | `je 0x14006E212` |

Operator block context (`0x14006D24A`):

```text
0x14006d24f  mov rcx,[rsp+0x48]
0x14006d254  movzx eax,byte [rcx+0xb550]     ; creative_mode
0x14006d25b  cmp al,1
0x14006d25d  jne 0x14006d2a6                ; <- NOP
0x14006d25f  cmp byte [rcx+0xb552],0        ; operator_flag
0x14006d266  je  0x14006d2a6                ; <- NOP
```

`/day`,`/night` then `/time`,`/weather` (`0x14006D529`):

```text
0x14006d529  cmp byte [r12+0xb550],1
0x14006d532  je  0x14006d564                ; <- EB 30
0x14006d534  jmp 0x14006d595
...
0x14006d559  cmp byte [r12+0xb550],0
0x14006d562  je  0x14006d595                ; <- NOP
0x14006d564  cmp byte [r12+0x8130],1        ; time_permission
0x14006d56d  jne 0x14006d595                ; <- NOP
```

### Summon hook

```text
0x14006d967  mov eax,0x6972662f ; xor eax,[rdi]     ; "/fri"
0x14006d96e  mov ecx,0x646e6569 ; xor ecx,[rdi+3]   ; "iend"
0x14006d976  or  ecx,eax
0x14006d978  je  0x14006dd6a
0x14006d97e  mov eax,0x6d6e752f ; xor eax,[rdi]     ; "/unm"
0x14006d985  mov ecx,0x6574756d ; xor ecx,[rdi+3]   ; "mute"
0x14006d98d  or  ecx,eax
0x14006d98f  0f 85 40 13 00 00            jne 0x14006ecd5   ; <- summon.hook
```

`summon.hook = 0x14006D98F`, original `0F 85 40 13 00 00`; replacement
`E9 <rel32> 90`.

### Epilogue and done

`dispatcher.v_done = 0x14006ECD5`: the `/clearchat` handler ends with
`jmp 0x14006ECD5` after clearing the chat vector at
`[r12+0x13850]`/`[r12+0x13858]` and zeroing `[r12+0x1688]`; the function's only
`ret` is at `0x14006ED09`.

`dispatcher.epilogue = 0x14006E870`: `mov rdx,[rsp+0x30]; test rdx,rdx;
je 0x14006ECD5; shl rdx,4; mov r8d,8; ...; call 0x141777B20 (free); jmp
0x14006ECD5`. The compiler split the old two-free block between `0x14006E870`
and `0x14006ECD5`, so the epilogue address is medium confidence while `v_done`
is certain.

## Magic Mirror gates: /tpa, /visit, /home, friends panel

Fields: `field.mirror_capability = 0x8568` (byte, written at `0x14034C3F0` in
the `PBFRTV` v4 arm), `field.home_mirror_state = 0x8570` (dword, `/home` arm)
and `field.test_owner = 0x8030` (byte, written at `0x14034F807` in the
`PBTEST` v4 arm).

| Anchor | 1602 site | 1602 original | Patch |
|---|---:|---|---|
| `unlock.visit_mirror` | 0x14006D8EF | `0F 84 E0 13 00 00` | `90` x6 |
| `tpa.home_mirror_gate` | 0x14006E1F7 | `74 19` | `EB 19` |
| `tpa.handler` | 0x1400E6540 | - | - |
| `tpa.handler_mirror_gate` | 0x1400E655E | `74 0A` | `90 90` |
| `tpa.handler_offline_branch_gate` | merged / UNKNOWN | - | - |
| `tpa.send_helper` | 0x1400E6A40 | - | - |
| `tpa.send_helper_mirror_gate` | 0x1400E6A72 | `75 18` | `EB 18` |
| `visit.helper` | 0x1400E6C10 | - | - |
| `visit.helper_mirror_gate` | 0x1400E6C1D | `80 B9 68 85 00 00 01 75 22` | `90` x9 |
| `friends.panel_flag` | 0x14036DDAE | `0F B6 AE 68 85 00 00` | `BD 01 00 00 00 90 90` |
| `friends.panel_gate` | 0x1403717CB | `80 B9 68 85 00 00 00` | `80 B9 68 85 00 00 FF` |

Details:

- `/visit`: `cmp byte [r12+0x8568],0; je 0x14006ECD5` - NOP6 falls through.
- `/home`: `cmp dword [r12+0x8570],1; je 0x14006E212`; otherwise item `0x1F4`
  (Magic Mirror) is checked via `0x14168AD60`. `EB 19` forces the action.
- `/tpa` handler gate: `cmp byte [rcx+0x8568],0; je 0x1400E656A` - NOP2 keeps the
  `test r14,r14` target-null guard reachable. Do **not** use `EB 2B`: it would
  jump to `0x1400E658B` and skip that guard.
- `/tpa` send helper: `cmp byte [rcx+0x8568],0; jne 0x1400E6A8C` - `EB 18`
  skips the item check. (Function+0x32 in both builds.)
- `/visit` helper: compare+branch pair at `0x1400E6C1D`/`0x1400E6C24` -
  NOP9 removes both; the branch otherwise goes to the zero-return failure path.
- Friends panel flag: `movzx ebp,byte [rsi+0x8568]` -> `mov ebp,1`; the gate
  compare `0xFF` makes the following `jne` skip the item check.
- The 1207 offline-branch mirror check is merged into the single 1602 `/tpa`
  handler gate; no separate 1602 site was found (exhaustive disp32 scan).
- Old strings are gone in 1602: `"Teleport requests need a Magic Mirror on this
  server."` does not occur. Only the UI help fragment `"Magic Mirror: /home"`
  at `0x1423693DD` and item name `"Magic Mirror"` at `0x14256A452` remain.

## Test realm and /time

`/test` is dispatched to `0x14016B780` (`test_realm.function`). Owner compare and
gate:

```text
0x14016b789  80 b9 30 80 00 00 01   cmp byte [rcx+0x8030], 1   ; field.test_owner
0x14016b790  75 14                  jne 0x14016b7a6            ; <- NOP2
0x14016b792  48 89 ce               mov rsi, rcx
0x14016b795  48 83 b9 28 80 00 00 00 cmp qword [rcx+0x8028], 0
0x14016b79d  74 11                  je 0x14016b7b0
0x14016b79f  c6 86 34 80 00 00 01   mov byte [rsi+0x8034], 1
```

The `/time` length-6 arm calls `0x1400E4610` (`time.set_function`, `.pdata`
`0x1400E4610..0x1400E4DA0`) at `0x14006DE0E`. Permission gate:

```text
0x1400e4981  40 84 ff      test dil, dil
0x1400e4984  74 31         je 0x1400E49B7     ; <- NOP2 (unlock.time_set_permission)
```

The separate local-dispatch gate at `0x14006D58F` sits after the test-realm
predicate `0x1406C4600` (which compares the realm text with `.creative-test:`):
`0x14006D58D test al,al; 0x14006D58F je 0x14006D664` (patch `E9 D0 00 00 00 90`).

## Creative inventory (rewritten in 1602)

The 1207 function `0x1402F3010` and its 206-entry relative jump table
`0x141F2F214` are gone. The feature now lives in `0x1403B70E0` (`.pdata`
`0x1403B70E0..0x1403B74D0`). The deny arm at `0x1403B71DC` is silent:
`C6 46 1C FF` writes sentinel `0xFF` at `[out+0x1C]` and returns; the old
refusal strings no longer exist.

### The 14 gates (all branch to deny block 0x1403B71DC)

`rbx` = client. Original bytes are exact.

| # | Site | Original bytes | Test |
|---:|---:|---|---|
| 1 | 0x1403B7135 | `0F 85 A1 00 00 00` | `[rbx+0xB550] != 1` -> deny |
| 2 | 0x1403B7142 | `0F 84 94 00 00 00` | `[rbx+0x14DF5] == 0` -> deny |
| 3 | 0x1403B714F | `0F 85 87 00 00 00` | `[rbx+0x14DF6] != 0` -> deny |
| 4 | 0x1403B715C | `75 7E` | `[rbx+0xB2A8] != 0` -> deny |
| 5 | 0x1403B7168 | `75 72` | `[rbx+0x86A0] != -1` -> deny |
| 6 | 0x1403B7174 | `75 66` | `[rbx+0x8660] != -1` -> deny |
| 7 | 0x1403B7180 | `75 5A` | `[rbx+0x8680] != -1` -> deny |
| 8 | 0x1403B7189 | `75 51` | `[rbx+0x8031] != 0` -> deny |
| 9 | 0x1403B7192 | `75 48` | `[rbx+0x8033] != 0` -> deny |
| 10 | 0x1403B719E | `75 3C` | `call 0x1406C4060; al != 0` -> deny |
| 11 | 0x1403B71AA | `74 30` | `[rbx+0x8570] == -1` -> deny |
| 12 | 0x1403B71B3 | `75 27` | `[rbx+0x8658] != 1` -> deny |
| 13 | 0x1403B71BC | `74 1E` | `[rbx+0x651B] == 0` -> deny |
| 14 | 0x1403B71C5 | `74 15` | `[rbx+0xB553] == 0` -> deny |

Gate 10's helper `0x1406C4060` compares the server/realm address string with
`.creative-test:` and returns 0 only on equality, i.e. that gate requires the
test realm. Two earlier branches: `0x1403B7100` `74 19` (connection state
`[client+0x8328] == -1` -> immediate success) and `0x1403B7119` `74 13`
(`early_gate`; helper `0x1406C57E0` returned false -> run the gates).

### Item path and catalogue

```text
0x1403B71C7  mov r15d, dword [rdi+0x14]      ; item id
0x1403B71CB  lea eax, [r15-0x2EE]            ; 0x2EE = 750   (range_check)
0x1403B71D2  movzx eax, ax
0x1403B71D5  cmp eax, 0xFD13
0x1403B71DA  jae 0x1403B71F4                 ; id in 1..749 -> continue
0x1403B71DC  mov byte [rsi+0x1C], 0xFF       ; deny (silent)
0x1403B7206  lea rdx, [rip+0x21BFD8B]        ; 0x142576F98 catalogue
0x1403B7217  cmp word [rax+rdx-0x10], r15w   ; record id must match
0x1403B722D  cmp r13d, 0x13A                 ; MINECART always denied
0x1403B7236  cmp r13d, 0x27D                 ; WIZARD_HAT always denied
```

- `creative_inventory.item_count = 749` (valid ids 1..749, bound 750).
- Catalogue `0x142576F98` (file offset `0x2575798`), 0x60-byte records; id word
  at `0x142576F88 + id*0x60`. Verified: id 1 -> `0x142576FE8` = 1, id 205 ->
  `0x14257BC68` = 205, id 749 -> `0x142588868` = 749, id 750 ->
  `0x1425888C8` = 27999 (array ends).
- Hard-denied: `0x13A` (314, `item.MINECART`) at `0x1403B722D` and `0x27D`
  (637, `item.WIZARD_HAT`) at `0x1403B7236`.
- Inventory check: `call 0x1406BF720` at `0x1403B72AE`.
- Fields: `field.creative_mode = 0xB550`, `field.operator_flag = 0xB552`,
  `field.operator_latch`/creative latch `= 0xB553` (read at `0x1403B71BE`,
  written at `0x14034E717`; the latch meaning is structural, not proven).
- Callers of `0x1403B70E0`: `0x1400D9D61` (shop/NPC trade), `0x140229EC9`
  (inventory UI), `0x14026A29B` (slot/stack transfer). All three test the deny
  sentinel and skip on deny.

Unlike 1207, there is no 206-entry whitelist to patch: every catalogue id 1..749
reaches the give path. A port either NOPs the 14 gate branches (faithful) or
NOPs the early gate `0x1403B7119` (minimal). The two hard-deny compares can be
NOP'd separately if MINECART/WIZARD_HAT should become creatable.

## Local handlers and hook sites

### Teleport routine 0x14006F1C0

`tp.teleport_routine` is called from the `/tp` arm at `0x14006E4FA`
(`E8 C1 0C 00 00`), after `/t`+`p` matching at `0x14006E4AE` and the
`[client+0x14DF4] == 1` check. `.pdata` `0x14006F1C0..0x14006F8F8`.

Prologue:
`41 57 41 56 41 55 41 54 56 57 55 53 48 81 EC E8 00 00 00`.

Position / previous-position / velocity stores at `0x14006F5D4`:

```text
F3 44 0F 11 86 50 45 01 00      movss [rsi+0x14550], xmm8
F3 0F 11 B6 54 45 01 00         movss [rsi+0x14554], xmm6
F3 0F 11 BE 58 45 01 00         movss [rsi+0x14558], xmm7
F3 44 0F 11 86 5C 45 01 00      movss [rsi+0x1455C], xmm8
F3 0F 11 B6 60 45 01 00         movss [rsi+0x14560], xmm6
F3 0F 11 BE 64 45 01 00         movss [rsi+0x14564], xmm7
48 C7 86 68 45 01 00 00 00 00 00  mov qword [rsi+0x14568], 0
```

State clear at `0x14006F64B`: `48 8D 8E 80 00 00 00` (`lea rcx,[rsi+0x80]`),
`41 B8 48 03 00 00` (`mov r8d,0x348`), `E8 7C 33 23 02` (call `0x1422A29E0`,
memcpy). The same reset appears at `0x140065759` in function
`0x1400655E0..0x140065853`.

### Max health 0x1400CF400

`heal.max_health` is a leaf getter `.pdata` `0x1400CF400..0x1400CF468`, client
in `rcx`, integer max health in `eax`:

```text
0x1400cf400  56                     push rsi
0x1400cf401  57                     push rdi
0x1400cf402  48 81 ec c8 00 00 00   sub rsp, 0xc8
0x1400cf409  48 89 ce               mov rsi, rcx
0x1400cf40c  48 8d 91 38 2d 01 00   lea rdx, [rcx+0x12d38]
```

It reads bonus stat `[rsi+0x14A44]` and clamps to at least 2. Five independent
callers use its result as the health cap, e.g. `0x1403239D4` (`cmp edi,eax;
cmovge edi,eax; mov [rsi+0x145A4],edi`) and `0x14006C71C`.

### Damage hook 0x1402A2BD0 / resume 0x1402A2BD6

`.pdata` `0x1402A2BD0..0x1402A65B4`. Original first three pushes:
`41 57 41 56 41 55` (`push r15; push r14; push r13`) -> `E9 <rel32> 90`.
Resume bytes at `0x1402A2BD6`:
`41 54 56 57 55 53 48 81 EC B8 03 00 00`.
This is the local damage path: health subtraction
`41 29 AD A4 45 01 00` at `0x1402A4D03`, hurt cooldown, knockback from
`0x14550`, death checks.

### Speed stat 0x1402D92A9 and tick hook 0x1402D92B9

```text
0x1402d92a4  E8 67 E0 FD FF              call 0x1402B7310
0x1402d92a9  F3 0F 11 86 EC 45 01 00     movss [rsi+0x145EC], xmm0   ; speed.stat_hook
0x1402d92b1  F3 0F 11 8E F0 45 01 00     movss [rsi+0x145F0], xmm1   ; speed.stat_resume
0x1402d92b9  48 8D 8C 24 90 02 00 00     lea rcx, [rsp+0x290]        ; tick.hook
0x1402d92c1  48 8B 94 24 18 01 00 00     mov rdx, [rsp+0x118]        ; tick.resume
```

`field.speed_stat = 0x145EC`, companion `0x145F0`. `0x1402B7310` computes the
movement speed: Speed Boots item id `0x133`, add `0.25` (`0x14234E274`), clamp
`0.25..1.5` (`0x14234E274` / `0x14234E29C`). The layout relation
`0x145EC = 0x14550 + 0x9C` matches the 1207 `0xE6C4 = 0xE628 + 0x9C`.

The tick hook is the `lea rcx,[rsp+0x290]` after the stores; it has no relation
to the old 1207 `mov rcx,[rsi+0xE2C0]` load, which is historical only.

### Mode apply 0x14031E5D0

`slash.mode_apply`, `.pdata` `0x14031E5D0..0x14031E962`, called from the
game-mode applier at `0x140344102` (`E8 C9 A4 FD FF`). Just before it:

```text
0x1403440f2  0F 94 81 51 B5 00 00   sete byte [rcx+0xB551]   ; field.spectator
0x1403440f9  41 0F 94 C0            sete r8b
0x1403440fd  84 DB                  test bl, bl
0x1403440ff  0F 95 C2               setne dl
0x140344102  E8 C9 A4 FD FF         call 0x14031E5D0
```

The same block clamps `[rcx+0x145A4]` to at least 1.

### Send wrapper 0x1406BF720

`v.send`, located by the `SEND_FUNC_PATTERN` (unique match):

```text
0x1406bf720  56                     push rsi
0x1406bf721  57                     push rdi
0x1406bf722  48 81 EC 58 01 00 00   sub rsp, 0x158
0x1406bf729  83 B9 D8 41 00 00 FF   cmp dword [rcx+0x41D8], -1
0x1406bf730  75 09                  jne ...
0x1406bf732  80 B9 93 77 00 00 00   cmp byte [rcx+0x7793], 0
0x1406bf739  74 14                  je ...
```

The 1207 fields `0x33C0`/`0x5B96` moved to `0x41D8`/`0x7793`; the wrapper shape
is unchanged.

## Client field table

| Field | 1602 | Evidence |
|---|---:|---|
| connection/parser state | 0x8328 | `cmp dword [rax+0x8328],-1` at 0x14003FB60 / 0x14006CF7C |
| creative/operator mode | 0xB550 | operator block 0x14006D254; `/time` gates 0x14006D529/0x14006D559; writer 0x140343F54 |
| operator flag | 0xB552 | `cmp byte [rcx+0xB552],0` at 0x14006D25F |
| operator/creative latch | 0xB553 | read 0x1403B71BE; written 0x14034E717 |
| test owner | 0x8030 | `cmp byte [rcx+0x8030],1` at 0x14016B789 |
| dispatch-path qword | 0x8028 | selects the chat_notice handler path; compared with 0 at 0x14016B795 |
| time permission | 0x8130 | `cmp byte [r12+0x8130],1` at 0x14006D564 |
| Magic Mirror capability | 0x8568 | mirror gates above; written 0x14034C3F0 |
| home mirror state / realm discriminant | 0x8570 | `/home` gate 0x14006E1EE; creative gate 11 |
| spectator flag | 0xB551 | `sete byte [rcx+0xB551]` at 0x1403440F2 |
| health | 0x145A4 | damage subtraction 0x1402A4D03; mode-applier clamp |
| speed stat | 0x145EC | `movss [rsi+0x145EC],xmm0` at 0x1402D92A9 |
| speed stat companion | 0x145F0 | `movss [rsi+0x145F0],xmm1` at 0x1402D92B1 |
| position (x,y,z) | 0x14550 | teleport stores 0x14006F5D4 |
| previous position | 0x1455C | teleport stores 0x14006F5D4 |
| velocity | 0x14568 | teleport zero store 0x14006F5D4 |
| cleared state base/length | 0x80 / 0x348 | `lea [rsi+0x80]` + `mov r8d,0x348` at 0x14006F64B |
| spawn point (canonical) | 0x1474C | world-spawn init 0x14005E2EF; realm copy 0x140251866 |
| spawn point (respawn anchor) | 0x14404 | respawn prefers it at 0x1400ED226 and falls back to 0x1474C; join write 0x140253D26 |
| coins | 0x12F68 | purchase deduction 0x1401E885C |
| fly capability | 0x14DF5 | mode applier 0x14031E60C (likely) |
| fly toggle | 0x1460B | motion flags2 bit 1, 0x1403B7610 |
| on ground | 0x14606 | motion flags2 bit 0, 0x1403B7619 |
| in water | 0x1460A | motion flags2 bit 2 compare at 0x1403B7622 |
| water depth | 0x14918 | float compared with 0.5 at 0x1403B762B |
| pose stage | 0xB94B | stage bits 3..5 of motion flags2 at 0x1403B763F |
| pose-motion latch | 0xB94A | PBMOTN v4 writer 0x14034F649; reader 0x1403B7866 |
| chat-channel latch | 0xB982 | PBCHST v4 writer 0x1403417FD; reader 0x140047CF6 |
| chat vector cap/ptr/len | 0x13848 / 0x13850 / 0x13858 | chat printer 0x1402C39AA; `/clearchat` handler |
| snowfolk vector cap/ptr/len | 0x10A58 / 0x10A60 / 0x10A68 | 0x1400DAD00 push helper; live Home/Hall shopkeeper records |
| snowfolk record position/yaw | +0x78 / +0x84 | live 0x90-byte snowman records |
| snowfolk record kind/variant/state | +0x8C / +0x8D / +0x88 | live records; kind 1 / variant 0 / state 0 = Snowman Shopkeeper |
| NPC actor vector cap/ptr/len | 0x130F8 / 0x13100 / 0x13108 | 0x140B85350 actor constructor; 0x2F0-byte actors |
| NPC actor position/home | +0x194 / +0x1EC / +0x218 | live 0x2F0-byte actors; +0x1EC is the moving position |
| NPC actor live/kind/walk | +0x190 / +0x2E2 / +0x2DC | kind 0 = snowman model; +0x2DC=1 enables wandering AI |

## String tables and catalogue anchors

Tables are arrays of 16-byte `(pointer, length)` records in `.rdata`; full
decoded entries are in the harvest JSON.

| Anchor | VA | File offset | Count | Notes |
|---|---:|---:|---:|---|
| `table.multiplayer` | 0x1425119F8 | 0x25101F8 | 13 | `/help /leaderboard /friends /home /list /realm /msg /r /tpa /tpaccept /mute /unmute /clearchat`; xref 0x1406A1E4D |
| `table.death_cause` | 0x14255FCD0 | 0x255E4D0 | 43 | 1207 had 42; `dwarf` inserted at index 3 |
| `table.model_keys` | 0x1425A6F58 | 0x25A5758 | 159 | 1207 had 161; 7 added, 9 removed |
| `table.mob_rules` | 0x142532C70 | 0x2531470 | 9 | `only hostile_pigs pose winged quiet_arrival solitary reverse_walkers sunlit_hoppers big_jelly` |
| `table.item_names` | 0x1425689C8 | 0x25671C8 | - | marker literal `stickStickcoalCoalappleApple` in the packed item pool |
| `slash.clearchat_string` | 0x1425119E8 | 0x25101E8 | - | standalone NUL-terminated `/clearchat` before the multiplayer table |

Model keys added in 1602: `horse`, `deer`, `crusher`, `copper_pipe`,
`stone_furnace`, `held_fishing_rod`, `fishing_bobber`. Removed: `firefly`,
`candle`, `genie_bottle`, `genie_bottle_glass`, `boss_door`, `keg`, `bumper`,
`burr`, `wreath`.

Catalogue ranges:

- `item.registry_init_start/end = 0x140BDE4A0..0x140BEC6A6`, from the
  `item ids out of order` assertion xref at `0x140BEC0E7`.
- `block.constructor_start = 0x140814980` (function
  `0x140814980..0x14082A59D`, 64-byte block records, first `air`/`Air` record at
  `0x1408149F2`). `block.constructor_stop` is **UNKNOWN** in 1602: the name map
  is built by the caller, so the old stop point has no unambiguous counterpart.

### Absent tables

- **help**: no command/description string table exists. The 1207 `table.help`
  (0x141F394B0, 78 pairs) and its duplicate (0x1421589F0) are gone; 1207 help
  substrings do not occur in the file. `/help`, `/?` and `/command` are
  implemented with inline fragments in the dispatcher (`/help` compare at
  `0x14006D821` -> printer `0x14006DFD8`), plus operator lines from
  `0x1403B6FD0`. `command.help_handler = 0x14006CF30` is therefore the
  dispatcher function, not a table-xref anchor.
- **summon**: no 36-entry name table exists. The 1207 `table.summon`
  (0x141F366B0) and duplicate (0x14221A9C8) are gone; `/summon` does not occur
  in the file (the only `summon` text is the gear description at
  `0x14238E967`). The 1602 mob-kind names are recovered from the getter at
  `0x140C79D10` (27-entry jump table at `0x14258EDDC`, kinds `0..26`; see
  `docs/src/entities/ENTITIES.md`). The `summon-1602` mod adds `.s <mob>`/`/summon` for
  those kinds using spawn routine `0x140CD6670`; there is no snowman mob kind
  (1602 snowmen are 0x90-byte snowfolk records in the client vector at
  `0x10A58`; see `docs/src/entities/ENTITIES.md`).

## Special hooks

### Chat channels 0x140047CFD

- Branch: `0x140047CFD`, original `0F 84 D2 02 00 00` (`je 0x140047FD5`).
- Latch `field.chat_channel_latch = 0xB982`, written by the PBCHST v4 handler
  at `0x1403417FD` (`mov byte [rax+0xB982],1`) and read at `0x140047CF6`
  (`cmp byte [rsi+0xB982],0`).
- Fallthrough builds the channel-aware message (send tag `0x39`, `call
  0x1406BF720` at `0x140047D78`); the `je` target sends the plain message (tag
  `0x37`, call at `0x14004800C`). NOPing the branch forces the channel path.

### Pose motion 0x1403B786D

- Branch: `0x1403B786D`, original `75 0E` (`jne 0x1403B787D`); replacement
  `90 90`.
- Builder `0x1403B7830..0x1403B78A5`, motion packer `0x1403B74D0`.
- Latch `field.pose_latch = 0xB94A`, written by the PBMOTN v4 handler at
  `0x14034F649` and read at `0x1403B7866` (`cmp byte [rdx+0xB94A],1`).
- Pose variant tags are `0x4C`/`0x4D` in 1602 (1207: `0x40`/`0x41`).

### Full illumination curve 0x1425F6FAB

- Curve VA: `0x1425F6FAB` (file offset `0x25F57AB`), `.rdata`. The 161-byte
  WGSL text is identical to 1207 and unique in the file; the patch is
  length-preserving. It is followed by `fn edge_fog_am`, so it is embedded
  shader source, not a table.

```wgsl
fn curve(l: vec3<f32>) -> vec3<f32> {
    let x = 1.0 - clamp(l, vec3<f32>(0.0), vec3<f32>(15.0)) / 15.0;
    return (1.0 - x) / (x * 3.0 + 1.0) * 0.95 + 0.05;
}
```

### Chat notice 0x140341AA1

- Hook: `0x140341AA1`, original 8 bytes `48 8B 84 24 C0 01 00 00`
  (`mov rax,[rsp+0x1C0]`). Resume: `0x140341AA9`, `83 38 FF`
  (`cmp dword [rax],-1`).
- Error server-message discriminant is `0x69` (tag store `0x14062F356`).
  Dispatcher function `0x14033B390..0x140367B54`; record tag at `[rsp+0x250]`,
  payload from `[rsp+0x258]`, client at `[rsp+0x70]`.
- Error String stack layout: **capacity `[rsp+0x258]`, pointer `[rsp+0x260]`,
  length `[rsp+0x268]`** (1207 stub: cap/ptr/len at 0x238/0x240/0x248, exactly
  +0x20).
- Printer `0x1402C37B0`, dealloc `0x141777B20`, continuation
  `0x14033E290` (the instruction after the loop-top poll call; jumping to
  `0x14033E27D` re-polls the queue mid-iteration and corrupts it).
- The arm is only reached when `[client+0x8028] == 0`; on the other path the
  Error String is dropped by the shared arm at `0x140353338`.
- The clientside marker rendering and Hub snowman/right-click/Online-list
  stubs are server-owned mods in `znw_pb-server/mods` (see their READMEs).
  The game-side facts above (error arm, stack layout, printer, dealloc,
  continuation) are what those mods build on.

## Anchor reference

Generated from the 1602 harvest report (`--verify-1602`: all anchors `OK`).

| anchor | 1602 value | locator |
|---|---:|---|
| `cave.text` | `0x1422A3F70` | .text VA + VirtualSize |
| `cave.text.spare` | `0x90` | .text raw size - VirtualSize |
| `cave.data` | `0x14233B3B0` | .data VA + VirtualSize |
| `cave.data.spare` | `0x50` | .data raw size - VirtualSize |
| `cave.rdata` | `0x1429105B0` | .rdata VA + VirtualSize |
| `cave.rdata.spare` | `0x50` | .rdata raw size - VirtualSize |
| `cave.pdata` | `0x1429A25CC` | .pdata VA + VirtualSize |
| `cave.pdata.spare` | `0x34` | .pdata raw size - VirtualSize |
| `cave.xdata` | `0x142B5E640` | .xdata VA + VirtualSize |
| `cave.xdata.spare` | `0x1C0` | .xdata raw size - VirtualSize |
| `cave.idata` | `0x142B6525C` | .idata VA + VirtualSize |
| `cave.idata.spare` | `0x1A4` | .idata raw size - VirtualSize |
| `cave.tls` | `0x142B66010` | .tls VA + VirtualSize |
| `cave.tls.spare` | `0x1F0` | .tls raw size - VirtualSize |
| `cave.rsrc` | `0x142B75580` | .rsrc VA + VirtualSize |
| `cave.rsrc.spare` | `0x80` | .rsrc raw size - VirtualSize |
| `cave.reloc` | `0x142B8E794` | .reloc VA + VirtualSize |
| `cave.reloc.spare` | `0x6C` | .reloc raw size - VirtualSize |
| `cave.reloc_tail` | `0x142B8E800` | .reloc mapped zero tail start |
| `cave.reloc_tail.spare` | `0x800` | .reloc mapped zero tail size |
| `chat.slash_hook` | `0x14003FB58` | chat submit cluster invariant prefix |
| `field.connection_state` | `0x8328` | cmp dword [client+disp], -1 in chat cluster |
| `chat.tp_hook` | `0x14003FB60` | chat cluster +8 |
| `chat.tp_offline` | `0x140041696` | je target at tp hook |
| `chat.tp_connected` | `0x14003FB6D` | instruction after tp-hook je |
| `chat.god_hook` | `0x14003FB6D` | same site as tp_connected |
| `chat.speed_hook` | `0x14003FB72` | cmp byte [r15],'/' after god hook |
| `chat.slash_target` | `0x1400416A9` | je target for '/' input |
| `chat.summon_dot_hook` | `0x14003FB7C` | plain-chat formatter call site |
| `chat.formatter` | `0x14071B1A0` | call target in plain-chat path |
| `chat.summon_dot_resume` | `0x14003FB87` | instruction after formatter call |
| `chat.epilogue` | `0x140046DB7` | jmp target after dispatcher call |
| `dispatcher.entry` | `0x14006CF30` | call target from slash dispatch target |
| `command.help_handler` | `0x14006CF30` | /help dispatcher function |
| `dispatcher.v_hook` | `0x14006CF7C` | v-route pattern in dispatcher |
| `dispatcher.v_offline` | `0x14006E238` | je target at v hook |
| `dispatcher.v_connected` | `0x14006CF8B` | v-route pattern +0x0f |
| `unlock.operator_block_creative` | `0x14006D25D` | jne after cmp al,1 |
| `field.creative_mode` | `0xB550` | cmp byte [client+disp],0 for /time,/weather |
| `unlock.operator_block_flag` | `0x14006D266` | je after operator flag compare |
| `field.operator_flag` | `0xB552` | cmp byte [client+disp],0 in operator gate |
| `unlock.day_night_creative` | `0x14006D532` | je after creative flag compare for /day,/night |
| `unlock.time_weather_mode` | `0x14006D562` | je after creative flag compare for /time,/weather |
| `unlock.time_weather_permission` | `0x14006D56D` | jne after permission byte compare for /time,/weather |
| `field.time_permission` | `0x8130` | cmp byte [client+disp],1 for /time,/weather |
| `unlock.visit_mirror` | `0x14006D8EF` | je after mirror compare in /visit arm |
| `field.mirror_capability` | `0x8568` | cmp byte [client+disp],0 in friends panel |
| `unlock.local_dispatch_in_test_realm` | `0x14006D58F` | je after test-realm predicate call |
| `tpa.home_mirror_gate` | `0x14006E1F7` | je after home mirror-state compare |
| `field.home_mirror_state` | `0x8570` | cmp dword [client+disp],1 in /home gate |
| `dispatcher.epilogue` | `0x14006E870` | dispatcher epilogue pattern |
| `dispatcher.v_done` | `0x14006ECD5` | je target in dispatcher epilogue |
| `tpa.handler_mirror_gate` | `0x1400E655E` | je after mirror compare in tpa handler |
| `tpa.handler` | `0x1400E6540` | function containing tpa handler mirror gate |
| `tpa.send_helper_mirror_gate` | `0x1400E6A72` | jne after mirror compare in tpa send helper |
| `tpa.send_helper` | `0x1400E6A40` | function containing tpa send-helper gate |
| `visit.helper_mirror_gate` | `0x1400E6C1D` | cmp byte [client+disp],1 ; jne in visit helper |
| `visit.helper` | `0x1400E6C10` | function containing visit-helper gate |
| `friends.panel_flag` | `0x14036DDAE` | movzx byte [client+disp] in friends panel |
| `friends.panel_gate` | `0x1403717CB` | cmp byte [client+disp],0 in friends panel |
| `test_realm.owner_gate` | `0x14016B790` | jne after owner byte compare |
| `test_realm.function` | `0x14016B780` | function containing test-realm owner gate |
| `field.test_owner` | `0x8030` | cmp byte [client+disp],1 in test-realm gate |
| `unlock.time_set_permission` | `0x1400E4984` | je after test dil,dil in /time set function |
| `time.set_function` | `0x1400E4610` | function containing /time set permission gate |
| `creative_inventory.function` | `0x1403B70E0` | function containing creative item range check |
| `creative_inventory.range_check` | `0x1403B71CB` | item range check instruction |
| `creative_inventory.item_count` | `0x2ED` | item id bound in range check minus one |
| `creative_inventory.catalogue` | `0x142576F98` | lea rdx,[rip+disp] target in creative item path |
| `creative_inventory.early_gate` | `0x1403B7119` | je after connection/helper predicate |
| `creative_inventory.hard_deny_minecart` | `0x1403B722D` | je deny for MINECART |
| `creative_inventory.hard_deny_wizard_hat` | `0x1403B7236` | je deny for WIZARD_HAT |
| `creative_inventory.gates` | `[0x1403B7135, 0x1403B7142, 0x1403B714F, 0x1403B715C, 0x1403B7168, 0x1403B7174, 0x1403B7180, 0x1403B7189, 0x1403B7192, 0x1403B719E, 0x1403B71AA, 0x1403B71B3, 0x1403B71BC, 0x1403B71C5]` | conditional branches to deny block 0x1403b71dc (14 sites) |
| `field.fly_capability` | `0x14DF5` | cmp byte [client+disp],0 before spectator/creative gates |
| `field.position` | `0x14550` | movss stores in coordinate teleport routine |
| `field.prev_position` | `0x1455C` | second movss store group in teleport routine |
| `field.velocity` | `0x14568` | zeroed qword store in teleport routine |
| `tp.teleport_routine` | `0x14006F1C0` | function containing coordinate teleport stores |
| `field.cleared_state_offset` | `0x80` | lea rcx,[client+disp] before state clear memcpy |
| `field.cleared_state_length` | `0x348` | mov r8d,imm before state clear memcpy |
| `heal.max_health` | `0x1400CF400` | max-health getter prologue pattern |
| `god.damage_hook` | `0x1402A2BD0` | damage function prologue pattern |
| `god.damage_resume` | `0x1402A2BD6` | first three pushes overwritten by damage hook |
| `slash.mode_apply` | `0x14031E5D0` | game-mode state applier prologue |
| `field.spectator` | `0xB551` | sete byte [client+disp] in game-mode state update |
| `field.speed_stat` | `0x145EC` | first movss [client+disp],xmm0 in speed stat store |
| `field.speed_stat_companion` | `0x145F0` | second movss [client+disp],xmm1 in speed stat store |
| `speed.stat_hook` | `0x1402D92A9` | first speed stat store instruction |
| `speed.stat_resume` | `0x1402D92B1` | second speed stat store instruction |
| `tick.hook` | `0x1402D92B9` | lea rcx,[rsp+0x290] after speed stores |
| `tick.resume` | `0x1402D92C1` | instruction after tick hook candidate |
| `field.fly_toggle` | `0x1460B` | movzx byte [client+disp] packed into motion flags2 |
| `field.on_ground` | `0x14606` | or dl,[client+disp] on-ground bit in pose builder |
| `field.spawn_point` | `0x1474C` | qword store [client+disp] from world spawn |
| `field.spawn_point_respawn` | `0x14404` | movsd [client+disp] in respawn placement |
| `field.coins` | `0x12F68` | coins field reset sequence |
| `field.health` | `0x145A4` | health initialisation store |
| `field.chat_channel_latch` | `0xB982` | cmp byte [client+disp],0 before chat send branch |
| `chat_channels.branch` | `0x140047CFD` | je branch selecting channel-aware chat send |
| `field.pose_latch` | `0xB94A` | cmp byte [client+disp],1 before pose motion branch |
| `pose_motion.branch` | `0x1403B786D` | jne branch skipping motion packer |
| `chat.unavailable_emitter` | `0x14006EC8A` | lea rdx,[rip+disp] to unknown-command template |
| `chat.printer` | `0x1402C37B0` | last call target inside unknown-command emitter |
| `v.send` | `0x1406BF720` | send-function prologue pattern |
| `full_illumination.curve` | `0x1425F6FAB` | embedded terrain WGSL curve function |
| `table.multiplayer` | `0x1425119F8` | string table multiplayer |
| `table.multiplayer.count` | `0xD` | multiplayer table entries |
| `slash.clearchat_string` | `0x1425119E8` | standalone NUL-terminated /clearchat literal in .rdata |
| `table.death_cause` | `0x14255FCD0` | string table death_cause |
| `table.death_cause.count` | `0x2B` | death-cause table entries |
| `table.model_keys` | `0x1425A6F58` | string table model_keys |
| `table.model_keys.count` | `0x9F` | model-key table entries |
| `table.mob_rules` | `0x142532C70` | string table mob_rules |
| `table.mob_rules.count` | `0x9` | MobRules field entries |
| `table.item_names` | `0x1425689C8` | item name/token literal marker |
| `item.registry_init_start` | `0x140BDE4A0` | function containing 'item ids out of order' xref |
| `item.registry_init_end` | `0x140BEC6A6` | end of item registry initializer from .pdata |
| `block.constructor_start` | `0x140814980` | function containing initial air/Air record builder |

## Build 2103 (ported mods)

Build `2026122103` (SHA-256 `3781888abfâ€¦`) is registered in
`mods/clientside/src/builds.py`. The five mods below declare a `BUILDS["2103"]`
table; every original below was re-read from the pristine 2103 image. Field
shifts from 2001: creative `0xB354 -> 0xB294`, operator `0xB357 -> 0xB297`,
creative latch `0xB358 -> 0xB295`, time permission `0x6912 -> 0x6852`,
test owner `0x67F0 -> 0x6730`, mirror capability `0x6DB8 -> 0x6CF8`,
home mirror state `0x6DC0 -> 0x6D00`, fly capability `0x1A3E9 -> 0x1A389`,
pose latch `0xC68A -> 0xC69A`.

| mod / patch | VA | original -> patch |
|---|---|---|
| creative-unlocker / operator-block-creative | `0x14040066F` | `75 48` -> `90 90` |
| creative-unlocker / operator-block-flag | `0x140400678` | `74 3F` -> `90 90` |
| creative-unlocker / day-night-creative | `0x140400C2B` | `74 2E` -> `EB 2E` |
| creative-unlocker / time-weather-mode | `0x140400C59` | `74 2D` -> `90 90` |
| creative-unlocker / time-weather-permission | `0x140400C62` | `75 24` -> `90 90` |
| creative-unlocker / visit-mirror | `0x140400E6D` | `0F 84 2C 1F 00 00` -> 6 x `90` |
| creative-unlocker / local-dispatch-in-test-realm | `0x140400C82` | `0F 84 D8 00 00 00` -> `E9 D9 00 00 00 90` |
| creative-unlocker / creative-inventory-gate-1..16 | `0x14046D93E`, `-2 0x14046D94B`, `-3 0x14046D958`, `-4 0x14046D965`, `-5 0x14046D975`, `-6 0x14046D985`, `-7 0x14046D995`, `-8 0x14046D99E`, `-9 0x14046D9A7`, `-10 0x14046D9BC`, `-11 0x14046D9CB`, `-12 0x14046D9DA`, `-13 0x14046D9E5`, `-14 0x14046D9EE`, `-15 0x14046D9F7`, `-16 0x14046DA00` | each branch to deny `0x14046DA15` NOPed; gate-12 `75 0B` -> `EB 0B` |
| creative-unlocker / creative-inventory-hard-deny-1 | `0x14046DA6C` | `74 A7` -> `90 90` |
| creative-unlocker / creative-inventory-hard-deny-2 | `0x14046DA55` | `48 BA 01 00 58 01 82 00 00 00` -> `48 BA 00 00 58 01 82 00 00 00` |
| test-realm / test-realm-owner-gate | `0x1401A3430` | `75 14` -> `90 90` |
| tpa-unlocker / tpa-mirror-gate | `0x140104F3E` | `74 0A` -> `90 90` |
| tpa-unlocker / tpa-send-helper-mirror-gate | `0x140105452` | `75 18` -> `EB 18` |
| tpa-unlocker / visit-helper-mirror-gate | `0x1401055FD` | `80 B9 F8 6C 00 00 01 75 22` -> 9 x `90` |
| tpa-unlocker / home-mirror-gate | `0x140401D4B` | `74 18` -> `EB 18` |
| tpa-unlocker / friends-panel-mirror-flag | `0x14040F92C` | `44 0F B6 B8 F8 6C 00 00` -> `41 BF 01 00 00 00 90 90` |
| tpa-unlocker / friends-panel-mirror-gate | `0x140412ECB` | `80 B8 F8 6C 00 00 00` -> `80 B8 F8 6C 00 00 FF` |
| pose-motion / pose-motion-branch | `0x1403FFEA4` | `74 2A` -> `90 90` |
| no-splash / hide-splash-window | `0x140D84B06` | `41 B9 00 00 80 90` -> `41 B9 00 00 80 80` |

Creative-inventory anchors: function `0x14046D8C0`, deny block `0x14046DA15`,
catalogue `0x142EB1E90` (755 entries, bound `0x2F4`). Test-realm handler
`0x1401A3420`. Pose builder `0x1403FFC50`. Splash dialog function
`0x140D84A30` (the 2001 `0x14098F450` equivalent).

### Entity / mob / actor anchors (2103)

> Derived from the 2103 exe SHA-256 `3781888a...`. Details and evidence:
> [`docs/builds/2103/entities.md`](../builds/2103/entities.md),
> [`mob-spawn.md`](../builds/2103/mob-spawn.md).

| item | 2001 | 2103 |
|---|---:|---:|
| mob-kind name getter | `0x140A481F0` | `0x140B2F3F0` |
| mob-kind jump table | `0x1426F095C` | `0x142761E2C` |
| mob-kind generic lengths / pointers | `0x142711570` / `0x142711580` | `0x14277D8A0` / `0x14277D8B0` |
| death_cause table (43) | `0x1427029C8` | `0x142786F28` |
| model_keys (159) | `0x14273AD60` | `0x142777810` |
| mob_rules (9) | `0x142E59468` | `0x142ED4168` |
| multiplayer commands (12) | `0x14276E3F0` | `0x14272E918` |
| mob spawner | `0x140ABBF00` | `0x140B8D950` |
| mob damage core | `0x140AC82F0` | `0x140B99C50` |
| critter spawner | `0x140A889A0` | `0x140B57440` |
| message sender | `0x140FC7220` | `0x1407A1AF0` |
| damage/death | `0x140300760` | `0x1403079B0` |
| actor speech | `0x140A51E50` | `0x140797430` |
| mob container (client) | `+0x4C0` | `+0x4C0` (Vec `+0x10/+0x18/+0x20`) |
| mob registry (client) | `+0xFBF0` | `+0xF820` |
| critter manager (client) | `+0x18AB8` | `+0x186E8` |
| NPC actor vector (cap/ptr/len) | `+0x18C38/+0x18C40/+0x18C48` | `+0x18868/+0x18870/+0x18878` |
| roster vector (cap/ptr/len) | `+0xB728/+0xB730/+0xB738` | `+0xB668/+0xB670/+0xB678` |
| snowfolk vector (cap/ptr/len) | `+0x16830/+0x16838/+0x16840` | `+0x16460/+0x16468/+0x16470` |
| DeathOrigin record | `+0x19648` | `+0x195E8` |
| mob record size | `0x360` | `0x360` |
| mob record kind / variant / id / health | `+0x356/+0x355/+0x338/+0x1FC` | `+0x356/+0x355/+0x338/+0x1FC` |
| critter record size | `0x408` | `0x408` |

The 2103 deltas are **not uniform**: `-0xC0` in the `0x5xxx-0xBxxx` client
region, `-0x60` in `0x19xxx`, `-0x3D0` in `0x18xxx`, `+0x10` for the pose latch.

### Items / blocks / loot anchors (2103)

Full derivation and 2001 -> 2103 diffs: [`docs/builds/2103/items.md`](../builds/2103/items.md),
[`blocks.md`](../builds/2103/blocks.md), [`loot-tables.md`](../builds/2103/loot-tables.md).
`.rdata` in 2103 is RVA `0x26DF000` / raw `0x26DD800`.

| anchor | 2103 VA | note |
|---|---:|---|
| `item.name_table` | `0x142732150` | `stickStickcoalCoal` marker, file `0x2730950` |
| `item.record_table` | `0x142EB7E38` | 500 records, ids 256-755, stride `0x60`, 8-mod-16 aligned |
| `item.registry_init_start` | `0x1407D9BA0` | .pdata function containing the `item ids out of order` xref |
| `item.registry_init_end` | `0x1407E8434` | size `0xE894` |
| `item.ids_out_of_order` | `0x142734459` | xref `0x1407E7E46` |
| `item.creative_catalogue` | `0x142EB1E80` | 755 entries, stride `0x60`, id word at `+0x50` |
| `creative_inventory.function` | `0x14046D8C0` | end `0x14046DD15` |
| `creative_inventory.hard_deny_mask` | `0x14046DA55` | `movabs rdx,0x8201580001`, ids `0x27D..0x2A4` |
| `creative_inventory.hard_deny_id` | `0x14046DA6C` | `cmp r15d,0x13A` |
| `block.string_pool` | `0x142F178D0` | `airAir`, file `0x2F160D0` |
| `block.constructor_start` | `0x141A90AA0` | .pdata, end `0x141AA6FE8` |
| `block.registry_ptr` / `len` | `0x142649548` / `0x142649550` | lookup `0x140935F2F` / `0x140935F36` |
| `block.lookup` | `0x140935E70` | 9 decode copies |
| `block.copy_list` | `0x142732A72` | 38 u16, duplicate `0x142F19058` |
| `loot.roller` | `0x1403AA3A0` | `src_loot_rs_596`, end `0x1403AD7B7` |
| `loot.chest_state_cmp` | `0x1403AA707`, `0x1403AB5F4`, `0x1403AB7BC` | `cmp eax,0x1b80` |
| `loot.main_item_table` | `0x142731028` | 56 u16 |
| `loot.second_item_table` | `0x1427310E0` | 12 u16 |
| `loot.weighted_table` | `0x142E01CC0` | ids `500 800 950 995` |
| `loot.weight_block` | `0x142727DB0` | rows 0-14 identical to 2001 |
| `loot.chest_filter` | `0x142703E68`, `0x14272DF48`, `0x142E1DEB0`, `0x142EDA880` | `339 340 341 342 344 343 615 616` |
| `loot.tier_array` | `0x142DE0730` | 18-byte tier array |


## Historical 1207 baseline

Build `2026121207` (SHA-256
`8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610`)
is the previous reference. Values still visible in `*_1207.py` filenames and
comments belong to it: chat cluster `0x140038E0F`, dispatcher entry
`0x1400685E0`, connection state `0x39C8`, creative function `0x1402F3010`
with a 206-entry table at `0x141F2F214`, help table `0x141F394B0` (78 pairs),
summon table `0x141F366B0` (36), death causes 42, model keys 161. Do not reuse
any 1207 value: the field deltas are not uniform (e.g. mirror fields +0x49A8,
test owner +0x48A0, position cluster +0x5F28).

## Limitations

- Locators are semantic patterns, not a full decompiler. If an update changes
  code shape, `harvest_offsets.py` reports `ERROR` for that anchor even if the
  feature still exists; inspect the locator and update the pattern.
- `dispatcher.epilogue = 0x14006E870` is medium confidence (the compiler split
  the old two-free block between `0x14006E870` and `0x14006ECD5`);
  `dispatcher.v_done = 0x14006ECD5` is certain. `field.fly_capability = 0x14DF5`
  is a semantic match by the mode-apply routine, not proven by a separate
  capability getter.
- The 1602 checkers `_re/entity_catalog.py` and `_re/entity_kinds.py` verify
  the entity tables and mob-kind getter against the pinned 1602 build; the
  older item/block/command catalogue tools remain pinned to 1207 and are
  historical unless re-run on a 1207 binary.

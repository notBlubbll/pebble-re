# Client offsets and re-harvesting

Address map for the clientside mods and the documented RE catalogues, plus the
procedure for re-deriving every anchor after a Pebble update. All addresses in
this file are **image-base VAs** for build `2026121602` (`Pebble.exe`, image base
`0x140000000`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
45,645,824 bytes). Mod filenames still end `*_1207.py`, but their patchers and
constants now target this build.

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
`mods/clientside/src/builds.py`. Builds other than 1602 are not ported yet, so
every address below is still the 1602 one.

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

## Quick start after an update

```powershell
# explicit executable (recommended for this installed build)
python _re/harvest_offsets.py --exe "D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe" --json out.json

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

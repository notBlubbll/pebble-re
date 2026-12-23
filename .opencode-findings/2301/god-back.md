# 2301 port: god-mode and back-command

Worktree `pebble-re-2301-pins-god`, branch `2301-pins-god`.
Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`,
SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
size 54,808,064, ImageBase 0x140000000.

Every VA below was read from the 2301 exe; every client field was matched at
its own 2301 instruction against the 2103 instruction it replaces.

## Hook sites and original bytes (2301)

| patch | 2301 VA | bytes at VA | how found |
|---|---:|---|---|
| god chat-hook | 0x140078FC6 | `488d842490010000` (`lea rax,[rsp+0x190]`) | brief chain anchor; next insn 0x140078FCE `48898424c0030000` (`mov [rsp+0x3c0],rax`); identical displaced instruction to 2103 |
| god damage-hook | 0x140306950 | `415741564155` (`push r15; push r14; push r13`) | brief anchor; function prologue, resume +6 = 0x140306956 |
| back chat-hook | 0x140078F1F | `84c00f8541040000` (`test al,al; jne 0x140079368`) | brief chain anchor; jne target = EPILOGUE 0x140079368, resume +8 = 0x140078F27 |
| back kill entry | 0x140306950 / resume 0x140306956 | same damage function | enters past god's guard |

Other 2301 anchors used: PRINTER 0x14032B0A0, MAX_HEALTH 0x1400E93F0,
EPILOGUE 0x140079368.

## Client field shifts (2103 -> 2301)

All proven in the 2301 damage function 0x140306950 (rsi = client), except the
realm key. 2103 instructions are from the 2103 damage function 0x1403079B0.

| field | 2103 | 2301 | 2301 instruction |
|---|---:|---:|---|
| DEAD | 0x19DF8 | **0x19FB0** | `0x1403069B4` `80b9b09f010000` `cmp byte [rcx+0x19fb0],0` (2103 0x140307A14 at 0x19df8); also `0x140309319` `c686b09f010001` `mov byte [rsi+0x19fb0],1` |
| HURT_COOLDOWN | 0x19D98 | **0x19F50** | `0x1403069C1` `f30f1086509f0100` `movss xmm0,[rsi+0x19f50]` (2103 0x140307A21 at 0x19d98); `0x140308DFD` writes 0x3f000000 |
| HEALTH | 0x19D90 | **0x19F48** | `0x140308DF7` `29ae489f0100` `sub dword [rsi+0x19f48],ebp`; `0x140308FB0`/`0x140309284` `cmp dword [rsi+0x19f48],0`; `0x14030930F` zeroes it |
| POSITION | 0x19D3C | **0x19EF4** | `0x140306C52` `subss xmm8,[rsi+0x19ef4]`; `0x140307057` `movsd xmm5,[rsi+0x19ef4]`; `0x1403071C2` `lea rax,[rsi+0x19ef4]` |
| PREVIOUS | 0x19D48 | **0x19F00** | `0x14030705F` `f2440f10ae009f0100` `movsd xmm13,[rsi+0x19f00]` |
| VELOCITY | 0x19D54 | **0x19F0C** | `0x140307136` `f20f108e0c9f0100` `movsd xmm1,[rsi+0x19f0c]`; `0x14030714D` writes it |
| FLY_CAPABILITY | 0x1A389 | **0x1A541** | `0x1403069F9` `80be41a5010000` `cmp byte [rsi+0x1a541],0` (creative-fly guard) |
| FLY_TOGGLE | 0x1A38A | **0x1A542** | `0x140306A06` `80be42a5010000` `cmp byte [rsi+0x1a542],0` |
| REALM_OFFSET (god Hall discriminant) | 0x6D00 | **0xB510** | `0x140309675` `83be10b50000ff` `cmp dword [rsi+0xb510],-1` + `0x14030967E` `lea rcx,[rsi+0xb510]` + `0x1403096EC` `mov r8,[rsi+0xb528]` + `0x140309703` `mov rcx,[rsi+0xb520]`; 2103 twin at 0x14030A6D5 (`cmp dword [rsi+0x6d00],-1`, `[rsi+0x6d18]`, `[rsi+0x6d10]`) |
| DEATH_POS | 0x195E8 | **0x197A0** | `0x140309A51` `488dbba0970100` `lea rdi,[rbx+0x197a0]`; then `[rdi]`/`[rdi+8]`/`[rdi+0xc]` get the saved position. 2103 twin 0x14030AAB1 `lea rdi,[rbx+0x195e8]` |
| DEATH_REALM_LEN | 0x195F8 | **0x197B0** | `0x140309A58` `488b93b0970100` `mov rdx,[rbx+0x197b0]` (cmp rdx,-3 dealloc guard) and `0x140309A9B` `4889b3b0970100` `mov [rbx+0x197b0],rsi`. 2103 0x14030AAB8 / 0x14030AAFB |
| DEATH_REALM_PTR | 0x19600 | **0x197B8** | `0x140309AAA` `0f1183b8970100` `movups [rbx+0x197b8],xmm0`; `0x140309A6A` reads `[rbx+0x197b8]` for the dealloc. 2103 0x14030AB0A `movaps [rbx+0x19600],xmm0` |
| REALM_TAG | 0xE780 | **0x29E0** | `0x1403099DE` `4883bee0290000ff` `cmp qword [rsi+0x29e0],-1` + `0x1403099E8` `488d96f8290000` `lea rdx,[rsi+0x29f8]`; 2103 twin at 0x14030AA3E `cmp qword [rsi+0xe780],-1` + `lea rdx,[rsi+0xe798]` (same +0x18 payload offset) |
| REALM_PTR | 0xE7A0 | **0x2A00** | `0x140043A4A` `488b81002a0000` `mov rax,[rcx+0x2a00]` right after the tag check `0x140043A30` and the length `0x140043A3A` `mov rdx,[rcx+0x2a08]`; 2103 twin 0x1400435AA/0x14004380B/0x14004381A at 0xE780/0xE7A8/0xE7A0 |
| REALM_LEN | 0xE7A8 | **0x2A08** | see above |

The player-block fields are all +0x1B8 from 2103, consistent with the brief's
proven player-block shift; the fly pair, however, was proven at the damage
function rather than assumed.

## Death cause

`CAUSE` = **0x142DEEF0D** (`"void"`, 4 bytes). The 16-byte `&str` table is at
0x142DEEF60; entry 31 is `{ptr 0x142DEEF0D, len 4}` (checked: entries 27-35 are
gazer, stone_guardian, projectile, fall, **void**, fire, lava, drowning, poison,
identically to the 2103 table at 0x142786F28). `CAUSE_INDEX` stays 31.

## Addresses, and two discrepancies with the task text

- **STUB_ADDRESS (god): 0x14344AD10**, not 0x14344ADD0. The task says
  "0x14344ADD0 (reloc_tail+0x110)" but reloc_tail is 0x14344AC00
  (`mods/clientside/src/caves.py`, and `docs/builds/2301/pins.md` row
  "god-mode | stub | ... cave slot `reloc_tail` 0x14344ac00 + 0x110"), so
  +0x110 = 0x14344AD10. 0x14344ADD0 is reloc_tail+0x1D0 and would run into
  slash-prefix's planned reloc_tail stubs (clear-stub at +0x300 per pins.md,
  or +0x2B0 per the brief's cave table). The assembled god stub is 0x1A1
  bytes, ending at 0x14344AEB1 - just before the earliest claimed slot.
- **Shared handler router: 0x143419F38**, not rdata_markers+0x80. It is
  xdata_padding 0x143419EB8 + 0x80 (`docs/builds/2301/pins.md`
  "local-command-router"), the same relative slot as 2103 (xdata 0x143432868
  + 0x80 = 0x1434328E8). The brief's cave table lists a different
  "shared ret" at rdata_markers+0x80.

Back-command stub/data keep the cave bases from `caves.py`:
STUB_ADDRESS 0x143127703, DATA_ADDRESS 0x143007700. God's stub and data are
in one .reloc stub (flag byte is stub+FLAG_OFFSET, unchanged at 0x19B;
DAMAGE_OFFSET unchanged at 0x13C).

## Sizes

- god stub: 0x1A1 bytes (flag at +0x19B, epilogue jmp ends the stub).
- back stub: code 0x2C3 (limit 0x303), data 0xB6 (limit 0xC0).

## Verification

```
# 2301
$ python -m mods.clientside.src.launcher --dry-run --build 2301 --native-mods all
Verified 13 patches from 6 mod(s), skipped 14

# 2103
$ python -m mods.clientside.src.launcher --dry-run --build 2103 --native-mods all
Verified 115 patches from 19 mod(s), skipped 1
```

No `skipped god-mode` / `skipped back-command` line on 2301. The remaining 14
skips are mods owned by other agents (slash-prefix, styled-chat-format,
creative-unlocker, ...); the 2103 skip is the pre-existing v-trigger one.

Unit tests:

```
python -m unittest _re.test_god_mode_1207   -> Ran 26 tests ... OK
python -m unittest _re.test_back_command_1207 -> Ran 42 tests ... OK
```

The 2301 test classes emulate the stubs with unicorn. slash-prefix's 2301
router is not ported in this worktree, so their `_router_bytes` is a model of
router site 0 (`jmp EPILOGUE`) at the real router VA 0x143419F38; the real
router distinguishes site 0 (chat chain) from site 1 (plain-chat send), and
both god and back hook site 0.

## Notes for integration

- LOCAL_ROWS for 2301 are declared with table 0x142E392B4 (rdata_padding+0):
  god rows 0/1/2 at +0/+0x10/+0x20, back rows 3/4 at +0x30/+0x40. They are
  dropped by `build_pbmod.local_rows` while slash-prefix has no 2301 table
  (it returns early), and will be applied once slash-prefix is ported.
- `--native-mods all` has no god/back 2301 manifests, so the byte-patch stubs
  are the whole implementation on 2301 (2001/2103 native trampolines stay
  build-gated).

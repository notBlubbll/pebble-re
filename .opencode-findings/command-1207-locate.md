# /locate - Pebble 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (the repo-root `Pebble.exe` is the older 2026121206 build).
Method: read-only static analysis - targeted string reads, a numpy RIP-relative scan of `.text`, and Capstone
disassembly of small windows in the installed 1207 image. No BN session, no client attach/restart, no writes except
this file. Addresses are image-base VAs (`0x140000000`); `.text` file offset = VA - 0xC00, `.rdata` file offset =
VA - 0x2400. The `\xc2\xa7` colour marker is written as `§` below, and `\xc0` marks the format-string argument
placeholders (their exact encoding is UNKNOWN).

## Executive summary

`/locate [kind]` exists in the 1207 build. It is a purely client-side world query: it scans the loaded world's
landmark records, finds the nearest landmark of the requested kind, and prints its coordinates plus a ready-made
`/tp` hint. It does not teleport and no network send was observed in the handler. The help-table syntax is
`/locate [kind]`; the in-code usage literal is
`§cUsage: /locate [mushroom|snow|regular|abandoned|graveyard|crypt|wizard|ice|reef|kelp|seagrass|urchin|vent|wreck]`.
The parser accepts far more spellings than that list (aliases and hidden kinds such as `village`, `villages`,
`plain`, `human`, `swamp`, `frog`, `ruin`, `ruined`, `graves`, `cemetery`, `tower`, `ship`, `coral`, `vents`,
`magma`, `meadow`, `urchins`, `anemone`, `shipwreck`, `coral_reef`, `kelp_forest`, `mushroom_village`,
`regular_village`, `abandoned_village`). With no argument it searches the four village kinds and stays quiet about
individual misses, printing only `§7No village in this world.` if the world has no village record at all. No
privilege, gamemode, realm, owner or mirror gate was found at the dispatch branch or in the handler.

## 1. Existence and exact syntax

Help table entry 70:

> `.opencode-findings/command-inventory-1207.md:116`:
> `70 /locate [kind]                                       - find the nearest landmark of a given kind`

`/locate` was also listed as a still-unassigned split target:

> `.opencode-findings/command-dispatch-1207.md:89`:
> `` `/lostbooks`, `/locate`, `/findblock`. ``

> `docs/COMMANDS.md:151`:
> `` `/newworld`, `/regen`, `/fly`, `/book`, `/tossbook`, `/portals`, `/lostbooks`, `/locate`, ``

The authoritative syntax is the usage literal, referenced by the handler:

- `0x14007159a mov eax, 0x73` / `0x14007159f mov qword ptr [rsp + 0x280], rax` - length 0x73 = 115.
- `0x1400715a7 lea rax, [rip + 0x1ec56bd]` -> `0x141f36c6b`; `0x1400715ae mov qword ptr [rsp + 0x288], rax`.
- Bytes at `0x141f36c6b` (115): `§cUsage: /locate [mushroom|snow|regular|abandoned|graveyard|crypt|wizard|ice|reef|kelp|seagrass|urchin|vent|wreck]`.

So the displayed grammar is `/locate [kind]` - zero or one kind token; the kind is optional.

## 2. Kind vocabulary

### 2.1 What the usage string advertises

14 names: `mushroom`, `snow`, `regular`, `abandoned`, `graveyard`, `crypt`, `wizard`, `ice`, `reef`, `kelp`,
`seagrass`, `urchin`, `vent`, `wreck`.

### 2.2 Land-kind display records

A static array of `(&str, kind:u8)` records (0x18-byte stride: ptr +8, len +8, kind byte at +0x10), interleaved
with their own string literals:

| record VA | name | kind code |
|---|---|---|
| `0x141f36d58` | `mushroom village` | 1 |
| `0x141f36d70` | `snow village` | 2 |
| `0x141f36d88` | `village` | 3 |
| `0x141f36da0` | `abandoned village` | 4 |
| `0x141f36dc8` | `wizard's tower` | 8 |
| `0x141f36de0` | `crypt` | 7 |
| `0x141f36e10` | `graveyard` | 5 |
| `0x141f36e28` | `abandoned graveyard` | 6 |

A second copy of the village records sits in reverse order at `0x141f36e40` (abandoned village, kind 4),
`0x141f36e58` (village, kind 3), `0x141f36e70` (snow village, kind 2), `0x141f36e88` (mushroom village, kind 1).

### 2.3 Keyword matching (proven by the compare chain at `0x140071b48`-`0x140071ec0`)

The handler lowercases/normalises the first argument (call `0x141e59b20`), then dispatches on its length through an
18-entry jump table at `0x141f1ba6c` (`0x1400715b6 cmp r9, 0x11` / `0x1400715ba ja 0x140072242` /
`0x1400715c5 lea rax, [rip + 0x1eaa4a0]` / `0x1400715cc movsxd rcx, dword ptr [rax + r9*4]` /
`0x1400715d0 add rcx, rax` / `0x1400715d3 jmp rcx`). The per-length blocks compare the bytes and jump to a record
range. Proven pairs (keyword -> target):

| keyword(s) | target | effect |
|---|---|---|
| `reef`, `kelp`, `vent`, `ship`, `coral`, `vents`, `magma`, `wreck`, `meadow`, `urchin`, `urchins`, `anemone`, `seagrass`, `shipwreck`, `coral_reef`, `kelp_forest` | `0x140071ec6` | sea search path |
| `mushroom`, `mushroom_village`, `frog`, `swamp` | mushroom-village record (`0x141f36e88`, kind 1) |
| `snow` | snow-village record (`0x141f36e70`, kind 2) |
| `village`, `villages`, `plain`, `human` | default 4-record range `0x141f36d58` + 0x60 (kinds 1-4) |
| `regular`, `regular_village` | village record (`0x141f36e58`, kind 3) |
| `abandoned`, `abandoned_village`, `ruin`, `ruined` | abandoned-village record (`0x141f36e40`, kind 4) |
| `graveyard`, `graves`, `cemetery` | graveyard range `0x141f36e10` + 0x30 (kinds 5-6) |
| `crypt` | crypt record (`0x141f36de0`, kind 7) |
| `wizard`, `tower` | wizard's-tower record (`0x141f36dc8`, kind 8) |

Concrete compare examples:

- `0x140071b48 cmp dword ptr [r8], 0x66656572` = `reef`; `0x140071b4f je 0x140071ec6`.
- `0x140071b86 cmp dword ptr [r8], 0x676f7266` = `frog`; `0x140071b8d je 0x1400722f8` (mushroom record).
- `0x140071b93 cmp dword ptr [r8], 0x776f6e73` = `snow`; `0x140071b9a je 0x140072570`.
- `0x140071c34 mov eax, 0x69616c70` + `0x140071c41 xor ecx, 0x6e` = `plain`; `0x140071c4d je 0x1400721b8`.
- `0x140071cf3 mov eax, 0x76617267` + `0x140071d00 xor ecx, 0x7365` = `graves`; `0x140071d08 je 0x140071e76`.
- `0x140071d56 mov eax, 0x6d656e61` + `0x140071d63 xor ecx, 0x656e6f6d` = `anemone`; `0x140071d69 je 0x140071ec6`.
- `0x1400721c5 movabs rax, 0x5f72616c75676572` (`regular_`) + `0x1400721d2 movabs rcx, 0x6567616c6c69765f` (`_village`) = `regular_village`; `0x1400721e5 lea r13, [rip + 0x1ec4c6c]` -> `0x141f36e58`.
- `0x1400721f6 pcmpeqb xmm0, xmmword ptr [rip + 0x1ea97a2]` compares 16 bytes with `0x141f1b9a0` = `mushroom_village`.
- `0x140072223 pcmpeqb xmm0, [0x141f1b980]` + `0x14007222b pcmpeqb xmm1, [0x141f1b990]` = `abandoned_village` (17).

Hidden/extra spellings are therefore real accepted aliases, not just display names. The exact keyword list above is
what the compare chain proves; any additional spelling would be an UNKNOWN.

### 2.4 `ice`

`ice` is advertised and has its own message path (see §5.4) at `0x140071a4f`, but its compare site was not located
(the 3-char block was not decoded). Whether `ice` is matched in the same chain or elsewhere is UNKNOWN.

## 3. Dispatch and branch addresses

`/locate` is dispatched from the main local command-name chain (same chain as `/fossil`, `/reload`, `/strike`):

- `0x14006ad61 mov eax, 0x61636f6c` (`loca`)
- `0x14006ad66 xor eax, dword ptr [r14]`
- `0x14006ad69 movzx ecx, word ptr [r14 + 4]`
- `0x14006ad6e xor ecx, 0x6574` (`te`)
- `0x14006ad74 or ecx, eax`
- `0x14006ad76 je 0x140071555` - the branch into the handler; nothing is tested in between.

Handler entry `0x140071555`:

- `0x140071555 cmp qword ptr [rsp + 0x40], 0` (argument count)
- `0x14007155b je 0x14007186b` (no-argument path)
- argument normalisation `0x140071579 call 0x141e59b20`, then the length jump table (§2.3).
- invalid/unknown kind or too many chars: `0x140072242` prints the usage literal through `0x14021c670`
  (`0x140072247 mov rdx, qword ptr [rsp + 0x288]` / `0x14007224f mov r8, qword ptr [rsp + 0x280]` /
  `0x140072257 call 0x14021c670`), then frees the temporary string.

Other anchor addresses: sea path `0x140071ec6`; ice path `0x140071a4f`; no-arg path `0x14007186b`; search loop
`0x140072b97`; per-kind not-found `0x140072e6b`; loop end / no-village message `0x140072f15`.

## 4. What it searches

### 4.1 Land landmarks - `client+0x94f8`

The main search loop `0x140072b97`:

- player position: `0x140072b9c movss xmm6, dword ptr [rax + 0xe628]` (x), `0x140072ba4 movss xmm7, dword ptr [rax + 0xe630]` (z).
- record range end: `0x140072bac add qword ptr [rsp + 0x48], r13` (range = record VA + length set by the kind branch).
- per record: `0x140072beb movups xmm0, xmmword ptr [r13]` / `0x140072bf8 movzx ebx, byte ptr [r13 + 0x10]` /
  `0x140072c0b add r13, 0x18` - 0x18-byte records, kind byte at +0x10 (the `(&str, kind)` table of §2.2).
- landmark array: `0x140072c0f mov rax, qword ptr [rsi + 0x9500]` (count), `0x140072c1f mov rcx, qword ptr [rsi + 0x94f8]`
  (pointer), `0x140072c26 shl rax, 4` - 0x10-byte entries.
- entry fields: `0x140072c4d cmp byte ptr [rcx + rdx + 0xc], bl` (kind byte at +0xc), `0x140072c53 mov r9d, dword ptr [rcx + rdx]`
  (x at +0), `0x140072c5f mov r10d, dword ptr [rcx + rdx + 4]` (y at +4), `0x140072c6c mov r11d, dword ptr [rcx + rdx + 8]` (z at +8).
- distance: `0x140072c5a cvtsi2ss xmm0, r9d` / `0x140072c64 subss xmm0, xmm6` / `0x140072c79 subss xmm1, xmm7` /
  `0x140072c88 sqrtss xmm0, xmm1` - horizontal distance only (x and z); y is carried for display.
- nearest selection: `0x140072c98 mov r8d, 1` / `0x140072c92 ucomiss xmm9, xmm0` / `0x140072c96 ja`.
- a map-level flag is consulted first: `0x140072bfd mov eax, dword ptr [rsi + 0x9508]` / `0x140072c05 jne 0x140072ef7`;
  at `0x140072ef7` it calls `0x140df03f7` with `rcx = client+0x94f0` and `rdx = client+0x88f0`. The meaning of
  `client+0x9508` and of that call is UNKNOWN.

So: entries are `{x:i32, y:i32, z:i32, kind:u8}` at `client+0x94f8` (count at `client+0x9500`).

### 4.2 Sea landmarks - `client+0x88f0`

Sea kinds jump to `0x140071ec6`, which passes `rdx = client+0x88f0` to the helper `0x140ddf0d0`
(`0x140071ecb lea rdx, [rcx + 0x88f0]` / `0x140071efe call 0x140ddf0d0`). The helper itself re-matches the sea kind
name (`0x140ddf111 add r9, -4` / `0x140ddf115 cmp r9, 7` / `0x140ddf12a lea rcx, [rip + 0x11e74fb]` jump table;
`0x140ddf140 cmp dword ptr [r8], 0x66656572` = `reef`). The sea entry layout was not proven; the ice path
(`0x140071a7c lea r12, [rax + 0x88f0]`) walks it with a 0x10 index stride, but the exact fields are UNKNOWN.
Display names for sea landmarks exist at `0x1fcb7??`: `urchin`, `anemone`, `shipwreck`, `magma vent`, `seagrass meadow`,
`kelp forest`, `coral reef`.

## 5. Behaviour, output and feedback messages

All messages are printed to the local chat through `0x14021c670`. Message literals (`\xc0` = argument placeholder):

| VA | literal |
|---|---|
| `0x141f36ea0` | `§7No <name> in this world.` |
| `0x141f36eb9` | `§7The <name> is at <x> <y> <z> (<n> blocks away). /tp <x> <y> <z>` |
| `0x141f36ef1` | `§7No village in this world.` |
| `0x141f36f0d` | `§7No <name>, in this world's sea (it needs a new world).` |
| `0x141f36f43` | `§7The nearest <name> is at <x> <y> <z> (<n> blocks away). /tp <x> <y> <z>` |
| `0x141f36cde` | `§7No ice in this world.\n§7Ice at <x> <y> <z> (<n> blocks away). /tp <x> <y> <z>` |
| `0x141f36cf6` | `§7Ice at <x> <y> <z> (<n> blocks away). /tp <x> <y> <z>` |

### 5.1 No argument (default)

`0x14007186b mov qword ptr [rsp + 0x60], 0` / `0x140071874 mov qword ptr [rsp + 0x68], 1` /
`0x140071886 mov al, 1` / `0x140071888 mov dword ptr [rsp + 0x58], eax` / `0x14007188c lea r13, [rip + 0x1ec54c5]`
(-> `0x141f36d58`) / `0x140071893 mov eax, 0x60` - it scans the four village-kind records (kinds 1-4). The flag at
`[rsp+0x58] = 1` suppresses the per-kind `No <name>` messages (`0x140072e6b cmp byte ptr [rsp + 0x58], 0` /
`0x140072e70 jne 0x140072be0`). At the end, if the landmark array has no entry with kind < 5, it prints
`§7No village in this world.` (`0x140072f3c cmp byte ptr [rcx + rdx + 0xc], 5` / `0x140072f41 jb 0x140072f61` /
`0x140072f4c lea rdx, [rip + 0x1ec3f9e]` / `0x140072f5c call 0x14021c670`).

### 5.2 Land kind found / not found

- not found for a named kind: `§7No <name> in this world.` at `0x140072e9d lea rdx, [rip + 0x1ec3ffc]` (-> `0x141f36ea0`).
- found: `§7The <name> is at ...` at `0x140072e0e lea rdx, [rip + 0x1ec40a4]` (-> `0x141f36eb9`); distance is
  truncated to an integer (`0x140072f78 cvttss2si ecx, xmm0`) and capped at `0x7fffffff`.

### 5.3 Sea kind found / not found

- found: `§7The nearest <name> is at ...` at `0x14007206c lea rdx, [rip + 0x1ec4ed0]` (-> `0x141f36f43`).
- not found (helper returned no match): `§7No <name>, in this world's sea (it needs a new world).` at
  `0x1400720c9 lea rdx, [rip + 0x1ec4e3d]` (-> `0x141f36f0d`); the test is `0x140071f0b test rcx, rcx` /
  `0x140071f0e je 0x1400720ad`.

### 5.4 Ice

`0x140071a4f lea rax, [rip + 0x1ec5288]` (-> `0x141f36cde`) / `0x140071a56 mov qword ptr [rsp + 0x288], rax`; if the
sea/ice array is empty it falls back to the usage message (`0x140071a5e test esi, esi` / `0x140071a60 jle 0x140072242`).
The found message `§7Ice at ...` is referenced at `0x14007269c lea rdx, [rip + 0x1ec3a56]` (-> `0x141f36cf6`).

### 5.5 Observable effects

Chat output only: the handler reads the landmark maps and player position and prints the message plus a `/tp`
suggestion. No world mutation and no teleport was observed. It prints coordinates, it does not move the player.

## 6. Gates and local-vs-multiplayer routing

- No gate between the name compare and the handler: `0x14006ad76 je 0x140071555` is a direct branch (no owner,
  realm, gamemode or mirror test in between).
- The handler's only checks are argument count (`0x140071555`) and kind validity (usage fallback `0x140072242`).
  No reads of the owner flag (`client+0x3790`-family), realm field (`client+0x3bc8`-family) or a mirror flag were
  seen in the paths examined.
- It is a local command: it is in the built-in help table, not in the two multiplayer command arrays
  (`§2` of the inventory: `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
  and `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`, inventory lines 136-138).
- The landmark maps it reads are per-loaded-world client state, so nothing in the code path is inherently
  singleplayer-only; whether the command also works while connected to a server (and in mirror realms) is UNKNOWN.

## 7. UNKNOWNs

- The exact normalisation call `0x141e59b20` (lowercase/trim/join?) and whether extra arguments are joined or
  ignored.
- The compare site for `ice`; the exact sea-map entry layout at `client+0x88f0`; the meaning of `client+0x9508` and
  of `0x140df03f7`.
- The full sea-helper keyword set beyond the names routed from `/locate`.
- Any dispatcher-level precondition (e.g. a realm or connection gate around the whole local chain) - not
  examined; no gate was found locally.
- Whether the command is blocked in mirror realms or multiplayer.
- The exact semantics of the `\xc0` format placeholders.

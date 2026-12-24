# `/dungeon` - Pebble 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (repo-root `Pebble.exe` is the older 2026121206 build).
Addresses are file offset / VA. In this image `.text` maps `VA = file + 0x140000c00` and
`.rdata` maps `VA = file + 0x140002400`.
Method: read-only targeted disassembly (`objdump -d` on narrow VA ranges) and narrow
string-window reads of the installed image; no Binary Ninja analysis, no client attach.

## Executive summary

`/dungeon` exists in 1207 as built-in help entry 46, with the syntax
`/dungeon <build [floors] [seed]|list|tp <n> [floor]|map [all]|beat>` and the description
`dungeons: make one here, go to one, its map` (syntax file `0x1f367e4` / VA `0x141f38be4`).
The working implementation is the function at **VA `0x1400ef820` (file `0xeec20`)**, reached
from the dispatcher's token compare for `dungeons` (VA `0x14006aa11`) through call
VA `0x14006ee1d`. The handler parses its first argument with a length-indexed jump table
(VA `0x141f1fab4`) and implements at least `build`/`make`, `list`, `tp`/`go`, `map [all]`,
`beat`, plus `new`, `view`, `room`, `door`, `boss`, `entrance`, `mimic`, `gates` and `raise`.
The empty-dungeon case prints `§7No dungeons in this world.` (VA `0x141f34a38`, len `0x1d`).
No privilege (`+0x3790`), mirror (`+0x3bc0`), operator (`+0x5ec8`), gamemode/test-state
(`+0x2780`, `+0x3768`, `+0xe6e2`) check occurs anywhere in the handler range
`0x1400ef820-0x1400f8000`; the only realm/state byte it reads is `client+0x8e48`
(VA `0x1400f0ce1`). The dispatcher-level spelling switch also keys on `client+0x8e48`
(VA `0x140068fd0`) and a shared routing predicate VA `0x1411e3780` is called at
VA `0x1400693e6`. `/dungeon new` is special-cased to print the connected-test-realm refusal
(VA `0x140069478`). Exact floor/seed parsing, server interaction and the meaning of several
fields remain UNKNOWN (section 8).

## 1. Existence and exact syntax

Help table entry 46 (inventory `.opencode-findings/command-inventory-1207.md:92`), strings at
file `0x1f367e4` / VA `0x141f38be4`:

> `/dungeon <build [floors] [seed]|list|tp <n> [floor]|map [all]|beat>`

followed by the description at file `0x1f36839` / VA `0x141f38c39`:

> `dungeons: make one here, go to one, its map`

Verbatim window at file `0x1f367c4` shows both concatenated:
`.../newdungeonreplace Home with a fresh dungeon test world/dungeon <build [floors] [seed]|list|tp <n> [floor]|map [all]|beat>dungeons: make one here, go to one, its map/fossil ...`

The `/dungeons` dispatcher literal (file `0x69e13`, VA `0x14006aa13`) is only spelling
evidence here: the token chain compares the 8-byte word `dungeons` at VA `0x14006aa11`.
It does not prove a separate command; it is the spelling the implementation is reached by.

## 2. Dispatch, routing and spelling switch

Inside the command dispatcher (function containing VA `0x140068f00`):

- `140068fd0: 80 be 48 8e 00 00 01  cmp    BYTE PTR [rsi+0x8e48],0x1`
  `140068fe1: 0f 84 b8 03 00 00     je     0x14006939f`
  With `client+0x8e48 == 1` the 9-byte spelling is tried; otherwise the 8-byte one:
- `140068ff1: 48 b9 2f 64 75 6e 67  movabs rcx,0x6e6f65676e75642f` (`/dungeon`)
  `140068ffb: 48 39 0f              cmp    QWORD PTR [rdi],rcx`
  `140068ffe: 0f 84 b5 03 00 00     je     0x1400693b9`
- 9-byte arm at VA `0x14006939f`: same `movabs` then
  `1400693ac: 0f b6 57 08           movzx  edx,BYTE PTR [rdi+0x8]`
  `1400693b0: 48 83 f2 73           xor    rdx,0x73` (the `'s'`)
  `1400693b7: 75 24                 jne    0x1400693dd`
- Both spellings converge on VA `0x1400693b9`. Argcount is `r9`; first arg pointer is `rax`:
  `1400693be: 49 83 f9 03           cmp    r9,0x3`
  `1400693c7: 81 f1 6e 65 00 00     xor    ecx,0x656e` (`ne`)
  `1400693d1: 83 f2 77              xor    edx,0x77` (`w`)
  `1400693d7: 0f 84 9b 00 00 00     je     0x140069478`
  So a first argument `new` (with the count check) is diverted to the print at
  VA `0x140069478`, which loads VA `0x141f439e3` len `0x62`:
  `That command is unavailable in the connected test realm. /test returns you to your previous realm.`
- Otherwise the routing predicate is called:
  `1400693e6: e8 95 a3 17 01        call   0x1411e3780`
  `1400693eb: 84 c0                 test   al,al`
  `1400693f2: 0f 84 80 00 00 00     je     0x140069478`
  A false result reuses the same test-realm message. This is the same predicate the `/new`
  family uses; `docs/COMMANDS.md:112` records that it classifies only dungeon/village/loot
  as local. The exact criterion for `/dungeon` itself is UNKNOWN.
- After the predicate, length-indexed dispatch (`lea rax,[rbx-2]`, table VA `0x141f1ba10`,
  `jmp rax` at VA `0x14006945b`). The length-8 arm (VA `0x1400695f2`) handles
  `/auction`, `/friends`, `/message` only; no `/dungeon` arm was found there. The fallback
  at VA `0x140069a01` prints VA `0x141f43762` len `0x2c`:
  `That command is unavailable in this session.`
  This means the singular `/dungeon` match at VA `0x140068ff1` does not itself lead to the
  dungeon handler; how the singular spelling reaches the handler is UNKNOWN.

The actual entry point used by the implementation is the token chain:

- `14006aa11: 48 b8 64 75 6e 67 65  movabs rax,0x736e6f65676e7564` (`dungeons`)
  `14006aa1b: 49 39 06              cmp    QWORD PTR [r14],rax`
  `14006aa1e: 0f 84 ec 43 00 00     je     0x14006ee10`
- `14006ee1d: e8 fe 09 08 00        call   0x1400ef820`
  followed by `jmp 0x14006c761`.

Local vs multiplayer: this call path is the client-local token chain and invokes the local
handler directly. No server-bound message send was observed in the examined handler arms.
Whether a multiplayer variant exists is UNKNOWN.

## 3. Handler and argument jump table

Handler entry VA `0x1400ef820` (file `0xeec20`) reads the player position from
`client+0xe628..+0xe630`:

> `1400ef88b: f2 0f 10 b9 28 e6 00  movsd  xmm7,QWORD PTR [rcx+0xe628]`

First argument dispatch (arg length in `rbx`, first arg pointer in `rax`):

> `1400ef924: 48 85 db              test   rbx,rbx`
> `1400ef948: 48 8b 07              mov    rax,QWORD PTR [rdi]`
> `1400ef94b: 48 8d 15 62 01 e3 01  lea    rdx,[rip+0x1e30162]        # 0x141f1fab4`
> `1400ef952: 48 63 0c 8a           movsxd rcx,DWORD PTR [rdx+rcx*4]`
> `1400ef959: ff e1                 jmp    rcx`

Jump table VA `0x141f1fab4` (10 entries, index = arg length - 2):

| arg length | target VA | arm |
|---|---|---|
| 2 | `0x1400ef95b` | `tp` / `go` |
| 3 | `0x1400efc20` | `new` / `map` |
| 4 | `0x1400ef9b3` | `make`, `list`, `view`, `room`, `door`, `boss`, `beat` |
| 5 | `0x1400efed0` | `build`, `mimic`, `gates`, `raise` |
| 6 | `0x1400f0041` | not traced |
| 7 | `0x1400efce6` | not traced |
| 8 | `0x1400efd2b` | `entrance` (string label) |
| 9 | `0x1400efddf` | not traced |
| 10 | `0x1400f00dd` | default/usage |
| 11 | `0x1400f00b9` | not traced |

With no argument (`rbx == 0`) execution falls to VA `0x1400ef9ac`
(`lea rax,[rip+...] # 0x141f3cd30`) and then into the same compare chain; no argument matched
there ends at the default VA `0x1400f00dd`.

## 4. Subcommands

### 4.1 `build` / `make` (both -> VA `0x1400efff4`)

Length-5 arm VA `0x1400efed0`:

> `1400efed0: b9 62 75 69 6c        mov    ecx,0x6c697562` (`buil`)
> `1400efed5: 33 08                 xor    ecx,DWORD PTR [rax]`
> `1400efedb: 83 f2 64              xor    edx,0x64` (`d`)
> `1400efee0: 0f 84 0e 01 00 00     je     0x1400efff4`

Length-4 arm VA `0x1400ef9b3` maps `make` to the same target:
`1400ef9b3: 81 38 6d 61 6b 65  cmp DWORD PTR [rax],0x656b616d` /
`1400ef9b9: 0f 84 35 06 00 00 je 0x1400efff4`.
Same arm also accepts `mimic` -> `0x1400f05dc`, `gates` -> `0x1400f287d`, and `raise`
(VA `0x1400eff12: b9 72 61 69 73  mov ecx,0x73696172`) whose body starts by reading the
player's look angles:
`1400eff28: f3 41 0f 10 84 24 4c e6 00 00 movss xmm0,DWORD PTR [r12+0xe64c]`
`1400eff32: f3 45 0f 10 84 24 50 e6 00 00 movss xmm8,DWORD PTR [r12+0xe650]`
Effect: computes a placement in front of the player (observable effect: a dungeon is built
at that site, per the help text "make one here"). How the optional `[floors]` and `[seed]`
arguments are parsed inside VA `0x1400efff4` is UNKNOWN (not traced).

### 4.2 `list` (VA `0x1400efa5e`)

> `1400efa5e: 49 8b 94 24 38 8e 00 00  mov    rdx,QWORD PTR [r12+0x8e38]`
> `1400efa66: 4d 69 84 24 40 8e 00 00 60 02 00 00  imul r8,QWORD PTR [r12+0x8e40],0x260`

Iterates `client+0x8e40` dungeon records of stride `0x260` starting at `client+0x8e38`, and
prints each through `0x14021c670`. Empty list path (VA `0x1400efa8f`):

> `1400efa8f: 48 8d 15 a2 4f e4 01  lea    rdx,[rip+0x1e44fa2]        # 0x141f34a38`
> `1400efa96: 41 b8 1d 00 00 00     mov    r8d,0x1d`

String at VA `0x141f34a38` (file `0x1f32638`): `§7No dungeons in this world.`
(ASCII `No dungeons in this world.` after the color marker). Per-entry formatting is UNKNOWN.

### 4.3 `tp` / `go` (VA `0x1400ef95b`)

> `1400ef95b: 66 81 38 74 70        cmp    WORD PTR [rax],0x7074` (`tp`)
> `1400ef962: 66 81 38 67 6f        cmp    WORD PTR [rax],0x6f67` (`go`)

Accepts either spelling. With exactly one argument it jumps to VA `0x1400f7b77`; with a second
argument it inspects `[rdi+0x10]` / `[rdi+0x18]` (second arg pointer/length) and parses a
single `+`/`-` or a longer number at VA `0x1400f2d28`:
`1400ef992: 0f b6 01  movzx eax,BYTE PTR [rcx]`, `1400ef995: 83 f8 2b cmp eax,0x2b`,
`1400ef99e: 83 f8 2d cmp eax,0x2d`. This matches the documented `tp <n> [floor]` shape
(index, optional floor), but which parsed value is the dungeon and which the floor is
UNKNOWN. The teleport target/write is not traced.

### 4.4 `map [all]` (VA `0x1400efc20`)

> `1400efc39: 0f b7 08              movzx  ecx,WORD PTR [rax]`
> `1400efc3c: 81 f1 6d 61 00 00     xor    ecx,0x616d` (`ma`)
> `1400efc46: 83 f0 70              xor    eax,0x70` (`p`)
> `1400efc4c: 0f 85 8b 04 00 00     jne    0x1400f00dd`

With a second argument of length 3 equal to `all` it branches to VA `0x1400f4c39`:
`1400efc58: 48 83 7f 18 03  cmp QWORD PTR [rdi+0x18],0x3`,
`1400efc66: 81 f1 61 6c 00 00 xor ecx,0x6c61`, `1400efc70: 83 f0 6c xor eax,0x6c`,
`1400efc76: 0f 84 bd 4f 00 00 je 0x1400f4c39`.
Without `all`, it falls to the function exit path at VA `0x1400efc7c` which restores
registers and tail-jumps to `0x14010cca0`. Opening the map view is inferred from the help
text; the UI call at `0x14010cca0` was not analyzed, so the observable effect is UNKNOWN.

The length-3 arm also accepts `new` (VA `0x1400efc20` first compare
`xor ecx,0x656e` / `xor edx,0x77`, `je 0x1400f0cc2`). That body later re-reads the same
`client+0x8e48` byte:
`1400f0ce1: 41 80 bc 24 48 8e 00 00 00  cmp BYTE PTR [r12+0x8e48],0x0`
`1400f0cea: 0f 84 c0 15 00 00     je     0x1400f22b0`.
Its meaning is UNKNOWN.

### 4.5 `beat` (VA `0x1400efa07`)

> `1400efa07: 49 8d bc 24 f0 88 00 00  lea    rdi,[r12+0x88f0]`
> `1400efa0f: 41 8b 94 24 64 95 00 00  mov    edx,DWORD PTR [r12+0x9564]`
> `1400efa17: 45 0f b6 84 24 7f 95 00 00  movzx r8d,BYTE PTR [r12+0x957f]`
> `1400efa33: e8 e8 f9 1e 00        call   0x1402df420`
> `1400efa3e: e8 2d d8 18 01        call   0x14127d270`
> `1400efa43: 49 83 bc 24 40 8e 00 00 00  cmp QWORD PTR [r12+0x8e40],0x0`
> `1400efa4c: 0f 84 52 39 00 00     je     0x1400f33a4`

Reads a counter at `client+0x9564` and a byte at `client+0x957f`, calls two helpers, and
checks the dungeon count. The strings `Its keeper lives.` and `Beaten.` (section 6) are in
this command's string cluster. Which of the two is printed when is UNKNOWN; the help text
and the strings suggest marking the current dungeon/keeper as beaten.

### 4.6 Other accepted words

`view` -> `0x1400efbdb`, `room` -> `0x1400f0597`, `door` -> `0x1400f0c29`,
`boss` -> `0x1400f0ea9` (all from the length-4 arm at VA `0x1400ef9b3`), `entrance` is a
label in the string cluster at VA `0x141f3cd30`, and `mimic`/`gates`/`raise` are in the
length-5 arm. Their semantics were not traced (UNKNOWN).

## 5. Gates

Examined range: handler VA `0x1400ef820-0x1400f8000`, plus the dispatcher site.

| gate | evidence in this command | verdict |
|---|---|---|
| privilege (`client+0x3790`) | no access in handler range; none at dispatch site | not checked in examined code |
| mirror (`client+0x3bc0`) | no access in handler range | not checked in examined code |
| operator (`client+0x5ec8`) | no access in handler range | not checked in examined code |
| gamemode/test (`+0x2780`, `+0x3768`, `+0xe6e2`) | no access in handler range | not checked in examined code |
| realm/state (`client+0x8e48`) | dispatcher `0x140068fd0`; handler `0x1400f0ce1` | checked; meaning UNKNOWN |
| connected test realm | `/dungeon new` special case and predicate-fail path print VA `0x141f439e3` | message proven, exact predicate UNKNOWN |

Absence statement is limited to the examined range; callees of the handler were not audited.

## 6. Feedback messages

| message (ASCII after color markers) | file / VA |
|---|---|
| `dungeons: make one here, go to one, its map` | `0x1f36839` / `0x141f38c39` |
| `§7Not in a dungeon. §> in this world: /dungeon list, /dungeon build [floors] [seed].` | `0x1f3a947` region / `0x141f3cd47` |
| `Its keeper lives.` | `0x1f3a996` / `0x141f3cd96` |
| `Beaten.` | `0x1f3a9a7` / `0x141f3cda7` |
| `§7In <…> (#<…>): <…>. Theme <…>. <…>` (placeholders are the binary's color/format marker bytes) | `0x1f3a9ae` / `0x141f3cdae` |
| `§7No dungeons in this world.` | `0x1f32638` / `0x141f34a38` |
| `That command is unavailable in this session.` | `0x1f41362` / `0x141f43762` |
| `That command is unavailable in the connected test realm. /test returns you to your previous realm.` | `0x1f415e3` / `0x141f439e3` |

Verbatim hexdump of the cluster at VA `0x141f3cd30` (file `0x1f3a930`):

> `0000  69 6e 66 6f 62 75 69 6c 64 65 6e 74 72 61 6e 63  infobuildentranc`
> `0010  65 15 c2 a7 37 4e 6f 74 20 69 6e 20 61 20 64 75  e...7Not in a du`
> `0060  5b 73 65 65 64 5d 2e 00 49 74 73 20 6b 65 65 70  [seed]..Its keep`
> `0070  65 72 20 6c 69 76 65 73 2e 42 65 61 74 65 6e 2e  er lives.Beaten.`

## 7. Observable effects (proven vs inferred)

- Proven: `list` scans the client dungeon array (`client+0x8e38/+0x8e40`, stride `0x260`)
  and prints `No dungeons in this world.` when it is empty.
- Proven: `build`/`make`/`raise` compute a position from the player's position and look
  angles (`client+0xe628..+0xe650`) before calling the builder path at `0x1400efff4`.
- Proven: `tp`/`go`, `map`, `beat`, `new`, `view`, `room`, `door`, `boss`, `entrance`,
  `mimic`, `gates`, `raise` are accepted spellings with distinct branch targets.
- Inferred from help text only: building a dungeon "here", teleporting to dungeon `n`,
  showing the dungeon map, marking it beaten.
- No network send was observed in the examined arms; server persistence of dungeon state
  (`dungeons.json`, `docs/WORLD.md:311`) is documented but not linked to this handler here.

## 8. UNKNOWNs

- How the singular `/dungeon` spelling reaches the handler; the dispatcher's length-8 arm
  has no dungeon case and falls back to `That command is unavailable in this session.`
- Meaning of `client+0x8e48` (spelling switch at dispatch and branch at `0x1400f0ce1`).
- Parsing of `[floors]` and `[seed]` for `build`, and the exact meaning of `tp <n> [floor]`.
- Which condition prints `Its keeper lives.` vs `Beaten.`, and the meaning of
  `client+0x9564` / `client+0x957f`.
- The UI effect of `map [all]` (tail call `0x14010cca0` not analyzed).
- Semantics of `new`, `view`, `room`, `door`, `boss`, `entrance`, `mimic`, `gates`, `raise`.
- Any multiplayer/server routing for this command.
- Whether the entry-46 syntax string is generated from the same subcommand set as the
  handler (the handler accepts more words than the help entry lists).

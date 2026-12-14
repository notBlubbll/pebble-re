# `/friends` (plural) in Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
- re-verified in this session). The repo-root `Pebble.exe` is the older 2026121206 build;
every address below is for the installed 1207 image (image base `0x140000000`).

Method: read-only static analysis with `pefile` + `capstone` on the raw bytes (system
Python). No Binary Ninja analysis was started (no `bn` server was running and none was
created), no client was attached to or restarted, and nothing but this report was
written. Disassembly quotes below are `address  bytes  instruction` exactly as
capstone decoded them. This report covers the **plural** spelling only; the singular
`/friend` help-table entry (entry 77) is the sibling agent's scope - it is mentioned
here only where the two spellings converge in code.

## Executive summary

- **The plural `/friends` IS dispatched.** In the main local slash-command
  dispatcher (`0x1400685e0`-`0x140073d0d`) the 8-character token case does
  `movabs rax, 0x73646e656972662f` (`"/friends"`), `cmp [rdi], rax`,
  `je 0x140069a99` at `0x140069605`-`0x140069612`.
- **`/friend` (singular, 7 chars) jumps to the exact same handler**:
  `0x140069553`-`0x140069564`, also `je 0x140069a99`. The two spellings are one
  command family - this is now verified, not assumed.
- The handler at `0x140069a99` **parses no arguments and sends nothing over the
  network**. It sets a UI action struct `{kind = 0x16}` (`0x140069a99`) and calls
  `0x1401c2440`.
- That chain stores `kind 0x16` into `[app+0xea90]` (`0x1401d7f45`-`0x1401d7f4f`,
  writer `0x1401d7d70`) and the per-frame UI dispatcher routes kind `0x16` to
  `0x1402c2f00` (`0x1401ab20a` -> `0x1401ab233`), which is the **Friends /
  Online panel renderer** (it references "Friends (", "Friend requests",
  "Teleport request", "Add Friend", "Message", "Mute", "Unmute", "Accept
  Decline Cancel Remove").
- **No subcommands are parsed from the command line.** `/friends add bob` and
  `/friend add bob` behave exactly like bare `/friends`: the token is matched and
  the rest of the line is ignored on this path. The `[add|remove|accept|list]`
  syntax in help entry 77 is realised as buttons inside the panel, not as
  command-line parsing.
- **No privilege, gamemode, mirror or realm-key gate at dispatch.** The only gate
  before the panel is drawn is a session/realm check: `[app+0x39c8] != -1`
  (`0x1401a7259`-`0x1401a7260`, consumed at `0x1401ab20a`), with an escape when
  the build-date string does not parse. Inside the panel, the teleport/visit
  action is gated on mirror byte `[app+0x3bc0]` OR inventory item `0x1f4`
  (`0x1402c83e8`-`0x1402c8404`), and the message action reads chat capability
  latch `[app+0x6211]` (`0x1402c759b`, `0x1402c7e76`).
- `/friends` is entry 2 of static command array A. Correction to
  `command-inventory-1207.md` §2: `0x1422182f0` is the **name string** start; the
  13-entry `(ptr,len)` descriptor table is at `0x142218348` (file `0x2215f48`).

## 1. Static data: array A

Names blob at VA `0x1422182f0` (file `0x2215ef0`):

```
/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat
```

Descriptor table (16-byte `&str` entries) at VA `0x142218348` (file `0x2215f48`),
13 entries = `0xd0` bytes:

| idx | entry address | ptr | len | text |
|---|---|---|---|---|
| 0 | `0x142218348` | `0x1422182f0` | 5 | `/help` |
| 1 | `0x142218358` | `0x1422182f5` | 12 | `/leaderboard` |
| **2** | **`0x142218368`** | **`0x142218301`** | **8** | **`/friends`** |
| 3 | `0x142218378` | `0x142218309` | 5 | `/home` |
| 4 | `0x142218388` | `0x14221830e` | 5 | `/list` |
| 5 | `0x142218398` | `0x142218313` | 6 | `/realm` |
| 6 | `0x1422183a8` | `0x142218319` | 4 | `/msg` |
| 7 | `0x1422183b8` | `0x14221831d` | 2 | `/r` |
| 8 | `0x1422183c8` | `0x14221831f` | 4 | `/tpa` |
| 9 | `0x1422183d8` | `0x142218323` | 9 | `/tpaccept` |
| 10 | `0x1422183e8` | `0x14221832c` | 5 | `/mute` |
| 11 | `0x1422183f8` | `0x142218331` | 7 | `/unmute` |
| 12 | `0x142218408` | `0x142218338` | 10 | `/clearchat` |

Array B names start at `0x142218418` (`/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`);
`/friends` appears only in A. The singular `/friend` is not in either array.

The array is materialised into a `Vec<&str>` by function `0x14118cfc0`:

```
14118cfd2  b9d0000000             mov ecx, 0xd0            ; 13*16 bytes
14118cfd7  ba08000000             mov edx, 8
14118cfdc  e8bf711c00             call 0x1413541a0         ; alloc
...
14118cfed  48c74424280d000000     mov qword ptr [rsp + 0x28], 0xd
14118cff6  4889442430             mov qword ptr [rsp + 0x30], rax
14118cffb  488d1546b30801         lea rdx, [rip + 0x108b346]  ; 0x142218348
14118d002  41b8d0000000           mov r8d, 0xd0
14118d008  4889c1                 mov rcx, rax
14118d00b  e8501dcf00             call 0x141e7ed60         ; memcpy
```

So `/friends` is always in the base list (no gate). Only the appended commands are
gated: `/visit` when `[app+0x3540] != 0` (`0x14118d01e`-`0x14118d03d`); `/tp`,
`/gamemode`, `/op`, `/deop` when `[app+0x5848] != 0` (`0x14118d05d`+); `/kick`,
`/ban`, `/unban` when `[app+0x5848] == 1 && [app+0x584a] == 1`
(`0x14118d0df`-`0x14118d155`); `/time`, `/weather` when `[app+0x5848] != 0 && [app+0x31f8] == 1`
(`0x14118d163`-`0x14118d1b7`). The two callers (`0x14018c5b4`, `0x14018caf8`) use the
list for membership tests (`cmp qword ptr [r15 + rbx + 8], r13` /
`memcmp` at `0x14018c5d9`-`0x14018c5ea`), i.e. "is this a known command name".

## 2. Dispatch of `/friends`

Function `0x1400685e0`-`0x140073d0d` is the local slash-command dispatcher. It trims
the line (`call 0x140deefd0` at `0x140068653` = `str::trim`), splits off the first
whitespace-delimited token (`call 0x140025e50` at `0x140068878`, result length in
`rbx`, lowercase copy in `rdi`), then switches on the token length
(`lea rax, [rbx - 2]; cmp rax, 0xa; ja 0x140069a01` at `0x14006943a`-`0x140069447`,
jump table at `0x141f1ba10`). Length 8 goes to `0x1400695f2`:

```
1400695f2  48b82f61756374696f6e   movabs rax, 0x6e6f69746375612f   ; "/auction"
1400695fc  483907                 cmp qword ptr [rdi], rax
1400695ff  0f8469040000           je 0x140069a6e
140069605  48b82f667269656e6473   movabs rax, 0x73646e656972662f   ; "/friends"
14006960f  483907                 cmp qword ptr [rdi], rax
140069612  0f8481040000           je 0x140069a99                   ; <-- handler
140069618  48b82f6d657373616765   movabs rax, 0x6567617373656d2f   ; "/message"
140069622  483907                 cmp qword ptr [rdi], rax
140069625  0f85d6030000           jne 0x140069a01
```

The match is on the lowercased token: the dispatcher folds `A-Z` to `a-z` (visible
for the `/clearchat` pre-check at `0x14006867b`-`0x140068691`, e.g.
`14006867e 448d41bf  lea r8d, [rcx - 0x41]` / `140068686 410f92c0 setb r8b` /
`14006868a 41c0e005 shl r8b, 5` / `14006868e 4108c8 or r8b, cl`) and the token copy
loop at `0x140068940`-`0x140068985` is the vectorised form of the same fold
(`paddb` +0x20, `pminub`/`pcmpeqb` range mask). `/FRIENDS` therefore matches too.

The unmatched fall-through `0x140069a01` is the "not a command" path:

```
140069a01  488d155a9ded01         lea rdx, [rip + 0x1ed9d5a]   ; 0x141f43762
140069a08  41b82c000000           mov r8d, 0x2c
140069a11  e85a2c1b00             call 0x14021c670
```

`0x141f43762` (len 44) = `That command is unavailable in this session.`
`/friends` does not take this path.

## 3. Convergence with `/friend`

Length 7 goes to `0x140069553`, which compares the singular spelling with two dword
immediates and jumps to the same handler:

```
140069553  b82f667269             mov eax, 0x6972662f        ; "/fri"
140069558  3307                   xor eax, dword ptr [rdi]
14006955a  b969656e64             mov ecx, 0x646e6569        ; "iend"
14006955f  334f03                 xor ecx, dword ptr [rdi + 3]
140069562  09c1                   or ecx, eax
140069564  0f842f050000           je 0x140069a99             ; <-- same handler
```

(overlapping 4-byte compares cover bytes 0-6 = `/friend`). This settles the
`command-inventory-1207.md` §2 note "both forms should be treated as one command
family until verified": they are one family, same branch target.

## 4. Handler and UI routing

Handler at `0x140069a99` - no argument parsing, no wire send:

```
140069a99  c784248000000016000000 mov dword ptr [rsp + 0x80], 0x16
140069aa4  488d942480000000       lea rdx, [rsp + 0x80]
140069aac  4889f1                 mov rcx, rsi
140069aaf  41b001                 mov r8b, 1
140069ab2  e889891500             call 0x1401c2440
140069ab7  e91f2c0000             jmp 0x14006c6db
```

Contrast: sibling branches that need arguments call the arg splitter first, e.g.
`/mute` at `140069581  488d8c24c0010000  lea rcx, [rsp + 0x1c0]` /
`140069589  e8c2c8fbff  call 0x140025e50`. The friends branch never does.

The struct at `[rsp+0x80]` is `{kind: u32 at +0, flag: u8 at +4, ... +0x10}`:
`/auction` and `/ah` build `{0x11, flag=1}` (`0x140069a6e`: `mov byte ptr [rsp + 0x84], 1`
/ `mov dword ptr [rsp + 0x80], 0x11`), `/friends` and `/friend` build `{0x16}`.

Then:

1. `0x1401c2440` reads the current value
   `1401c2452  8b8190ea0000  mov eax, dword ptr [rcx + 0xea90]`
   and for kind `0x16` falls to `0x1401c25ca  e8a1570100  call 0x1401d7d70`.
2. `0x1401d7d70` copies the 20-byte request struct over the app state:
   ```
   1401d7df0  488d9e90ea0000         lea rbx, [rsi + 0xea90]
   1401d7f45  8b4710                 mov eax, dword ptr [rdi + 0x10]
   1401d7f48  894310                 mov dword ptr [rbx + 0x10], eax
   1401d7f4b  f30f6f07               movdqu xmm0, xmmword ptr [rdi]
   1401d7f4f  660f7f03               movdqa xmmword ptr [rbx], xmm0
   1401d7f9b  c786b0e4000002000000   mov dword ptr [rsi + 0xe4b0], 2
   ```
3. The per-frame UI function (`0x1401a5030`-`0x1401c199c`) dispatches on that state:
   ```
   1401aa759  8b8890ea0000           mov ecx, dword ptr [rax + 0xea90]
   1401aa75f  83e902                 sub ecx, 2
   1401aa762  b802000000             mov eax, 2
   1401aa767  0f43c1                 cmovae eax, ecx
   1401aa76a  83c0f1                 add eax, -0xf
   1401aa76d  83f806                 cmp eax, 6
   1401aa770  0f87132a0000           ja 0x1401ad189
   1401aa776  488d0d4fb4d701         lea rcx, [rip + 0x1d7b44f]   ; 0x141f25bcc
   1401aa77d  48630481               movsxd rax, dword ptr [rcx + rax*4]
   1401aa781  4801c8                 add rax, rcx
   1401aa784  ffe0                   jmp rax
   ```
   The 7-entry table at `0x141f25bcc` maps kinds `0x11`..`0x17`; index 5 (kind
   `0x16`) -> `0x1401ab20a` (kind `0x11` -> `0x1401aa786` = auction, kind `0x17` ->
   `0x1401ab23d`).
4. `0x1401ab20a` gates and calls the friends panel:
   ```
   1401ab20a  80bc24bf00000000       cmp byte ptr [rsp + 0xbf], 0
   1401ab212  750d                   jne 0x1401ab221
   1401ab214  e8270c0401             call 0x1411ebe40
   1401ab219  85c0                   test eax, eax
   1401ab21b  0f85681f0000           jne 0x1401ad189
   1401ab221  4c8d842420060000       lea r8, [rsp + 0x620]
   1401ab229  488b4c2470             mov rcx, qword ptr [rsp + 0x70]
   1401ab22e  488b542478             mov rdx, qword ptr [rsp + 0x78]
   1401ab233  e8c87c1100             call 0x1402c2f00
   ```
5. `0x1402c2f00` (`0x1402c2f00`-`0x1402c96a7`) is the friends/online screen. Verbatim
   string references inside it (address of string -> referring instruction):
   - `0x141f43d46` `Friends (` -> `0x1402c3663`
   - `0x141f43d67` `Teleport request` -> `0x1402c48dc`
   - `0x141f43d77` `Friend requests` -> `0x1402c48dc` region
   - `0x141f43da1` `No friends by that name` -> `0x1402c4dae`
   - `0x141f43db8` `No friends yet: add someone from Online` -> `0x1402c4df5`
   - `0x141f43df9` `Message` -> `0x1402c463a` / `0x1402c4645`
   - `0x141f43e00` `Add Friend` -> `0x1402c6c8c` / `0x1402c6fd8`
   - `0x141f43e0a` `Friend` -> `0x1402c645d` / `0x1402c64b7`
   - `0x141f43e10` `Mute` -> `0x1402c7b47` / `0x1402c7bd5`
   - `0x141f43e14` `Unmute` -> `0x1402c7b3b` / `0x1402c7bc7`
   - `0x141f3c90c` `Accept Decline Cancel Remove` -> `0x1402c5bdc` / `0x1402c5c83`

## 5. Gates

At dispatch (`0x140069a99`) there is **no** privilege, gamemode, realm-key, mirror or
owner gate - the branch is a plain constant assignment. Gates found elsewhere on
this path:

| gate | where | evidence |
|---|---|---|
| session/realm present | UI open, `0x1401ab20a` | `[rsp+0xbf] = ([app+0x39c8] != -1)`; set at `1401a7259  83b8c8390000ff  cmp dword ptr [rax + 0x39c8], -1` / `1401a7260  0f958424bf000000  setne byte ptr [rsp + 0xbf]` |
| dev-build escape | `0x1401ab214`-`0x1401ab21b` | `call 0x1411ebe40` parses the literal build date: `1411ebe44  488d0dd5f10201  lea rcx, [rip + 0x102f1d5]` -> `0x14221b020` = `"2026121207"`, `1411ebe4b  ba0a000000  mov edx, 0xa`; a successful parse returns non-zero and the panel is skipped when not in a session |
| mirror (panel teleport/visit button) | `0x1402c83e8`-`0x1402c8404` | `1402c83e8  80b8c03b000000  cmp byte ptr [rax + 0x3bc0], 0` / `1402c83ef  751e  jne 0x1402c840f` / `1402c83f9  66baf401  mov dx, 0x1f4` / `1402c83fd  e80e49db00  call 0x14107cd10` / `1402c8404  0f95c3  setne bl` (mirror byte OR Magic Mirror item `0x1f4`; same OR gate as `/tpa`) |
| mirror read (panel) | `0x1402c545d` | `1402c545d  0fb6a8c03b0000  movzx ebp, byte ptr [rax + 0x3bc0]` |
| chat capability (panel message button) | `0x1402c759b`, `0x1402c7e76` | `1402c759b  0fb68011620000  movzx eax, byte ptr [rax + 0x6211]`; `1402c7e76  0fb69811620000  movzx ebx, byte ptr [rax + 0x6211]` (same latch that gates `/message`, docs/CHAT_RESEARCH.md) |
| realm check inside panel | `0x1402c31e9` | `1402c31e9  83bfc8390000ff  cmp dword ptr [rdi + 0x39c8], -1` / `1402c31f0  744f  je 0x1402c3241` |

`app+0x39c8` is a `u32` realm/world identity with `-1` as "none" (it is compared
against `-1` in ~100 places, and the dispatcher itself tests it:
`14006880a  83bec8390000ff  cmp dword ptr [rsi + 0x39c8], -1` /
`140068811  0f8467160000  je 0x140069e7e`). Its exact semantics beyond the `-1`
sentinel is an inference, not proven here.

No operator (`app+0x5848/0x584a`), owner (`app+0x3790`) or gamemode check exists on
the `/friends` path.

## 6. Local vs multiplayer routing

- The plural spelling is the **multiplayer command-list spelling** (array A), while
  the singular is the **help-table spelling** (entry 77), but dispatch and
  behaviour are identical and entirely local: the handler sets UI state and returns
  (`jmp 0x14006c6db`); it does not enqueue any packet.
- The help text shown in the multiplayer UI also uses the plural:
  `0x141f438ce` = `/friends` inside
  `/leaderboard · /auction · /friends · /list/realm [name] · /tpa <player> · /tpaccept`
  (blob at `0x141f43880`).
- Friend *data* is server-driven through `ServerMessage` variants (`friends`,
  `friends_page`, `friend_invite`, `friend_added`, `friend_removed`,
  `teleport_request`, `teleported` - see `.opencode-findings/friend-system-1207.md`),
  but the command itself never talks to the server. The local emulator has no
  friendship routing yet, so the panel's server-backed actions have nothing to talk
  to locally (existing finding, unchanged).
- `docs/CHAT_RESEARCH.md:20-21` says the tested client intercepted slash commands
  locally and that server-side `/friends` is not an established workaround; the
  static dispatch above is consistent with that.

## 7. Observable effects

- Typing `/friends` or `/friend` (any case, with or without trailing arguments)
  switches the chat/UI state to kind `0x16` (`[app+0xea90] = {kind:0x16,...}` at
  `0x1401d7f4f`, `[app+0xe4b0] = 2` at `0x1401d7f9b`), which renders the Friends /
  Online panel (`0x1402c2f00`) on the next frame when a session/realm exists.
- No chat line is printed and no packet is sent by the command itself.
- The panel offers the friend-request list (accept/decline/cancel/remove), a
  friends/online list with Message / Mute / Unmute / Teleport actions, and an
  "Add a friend" name field. Which buttons send which wire messages was not traced
  (see Unknowns).
- A UI click sound may play: `0x1401c2440` runs a sound call (`0x1411c1e60`) only
  when `0x1401d7d70` returns a non-zero byte in `bl`; for kind `0x16` the value
  returned in `bl` was not traced. UNKNOWN.

## 8. Unknowns (and what would resolve them)

1. **Button wire effects** - whether "Add"/"Accept"/"Remove"/"Teleport" send
   `friend_invite`, `friend_added`-accept, `friend_removed`, `teleport_request`.
   Not traced in `0x1402c2f00`. Resolve with a real-client capture against a test
   server, or a call-graph trace from the button handlers to the send queue.
2. **Does opening the panel request `friends_page`?** No packet enqueue was found
   on the open path, but the panel may send one when drawn/focused. Resolve with a
   capture or by tracing `0x1402c2f00`'s send-queue writes.
3. **Exact meaning of `[app+0x39c8]`** - realm id vs world/session id. Resolve by
   tracing the writer of that field.
4. **Click sound for kind 0x16** - depends on `0x1401d7d70`'s return in `bl`.
5. **Whether `/friends` behaves differently on the official server** - statically
   no; the command is fully client-side. Any server-side `/friends` text would be
   a separate chat message, not this command (docs/CHAT_RESEARCH.md).
6. **`/friend add <name>` UI hint** - the string `0x141f3e812` `/friend add <name>`
   is displayed in the UI, but the command line does not implement it. Whether the
   panel's name field implements adding is item 1.

## 9. Confidence table

| Claim | Status |
|---|---|
| `/friends` (8 chars) dispatched to `0x140069a99` | verified (`0x140069605`-`0x140069612`) |
| `/friend` (7 chars) dispatched to the same `0x140069a99` | verified (`0x140069553`-`0x140069564`) |
| Matching is on the first token, case-folded | verified (trim `0x140deefd0`, split `0x140025e50`, A-Z fold) |
| No arguments parsed on the friends branch | verified (no `0x140025e50` call; fixed kind `0x16`) |
| Handler sets UI kind `0x16` in `[app+0xea90]` | verified (`0x140069a99`, `0x1401d7f45`-`0x1401d7f4f`) |
| Kind `0x16` renders the friends/online panel `0x1402c2f00` | verified (jump table + string references) |
| `/friends` always in the multiplayer command list, ungated | verified (`0x14118cfc0`, 13 base entries) |
| No privilege/gamemode/mirror gate at dispatch | verified (constant assignment branch) |
| Panel open gate = realm/session present (+ dev-build escape) | verified instructions; `0x39c8` semantics inferred |
| Panel teleport gate = mirror byte OR item `0x1f4` | verified (`0x1402c83e8`-`0x1402c8404`) |
| Button wire effects / friends_page request | UNKNOWN |
| Click sound for kind `0x16` | UNKNOWN |

No credentials, tokens, account files or private player data were read or
reproduced for this report.

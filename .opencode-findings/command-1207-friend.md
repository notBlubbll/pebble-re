# `/friend` (singular spelling) - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(the repo-root `Pebble.exe` is the older 2026121206 build and was not used).

Method: read-only byte inspection of the installed image with `pefile` + targeted
Capstone 5.0.7 disassembly. No client attach/restart, no save, account, server or
capture access, no modification of any file. No fresh Binary Ninja analysis was
started (no bn server was running); existing dumps and findings were reused.
All addresses below are for the 1207 image. `VA = 0x140000000 + RVA`; in `.text`
file offset + `0xc00` = RVA, in `.rdata` file offset + `0x2400` = RVA
(addressing convention re-verified from the PE section table in this pass:
`.text` RVA `0x1000` at raw `0x400`; `.rdata` RVA `0x1f19000` at raw `0x1f16c00`).

## Executive summary

The singular `/friend` spelling **is dispatched** in 2026121207, and it is the only
client command word that is matched with a split immediate compare instead of a whole
8-byte compare: VA `0x140069553` (file `0x68953`) does
`mov eax, 0x6972662f` (`"/fri"`) / `xor eax, [rdi]` and `mov ecx, 0x646e6569` (`"iend"`) /
`xor ecx, [rdi+3]`, i.e. an exact 7-byte match for `/friend`. The plural `/friends` is a
separate exact 8-byte compare at VA `0x140069605` (file `0x68a05`), and **both jump to
the same handler `0x140069a99`** - that is the convergence point. A full `.text` scan
for the `"/fri"` immediate finds exactly these two sites, so no other code path handles
either spelling. The handler writes UI action id `0x16` into a small action struct and
calls the UI-mode switcher `0x1401c2440`; it parses no arguments (the trailing
`add|remove|accept|list|name` words are discarded), prints no chat line and sends
nothing over the network. No privilege/operator, gamemode, realm, mirror, mute or
connection gate is attached to the compare, the handler or the mode switch (contrast
`/msg`, which is gated by `[client+0x6211]` at `0x14006962b`). The exact friends-panel
behaviour (and whether the panel ever emits `friend_invite`/`friend_accept`/
`friend_remove`) is **UNKNOWN** - it is UI code not traced here.

## 1. Syntax string (help-table entry 77)

The built-in help table has 78 `(syntax, description)` rows; entry index 77
(0-based) is `/friend`. Row 77 of the descriptor table at file `0x1f370b0`
(VA `0x141f394b0`), read as four qwords `(sptr, slen, dptr, dlen)`:

```
77 syntax 0x141f39477 39 b'/friend [add|remove|accept|list] [name]'
77 desc   0x141f3949e 17 b'your friends list'
```

The second byte-identical copy of the table (file `0x21565f0`) has the same entry:

```
copy2 77 syntax 0x1421589b1 39 b'/friend [add|remove|accept|list] [name]'
copy2 77 desc   0x1421589d8 17 b'your friends list'
```

Repository cross-reference, `.opencode-findings/command-inventory-1207.md:123`:

> `77 /friend [add|remove|accept|list] [name]               - your friends list`

The same inventory notes the spelling mismatch with the multiplayer array,
`.opencode-findings/command-inventory-1207.md:144-145`:

> The help table spells `/friend` (singular, entry 77) while the array spells
> `/friends`; both forms should be treated as one command family until verified.

A UI hint repeats the singular form, file `0x1f3c402` / VA `0x141f3e802`:
`No friends yet. /friend add <name>` (the substring `/friend add <name>` starts at
file `0x1f3c412`). A separate multiplayer help line uses the plural, file
`0x1f414ce` / VA `0x141f438ce`: `/friends · /list/realm [name] · /tpa <player> · /tpaccept`.

## 2. Is the singular spelling dispatched? Yes

The dispatcher is the large function `0x1400685e0`-`0x140073d0d` (function range from
`.pdata`; the same range is used by `.opencode-findings/command-1207-msg.md:88-89`:
"inside the large local dispatcher"). Its flow for the chat input:

1. The message is taken from the input, split on whitespace, and only the **first
   token** is dispatched. Evidence in this function: the splitter state is built at
   `0x140068824`-`0x140068878` and the first word is fetched with
   `0x140068880: e8cbd5fbff call 0x140025e50`; the returned length becomes the
   dispatch length at `0x140068885: 4889d3 mov rbx, rdx`.
2. The token is lower-cased in place (SIMD ASCII lower-casing loop, e.g.
   `0x140068940: f3420f6f1c00 movdqu xmm3, [rax + r8]` ... `0x140068985: f3420f7f3c07
   movdqu [rdi + r8], xmm7`), so `/FRIEND` matches as well.
3. A jump table on `len - 2` (lengths 2..12) at `0x14006943a`:

```
14006943a: 488d43fe             lea rax, [rbx - 2]
14006943e: 4883f80a             cmp rax, 0xa
140069442: 488b742438           mov rsi, [rsp + 0x38]
140069447: 0f87b4050000         ja 0x140069a01
14006944d: 488d0dbc25eb01       lea rcx, [rip + 0x1eb25bc]     ; table 0x141f1ba10
140069454: 48630481             movsxd rax, dword ptr [rcx + rax*4]
140069458: 4801c8               add rax, rcx
14006945b: ffe0                 jmp rax
```

Table entries read from `0x141f1ba10` in this pass: `len 2 -> 0x14006945d`,
`len 3 -> 0x1400695bd`, `len 4 -> 0x14006950f`, `len 5 -> 0x1400694bd`,
`len 6 -> 0x14006a041`, `len 7 -> 0x140069553`, `len 8 -> 0x1400695f2`,
`len 9 -> 0x14006980d`, `len 10/11 -> 0x140069a01`, `len 12 -> 0x1400699e5`.

4. The length-7 case is the singular `/friend` compare, VA `0x140069553`
   (file `0x68953`), bytes `b8 2f 66 72 69 33 07 b9 69 65 6e 64 33 4f 03 09 c1
   0f 84 2f 05 00 00`:

```
140069553: b82f667269           mov eax, 0x6972662f        ; "/fri"
140069558: 3307                 xor eax, dword ptr [rdi]
14006955a: b969656e64           mov ecx, 0x646e6569        ; "iend"
14006955f: 334f03               xor ecx, dword ptr [rdi + 3]
140069562: 09c1                 or ecx, eax
140069564: 0f842f050000         je 0x140069a99
```

   The block continues with `/unmute` (`0x14006956a: b82f756e6d mov eax, 0x6d6e752f`
   `"/unm"`, `0x140069571: b96d757465 mov ecx, 0x6574756d` `"mute"`), showing that this
   length-7 block is a normal command block shared by `/friend` and `/unmute`.

5. The length-8 case at `0x1400695f2` contains the plural compare, VA `0x140069605`
   (file `0x68a05`), bytes `48 b8 2f 66 72 69 65 6e 64 73 48 39 07 0f 84 81 04 00 00`:

```
1400695f2: 48b82f61756374696f6e movabs rax, 0x6e6f69746375612f   ; "/auction"
1400695fc: 483907             cmp qword ptr [rdi], rax
1400695ff: 0f8469040000       je 0x140069a6e
140069605: 48b82f667269656e6473 movabs rax, 0x73646e656972662f ; "/friends"
14006960f: 483907             cmp qword ptr [rdi], rax
140069612: 0f8481040000       je 0x140069a99
140069618: 48b82f6d657373616765 movabs rax, 0x6567617373656d2f ; "/message"
```

Exhaustiveness: a raw scan of `.text` for the 4-byte immediate `2f 66 72 69`
(`"/fri"`) returns exactly two hits, `0x140069554` (singular, inside the `mov eax`) and
`0x140069607` (plural, inside the `movabs`). A raw scan for the contiguous 6 bytes
`friend` in `.text` returns no command compares other than the plural `movabs`; the
other `friend` hits in `.text` are UI text assembly (`0x13acd4`, `0x2c3ebe`,
`0x328319`) and the protocol-tag matcher (`0x112ed2b`, `0x112f875`, `0x112fa87`,
`0x112fac9`, `0x112fb4d`).

Reachability of the table for slash commands is corroborated outside this pass:
`.opencode-findings/command-1207-msg.md:38-43` documents `/msg` being dispatched from
the length-4 block of this same table (`cmp dword [rdi], 0x67736d2f` at
`0x14006951b`). The table is also entered from the connection-state path at
`0x140068f34: 80b810ee000000 cmp byte [rax + 0xee10], 0` /
`0x140068f3b: 0f84f9040000 je 0x14006943a` (and `0x140068f50: je 0x14006943a`).
The exact conditions of that pre-table branch are **not fully traced here**; it is
generic to all commands, not specific to `/friend`.

## 3. What the handler does

Handler `0x140069a99` (file `0x68e99`), bytes `c7 84 24 80 00 00 00 16 00 00 00
48 8d 94 24 80 00 00 00 48 89 f1 41 b0 01 e8 89 89 15 00 e9 1f 2c 00 00`:

```
140069a99: c784248000000016000000 mov dword ptr [rsp + 0x80], 0x16
140069aa4: 488d942480000000     lea rdx, [rsp + 0x80]
140069aac: 4889f1               mov rcx, rsi
140069aaf: 41b001               mov r8b, 1
140069ab2: e889891500           call 0x1401c2440
140069ab7: e91f2c0000           jmp 0x14006c6db
```

- `0x16` = 22 is a UI action id. No subcommand string is stored: the struct at
  `[rsp+0x80]` has only its first dword written (the `/auction` handler at
  `0x140069a6e` additionally writes `byte [rsp+0x84] = 1`, the `/friend` handler does
  not). The trailing words of the message are never read on this path - the token
  splitter state is not consulted again after the dispatch.
- `0x1401c2440` compares the requested action with the current UI state
  `[rsi+0xea90]` (`0x1401c2469: 8b0a mov ecx, [rdx]`,
  `0x1401c2474: 4139f8 cmp r8d, edi`, `0x1401c2477: 0f8592000000 jne 0x1401c250f`).
  If the friends panel is already open (current id == `0x16`), the jump-table
  default goes to the epilogue `0x1401c26d9` (just `add rsp, 0x138` / pops / `ret`)
  - i.e. re-issuing `/friend` while the panel is open is a no-op, not a toggle.
- For a different current state it clears UI fields
  (`0x1401c258d: c786b0c5000000000000 mov dword [rsi+0xc5b0], 0`;
  `0x1401c2597: c686c1c6000000 00 mov byte [rsi+0xc6c1], 0`;
  `0x1401c259e: 48c78640c5000000000000 mov qword [rsi+0xc540], 0`;
  `0x1401c25a9: 48c78620c5000000000000 mov qword [rsi+0xc520], 0`) and calls
  `0x1401d7d70` (`0x1401c25b7: 83ff10 cmp edi, 0x10` / `0x1401c25ba: 750e jne
  0x1401c25ca` / `0x1401c25ca: e8a1570100 call 0x1401d7d70`).
- `0x1401d7d70` copies the 20-byte action struct into the UI state
  (`0x1401d7f45: 8b4710 mov eax, [rdi + 0x10]` / `0x1401d7f48: 894310 mov [rbx + 0x10], eax`;
  `0x1401d7f4b: f30f6f07 movdqu xmm0, [rdi]` / `0x1401d7f4f: 660f7f03 movdqa [rbx], xmm0`,
  with `rbx = rsi + 0xea90` from `0x1401d7df0: 488d9e90ea0000 lea rbx, [rsi + 0xea90]`),
  closes other panel state (`0x1401d7f90: 48c78640810000ffffffff mov qword [rsi+0x8140], -1`),
  and resets two fields to 2 (`0x1401d7f9b: c786b0e4000002000000 mov dword [rsi+0xe4b0], 2`;
  `0x1401d7fa5: c78610e6000002000000 mov dword [rsi+0xe610], 2`). For id `0x16` none
  of its further special cases (`cmp r14d, 0xb`, `cmp r14d, 0xc`) apply.
- No chat print (`0x14021ba70`/`0x14021c670`) and no network send (`0x1411a1a70`) is
  called on this path.

Inference: `0x16` selects the friends panel (it is the only social panel reachable
from a command, and the friend UI strings are the panel's). The exact renderer for
id `0x16` was **not traced** - UNKNOWN.

## 4. Gates (privilege / gamemode / realm / mirror / connection)

No gate is attached to the `/friend` path in this build:

- The compare jumps straight to the handler (`0x140069564: je 0x140069a99`), and the
  handler contains no conditional branch at all before the call (section 3).
- Contrast `/message`, whose handler is gated by the `PBDMSG` v4 capability latch:
  `0x14006962b: 80be1162000000 cmp byte [rsi + 0x6211], 0` /
  `0x140069632: 0f844d210000 je 0x14006b785` (documented in
  `.opencode-findings/command-1207-msg.md:26-28`:
  > The handler is gated by exactly one client flag,
  > `[client+0x6211]` (`0x14006962b`, `je 0x14006b785`), which is the `PBDMSG` v4
  > "server has this message family" latch written by `mov byte [rax+0x6211], 1` at
  > `0x1402acbd2`.
  ). `/friend` has no `0x6211` read anywhere on its path.
- Contrast `/tpa`, whose handler `0x1400df810` (called at `0x140069549`) performs the
  mirror check documented in `.opencode-findings/friend-system-1207.md:238-240`:
  > `/tpa` queue helper `sub_1400dfee0`:
  > `if (*(arg1 + 0x3bc0) == 0) { arg2.w = 0x1f4; rax_1 = sub_14107cd10(arg1 + 0x6d50, arg2.w); }`
  > then `if (*(arg1 + 0x3bc0) != 0 || rax_1 != 0) { ... queue teleport request ... }`.
  `/friend` never reads `[client+0x3bc0]` or inventory `0x1f4`.
- No operator/privilege check (`[client+0x39c8]`/`[client+0x5ec8]` blocks), no gamemode
  check, no realm-key read, no mute check, and no connection-state check specific to
  `/friend`. The generic `[app+0xee10]` connection-state branch at `0x140068f34`
  (section 2) is shared by all commands; whether some session states divert before
  the table is **UNKNOWN** (not fully traced).
- Local-server context: `_re/server.py` has no `/friend` chat handler. Its slash-chat
  command list is `_re/server.py:1186`:
  > `if cmd in ("global", "world", "friends") and len(parts) > 1:`
  i.e. only the plural `friends` (a chat-channel selector), never the singular.

## 5. Local vs multiplayer routing

- The dispatch is **local**: the client consumes the command itself and switches UI
  state. Nothing is sent to the server by the handler (no `0x1411a1a70` call).
- The plural `/friends` additionally appears in the chat command-suggestion array A
  (file `0x2215ef0`); the singular does not. Array A is only the suggestion list, not
  the execution path - `.opencode-findings/command-1207-msg.md:68-70`:
  > Array A is consumed as the base command-suggestion list at VA `0x14118cfc0`
  > (`Pebble.exe:file 0x118c3c0`): `mov qword [rsp+0x28], 0xd` (13 entries),
  > `lea rdx, [0x142218348]`, `mov r8d, 0xd0` (13*16 bytes), `call memcpy` (`0x141e7ed60`).
  The plural-array details are the sibling agent's scope; the convergence point is
  the shared handler `0x140069a99`.
- The documentation already warns that server-side `/friends` is not a workaround,
  `docs/CHAT_RESEARCH.md:19-21`:
  > The tested
  > client intercepted slash commands locally; server-side `/global`, `/world` and
  > `/friends` are not established workarounds for that client.
- Wire-side friend traffic exists independently of these command spellings:
  `friend_invite`, `friend_added`, `friend_removed` are `ServerMessage` tags
  (`0x4a`-`0x4c`, table `0x142211400`) per `.opencode-findings/friend-system-1207.md:20-25`:
  > Friend-related
  > discriminants: `friends` `0x39`, `friends_page` `0x3a`, `direct_chat` `0x48`,
  > `friend_invite` `0x4a`, `friend_added` `0x4b`, `friend_removed` `0x4c`,
  > `teleport_request` `0x4d`, `teleported` `0x4e`.
  The local emulator answers these in `_re/server.py:1128`:
  > `elif t in ("friend_invite", "friend_accept", "friend_remove"):`
  (handler `handle_friend_action` at `_re/server.py:851`). Whether the friends panel
  emits them is UNKNOWN.

## 6. Observable effects

- Typing `/friend` or `/friends` (any case) with the friends panel closed: switches
  UI mode to id `0x16` (friends panel inferred), closing other panel state; no chat
  line is printed by the command itself.
- Typing either while the friends panel is already open: no-op (epilogue at
  `0x1401c26d9`).
- Trailing words (`add`, `remove`, `accept`, `list`, a player name) are ignored by
  the dispatcher: the same id `0x16` is stored for `/friend`, `/friend add Bob`,
  `/friends` etc. No literal `accept` or `add ` token exists anywhere in `.text`
  (raw scan), consistent with no textual subcommand parser.
- No network record and no local chat message is produced by the command path.

## 7. Convergence with the plural `/friends` sibling

Both compares - the singular 7-byte split compare at `0x140069553` and the plural
8-byte compare at `0x140069605` - jump to the identical handler `0x140069a99`
(`je 0x140069a99` at `0x140069564` and `0x140069612`). Behaviour after convergence is
identical; the only difference is the extra array-A suggestion entry for the plural
and the help-table entry for the singular.

## 8. Unknowns

- **Friends panel renderer/behaviour for action id `0x16`**: which UI is drawn and
  whether it has tabs for add/remove/accept/list. Resolve by dumping the UI match on
  `[app+0xea90]` (the panel's render function) or by a runtime observation.
- **Whether the panel sends `friend_invite` / `friend_accept` / `friend_remove`**:
  `friend_accept` and `teleport_accept` literals are unreferenced in 1207
  (`.opencode-findings/friend-system-1207.md:146-149`:
  > `friend_accept` at `0x14220fa42`: **no** qword pointer to it anywhere in the
  > file, and no `friend_c` immediate in `.text`
  ). Resolve with a real-client capture against the local server.
- **Subcommand semantics**: the help syntax promises `[add|remove|accept|list] [name]`
  but no parser was found; whether some other UI code consumes the words (e.g. a
  pre-filled input field) is UNKNOWN. Resolve by tracing the panel input code.
- **Pre-table branch conditions** (`[app+0xee10]`, `0x1411b0390`): generic, not
  friend-specific; whether they can divert a `/friend` message in some session
  states is UNKNOWN. Resolve by tracing that branch with a decompiler.
- **Offline behaviour**: the panel has offline strings (`Sample players: no server
  yet`, file `0x1f3c3d7` / VA `0x141f3e7d7`), but whether friend actions are disabled
  without a server is UNKNOWN.

## 9. Confidence table

| Claim | Status |
|---|---|
| Help entry 77 syntax `/friend [add\|remove\|accept\|list] [name]` | verified (table row + string, both copies) |
| Singular `/friend` compare at `0x140069553` | verified (bytes + disassembly) |
| Plural `/friends` compare at `0x140069605` | verified (bytes + disassembly) |
| Both jump to `0x140069a99` | verified (`je` targets) |
| Only these two `"/fri"` immediates in `.text` | verified (raw scan) |
| Dispatch is on the first, lower-cased token | verified for the token/lowercase code; exact pre-table branch not fully traced |
| Handler stores UI id `0x16` and calls `0x1401c2440` | verified |
| `0x16` = friends panel | inferred (not traced in the renderer) |
| No gate on the compare/handler/mode-set path | verified |
| Trailing subcommand words ignored by the dispatcher | verified (handler writes only the id) |
| Panel sends friend wire messages | unknown |
| `[app+0xee10]` branch can divert `/friend` | unknown |

## 10. Evidence index

| item | location | bytes/text |
|---|---|---|
| help syntax | file `0x1f37077` / VA `0x141f39477` | `/friend [add\|remove\|accept\|list] [name]` (39) |
| help description | file `0x1f3709e` / VA `0x141f3949e` | `your friends list` (17) |
| help syntax, copy 2 | file `0x21565b1` / VA `0x1421589b1` | same 39 bytes |
| UI hint | file `0x1f3c402` / VA `0x141f3e802` | `No friends yet. /friend add <name>` |
| plural hint line | file `0x1f414ce` / VA `0x141f438ce` | `/friends · /list/realm [name] · /tpa ...` |
| singular compare | VA `0x140069553` / file `0x68953` | `b82f667269 3307 b969656e64 334f03 09c1 0f842f050000` |
| plural compare | VA `0x140069605` / file `0x68a05` | `48b82f667269656e6473 483907 0f8481040000` |
| shared handler | VA `0x140069a99` / file `0x68e99` | `c784248000000016000000 ... e889891500 e91f2c0000` |
| dispatch length table | VA `0x141f1ba10` | len 7 -> `0x140069553`, len 8 -> `0x1400695f2` |
| UI mode switch | VA `0x1401c2440` | action-vs-state compare, calls `0x1401d7d70` for id `0x16` |
| UI state store | VA `0x1401d7d70` | copies 20-byte action to `[rsi+0xea90]`, closes other panel |

No credentials, tokens, account files, saves or private player data were read or
reproduced for this report.

# `/clearchat` - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(the repo-root `Pebble.exe` is the older 2026121206 build and was not used).
Method: read-only byte inspection and targeted Capstone disassembly of the installed image;
no client attach/restart, no save or asset access, no modification of anything.

## Addressing note

`VA = 0x140000000 + RVA`, and file offset is not RVA: `.text` RVA `0x1000` at raw `0x400`
(file offset `+0xc00` = RVA), `.rdata` RVA `0x1f19000` at raw `0x1f16c00`
(file offset `+0x2400` = RVA). Every `Pebble.exe:0x...` address below is a VA.

## Executive summary

`/clearchat` exists in the 2026121207 client in three places: built-in help table entry 73
(`/clearchat` - `clear your chat window`), index 12 of the 13-entry multiplayer command array A,
and the very first command branch of the local dispatcher `0x1400685e0`.
The dispatcher trims the submitted text, requires the result to be **exactly 10 bytes**, and
compares it case-insensitively against `/clearchat`. On match it clears the client's chat-entry
`Vec` at `[app+0xddd8]` (pointer) / `[app+0xdde0]` (length), dropping each `0xb8`-byte entry and
setting the length to 0, then zeroes the float chat-scroll value at `[app+0x7a68]`.
There is **no gate** on this path: no privilege, gamemode, realm, mirror, operator, owner or
server-capability check appears between dispatch entry and the clear (the realm-id check
`[app+0x39c8] != -1` is at `0x14006880a`, *after* the branch). The command is purely local:
the branch contains exactly one call (the per-entry drop) and queues no `ClientMessage`, and
the chat submit path routes every `/`-prefixed input into the dispatcher instead of sending it
as chat (`0x14003b79a`-`0x14003b7b3`). Array A membership only feeds the chat command
suggestion list built at `0x14118cfc0`; it is not an execution route.
Unknowns: server-side `/clearchat` (never sent by this client), the exact per-entry drop
callee semantics, the UI unit of `[app+0x7a68]`, the feedback for an over-long form such as
`/clearchat x`, and the other dispatcher call sites in the chat UI.

## 1. Existence

### 1.1 Built-in help table, entry 73

Help descriptor table copy 1 at `Pebble.exe:0x141f394b0` (file `0x1f370b0`), rows of
`(ptr,len,ptr,len)`; entry 73 row at `0x141f39dd0` (file `0x1f379d0`):

```
0x141f39dd0  bc 6a f3 41 01 00 00 00 0a 00 00 00 00 00 00 00
0x141f39de0  67 93 f3 41 01 00 00 00 16 00 00 00 00 00 00 00
```

i.e. syntax `&str` = (`0x141f36abc`, 10) and description = (`0x141f39367`, 22). Reading the
bytes: `0x141f36abc` = `/clearchat` and `0x141f39367` = `clear your chat window`:

> `/clearchat` ... `clear your chat window`

The identical row exists in the second table copy at `0x1421589f0` (file `0x21565f0`):
`0x142158897` = `/clearchat`, `0x1421588a1` = `clear your chat window`. This matches
`.opencode-findings/command-inventory-1207.md:119`:

> `73 /clearchat                                          - clear your chat window`

Note: `0x141f36abc` is the start of a packed literal run; the next literal begins
immediately after it at `0x141f36ac6` = `\t<Player> `. That neighbour is unrelated to the
help entry (the table stores length 10) and its role is UNKNOWN.

### 1.2 Multiplayer array A, index 12

Names blob at `Pebble.exe:0x1422182f0` (file `0x2215ef0`):

> `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`

`/clearchat` starts at `0x142218338`. The 16-byte `&str` descriptor table starts at
`0x142218348`; index 12 at `0x142218408` (file `0x2216008`):

```
0x142218408  38 83 21 42 01 00 00 00 0a 00 00 00 00 00 00 00
```

i.e. (`0x142218338`, 10). This matches `.opencode-findings/command-inventory-1207.md:136`.

### 1.3 Multiplayer help line

The multiplayer help run at `0x141f43948` (file `0x1f41548`) contains
`/msg <player> <message> · /r <message> · /clearchat`; `· /clearchat` starts at
`0x141f4396e` (`/clearchat` at `0x141f43970`). This is display text, not dispatch.

### 1.4 Dispatcher compare

Local dispatcher function `0x1400685e0`-`0x140073d0d` (`.pdata`). After trimming the input
(`call 0x140deefd0` at `0x140068653`, stored at `[rsp+0x410]`/`[rsp+0x418]`), the first
command check is `/clearchat`:

```
0x140068671  48 83 fa 0a              cmp rdx, 0xa
0x140068675  0f 85 88 01 00 00        jne 0x140068803
```

Every following byte is folded to lowercase (`lea r8d,[rcx-0x41]; cmp r8b,0x1a; setb; shl 5;
or`) and compared in order `/ c l e a r c h a t`:

```
0x140068691  41 80 f8 2f              cmp r8b, 0x2f   ; '/'
0x1400686b2  41 80 f8 63              cmp r8b, 0x63   ; 'c'
0x1400686d3  41 80 f8 6c              cmp r8b, 0x6c   ; 'l'
0x1400686f4  41 80 f8 65              cmp r8b, 0x65   ; 'e'
0x140068715  41 80 f8 61              cmp r8b, 0x61   ; 'a'
0x140068736  41 80 f8 72              cmp r8b, 0x72   ; 'r'
0x140068757  41 80 f8 63              cmp r8b, 0x63   ; 'c'
0x140068778  41 80 f8 68              cmp r8b, 0x68   ; 'h'
0x140068799  41 80 f8 61              cmp r8b, 0x61   ; 'a'
0x1400687b6  41 80 f8 74              cmp r8b, 0x74   ; 't'
0x1400687ba  75 47                    jne 0x140068803
```

This is the first command branch in the dispatcher, so no other handler can shadow it.
No contiguous `/clear...` immediate exists in `.text` (raw scan); the match is byte-by-byte.

## 2. Syntax and argument handling

- Input is `str::trim`-shaped: `0x140deefd0` walks UTF-8 chars forward and then backward while
  `char::is_whitespace` holds (checks `0x20`, `0x85`, the Unicode table at
  `[rip+0x11291dd]`; reverse loop at `0x140def119`). So surrounding whitespace is ignored.
- The trimmed length must be exactly `0xa` (10): `/clearchat`.
- The compare is ASCII case-insensitive (`/CLEARCHAT` matches).
- **No arguments are accepted by this branch.** `/clearchat x` has length 12 and falls through
  to the rest of the dispatcher; the exact feedback for that form is UNKNOWN (the generic
  fallback string `That command is unavailable in this session.` at `0x141f43762` is referenced
  at `0x140069a01`, but that path was not traced end-to-end).
- The help table and array A both spell it with no argument placeholder, consistent with this.

## 3. Local vs multiplayer routing

- Chat submit `0x140035c30`-`0x14004674e`: any non-empty input whose first byte is `/` is handed
  to the dispatcher and the function jumps to the epilogue instead of sending chat:

```
0x14003b79a  80 3b 2f                 cmp byte ptr [rbx], 0x2f
0x14003b79d  0f 85 cc 29 00 00        jne 0x14003e16f
0x14003b7a3  48 8b 4c 24 68           mov rcx, qword ptr [rsp + 0x68]
0x14003b7a8  48 89 da                 mov rdx, rbx
0x14003b7ab  49 89 f8                 mov r8, rdi
0x14003b7ae  e8 2d ce 02 00           call 0x1400685e0
0x14003b7b3  e9 a7 2f 00 00           jmp 0x14003e75f
```

  The same dispatcher call is reached from the in-realm branch at `0x140038e29`-`0x14003b7a3`
  (`cmp byte ptr [rbx], 0x2f; je 0x14003b7a3`) and from the no-realm branch
  (`0x140038e17 cmp dword ptr [rax+0x39c8], -1; je 0x14003b791`).
- Array A is the base suggestion list, not a routing table: `0x14118cfc0` copies 13 entries
  from `0x142218348` (`0x14118cffb 48 8d 15 46 b3 08 01` = `lea rdx,[0x142218348]`,
  `41 b8 d0 00 00 00` = `mov r8d,0xd0`, `48 c7 44 24 28 0d 00 00 00` = 13) and appends
  `/visit` when `[app+0x3540] != 0` and `/tp,/gamemode,/op,/deop` when `[app+0x5848] != 0`
  (`0x14118d01e 80 bf 40 35 00 00 00`, `0x14118d05d 80 bf 48 58 00 00 00`). Its only call
  sites are `0x14018c5b4` and `0x14018caf8` in `0x14018c420`. This matches
  `.opencode-findings/command-1207-msg.md:68-72`:

  > Array A is consumed as the base command-suggestion list at VA `0x14118cfc0` ... This is the chat command-suggestion builder, not the execution path.

- The `/clearchat` handler emits no `ClientMessage`: the branch `0x140068671`-`0x1400687fe`
  contains exactly one `call` (`0x1400687e3`, the per-entry drop) and never calls the send
  entry `0x1411a1a70`. So nothing about `/clearchat` is observable on the wire.

## 4. Gates

### 4.1 No gate on the clear path

Between the dispatcher entry and the handler there is no read of any privilege, gamemode,
realm, mirror, operator, owner or capability latch: `[app+0x5848]/[app+0x584a]` (operator),
`[app+0x3790]` (owner), `[app+0x3bc0]/[app+0x3bc8]` (mirror), `[app+0x6211]` (`PBDMSG` latch),
`[app+0x6215]` (chat channel latch) are all absent from `0x140068671`-`0x1400687fe`.
The only conditions are the trimmed length (`0xa`) and the ten byte compares.

### 4.2 The realm-id check is after the branch

```
0x14006880a  83 be c8 39 00 00 ff     cmp dword ptr [rsi + 0x39c8], -1
0x140068811  0f 84 67 16 00 00        je 0x140069e7e
```

`[app+0x39c8]` is the realm/world key with `-1` = none
(`.opencode-findings/command-1207-friends.md:254`: "`app+0x39c8` is a `u32` realm/world
identity with `-1` as \"none\""). Because `/clearchat` is handled at `0x140068671`, it works
both with and without a realm key.

### 4.3 Gates that are not on the path

No gamemode check, no spectator check, no mirror item check, no owner/test-realm check, no
mute check and no server capability latch. Whether the chat input itself is reachable in every
UI mode (e.g. spectator) is a UI-level question and is UNKNOWN.

## 5. Observable effects

Handler `0x1400687bc`-`0x1400687fe`:

```
0x1400687bc  48 8b be d8 dd 00 00     mov rdi, qword ptr [rsi + 0xddd8]   ; chat Vec ptr
0x1400687c3  48 89 f0                 mov rax, rsi
0x1400687c6  48 8b b6 e0 dd 00 00     mov rsi, qword ptr [rsi + 0xdde0]   ; chat Vec len
0x1400687cd  48 89 c3                 mov rbx, rax
0x1400687d0  48 c7 80 e0 dd 00 00 00  mov qword ptr [rax + 0xdde0], 0        ; len = 0
0x1400687db  48 85 f6                 test rsi, rsi
0x1400687de  74 14                    je 0x1400687f4
0x1400687e0  48 89 f9                 mov rcx, rdi
0x1400687e3  e8 88 a3 fa ff           call 0x140012b70                    ; drop one entry
0x1400687e8  48 81 c7 b8 00 00 00     add rdi, 0xb8
0x1400687ef  48 ff ce                 dec rsi
0x1400687f2  75 ec                    jne 0x1400687e0
0x1400687f4  c7 83 68 7a 00 00 00 00 00 00  mov dword ptr [rbx + 0x7a68], 0
0x1400687fe  e9 d4 7c 00 00           jmp 0x1400704d7                       ; epilogue
```

- **Chat log cleared.** The `Vec` at `[app+0xddd8]` (ptr) / `[app+0xdde0]` (len) / capacity at
  `[app+0xddd0]`, element size `0xb8`, align 8, is emptied: length set to 0 first, then every
  old element is dropped (stride `0xb8`). Capacity and allocation are retained (no free call
  in the branch). The same `Vec` is the chat-entry vector used by the chat portrait builder
  `0x14018d0d0` (`.opencode-findings/chat-portrait-renderer-1207.md:127-131`:
  "Builder `0x14018d0d0` reads the `0xb8` vector at context `+0xddd8/+0xdde0`") and for
  duplicate-toast suppression (`.opencode-findings/live-creative-1207.md:60-61`:
  "duplicate-toast suppression against the recent-notification vector at
  `[state+0xddd8]/[state+0xdde0]`, entry stride `0xb8`"). Clearing therefore also drops the
  entries used for toast de-duplication - an inference from the shared vector, not separately
  tested.
- **Scroll reset.** `[app+0x7a68]` is a float chat scroll value, proven by its arithmetic use:
  `0x140038b8f f3 0f 58 87 68 7a 00 00` (`addss xmm0, dword ptr [rdi+0x7a68]`) and
  `0x140038bfa f3 0f 11 9f 68 7a 00 00` (`movss dword ptr [rdi+0x7a68], xmm3`). The handler
  writes integer 0 = float `0.0`.
- **No feedback line.** No chat-print call (`0x14021ba70` / `0x14021c670`) occurs in the
  branch, so the command is silent.
- **No network traffic.** No `ClientMessage` is built or queued.

## 6. Unknowns

- **Server-side `/clearchat`**: this client never sends the string; whether any server
  implements a command of that name is UNKNOWN (nothing to resolve it in this read-only pass;
  would need the server sources or a live server test).
- **Per-entry drop callee `0x140012b70`**: its exact drop glue is inferred from the `Vec`
  layout and stride; not decompiled.
- **Unit/semantics of `[app+0x7a68]`**: proven float scroll value used in chat layout math;
  whether it is pixels, lines or a normalized offset is UNKNOWN.
- **Over-long form** (`/clearchat x`): falls through to the rest of the dispatcher; the exact
  feedback string was not traced.
- **Other dispatcher callers**: `0x141183c13`, `0x141185352`, `0x141185811` inside the chat UI
  function `0x141183060`-`0x14118814a` also call `0x1400685e0`; whether any of them can invoke
  `/clearchat` (e.g. clicking a command in a chat message) is UNKNOWN.
- **Reachability in every UI mode** (spectator, menus, disconnected): the dispatcher itself has
  no mode gate, but whether the chat input is available is a UI-level question not verified
  here.

# `/msg` (and the `/message` alias) - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(the repo-root `Pebble.exe` is the older 2026121206 build and was not used).
Method: read-only byte inspection and targeted Capstone disassembly of the installed image;
no client attach/restart, no save or asset access, no modification of anything.

## Addressing note (matters for every address below)

`VA = 0x140000000 + RVA`, but **file offset is not RVA**. Per the PE section table:
`.text` RVA `0x1000` at raw `0x400` (file offset `+0xc00` = RVA) and `.rdata` RVA `0x1f19000`
at raw `0x1f16c00` (file offset `+0x2400` = RVA). So `.text` file `0x6891b` is VA
`0x14006951b`, and `.rdata` file `0x1f413d1` is **VA `0x141f437d1`** (not `0x141f413d1`).
The command inventory's file offsets are correct; a few of its `.rdata` VAs were derived
with the naive base+offset rule and are `0x2400` low.

## Executive summary

`/msg` exists in the 2026121207 client in two places: the local command dispatcher
(`cmp dword [rdi], 0x67736d2f` at VA `0x14006951b`) and the 13-entry multiplayer command
array A in `.rdata` (descriptor at file `0x2215fa8`: pointer `0x142218319`, length 4).
`/message` is a true alias: the dispatcher compares the exact 8 bytes `/message` at
`0x140069618` and falls through to the same handler at `0x14006962b`; it is not in array A
and not in the help table. The handler is gated by exactly one client flag,
`[client+0x6211]` (`0x14006962b`, `je 0x14006b785`), which is the `PBDMSG` v4
"server has this message family" latch written by `mov byte [rax+0x6211], 1` at
`0x1402acbd2`. If the flag is clear the client prints
`Private messages are unavailable on this server.`; otherwise it splits the arguments,
and on success builds a `ClientMessage::direct_chat` record (tag `0x2f`, `player` +
`text`) and hands it to the send entry `0x1411a1a70` at `0x140069803`. No privilege,
gamemode, realm, mirror or operator check is on the `/msg` control flow. Empty or
missing arguments print `Use /msg <player> <message>.`. The server-side effect and the
exact word-to-field mapping are UNKNOWN.

## 1. Existence and dispatch in 2026121207

`/msg` dispatcher compare, `Pebble.exe:file 0x6891b` (VA `0x14006951b`):

```
14006951b: 81 3f 2f 6d 73 67        cmp dword ptr [rdi], 0x67736d2f   ; "/msg"
14006921: 0f 84 04 01 00 00        je 0x14006962b
```

(second line address is `0x140069521`; shown truncated above only to keep the pair together)

`/message` dispatcher compare, `Pebble.exe:file 0x68a18` (VA `0x140069618`):

```
140069618: 48 b8 2f 6d 65 73 73 61 67 65   movabs rax, 0x6567617373656d2f   ; "/message"
140069622: 48 39 07                        cmp qword ptr [rdi], rax
140069625: 0f 85 d6 03 00 00               jne 0x140069a01
```

On equality it falls through to the same `0x14006962b` handler as `/msg`. So
**`/message` is an alias of `/msg`** (same gate, same parse, same send path); it has no
separate message strings and no separate gate. It is absent from array A and from the
help table.

Array A membership: names start at file `0x2215ef0` (VA `0x1422182f0`); `"/msg"` is at
file `0x2215f19` (name bytes `2f 6d 73 67`), and its 16-byte `&str` descriptor at file
`0x2215fa8` is:

```
file 0x2215fa8: ptr 0x142218319  len 4
```

Array A is consumed as the base command-suggestion list at VA `0x14118cfc0`
(`Pebble.exe:file 0x118c3c0`): `mov qword [rsp+0x28], 0xd` (13 entries),
`lea rdx, [0x142218348]`, `mov r8d, 0xd0` (13*16 bytes), `call memcpy` (`0x141e7ed60`).
Array B entries are appended afterwards only when `[client+0x3540]` / `[client+0x5848]`
are non-zero. This is the chat command-suggestion builder, not the execution path.

Not in the built-in help table: the table's chat entries are only `/say` and
`/clearchat` (`.opencode-findings/command-inventory-1207.md:118-119`):

> `72 /say <message>                                       - show a message in chat`
> `73 /clearchat                                          - clear your chat window`

The multiplayer help block does list it, `Pebble.exe:file 0x1f41548` (VA `0x141f43948`):
`/msg <player> <message> · /r <message> · /clearchat`.

## 2. Syntax and argument handling

Usage literal, `Pebble.exe:file 0x1f4144b` (VA `0x141f4384b`), length `0x1c`:
`Use /msg <player> <message>.`

Handler entry `0x14006962b` (inside the large local dispatcher; the existing finding gives
its function range `0x1400685e0`-`0x140073d0d`, `.opencode-findings/chat-portrait-trigger-1207.md:106-108`):

```
14006962b: 80 be 11 62 00 00 00   cmp byte ptr [rsi + 0x6211], 0
140069632: 0f 84 4d 21 00 00      je 0x14006b785
140069638: 48 8d 8c 24 c0 01 00 00 lea rcx, [rsp + 0x1c0]
140069640: e8 0b c8 fb ff         call 0x140025e50
140069645: 48 85 c0               test rax, rax
140069648: 0f 84 53 2c 00 00      je 0x14006c2a1
```

- Empty argument string (`0x140025e50` returns null) -> usage print at `0x14006c2a1`:
  `lea rdx, [0x141f4384b]`, `mov r8d, 0x1c`, `call 0x14021c670`.
- Otherwise the argument buffer at `[rsp+0x1c0]` is split into words by
  `call 0x1403cade0` (`0x1400696ac`). `0x1403cade0` repeatedly calls `0x1404364a0`
  (a whitespace/word iterator) and builds a `Vec<&str>` at `[rsp+0x290]`.
- A second usage branch exists: `0x140069720: 4d 85 ff  test r15, r15` /
  `0f 84 68 2f 00 00  je 0x14006c68e`, and `0x14006c68e` again loads
  `[0x141f4384b]` with length `0x1c`. `r15` is the length produced by the formatting
  call `0x140df5120` at `0x1400696dc`; the exact input that makes it zero is UNKNOWN
  (consistent with an empty message part).
- Error branch: `0x140069750: 80 bc 24 80 00 00 00 00  cmp byte [rsp+0x80], 0` /
  `0f 85 56 79 00 00  jne 0x1400710b4` - a Rust abort/panic-style path, not a user
  message.

## 3. Local vs multiplayer routing

`/msg` is handled locally by the client and then sent over the network; it is not a
server-side command string and it does not print locally. The send construction at
`0x1400697e7`:

```
1400697e7: 48 c7 84 24 80 00 00 00 2f 00 00 00  mov qword ptr [rsp + 0x80], 0x2f
...
140069803: e8 68 82 13 01                     call 0x1411a1a70
```

`0x2f` is `ClientMessage::direct_chat { player, text }` (existing serializer analysis,
`.opencode-findings/chat-channels-deep-dive.md:18`):

> `0x2e` = `chat { text }`, `0x2f` = `direct_chat { player, text }`,
> `0x30` = `channel_chat { text, global, look?, friends? }`.

and `.opencode-findings/chat-channels-deep-dive.md:66`:

> - index `0x2c`, tag `0x2f` -> `0x1411261b0` (`direct_chat`)

The record assembled before the call has the shape tag `+0x0`, first Rust `String` at
`+0x8`, second Rust `String` at `+0x20` (`player` then `text`), matching the serializer
field order at `.opencode-findings/chat-channels-deep-dive.md:79-82`:

> 0x1411261df  lea     r9, [rel 0x14220f97a]    ; "direct_chat"
> 0x1411261ff  lea     r9, [rsi + 0x8]          ; "player" String
> 0x141126223  add     rsi, 0x20
> 0x141126227  lea     rdx, [rel 0x14220f976]   ; "text"

`0x1411a1a70` is the client-message send entry used elsewhere in the chat path
(`.opencode-findings/chat-portrait-trigger-1207.md:90-92`):

> The same record format (tag qword, ID at `+8`) is produced elsewhere, e.g. the event-batch
> initializer `0x1402c24e0` (`mov qword [rsp+0x28], 0x48; mov qword [rsp+0x30], <PB id>;
> call 0x1411a1a70`) and the realm-join block `0x1402b1080` (`PBBERD` v3, `PBHDIS` v3).

No local chat-print call (`0x14021ba70` / `0x14021c670`) occurs on the success path, so
the client does not echo the message itself.

## 4. Gates (exact branches)

### 4.1 The only `/msg` gate: `[client+0x6211]`

```
14006962b: 80 be 11 62 00 00 00   cmp byte ptr [rsi + 0x6211], 0
140069632: 0f 84 4d 21 00 00      je 0x14006b785        ; failure -> message
```

Failure block `0x14006b785`:

```
14006b785: 48 8d 15 45 80 ed 01   lea rdx, [rip + 0x1ed8045]   ; -> 0x141f437d1
14006b78c: 41 b8 30 00 00 00      mov r8d, 0x30
14006b792: 48 89 f1               mov rcx, rsi
14006b795: e8 d6 0e 1b 00         call 0x14021ba70            ; chat line
```

`0x141f437d1` is file `0x1f413d1`: `Private messages are unavailable on this server.`
(length `0x30` = 48, exact).

What the flag is: the huge event dispatcher writes it at `Pebble.exe:file 0x2abfd2`
(VA `0x1402acbd2`):

```
1402acbd2: c6 80 11 62 00 00 01   mov byte ptr [rax + 0x6211], 1
1402acbd9: e9 e0 a3 ff ff         jmp 0x1402a6fbe
```

Existing analysis identifies that arm as `PBDMSG` v4
(`.opencode-findings/chat-portrait-trigger-1207.md:103`):

> | `0x1402acbcd` | `[app+0x6211]=1` | `PBDMSG` v4 |

and `.opencode-findings/chat-portrait-trigger-1207.md:106-108`:

> `0x6211` is read only in the direct-message command handler (`0x14006962b`, `0x14006b441`,
> inside `0x1400685e0`-`0x140073d0d`), which supports "latch = server has demonstrated this
> message family". `0x6215` is read only in the chat send branch (`0x14003fd6f`), which chooses
> `channel_chat` (tag `0x30`) over plain `chat` (tag `0x2e`).

This pass independently verified the two reads (`0x14006962b`, `0x14006b441`) and the
single write (`0x1402acbd2`). It is a per-process, server-driven capability latch, not a
privilege, operator, gamemode, realm or mirror check.

### 4.2 Gates that are NOT on the `/msg` path

- **Mirror**: none. The `/msg` path never reads `[client+0x3bc0]`/`[client+0x3bc8]`.
  The byte-pattern hit at file `0x68ce7` (VA `0x1400698e7`,
  `cmp byte ptr [rcx + 0x3bc0], 0`) belongs to the `/home` help branch, and the `/msg`
  path jumps away at `0x140069808` (`jmp 0x14006c6c5`) before reaching it.
- **Test realm / owner**: none. File `0x68d9b` (VA `0x14006999b`,
  `cmp byte ptr [rcx + 0x3790], 0`) belongs to the `/test` help branch, same reason.
- **Privilege / gamemode / realm / mute**: no check appears between the gate and the send.
  The only branches are the argument-parse and usage branches in section 2.

### 4.3 Sibling `/r` (context only, not a full pass)

Array A lists `/r`; the dispatcher compare found in this pass spells `/reply`
(`Pebble.exe:file 0x6a05a`: `mov eax, 0x7065722f` "/rep" xor `[rdi]`, `movzx ecx, word [rdi+4]`
xor `0x796c` "ly"; `je 0x14006b530`). The `/reply` handler shares the same flag gate at
`0x14006b441` (`je 0x14006b66e`, printing the same `Private messages...` string), then
checks the last sender option at `[client+0x5e98]`: `cmp qword ptr [rsi + 0x5e98], -1` /
`je 0x14006c119` -> `No one has sent you a private message yet.` (length `0x2a`), else it
prints/uses `Use /r <message> to answer <player>.` and sends the same tag-`0x2f` record
(`0x14006b50f`-`0x14006b526`). Whether `/r` is an alias of `/reply` was not established here.

## 5. Message catalogue (exact strings, `.rdata`)

| string | file offset | VA | length | referenced at |
|---|---|---|---|---|
| `Private messages are unavailable on this server.` | `0x1f413d1` | `0x141f437d1` | `0x30` | `0x14006b785` (`/msg`), `0x14006b66e` (`/r`) |
| `Use /msg <player> <message>.` | `0x1f4144b` | `0x141f4384b` | `0x1c` | `0x14006c2a1`, `0x14006c68e` |
| `That command is unavailable in this session.` | `0x1f41362` | `0x141f43762` | `0x2c` | `0x140069a01` |
| `No one has sent you a private message yet.` | `0x1f41401` | `0x141f43801` | `0x2a` | `0x14006c119` (`/r`) |
| `Use /r <message> to answer <player>.` | `0x1f4142b` | `0x141f4382b` | (styled) | `0x14006c2f1` (`/r`) |

Notes:

- `That command is unavailable in this session.` is the generic unknown-command fallback,
  not a `/msg` gate. `/message` matches the 8-byte compare, so it never reaches
  `0x140069a01`; an unrecognised command does:
  ```
  140069a01: 48 8d 15 5a 9d ed 01   lea rdx, [rip + 0x1ed9d5a]   ; -> 0x141f43762
  140069a08: 41 b8 2c 00 00 00      mov r8d, 0x2c
  140069a11: e8 5a 2c 1b 00         call 0x14021c670
  ```
- The task's "0x1f41359 region" starts with a different styled literal:
  file `0x1f41359`: `05 2f 6d 73 67 20 c0 01 20 00` (byte `0x05` style marker,
  `/msg `, placeholder bytes `c0 01`, space). Its consumer was not found (no RIP-relative
  reference to it in `.text`), so its role is **UNKNOWN**.
- Immediately after the unavailable string: `No one has sent you a private message yet.`,
  then `\x1bUse /r <message> to answer <player>.` - the three are packed in one `.rdata` run.
- `Muted: <player>. /unmute <player> to hear them again.` follows
  `That command is unavailable in this session.` in the same run (file `0x1f4138e`),
  a mute-related string not used by the `/msg` path.

## 6. Observable effects

- `[client+0x6211] == 0`: one chat line, `Private messages are unavailable on this
  server.`, and no outgoing record.
- `[client+0x6211] != 0` with usable arguments: one outgoing `direct_chat` client
  message (tag `0x2f`) carrying the parsed player string and message string, handed to
  `0x1411a1a70`. No local echo and no client-side "sent" confirmation in this path.
- Missing/empty arguments: one chat line, `Use /msg <player> <message>.`.
- The server-side handling (delivery to the recipient, echo back) was not tested and is
  **UNKNOWN**; the existing wire analysis notes `direct_chat` was never observed on the
  wire in any capture (`.opencode-findings/chat-channels-deep-dive.md:84-85`):
  > This is the client's private-message variant: it carries the recipient. It was never observed
  > on the wire in any capture (see limitations).

## 7. Unknowns

- **Word-to-field mapping**: `0x1403cade0` provably splits the argument into words, but
  which word becomes `player`, how the rest is joined into `text`, and whether a
  missing message is rejected (second usage branch) are not proven. Resolve with a
  decompiler pass over `0x14006962b`-`0x140069808` or a runtime test on a throwaway
  server.
- **Recipient validation**: no online-player lookup was identified in the path; whether
  the client or server rejects an offline/unknown player is UNKNOWN.
- **Server effect**: whether the official/local server accepts `direct_chat` and how it
  renders it is UNKNOWN (never captured).
- **`PBDMSG` v4 trigger**: the exact wire message/shape that makes the server send it is
  UNKNOWN (existing finding, `.opencode-findings/chat-portrait-trigger-1207.md:121-122`:
  `unverified: exact JSON shape that yields PBCHST v4`; the same limitation applies to
  the `PBDMSG` arm).
- **Singleplayer**: by inference (`0x6211` is only set from a server-driven event) `/msg`
  prints unavailable in an offline world, but this was not executed.
- **`/message`**: alias conclusion is proven from control flow; whether the server or any
  UI ever uses that spelling is UNKNOWN.
- **`/r` vs `/reply`**: the dispatcher spelling proven here is `/reply`; array A spells
  `/r`. Alias relationship UNKNOWN.

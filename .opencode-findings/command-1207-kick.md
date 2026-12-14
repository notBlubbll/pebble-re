# `/kick <player> [seconds]` - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). The repo-root `Pebble.exe` is the older 2026121206 build and was not used.

Method: read-only static analysis - PE section mapping, printable-string extraction, `.pdata`
function-boundary lookup and targeted `llvm-objdump` disassembly of the 1207 image, plus
RIP-relative cross-reference scanning of `.text`. No Binary Ninja analysis was started, no bn
server was running, no client/service was attached to or restarted, and no binary, save, asset or
tracked file was modified. Addresses are given as `file offset` / `VA` for the 1207 image
(`.text`: file `0x400` = VA `0x140001000`; `.rdata`: file `0x1f16c00` = VA `0x141f19000`).

## Executive summary

`/kick` is a real, multiplayer-only chat command in the 1207 build. It is one of the 10 names in
the second static multiplayer command array (array B, `Pebble.exe:0x2216018`, text
`/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`) and it also appears in the chat
tab-completion list built from that array. It is NOT in the 78-entry local help table. The chat
dispatcher (`sub` at VA `0x1400685e0`-`0x140073d0d`, per `.pdata`) matches the command token
`/kick` at VA `0x140068c99` only when two server-driven client privilege bytes pass the gate at
VA `0x140068b9a` (`client+0x5ec8 == 1` and `client+0x5eca != 0`). The arm parses
`<player> [seconds]` (seconds = optional decimal u32; omitted = 0), with a usage fallback that
prints `Use /kick <player> [seconds].` (`Pebble.exe:0x1f42daa`, 29 bytes, referenced at
VA `0x14006c3e1`). On success it builds a client message with variant tag `0x4d` carrying an owned
player-name String, the seconds u32 and the Moderation action byte (kick = 0, ban = 1, unban = 2)
and hands it to the client send/queue function at VA `0x1411a1a70` (call site VA `0x140070498`).
Nothing is executed locally - `/kick` never changes the local world; the server is authoritative.
If the privilege gate fails, the command is not handled and the client prints
`That command is unavailable in this session.` (`Pebble.exe:0x1f41362`, 44 bytes, printed at
VA `0x140069a01`). The exact meaning of the two privilege bytes (operator level vs. capability
bit) and the server-side permission check remain UNKNOWN; what would resolve them is listed in
section 7.

## 1. Existence and declarations

- Multiplayer command array B, `Pebble.exe:0x2216018` (VA `0x142218418`), verbatim:
  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`
  - `/kick` starts at file `0x2216032` (VA `0x142218432`), 5 bytes.
  - Cross-reference in the existing inventory: `command-inventory-1207.md:138`
    (`/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`).
- Chat tab-completion builder at VA `0x14118d036` loads the array and appends entries, e.g.
  `Pebble.exe` (disassembly, VA `0x14118d036`):
  `leaq 0x108b3db(%rip), %rax   # 0x142218418`
  `movq %rax, 0xd0(%rbx)` / `movq $0x6, 0xd8(%rbx)`  (the `/visit`, 6-byte entry)
  The whole block is guarded by `cmpb $0x0, 0x3540(%rdi)` at VA `0x14118d01e`, i.e. the
  multiplayer command suggestions (including `/kick`) are only offered when that session flag
  is set.
- Operator help line, `Pebble.exe:0x1f42bbf` (VA `0x141f44fbf`), 70 bytes:
  `Operator: /kick <player> [seconds] · /ban <player> · /unban <player>`
  (the `·` separators are multi-byte non-ASCII). It is printed only if `client+0x5eca != 0`
  (see section 4).
- Usage/feedback literal, `Pebble.exe:0x1f42daa` (VA `0x141f451aa`), 29 bytes:
  `Use /kick <player> [seconds].`
- The local built-in help table (78 entries documented in `command-inventory-1207.md:46-123`)
  contains no `/kick` entry - `/kick` is not a singleplayer/local command.

## 2. Syntax and argument parsing (client side)

The dispatcher tokenises the chat line first (command token + args vector; the command token is
`%rdi`/`%rbx` = pointer/length, args live behind `0x188(%rsp)`). `/kick` is matched as the exact
5-byte token:

- `Pebble.exe` VA `0x140068c99`:
  `movl $0x63696b2f, %ecx` (`/kic`) / `movl (%rdi), %edx` / `xorl %ecx, %edx` /
  `movzbl 0x4(%rdi), %r8d` / `xorl $0x6b, %r8d` (`k`) / `orl %edx, %r8d` / `je 0x1400692f8`
- Re-check and arm entry VA `0x1400692f8` -> `0x140069c57`:
  `movb $0x1, %cl` (kick uses the `/kick` usage text) / `xorl %r14d, %r14d` (Moderation action
  kick = 0) / `xorl %r12d, %r12d` (default seconds = 0).
- Argument count `%rax`:
  - VA `0x140069c67`: `cmpq $0x1, %rax` / `je 0x140069323` -> one argument (`<player>`): seconds
    stays 0.
  - VA `0x140069c71`: `cmpq $0x2, %rax` / `setne %al` ... `jne 0x14006c3dd` -> exactly two
    arguments (`<player> <seconds>`) continue to seconds parsing; anything else goes to usage.
  - Seconds parsing starts at VA `0x140069c8a`; a one-character argument `+` or `-` is rejected
    (VA `0x140069cb9`: `cmpl $0x2b, %eax` / `je 0x14006c3dd`; `cmpl $0x2d, %eax` /
    `je 0x14006c3dd`). A leading `+` is otherwise skipped (VA `0x140069d98`:
    `cmpb $0x2b, %al` / `sete %dl` ... `addq %rdx, %r8`).
  - Digits are accumulated into a 32-bit value: short forms are unrolled at
    VA `0x140069db2`-`0x140069e17` (each digit checked `cmpl $0x9` -> `ja 0x14006c3dd`), 9+
    digits use the overflow-checked loop at VA `0x14006bf8f`:
    `mull %r11d` / `jo 0x1400703cf` / `addl %edx, %r12d` / `setb %al` ...
    `cmpl $0x9, %edx` / `ja 0x14006c3dd`. So seconds is a full non-negative u32
    (0..=4,294,967,295); `-1` is rejected as a non-digit.
  - Usage fallback VA `0x14006c3dd`: `testb %cl, %cl` / `je 0x14006c3fb` /
    `leaq 0x1ed8dc2(%rip), %rdx   # 0x141f451aa` / `movl $0x1d, %r8d` (29 = exact string length)
    / `callq 0x14021c670` (append chat line).
- No client-side validation that the named player exists, is not yourself, or is online; the
  name is copied verbatim into the outgoing message.

## 3. Local vs multiplayer routing

- `/kick` is a multiplayer command: it is in array B, not in the local help table, and its arm
  never touches local world state - it only constructs and sends a client message.
- Success path: after parsing, the payload is assembled and sent:
  - `Pebble.exe` VA `0x140070459`: `movq %r13, 0x88(%rsp)` (name len) /
    `movq %rbp, 0x90(%rsp)` (name ptr) / `movq %r13, 0x98(%rsp)` (capacity) /
    `movb %r14b, 0xa4(%rsp)` (Moderation action) / `movl %r12d, 0xa0(%rsp)` (seconds)
  - VA `0x140070481`: `movq $0x4d, 0x80(%rsp)` (message variant tag 0x4d = 77)
  - VA `0x14007048d`: `leaq 0x80(%rsp), %rdx` / `movq %r15, %rcx` /
    VA `0x140070498`: `callq 0x1411a1a70`
  - `0x1411a1a70` is the client message send/queue entry (it checks connection state
    `cmpl $-1, 0x33c0(%rcx)` and special-cases the `.creative-test:` realm name before copying the
    0x100-byte message and calling `0x1408fdc00`).
- Failure path (privilege gate not satisfied, or singleplayer): the token falls through the
  operator block (`0x140068bed` -> `0x140068d83`), then the second length table
  (`0x141f1b9fc`; length 5 maps to the `/time` check at `0x140068e8a`, which fails for `/kick`),
  then the general length table (`0x141f1ba10`; length 5 -> `/help`, `/home`, `/list`, `/mute`
  checks at `0x1400694bd`), and finally reaches VA `0x140069a01`:
  `leaq 0x1ed9d5a(%rip), %rdx   # 0x141f43762` / `movl $0x2c, %r8d` / `callq 0x14021c670`
  printing `That command is unavailable in this session.` (`Pebble.exe:0x1f41362`, 44 bytes).
  No `/kick` message is sent in this case.

## 4. Privilege gates (branch addresses)

The operator-command block is entered only after this gate (`Pebble.exe` VA `0x140068b9a`):

```
140068b9a: movq 0x38(%rsp), %rdx          ; client
140068b9e: movzbl 0x5ec8(%rdx), %ecx
140068ba1: cmpb $0x1, %cl
140068ba4: jne 0x140068bed
140068ba6: cmpb $0x0, 0x5eca(%rdx)
140068bad: je 0x140068bed
140068baf: leaq -0x3(%rbx), %rcx           ; command length - 3
140068bb3: cmpq $0x6, %rcx
140068bb7: ja 0x140068d83
140068bbd: leaq 0x1eb2e1c(%rip), %rdx   # 0x141f1b9e0   ; 7-entry length table
```

So `/kick` is only recognised as an operator command when `client+0x5ec8 == 1` AND
`client+0x5eca != 0`. When `client+0x5ec8 == 0` the block is skipped
(VA `0x140068bed`: `testb %cl, %cl` / `je 0x140068d83`); when it is non-zero but not 1 (or
`0x5eca == 0`) only the limited set is matched: length 9 `/gamemode`+`/teleport`, length 5
`/deop`, length 3 `/tp`+`/op`+`/gm` (`0x140068c0f`, `0x140068cb4`, `0x140068c5f`), never `/kick`.

Where the bytes come from:

- `client+0x5ec8` is written from a server-message payload byte at `Pebble.exe` VA
  `0x1402aa58d`: `movzbl 0x48f1(%rsp), %eax` / `movq 0x70(%rsp), %rcx` /
  `movb %al, 0x5ec8(%rcx)`. It is reset to 0 with
  `movl $0x0, 0x5ec8(%rsi)` at VA `0x14032772f`.
- `client+0x5eca` is set to 1 in the server-message dispatcher at VA `0x1402acb9a`:
  `movq 0x70(%rsp), %rax` / `movb $0x1, 0x5eca(%rax)`.
- No username, account id or local `operator` name list is compared anywhere on the `/kick`
  path; the privilege decision is entirely these server-provided bytes.

Help-UI gating of the `Operator:` lines (function at VA `0x1402f2f00`) confirms the same two
bytes: VA `0x1402f2f05` `cmpb $0x0, 0x5ec8(%rcx)` / `je 0x1402f3000` (if 0x5ec8 is zero all
operator lines are skipped); VA `0x1402f2f80` `cmpb $0x0, 0x5eca(%rsi)` / `je 0x1402f2fc0`
gates only the `/kick · /ban · /unban` line; VA `0x1402f2fc0`
`cmpb $0x0, 0x3878(%rsi)` additionally gates the realm-wide `/time`/`/weather` line.

UNKNOWN: the exact semantic of `0x5ec8` (operator level enum vs. boolean) and of `0x5eca`
(which capability bit it is). The evidence only proves: both are set from server messages and
both are required for `/kick`.

## 5. Observable effects

Client side (proven statically):

- `/kick <player>` -> outgoing message tag `0x4d` with fields `{String name, u32 seconds
  (0 if omitted), u8 action = 0}`; `/ban` -> action 1 and `/unban` -> action 2 through the same
  shared tail (`0x140068be5` `movb $0x1, %r14b` for ban; `0x140069309` `movb $0x2, %r14b` for
  unban; both jump to `0x14006930c`).
- The Moderation action enum is `kick/ban/unban`: `Pebble.exe:0x220db40` (VA `0x14220ff40`):
  `Moderationkickbanunban`, and the parser at VA `0x141131570` maps text to 0/1/2
  (`cmpl $0x6b63696b, (%rdx)` -> `movb $0x0, 0x1(%rax)`; `movb $0x1, 0x1(%rax)` for ban;
  `movb $0x2, 0x1(%rax)` for unban).
- Server-message surface around moderation (debug strings prove the variants):
  - `Pebble.exe:0x1f638c8`: `struct variant ServerMessage::Operator with 1 element`
  - `Pebble.exe:0x1f63910`: `struct variant ServerMessage::OperatorChanged with 2 elements`
  - `Pebble.exe:0x1f63960`: `actionstruct variant ServerMessage::Moderated with 2 elements`
- Feedback/display literals in `.rdata` (exact addresses): `Pebble.exe:0x1f42df8`
  `was kicked`; `0x1f42e02` `is banned`; `0x1f42e0b` `is no longer banned`;
  `0x1f42dc7` `is no longer an operator`; `0x1f42ddf` `is now an operator`. The two operator
  strings are selected in code at VA `0x1402aa798`:
  `leaq 0x1c9aa28(%rip), %rax   # 0x141f451c7` / `cmovneq %rcx, %rax` with
  `movl $0x18, %ecx` (24) vs `movl $0x12, %edx` (18).
- Disconnect reason: the client recognises the notice `You were kicked` and stores the owned
  reason string at `client+0x5eb0..0x5ec0`:
  - match at VA `0x1402a7735`: `movabsq $0x6572657720756f59, %rax` ("You were") /
    `movabsq $0x64656b63696b2065, %rcx` ("e kicked") / `xorq (%r12)` / `xorq 0x7(%r12)` /
    `orq %rax, %rcx` / `je 0x1402a78bc`
  - store at VA `0x1402a78ee`: `movq %r15, 0x5eb0(%rax)` / `movq %r12, 0x5eb8(%rax)` /
    `movq %rsi, 0x5ec0(%rax)`
  - literal at `Pebble.exe:0x1f29730`: `You were kicked rom this server.` (verbatim bytes
    `59 6f 75 20 77 65 72 65 20 6b 69 63 6b 65 64 20 72 6f 6d ...` - the missing `f` is in the
    binary) and at `0x1f29750`: `You are banned f`.

Server side (out of scope, UNKNOWN): what the `moderate` message does with the name, seconds and
action, whether the server re-checks the caller's privileges, how seconds = 0 vs. omitted is
interpreted (both send 0), and whether seconds is capped.

## 6. Message-field naming (probable, not fully proven)

The ClientMessage field-name run at `Pebble.exe:0x220d72d` (VA `0x14220fb2d`) contains
`moderateactionsecondsspy` (immediately after
`set_game_modemodecreative_stackcount` at `0x220d709`), which is consistent with a `moderate`
client message carrying `action` and `seconds` (and a `spy` field). The `/kick` arm's payload is
`{String, u32, u8}` at stack offsets `0x88/0xa0/0xa4` under tag `0x4d`; mapping the `u8` at
`0xa4` to the `action` field is inferred from `r14b` being 0/1/2 for kick/ban/unban, not proven
from a deserializer.

## 7. Unknowns and what would resolve them

- UNKNOWN: exact meaning of `client+0x5ec8` (values compared: 0 and 1; a payload byte is stored
  there) and `client+0x5eca`. Resolve by decompiling the server-message handlers around
  VA `0x1402aa58d` and `0x1402acb9f` (which ServerMessage variants they belong to - the
  neighbouring debug strings name `ServerMessage::Operator`, `::OperatorChanged`, `::Moderated`,
  `::GameMode`).
- UNKNOWN: exact tag-to-variant name for outgoing tag `0x4d`. Resolve by matching the
  ClientMessage variant-name table (serde descriptors) to index 77.
- UNKNOWN: which code formats `was kicked` / `is banned` / `is no longer banned` (no direct
  RIP-relative reference to those exact string starts was found in `.text`; they may be reached
  through a base pointer plus offset).
- UNKNOWN: server-side permission enforcement and seconds semantics. Resolve with the server
  source or an authorised runtime test (out of scope here).
- UNKNOWN: the `.creative-test:` realm interaction inside the send function
  (`0x1411a1a70`, VA `0x1411a1b0e` compares the realm name with `.creative`/`ve-test:`); how it
  affects `/kick` delivery was not traced.

## 8. Address index

| item | file offset | VA |
|---|---|---|
| dispatcher function (`.pdata`) | - | `0x1400685e0`-`0x140073d0d` |
| privilege gate reads | `0x67f9a`-`0x67fad` | `0x140068b9a`-`0x140068bad` |
| operator length table (7) | `0x1f195e0` | `0x141f1b9e0` |
| `/kick` token match | `0x68c99` | `0x140068c99` |
| kick arm entry | `0x69c57` | `0x140069c57` |
| seconds parse / usage branch | `0x69c8a`-`0x69e38` | `0x140069c8a`-`0x140069e38` |
| overflow-checked parse loop | `0x6bf8f`-`0x6bfdd` | `0x14006bf8f`-`0x14006bfdd` |
| usage string print | `0x6c3dd`-`0x6c3f6` | `0x14006c3dd`-`0x14006c3f6` |
| message tag `0x4d` | `0x70481` | `0x140070481` |
| send call | `0x70498` | `0x140070498` |
| send function | `0x11a0a70` | `0x1411a1a70` |
| `0x5ec8` writer | `0x2a995a` | `0x1402aa59a` |
| `0x5eca` writer | `0x2ab79f` | `0x1402acb9f` |
| `0x5ec8` reset | `0x326b2f` | `0x14032772f` |
| `You were kicked` match/store | `0x2a6735` / `0x2a68ee` | `0x1402a7735` / `0x1402a78ee` |
| help-UI gates | `0x2f2307` / `0x2f2382` / `0x2f23c2` | `0x1402f2f07` / `0x1402f2f80` / `0x1402f2fc0` |
| unavailable message print | `0x69a01` | `0x140069a01` |
| array B | `0x2216018` | `0x142218418` |
| `/kick` in array B | `0x2216032` | `0x142218432` |
| usage string (29 B) | `0x1f42daa` | `0x141f451aa` |
| operator `/kick` line (70 B) | `0x1f42bbf` | `0x141f44fbf` |
| `That command is unavailable...` (44 B) | `0x1f41362` | `0x141f43762` |
| `Moderationkickbanunban` | `0x220db40` | `0x14220ff40` |
| Moderation parser fn | `0x1131570` | `0x141131570` |

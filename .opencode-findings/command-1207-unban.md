# `/unban <player>` — Pebble 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). The repo-root `Pebble.exe` is the older 2026121206 build; every address
below is the installed 1207 image.

Method: read-only static analysis only. `pefile` for section mapping, `objdump` disassembly of
selected ranges, and byte-level scans for string/immediate references. No Binary Ninja analysis
was started (no bn server was running), no client attached or restarted, and no binary, save,
account or tracked file was written.

## Executive summary

`/unban <player>` is a real client command in 1207, but it is **not executed locally**: it is
intercepted in the connected-session dispatcher (`Pebble.exe:0x1400685e0`, `.pdata` end
`0x140073d0d`) and turned into an outgoing protocol message (tag `0x4d`) carrying the player name,
`action = 2` (the `Moderation::Unban` discriminant) and `seconds = 0`, then handed to the send
function `0x1411a1a70`. The interception is gated by `[client+0x5ec8] == 1` **and**
`[client+0x5eca] != 0` (`Pebble.exe:0x140068b9a-0x140068bad`) — the same precondition as `/ban`,
and notably **not** the operator flag `0x5ecb` that the live-creative gate reads. The command takes
exactly one argument; a wrong argument count prints the shared usage template
`Use <command> <player>.` (`Pebble.exe:0x14006c414`). In a connected `.creative-test:` realm it is
refused with `Leave the private test realm with /test first.` (`Pebble.exe:0x140069d42`).
`/unban` also appears in the operator autocomplete list (array B) and in the operator help block.
The exact semantics of the two gate bytes and the wire JSON of tag `0x4d` are **UNKNOWN**
(see section 6).

## 1. Existence and spellings

### 1.1 Multiplayer array B (autocomplete/hint list)

The two static command-name arrays are:

- Array A, 13 descriptors starting `Pebble.exe:0x142218348` (file `0x2215f48`), first entry
  `/help` (`len 5`).
- Array B, a bare concatenated name block starting `Pebble.exe:0x142218418` (file `0x2216018`):

> `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather` — verbatim bytes at
> `Pebble.exe:0x142218418`, where `/unban` occupies `Pebble.exe:0x14221843b` (file `0x221603b`,
> len 6).

Array B is consumed by the session command-list builder `0x14118cfc0`, which copies the 13 array-A
descriptors and then appends array-B names conditionally:

> `0x14118cffb 48 8d 15 46 b3 08 01 lea rdx, [rip + 0x108b346]` -> `0x142218348`
> `0x14118d00b e8 50 1d cf 00    call 0x141e7ed60` (memcpy 0xd0 bytes = 13 descriptors)

and for `/unban`:

> `0x14118d13c 4c 8d 05 f8 b2 08 01 lea r8, [rip + 0x108b2f8]` -> `0x14221843b` (`/unban`)
> `0x14118d148 48 c7 44 08 28 06 00 00 00 mov qword ptr [rax + rcx + 0x28], 6`

This append is only reached when `[client+0x5848] == 1` and `[client+0x584a] == 1`
(`Pebble.exe:0x14118d0df cmpb $0x1, 0x5848(%rdi)` / `0x14118d0ec cmpb $0x1, 0x584a(%rdi)`), after
`/kick` and `/ban` were appended from the same block (`0x142218432`, `0x142218437`). The same
function adds `/visit` when `[client+0x3540] != 0` (`Pebble.exe:0x14118d01e`) and `/tp`,
`/gamemode`, `/op`, `/deop` when `[client+0x5848] != 0`. So array B is a UI hint list, not the
execution gate; it shows `/unban` only to sessions that also advertise `/kick`/`/ban`.

### 1.2 Operator help block

The help line is part of the operator help block (the "Operator line at 0x1f42b35 region" from the
task). Exact substrings:

> `Pebble.exe:0x141f44fbf` (70 bytes): `Operator: /kick <player> [seconds] · /ban <player> · /unban <player>`
> `Pebble.exe:0x141f44f35` (87 bytes): `Operator: /tp <player|home> · /gamemode <0|1|2> (2: spectator, unseen) · /op · /deop`
> `Pebble.exe:0x141f44f8c` (51 bytes): `/tp <player> opens their Home when they're offline.`

They are printed by `sub_1402f2f00` (`Pebble.exe:0x1402f2f00-0x1402f3006`):

> `0x1402f2f05 80 b9 c8 5e 00 00 00 cmp byte ptr [rcx + 0x5ec8], 0`
> `0x1402f2f0c 0f 84 ee 00 00 00    je 0x1402f3000`
> `0x1402f2f80 80 be ca 5e 00 00 00 cmp byte ptr [rsi + 0x5eca], 0`
> `0x1402f2f87 74 37                je 0x1402f2fc0`

i.e. the whole operator block needs `0x5ec8 != 0`, and the `/kick · /ban · /unban` line is
additionally hidden unless `0x5eca != 0`.

### 1.3 `Moderation::Unban` enum variant

A Rust enum named `Moderation` with variants `kick`, `ban`, `unban` exists in `.rdata`:

> `Pebble.exe:0x14220ff40`: `Moderationkickbanunban` followed by descriptors
> `0x14220ff4a len 4` (`kick`), `0x14220ff4e len 3` (`ban`), `0x14220ff51 len 5` (`unban`)

Its `FromStr`-style parser is `Pebble.exe:0x141131570-0x14113160a` (`.pdata` exact bounds). The
`unban` arm:

> `0x1411315b0 49 83 f8 05          cmp r8, 5` (input length)
> `0x1411315b6 b9 75 6e 62 61       mov ecx, 0x61626e75` (`unba`)
> `0x1411315bb 33 0a                xor ecx, dword ptr [rdx]`
> `0x141131bd 44 0f b6 4a 04       movzx r9d, byte ptr [rdx + 4]`
> `0x141131c2 41 83 f1 6e          xor r9d, 0x6e` (`n`)
> `0x141131cb c6 40 01 02          mov byte ptr [rax + 1], 2` (discriminant 2 = Unban)

The neighbouring arms set `0` for `kick` (`0x14113158c movb $0x0,0x1(%rax)`) and `1` for `ban`
(`0x1411315aa movb $0x1,0x1(%rax)`).

### 1.4 What does not contain it

- The 78-entry built-in help table (`.opencode-findings/command-inventory-1207.md:123`, last row
  `/friend [add|remove|accept|list] [name] - your friends list`) has no `/unban` row; `/unban` is
  only in the operator help block of 1.2.
- `.text` contains no standalone `unban` literal (`count unban: 0` across the whole `.text`); the
  only dispatcher match is a split immediate compare (section 2).

## 2. Syntax and argument handling

The dispatcher matches `/unban` with a split immediate (length-6 jump-table slot, index 3 of
`Pebble.exe:0x141f1b9e0`):

> `0x140068d6a b9 2f 75 6e 62    mov ecx, 0x626e752f` (`/unb`)
> `0x140068d6f 33 0f             xor ecx, dword ptr [rdi]`
> `0x140068d71 0f b7 57 04       movzx edx, word ptr [rdi + 4]`
> `0x140068d75 81 f2 61 6e 00 00 xor edx, 0x6e61` (`an`)
> `0x140068d7b 09 ca             or ecx, edx`
> `0x140068d7d 0f 84 86 05 00 00 je 0x140069309`

`rdi` is the command text, `rbx` its length. This is the only `/unb…` immediate in `.text`
(`count /unb in .text: 1`).

On match:

> `0x140069309 41 b6 02          mov r14b, 2` (Moderation::Unban)
> `0x14006930c 31 c9             xor ecx, ecx`
> `0x14006930e 4c 8b bc 24 a0 01 00 00 mov r15, qword ptr [rsp + 0x1a0]`
> `0x140069316 45 31 e4          xor r12d, r12d` (seconds = 0)
> `0x140069319 48 83 f8 01       cmp rax, 1` (exactly one argument)
> `0x14006931d 0f 85 4e 09 00 00 jne 0x140069c71`

`rax` is the parsed argument count (the argument vector at `[rsp+0x188]` holds `(ptr,len)` pairs:
`[rax+8]` is the first argument's length, `[rax+0x10]/[rax+0x18]` the second's).

Wrong argument count goes to `0x140069c71`, which for `/unban` always fails because `cl = 0`:

> `0x140069c71 48 83 f8 02       cmp rax, 2`
> `0x140069c75 0f 95 c0          setne al`
> `0x140069c78 89 ca             mov edx, ecx`
> `0x140069c7a 80 f2 01          xor dl, 1`
> `0x140069c7d 08 c2             or dl, al`
> `0x140069c84 0f 85 53 27 00 00 jne 0x14006c3dd`

For `/kick` `cl = 1` (`0x140069c57 b1 01 mov cl, 1`), so `/kick <player> <seconds>` can parse a
second numeric argument; for `/ban` and `/unban` a second argument is rejected. The rejection path
builds the usage text from the format string at `Pebble.exe:0x141f437bf`:

> `0x141f437bf`: `\x04Use \xc0\n <player>.\x00` (the `\xc0` is the project's colour-marker byte;
> `\n` is a format placeholder for the command name)

and prints it:

> `0x14006c414 48 8d 15 a4 73 ed 01 lea rdx, [rip + 0x1ed73a4]` -> `0x141f437bf`
> `0x14006c428 e8 b3 11 df 01       call 0x141e5d5e0` (format)
> `0x14006c443 e8 28 02 1b 00       call 0x14021c670` (toast)

So `/unban`, `/unban foo bar` and a bare `/unban` all produce `Use /unban <player>.`, while
`/unban foo` proceeds. The `/kick` misuse message is a different literal
`Pebble.exe:0x141f451aa`: `Use /kick <player> [seconds].`

## 3. Local-vs-multiplayer routing

`/unban` is **multiplayer-routed**: it is only matched inside the connected-session dispatcher
`Pebble.exe:0x1400685e0-0x140073d0d` (bounds from `.pdata`) and the handler sends a protocol
message. No local state write for unbanning exists on the path (no local ban list is touched; the
only memory writes are the temporary message buffer and the argument copy).

Message construction after the argument checks:

> `0x14007041f e8 bc 3d 2e 01    call 0x1413541e0`
> `0x140070431 e8 6a 3d 2e 01    call 0x1413541a0` (allocate name buffer)
> `0x14007044d e8 0e e9 e0 01    call 0x141e7ed60` (copy the player-name bytes)
> `0x140070459 4c 89 ac 24 88 00 00 00 mov qword ptr [rsp + 0x88], r13` (name length)
> `0x140070461 48 89 ac 24 90 00 00 00 mov qword ptr [rsp + 0x90], rbp` (name pointer)
> `0x140070471 44 88 b4 24 a4 00 00 00 mov byte ptr [rsp + 0xa4], r14b` (action = 2)
> `0x140070479 44 89 a4 24 a0 00 00 00 mov dword ptr [rsp + 0xa0], r12d` (seconds = 0)
> `0x140070481 48 c7 84 24 80 00 00 00 4d 00 00 00 mov qword ptr [rsp + 0x80], 0x4d`
> `0x140070498 e8 d3 15 13 01    call 0x1411a1a70` (send; rcx = r15)

`0x1411a1a70` is the same send routine used by `creative_stack` (`.opencode-findings/live-creative-1207.md:119`,
quote: `0x1402f3375  e8f6e6ea00        call 0x1411a1a70                  ; send`). The tag `0x4d` (77)
is the internal client-message discriminant; the payload layout observed is
`{tag: u64 = 0x4d, name: string, seconds: u32, action: u8}`.

The client-message vocabulary in `PROTOCOL.md:462` lists exactly the matching fields:

> `op op_teleport set_game_mode mode moderate action seconds spy portal_stroke stroke`

and the server side in `PROTOCOL.md:491-492`:

> `watched_poses blast_wave pong error update_required operator operator_changed`
> `moderated game_mode mob_roles player_hurt player_slain dungeon_prize ground_items`

So the wire type is most plausibly `moderate` with `action`/`seconds`; the exact JSON field names
and the tag-to-name mapping are **UNVERIFIED** (section 6).

If the precondition in section 4.1 fails, `/unban` is not matched here and control reaches the
generic path at `Pebble.exe:0x140068d83`, then the classifier call:

> `0x1400693dd 48 89 f9          mov rcx, rdi`
> `0x1400693e0 48 89 da          mov rdx, rbx`
> `0x1400693e6 e8 95 a3 17 01    call 0x1411e3780`
> `0x1400693f2 0f 84 80 00 00 00 je 0x140069478`

The false arm prints `Pebble.exe:0x141f439e3` (98 bytes): `That command is unavailable in the
connected test realm. /test returns you to your previous realm.` The true arm continues into the
generic local-command chain (`0x14006943a` length jump table `0x141f1ba10`) or chat forwarding.
What `0x1411e3780` classifies is not proven here.

## 4. Gates and branch addresses

### 4.1 Precondition `[client+0x5ec8] == 1 && [client+0x5eca] != 0`

> `0x140068b9a 0f b6 8a c8 5e 00 00 movzx ecx, byte ptr [rdx + 0x5ec8]`
> `0x140068ba1 80 f9 01             cmp cl, 1`
> `0x140068ba4 75 47                jne 0x140068bed`
> `0x140068ba6 80 ba ca 5e 00 00 00 cmpb $0x0, 0x5eca(%rdx)`
> `0x140068bad 74 3e                je 0x140068bed`

With both satisfied, the length-3..9 jump table at `Pebble.exe:0x141f1b9e0` runs
(`0x140068bbd lea rdx, [rip + 0x1eb2e1c]`); `/unban` is index 3. If `0x5ec8 == 0` the code jumps to
the generic path (`0x140068bed 84 c9 test cl,cl` / `0x140068bef 0f 84 8e 01 00 00 je 0x140068d83`);
if `0x5ec8 != 0` but `0x5eca == 0`, the same `0x140068bed` block handles only the length 3/5/9
commands (`/tp`, `/op`, `/gm`, `/kick`, `/deop`, `/gamemode`, `/teleport`) and `/unban` (length 6)
falls through to the generic path.

This is the **only** privilege check between typing `/unban` and sending the message. In
particular the operator flag `0x5ecb` (`PBOPER.6`, `.opencode-findings/creative-middle-click-server-options.md:135`,
quote: `` `0x5ecb` | `!= 0` | `0x1402acbf4 mov byte [rax+0x5ecb], 0x1` | operator flag ``) is not
read on this path; it is read only by the live-creative gate
(`Pebble.exe:0x1402f311d 80 bf cb 5e 00 00 00 cmpb $0x0, 0x5ecb(%rdi)`).

### 4.2 `0x5ec8` (writer, readers)

Single writer:

> `0x1402aa59a 88 81 c8 5e 00 00 mov byte ptr [rcx + 0x5ec8], al`
> `0x1402aa58d 0f b6 84 24 f1 48 00 00 movzx eax, byte ptr [rsp + 0x48f1]`

inside the arm selected by the marker compare `0x1402aa535 48 39 c8 cmp rcx, rax` after
`0x1402aa52b 48 b9 04 00 48 53 54 50 42 50 movabs rcx, 0x5042505453480004` (`PBPTSH.4`;
`.opencode-findings/command-1207-tp.md:120-126`). It is cleared on teardown:

> `0x14032772c c7 86 c8 5e 00 00 00 00 00 00 mov dword ptr [rsi + 0x5ec8], 0` (clears 0x5ec8..0x5ecb)

Readers in `.text`: `0x140068b9a` (this dispatcher), `0x140068e7e` (`/day`, `/night` require
`== 1`), `0x140068eb1` (`/time`, `/weather` require `!= 0`), `0x1402f2f04` (operator help display),
`0x1402f3065` (live-creative gate). The exact meaning is **UNKNOWN**: prior work reads it as a
server-delivered game-mode/permission byte (`.opencode-findings/live-creative-1207.md:80-84`,
quote: "That is consistent with a mode/permission byte (e.g. creative mode or realm permission),
but it is an inference, not proven."), while `/tp` research calls it "operator-ish"
(`.opencode-findings/command-1207-tp.md:23`).

### 4.3 `0x5eca` (writer, readers)

Single writer, in the `PBMODE.4` marker arm:

> `0x1402a9d7e 48 b9 04 00 45 44 4f 4d 42 50 movabs rcx, 0x50424d4f44450004`
> `0x1402a9d88 48 39 c8             cmp rcx, rax`
> `0x1402a9d8b 0f 84 09 2e 00 00    je 0x1402acb9a`
> `0x1402acb9f c6 80 ca 5e 00 00 01 mov byte ptr [rax + 0x5eca], 1`

Readers: `0x140068ba6` (this dispatcher) and `0x1402f2f80` (operator help). It is cleared by the
same teardown dword write at `0x14032772c`. Its exact meaning is **UNKNOWN**; the reasonable
inference (not proven) is a server-granted capability/moderator flag, since it gates the
kick/ban/unban help line and the kick/ban/unban dispatch. The JSON message name behind
`PBMODE.4` was not located.

### 4.4 Connected `.creative-test:` realm

When `[rsp+0x350]` dereferences to `2` and the joined realm key has the 15-byte prefix
`.creative-test:`, the dispatcher takes a special branch:

> `0x140068ccd 48 8b 8c 24 50 03 00 00 mov rcx, qword ptr [rsp + 0x350]`
> `0x140068cd5 48 8b 09             mov rcx, qword ptr [rcx]`
> `0x140068cde 83 f9 02             cmp ecx, 2`
> `0x140068ce8 48 83 b9 e0 39 00 00 0f cmpq $0xf, 0x39e0(%rcx)`
> `0x140068cfe 48 8b 15 03 01 1b 02 mov rdx, qword ptr [rip + 0x21b0103]` -> `0x142218e08` (`.creative-test:`)
> `0x140068d16 0f 84 2e 06 00 00    je 0x14006934a`

In that branch only `/gm`, `/tp`, `/gamemode`, `/teleport` are routed onward
(`0x14006934a 48 83 fb 03 cmp rbx, 3` / `0x14006934e je 0x140069d12` /
`0x140069358 0f 85 e4 01 00 00 jne 0x140069d42`); `/unban` (len 6) reaches:

> `0x140069d42 48 8d 15 33 b4 ed 01 lea rdx, [rip + 0x1edb433]` -> `0x141f4517c`
> `0x140069d49 41 b8 2e 00 00 00    mov r8d, 0x2e` (46 bytes)
> `0x140069d57 e8 14 29 1b 00       call 0x14021c670`

The literal `Pebble.exe:0x141f4517c` (46 bytes) is `Leave the private test realm with /test first.`
This applies equally to `/kick` and `/ban`.

### 4.5 No identity check

No username, GUID, account or owner byte (`0x3790`) is read anywhere on the `/unban` path; the
privilege decision is entirely the two session bytes in 4.1 (plus the test-realm branch in 4.4).

## 5. Observable effects

- **Outgoing protocol message** tag `0x4d` with the player name, `seconds = 0`, `action = 2`
  (section 3). No local effect, no local ban list, no local UI state change besides the usage
  toast on error.
- **Usage toast** `Use /unban <player>.` on wrong argument count (section 2).
- **Test-realm toast** `Leave the private test realm with /test first.` in a connected
  `.creative-test:` realm (section 4.4).
- **Server-driven notices** the player may see afterwards (these are the server's `moderated` /
  `operator_changed` messages, not produced by the `/unban` handler itself):
  `Pebble.exe:0x141f45202` `is banned`, `Pebble.exe:0x141f4520b` `is no longer banned`,
  `Pebble.exe:0x141f451f8` `was kicked`, `Pebble.exe:0x141f451df` `is now an operator`,
  `Pebble.exe:0x141f451c7` `is no longer an operator`; disconnect text at
  `Pebble.exe:0x141f2bb30` `You were kicked rom this server.` and
  `Pebble.exe:0x141f2bb50` `You are banned f…`.
- **Autocomplete/hint entry** `/unban` when `[client+0x5848] == 1 && [client+0x584a] == 1`
  (section 1.1).

## 6. Unknowns

- `UNKNOWN:` exact semantics of `[client+0x5ec8]` and `[client+0x5eca]`. Proven: writers, readers,
  gate branches above. To resolve: map the `PBPTSH.4` and `PBMODE.4` marker arms to their JSON
  message names and capture a real session's values while typing `/unban`.
- `UNKNOWN:` whether the server enforces operator privilege for `moderate`/unban. The client gate
  is only a local UI/session check; server code is not in this binary. To resolve: server-side
  code or a capture against an official/local server with a non-operator account.
- `UNKNOWN:` the wire JSON of tag `0x4d` (type name and field names). Indirect evidence points to
  `moderate` with `action`/`seconds` (`PROTOCOL.md:462`). To resolve: a capture of `/unban` on the
  wire, or the serializer arm for tag `0x4d`.
- `UNKNOWN:` whether the `moderate` action is serialized as the string `unban` (the enum variant
  names exist at `0x14220ff51`) or as the numeric discriminant `2`. Same resolution.
- `UNKNOWN:` the meaning of `[rsp+0x350]` (operator level?) and `[client+0x5848]/[client+0x584a]`
  (hint-list gates). Only their comparisons are proven here.
- `UNKNOWN:` whether `/unban` is also accepted as forwarded plain chat text when the gate fails
  (the fallback at `0x1400693dd` / classifier `0x1411e3780` was not fully traced).
- `UNKNOWN:` whether the 1206 repo-root build has the same code; all addresses here are 1207 only.

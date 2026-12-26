# `/deop` - Pebble 2026121207 static documentation

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-computed with `Get-FileHash` in this session and matching the task hash). The `Pebble.exe`
in the repo root is the older 2026121206 build.

Method: read-only static analysis of the installed 1207 image - pefile section mapping,
capstone linear disassembly anchored at `.pdata` function bounds, raw string/immediate
scans, plus the existing findings in `.opencode-findings/`. No Binary Ninja session was
started (none was running: `bn.status` returned `{"session":null,"ready":false}`); no
client or service was attached to or restarted; no binary, save, asset or tracked file was
modified. Addresses are `file offset / VA` for the 1207 image (image base `0x140000000`;
`.text` VA = file + `0x140000c00`, `.rdata` VA = file + `0x140002400`). Quoted instructions
are verbatim capstone output; quoted strings are verbatim file bytes.

## Executive summary

`/deop` exists in 1207 as an operator command: it is the last literal of the multiplayer
command-name pool (array B, `Pebble.exe(1207):0x14221842d`), it is named in the operator help
toast (`/op · /deop`, `0x141f44f35`), it is appended to the chat command list only when
`[client+0x5ec8] != 0` (`0x14118d05d`), and the giant command dispatcher
`0x1400685e0-0x140073d0d` matches it twice (`0x140068cb4`, `0x140069063`). The accepted syntax
is `/deop <player>`: exactly one whitespace-separated argument is required
(`0x140069227 cmp rax, 1`); anything else prints `Use /deop <player>.` from the template at
`0x141f437bf`. Routing is local interception, not forwarding: with a live connection the
client builds a record `{tag 0x49, name String, bool=false}` and queues it on the connection
object via `0x1411a1a70`; `/op` uses the same record with `bool=true`, and the adjacent
`/tp <player>` and `/gamemode` paths use tags `0x4a` and `0x4b`, matching the protocol
vocabulary order `set_operator / op_teleport / set_game_mode`. The dispatch gate is
`[client+0x5ec8] != 0`; the only realm-related client check is the `.creative-test:`
private-test-realm refusal. No read of the `PBOPER` flag `0x5ecb` occurs anywhere in the
`/deop` path, and no realm-ownership check exists client-side - authorization of the
request is server-side and not observable in this binary. The exact meaning of `0x5ec8`
(operator flag vs game-mode byte) is disputed between earlier reports and remains UNKNOWN.

## 1. Existence

### 1.1 String occurrences in the image

A full-image ASCII scan finds `/deop` exactly twice: in the operator help toast and in
array B.

- Operator help toast: `Pebble.exe(1207):0x141f44f35` (file `0x1f42b35`), 87 bytes; the
  `/deop` literal is the final 5 bytes at file `0x1f42b87` (VA `0x141f44f87`).

  > `Operator: /tp <player|home> · /gamemode <0|1|2> (2: spectator, unseen) · /op · /deop`

  (separator bytes are `c2 b7`, i.e. UTF-8 `·`). Already recorded in
  `.opencode-findings/command-inventory-1207.md:214`.

- Multiplayer command-name pool, array B: `Pebble.exe(1207):0x142218418` (file `0x2216018`),
  a packed run with no NUL separators:

  > `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`

  `/deop` is at `Pebble.exe(1207):0x14221842d` (file `0x221602d`), length 5, immediately
  after `/op` (`0x14221842a`, length 3).

  > `/gamemode/op/deop/kick/ban/unban/time/weather`

There is no `/deop` in the 78-entry built-in help table (the table has 78 entries; no
`/deop` row), and no usage/feedback literal containing the word `deop` other than the two
occurrences above - the only `/deop` text in the image is the help line and the name pool.

### 1.2 Chat command-list builder

`0x14118cfc0` builds the session command list from array A's 13 descriptors and
conditionally appends array-B names. `/deop` is appended only when `[rdi+0x5848] != 0`:

> `0x14118d05d  cmp byte ptr [rdi + 0x5848], 0`
> `0x14118d064  je 0x14118d1bc`

and then, in the block that appends `/tp`, `/gamemode`, `/op`, `/deop`:

> `0x14118d0c1  lea rcx, [rip + 0x108b365]`
> `0x14118d0cd  mov qword ptr [rbx + rax + 0x38], 5`

(`0x14118d0c1` resolves to `0x14221842d`, the `/deop` literal; length 5 at the next store.)
`command-1207-op.md:202-203` derives `rdi = client+0x680`, hence `[rdi+0x5848] =
[client+0x5ec8]` (likewise `0x584a = 0x5eca`, `0x3540 = 0x3bc0`, `0x31f8 = 0x3878`); the
call-site mapping was not independently re-derived in this pass. `/kick`, `/ban`, `/unban`
require `0x5848 == 1` and `0x584a == 1`.

### 1.3 Dispatcher matches

A raw scan of all of `.text` for the bytes `2f 64 65 6f` (`/deo`) finds exactly two sites,
both in the dispatcher `0x1400685e0-0x140073d0d` (bounds from `.pdata`):

- `Pebble.exe(1207):0x140068cb4` (first-stage match):

  > `0x140068cb4  mov ecx, 0x6f65642f`
  > `0x140068cb9  xor ecx, dword ptr [rdi]`
  > `0x140068cbb  movzx edx, byte ptr [rdi + 4]`
  > `0x140068cbf  xor edx, 0x70`
  > `0x140068cc4  jne 0x140068d83`

  `0x6f65642f` = `/deo`; `0x70` = `p`. On match:
  > `0x140068cca  xor r9d, r9d`

  (`r9` is the later op-flag; `/op` keeps `r9b = 1` from `0x140068c1f`.)

- `Pebble.exe(1207):0x140069063` (second-stage match after the realm check):

  > `0x140069063  mov ecx, 0x6f65642f`
  > `0x140069068  xor ecx, dword ptr [rdi]`
  > `0x140069075  jmp 0x140069227`

No `/deo` (and no `deop`) immediate exists anywhere else in `.text`, so the client-side
"special command" classifier `0x1411e3780` does not special-case `/deop`.

## 2. Syntax

Accepted form: `/deop <player>` - exactly one whitespace-separated argument.

- The dispatcher collects the remaining tokens with `0x1403cade0` and compares the vector
  length to 1:

  > `0x140069227  cmp rax, 1`
  > `0x14006922b  jne 0x140069abc`

  (`rax` holds `[rsp+0x2a0]`, the vector length set at `0x140068b7d`.) The same length test
  in the `/gamemode` path (`0x1400692b9 test rax, rax` / `je` to the no-argument toggle)
  shows this value is the argument count, not a pointer: bare `/deop` has zero arguments.

- Wrong count prints a usage line built from the template at
  `Pebble.exe(1207):0x141f437bf` (file `0x1f413bf`), whose raw bytes are

  > `04 55 73 65 20 c0 0a 20 3c 70 6c 61 79 65 72 3e 2e`

  i.e. `\x04Use \xc0\x0a <player>.` - the command token from `[rsp+0x358]` ([rdi]/[rbx],
  the lowercased command word) is substituted, giving `Use /deop <player>.`:

  > `0x140069ad5  lea rdx, [rip + 0x1ed9ce3]`
  > `0x140069ae9  call 0x141e5d5e0`
  > `0x140069b04  call 0x14021c670`

- The argument is copied verbatim: pointer/length are taken from the first argument
  token and memcpy'd into a new allocation:

  > `0x140069234  mov rax, qword ptr [rsp + 0x188]`
  > `0x14006923c  mov rbp, qword ptr [rax]`
  > `0x14006923f  mov r12, qword ptr [rax + 8]`
  > `0x140069291  call 0x141e7ed60`

  No roster/name lookup, length limit or character validation occurs: `0x140909a70` is
  the raw-vector allocation helper (`mul qword ptr [rsp + 0x70]`, `mov qword ptr
  [rsi + 8], rbx`, `mov qword ptr [rsi + 0x10], rax`), not a player lookup.

- Command names are matched after an ASCII-lowercase pass (`0x140068a40` onward:
  `movzx edx, byte ptr [rax + rcx]` / `lea r8d, [rdx - 0x41]` / `cmp r8b, 0x1a` /
  `shl r8b, 5` / `or r8b, dl`), so `/DEOP` reaches the same compares. The argument is not
  lowercased, so player-name case sensitivity is UNKNOWN (server-side).

## 3. Local-vs-multiplayer routing

The chat-send function calls this dispatcher for any text starting with `/`
(`0x140038e29 cmp byte ptr [rbx], 0x2f` -> `0x14003b7ae call 0x1400685e0`; per
`command-1207-gamemode.md:136-141`). Three routes exist for `/deop`, decided by
`[client+0x39c8]` (session/realm id) and `[client+0x5ec8]`:

### 3.1 No connection: local command chain, `/deop` not handled

> `0x14006880a  cmp dword ptr [rsi + 0x39c8], -1`
> `0x140068811  je 0x140069e7e`

The local path dispatches by command length through the table at `0x141f1ba3c`
(`0x14006a008 lea rcx, [rip + 0x1eb1a2d]` / `0x14006a016 jmp rax`); length 5 is index 4,
whose target is `0x14006a694`. That chain contains no `/deop` compare (section 1.3 scan),
so it falls to the default:

> `0x14006b039  mov qword ptr [rsp + 0x1c0], r12`
> `0x14006b050  lea rdx, [rip + 0x1ecc4e6]`
> `0x14006b08a  call 0x14021c670`

The template at `0x141f3753d` is `\x15\xc2\xa7cUnknown command: /\xc0\x0c. Try /help.`,
i.e. the user sees `Unknown command: /deop. Try /help.`. No local `/deop` effect exists.

### 3.2 Connected but `[client+0x5ec8] == 0`: "unavailable in this session"

> `0x140068b9a  movzx ecx, byte ptr [rdx + 0x5ec8]`
> `0x140068bed  test cl, cl`
> `0x140068bef  je 0x140068d83`

The generic path re-parses and, for length 5, uses index 3 of jump table
`0x141f1ba10` (`0x14006944d lea rcx, [rip + 0x1eb25bc]` / `0x14006945b jmp rax`), which is
`0x1400694bd` (`/help`, `/home`, `/list`, `/mute`, `/unmute` matches). `/deop` matches
none of them, so it reaches:

> `0x140069a01  lea rdx, [rip + 0x1ed9d5a]`
> `0x140069a08  mov r8d, 0x2c`
> `0x140069a11  call 0x14021c670`

The 44-byte string at `0x141f43762` is `That command is unavailable in this session.`
It is not forwarded as chat text on this path.

### 3.3 Connected and `[client+0x5ec8] != 0`: intercepted and queued

The operator block (`0x140068bf5` direct length chain, or the `0x141f1b9e0` jump table when
`0x5ec8 == 1 && 0x5eca != 0`) matches `/deop` (section 1.3), passes the realm check
(section 4.2), and reaches the send path:

> `0x140069cd0  xor eax, eax`
> `0x140069cd2  mov qword ptr [rsp + 0x88], rsi`
> `0x140069cda  mov qword ptr [rsp + 0x90], r13`
> `0x140069ce2  mov qword ptr [rsp + 0x98], r12`
> `0x140069cea  mov byte ptr [rsp + 0xa0], al`
> `0x140069cf1  mov qword ptr [rsp + 0x80], 0x49`
> `0x140069d08  call 0x1411a1a70`

So the record is `{tag = 0x49, ... , name ptr at +0x10, name len at +0x18, bool at +0x20}`
and `bool = 0` for `/deop`. For `/op`, the same code re-checks the literal and sets
`bool = 1`:

> `0x14006929f  movzx eax, word ptr [rdi]`
> `0x1400692b1  sete al`

The send helper is called with `rcx = r14 = [rsp+0x1a0] = client+0x680` (the connection
sub-object):

> `0x140068803  lea r15, [rsi + 0x680]`
> `0x140068a89  mov qword ptr [rsp + 0x1a0], r15`
> `0x140068d2f  mov r14, qword ptr [rsp + 0x1a0]`
> `0x140069d05  mov rcx, r14`

Tag identification: `docs/PROTOCOL.md:461-462` lists the client messages in the order
`set_operator op op_teleport set_game_mode mode ...`. The three adjacent paths send
`0x49` (`/op`/`/deop`), `0x4a` (`/tp <player>`, `0x140069b93 mov qword ptr [rsp + 0x80],
0x4a`) and `0x4b` (`/gamemode`, `0x140069c36`). That is strong circumstantial evidence
that `0x49 = set_operator`, but the discriminant table itself was not decoded (UNKNOWN).

## 4. Gates and branch addresses

### 4.1 `[client+0x5ec8] != 0` (the dispatch gate)

> `0x140068b9a  movzx ecx, byte ptr [rdx + 0x5ec8]`
> `0x140068ba1  cmp cl, 1`
> `0x140068ba4  jne 0x140068bed`
> `0x140068ba6  cmp byte ptr [rdx + 0x5eca], 0`
> `0x140068bad  je 0x140068bed`
> `0x140068bed  test cl, cl`
> `0x140068bef  je 0x140068d83`

- `0x5ec8 == 0` -> operator block skipped (section 3.2).
- `0x5ec8 == 1 && 0x5eca != 0` -> first-stage jump table `0x141f1b9e0` (index length-3;
  length 5 -> `0x140068c99`, which checks `/kick` first and then `/deop` at `0x140068cb4`).
- `0x5ec8 != 0` otherwise -> direct length chain `0x140068bf5`, where length 5 goes
  straight to the `/deop` compare at `0x140068cb4` (`/kick` is not checked on this route).

The same `0x5ec8` byte gates the operator help toast:

> `0x1402f2f05  cmp byte ptr [rcx + 0x5ec8], 0`
> `0x1402f2f0c  je 0x1402f3000`

with the `/deop` line loaded at `0x1402f2f15` (`lea rdx, [rip + 0x1c52019]` ->
`0x141f44f35`, `mov r8d, 0x57` = 87 bytes).

### 4.2 Private test realm (`realm id == 2` and key prefix `.creative-test:`)

`[rsp+0x350]` is `client+0x39c8`, not an "operator level" object (this corrects
`command-1207-gamemode.md:240`, which called it an operator level):

> `0x140068817  lea r12, [rsi + 0x39c8]`
> `0x140068a81  mov qword ptr [rsp + 0x350], r12`
> `0x140068ad9  mov r12, qword ptr [rsp + 0x1c8]`

(`0x140068a81` executes before `0x140068ad9` reloads `r12`; `r12` is not modified in
between, and `0x140025e50` preserves it as callee-saved.) The check is:

> `0x140068ccd  mov rcx, qword ptr [rsp + 0x350]`
> `0x140068cd5  mov rcx, qword ptr [rcx]`
> `0x140068cd8  cmp rcx, -1`
> `0x140068cde  cmp ecx, 2`
> `0x140068ce8  cmp qword ptr [rcx + 0x39e0], 0xf`
> `0x140068cfe  mov rdx, qword ptr [rip + 0x21b0103]`
> `0x140068d16  je 0x14006934a`

`0x142218e08` is `.creative-test:` (file `0x2216a08`); `[client+0x39d8]`/`[client+0x39e0]`
are the realm-key pointer/length. If the session id is `2` and the key starts with that
15-byte prefix, control goes to `0x14006934a`. There, for length 5, the code reaches:

> `0x140069d42  lea rdx, [rip + 0x1edb433]`
> `0x140069d49  mov r8d, 0x2e`
> `0x140069d57  call 0x14021c670`

The 46-byte string at `0x141f4517c` is `Leave the private test realm with /test first.`
So `/deop` is refused in the private creative test realm. The same `.creative-test:`
prefix is re-checked inside the send helper (section 4.4), so this is a two-layer check.

No realm-ownership check exists on this path: the owner/test byte `0x3790`, the test flags
`0x3791`/`0x3793` and the realm-ownership fields are not read by the `/deop` branch
(they are read only by the sibling `/tp`/`/gm` precondition path at `0x1400690b9`, which
`/deop` bypasses with `0x140069075 jmp 0x140069227`).

### 4.3 Operator/admin privilege

The only privilege-like gate on the `/deop` path is `0x5ec8 != 0` (section 4.1). The
separate `PBOPER` flag `0x5ecb` is never read there: a full `.text` scan for the 32-bit
displacement `0x5ecb` finds exactly two instructions,

> `0x1402acbf4  mov byte ptr [rax + 0x5ecb], 1`
> `0x1402f311e  cmp byte ptr [rdi + 0x5ecb], 0`

the `PBOPER` handler write and the live-creative gate read - neither is in the
`/deop` dispatch or send code. The `PBOPER` marker match is

> `0x1402a9905  movabs rcx, 0x50424f5045520006`
> `0x1402a9912  je 0x1402acbef`

(`PBOPER` + u16 6). So operator status is not checked locally for `/deop`; the server is
the authority.

### 4.4 Gates inside the send helper `0x1411a1a70`

With `rcx = client+0x680` and `rdx` = the tag-0x49 record:

> `0x1411a1a79  cmp dword ptr [rcx + 0x33c0], -1`
> `0x1411a1a82  cmp byte ptr [rcx + 0x5b96], 0`
> `0x1411a1a9f  cmp qword ptr [rcx + 0x3108], 0`
> `0x1411a1ab9  cmp rax, 0x30`
> `0x1411a1abf  cmp rax, 0x45`
> `0x1411a1ac5  cmp dword ptr [rcx + 0x3348], 2`
> `0x1411a1ace  cmp qword ptr [rcx + 0x3360], 0xf`
> `0x1411a1ad8  cmp byte ptr [rcx + 0x5849], 0`
> `0x1411a1b54  ja 0x1411a1a8b`
> `0x1411a1b8e  cmp dword ptr [rcx + 0x32f0], -1`

- `[client+0x33c0] != -1` or `[client+0x5b96] != 0` -> rejection helper
  `0x141118060` (`0x1411a1a8e call`).
- If `[client+0x3108] != 0`, only record tags 0x30 and 0x45 are allowed; tag 0x49 is
  rejected (`0x1411a1ab9`-`0x1411a1ac3`). What sets `0x3108` is UNKNOWN.
- In the `.creative-test:` realm (`0x3348 == 2`, key length >= 15, prefix match at
  `0x1411a1b0e`-`0x1411a1b39`), a tag bitmask (`0x1411a1b5a movabs r10,
  0x63c1c257000fdf` / `bt r10, r9`) admits only tags 0xf..0x45; tag 0x49 (73) is
  `ja 0x1411a1a8b` - rejected.
- `[client+0x5849]` (= `client+0x5ec9`) selects a tag-specific table at `0x14220bd60`;
  for tag 0x49 the entry resolves to `0x1411a1b8e` (queue), i.e. it does not block.
- If the outgoing slot `[client+0x32f0]` is free, the 0x100-byte record is copied there
  and `0x1408fdc00` is called; if it is occupied, the record is moved to the stack and
  `0x141118060` is called (`0x1411a1bca`-`0x1411a1be0`).

### 4.5 Conflict over `0x5ec8`

The meaning of `0x5ec8` is not proven:

- `.opencode-findings/command-1207-op.md` calls it the operator flag, written from the
  server `operator` message at `0x1402aa59a`.
- `.opencode-findings/live-creative-1207.md:134` calls it the game-mode byte
  (`1 = creative`), because the live-creative give requires `0x1402f3066 cmp byte ptr
  [rdi + 0x5ec8], 1` and `/day`,`/night` require exactly 1 while `/time`,`/weather`
  require non-zero.

Observed writer (single writer in `.text`):

> `0x1402aa58d  movzx eax, byte ptr [rsp + 0x48f1]`
> `0x1402aa595  mov rcx, qword ptr [rsp + 0x70]`
> `0x1402aa59a  mov byte ptr [rcx + 0x5ec8], al`

This is arm `0x58` of a 4-entry sub-dispatch at `0x1402aa57d` (jump table based at
`0x141f2d630`, entries for byte values 0x58..0x5b). The adjacent arm `0x59`
(`0x1402aa790`) formats the operator-change notices - it selects
`0x141f451c7` (24 bytes) and `0x141f451df` (18 bytes):

> `is no longer an operator`
> `is now an operator`

Arm `0x5b` (`0x1402aa728`) compares the same payload byte with 2 and writes `0x5ec9`:

> `0x1402aa728  movzx ebx, byte ptr [rsp + 0x48f1]`
> `0x1402aa730  cmp bl, 2`
> `0x1402aa738  sete byte ptr [rcx + 0x5ec9]`

Teardown clears the whole dword:

> `0x14032772d  mov dword ptr [rsi + 0x5ec8], 0`

The adjacent-arm evidence supports "operator-ish status", but the exact message that
carries arm 0x58 and the semantics of 0x5ec8/0x5ec9/0x5eca/0x5ecb are UNKNOWN.

## 5. Observable effects

- **One queued client record.** Tag `0x49`, an owned copy of the player-name argument,
  and a boolean `false` for `/deop` (true for `/op`) are queued on `client+0x32f0`
  through `0x1411a1a70` (section 4.4). There is no local mutation of any operator flag in
  the `/deop` path and no local success toast: after the call the code jumps
  `0x140069d0d jmp 0x14007049d`.
- **Server-driven feedback.** `docs/PROTOCOL.md:491` lists the server messages
  `operator` and `operator_changed`. The client prints `<name> is no longer an operator`
  / `<name> is now an operator` from the arm at `0x1402aa790` (strings
  `0x141f451c7`, `0x141f451df`), and the `PBOPER` marker handler sets `[client+0x5ecb]=1`
  at `0x1402acbf4`. Whether a demotion clears any of these bytes is UNKNOWN: the only
  `0x5ecb` write found is `=1`, and `0x5ec8..0x5ecb` are cleared together only on
  teardown (`0x14032772d`).
- **Autocomplete/help presence.** `/deop` is listed in the chat command list only when
  `[client+0x5ec8] != 0` (section 1.2), and in the Operator toast block under the same
  gate (section 4.1). It is absent from the 78-entry `/help` table.
- **Refusals.** `That command is unavailable in this session.` (connected, `0x5ec8 == 0`),
  `Leave the private test realm with /test first.` (private test realm),
  `Unknown command: /deop. Try /help.` (no connection), `Use /deop <player>.`
  (wrong argument count).

## 6. Corrections to / relationships with existing reports

- `command-1207-op.md` already covers `/op` and `/deop` jointly. This report adds the
  exact argument-count semantics (`/deop <player>`, exactly one token, bare form is
  usage), the three routing outcomes, and the send-helper gate detail. Its "operator
  flag" label for `0x5ec8` is an interpretation, not proven (section 4.5); its
  "arg syntax UNKNOWN" item is resolved here by the `/gamemode` no-argument cross-check.
- `command-1207-gamemode.md:240` says the check at `0x140068ce8` tests "operator level
  `2`". The value compared is `[client+0x39c8]`, the session/realm id (section 4.2), not an
  operator level.
- `live-creative-1207.md` calls `0x5ec8` the game-mode byte. The evidence for a
  game-mode reading is real (`0x1402f3066` creative gate; `0x5ec9 = (byte == 2)` in arm
  0x5b) but so is the operator-arm evidence (section 4.5). Both readings remain
  unproven.
- `_re/server.py` models `/op` as plain chat text (`elif cmd == "op": send(c,
  {"type": "operator", "op": is_admin(state)})`, `_re/server.py:1213-1214`) and does not
  implement the tag-0x49 record at all; it has no `/deop` handler.

## 7. Unknowns

1. **Tag name for 0x49.** Strongly suggested to be `set_operator` by the payload shape
   and the 0x49/0x4a/0x4b = set_operator/op_teleport/set_game_mode ordering in
   `PROTOCOL.md:461-462`, but not proven. Resolve by decoding the ClientMessage serde
   discriminant table at `0x14212c098` or by a controlled trace.
2. **Exact payload schema.** The record carries a name-like String and a bool; the
   protocol summary shows only `set_operator op`. Whether the name is a protocol field
   (`player`) or part of another wrapper is UNKNOWN.
3. **Meaning of `0x5ec8`** (operator flag vs game-mode/creative byte) and of
   `0x5ec9`, `0x5eca`, `0x5ecb`. Resolve by identifying the record/message that drives
   the `0x1402aa57d` sub-dispatch arms and by watching the bytes in a controlled session.
4. **Which message writes `0x5ec8`.** Arm 0x58 at `0x1402aa58d`; the enclosing message
   was not identified.
5. **Server-side authorization.** Whether the official server requires operator status,
   realm ownership, or a target check for `/deop` cannot be observed in this client
   binary. It would need a server capture or the server implementation.
6. **Forwarded form.** Whether the official server would accept raw `/deop` chat text if
   a client did not intercept it. This client does not forward it (sections 3.1-3.2), so
   only an external probe could tell.
7. **Name validation.** No local check that the target exists, is online, or matches a
   roster entry; case sensitivity and server response are UNKNOWN.
8. **Gate fields in the send helper.** The meanings of `[client+0x3108]`,
   `[client+0x33c0]`, `[client+0x5b96]` and the tag bitmask for `.creative-test:` are
   UNKNOWN; only their branch outcomes for tag 0x49 are established here.
9. **Singleplayer.** Whether a local world has `[client+0x39c8] == -1` (and therefore the
   `Unknown command` route) is not established; the no-connection path itself is proven.

## 8. Reused sources

- `.opencode-findings/command-inventory-1207.md` (array B, operator help line)
- `.opencode-findings/command-1207-op.md` (`/op` + `/deop`, builder mapping 0x5848)
- `.opencode-findings/command-1207-gamemode.md` (shared dispatcher, tag sequence)
- `.opencode-findings/live-creative-1207.md` (`0x5ec8` game-mode reading)
- `.opencode-findings/creative-middle-click-server-options.md` (0x5ecb/0x5eca writers)
- `docs/PROTOCOL.md`, `docs/CHAT_RESEARCH.md`, `_re/server.py`

# `/gamemode` in Pebble 2026121207 - local help form and multiplayer/operator form

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The `Pebble.exe` in the repo root is the older 2026121206 build.
Method: read-only static analysis - pefile + capstone over the installed binary, plus the
existing inventory (`command-inventory-1207.md`) and protocol docs. No Binary Ninja analysis
was started, no client/server was attached or restarted, nothing was written to the binary,
saves or tracked files.

Addresses are given as **file offset / VA** for the 1207 image (image base `0x140000000`).
Quoted bytes are verbatim from the file.

## Executive summary

- `/gamemode` exists in 2026121207 in **three** places: help-table entry 18 (the local help
  list), the static command-name pool ("multiplayer arrays", array B), and the chat-command
  dispatcher `0x1400685e0-0x140073d0d`, which contains the only three `/gamemode` name
  comparisons in the whole `.text`.
- The argument parser (`0x1411e86a0`) accepts `0`, `1`, `2`, `survival`, `creative`,
  `spectator` (plus one-letter shortcuts: `s`=survival, `sp`=spectator, `c`=creative) and
  returns mode `0`=survival, `1`=creative, `2`=spectator, `0xff`=invalid.
- Two routes were traced, both ending in a message to the server:
  1. **Client-intercepted (operator) route**: gated on `[client+0x5ec8] != 0`; parses the
     argument and sends a typed message with variant tag `0x4b` (75) and one mode byte via
     `send` at `0x1411a1a70`. With no argument it sends `![client+0xee11]` (toggle).
  2. **Forwarded route**: `/gamemode` is *not* in the client's special-command classifier
     (`0x1411e3780`), so the raw chat text falls through to server forwarding; the project
     docs and local emulator document/implement this form.
- The operator help line (`Operator: ... /gamemode <0|1|2> (2: spectator, unseen) ...`) is
  itself gated on `[client+0x5ec8] != 0` (`0x1402f2f05`), as is the "unseen" spectator
  chat gate: sending a non-slash chat message while `qword [client+0x3788] == 0` shows
  `You are spectating, unseen: /gamemode 0 to chat.` instead of sending (`0x140038e87`).
- The exact meanings of `[+0x5ec8]`, `[+0x5eca]`, `[+0x3788]` and `[+0xee11]` are **not**
  proven; they are named as unknowns at the end.

## 1. Existence and exact strings in 2026121207

### 1.1 Help-table entry 18 (local form)

The built-in help table is a static array of 78 `(syntax, description)` `&str` pairs at file
`0x1f370b0` / VA `0x141f394b0` (per `command-inventory-1207.md:17-21`). Entry 18 is rows 36
and 37, i.e. descriptor at file `0x1f372f0`:

- syntax: `Pebble.exe(1207):0x1f36102` (VA `0x141f38502`), 45 bytes:
  `/gamemode <0|1|2|survival|creative|spectator>`
- description: `Pebble.exe(1207):0x1f3612f` (VA `0x141f3852f`), 16 bytes:
  `switch game mode`

The same syntax bytes also occur in the second help-table copy at file `0x2155633`
(VA `0x142157a33`), matching the duplicated help data described in
`command-inventory-1207.md:17-21` (`An identical copy of strings+table exists at file 0x2155203 and 0x21565f0`).

### 1.2 Static command-name pool ("multiplayer arrays", array B)

The command-name pool starts at file `0x2216018` / VA `0x142218418`:

> `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`

`/gamemode` itself is at `Pebble.exe(1207):0x2216021` (VA `0x142218421`), length 9. Array A
starts at `0x2215ef0` / VA `0x1422182f0` with `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mut...`.
Both are plain packed string pools (no NUL separators); descriptors are built by code.

### 1.3 Dispatcher name comparisons

Scanning all of `.text` for the little-endian qword immediate `/gamemode`
(`2f 67 61 6d 65 6d 6f 64`) finds exactly three sites, all in the dispatcher
`0x1400685e0-0x140073d0d` (bounds from `.pdata`):

| VA | bytes | context |
|---|---|---|
| `0x140068c61` | `48 b9 2f 67 61 6d 65 6d 6f 64` | first operator-block match (`movabs rcx, 0x646f6d656d61672f`) |
| `0x140068d49` | `48 b9 2f 67 61 6d 65 6d 6f 64` | second match before execution |
| `0x140069360` | `48 b8 2f 67 61 6d 65 6d 6f 64` | private-test-realm branch |

The `/gm` alias is compared separately, e.g. at `0x1400690a0`
(`0f b7 0f 81 f1 2f 67 00 00 ... 83 f2 6d` = compare `"/gm"`) and at `0x140069d12`.

## 2. Syntax forms

### 2.1 Local help form (help entry 18)

`/gamemode <0|1|2|survival|creative|spectator>` - "switch game mode".

### 2.2 Operator form (operator help toast)

String at `Pebble.exe(1207):0x1f42b35` (VA `0x141f44f35`), shown with length 87 (`0x57`)
by the toast call at `0x1402f2f22`:

> `Operator: /tp <player|home> · /gamemode <0|1|2> (2: spectator, unseen) · /op · /deop`

The same `.rdata` run continues with the other operator lines
(`/tp <player> opens their Home when they're offline.`, `Operator: /kick ...`,
`Operator: /time set ...`) - they are adjacent literals, split by explicit lengths.

Note: the operator line documents `0|1|2`, but the code path it describes uses the same
parser as the local form, which also accepts the words (section 3). So `0|1|2` is UI
shorthand, not a separate parser.

### 2.3 Usage feedback (invalid/missing argument)

String at `Pebble.exe(1207):0x1f42d43` (VA `0x141f45143`), 57 bytes (`0x39`), referenced by
`0x1400692de` (`lea rdx, [rip + 0x1edbe5e]` then `mov r8d, 0x39`):

> `Use /gamemode <survival|creative|spectator> (or 0, 1, 2).`

### 2.4 Spectator notice

String at `Pebble.exe(1207):0x1f41128` (VA `0x141f43528`), 48 bytes (`0x30`), referenced by
`0x14003e374` (`lea rdx, [rip + 0x1f051ad]`, `mov r8d, 0x30`):

> `You are spectating, unseen: /gamemode 0 to chat.`

## 3. Mode argument parser `0x1411e86a0-0x1411e88dd`

This function takes `(rcx = arg bytes, rdx = arg len)` and returns the mode in `sil`:

- empty arg -> `0xff` (`0x1411e86fc mov sil, 0xff`).
- length-dispatch jump table at `0x14220d640`; the argument is ASCII-lowercased first
  (vectorized `paddb/pminub` loop, e.g. `0x1411e87d0`).
- `len 1`: `'0'` -> 0, `'1'` -> 1, `'2'` -> 2, `'c'` -> 1, `'s'` -> 0 (survival).
- `len 2`: `"sp"` -> 2 (`0x1411e887c cmp word ptr [rax], 0x7073`).
- `len 8`: `"survival"` -> 0, `"creative"` -> 1
  (`0x1411e885c movabs rcx, 0x6c61766976727573`, `0x1411e886b movabs rcx, 0x6576697461657263`).
- `len 9`: `"spectator"` -> 2
  (`0x1411e8885 movabs rcx, 0x6f74617463657073` ... `xor r8, 0x72`).
- anything else -> `0xff` (`0x1411e88a0 mov sil, 0xff`).

Encoding: `0`=survival, `1`=creative, `2`=spectator - matches the proxy's mapping
(`_re/proxy.py:75-76`: `{ "0": "survival", "1": "creative", "2": "spectator" }`).

## 4. Dispatch and routing

### 4.1 Entry from chat

The chat-send function `0x140035c30-0x14004674e` checks whether the typed text starts with
`/` at `0x140038e29` (`cmp byte ptr [rbx], 0x2f`), jumping to `0x14003b7a3`, which calls the
dispatcher:

> `0x14003b7a3 mov rcx, qword ptr [rsp + 0x68]`
> `0x14003b7ae e82dce0200 call 0x1400685e0`

Non-slash chat instead reaches the spectator gate at `0x140038e7f-0x140038e87`
(section 5.4).

### 4.2 Client-intercepted (operator) route

Inside the dispatcher, when `[client+0x5ec8] != 0` the name is matched (section 1.3) and
`/gamemode` jumps to `0x1400692b9`:

- `0x1400692b9 test rax, rax` - is there a first argument?
- no argument: `0x140069c26 movzx eax, byte ptr [rsi + 0xee11]` /
  `0x140069c2d xor al, 1` -> sends `![client+0xee11]`.
- argument: `0x1400692d1 call 0x1411e86a0` (parser); `0x1400692d6 cmp al, 0xff`;
  `0x1400692d8 jne 0x140069c2f`; invalid -> usage toast at `0x1400692de`.
- send: `0x140069c2f mov byte ptr [rsp + 0x88], al` /
  `0x140069c36 mov qword ptr [rsp + 0x80], 0x4b` /
  `0x140069c4d call 0x1411a1a70` with `rcx = r14` (connection object).
  Tag `0x4b` = 75; the payload is the single mode byte.

The same handler serves `/gm` (`0x1400690a0` -> `0x1400692b9`).

Strong but indirect identification of tag `0x4b`: the protocol vocabulary lists
`set_game_mode mode` among client messages and the matching server reply `game_mode`
(`PROTOCOL.md:461-462`, `PROTOCOL.md:491-492`), the payload here is exactly one mode byte,
and captures show mode changes travelling as `set_game_mode`/`game_mode`
(`.opencode-findings/live-creative-1207.md:157-159`). The discriminant-to-tag-name mapping
itself was **not** proven from the binary (see unknowns).

For comparison, the adjacent `/op`/`/deop` path sends tag `0x49` (73) with a richer
struct (`0x140069cd2`-`0x140069d08`), consistent with `set_operator`.

### 4.3 Forwarded route

`/gamemode` is not special-cased by the classifier `0x1411e3780` (exhaustive `/gamemode`
immediate scan found only the three dispatcher sites), so the raw chat text is forwarded to
the server in the generic path (dispatcher section starting `0x1400693dd`). This is the
form the project documents and emulates:

- `PROTOCOL.md:311-313`:
  > `Every player can change their own game mode through `set_game_mode` or the`
  > `forwarded `/gamemode` aliases; this does not grant operator status or let them`
  > `change another player's mode.`
- `_re/server.py:1194-1203` handles forwarded chat:
  > `elif cmd in ("gamemode", "gm", "creative", "survival", "spectator"):`
  > `    choice = cmd if cmd in MODES else (parts[1].lower() if len(parts) > 1 else "")`
  > `    mode = {"0": "survival", ...}.get(choice)` ... `send(c, {"type": "game_mode", "mode": mode})`
  and replies with `game_mode` or `Use /gamemode survival, creative, or spectator.`
- `_re/proxy.py:75-76` intercepts the same text form:
  > `if len(parts) == 2 and parts[0] in ("/gamemode", "/gm"):`
  > `    mode = {"0": "survival", "1": "creative", "2": "spectator"}.get(parts[1], parts[1])`

### 4.4 Command list builder

The session command list is built at `0x14118cfc0` from array A (13 entries) plus
conditional array-B entries: `[client+0x3540]` adds `/visit` (`0x14118d036` references
`0x142218418`, length 6); `[client+0x5848] != 0` adds `/tp`, `/gamemode`, `/op`, `/deop`
(`0x14118d083`-`0x14118d0c8`, e.g. `lea rcx, [rip + 0x108b383]` -> `0x142218421`, length 9);
`[client+0x5848] == 1 && [client+0x584a] == 1` adds `/kick`, `/ban`, `/unban`;
`[client+0x31f8] == 1` adds `/time`, `/weather`. So in that list `/gamemode` is grouped with
`/tp`, `/op`, `/deop` under one unverified permission byte.

## 5. Gates and branch addresses

### 5.1 Operator-block precondition `[+0x5ec8]` / `[+0x5eca]`

At `0x140068b9a`:

> `0x140068b9a 0fb68ac85e0000 movzx ecx, byte ptr [rdx + 0x5ec8]`
> `0x140068ba1 80f901         cmp cl, 1`
> `0x140068ba4 7547           jne 0x140068bed`
> `0x140068ba6 80baca5e000000 cmp byte ptr [rdx + 0x5eca], 0`
> `0x140068bad 743e           je 0x140068bed`

With `[+0x5ec8]==1` and `[+0x5eca]!=0`, the operator command switch runs (lengths 3..9 via
jump table `0x141f1b9e0`, `0x140068baf-0x140068bcb`). Otherwise, if `[+0x5ec8] != 0`,
the same comparisons still run with `r9b = 1` (`0x140068c1f`), vs `r9b = 0` at
`0x140068cca`; if `[+0x5ec8] == 0` control goes to `0x140068d83` (generic parse path).

### 5.2 Operator level and private-test-realm bypass

At `0x140068ccd`:

> `0x140068ccd 488b8c2450030000 mov rcx, qword ptr [rsp + 0x350]`
> `0x140068cd5 488b09           mov rcx, qword ptr [rcx]`
> `0x140068cd8 4883f9ff         cmp rcx, -1`
> `0x140068cdc 743e             je 0x140068d1c`
> `0x140068cde 83f902           cmp ecx, 2`
> `0x140068ce1 7539             jne 0x140068d1c`
> `0x140068ce8 4883b9e03900000f cmp qword ptr [rcx + 0x39e0], 0xf`
> `0x140068cf0 722a             jb 0x140068d1c`
> `0x140068cf7 488b89d8390000   mov rcx, qword ptr [rcx + 0x39d8]`
> `0x140068cfe 488b1503011b02   mov rdx, qword ptr [rip + 0x21b0103]` -> `0x142218e08` `.creative-test:`
> `0x140068d05 483311           xor rdx, qword ptr [rcx]`
> `0x140068d08 4c8b0500011b02   mov r8, qword ptr [rip + 0x21b0100]` -> `0x142218e0f` `ve-test:`
> `0x140068d0f 4c334107         xor r8, qword ptr [rcx + 7]`
> `0x140068d13 4909d0           or r8, rdx`
> `0x140068d16 0f842e060000     je 0x14006934a`

Only when the operator level is `2` **and** the realm key starts with `.creative-test:` does
control enter the special branch at `0x14006934a`. There, `/gamemode` (len 9, compared at
`0x14006935e`) and `/gm`/`/tp` (len 3, `0x140069d12`) are routed to the generic path
`0x140068d83`, while other operator commands fall to the toast at `0x140069d42`
(`Leave the private test realm with /test first.`, `0x141f4517c`, length `0x2e`).

### 5.3 Operator help display `[+0x5ec8]`

`0x1402f2f05` in function `0x1402f2f00-0x1402f3006`:

> `0x1402f2f05 80b9c85e000000 cmp byte ptr [rcx + 0x5ec8], 0`
> `0x1402f2f0c 0f84ee000000   je 0x1402f3000`
> `0x1402f2f15 488d151920c501 lea rdx, [rip + 0x1c52019]` -> `Operator: /tp <player|home> ...`

Then `[+0x5eca]` gates the `/kick`/`/ban`/`/unban` line (`0x1402f2f80`) and
`[+0x3878]` gates the `/time`/`/weather` line (`0x1402f2fc0`).

### 5.4 Spectator chat gate `[+0x3788]`

In the chat-send function, after parsing the message and before sending it:

> `0x140038e7a 488b442468     mov rax, qword ptr [rsp + 0x68]`
> `0x140038e7f 4883b88837000000 cmp qword ptr [rax + 0x3788], 0`
> `0x140038e87 0f84d0540000   je 0x14003e35d`

At `0x14003e35d` the code checks the connection object (`lea rdi, [rax + 0x680]`,
`call 0x1411a5d10`, `je 0x14003fd6a`) and then shows the 48-byte notice via
`call 0x14021c670` at `0x14003e386`, followed by duplicate-toast suppression against the
recent-notification vector at `[client+0xdde0]`/`[client+0xddd8]` (entry stride `0xb8`,
timer `0x41a00000` = 20.0f). So a non-slash chat line is dropped and replaced by the notice
when `[+0x3788] == 0` and a connection exists.

`[+0x3788]` is also read by the `/test` owner handler at `0x14014c875`
(`cmp qword ptr [rsi + 0x3788], 0`) where it is saved/cleared/restored around a realm
switch (`0x14014d513 mov r15, [r14+0x3788]`, `0x14014d51a mov qword ptr [r14+0x3788], 0`,
`0x14014d5a8 mov qword ptr [r14+0x3788], r15`). Its exact meaning is not proven
(see unknowns).

## 6. Observable effects

- **Mode change request.** Operator path: typed message, variant tag `0x4b`, payload one
  byte `0|1|2` (`0x140069c36-0x140069c4d`). No-arg form sends the negation of
  `[client+0xee11]` (`0x140069c26-0x140069c2d`).
- **Server reply.** `game_mode` is a server message (`PROTOCOL.md:491-492`); the client
  deserializes `{"type":"set_game_mode","mode":...}`-shaped JSON in the schema function
  around `0x141128946` (`set_game_mode` matched at `0x141128975`, `mode` field at
  `0x141128999`, `mov qword ptr [rsp + 0x20], 0xd` = 13 = tag length).
- **Spectator chat block.** While unseen, non-slash chat is replaced by
  `You are spectating, unseen: /gamemode 0 to chat.` (section 5.4).
- **Help/autocomplete presence.** Entry 18 in the help list; `/gamemode` in the session
  command list only when `[client+0x5848] != 0` (section 4.4).
- **Forwarded form.** When the client does not intercept, the raw `/gamemode ...` text goes
  to the server; the local emulator applies it to the player record and answers
  `game_mode` (`_re/server.py:1194-1203`).
- No purely local mode-setting code was found: every traced `/gamemode` route ends in a
  message to the server, and the mode itself is applied by the server (`game_mode`).

## 7. Build comparison

The same strings exist in the older repo-root build (2026121206), at different offsets:
`/gamemode <0|1|2|survival|creative|spectator>` at file `0x1f22992`,
`You are spectating, unseen` at `0x1f2d8b0`, `Use /gamemode <survival` at `0x1f2f3dd`,
`Operator: /tp <player|home>` at `0x1f2f285`. So the command is not new in 1207; only the
1207 addresses in this report are authoritative for the installed build.

## 8. Unknowns

- **UNKNOWN: exact wire tag for variant `0x4b`.** It is very likely `set_game_mode`
  (single mode-byte payload, matching docs/captures) but the discriminant-to-tag mapping
  was not proven. Resolve by tracing the serializer for variant `0x4b` or by a live capture
  of `/gamemode 2`.
- **UNKNOWN: meaning of `[client+0x5ec8]`, `[client+0x5eca]`.** `0x5ec8` is written from a
  network record byte (`0x1402aa59a mov byte ptr [rcx + 0x5ec8], al`), cleared with
  `0x5ec9..0x5ecb` on teardown (`0x14032772d`), gates the operator help line and the
  operator command block; it behaves like an operator/permission flag but is not proven to
  be `operator`. Resolve by tracing which server message writes it.
- **UNKNOWN: meaning of `[client+0x3788]`.** Read by the chat gate and by the `/test`
  realm-switch handler; plausibly the current realm/session pointer, but not proven.
  Resolve with a runtime watchpoint in a spectator session.
- **UNKNOWN: meaning of `[client+0xee11]`** (source of the no-argument mode toggle).
- **UNKNOWN: whether the official server accepts forwarded `/gamemode` from non-operators**,
  and what permissions it applies; only the local emulator behaviour is documented
  (`PROTOCOL.md:311-315` says client-side restrictions still need verification).
- **UNKNOWN: how singleplayer is served.** No separate local-only `/gamemode` handler was
  found; whether the singleplayer client uses the same server connection (integrated
  server) could not be established statically.
- **UNKNOWN: full local effects of spectator mode** (visibility to other players,
  collision, camera). Only the chat block and its notice are proven.

## 9. Reused sources

- `.opencode-findings/command-inventory-1207.md` (entries 18, array B, section 5 gate lines)
- `.opencode-findings/live-creative-1207.md` (state fields `0x5ec8`, realm-key check)
- `.opencode-findings/owner-identity-gates.md` (`0x3790` owner byte, `/test`)
- `PROTOCOL.md`, `docs/CHAT_RESEARCH.md`, `_re/server.py`, `_re/proxy.py`

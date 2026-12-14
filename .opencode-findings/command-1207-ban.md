# `/ban <player>` — Pebble 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (the repo-root `Pebble.exe` is the older
2026121206 build; `_re/decompiled/sub_140067560__140067560.c` is a 1206 dump and was used only as a
structure map — every address below was re-verified by direct read-only disassembly of the 1207 image).

Method: read-only static analysis (pefile-style section mapping + capstone 5.0.7, `.pdata` for function
bounds, jump-table reads, string reads). No Binary Ninja analysis was started (no bn server was running),
no client/server was attached or restarted, no binary/save/asset/tracked file was modified. Addresses are
VAs in the 1207 image; file offsets are given where useful.

## Executive summary

`/ban` is a real, client-intercepted operator command in 1207. It is not a local command: after matching the
literal `/ban` in the chat command dispatcher it builds and sends a client→server `moderate` message
(`{"type":"moderate","player":<name>,"action":<u8>,"seconds":<u32>}`) over the connection object at
`client+0x680`, with `action = 1` for ban (`0` kick, `2` unban) and `seconds = 0`. It takes exactly one
argument (`<player>`), otherwise the client shows the usage toast `Use /ban <player>.`. Dispatch is gated by
two client state bytes only: `client+0x5ec8 == 1` **and** `client+0x5eca != 0`
(`0x140068b9a–0x140068bad`). `0x5eca` is set by the internal `PBMODE` + 4 marker (`0x1402acb9f`); the
operator flag `0x5ecb` (`PBOPER` + 6) is **not** checked by `/ban`. If the gate fails, no `/ban` handler
exists anywhere else in the binary, so nothing is banned locally; the text falls through the ordinary
command fallback (exact user-visible outcome of that fallback is UNKNOWN). Actual banning authority is the
server: the client only sends the request, the server catalog has a `moderated` reply, and the client holds
result text pieces `was kicked` / `is banned` / `is no longer banned`.

## 1. Existence and where it is declared

- `/ban` is one of the 23 multiplayer/chat command names. The static name pool of array B is at VA
  `0x142218418` (file `0x2216018`):

  > `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`

  `ban` sits at VA `0x142218437` (file `0x2216037`), `unban` at VA `0x14221843b`. Prior inventory:
  `.opencode-findings/command-inventory-1207.md:138`
  > ``  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather` ``
- It is **not** in the 78-entry local help table (entries 0–77 at `.opencode-findings/command-inventory-1207.md:45-124`);
  it appears only in the operator help lines. VA `0x141f44f35` (file `0x1f42b35`) onward reads:

  > `Operator: /tp <player|home> · /gamemode <0|1|2> (2: spectator, unseen) · /op · /deop`
  > `tp <player> opens their Home when they're offline.Operator: /kick <player> [seconds] · /ban <player> · /unban <player>Operator: /time set ...`

  The `/ban` piece is at VA `0x141f44fe4` (file `0x1f42be4`): `" /ban <player> · /unban <player>"`. Prior
  inventory: `.opencode-findings/command-inventory-1207.md:215`
  > `- `Operator: /kick <player> [seconds] · /ban <player> · /unban <player>``
- The dispatcher compares the literal `/ban` (immediate `0x6e61622f`) twice, redundantly:
  ```
  0x140068bcd  cmp dword ptr [rdi], 0x6e61622f
  0x140068bd3  jne 0x140068d83
  0x140068bd9  cmp dword ptr [rdi], 0x6e61622f
  0x140068bdf  jne 0x140069309
  0x140068be5  mov r14b, 1
  0x140068be8  jmp 0x14006930c
  ```
  These are the only two `/ban` byte sequences in the whole 1207 image.

## 2. Syntax and argument handling

- Help syntax: `/ban <player>` (one argument, no seconds).
- The handler function (`.pdata` bounds `0x1400685e0–0x140073d0d`) tokenizes the argument text and counts
  arguments in `rax`. For `/ban` (`cl = 0`) exactly one argument is accepted:
  ```
  0x140069319  cmp rax, 1
  0x14006931d  jne 0x140069c71
  ...
  0x140069c71  cmp rax, 2
  0x140069c75  setne al
  0x140069c78  mov edx, ecx
  0x140069c7a  xor dl, 1
  0x140069c7d  or dl, al
  0x140069c84  jne 0x14006c3dd
  ```
  `/ban` with zero or ≥2 arguments reaches `0x14006c3dd` (`cl == 0` → `0x14006c3fb`), which formats and
  shows a usage toast. The compressed format blob at VA `0x141f437bf` is
  `b'\x04Use \xc0\n <player>.'` and the command text (`/ban` or `/unban`) is passed as the argument, i.e.
  the rendered text is **`Use /ban <player>.`** (`Use /unban <player>.` for `/unban`).
- `/kick` shares the same tail and also accepts an optional seconds value; its usage text is the plain
  string at VA `0x141f451aa`: `Use /kick <player> [seconds].` (29 bytes, `0x14006c3e1`).
- The player name is copied verbatim into a fresh allocation (`0x14007040d–0x140070452`); there is no
  client-side name validation, lookup, or self-check on the `/ban` path.

## 3. Local vs multiplayer routing

- Multiplayer: the command is intercepted client-side and sent to the server.
  `docs/CHAT_RESEARCH.md:20`:
  > `The tested client intercepted slash commands locally; server-side `/global`, `/world` and `/friends` are not established workarounds for that client.`
- Connection object: `0x140068803 lea r15, [rsi + 0x680]`; the function bails before dispatch when
  `0x14006880a cmp dword ptr [rsi + 0x39c8], -1` / `je 0x140069e7e` (no joined connection).
- The message is sent by:
  ```
  0x140070459  mov qword ptr [rsp + 0x88], r13
  0x140070461  mov qword ptr [rsp + 0x90], rbp
  0x140070469  mov qword ptr [rsp + 0x98], r13
  0x140070471  mov byte ptr [rsp + 0xa4], r14b
  0x140070479  mov dword ptr [rsp + 0xa0], r12d
  0x140070481  mov qword ptr [rsp + 0x80], 0x4d
  0x14007048d  lea rdx, [rsp + 0x80]
  0x140070495  mov rcx, r15
  0x140070498  call 0x1411a1a70
  ```
  `0x1411a1a70` is the same send routine used by other client messages (e.g. `creative_stack` in
  `.opencode-findings/live-creative-1207.md:119`).
- Wire message identity (verified): discriminant `0x4d` serializes as `moderate`. The serializer dispatch
  table at VA `0x142209E18` (indexed by `discriminant-3`, `0x14112489f–0x1411248c0`) maps entry `0x4d` to
  `0x141128c70`, whose arm writes (in order) the tag `moderate` (VA `0x14220FB2D`), field `player`
  (VA `0x14220F985`), field `action`, field `seconds` (VA `0x14220FB35` / `0x14220FB3B`). The same table
  maps `0x4c` to the `creative_stack` arm `0x141128b56`, matching the earlier proven `creative_stack = 0x4c`
  tag. The corresponding protocol catalog entry is `PROTOCOL.md:462`:
  > `op op_teleport set_game_mode mode moderate action seconds spy portal_stroke stroke`
- Field/offset mapping in the sent struct: tag qword at `+0x0` (`0x4d`), player name at `+0x8..+0x18`,
  `seconds` u32 at `+0x20` (`r12d`), `action` u8 at `+0x24` (`r14b`) — consistent with the serializer arm
  reading `action` from `[rsi+0x24]` and `seconds` from `[rsi+0x20]`
  (`0x141128ce3 lea r9, [rsi + 0x24]` / `0x141128d07 add rsi, 0x20`).

## 4. Gates and branch addresses

Dispatch gate (`rdx` = client state), inside the jump-table block for command lengths 3–9:

```
0x140068b95  mov rdx, qword ptr [rsp + 0x38]
0x140068b9a  movzx ecx, byte ptr [rdx + 0x5ec8]
0x140068ba1  cmp cl, 1
0x140068ba4  jne 0x140068bed
0x140068ba6  cmp byte ptr [rdx + 0x5eca], 0
0x140068bad  je 0x140068bed
0x140068baf  lea rcx, [rbx - 3]
0x140068bb3  cmp rcx, 6
0x140068bb7  ja 0x140068d83
0x140068bbd  lea rdx, [rip + 0x1eb2e1c]      ; table 0x141F1B9E0
0x140068bc4  movsxd rcx, dword ptr [rdx + rcx*4]
0x140068bc8  add rcx, rdx
0x140068bcb  jmp rcx
```

Jump table `0x141F1B9E0` (7 entries, lengths 3–9): len 3 → `0x140068c0f` (`/tp` `/op` `/gm`),
**len 4 → `0x140068bcd` (`/ban`)**, len 5 → `0x140068c99` (`/kick`, `/deop`), len 6 → `0x140068d6a`
(`/unban`), len 7/8 → `0x140068d83`, len 9 → `0x140068c5f` (`/gamemode`, `/teleport`).

Writers of the two gate bytes:
- `0x5ec8`: `0x1402aa59a mov byte ptr [rcx + 0x5ec8], al` from a server message payload byte. Prior
  research infers this is the game-mode byte (1 = creative): `.opencode-findings/live-creative-1207.md:82`
  > `` `== 1`; `/time`, `/weather` require `!= 0`; `/ban` requires `== 1` and `[+0x5eca] != 0`), and cleared together with ``
- `0x5eca`: `0x1402acb9f mov byte ptr [rax + 0x5eca], 1`, reached from the internal marker
  `0x50424d4f44450004` = `PBMODE` + 4 (`0x1402a9d7e–0x1402a9d8b`). Prior research:
  `.opencode-findings/creative-middle-click-server-options.md:136`
  > `` | `0x5eca` | not in gate | `0x1402acb9f mov byte [rax+0x5eca], 0x1` | set by marker `0x50424d4f44450004` = `PBMODE` + 4 (`0x1402a9d7e-0x1402a9d8b`); used with `0x5ec8` for `/ban`-style commands (`0x140068ba6`). | ``
- The operator flag `0x5ecb` (`0x1402acbf4 mov byte ptr [rax + 0x5ecb], 1`, marker `PBOPER` + 6) is **not**
  read anywhere on the `/ban` path.
- No private-test-realm bypass applies: the `/ban` arm jumps to `0x14006930c` at `0x140068be8`, before the
  `.creative-test:` realm-key check at `0x140068cd8–0x140068d16`.
- Gate failure: control goes to `0x140068bed`, whose second block only matches len 9 (`/gamemode`,
  `/teleport`), len 5 (`/deop`) and len 3 (`/tp`, `/op`, `/gm`) — there is no `/ban` arm there, so `/ban`
  cannot execute locally without both gate bytes. The text then falls into the ordinary fallback path
  (second local dispatch table `0x141F1B9FC`, no `/ban` handler) which ends in chat/test-realm handling; the
  exact user-visible outcome is UNKNOWN (see §6).

## 5. Observable effects

- Client → server: one `moderate` message with `player` = the typed name, `action` = 1, `seconds` = 0.
  Action values set by the shared tail: `/kick` → `0` (`0x140069c59 xor r14d, r14d`), `/ban` → `1`
  (`0x140068be5 mov r14b, 1`), `/unban` → `2` (`0x140069309 mov r14b, 2`). `seconds` is `0` for ban/unban
  (`0x140069316 xor r12d, r12d`) and only parsed for `/kick <player> <seconds>` (decimal, up to 9 digits
  before a long-number path, `+` allowed, `-` rejected: `0x140069dbb–0x140069e17`).
- No local toast or chat echo is emitted on the success path; the player name is not validated locally.
- Server authority and reply: the server message catalog contains `moderated` (`PROTOCOL.md:492`):
  > `moderated game_mode mob_roles player_hurt player_slain dungeon_prize ground_items`
- Client-side result text exists as a compressed format blob at VA `0x141f451f8` (file `0x1f42df8`):
  `was kicked` / `is banned` / `is no longer banned` (same blob as `is now an operator` /
  `is no longer an operator` at `0x141f451c7` / `0x141f451df`). The exact handler that renders these from
  the `moderated` message is UNVERIFIED.

## 6. Unknowns

- UNKNOWN: exact semantics of `0x5ec8` and `0x5eca`. They are server-driven state bytes; prior research infers
  game-mode and a `PBMODE` permission bit. What would resolve it: a runtime trace of the `PBMODE`/mode
  messages or a server implementation of the marker protocol.
- UNKNOWN: server interpretation of `action` (0/1/2) and `seconds` (0 = permanent?) and whether the server
  requires operator/admin privilege independently. What would resolve it: a server-side implementation or an
  authorized test against the official server (not done here).
- UNKNOWN: what the user sees when the gate fails (silently ignored, "unavailable" toast, or sent to the
  server as chat). The client has no other `/ban` handler; the fallback path
  (`0x140068f2f–0x140069478`) contains the toast `That command is unavailable in the connected test realm. /test returns you to your previous realm.` (`0x141f439e3`) and a session-unavailable text at `0x141f43762`, but which
  branch an unauthorized `/ban` takes was not traced. What would resolve it: a debugger/runtime test with a
  non-operator account.
- UNKNOWN: whether `/ban` is permanent or timed; the client always sends `seconds = 0` for ban.
- UNKNOWN: exact rendering path of `moderated` and of the `was kicked` / `is banned` / `is no longer banned`
  pieces. What would resolve it: locating the `moderated` deserializer handler (server-message dispatch).

## 7. Address index (1207)

| item | address |
|---|---|
| command-name pool array B (`ban`) | VA `0x142218437` (file `0x2216037`) |
| operator help line `/ban` piece | VA `0x141f44fe4` (file `0x1f42be4`) |
| handler function (`.pdata`) | `0x1400685e0–0x140073d0d` |
| connection check | `0x14006880a` (`[client+0x39c8] == -1`) |
| gate `0x5ec8 == 1` / `0x5eca != 0` | `0x140068b9a–0x140068bad` |
| dispatch jump table | `0x141F1B9E0` (len 4 → `0x140068bcd`) |
| `/ban` compare | `0x140068bcd`, `0x140068bd9` |
| action byte = 1 (ban) | `0x140068be5` |
| action byte = 2 (unban) | `0x140069309` |
| action byte = 0 (kick) | `0x140069c59` |
| argument count check | `0x140069319–0x140069c84` |
| usage toast path | `0x14006c3dd–0x14006c443` (format blob `0x141f437bf`) |
| `moderate` tag write | `0x140070481` |
| seconds / action stores | `0x140070479` / `0x140070471` |
| send | `0x140070498` (`call 0x1411a1a70`) |
| `0x5ec8` writer | `0x1402aa59a` |
| `0x5eca` writer (`PBMODE`+4) | `0x1402acb9f` |
| `0x5ecb` writer (`PBOPER`+6) | `0x1402acbf4` |
| serializer dispatch table | `0x142209E18` (0x4d → `0x141128c70`) |
| `moderate` serializer arm | `0x141128c70–0x141128d2e` |

No credentials, player data or private captures are included. The repo binary, saves, assets and tracked
files were not modified.

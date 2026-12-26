# `/back` in Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(re-computed with `Get-FileHash` in this session; matches). The repo-root `Pebble.exe` is the older
2026121206 build and was **not** used for any address below.

Method: read-only static analysis with `pefile` + `capstone` (PE section mapping, byte-pattern string
search, targeted disassembly, and control-flow traversal of the `/back` arm). No fresh Binary Ninja
analysis was started, no `bn` server was running (nothing listening on 8099), nothing was attached to
or restarted, and no binary, save, asset or tracked file was modified. VAs are for the 1207 image
(image base `0x140000000`); `.text` is VA `0x140001000` at file `0x400` and `.rdata` is VA
`0x141f19000` at file `0x1f16c00`. `§x` denotes a color code (the binary stores a non-ASCII marker byte
`0xC2 0xA7` before the letter). Every binary address is followed by the exact instruction/text bytes.

## Executive summary

`/back` exists in the 1207 client as built-in help entry 27 (`/back` - `go back to where you last died`).
It is a bare, argument-less command: the chat dispatcher splits the line, lowercases the command word,
selects the 4-byte command block through a length jump table, and matches the first four bytes `back`
at `0x14006a720`, jumping to the single handler arm at `0x14006e7ba`. The arm is entirely client-local:
it reads a per-client death-origin record at `client+0xe388` (a 12-byte `Vec3` eyes position at
`+0xe388`, a realm/origin tag at `+0xe398`, and 16 bytes of realm key material at `+0xe3a0`), compares
the recorded realm with the current realm at `client+0x7fe0`, and on success writes the player's
position fields (`client+0xe628/0xe630`, and velocity-like fields `+0xe634/0xe63c`) to the recorded
death position plus `(0, 0.5, 0)`, resets several player-state fields, and prints
`§7Back to where you died: x y z.`. It queues no network message and the death record is **not**
consumed, so `/back` is repeatable. Besides the general dispatcher gate `[client+0x39c8] != -1`
(a joined session/realm), the only `/back` gates are "a death origin exists" (tag != `-2`) and
"recorded realm == current realm"; no privilege/operator, gamemode or magic-mirror check exists in the
reachable arm. The death origin is written on death from the player's current position and realm at
`0x140200f52`-`0x140200f7d` (function `0x1401fe480`, which also handles the `first_death` achievement and
death UI), with a second write site at `0x140293fb1`-`0x140293fcc` and a clear-to-`-2` site at
`0x1402a24b2`; whether the record is persisted to disk is **UNKNOWN**.

## 1. Existence and syntax

### 1.1 Built-in help table, entry 27

The help descriptor table is a static array of `(ptr, len)` pairs at file offset `0x1f370b0`, two
16-byte records per entry (syntax, description). Entry 27:

| entry 27 | table row (file offset) | string pointer (VA) | len | bytes |
|---|---|---|---|---|
| syntax | `0x1f37410` | `0x141f386de` | 5 | `/back` |
| description | `0x1f37420` | `0x141f386e3` | 30 | `go back to where you last died` |

Neighbouring entries confirm the row arithmetic: entry 26 is `/kill` (`0x141f386c1`, len 5) with
`start over at your spawn` (`0x141f386c6`, len 24), and entry 25 is `/tp <x> <y> <z>`.

The prior inventory already recorded the same entry:
`.opencode-findings/command-inventory-1207.md:73`:
```
27 /back                                                - go back to where you last died
```

### 1.2 Dispatcher: exact length-4 command word

The chat dispatcher is the function `0x1400685e0`-`0x140073d0d` (`.pdata` bounds). After the input is
parsed, the command word length `r13` selects a relative jump table (12 entries, lengths 1..12):

```
0x140069fea lea rax, [r13 - 1]
0x140069fee cmp rax, 0xb
0x140069ff2 ja 0x14006b039
0x14006a008 lea rcx, [rip + 0x1eb1a2d]      ; jump table VA 0x141f1ba3c
0x14006a00f movsxd rax, dword ptr [rcx + rax*4]
0x14006a013 add rax, rcx
0x14006a016 jmp rax
```

Table entry index 3 (length 4) is the signed dword `0xfe14ec58`, i.e. target `0x141f1ba3c + 0xfe14ec58`
= `0x14006a694`. So a 4-character command word enters the block at `0x14006a694`; longer or shorter
words enter other blocks. `/back` is exactly 4 characters, and trailing text is a separate remainder
(the arm never reads it).

The command text is ASCII-lowercased before matching (the vectorised fold is at `0x140068940`-
`0x140068985`, with the scalar tail):

```
0x140068a40 movzx edx, byte ptr [rax + rcx]
0x140068a44 lea r8d, [rdx - 0x41]
0x140068a48 cmp r8b, 0x1a
0x140068a4c setb r8b
0x140068a50 shl r8b, 5
0x140068a54 or r8b, dl
```

(the `+0x20` fold for `A`-`Z`), so matching is case-insensitive at code level (`/BACK` reaches the same
arm; not runtime-tested).

The `/back` compare inside the length-4 block:

```
0x14006a720 cmp dword ptr [r14], 0x6b636162     ; "back" little-endian
0x14006a727 je 0x14006e7ba
```

`r14` is the command-word pointer of the parsed token; `0x6b636162` = `b a c k`.

No usage string exists for `/back` (`Usage: /back` does not occur anywhere in the image), which is
consistent with a no-argument command.

## 2. Handler arm and complete control flow

Arm entry `0x14006e7ba` (all blocks below were reached by CFG traversal from the arm; `0x14006c761` is
the shared "command finished" tail).

```
0x14006e7ba mov rax, qword ptr [rsp + 0x38]     ; client pointer
0x14006e7bf mov rax, qword ptr [rax + 0xe398]   ; death-origin tag
0x14006e7c6 cmp rax, -2
0x14006e7ca jne 0x14006edc7                      ; -2 = no death recorded
0x14006e7d8 mov qword ptr [rsp + 0x1d0], 0xfffffffffffffffe
0x14006e7e4 jmp 0x14006f5ae
```

`-2` path (`0x14006f5ae`, prints the no-death message and returns):

```
0x14006f5ae lea rdx, [rip + 0x1ec7eb2]          ; VA 0x141f37467
0x14006f5b5 mov r8d, 0x18
0x14006f5bb mov rcx, qword ptr [rsp + 0x38]
0x14006f5c0 call 0x14021c670                     ; chat printer (rcx=client, rdx=str, r8=len)
```

`0x141f37467`: `§7You haven't died yet.` (`0xC2 0xA7 37 ...`).

Otherwise the arm copies the stored eyes position and clones the stored realm payload:

```
0x14006edc7 mov rdx, qword ptr [rsp + 0x38]
0x14006edcc mov ecx, dword ptr [rdx + 0xe390]
0x14006edd2 mov dword ptr [rsp + 0x88], ecx
0x14006edd9 mov rcx, qword ptr [rdx + 0xe388]
0x14006ede0 mov qword ptr [rsp + 0x80], rcx
0x14006ede8 cmp rax, -1
0x14006edec je 0x14006f54a
0x14006edf2 mov rax, qword ptr [rsp + 0x38]
0x14006edf7 lea rdx, [rax + 0xe398]
0x14006edfe lea rcx, [rsp + 0x90]
0x14006ee06 call 0x141e5de00                     ; clones the payload (alloc + memcpy)
```

`0x141e5de00` reads a payload length from `[rdx+0x10]`, a payload pointer from `[rdx+8]`, allocates and
copies it, and writes three qwords to the destination - i.e. a heap-string clone helper.

After assembly of a 0x30-byte scratch record at `rsp+0x1c0` (position at `+0`, tag at `+0x10`,
payload at `+0x18`/`+0x20`) the arm re-checks the cloned tag and loads the current realm:

```
0x14006f5a8 cmp rbx, -2
0x14006f5ac jne 0x14006f5fe
0x14006f603 cmp qword ptr [rax + 0x7fe0], -1     ; current realm Option<RealmKey>
0x14006f60b je 0x14006ff45                        ; none -> rdi = -1
0x14006f616 lea rdx, [rax + 0x7fe0]
0x14006f625 call 0x141e5de00
```

Realm comparison and branch to the mismatch message:

```
0x14006ff4c cmp rbx, -1          ; recorded realm tag
0x14006ff50 je 0x14006ff95
0x14006ff52 cmp rdi, -1          ; current realm tag
0x14006ff56 je 0x14006ffb5       ; mismatch -> message
0x14006ff58 cmp qword ptr [rsp + 0x1e0], r8   ; payload length words
0x14006ff60 jne 0x14006ff9f
0x14006ff62 mov rcx, qword ptr [rsp + 0x1d8]
0x14006ff6a mov rdx, r14
0x14006ff6d call 0x141e7ed58                  ; payload byte compare
0x14006ff72 test eax, eax
0x14006ff74 jne 0x14006ff9f
0x14006ff76 test rdi, rdi
0x14006ff79 je 0x1400701f7                    ; equal -> teleport
```

Mismatch (`0x14006ffb5`-`0x14006ffcf`):

```
0x14006ffbd lea rdx, [rip + 0x1ec74e1]        ; VA 0x141f374a5
0x14006ffc4 mov r8d, 0x3e
0x14006ffca mov rcx, qword ptr [rsp + 0x38]
0x14006ffcf call 0x14021c670
```

`0x141f374a5`: `§cYou died in another world: go back there first, then /back.` (62 bytes).

## 3. Gates (privilege / gamemode / realm / mirror / other)

| gate | addresses | evidence | effect |
|---|---|---|---|
| joined session / realm (dispatcher-level) | `0x14006880a`, `0x140068811` | `0x14006880a cmp dword ptr [rsi + 0x39c8], -1` / `0x140068811 je 0x140069e7e`; CFG from `0x140069e7e` (132 blocks explored) never reaches `0x14006a694` | `/back` is not dispatched when `client+0x39c8 == -1` |
| death origin recorded | `0x14006e7c6`, `0x14006e7ca` | `0x14006e7c6 cmp rax, -2` / `0x14006e7ca jne 0x14006edc7` | else `§7You haven't died yet.` |
| recorded realm == current realm | `0x14006ff4c`-`0x14006ff74` (compare), `0x14006ffb5` (message) | see §2; current realm is `Option<RealmKey>` at `client+0x7fe0` | else `§cYou died in another world: go back there first, then /back.` |
| privilege / operator | none found | the reachable arm reads no operator/privilege field (e.g. no `client+0x5848`, `+0x3790`, `+0x5ec8`) | not checked |
| gamemode | none found | no gamemode/spectator field read anywhere in the reachable arm | not checked |
| magic mirror | none found | no `client+0x3bc0` read and no inventory item `0x1f4` check in the reachable arm (unlike `/home`/`/tpa`) | not checked |
| other | second `-2` check at `0x14006f5a8`/`0x14006f5ac` | redundant re-check of the cloned tag | no separate effect |

Realm tags `0`/`1`/`2` = Home/Hall/Dimension come from the existing realm research
(`.opencode-findings/command-1207-home.md:24-25`):
```
- **Correction to the earlier report:** discriminant `1` is **Hall**, not Home (`0 = Home, 1 = Hall,
  2 = Dimension`). The arm therefore means "already in the Hall, no mirror needed"; from anywhere else a
```
and `-1` = None (`.opencode-findings/command-1207-home.md:94-95`):
```
  `0x14029bee0  4883f8ff  cmp rax, -1` (None) /
  `0x14029bee6  83f802  cmp eax, 2` (Dimension) /
```
`-2` is a `/back`-specific "no death origin" sentinel (proven by the message it triggers); the exact
type nesting that produces `-2`/`-1` is not printed in the binary and is **UNKNOWN**.

## 4. Observable effects

### 4.1 Feedback messages

| condition | string VA | exact text | print call |
|---|---|---|---|
| no origin (`tag == -2`) | `0x141f37467` | `§7You haven't died yet.` (24 bytes) | `0x14006f5c0 call 0x14021c670` |
| realm mismatch | `0x141f374a5` | `§cYou died in another world: go back there first, then /back.` (62 bytes) | `0x14006ffcf call 0x14021c670` |
| success | `0x141f3747f` | `ESC §7Back to where you died: §… §… §….` (three numeric placeholders `0xC0 0x01`) | `0x1400703ab call 0x14021c670` |

The success format literal is referenced at `0x14007036f lea rdx, [rip + 0x1ec7109]` (target
`0x141f3747f`) and formatted at `0x140070386 call 0x141e5d5e0` with three pointers to the formatted
coordinates; the leading `0x1b` (ESC) byte is part of the referenced literal (its rendering role is not
established).

### 4.2 Local teleport (no packet)

Success path `0x1400701f7`:

```
0x1400701f7 pxor xmm6, xmm6
0x1400701fb addss xmm6, dword ptr [rsp + 0x1c8]        ; eyes z
0x140070204 movsd xmm7, qword ptr [rsp + 0x1c0]        ; eyes x,y
0x14007020d addps xmm7, xmmword ptr [rip + 0x1eab7ac]  ; +(0.0, 0.5, 0.0, 0.0)
0x140070214 mov rax, qword ptr [rsp + 0x38]
0x140070219 movlps qword ptr [rax + 0xe628], xmm7      ; player x,y
0x140070220 movss dword ptr [rax + 0xe630], xmm6       ; player z
0x140070228 movlps qword ptr [rax + 0xe634], xmm7
0x14007022f movss dword ptr [rax + 0xe63c], xmm6
0x140070237 mov qword ptr [rax + 0xe640], 0
0x140070242 mov dword ptr [rax + 0xe648], 0
0x14007024c mov dword ptr [rax + 0xe674], 0
0x140070256 mov qword ptr [rax + 0x60], 0
0x14007025e mov qword ptr [rax + 0x78], 0
0x140070266 mov qword ptr [rax + 8], 0
0x14007026e mov qword ptr [rax], 0
```

The added vector at `0x141f1b9c0` is `(0.0f, 0.5f, 0.0f, 0.0f)`, i.e. the y coordinate is raised by
0.5. `0xe628/0xe630` is the same player position field the arm reads before writing in other code paths;
`0xe634/0xe63c` and the zeroed fields (`0xe640`, `0xe648`, `0xe674`, `0x60`, `0x78`, `0x8`, `0x0`) are
further player-state fields whose exact names are not established here.

After that the success path also copies a 0x348-byte static template into `client+0x80` and resets
more state:

```
0x14007029c call 0x141e7ed60     ; rcx=client+0x80, rdx=0x141e81500, r8=0x348
```

(`0x141e7ed60` is the same `memcpy`-style helper used elsewhere with `(dst, src, len)`; the meaning of
the 0x348-byte template is **UNKNOWN**.)

The arm never writes the death record: no store to `client+0xe388`/`+0xe398`/`+0xe3a0` exists in the
reachable blocks, so `/back` leaves the origin intact and can be used repeatedly.

## 5. Where the last-death position is stored

### 5.1 Record layout in the client object

The record lives directly in the client object:

| client offset | size | observed content | evidence |
|---|---|---|---|
| `+0xe388` | 12 | eyes position `Vec3` (f32 x,y,z) | `0x14006edd9 mov rcx, qword ptr [rdx + 0xe388]` / `0x14006edcc mov ecx, dword ptr [rdx + 0xe390]` |
| `+0xe394` | 4 | extra dword written at death from the realm-clone scratch; not read by `/back` | `0x140200f67 mov eax, dword ptr [rsp + 0x17c]` / `0x140200f6e mov dword ptr [rdi + 0xc], eax` |
| `+0xe398` | 8 | origin/realm tag (`-2` none, `-1` none-realm, `0` Home, `1` Hall, `2` Dimension) | `0x14006e7bf mov rax, qword ptr [rax + 0xe398]` / `0x14006e7c6 cmp rax, -2` |
| `+0xe3a0` | 8 | realm key payload word 1 | `0x140293fcc movdqa xmmword ptr [r13 + 0xe3a0], xmm0` |
| `+0xe3a8` | 8 | realm key payload word 2 | `0x1402a24ab mov rbx, qword ptr [rsi + 0xe3a8]` |

The 16-byte payload at `+0xe3a0` is heap-backed string-like material: it is cloned by `0x141e5de00`
(which allocates and copies), compared by length (`0x14006ff58 cmp qword ptr [rsp + 0x1e0], r8`) and by
bytes (`0x14006ff6d call 0x141e7ed58`), and released with a `dealloc`-style helper
(`0x14006b0a4 call 0x1413541b0`, args `rcx=ptr, rdx=size, r8=1`). The precise Rust type is not
recoverable from these sites; the binary's type metadata does name a `DeathOrigin` struct with five
elements and the field-name run `world eyes still` next to it (`.rdata` file offsets `0x1f50e8f` and
`0x2226ad9`).

### 5.2 Write sites

A. Death handling in the client (function `0x1401fe480`-`0x140201e94`), high confidence: the
surrounding code references the `first_death` achievement and death UI strings
(`0x140200b65 lea r12, [rip + 0x1d3336e]` -> `0x141f33eda first_deathEveryone Falls OnceDie...`).

```
0x140200ea0 mov eax, dword ptr [r15 + 0xe630]     ; current player z
0x140200eae mov rax, qword ptr [r15 + 0xe628]     ; current player x,y
0x140200ebd cmp qword ptr [r15 + 0x7fe0], -1     ; current realm
0x140200ed6 call 0x141e5de00
0x140200f27 lea rdi, [r15 + 0xe388]
0x140200f5a mov qword ptr [rdi], rax             ; eyes x,y
0x140200f64 mov dword ptr [rdi + 8], eax         ; eyes z
0x140200f71 mov qword ptr [r15 + 0xe398], rsi    ; realm tag
0x140200f7d movaps xmmword ptr [r15 + 0xe3a0], xmm0 ; realm payload
```

So at death the client snapshots the player's position and current realm into the record. Whether this
block runs exactly at death (before respawn) or at another point of the death flow is inferred from the
surrounding death UI/achievement code, not runtime-proven.

B. Second write site in the large multiplayer/world function `0x14028f240`-`0x1402998a5` (raw offsets:

```
0x140293fb9 movups xmmword ptr [rsi], xmm0            ; rsi = r13+0xe388
0x140293fbc mov qword ptr [r13 + 0xe398], r12         ; tag
0x140293fcc movdqa xmmword ptr [r13 + 0xe3a0], xmm0   ; payload
```

the position comes from `0x140293f37 movaps xmmword ptr [rsp + 0x610], xmm0` (copied from
`rsp+0xad0`) and the tag can be `-2` via `0x140293f1e mov r12, 0xfffffffffffffffe`). Its trigger is
**UNKNOWN** - the function handles many multiplayer/wire concerns, so this may be an authoritative
overwrite or a restore of saved state.

C. Clear/take site in the huge multiplayer function `0x14029cba0`-`0x1402c0f82`:

```
0x1402a248d mov rax, qword ptr [rsi + 0xe398]
0x1402a249c mov rax, qword ptr [rsi + 0xe3a0]
0x1402a24b2 mov qword ptr [rsi + 0xe398], 0xfffffffffffffffe   ; reset to "none"
```

The old tag/payload words are saved to the stack first, so this is a "take the origin" operation.

### 5.3 Persistence

**UNKNOWN.** The death origin is in the client object, and the big function `0x14029cba0` also takes
its address (`0x14029f0be lea rcx, [rax + 0xe388]` / `0x14029f0c5 mov qword ptr [rsp + 0x1f30], rcx`),
but the purpose of that pointer is not established. The persisted multiplayer progress does have related
keys (`docs/SAVES.md:377`):
```
  `wands`, `bound_returns`, `graves`, `health`, `mana`, `bonus_health`, `bonus_mana`,
```
and a saved `location` (`docs/SAVES.md:380-381`):
```
  `grave_returned`, `tier_capes_received`, `home_time`. `location` holds
  `realm`, `feet`, `yaw`, `pitch`; `inventory` holds `main` (array of
```
but no static link between `client+0xe388` and those save keys was proven. Resolve by tracing the
`player.json`/progress serialization of the DeathOrigin field, or by a runtime test (die, quit,
restart, `/back`).

## 6. Local vs multiplayer routing

- `/back` is executed entirely in the local client command dispatcher (arm `0x14006e7ba`): the only
  calls in the reachable arm are the chat printer `0x14021c670`, the realm clone/compare/dealloc
  helpers `0x141e5de00` / `0x141e7ed58` / `0x1413541b0`, `memcpy` `0x141e7ed60`, a format helper
  `0x141e5d5e0`, a float helper `0x141e7ee30`, and one lazy-init call `0x140defc42`. No client-message
  send call is present, so `/back` queues nothing to the server.
- `/back` is not in the two static multiplayer command-name arrays (array A
  `0x1422182f0`: `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`;
  array B `0x142218418`: `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`).
- `/back` is not part of the server-command pre-parser (`0x140068997`-`0x140068d83`, which routes
  `/ban`, `/tp`, `/op`, `/gm`, `/gamemode`, `/teleport`, `/kick`, `/deop`, `/unban`, ... to the server
  when a connection exists).
- The local server emulator has no `/back` command; it only tracks death state
  (`_re/server.py:1147-1149`):
  ```
              elif t == "died":
                  if state.get("joined") and not state.get("dead"):
                      state["dead"] = True
  ```
- Consequence: `/back` moves the local player object directly (§4.2); whether a multiplayer server
  accepts that position (or rubber-bands it) is server-side behaviour outside this binary and is
  **UNKNOWN** here.

## 7. Unknowns and how to resolve them

| unknown | why it is unresolved | what would resolve it |
|---|---|---|
| Rust type nesting that gives tags `-2`/`-1`/`0`/`1`/`2` at `client+0xe398` | only instruction-level evidence; `RealmKey` type name does not appear in metadata | full type metadata / a decompiler with the DeathOrigin type, or runtime inspection |
| trigger of the second write site `0x140293fb1`-`0x140293fcc` | writer B is inside a multi-purpose multiplayer function | trace its callers / a breakpoint at runtime |
| whether the death origin is persisted across restart | no proven link to save/progress keys | trace save serialization or a die/restart/`/back` runtime test |
| whether the server accepts the local `/back` position in multiplayer | server behaviour, not in the client arm | run against a server or read the server's position validation |
| meaning of `+0xe634`/`+0xe63c`, `+0xe640`, `+0xe648`, `+0xe674`, `+0x60`, `+0x78`, `+0x0`/`+0x8` and the 0x348-byte template at `client+0x80` | no field metadata at these sites | runtime memory comparison before/after `/back` |
| initial value of the death record at client construction | no constructor store found with these offsets | find the client constructor or run and inspect |
| whether `/back` interacts with `graves`/`grave_returned` | no such code in the arm | trace grave handling or runtime test |

## 8. Evidence index

| item | evidence |
|---|---|
| help entry 27 | table file `0x1f370b0`, rows `0x1f37410`/`0x1f37420`; strings VA `0x141f386de`/`0x141f386e3` |
| command block | length table VA `0x141f1ba3c` (len-4 entry -> `0x14006a694`); `0x14006a720 cmp dword ptr [r14], 0x6b636162`; `0x14006a727 je 0x14006e7ba` |
| arm | `0x14006e7ba`-`0x14006f5f9` (gates) and `0x14006ff4c`-`0x1400703ca` (compare/message/teleport) |
| record read | `0x14006e7bf`, `0x14006edcc`, `0x14006edd9`, `0x14006edf7` |
| realm compare | `0x14006f603`, `0x14006ff4c`-`0x14006ff74` |
| teleport | `0x1400701f7`-`0x14007026e`; constant `0x141f1b9c0` = `(0.0, 0.5, 0.0, 0.0)` |
| success message | `0x141f3747f`; `0x14007036f lea rdx, [rip + 0x1ec7109]`; `0x1400703ab call 0x14021c670` |
| record write A | `0x140200f27`-`0x140200f7d` (function `0x1401fe480`) |
| record write B | `0x140293f37`-`0x140293fcc` (function `0x14028f240`) |
| record clear | `0x1402a24b2` (function `0x14029cba0`) |
| prior inventory | `.opencode-findings/command-inventory-1207.md:73` |

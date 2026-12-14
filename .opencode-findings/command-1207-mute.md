# `/mute` — Pebble build 2026121207 (multiplayer command array A)

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(re-hashed in this session). The repo-root `Pebble.exe` is the older 2026121206 build and was
not used for addresses.

Method: read-only static analysis of the 1207 image — PE section map via `pefile`, raw byte /
string searches, `.pdata` function ranges, and targeted Capstone disassembly of the regions that
reference the `/mute`/`/unmute` names, the mute message literals and the mute list field. No
binary, save, account, tracked file or server was modified; no client was attached to or
restarted; no Binary Ninja analysis was started (no bn server was running).

## Addressing note

`VA = 0x140000000 + RVA`, and file offset is not RVA: `.text` RVA `0x1000` at raw `0x400`
(file offset `+0xc00` = RVA), `.rdata` RVA `0x1f19000` at raw `0x1f16c00`
(file offset `+0x2400` = RVA). Every `Pebble.exe:0x...` address below is a VA unless labelled
"file".

## Executive summary

`/mute` exists in the 2026121207 client as a purely client-side chat command: index 10 of the
13-entry multiplayer command array A (its twin `/unmute` is index 11), matched by the local
dispatcher `0x1400685e0` and never sent to the server. Syntax is `/mute <player>` (and
`/unmute <player>`); `/mute` with no argument prints the current muted names. The shared handler
`0x1402cbfb0` resolves the name against two online-player collections, refuses to target the local
player (`You can't mute yourself.`, literal `0x141f43f4b`), maintains a 24-byte-element mute
`Vec` at `app+0xd768` (inside the settings object at `app+0xd738`, serialized under settings key
`muted`), and on mute also purges the name from `app+0x55d0` and from the chat log at
`app+0xddd0`. The list is consumed by the large message-handling function
`0x14029cba0-0x1402c0f82`, which diverts messages whose sender name is on the mute list.
No privilege, gamemode, realm or mirror gate is on the `/mute` path; the only identity check is
the self check, guarded by `[app+0x39c8] != -1`.

## 1. Existence and syntax

### 1.1 Array A entries

Array A is a concatenated name blob at `Pebble.exe:0x1422182f0` (file `0x2215ef0`) followed by a
13-entry `(ptr,len)` descriptor table at `Pebble.exe:0x142218348` (file `0x2215f48`).
`/mute` starts at `0x14221832c` (len 5) and `/unmute` at `0x142218331` (len 7):

```
0x1422183e8  2c 83 21 42 01 00 00 00 05 00 00 00 00 00 00 00     ; entry 10 = (0x14221832c, 5)  "/mute"
0x1422183f8  31 83 21 42 01 00 00 00 07 00 00 00 00 00 00 00     ; entry 11 = (0x142218331, 7) "/unmute"
```

This matches the existing inventory:

> `.opencode-findings/command-inventory-1207.md:136`:
> ```
>   `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
> ```

Array B (`/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`) starts at `0x142218418` and
does not contain mute.

### 1.2 Not in the built-in help table

`/mute` and `/unmute` are not among the 78 help entries (the table ends at entry 77, `/friend`:

> `.opencode-findings/command-inventory-1207.md:123`:
> ```
> 77 /friend [add|remove|accept|list] [name]             - your friends list
> ```

). They are therefore multiplayer/chat-layer commands only, undocumented in the in-game help.

### 1.3 Dispatcher matching and argument split

All in `Pebble.exe:0x1400685e0-0x140073d0d`:

```
0x1400694ff: mov eax, 0x74756d2f          ; "/mut"
0x140069504: xor eax, dword ptr [rdi]
0x140069506: movzx ecx, byte ptr [rdi + 4]
0x14006950a: xor ecx, 0x65                ; 'e'
0x14006950d: jmp 0x140069579
...
0x14006956a: mov eax, 0x6d6e752f          ; "/unm"
0x14006956f: xor eax, dword ptr [rdi]
0x140069571: mov ecx, 0x6574756d          ; "mute"
0x140069576: xor ecx, dword ptr [rdi + 3]
0x140069579: or ecx, eax
0x14006957b: jne 0x140069a01              ; no command matched -> "That command is unavailable in this session."
0x140069581: lea rcx, [rsp + 0x1c0]
0x140069589: call 0x140025e50             ; split off the argument remainder -> (rax=ptr, rdx=len)
0x14006958e: test rax, rax
0x140069591: je 0x14006bff9               ; no argument
0x140069597: mov r8, rdx                  ; name len
0x14006959a: cmp rbx, 5
0x14006959e: jne 0x14006c0f9              ; 7-char command "/unmute" -> r9 = 0
0x1400695a4: mov ecx, 0x74756d2f          ; re-check "/mute"
...
0x1400695b4: sete r9b                     ; r9 = 1 for "/mute", 0 for "/unmute"
0x1400695b8: jmp 0x14006c0fc
0x14006c0f9: xor r9d, r9d
0x14006c0fc: mov rcx, rsi
0x14006c0ff: mov rdx, rax
0x14006c102: call 0x1402cbfb0             ; handler(app, name_ptr, name_len, is_mute)
```

So `/mute <player>` calls the handler with `is_mute = 1`, `/unmute <player>` with `is_mute = 0`.
Multi-word names and trailing whitespace depend on `0x140025e50` and were not traced.

### 1.4 No-argument form

For `/mute` without an argument (`rbx == 5`, `0x14006bff9: cmp rbx, 5` / `jne 0x14006c015`):

```
0x14006cabf: mov r8, qword ptr [rsi + 0xd778]      ; mute Vec len
0x14006cac6: test r8, r8
0x14006cac9: je 0x14006c015                        ; empty -> usage line
0x14006cacf: mov rdx, qword ptr [rsi + 0xd770]     ; mute Vec ptr
0x14006cad6: mov qword ptr [rsp + 0x20], 2
0x14006cadf: lea r9, [rip + 0x1ec4c87]             ; 0x141f3176d ", " separator
0x14006caee: call 0x140df4c60                      ; join names
0x14006cb2e: lea rdx, [rip + 0x1ed6c59]            ; 0x141f4378e
0x14006cb6a: call 0x14021c670                      ; print
```

The literal at `0x141f4378e` is `07 4d 75 74 65 64 3a 20 c0 26 2e 20 2f 75 6e 6d 75 74 65 20
3c 70 6c 61 79 65 72 3e 20 74 6f 20 68 65 61 72 20 74 68 65 6d 20 61 67 61 69 6e 2e 00`
(rendered, with the packed style tokens: `Muted: <names>. /unmute <player> to hear them again.`).
`/unmute` with no argument never reaches this block (length 7 fails the `rbx == 5` check) and gets
the usage literal at `0x141f437bf` (`04 55 73 65 20 c0 0a 20 3c 70 6c 61 79 65 72 3e 2e 00`)
instead.

## 2. Routing: local vs multiplayer

Slash input is intercepted by the chat submit path and never sent as chat:

```
0x14003b79a: cmp byte ptr [rbx], 0x2f     ; starts with '/'
0x14003b79d: jne 0x14003e16f              ; otherwise -> normal chat send
0x14003b7ae: call 0x1400685e0             ; local dispatcher
0x14003b7b3: jmp 0x14003e75f              ; skip the send path
```

This matches the project's chat research:

> `docs/CHAT_RESEARCH.md:20-21`:
> ```
> expose private intent and is not a privacy-preserving solution. The tested
> client intercepted slash commands locally; server-side `/global`, `/world` and
> ```

Array A is only a *list* of local commands, not an execution or server-forward route. The list
builder `0x14118cfc0` is the sole code reference to the descriptor table
(`0x14118cffb: lea rdx, [rip + 0x108b346] ; -> 0x142218348`), copies the base 13 entries
unconditionally (`0x14118d002: mov r8d, 0xd0`), and appends operator commands conditionally on
`[rdi+0x5848]` (`0x14118d0df`), `[rdi+0x584a]` (`0x14118d0ec`) and `[rdi+0x31f8]`
(`0x14118d163`) — `/mute` and `/unmute` are in the unconditional base. No `/mute` packet or
send routine exists in the handler (see §4).

## 3. Gates

### 3.1 Self gate — `You can't mute yourself.`

Applies to both `/mute` and `/unmute` (the check precedes the `is_mute` split). In
`Pebble.exe:0x1402cbfb0`:

```
0x1402cc18a: cmp dword ptr [rsi + 0x39c8], -1    ; identity/session id, -1 = none
0x1402cc191: jne 0x1402cc1fd                      ; only check when connected
0x1402cc193: jmp 0x1402cc22d                      ; otherwise skip the self check
...
0x1402cc1fd: cmp qword ptr [rsi + 0x3a10], rdi    ; local name len
0x1402cc204: jne 0x1402cc22d
0x1402cc206: mov rcx, qword ptr [rsi + 0x3a08]    ; local name ptr
0x1402cc220: call 0x140003120                     ; ASCII case-insensitive eq
0x1402cc225: test al, al
0x1402cc227: jne 0x1402cc2f0
0x1402cc2f0: lea rdx, [rip + 0x1c77c54]           ; 0x141f43f4b
0x1402cc2f7: mov r8d, 0x18                        ; 24
0x1402cc300: call 0x14021c670                     ; print
```

The literal at file `0x1f41b4b` is `You can't mute yourself.\x00`. Note: the inventory cites
`0x1f41b55`:

> `.opencode-findings/command-inventory-1207.md:240`:
> ```
> - `/mute`, `/unmute`: `You can't mute yourself.` (`0x1f41b55`).
> ```

`0x1f41b55` is 10 bytes into the literal (the `m` of `mute`), not its start; the code's slice is
`(0x141f43f4b, 24)`.

`[app+0x39c8]` is the realm/session id (`-1` = none) identified in earlier findings:

> `.opencode-findings/command-1207-clearchat.md:176`:
> ```
> `[app+0x39c8]` is the realm/world key with `-1` = none
> ```

`[app+0x3a08]/[app+0x3a10]` are the local player's name ptr/len (inferred: comparing the typed
name against them produces the "yourself" message; the exact field name is UNKNOWN).

### 3.2 Realm / gamemode / mirror / privilege

None found on the `/mute` path. The dispatcher arm `0x1400694ff-0x1400695b8` is a string match
followed directly by the handler call; there is no op/privilege flag check, no gamemode check and
no mirror check (`app+0x3bc0` / magic-mirror item `0x1f4` are not referenced). The handler's only
client fields are `0x39c8`, `0x3a08`, `0x3a10`, `0x55a8-0x55c8`, `0x55d0`, `0x3b38-0x3b80`,
`0xddd0`, `0xd738` and `0xd768-0xd778` (§4). Array A list construction includes `/mute`
unconditionally (§2).

The only realm-related branch is the self-check guard `[app+0x39c8] != -1` at `0x1402cc18a`; when
no identity is set the self check is skipped and your own name can be muted.

### 3.3 Generic pre-dispatch check

Before the command chain, the dispatcher calls a classifier and on failure prints a session
message:

```
0x1400693e6: call 0x1411e3780
0x1400693eb: test al, al
0x1400693f2: je 0x140069478
0x140069478: lea rdx, [rip + 0x1eda564]   ; 0x141f439e3
0x14006947f: mov r8d, 0x62               ; 98
0x140069488: call 0x14021c670
```

Literal: `That command is unavailable in the connected test realm. /test returns you to your
previous realm.` (98 bytes). This is generic to the dispatcher, not mute-specific: the
classifier's surrounding code matches `/dim`, `/tpa`, `/msg`, `/new`, `/tpaccept`, `/home`,
`/shop`, `/newworld`, … and contains no `/mute` or `/unmute` literal (searched the region
`0x1411e3000-0x1411e3c60`). The classifier predicate and its default result for unlisted
commands are UNVERIFIED (see §5).

### 3.4 Spectator notice

`You are spectating, unseen: /gamemode 0 to chat.` (`0x141f41128`) is a chat-input condition; whether
it blocks slash commands is UNKNOWN.

## 4. Handler `0x1402cbfb0-0x1402cc80f` and observable effects

Signature by register use: `(app = rsi/rcx, name_ptr = r14/rdx, name_len = rdi/r8,
is_mute = bl/r9b)`.

### 4.1 Name resolution against online players

It searches two `Vec`s of `0x50`-byte player records, comparing names case-insensitively:

```
0x1402cbfe1: mov rax, qword ptr [rcx + 0x55b0]   ; collection 1 len
0x1402cbfff: mov r15, qword ptr [rsi + 0x55a8]   ; collection 1 ptr
0x1402cc020: add r15, 0x50                        ; element size
0x1402cc02e: cmp qword ptr [r15 + 0x48], rdi      ; name len
0x1402cc034: mov rcx, qword ptr [r15 + 0x40]      ; name ptr
...
0x1402cbfe8: mov r12, qword ptr [rcx + 0x55c0]   ; collection 2 ptr
0x1402cbfef: mov r13, qword ptr [rcx + 0x55c8]   ; collection 2 len
```

On a hit it clones the stored name from `[record+0x38]`:

```
0x1402cc16f: add r15, 0x38
0x1402cc178: mov rdx, r15
0x1402cc17b: call 0x141e5de00
```

If no record matches, the typed name is used. In both cases the name is ASCII-uppercased
(`0x1402cc22d-0x1402cc499`, e.g. `0x1402cc42a: test dil, 1` fold loop) before storage, so
the mute list holds uppercase names.

### 4.2 Mute list maintenance

The list is a `Vec` at `app+0xd768`: capacity `+0xd768`, pointer `+0xd770`, length `+0xd778`,
24-byte elements. First the name is removed (Vec retain-like helper `0x1403540a0`):

```
0x1402cc4a8: lea r12, [rsi + 0xd768]
0x1402cc4b7: call 0x1403540a0
```

Then the `is_mute` split:

```
0x1402cc4c3: test bl, bl
0x1402cc4c5: je 0x1402cc557        ; unmute branch
0x1402cc4cb: mov rbx, qword ptr [rsi + 0xd778]
0x1402cc4d2: cmp rbx, qword ptr [rsi + 0xd768]
0x1402cc4e3: mov rax, qword ptr [rsi + 0xd770]
0x1402cc4ee: mov qword ptr [rax + rcx*8], rdi        ; element +0x00 = len
0x1402cc4f2: mov qword ptr [rax + rcx*8 + 8], r14    ; element +0x08 = ptr
0x1402cc4f7: mov qword ptr [rax + rcx*8 + 0x10], rdi ; element +0x10 = len
0x1402cc4fc: inc rbx
0x1402cc4ff: mov qword ptr [rsi + 0xd778], rbx
```

### 4.3 Feedback messages

Unmute branch (`0x1402cc557`):

```
0x1402cc56d: lea rdx, [rip + 0x1c7799e]   ; 0x141f43f12
0x1402cc598: call 0x14021c670             ; print "Unmuted <name>."
0x1402cc5d8: call 0x140cd2db0             ; settings serialize/save (app+0xd738)
0x1402cc5f7: jmp 0x1402cc75d
```

Mute path (`0x1402cc6b2` onward):

```
0x1402cc6b2: lea rcx, [rsi + 0x55d0]
0x1402cc6c1: call 0x140362a70             ; remove name from Vec at app+0x55d0
0x1402cc6d0: lea rcx, [rsi + 0xddd0]
0x1402cc6d7: call 0x1403569d0             ; remove the player's chat-log lines
0x1402cc6ed: lea rdx, [rip + 0x1c7782b]   ; 0x141f43f1f
0x1402cc718: call 0x14021c670             ; print "Muted <name>. /unmute <name> to hear them again."
0x1402cc758: call 0x140cd2db0             ; settings serialize/save (app+0xd738)
```

The two literals are packed style runs: `0x141f43f12` = `08 55 6e 6d 75 74 65 64 20 c0 01 2e 00`
and `0x141f43f1f` = `06 4d 75 74 65 64 20 c0 0a 2e 20 2f 75 6e 6d 75 74 65 20 c8 00 00 14 20 74
6f 20 68 65 61 72 20 74 68 65 6d 20 61 67 61 69 6e 2e 00`. Rendered text is inferred from the
readable runs; the exact meaning of the style tokens is UNKNOWN.

### 4.4 Incoming-message filtering (the list's real consumer)

The mute Vec is checked in the large message-handling function
`0x14029cba0-0x1402c0f82` at three near-identical sites (`0x1402a034c`, `0x1402a03d0`,
`0x1402a0450`). First site:

```
0x1402a034c: mov rax, qword ptr [rsp + 0x70]
0x1402a0351: mov rax, qword ptr [rax + 0xd778]   ; mute len
0x1402a035b: je 0x1402a0540                      ; no mutes -> normal path
0x1402a0376: mov rsi, qword ptr [rcx + 0xd770]   ; mute ptr
0x1402a0381: lea r14, [rax + rax*2]              ; len * 24
0x1402a03ad: cmp qword ptr [rsi + r15 + 0x10], rbx
0x1402a03b4: mov rcx, qword ptr [rsi + r15 + 8]
0x1402a03c2: call 0x140003120                    ; case-insensitive name compare
0x1402a03c9: je 0x1402a03a0
0x1402a03cb: jmp 0x1402a07db                     ; muted sender
...
0x1402a07db: lea rax, [rsp + 0x250]
0x1402a07e3: jmp 0x1402a6f61
```

The name compared is the message's name slice (`[rsp+0x290]/[rsp+0x298]` at the first site,
`[rsp+0x298]/[rsp+0x2a0]` at the third). A hit diverts away from the normal continuation at
`0x1402a0540`; `0x1402a6f61` drops the message's heap strings and re-enters the variant match.
Whether any part of a muted message is still processed is UNKNOWN (§5).

### 4.5 Persistence

The mute Vec is a settings field: the settings object base is `app+0xd738` (the same object
`0x140cd2db0` reads for keys `graphics`, `chunks`, `fov`, `volume`, …), and the serializer binds
the key `muted` to `[settings+0x30]` = `app+0xd768`:

```
0x140cd3386: lea r9, [rbx + 0xc2]          ; voice_muted (bool)
0x140cd338d: lea rdx, [rip + 0x12e0f9f]    ; 0x141fb4333 "voice_muted..."
0x140cd3399: mov r8d, 0xb
0x140cd33ac: lea r9, [rbx + 0x30]          ; the mute Vec
0x140cd33b0: lea rdx, [rip + 0x12e0f87]    ; 0x141fb433e "muted..."
0x140cd33bc: mov r8d, 5
0x140cd33c2: call 0x14123b190              ; Vec<String> serializer
```

The key-name resolver at `0x1404a7c52` (`lea rcx, [rip + ...] ; -> 0x141f53798 "mutedchest_sizes..."`)
lists `muted` among the real settings keys. So the mute list is persisted, most likely in the
client settings file; the actual file write was not observed.

### 4.6 Other callers of the handler

Direct `call 0x1402cbfb0` sites: `0x14006c102` (dispatcher, above), `0x14004196f` (main UI path,
`0x14004196c: mov r9b, 1` = mute) and `0x1402c7e6c` (friend-list UI, `r9d = [rsp+0x88]`, i.e. the
Mute/Unmute button state; the labels `FriendMuteUnmuteYou` live at file `0x1f41a10`).

## 5. Unknowns

1. **What exactly the three mute checks filter.** Which message variants reach
   `0x1402a034c/0x1402a03d0/0x1402a0450`, and whether a muted message is fully dropped or still
   processed silently by `0x1402a6f61`. Resolve with a runtime test (two clients, mute one, have
   it speak) or a BN data-flow pass on `0x14029cba0`.
2. **Voice chat.** No evidence that `/mute` affects voice (`voice_muted` is a separate bool
   setting at `settings+0xc2`). Not proven either way.
3. **Server side.** The client never sends `/mute` (slash input skips the send path at
   `0x14003b7b3`), so any server-side mute is shadowed and not visible statically.
4. **Persistence to disk.** Key `muted` ↔ field `settings+0x30` is proven; an actual file write
   by `0x140cd2db0` was not observed.
5. **Packed-message rendering** (style tokens `0xc0/0xc8`) and **multi-word / trailing-space names**
   (`0x140025e50` argument splitting).
6. **The generic pre-dispatch classifier** at `0x1411e3780`: its predicate and default result for
   `/mute` are unverified (no `/mute` literal in it).
7. **Identity fields** `[app+0x3a08]/[app+0x3a10]`: inferred local name; exact struct field name
   unknown.

## 6. Confidence table

| Claim | Status |
|---|---|
| `/mute` exists in 1207, array A entry 10 (0x14221832c, len 5); `/unmute` entry 11 | verified (descriptor table) |
| Not in the 78-entry help table | verified |
| Dispatcher matches `/mute` and `/unmute` in one arm and calls `0x1402cbfb0` with a bool | verified (0x1400694ff-0x1400695b8) |
| `/mute` with no args lists muted names; `/unmute` with no args prints usage | verified (0x14006bff9, 0x14006cabf) |
| Slash input is intercepted locally, not sent as chat | verified (0x14003b79a-0x14003b7b3) |
| Array A is the local command list, not a server route | verified for list construction (sole table ref 0x14118cffb) |
| Self check prints `You can't mute yourself.` for own name (both commands) | verified (0x1402cc1fd-0x1402cc300) |
| Self check is skipped when `[app+0x39c8] == -1` | verified (0x1402cc18a-0x1402cc193) |
| No privilege/gamemode/mirror gate on this path | verified as far as static control flow shows |
| No server packet sent by the handler | verified (no network call target in 0x1402cbfb0) |
| Mute list is a settings field serialized under key `muted` | verified (0x140cd33ac-0x140cd33c2) |
| Mute list is consulted when handling messages | verified (0x1402a034c/0x1402a03d0/0x1402a0450) |
| Exact filtering semantics | unknown |
| Voice-chat effect | unknown |

## 7. Address index (1207)

| VA | file offset | what |
|---|---|---|
| `0x1422182f0` | `0x2215ef0` | array A name blob |
| `0x142218348` | `0x2215f48` | array A 13-entry descriptor table |
| `0x14221832c` | `0x2215f2c` | `/mute` string (len 5) |
| `0x142218331` | `0x2215f31` | `/unmute` string (len 7) |
| `0x1422183e8` | `0x2215fe8` | mute descriptor |
| `0x1400685e0` | `0x687e0` | command dispatcher start |
| `0x1400693e6` | `0x687e6` | generic pre-dispatch classifier call |
| `0x140069478` | `0x68878` | "unavailable in the connected test realm" print |
| `0x1400694ff` | `0x688ff` | `/mute` compare |
| `0x14006956a` | `0x6896a` | `/unmute` compare |
| `0x140069581` | `0x68981` | argument split call |
| `0x140069a01` | `0x68e01` | "That command is unavailable in this session." |
| `0x14006bff9` | `0x6b3f9` | no-arg length check |
| `0x14006c015` | `0x6b415` | usage line |
| `0x14006cabf` | `0x6bebf` | no-arg `/mute` listing |
| `0x14006cb2e` | `0x6bf2e` | "Muted: … /unmute <player> …" literal |
| `0x1402cbfb0` | `0x2cb3b0` | shared mute/unmute handler |
| `0x1402cc18a` | `0x2cb58a` | self-check identity guard |
| `0x1402cc1fd` | `0x2cb5fd` | self name compare |
| `0x1402cc2f0` | `0x2cb6f0` | "You can't mute yourself." literal use |
| `0x141f43f4b` | `0x1f41b4b` | "You can't mute yourself." (len 24) |
| `0x1402cc4a8` | `0x2cb8a8` | mute Vec address |
| `0x1402cc4b7` | `0x2cb8b7` | retain/remove call |
| `0x1402cc4c5` | `0x2cb8c5` | mute/unmute split |
| `0x1402cc56d` | `0x2cb96d` | "Unmuted …" literal use |
| `0x1402cc6ed` | `0x2cbaed` | "Muted …" literal use |
| `0x1402cc758` | `0x2cbb58` | settings save call (mute) |
| `0x14029cba0` | `0x2959a0` | large message-handling function |
| `0x1402a034c` | `0x29534c` | mute-list check 1 |
| `0x1402a03d0` | `0x2953d0` | mute-list check 2 |
| `0x1402a0450` | `0x295450` | mute-list check 3 |
| `0x1402a07db` | `0x2957db` | muted-message divert |
| `0x140cd2db0` | `0xcd21b0` | settings serializer/save |
| `0x140cd33ac` | `0xcd27ac` | `muted` key ↔ `settings+0x30` |
| `0x14004196f` | `0x40396f` | UI caller (mute) |
| `0x1402c7e6c` | `0x2c6e6c` | friend-list UI caller |
| `0x14118cfc0` | `0x1118c3c0` | array A command-list builder |

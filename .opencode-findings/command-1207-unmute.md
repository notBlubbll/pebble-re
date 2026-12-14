# `/unmute` - Pebble build 2026121207 (multiplayer command array A)

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(re-hashed in this session). The repo-root `Pebble.exe` is the older 2026121206 build and was
not used for addresses.

Method: read-only static analysis of the 1207 image - PE section map + `pefile`, raw byte /
string searches, and targeted Capstone disassembly of the regions that reference the command
strings and the `/mute`/`/unmute` literals. No binary, save, account, tracked file or server
was modified; no client was attached to or restarted; no Binary Ninja analysis was started.
All addresses are 1207 VAs (`image base 0x140000000`). For `.text`: file offset = VA -
`0x140000c00`; for `.rdata`: file offset = VA - `0x14002400`.

## Executive summary

`/unmute` exists in this build as a purely client-side chat command. It is one of the 13
entries of the static multiplayer command array A and is always included in the locally
intercepted command list; the dispatcher handles it in-process and no server message is
sent from it. Syntax is `/unmute <player>` - with no argument it prints a usage line,
unlike `/mute`, which with no argument lists the muted names. The shared handler first
removes the name from the in-memory mute list, and for `/unmute` then prints
"Unmuted <name>" and returns. The only player-specific gate is the self check
("You can't mute yourself.", also shown for `/unmute` of your own name), guarded by
`[app+0x39c8] != -1` and a case-insensitive compare against the local name at
`app+0x3a08`/`app+0x3a10`. No privilege, gamemode, realm or mirror gate was found on the
`/unmute` path. What muting actually suppresses afterwards is not proven: the mute list is
never read outside the handler and the `/mute` listing in this image.

## 1. Existence and syntax

### 1.1 Array A entry

Array A is stored as a concatenated string run at `Pebble.exe:0x1422182f0`
(file `0x2215ef0`) followed by a 13-entry `(ptr,len)` descriptor table at
`Pebble.exe:0x142218348` (file `0x2215f48`). Entry 11 is `/unmute`:

```
11 0x142218331 7 b'/unmute'
```

(The neighbouring entries are `10 0x14221832c 5 b'/mute'` and
`12 0x142218338 10 b'/clearchat'`.) This matches the existing inventory:

> `.opencode-findings/command-inventory-1207.md:136`:
> ```
>   `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
> ```

Array B (`/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`) starts at
`0x142218418`; it is not needed for `/unmute`.

### 1.2 Not in the help table

`/unmute` (like `/mute`) is not among the 78 built-in help entries; that table ends at
entry 77 with `/friend`:

> `.opencode-findings/command-inventory-1207.md:123`:
> ```
> 77 /friend [add|remove|accept|list] [name]             - your friends list
> ```

### 1.3 Syntax and argument handling

- `/unmute <player>` - one argument, the player name. The dispatcher splits the line with
  `sub_140025e50` (`Pebble.exe:0x140069581 call 0x140025e50`), which returns the argument
  remainder as `(ptr, len)` in `rax`/`rdx` (the same helper feeds `/tpa` at
  `0x140069533`). The handler receives `(app, name_ptr, name_len, is_mute)`:
  `Pebble.exe:0x14006c0fc: mov rcx, rsi` / `mov rdx, rax` / `call 0x1402cbfb0`.
- `/unmute` with no argument goes to the usage builder, not to a listing:
  `Pebble.exe:0x14006bff9: cmp rbx, 5` / `0x14006bffd: jne 0x14006c015` (rbx is the typed
  command length: 5 for `/mute`, 7 for `/unmute`). The usage literal begins at
  `Pebble.exe:0x141f437bf` and reads, as raw bytes,
  `04 55 73 65 20 c0 0a 20 3c 70 6c 61 79 65 72 3e 2e 00` - i.e. the packed text
  "Use … <player>." with the command name supplied as the format argument. Rendered text
  is inferred as `Use /unmute <player>.`
- The command name is matched without regard to whether the user typed a trailing space
  variant: the dispatcher compares `[rdi]` with `/unm` and `[rdi+3]` with `mute`
  (`Pebble.exe:0x14006956a-0x14006957b`), i.e. exactly the 7 bytes of `/unmute`.
- Multi-word names: the remainder of the line is passed through unchanged; how names with
  spaces are split/trimmed is UNKNOWN (see §5).

## 2. Dispatch and routing (local vs multiplayer)

### 2.1 The dispatcher arm

The `/mute` and `/unmute` arm shares one comparison:

```
0x1400694ff: b82f6d7574           mov eax, 0x74756d2f        ; "/mut"
0x140069504: 3307                 xor eax, dword ptr [rdi]
0x140069506: 0fb64f04             movzx ecx, byte ptr [rdi + 4]
0x14006950a: 83f165               xor ecx, 0x65              ; 'e'
0x14006950d: eb6a                 jmp 0x140069579
...
0x14006956a: b82f756e6d           mov eax, 0x6d6e752f        ; "/unm"
0x14006956f: 3307                 xor eax, dword ptr [rdi]
0x140069571: b96d757465           mov ecx, 0x6574756d        ; "mute"
0x140069576: 334f03               xor ecx, dword ptr [rdi + 3]
0x140069579: 09c1                 or ecx, eax
0x14006957b: 0f8580040000         jne 0x140069a01
```

`0x140069a01` is the generic fallback, which prints

```
0x140069a01: lea rdx, [rip + 0x1ed9d5a]   ; 0x141f43762
0x140069a08: mov r8d, 0x2c               ; 44
0x140069a11: call 0x14021c670
```

= "That command is unavailable in this session." (44 bytes at `0x141f43762`). So this is
not a gate - it is simply the "no command matched" branch.

### 2.2 Argument-dependent split

```
0x140069581: lea rcx, [rsp + 0x1c0]
0x140069589: call 0x140025e50
0x14006958e: test rax, rax
0x140069591: je 0x14006bff9            ; no argument
0x140069597: mov r8, rdx               ; name len
0x14006959a: cmp rbx, 5
0x14006959e: jne 0x14006c0f9          ; "/unmute" -> r9 = 0
0x1400695a4: mov ecx, 0x74756d2f      ; "/mut"
...
0x1400695b4: sete r9b                 ; r9 = 1 for "/mute"
0x1400695b8: jmp 0x14006c0fc
0x14006c0f9: xor r9d, r9d
0x14006c0fc: mov rcx, rsi
0x14006c0ff: mov rdx, rax
0x14006c102: call 0x1402cbfb0         ; handler(app, name, len, is_mute)
```

`/unmute <player>` therefore always calls `sub_1402cbfb0` with `r9 = 0` (unmute); the
`/mute` path calls it with `r9 = 1`.

### 2.3 Array A is the local-command list, not a server forward

Array A is materialized into a 13-entry list by `sub_14118cfc0`
(`Pebble.exe:0x14118cfc0`): it allocates `0xd0` bytes (`0x14118cfd2: mov ecx, 0xd0`),
copies the descriptor table (`0x14118cffb: lea rdx, [rip + 0x108b346]` = `0x142218348`,
`0x14118d002: mov r8d, 0xd0`), and conditionally appends `/visit` (if
`[app+0x3540] != 0`) and `/tp`, `/gamemode` (if `[app+0x5848] != 0`). `/mute` and
`/unmute` are in the unconditional base 13.

Call sites of that list builder: `0x14018c5b4` and `0x14018caf8`. At `0x14018c5b4` the
list is used to test whether a queued command name is known:

```
0x14018c5b4: call 0x14118cfc0
0x14018c5d9: cmp qword ptr [r15 + rbx + 8], r13
0x14018c5ea: call 0x141e7ed58          ; memcmp(name, entry, len)
0x14018c5f3: mov dil, 1                ; found
...
0x14018c62e: test dil, dil
0x14018c631: je 0x14018c538            ; not in list -> return empty result
```

`0x14018c538` zeroes the result struct and returns. The exact caller semantics (whether
"not in list" means "forward the raw line to the server") were not traced; the structure
is consistent with a local-interception filter, and the dispatcher in §2.1 independently
handles `/mute`/`/unmute` locally.

Corroboration from the older build's decompilation (addresses shifted, same logic):

> `_re/decompiled/sub_140067560__140067560.c:622`:
> ```
>                     if (((zx.d(rdi_2[4]) ^ 0x65) | (0x74756d2f ^ *rdi_2)) != 0)
>                         goto label_140068f7b
> ```

> `_re/decompiled/sub_140067560__140067560.c:633`:
> ```
>                     if (rbx_1 != 5 || ((zx.d(rdi_2[4]) ^ 0x65) | (0x74756d2f ^ *rdi_2)) != 0 || *(result_2 + 0xd608) == 0)
> ```

This is also consistent with `docs/CHAT_RESEARCH.md` on client-side interception:

> `docs/CHAT_RESEARCH.md:20-21`:
> ```
> expose private intent and is not a privacy-preserving solution. The tested
> client intercepted slash commands locally; server-side `/global`, `/world` and
> ```

## 3. Gates

All branch addresses below are in `sub_1402cbfb0` (`Pebble.exe:0x1402cbfb0`) unless stated.

### 3.1 Self gate - "You can't mute yourself." (applies to `/unmute` too)

The check runs before the mute/unmute split, so unmuting your own name also prints the
same message.

```
0x1402cc18a: 83bec8390000ff       cmp dword ptr [rsi + 0x39c8], -1
0x1402cc191: 756a                 jne 0x1402cc1fd          ; only check when != -1
0x1402cc193: e995000000           jmp 0x1402cc22d
...
0x1402cc1fd: 4839be103a0000       cmp qword ptr [rsi + 0x3a10], rdi   ; own name len
0x1402cc204: 7527                 jne 0x1402cc22d
0x1402cc206: 488b8e083a0000       mov rcx, qword ptr [rsi + 0x3a08]   ; own name ptr
0x1402cc20d: 4883ff0f             cmp rdi, 0xf
0x1402cc211: 0f8688000000         jbe 0x1402cc29f
0x1402cc220: e8fb6ed3ff           call 0x140003120          ; ASCII case-insensitive eq
0x1402cc225: 84c0                 test al, al
0x1402cc227: 0f85c3000000         jne 0x1402cc2f0
0x1402cc2f0: 488d15547cc701       lea rdx, [rip + 0x1c77c54] ; 0x141f43f4b
0x1402cc2f7: 41b818000000         mov r8d, 0x18              ; 24
0x1402cc300: e86b03f5ff           call 0x14021c670
```

`0x141f43f4b` + 24 bytes = "You can't mute yourself." The compare is case-insensitive
(uppercase folding), the same helper used for the player-list lookup at
`0x1402cc070-0x1402cc0ac`.

Meaning of the guard fields: `[app+0x39c8]` is a dword with a `-1` sentinel (session/player
identity); `[app+0x3a08]`/`[app+0x3a10]` are the local player's name ptr/len. The identity is
inferred from the fact that comparing the typed name against it produces the "yourself"
message; the exact field name is UNKNOWN.

### 3.2 No-argument `/mute` listing gate

`/mute` with no argument lists the muted names only when the mute list is non-empty:

```
0x14006cabf: 4c8b8678d70000       mov r8, qword ptr [rsi + 0xd778]
0x14006cac6: 4d85c0               test r8, r8
0x14006cac9: 0f8446f5ffff         je 0x14006c015           ; empty -> usage
```

`/unmute` never reaches this block (length check at `0x14006bff9`).

### 3.3 Privilege / gamemode / realm / mirror gates

None found on the `/mute`/`/unmute` path. The dispatcher arm at
`0x1400694ff-0x1400695b8` is a plain string match followed directly by the handler call;
there is no op/privilege check, no gamemode check, no realm/mirror check, and the handler
`sub_1402cbfb0` only touches local structures. The operator help lines in the inventory
(`/tp`, `/gamemode`, `/op`, `/kick`, `/ban`, `/time`, `/weather`) do not include mute.
Array A list construction (§2.3) includes `/mute`/`/unmute` unconditionally (only `/visit`,
`/tp`, `/gamemode` are capability-conditional).

The only adjacent generic mechanics not verified for `/unmute` are global chat-input
conditions (e.g. the spectator notice "You are spectating, unseen: /gamemode 0 to chat."
at `0x141f41128`); whether they block slash commands is UNKNOWN.

### 3.4 Self-check bypass when identity is not set

When `[app+0x39c8] == -1`, the self check is skipped (`0x1402cc191` does not jump, then
`0x1402cc193` jumps over the name compare). So with no local identity, your own name can
be muted/unmuted.

## 4. Observable effects

`sub_1402cbfb0` mutates only in-memory client state and prints chat feedback. Verified
call targets are allocator (`0x1413541a0`, `0x1413541b0`, `0x141e05270`), formatting
(`0x141e5d5e0`), chat feedback (`0x14021c670`), Vec helpers (`0x1403540a0`,
`0x140362a70`, `0x1403569d0`), a UI refresh (`0x140cd2db0`) and `memcpy`/compare
(`0x141e7ed60`, `0x140003120`); no network/send routine was observed in the handler.

### 4.1 Common first step (both `/mute` and `/unmute`)

```
0x1402cc4a8: 4c8da668d70000       lea r12, [rsi + 0xd768]
0x1402cc4b7: e8e47b0800           call 0x1403540a0     ; Vec::retain/remove by name
```

`sub_1403540a0` scans a Vec (capacity `[x]`, ptr `[x+8]`, len `[x+0x10]`, 24-byte entries),
frees a matching entry and compacts the Vec (`0x14035418d: mov qword ptr [rsi + 0x10], r15`).
So the name is removed from the mute list at `app+0xd768` on both commands.

### 4.2 `/unmute <name>`

```
0x1402cc4c3: 84db                 test bl, bl
0x1402cc4c5: 0f848c000000         je 0x1402cc557
...
0x1402cc56d: 488d159e79c701       lea rdx, [rip + 0x1c7799e] ; 0x141f43f12
0x1402cc598: e8d300f5ff           call 0x14021c670
0x1402cc5d8: e8d367a000           call 0x140cd2db0     ; UI refresh (app+0xd738)
0x1402cc5f7: e961010000           jmp 0x1402cc75d      ; return
```

Literal bytes at `0x141f43f12`: `08 55 6e 6d 75 74 65 64 20 c0 01 2e 00` - a packed
piece: length byte `0x08`, "Unmuted ", style token `c0 01`, ".". The name argument is
supplied by the format machinery, so the rendered line is inferred as `Unmuted <name>.`
(exact packed-string rendering UNKNOWN). Unlike `/mute`, `/unmute` does not remove the
name from the `0x55d0` collection and does not delete chat-log entries.

### 4.3 `/mute <name>`

```
0x1402cc4cb: 488b9e78d70000       mov rbx, qword ptr [rsi + 0xd778]  ; len
0x1402cc4e3: 488b8670d70000       mov rax, qword ptr [rsi + 0xd770]  ; ptr
0x1402cc4ee: 48893cc8             mov qword ptr [rax + rcx*8], rdi
0x1402cc4f2: 4c8974c808           mov qword ptr [rax + rcx*8 + 8], r14
0x1402cc4f7: 48897cc810           mov qword ptr [rax + rcx*8 + 0x10], rdi
0x1402cc4fc: 48ffc3               inc rbx
0x1402cc4ff: 48899e78d70000       mov qword ptr [rsi + 0xd778], rbx
...
0x1402cc6b2: 488d8ed0550000       lea rcx, [rsi + 0x55d0]
0x1402cc6c1: e8aa630900           call 0x140362a70     ; remove name from Vec at 0x55d0
0x1402cc6d0: 488d8ed0dd0000       lea rcx, [rsi + 0xddd0]
0x1402cc6d7: e8f4a20800           call 0x1403569d0     ; remove player's chat-log lines
0x1402cc6ed: 488d152b78c701       lea rdx, [rip + 0x1c7782b] ; 0x141f43f1f
0x1402cc718: e853fff4ff           call 0x14021c670
```

- The mute Vec at `app+0xd768` (ptr `0xd770`, len `0xd778`) receives the name record.
- `sub_140362a70` removes matching 0x50-byte entries from the Vec at `app+0x55d0`
  (`0x140362a70: mov r14, [rcx + 0x10]` … `0x140362bd0` compaction). What that collection
  is has not been established.
- `sub_1403569d0` removes matching entries from the Vec at `app+0xddd0` (0xb8-byte
  entries; name at `[entry+0x88]`/`[entry+0x90]`, filtered by `[entry+0x68] != -1` and
  `[entry+0x99] == 1`, e.g. `0x140356a34: cmp qword ptr [r14 + 0x90], rdi` /
  `0x140356a4d: call 0x1403532f0`), i.e. the muted player's existing chat lines are
  deleted from the chat log.
- Literal bytes at `0x141f43f1f`:
  `06 4d 75 74 65 64 20 c0 0a 2e 20 2f 75 6e 6d 75 74 65 20 c8 00 00 14 20 74 6f 20 68 65 61 72 20 74 68 65 6d 20 61 67 61 69 6e 2e 00`
  - packed "Muted ", style token, ". /unmute ", token, " to hear them again.". Inferred
  rendering: `Muted <name>. /unmute <name> to hear them again.`

### 4.4 `/mute` with no argument

When the mute Vec is non-empty (§3.2), the list is formatted and printed:

```
0x14006cacf: 488b9670d70000       mov rdx, qword ptr [rsi + 0xd770]
0x14006cb2e: 488d15596ced01       lea rdx, [rip + 0x1ed6c59] ; 0x141f4378e
0x14006cb42: e8990adf01           call 0x141e5d5e0
0x14006cb6a: e801fb1a00           call 0x14021c670
```

Literal at `0x141f4378e`:
`07 4d 75 74 65 64 3a 20 c0 26 2e 20 2f 75 6e 6d 75 74 65 20 3c 70 6c 61 79 65 72 3e 20 74 6f 20 68 65 61 72 20 74 68 65 6d 20 61 67 61 69 6e 2e 00`
- inferred: `Muted: <names>. /unmute <player> to hear them again.`

### 4.5 Friend UI labels

The social UI pool contains the labels `Friend`, `Mute`, `Unmute`, `You`:

> `.opencode-findings/friend-system-1207.md:134`:
> ```
> - `0x141f43e04`: `FriendFriendMuteUnmuteYou`
> ```

These are UI labels; they do not prove the menu action uses the `/mute` command.

## 5. Unknowns

1. **Does muting suppress future chat?** The mute Vec at `0xd768` is only read by the
   handler itself and by the no-arg `/mute` listing (`0x14006cacf`); a full `.text`
   displacement scan found no other reader. Either suppression is implemented indirectly
   through the `0x55d0`/`0xddd0` removals, or this build only hides existing lines. A
   runtime test (mute a second client, have it speak) would settle it.
2. **What `app+0x55d0` is.** A Vec of 0x50-byte player-shaped records (name at
   +0x40/+0x48) that the name is removed from on mute (`sub_140362a70`). Resolve by
   tracing its insert sites (`0x14003e0b6`, `0x140042460`, `0x14029efec`) or with a fresh
   Binary Ninja cross-reference pass.
3. **Meaning of `[app+0x39c8]`** (dword, `-1` sentinel) - inferred local player/session id.
4. **Persistence.** No file or network access was observed in the handler, so the mute
   list appears session-only; a restart test would confirm.
5. **Exact rendering** of the packed message literals (length/style byte encoding) and
   how multi-word player names are split by `sub_140025e50`.
6. **The `0x14018c...` consumer** of the array A command list: local interception versus
   autocomplete was not fully traced.

## 6. Confidence table

| Claim | Status |
|---|---|
| `/unmute` exists in 1207, array A entry 11 (ptr 0x142218331, len 7) | verified (descriptor table) |
| Dispatcher matches `/mute` and `/unmute` in one arm and calls `sub_1402cbfb0` | verified (0x1400694ff-0x1400695b8) |
| `/unmute` with no args prints usage; `/mute` with no args lists muted names | verified (0x14006bff9, 0x14006cabf) |
| Handler removes the name from the mute Vec on both commands | verified (0x1402cc4b7 + sub_1403540a0) |
| `/mute` also purges the name from 0x55d0 and chat log 0xddd0 | verified (calls at 0x1402cc6c1, 0x1402cc6d7) |
| Self-mute message also applies to `/unmute` of your own name | verified (check precedes the is_mute split) |
| No privilege/gamemode/realm/mirror gate on this path | verified as far as static control flow shows |
| No server packet is sent by the handler | verified (no network call target in handler) |
| Array A is the local-command list | verified for list construction; consumer semantics inferred |
| Future chat suppression by the mute list | unknown (no reader found) |
| Persistence of the mute list | unknown (no I/O observed) |

## 7. Address index (1207)

| VA | file offset | what |
|---|---|---|
| `0x1422182f0` | `0x2215ef0` | array A strings |
| `0x142218348` | `0x2215f48` | array A 13-entry descriptor table |
| `0x142218331` | `0x2215f31` | `/unmute` string (len 7) |
| `0x1400694ff` | `0x688ff` | `/mute` compare |
| `0x14006956a` | `0x6896a` | `/unmute` compare |
| `0x140069a01` | `0x68e01` | "That command is unavailable in this session." fallback |
| `0x14006bff9` | `0x6b3f9` | no-arg length check |
| `0x14006c015` | `0x6b415` | usage builder |
| `0x14006cabf` | `0x6bebf` | no-arg `/mute` listing |
| `0x1402cbfb0` | `0x2cb3b0` | mute/unmute handler |
| `0x1402cc18a` | `0x2cb58a` | self-check identity gate |
| `0x1402cc2f0` | `0x2cb6f0` | "You can't mute yourself." |
| `0x1402cc4b7` | `0x2cb8b7` | mute-list removal |
| `0x1402cc56d` | `0x2cb96d` | "Unmuted …" literal use |
| `0x1402cc6ed` | `0x2cbaed` | "Muted …" literal use |
| `0x14118cfc0` | `0x1118c3c0` | builds the local command list from array A |
| `0x14018c5b4` | `0x18b9b4` | membership test caller |

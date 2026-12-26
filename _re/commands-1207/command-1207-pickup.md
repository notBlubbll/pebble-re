# `/pickup <heart|star> [n]` — Pebble 1207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`
(the repo-root `Pebble.exe` is the older 2026121206 build and was NOT used).

Method: read-only static analysis. Reused the existing inventory
(`.opencode-findings/command-inventory-1207.md`), docs and `_re/decompiled` dumps; the 1207
image was disassembled with capstone from raw file bytes and the existing PE section map.
No binary, save, account, server or tracked file was modified; no client was attached or
restarted; no fresh Binary Ninja analysis was started (no bn server was running).
File offsets are hex; `VA` = 1207 image virtual address (image base `0x140000000`).

## Executive summary

`/pickup` is a real, built-in **local** command in 1207. The help table entry 37 is
`/pickup <heart|star> [n]` ("lay hearts or mana stars (what a kill leaves) in front of
you"), the dispatcher matches the name `pickup` in its length-6 bucket and jumps to the arm
at `0x14006CA2A`. The arm accepts `heart`, `hearts`, `star`, `stars` and the undocumented
alias `mana`; `[n]` is an integer, defaults to 1, is clamped to 1..16 (0 and parse errors
become 1, values >16 become 16). Bad arguments only print
`§cUsage: /pickup <heart|star> [n]` back to chat. No privilege, gamemode, realm, mirror or
owner check exists inside the arm; the only gate is "at least one argument". The effect is
to spawn `n` pickup entities of kind heart (0) or star/mana (1) in a line in front of the
player (spacing constant 0.5, about 3 blocks ahead), written into the client's pickup Vec
and handled by the pickup update code that keys on the names `pickup_heart`/`pickup_star`.
`pickup` is not among the 23 names in the two static multiplayer command arrays, so it is
not routed to the server command path. Unknown: whether an outer session/realm gate blocks
it in some modes, whether a collected pickup heals/restores mana, case sensitivity, and
whether the 1206 build behaves the same.

## 1. Existence and help entry

Help descriptor row 74/75 (entry index 37) in the built-in help table at file offset
`0x1F370B0` points to `0x141F38979` (len 24) and `0x141F38991` (len 61). The bytes at
`Pebble.exe@0x1F36579` are:

```
2F 70 69 63 6B 75 70 20 3C 68 65 61 72 74 7C 73 74 61 72 3E 20 5B 6E 5D
/pickup <heart|star> [n]
```

followed at `0x1F36591` by:

```
6C 61 79 20 68 65 61 72 74 73 20 6F 72 20 6D 61 6E 61 20 73 74 61 72 73 20 28 77 68 61 74 20 61 20 6B 69 6C 6C 20 6C 65 61 76 65 73 29 20 69 6E 20 66 72 6F 6E 74 20 6F 66 20 79 6F 75
lay hearts or mana stars (what a kill leaves) in front of you
```

This matches the prior inventory, `.opencode-findings/command-inventory-1207.md:83`:
`37 /pickup <heart|star> [n] - lay hearts or mana stars (what a kill leaves) in front of you`.

A separate usage/feedback literal exists at `Pebble.exe@0x1F34FDA` (VA `0x141F373DA`):

```
C2 A7 63 55 73 61 67 65 3A 20 2F 70 69 63 6B 75 70 20 3C 68 65 61 72 74 7C 73 74 61 72 3E 20 5B 6E 5D
§cUsage: /pickup <heart|star> [n]
```

immediately followed by `0A C2 A7 37 45 78 74 72 61 3A 20 ...` = `\n§7Extra: ... hearts, ... mana stars.`
(the `Extra:` tail is NOT referenced by the `/pickup` arm; the arm passes length `0x22` = 34,
which covers exactly `§cUsage: /pickup <heart|star> [n]`).

## 2. Name match in the dispatcher

The name is matched in the local dispatcher function `0x1400685E0`-`0x140073D0D` (PE
`.pdata` function range). The dispatcher indexes a 12-entry relative jump table at
`0x141F1BA3C` by command-name length (`0x14006A00F: movsxd rax, dword ptr [rcx + rax*4]`,
`0x14006A016: jmp rax`); entry for length 6 is `0x14006AAF0`. Inside that chain:

```
0x14006AB61: mov        eax, 0x6b636970        ; "pick"
0x14006AB66: xor        eax, dword ptr [r14]
0x14006AB69: movzx      ecx, word ptr [r14 + 4]
0x14006AB6E: xor        ecx, 0x7075            ; "up"
0x14006AB74: or         ecx, eax
0x14006AB76: je         0x14006ca2a
```

Raw bytes at `Pebble.exe@0x69F61`: `B8 70 69 63 6B ... 81 F1 75 70 00 00 ... 0F 84 AE 1E 00 00`.
Note the compare checks only the 6 bytes; no explicit length compare is emitted at this
site (length bucket already guarantees 6).

The same name also appears in a compact command-name run at `Pebble.exe@0x1F346F0`:
`68 65 6C 70 3F 68 65 61 6C 70 69 63 6B 75 70 63 ...` = `help?healpickupchests...`.
Its purpose (suggestion list / alias table) is UNKNOWN and not needed for this arm.

## 3. Syntax and argument handling (arm at 0x14006CA2A)

Arm entry and usage gate:

```
0x14006CA2A: mov        r8d, 0x22
0x14006CA30: lea        rdx, [rip + 0x1eca9a3]   ; -> VA 0x141F373DA  (§cUsage: /pickup ...)
0x14006CA37: cmp        qword ptr [rsp + 0x40], 0    ; argc == 0 ?
0x14006CA3D: je         0x14006c2c8                  ; -> print usage
```

`[rsp + 0x40]` is the argument count (set from `r8` at `0x14006A6BB: mov qword ptr [rsp + 0x40], r8`).
Then the first argument is dispatched on its length (`rax` = arg ptr, `rcx` = arg len,
`0x14006CA43: mov rax, qword ptr [rdi + 0x10]`, `0x14006CA47: mov rcx, qword ptr [rdi + 0x18]`):

```
0x14006CA4B: cmp        rcx, 4
0x14006CA4F: je         0x14006dfb2      ; "star" / "mana"
0x14006CA55: cmp        rcx, 6
0x14006CA59: je         0x14006df96      ; "hearts"
0x14006CA5F: cmp        rcx, 5
0x14006CA63: jne        0x14006c2c8      ; anything else -> usage
0x14006CA69: mov        ecx, 0x72616568  ; "hear"
0x14006CA70: movzx      r8d, byte ptr [rax + 4]
0x14006CA75: xor        r8d, 0x74        ; 't'
0x14006CA7C: je         0x14006dfae      ; "heart" -> bl = 0
0x14006CA82: mov        ecx, 0x72617473  ; "star"
0x14006CA8D: xor        eax, 0x73        ; 's'
0x14006CA9E: mov        bl, 1            ; "stars" -> bl = 1
```

Length-6 path (`0x14006DF96`): `mov ecx, 0x72616568` / `movzx eax, word ptr [rax + 4]` /
`xor eax, 0x7374` ("ts") → `hearts`, then `0x14006DFAE: xor ebx, ebx` (heart kind 0).

Length-4 path (`0x14006DFB2`):

```
0x14006DFB2: mov        bl, 1
0x14006DFB4: cmp        dword ptr [rax], 0x72617473   ; "star"
0x14006DFBA: je         0x14006dfc8
0x14006DFBC: cmp        dword ptr [rax], 0x616e616d   ; "mana"
0x14006DFC2: jne        0x14006c2c8                  ; else usage
```

So the accepted first tokens are: `heart`, `hearts`, `star`, `stars`, `mana`
(`mana` is an undocumented alias for `star`; `bl` = 0 for heart, 1 for star/mana;
`bl` is later passed as the spawn kind, `0x14006E985: mov edx, ebx`).

`[n]` handling at `0x14006DFC8`:

```
0x14006DFCB: mov        esi, 1                          ; default count
0x14006DFD0: cmp        qword ptr [rsp + 0x40], 1
0x14006DFD6: je         0x14006dffe                      ; only one arg -> n = 1
0x14006DFD8: mov        rcx, qword ptr [rdi + 0x20]      ; arg2 ptr
0x14006DFDC: mov        rdx, qword ptr [rdi + 0x28]      ; arg2 len
0x14006DFE0: call       0x1400290d0                      ; integer parser
0x14006DFE5: test       al, 1
0x14006DFE7: je         0x14006dffe                      ; parse failure -> n = 1
0x14006DFE9: cmp        edx, 0x10
0x14006DFEC: mov        eax, 0x10
0x14006DFF1: cmovb      eax, edx                        ; min(n, 16)
0x14006DFF4: test       edx, edx
0x14006DFF6: mov        esi, 1
0x14006DFFB: cmovne     esi, eax                        ; n == 0 -> 1, else min(n,16)
```

The parser at `0x1400290D0` accepts an optional sign
(`0x1400290E7: cmp r9d, 0x2b` / `0x1400290F1: cmp r9d, 0x2d`, `+`/`-`) and decimal digits,
returning the value in `edx`. Because the clamp uses an unsigned compare (`cmovb`), a
negative value such as `-1` is treated as a huge unsigned number and becomes 16
(inferred directly from the instructions; no runtime test was performed).

## 4. Dispatch and local-vs-multiplayer routing

- The arm lives inside the local dispatcher `0x1400685E0`-`0x140073D0D`; the name match is
  in the length-6 bucket of the jump table at `0x141F1BA3C` (entry 6 = `0x14006AAF0`).
- `/pickup` is NOT one of the 23 names in the two static multiplayer/chat command arrays
  (`Pebble.exe@0x2215EF0` / VA `0x1422182F0` and `@0x2216018` / VA `0x142218418`), which
  contain `help, leaderboard, friends, home, list, realm, msg, r, tpa, tpaccept, mute,
  unmute, clearchat` and `visit, tp, gamemode, op, deop, kick, ban, unban, time, weather`.
- The dispatcher reads session flags before deciding whether a command may go to the
  server path:

```
0x140068B9A: movzx      ecx, byte ptr [rdx + 0x5ec8]
0x140068BA1: cmp        cl, 1
0x140068BA4: jne        0x140068bed
0x140068BA6: cmp        byte ptr [rdx + 0x5eca], 0
0x140068BAD: je         0x140068bed
```

  and then matches a fixed set of server commands, e.g. `/tp`:

```
0x140068C0F: movzx      ecx, word ptr [rdi]
0x140068C12: xor        ecx, 0x742f        ; "/t"
0x140068C18: movzx      edx, byte ptr [rdi + 2]
0x140068C1C: xor        edx, 0x70          ; 'p'
```

  Further compares in the same block cover `/op`, `/gm`, `/ban`, `/kick`, `/deop`,
  `/unban`, `/gamemode`, `/visit`; anything not matched falls through to
  `0x140068D83`, which continues the local/other handling. The exact meaning of the bytes
  `client+0x5ec8`/`client+0x5eca` (likely session/multiplayer state) is UNKNOWN, but
  `/pickup` is not in the server set, so it is handled by the local arm above.
- Supporting documentation, `docs/CHAT_RESEARCH.md:19-21`:
  `the tested client intercepted slash commands locally; server-side /global, /world and /friends are not established workarounds for that client.`

## 5. Gates

Inside the `/pickup` arm (`0x14006CA2A`-`0x14006E995`) the only gates are:

1. At least one argument (`0x14006CA37: cmp qword ptr [rsp + 0x40], 0` / `0x14006CA3D: je 0x14006c2c8`).
2. The first argument must be one of the accepted tokens (see §3); otherwise the same usage path.

No check of privilege/owner, gamemode, realm, mirror item/capability, spectator or
multiplayer state exists in the arm (no read of `client+0x3790` owner/test byte,
`client+0x3bc0` mirror byte, or `client+0x39c8` realm field between the arm entry and the
spawn loop). For contrast, a nearby command in the same dispatcher does have a mirror gate,
`/visit`:

```
0x14006A08C: cmp        byte ptr [rsi + 0x3bc0], 0
0x14006A093: je         0x140069a01
```

Other dispatcher-level gates exist for other commands (e.g. the test-realm notice at
`0x140069478: lea rdx, [rip + 0x1eda564]` → "That command is unavailable in the connected
test realm. /test returns you to your previous realm."). Whether any such outer gate can
apply to `/pickup` in some session state is UNKNOWN (the full dispatcher routing was not
exhaustively traced).

## 6. Observable effects

(a) Bad arguments: the usage literal is sent through the chat/message sink:

```
0x14006C2C8: mov        rcx, rsi
0x14006C2CB: call       0x14021c670
```

(`0x14021c670` is the same message sink used for other command feedback with rdx = text
ptr, r8 = length.)

(b) Valid arguments: the arm reads the player position and view angles, computes a forward
direction and spawns the pickups:

```
0x14006DFFE: movss      xmm0, dword ptr [r15 + 0xe64c]   ; view angle 1
0x14006E007: movss      xmm6, dword ptr [r15 + 0xe650]   ; view angle 2
0x14006E020: call       0x141e7eb80                      ; sin/cos helper
...
0x14006E936: movss      xmm1, dword ptr [r15 + 0xe630]   ; player Y
0x14006E954: movsd      xmm1, qword ptr [r15 + 0xe628]   ; player X/Z pair
```

Constants used (read from `.rdata`): `0x141F1B880` = `0.5` (line spacing),
`0x141F1B8EC` = `3.0` (forward offset), `0x141F1B8F0` = `-0.5` (kind offset added to the
kind index). The spawn loop:

```
0x14006E8B5: addss      xmm6, dword ptr [rip + 0x1ead033]  ; + (-0.5)
0x14006E8C9: mulss      xmm8, dword ptr [rip + 0x1eacfae]  ; * 0.5
0x14006E8EA: mulss      xmm9, xmm1                          ; * 3.0
0x14006E985: mov        edx, ebx                            ; kind 0 heart / 1 star
0x14006E98A: call       0x140f82c70
0x14006E991: cmp        esi, ebp
0x14006E993: jne        0x14006e921
```

So exactly `n` entries are spawned, centred on the player's facing line
(`(i - (n-1)/2) * 0.5`), 3 blocks ahead, at the player's Y, each shifted by `kind - 0.5`.

(c) The spawn routine `0x140F82C70` appends to the client pickup Vec
(`[rcx+8]` data, `[rcx+0x10]` len, stride `0x34`):

```
0x140F82C7D: mov        ebp, dword ptr [rcx + 0x18]
0x140F82D3C: mov        byte ptr [rax + rcx + 0x30], bl   ; kind 0/1
0x140F82D34: mov        dword ptr [rax + rcx + 0x2c], 0x3e99999a   ; 0.3f
```

plus a random phase float at `+0x28` (derived from the entry counter hash) and `+0x24` = 0.

(d) These are the pickup entries whose names are `pickup_heart`/`pickup_star` in the
pickup update code `0x140F82370` (same `0x34`-byte stride, `0x140F823F2: imul r13, rax, 0x34`):

```
0x140F82497: movabs     rbp, 0x685f70756b636970   ; "pickup_h"
0x140F824A8: xor        r10, 0x74726165           ; "eart"
0x140F82534: lea        rdx, [rip + 0x12391f1]    ; "pickup_star" (len 0xb)
```

The exact consequence of collecting a spawned pickup (e.g. how much health/mana is
restored) was not traced; see §7.

## 7. Unknowns

- **Outer gates**: no privilege/gamemode/realm/mirror check exists in the arm, but the
  dispatcher has session-flag and test-realm gates for other commands; whether any can
  block `/pickup` in a given mode was not exhaustively traced. Resolve by runtime testing
  in each mode or by tracing the full routing from the chat entry point.
- **Collection effect**: that the spawned entries are collected and what they restore
  (health / mana amounts) is unverified; the heal/mana code path was not traced.
  Resolve with a runtime test or by tracing the collision/collect code.
- **Case sensitivity**: one dispatcher path lowercases the command string
  (`0x140068940`-`0x140068A31` SSE lowercase loop) while the direct path at `0x140069E7E`
  appears not to; whether `/PICKUP` works is UNKNOWN.
- **Negative / zero n**: clamp behavior for negative n is inferred from the unsigned
  compare, not observed at runtime.
- **Server-side equivalent**: no server `/pickup` was investigated; `docs/LOCAL_SERVER.md`
  discusses item pickup protocol, not this command.
- **Other builds**: the 1206 repo-root binary was not compared; whether this command is
  new or unchanged in 1206 is UNKNOWN.

## 8. Address index (1207)

| item | file offset | VA |
|---|---|---|
| help syntax `/pickup <heart|star> [n]` | `0x1F36579` | `0x141F38979` |
| help description | `0x1F36591` | `0x141F38991` |
| usage literal `§cUsage: /pickup ...` | `0x1F34FDA` | `0x141F373DA` |
| name match `pick`/`up` | `0x69F61` | `0x14006AB61` |
| arm entry | `0x6BE2A` | `0x14006CA2A` |
| argc gate | `0x6BE37` | `0x14006CA37` |
| arg length dispatch (4/6/5) | `0x6BE4B` | `0x14006CA4B` |
| heart / star compare | `0x6BE69` | `0x14006CA69` |
| hearts compare | `0x6D396` | `0x14006DF96` |
| star / mana compare | `0x6D3B2` | `0x14006DFB2` |
| count default/clamp | `0x6D3CB` | `0x14006DFCB` |
| direction computation | `0x6D3FE` | `0x14006DFFE` |
| spawn loop | `0x6DCAB` | `0x14006E8AB` |
| spawn call `0x140f82c70` | `0x6DD8A` | `0x14006E98A` |
| usage error sink | `0x6B6C8` | `0x14006C2C8` |
| spawn routine | `0xF82070` | `0x140F82C70` |
| pickup update name compares | `0xF81A97` | `0x140F82497` |
| length jump table | `0x1F1963C` | `0x141F1BA3C` |

# `/heal` - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`, 40,893,440 bytes.
The repo-root `Pebble.exe` is the older 2026121206 build
(`.opencode-findings/command-inventory-1207.md:5-6`: "hash re-checked in this session). The `Pebble.exe` in the repo root is the older / 2026121206 build; every address below is for the installed 1207 image.").

Method: read-only static analysis with capstone 5.0.7 + pefile over targeted VA windows of the installed 1207 image (`.text` maps file offset `fo` to VA `0x140000000 + (fo - 0x400) + 0x1000`). No Binary Ninja analysis was started, no client was attached to or restarted, nothing was modified. Addresses below are `file offset / VA` for 1207.

## Executive summary

- `/heal` **exists** as a client-side chat command: a 4-letter token `heal` (help entry 33, "full health"). It is dispatched through the general command chain's length table (`len 4 -> 0x14006a694`) and matched by `cmp dword ptr [r14], 0x6c616568` at `0x14006a76e`, which jumps to the handler at `0x14006fe97`.
- The handler takes **no arguments** and has **no gate of its own**: it calls `sub_1400c61d0` (max-health computation), stores the result into the local health field `client+0xe67c`, and prints `§aHealed.` (`0x141f37448`, length 10) through the local chat printer `0x14021c670`. No network send call is present in the arm.
- **Max health formula** (from `sub_1400c61d0`): `max(2, 20 + bonus_health + min(equipment_total, 16))` where `bonus_health = client+0xede4` (capped at 20 by the `/bonus`-style handler) and `equipment_total` is the sum of a stat from the block computed over `client+0x6ea8` and a stat from the block computed over `client+0x6d50`/`client+0x8660`.
- **Routing:** the arm is client-local and is the *same* code in both routing paths. If the realm-key Option at `client+0x39c8` is None, the dispatcher jumps straight to the general chain (`0x140068811 -> 0x140069e7e`). If a realm key exists, it first passes the `client+0x5ec8` multiplayer interception, then gates on `client+0xee10 != 0` and `0x1411b0390(client+0x680)`, then a command deny-list `0x1411e3780` - `/heal` is **allowed by default** there (the len-4 arm only special-cases `/dim`, `/tpa`, `/msg`, `/new`).
- In the branch where `client+0xee10 == 0` (or the `0x1411b0390` precondition fails), `/heal` is **not reachable**: the len-4 special list only handles `/top`, `/msg`, `/tpa`, everything else prints `That command is unavailable in this session.` (`0x141f43762`).
- No gamemode, mirror or realm-specific check was found for `/heal`.
- **UNKNOWN:** exact meaning of the `0xee10` / `0x5ec8` state bytes; case sensitivity of the token; whether a multiplayer server later overwrites the locally set health.

## 1. Existence and syntax

Help-table entry (authoritative local command list), `.opencode-findings/command-inventory-1207.md:79`:
"33 /heal                                                - full health" (exact text; the long space run is elided here as `…`: `33 /heal … - full health`).

Dispatch is by the **length of the first word** at `0x140069ff2`, after the leading `/` is stripped and the input is split into words (`0x140069f46` `lea rdx, [rcx + 1]`; `0x140069fad` `call 0x1403cade0`; `0x140069fdd` `call 0x141e59b20`):

```
0x140069fea  498d45ff             lea rax, [r13 - 1]
0x140069fee  4883f80b             cmp rax, 0xb
0x140069ff2  0f8741100000         ja 0x14006b039
0x140069ff8  4c8d45ff             lea r8, [rbp - 1]
0x140069ffc  488d5710             lea rdx, [rdi + 0x10]
0x14006a000  4c8bb42400040000     mov r14, qword ptr [rsp + 0x400]
0x14006a008  488d0d2d1aeb01       lea rcx, [rip + 0x1eb1a2d]
0x14006a00f  48630481             movsxd rax, dword ptr [rcx + rax*4]
0x14006a013  4801c8               add rax, rcx
0x14006a016  ffe0                 jmp rax
```

The table base is `0x14006a00f + 0x1eb1a2d = 0x141f1ba3c` (index `len-1`). Decoded entries: `len 1 -> 0x14006a018`, `len 2 -> 0x14006aaa5`, `len 3 -> 0x14006a4d4`, **`len 4 -> 0x14006a694`**, `len 5 -> 0x14006a108`, ..., `len 12 -> 0x14006a0d0`.

The `len 4` chain starts at `0x14006a694` and compares 4-byte dwords in order (`help`, `ctab`, `time`, `give`, `loot`, `mats`, `wear`, `boat`, `trim`, `back`, `kill`, `echo`, `goto`, `hurt`, ...). The `/heal` compare:

```
0x14006a76e  41813e6865616c       cmp dword ptr [r14], 0x6c616568
0x14006a775  je 0x14006fe97
```

`0x6c616568` little-endian is `h e a l` ("heal"). Because the length table already guarantees the token is exactly 4 bytes, there is no prefix aliasing (e.g. `help` differs in the 4th byte).

Arguments: the dispatcher computes the argument count and pointer (`0x140069ff8 lea r8, [rbp - 1]`, `0x140069ffc lea rdx, [rdi + 0x10]`) but the `/heal` arm never reads `r8`/`rdx`, so `/heal <anything>` is expected to behave as `/heal` - statically inferred, not run. There is no `§cUsage: /heal` string anywhere.

Case sensitivity: a lowercased copy of the input is built in the dispatcher (`0x140068940` SIMD fold, `paddb` with the 0x20 case mask), but the general chain splits the original trimmed input (`0x140069f50`-`0x140069fad` from `[rsp+0x410]`/`[rsp+0x418]`, the result of `0x140deefd0`, a UTF-8 width validator with no case folding). Whether `/HEAL` works is therefore **UNKNOWN** - resolve by sending `/HEAL` at runtime.

## 2. Local vs multiplayer routing

`/heal` is not one of the multiplayer command names. The two static arrays contain 23 names
(`.opencode-findings/command-inventory-1207.md:136`: "  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`" and
`command-inventory-1207.md:138`: "  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`"; union at lines 140-142). `heal` is absent.

There is exactly one `/heal` dispatch site in `.text` (byte scan for `68 65 61 6c`: one command compare at `0x14006a76e`; the other hits are unrelated instruction immediates).

### 2.1 Path A - no realm key (direct chain)

At the top of the chat handler (`0x1400685e0`):

```
0x14006880a  83bec8390000ff       cmp dword ptr [rsi + 0x39c8], -1
0x140068811  0f8467160000         je 0x140069e7e
```

`0x39c8` is the discriminant of a realm-key Option (the key string is at `+0x39d8`/`+0x39e0`; the same structure is checked against the 15-byte prefix `.creative-test:`):

```
0x140068ce8  4883b9e03900000f     cmp qword ptr [rcx + 0x39e0], 0xf
0x140068cf0  722a                 jb 0x140068d1c
0x140068cf7  488b89d8390000       mov rcx, qword ptr [rcx + 0x39d8]
0x140068cfe  488b1503011b02       mov rdx, qword ptr [rip + 0x21b0103]
0x140068d05  483311               xor rdx, qword ptr [rcx]
0x140068d08  4c8b0500011b02       mov r8, qword ptr [rip + 0x21b0100]
0x140068d0f  4c334107             xor r8, qword ptr [rcx + 7]
0x140068d16  0f842e060000         je 0x14006934a
```

The two RIP-relative loads resolve to `0x142218e08`, which holds `.creative-test:` (`b'.creative-test:\x00'`), i.e. the same 15-byte test/dimension prefix described for the older build at
`.opencode-findings/home-command-1207.md:62-64`: "The join routine treats discriminant `1` as \"already in this realm\" / (`if (rsi.d == 1) return 0`) and discriminant `2` as a keyed dimension/test realm, recognised by / the 15-byte prefix `.creative-test:`:".

When the realm key is None, `0x140069e7e` continues straight to the word split and the general length dispatch at `0x140069ff2` - **no privilege, gamemode, mirror or realm gate** on this path.

### 2.2 Path B - realm key present (multiplayer interception, then gates)

```
0x140068b9a  0fb68ac85e0000       movzx ecx, byte ptr [rdx + 0x5ec8]
0x140068ba1  80f901               cmp cl, 1
0x140068ba4  7547                 jne 0x140068bed
0x140068ba6  80baca5e000000       cmp byte ptr [rdx + 0x5eca], 0
0x140068bad  743e                 je 0x140068bed
...
0x140068bed  84c9                 test cl, cl
0x140068bef  0f848e010000         je 0x140068d83
```

- `client+0x5ec8` is a session state byte (written by a server-event consumer at `0x1402aa59a` `mov byte ptr [rcx + 0x5ec8], al`, cleared at `0x14032772d`). When it is nonzero, the dispatcher first runs the multiplayer interception list (`/ban`, `/kick`, `/op`, `/deop`, `/tp`, `/gamemode`, `/teleport`, ...). All non-matching commands, and the whole `0x5ec8 == 0` case, converge on `0x140068d83`. `/heal` therefore reaches the same chain in both cases - the `0x5ec8` byte does **not** block it (it only reroutes `/day`, `/time`, `/weather`, see `0x140068e7f`-`0x140068eb2`).
- After the `/test` arm (`0x140068f13`), the generic path is gated:

```
0x140068f2f  488b442438           mov rax, qword ptr [rsp + 0x38]
0x140068f34  80b810ee000000       cmp byte ptr [rax + 0xee10], 0
0x140068f3b  0f84f9040000         je 0x14006943a
0x140068f41  488b8c24a0010000     mov rcx, qword ptr [rsp + 0x1a0]
0x140068f49  e842741401           call 0x1411b0390
0x140068f4e  84c0                 test al, al
0x140068f50  0f84e4040000         je 0x14006943a
```

`0x1411b0390(client+0x680)` is a state-precondition check (`0x1411b0399` `cmp byte ptr [rcx + 0x3110], 1`, `0x1411b03a6` `cmp byte ptr [rcx + 0x55d0], 0`, `0x1411b03b3` `cmp dword ptr [rcx + 0x3640], -1`, ...). The exact meaning of `0xee10` and of each checked field is **UNKNOWN** (`0xee10` is also required `== 1` by the `/test` enter path at `0x14014c900`).

Then the command deny-list lookup:

```
0x1400693dd  4889f9               mov rcx, rdi
0x1400693e0  4889da               mov rdx, rbx
0x1400693e3  4989c0               mov r8, rax
0x1400693e6  e895a31701           call 0x1411e3780
0x1400693eb  84c0                 test al, al
0x1400693f2  0f8480000000         je 0x140069478
```

`0x1411e3780` returns `al = 1` (allow) by default (`0x1411e3780 b001 mov al, 1`) and only denies specific names per length. The len-4 arm is:

```
0x1411e37cd  81392f64696d         cmp dword ptr [rcx], 0x6d69642f
0x1411e37d3  0f8471040000         je 0x1411e3c4a
0x1411e37d9  81392f747061         cmp dword ptr [rcx], 0x6170742f
0x1411e37df  0f8465040000         je 0x1411e3c4a
0x1411e37e5  81392f6d7367         cmp dword ptr [rcx], 0x67736d2f
0x1411e37eb  0f8459040000         je 0x1411e3c4a
0x1411e37f1  81392f6e6577         cmp dword ptr [rcx], 0x77656e2f
0x1411e37f7  0f85e6020000         jne 0x1411e3ae3
```

`/dim`, `/tpa`, `/msg`, `/new` are special-cased; `/heal` falls to `0x1411e3ae3` (`ret`, `al` still 1), so it is **allowed**. If the lookup denied it, `0x140069478` would print the connected-test-realm message (`0x141f439e3`, length `0x62`: `That command is unavailable in the connected test realm. /test returns you to your previous realm.`).

Finally the `/realm` special case at `0x140069e55` leads to `0x140069e5b` and the general chain at `0x140069f46` - the same chain as Path A.

### 2.3 The not-in-session branch (where `/heal` is NOT reachable)

When `0xee10 == 0` (or `0x1411b0390` fails) control goes to `0x14006943a`, a length table at `0x141f1ba10` (len 2..12). Its len-4 arm is:

```
0x14006950f  813f2f746f70         cmp dword ptr [rdi], 0x706f742f
0x140069515  0f8430050000         je 0x140069a4b
0x14006951b  813f2f6d7367         cmp dword ptr [rdi], 0x67736d2f
0x140069521  0f8404010000         je 0x14006962b
0x140069527  813f2f747061         cmp dword ptr [rdi], 0x6170742f
0x14006952d  0f85ce040000         jne 0x140069a01
```

Only `/top`, `/msg`, `/tpa` are handled; anything else (including `/heal`) goes to `0x140069a01`:

```
0x140069a01  488d155a9ded01       lea rdx, [rip + 0x1ed9d5a]
0x140069a08  41b82c000000         mov r8d, 0x2c
0x140069a0e  4889f1               mov rcx, rsi
0x140069a11  e85a2c1b00           call 0x14021c670
```

The string at `0x141f43762` (length `0x2c`) is `That command is unavailable in this session.`

## 3. Handler and observable effects

### 3.1 The arm (`0x14006fe97`)

```
0x14006fe97  488b4c2438           mov rcx, qword ptr [rsp + 0x38]
0x14006fe9c  e82f630500           call 0x1400c61d0
0x14006fea1  488b742438           mov rsi, qword ptr [rsp + 0x38]
0x14006fea6  89867ce60000         mov dword ptr [rsi + 0xe67c], eax
0x14006feac  41b80a000000         mov r8d, 0xa
0x14006feb2  488d158f75ec01       lea rdx, [rip + 0x1ec758f]
0x14006feb9  e90ac4ffff           jmp 0x14006c2c8
```

`0x141f37448` (10 bytes) is `§aHealed.` (`b'\xc2\xa7aHealed.'`). The tail `0x14006c2c8` is `mov rcx, rsi` / `call 0x14021c670` (local chat printer) / `jmp 0x14006c761`.

Effect: `client+0xe67c := sub_1400c61d0(client)`, i.e. current health is set to the computed maximum, then a local chat line `§aHealed.` is shown.

`client+0xe67c` is the current health field -
`.opencode-findings/pvp-protocol-1207.md:116-117`: "  - damage argument is `arg2`, subtracted from health at `[this+0xe67c]` /     unconditionally (HLIL line `*(r15_1 + 0xe67c) -= rbp_1`)."

### 3.2 Max-health computation (`sub_1400c61d0`, `0x1400c61d0`)

```
0x1400c61d9  4889ce               mov rsi, rcx
0x1400c61dc  488d91a86e0000       lea rdx, [rcx + 0x6ea8]
0x1400c61e3  488d4c2424           lea rcx, [rsp + 0x24]
0x1400c61e8  e8f37e1101           call 0x1411de0e0
0x1400c61ed  8b7c2434             mov edi, dword ptr [rsp + 0x34]
0x1400c61f1  488d96506d0000       lea rdx, [rsi + 0x6d50]
0x1400c61f8  4c8d8660860000       lea r8, [rsi + 0x8660]
0x1400c61ff  488d4c2458           lea rcx, [rsp + 0x58]
0x1400c6204  e8470d1c01           call 0x141286f50
0x1400c6209  037c2460             add edi, dword ptr [rsp + 0x60]
0x1400c620d  8b86e4ed0000         mov eax, dword ptr [rsi + 0xede4]
0x1400c6213  83ff10               cmp edi, 0x10
0x1400c6216  b910000000           mov ecx, 0x10
0x1400c621b  0f4ccf               cmovl ecx, edi
0x1400c621e  01c1                 add ecx, eax
0x1400c6220  83c114               add ecx, 0x14
0x1400c6223  83f903               cmp ecx, 3
0x1400c6226  b802000000           mov eax, 2
0x1400c622b  0f4dc1               cmovge eax, ecx
```

So `max_health = max(2, 0x14 + bonus_health + min(equipA + equipB, 0x10))`, where
`equipA` = dword at `+0x10` of the stat block `0x1411de0e0` fills from `client+0x6ea8`,
`equipB` = dword at `+8` of the stat block `0x141286f50` fills from `client+0x6d50` (inventory) and `client+0x8660`,
`bonus_health = client+0xede4`.

`0xede4` is bonus health and `0xede8` bonus mana: a handler at `0x14006de6c` clamps them (`0x14006de95 mov dword ptr [r14 + 0xede4], r8d` with `r8d = min(edi, 0x14)` and `0x14006de9c mov dword ptr [r14 + 0xede8], edx` with `edx = min(…, 0xa)`), then re-clamps current health/mana:

```
0x14006dea3  418bb67ce60000       mov esi, dword ptr [r14 + 0xe67c]
0x14006deaa  e821830500           call 0x1400c61d0
0x14006deaf  39c6                 cmp esi, eax
0x14006deb1  0f4cc6               cmovl eax, esi
0x14006deb4  4189867ce60000       mov dword ptr [r14 + 0xe67c], eax
```

(that handler is reached from `0x14006ce2a jne 0x14006de6c`; identifying it as the `/bonus` command is **inferred** from help entry 35 "set the extra hearts and mana stars crystals give" and the 20/10 caps).

### 3.3 What `/heal` does NOT touch

The arm and `sub_1400c61d0` never write the death flag `client+0xe6e2`, the hurt cooldown `client+0xe684`, or mana `client+0xe680`. So statically `/heal` does not revive, does not clear the hurt cooldown and does not refill mana. It can also *lower* health if the current value exceeds the freshly computed maximum (e.g. after losing bonus/equipment).

## 4. Gate matrix

| gate | on the `/heal` path? | evidence |
|---|---|---|
| privilege / operator | no `/heal`-specific check; command deny-list `0x1411e3780` allows it by default | `0x1400693e6 call 0x1411e3780`; len-4 arm `0x1411e37cd`; default `0x1411e3ae3 ret` with `al=1` |
| gamemode | none found | - |
| realm | structural only: realm key None -> direct chain; realm present -> gates below; no `/heal` check | `0x14006880a-0x140068811` |
| mirror | none | - |
| other | `client+0xee10 != 0` and `0x1411b0390(client+0x680)` must pass; otherwise `/heal` prints "unavailable in this session" | `0x140068f34`, `0x140068f41`, `0x14006943a`, `0x14006950f`, `0x140069a01` |
| multiplayer interception (`0x5ec8`/`0x5eca`) | does not block `/heal`; only `/day`, `/time`, `/weather` are rerouted | `0x140068b9a`, `0x140068bed`, `0x140068e7f`, `0x140068eb2` |

## 5. Note on the decompiled dump

`_re/decompiled/sub_140067560__140067560.c:1` is "// sub_140067560 @ 0x140067560  (C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe)" - i.e. the dump is of the repo-root **1206** build, not the installed 1207 image. Its addresses must not be quoted as 1207 addresses (e.g. the 1206 dump uses `client+0x5da8` where 1207 uses `client+0x5ec8`). This report's addresses were taken directly from 1207 disassembly.

## 6. Unknowns

1. Meaning of the `client+0xee10` byte and of the `client+0x5ec8`/`0x5eca` session bytes - resolve from the event payload that writes `0x5ec8` (`0x1402aa59a`, deserializer at `0x141e7ed60`) or by runtime state inspection.
2. Whether `/HEAL` (uppercase) is accepted - the general chain compares the raw trimmed input at `0x14006a76e`; resolve by sending `/HEAL`.
3. Whether a multiplayer server later overwrites `client+0xe67c` after `/heal` (server-authoritative health) - the arm sends nothing to the server; resolve in a live session.
4. Exact stat sources summed by `0x1411de0e0` (`client+0x6ea8`) and `0x141286f50` (`client+0x6d50`, `client+0x8660`) and the unit of health (base 20) - resolve by tracing those two functions.
5. Confirmation that the `0x14006de6c` handler is `/bonus` - inferred, not proven; resolve by locating the chain compare that jumps to `0x14006ce2a`.

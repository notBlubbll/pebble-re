# `/sneak` in Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (its `Pebble.exe` is the older 2026121206 build).

Method: read-only static analysis of the installed 1207 image only - PE section parser (pefile),
Capstone 5.0.7 disassembly, `.pdata` function ranges, and raw string/offset inspection. No Binary Ninja
analysis was started, no client or service was attached or restarted, and no binary, save, asset or tracked
file was modified. Addresses are written as **VA** with the matching **file offset** where useful; image base
is `0x140000000`. Section mappings used here: `.text` file offset = VA − `0x140000c00`,
`.rdata` file offset = VA − `0x14002400`. Because the target is a binary, every citation is a byte offset
with the exact instruction/string bytes quoted instead of a source line.

## Executive summary

`/sneak` exists in 1207 as a hidden, purely local developer command. The command dispatcher
(`0x1400685e0`–`0x140073d0d`) matches the 5-byte token `sneak` at `0x14006a23f`–`0x14006a251`
(`b8 73 6e 65 61 41 33 06 41 0f b6 4e 04 83 f1 6b 09 c1 0f 84 6f 4e 00 00`, i.e. `mov eax, "snea"` /
`xor eax, [r14]` / `movzx ecx, byte [r14+4]` / `xor ecx, 'k'` / `je 0x14006f0c6`) and jumps to the branch at
`0x14006f0c6`. The branch parses one argument token, then calls the handler `0x140f76e40` with the world
sub-object at `client+0x9588` and the player position from `client+0xe628`/`client+0xe630`. The handler walks
the live mob vector (`[world+0x95a0]` data / `[world+0x95a8]` count, stride `0x2e0`), keeps mobs with
`[entity+0x2d8] <= 8`, `[entity+0x194] == 0.0f`, `[entity+0x2d5] == 0` inside 32 blocks, and picks the nearest one.
It then applies one sub-command to that mob: the advertised `startle|hurt|die|fuse|windup|fidget` plus the hidden
aliases `hit`, `kill`, `jump`, `light`, `show` (length 3–7 only, exact lowercase bytes). There is **no privilege,
gamemode, realm, mirror or owner gate** anywhere in the `/sneak` path, and no network send: the command is
intercepted client-side before chat is sent, and its effects are local entity-field writes plus local helpers.
On success it prints nothing; it prints the usage or `No Sneak nearby` text only on failure.

## 1. Existence and dispatch

- Slash-command gate in the chat-input caller `0x14003b791`–`0x14003b7b3` (file `0x14003b791` −
  `0x140000c00` = `0x3ab91`): `cmp byte ptr [rbx], 0x2f` / `jne 0x14003e16f` / `mov rcx,[rsp+0x68]` /
  `mov rdx,rbx` / `mov r8,rdi` / `call 0x1400685e0` / `jmp 0x14003e75f`. Only lines whose first byte is `'/'`
  enter the dispatcher; everything else goes to the chat-message path at `0x14003e16f`
  (`mov rax,[rsp+0x68]` / `lea rdx,[rax+0xd750]` ...). After the dispatcher the caller jumps to the
  cleanup path `0x14003e75f` (`mov rdx,[rsp+0xe8]` / `test rdx,rdx` ...), i.e. the slash text is consumed
  locally and never reaches the chat send.
- Dispatcher function: `0x1400685e0`–`0x140073d0d` (`.pdata` range; 46,701 bytes).
- Command-name compare at `0x14006a23f` (file `0x6963f`), 5 bytes + terminator byte:
  `b8 73 6e 65 61 41 33 06 41 0f b6 4e 04 83 f1 6b 09 c1 0f 84 6f 4e 00 00`
  = `mov eax, 0x61656e73` (`"snea"` in memory order) / `xor eax, dword [r14]` /
  `movzx ecx, byte [r14+4]` / `xor ecx, 0x6b` (`'k'`) / `or ecx, eax` / `je 0x14006f0c6`.
  The `je` is at `0x14006a251`; `0x14006a257 + 0x4e6f = 0x14006f0c6`.
- The target `0x14006f0c6` has exactly one predecessor in the whole dispatcher: the `je` at `0x14006a251`
  (checked by disassembling the full function and collecting branch targets). So the branch is uniquely the
  `/sneak` branch.
- `/sneak` is **not** in the built-in help table (78 entries, descriptor table file `0x1f370b0` /
  VA `0x141f394b0`): a byte scan of the help-string region `0x1f35cd3`–`0x1f370b0` finds no `sneak`, and
  `.opencode-findings/command-inventory-1207.md:161` lists it only under "commands proven outside the main
  help table": `| `/sneak` | `§cUsage: /sneak <startle|hurt|die|fuse|windup|fidget>` | `0x1f34de9` / VA `0x141f371e9` |`.
  It is also **not** one of the 23 multiplayer command names in the two static arrays
  (`0x1422182f0`, `0x142218418`).
- Usage literal: file `0x1f34ddf` / VA `0x141f371df`, length `0x36` (54 bytes, including the `C2 A7 63`
  = `§c` colour prefix), loaded at `0x14007005d` (`41 b8 36 00 00 00` + `48 8d 15 7b 71 ec 01`).
  Bytes: `c2 a7 63 55 73 61 67 65 3a 20 2f 73 6e 65 61 6b 20 3c 73 74 61 72 74 6c 65 7c 68 75 72 74 7c 64 69 65 7c 66 75 73 65 7c 77 69 6e 64 75 70 7c 66 69 64 67 65 74 3e`
  = `§cUsage: /sneak <startle|hurt|die|fuse|windup|fidget>`.
  Correction to the inventory: `0x1f34de9` is the `'/'` inside the literal, not its start (same off-by-slice
  issue the sibling `/skel` report corrected).
- No-target literal: file `0x1f34db9` / VA `0x141f371b9`, length `0x26` (38 bytes, with `§c`), loaded at
  `0x14007004e` (`41 b8 26 00 00 00` + `48 8d 15 64 71 ec 01`). Bytes:
  `c2 a7 63 4e 6f 20 53 6e 65 61 6b 20 6e 65 61 72 62 79 2e 20 54 72 79 20 2f 73 75 6d 6d 6f 6e 20 73 6e 65 61 6b 2e`
  = `§cNo Sneak nearby. Try /summon sneak.`

## 2. Syntax forms and argument parsing

Accepted forms:

- `/sneak` (no argument): `0x14006f0c6`: `48 83 7c 24 40 00 0f 84 15 0f 00 00`
  = `cmp qword ptr [rsp+0x40], 0` / `je 0x14006ffe7`. The `0x14006ffe7` path calls `0x140029720` on the
  temporary at `[rsp+0x1c0]` (sole caller; exact semantics UNKNOWN) and then calls the handler with an empty
  sub-command slice. The handler's length switch (below) rejects it and returns 0, so `/sneak` alone prints
  the usage literal.
- `/sneak <sub>`: the rest of the line is split at `0x14006f0e7`
  (`e8 34 aa de 01` = `call 0x141e59b20`) and only the **first token** is passed to the handler
  (`r8 = [rsp+0x1c8]`, `r9 = [rsp+0x1d0]` at `0x14007001c`–`0x140070037`). `0x141e59b20` is the same helper
  the `/skel` handler uses on its first argument; what it does exactly (split/trim) is **UNKNOWN**. No other
  argument is read - there is no `[left|right]` side argument and no numeric argument in this command.
- Extra words after the first token are ignored: the handler never inspects beyond the single slice, and
  the parsed temporary is freed at `0x14006d2d2` (`call 0x1413541b0`).

Sub-command recognition is a length switch over the first token: at `0x140f7710d`–`0x140f77111`
(`49 83 c1 fd` = `add r9, -3`; `49 83 f9 04` = `cmp r9, 4`; `0f 87 bc 01 00 00` = `ja 0x140f772d3`),
then `0x140f77117`: `48 01 c1` (entity pointer into `rcx`), `48 8d 05 83 17 22 01` (`lea rax,[0x1421988a4]`),
`4e 63 0c 88` (`movsxd r9, dword [rax+r9*4]`), `49 01 c1` (`add r9, rax`), `41 ff e1` (`jmp r9`).
So only token lengths 3–7 are accepted; the 5-entry jump table at VA `0x1421988a4` maps them:

| token len | table idx | case block | accepted names (exact bytes) |
|---|---|---|---|
| 3 | 0 | `0x140f7712b` | `hit`, `die` |
| 4 | 1 | `0x140f771fe` | `jump`, `hurt`, `kill`, `fuse` |
| 5 | 2 | `0x140f77184` | `light`, `show` |
| 6 | 3 | `0x140f771b9` | `windup`, `fidget` |
| 7 | 4 | `0x140f77166` | `startle` |

The comparisons are exact, case-sensitive byte compares, e.g. `0x140f77166`: `b8 73 74 61 72 41 33 00`
(`mov eax, "star"` / `xor eax, [r8]`) + `ba 72 74 6c 65 41 33 50 03` (`mov edx, "rtle"` / `xor edx, [r8+3]`)
+ `09 c2` / `0f 85 ... jne fail`. Any other spelling, different case, or length outside 3–7 falls to
`0x140f772d3` (`xor eax, eax`) and returns 0 → usage message.

## 3. Local vs multiplayer routing

- `/sneak` is absent from the two static multiplayer name arrays (`0x1422182f0`, `0x142218418` - the 23
  names `help, leaderboard, friends, home, list, realm, msg, r, tpa, tpaccept, mute, unmute, clearchat, visit,
  tp, gamemode, op, deop, kick, ban, unban, time, weather`).
- The chat caller above (`0x14003b79a`–`0x14003b7b3`) sends every `/`-prefixed line to the dispatcher and then
  to cleanup, not to the chat-send path. `docs/CHAT_RESEARCH.md:20` agrees: "The tested client intercepted
  slash commands locally; server-side `/global`, `/world` and".
- The whole `/sneak` path touches only local state and local helpers: `0x141e59b20` (argument tokenizer),
  `0x140029720` (empty-argument init), `0x140f76e40` (handler), `0x14021c670` (local chat printer, called for
  the usage/no-target text at `0x140070069`), `0x1413541b0` (free). The handler itself calls only local
  entity/math/effect code (`0x140fd81f0`, `0x140f496d0`, libm-style `sqrt/atan2` helpers). **No network send
  call exists in the path.**
- Therefore routing is **local-only**: the mutation is applied to the local mob record and nothing is sent to
  the server. Whether the modified fields are replicated so other players see the animation is **UNKNOWN**
  (no replication code was traced).

## 4. Gates (branch addresses)

No privilege, gamemode, realm, mirror or owner check exists between the dispatcher compare
(`0x14006a251`, `je 0x14006f0c6`) and the handler call at `0x140070037` - the entire branch
`0x14006f0c6`–`0x140070085` was disassembled and contains only argument parsing, the handler call, and the two
message paths. No access to `client+0x3790` (owner/test), `client+0x3bc0` (mirror) or any gamemode field was
observed. The gates that do exist:

| # | gate | address | condition | result |
|---|---|---|---|---|
| 1 | slash-command input | `0x14003b79a` `cmp byte ptr [rbx], 0x2f`; `0x14003b79d` `jne 0x14003e16f` | line starts with `/` | otherwise chat send |
| 2 | command-name match | `0x14006a23f`–`0x14006a251` | token bytes `snea`+`k` | else next command in chain |
| 3 | empty argument | `0x14006f0c6` `cmp qword ptr [rsp+0x40], 0`; `je 0x14006ffe7` | argc == 0 | handler gets empty slice → returns 0 → usage |
| 4 | mob vector non-empty | `0x140f76e5b` `mov al, 2`; `0x140f76e61` `test r11,r11`; `je 0x140f772f7` | `[world+0x20] != 0` | else return 2 → `No Sneak nearby` |
| 5 | entity state filter | `0x140f76ed4` `41 0f b6 ae d8 02 00 00` (`movzx ebp, byte [r14+0x2d8]`); `0x140f76edc` `cmp ebp,4`; `0x140f76edf` `jb ok`; `0x140f76ee1` `cmp ebp,8`; `0x140f76ee4` `jne skip` | `[entity+0x2d8] <= 8` | else next entity |
| 6 | alive/zero check | `0x140f76ee6` `f3 41 0f 10 a6 94 01 00 00` (`movss xmm4,[r14+0x194]`); `0x140f76ef2` `jne skip`; `0x140f76ef4` `jp skip` | `[entity+0x194] == 0.0f` | else next entity |
| 7 | flag check | `0x140f76ef6` `41 80 be d5 02 00 00 00` (`cmp byte [r14+0x2d5],0`); `0x140f76efe` `jne skip` | `[entity+0x2d5] == 0` | else next entity |
| 8 | distance | `0x140f76f00`–`0x140f76f33` (`movss xmm4,[r14+0x168]` … `sqrtss` … `ucomiss xmm2, xmm4`; `jbe skip`) with radius `32.0f` at VA `0x142198870` (`00 00 00 42`) | distance from `client+0xe628` (x,y) / `+0xe630` (z) `< 32.0f` | else next entity; nearest kept |
| 9 | sub-command recognised | `0x140f77117` jump table; unknown → `0x140f772d3` `xor eax,eax` | length 3–7 and exact name | else return 0 → usage |
| 10 | `fuse`/`light` state | `0x140f7722e` `80 b9 d8 02 00 00 00` (`cmp byte [rcx+0x2d8],0`); `0f 85 98 00 00 00` `jne fail` | `[entity+0x2d8] == 0` | else return 0 → usage |
| 11 | `windup`/`show` state | `0x140f77277` `80 b9 d8 02 00 00 01` (`cmp byte [rcx+0x2d8],1`); `75 53` `jne fail` | `[entity+0x2d8] == 1` | else return 0 → usage |

Return-code dispatch in the dispatcher: `0x14007003c` `84 c0` (`test al,al`) / `74 17` (`je 0x140070057`,
usage), `0x140070043` `83 f8 02` (`cmp eax,2`) / `75 26` (`jne 0x14007006e`, success, no message),
`0x140070048` (`mov r8d,0x26` + no-target literal), `0x140070057` (`mov r8d,0x36` + usage literal).
The handler's internal bounds check `0x140f77060` (`48 39 1c ...` `cmp rdx,r11`; `jae 0x140f773dc` →
`call 0x141e69f6e` panic + `ud2`) is a Rust bounds check, not a user-facing gate.

## 5. Sub-commands and observable effects

Handler entry `0x140f76e40` (file `0xf76240`: `41 57 41 56 41 54 56 57 55 53 48 81 ec 80 00 00 00`
= push r15/r14/r12/rsi/rdi/rbp/rbx; `sub rsp, 0x80`). It is called from exactly one site, `0x140070037`.
Arguments: `rcx = client+0x9588` (world sub-object), `rdx = &{x,y,z}` player position, `r8`/`r9` = first
argument token pointer/length. The mob vector is `[rcx+0x18]` (data) / `[rcx+0x20]` (count), stride `0x2e0`
- the same live mob array documented in `.opencode-findings/monsters-entities-1207.md:456`:
"The live mob array is `[world+0x95a0]` (data) with count `[world+0x95a8]`, stride `0x2e0` bytes;".

Path table (all targets inside `0x140f76e40`–`0x140f7741b`):

| sub-command | compare site | target | observable writes / calls |
|---|---|---|---|
| `startle`, `jump` | `0x140f77166` (`star`+`tle`), `0x140f771fe` (`jump`) | `0x140f77262` | `c7 41 10 00 00 00 00` → `[entity+0x10]=0`; `call 0x140fd81f0` (`0x140f7726e`); returns `al=1` |
| `fuse`, `light` | `0x140f771fe` (`fuse`), `0x140f77184` (`ligh`+`t`) | `0x140f7722e` | gate state==0; `[entity+0x10]=0`; `c7 81 ac 01 00 00 00 00 40 40` → `[entity+0x1ac]=3.0f`; `c6 81 d7 02 00 00 03` → `[entity+0x2d7]=3`; `[entity+0x198]=0` |
| `windup`, `show` | `0x140f771b9` (`wind`+`up`), `0x140f77184` (`show`+`e`) | `0x140f77277` | gate state==1; `f3 0f 11 89 4c 02 00 00` → `[entity+0x24c]=dir.x`; `[entity+0x250]=0`; `f3 0f 11 91 54 02 00 00` → `[entity+0x254]=dir.z`; `atan2` → `[entity+0x184]`; `[entity+0x2d7]=4`; `[entity+0x198]=0` |
| `fidget` | `0x140f771b9` (`fidg`+`et`) | `0x140f771ef` | `c7 81 2c 01 00 00 00 00 00 00` → `[entity+0x12c]=0` |
| `hurt`, `hit` | `0x140f771fe` (`hurt`), `0x140f7712b` (`hi`+`t`) | `0x140f77313` | `xmm0 = table[0x1421c2e14][state] * [entity+0x2b0] * [entity+0x2c4]` (`0xf76713`: `0f b6 81 d8 02 00 00 4c 8d 05 f3 ba 24 01 f3 41 0f 10 04 80 f3 0f 59 81 ...`); builds a near-entity point; `mov rcx,r10; mov r8d,1; call 0x140f496d0` (`0xf76793`: `4c 89 d1 41 b8 01 00 00 00 e8 2f 23 fd ff`) |
| `die`, `kill` | `0x140f77147` (`di`+`e`), `0x140f771fe` (`kill`) | `0x140f773a3` | `c7 81 8c 01 00 00 00 00 00 00` → `[entity+0x18c]=0`; `f2 0f 10 05 db 14 22 01` loads `(0.3f, 0.001f)` from `0x142198890`; `f2 0f 11 81 90 01 ...` → `[entity+0x190]`; `c7 81 ac 01 ... 00 00 80 bf` → `[entity+0x1ac]=-1.0f` |

Effects in prose:

- `startle`/`jump` run `0x140fd81f0` (function range `0x140fd81f0`–`0x140fd8436`, 0x246 bytes; prologue file
  `0xfd75f0`: `41 57 41 56 56 57 53 48 83 ec 70 ...`). That helper sets `[entity+0x2d7]=2`,
  `[entity+0x198]=0`, computes yaw into `[entity+0x184]`, sets `[entity+0x17c]=6.5f`, clears
  `[entity+0x2d0]`, `[entity+0x220]`, `[entity+0x228]`, adjusts `[entity+0x238..0x240]`, sets
  `[entity+0x13c]=1.0f`, and derives a hop impulse from the same per-state table `0x1421c2e14` ×
  `[entity+0x2b0]` × `[entity+0x2c4]`. The visual meaning is a startle/hop animation (UNKNOWN in detail).
- `fuse`/`light` arm a 3-second timer field (`[entity+0x1ac]=3.0f`) and animation state 3.
- `windup`/`show` set facing and animation state 4 (only from state 1).
- `fidget` clears `[entity+0x12c]`.
- `hurt`/`hit` call `0x140f496d0` (`0x140f496d0`–`0x140f49c98`, 0x5c8 bytes) - a damage/knockback helper
  that itself validates `[entity+0x194]==0`, `[entity+0x2d4]`, `[entity+0x2d7]!=0xd` and uses the same
  per-state table for knockback.
- `die`/`kill` set `[entity+0x1ac] = -1.0f` and reset `[entity+0x18c]`/`[entity+0x190]` - a death-like
  state change (whether the mob is removed is UNKNOWN).
- Feedback: only on failure. `al==0` → `§cUsage: /sneak <...>`; `al==2` → `§cNo Sneak nearby. Try /summon sneak.`
  A successful sub-command prints nothing.

## 6. Unknowns and what would resolve them

- Meaning of the entity fields used by the filter/writes (`+0x2d8`, `+0x2d5`, `+0x194`, `+0x2d7`, `+0x2b0`,
  `+0x2c4`, `+0x1ac`, `+0x18c`, `+0x190`, `+0x12c`, `+0x24c`, `+0x184`) - would need runtime tests
  (`/summon sneak`, then each `/sneak` sub-command, watching the mob) or the game's source symbols.
- Whether `[entity+0x2d8] <= 8` actually selects the Sneak family (the message says so, but no species string
  is compared in the finder) - runtime test with `/sneak startle` next to a non-sneak mob would resolve it.
- Whether `0x140f496d0` and `0x140fd81f0` apply real damage / play sounds / spawn particles - deeper
  decompilation or runtime observation.
- Whether `die`/`kill` removes the mob or only marks it - runtime.
- Whether any of the mutated fields are replicated to other players - two-client runtime test; no network
  send was found statically.
- Exact semantics of the argument helper `0x141e59b20` - decompile the helper.
- What `0x140029720` does on the empty-argument path - decompile it.
- Whether the hidden aliases (`hit`, `kill`, `jump`, `light`, `show`) are intentional or leftovers - they are
  simply accepted by the length switch; not resolvable statically.

## 7. Quick reference

| item | VA / file offset |
|---|---|
| chat slash check / dispatcher call | `0x14003b79a`–`0x14003b7b3` |
| dispatcher function | `0x1400685e0`–`0x140073d0d` |
| `sneak` name compare / `je` | `0x14006a23f`–`0x14006a251` (`0x6963f`) |
| `/sneak` branch entry | `0x14006f0c6` (`0x6e4c6`) |
| empty-args path | `0x14006f0c6` → `0x14006ffe7` → handler |
| handler call | `0x140070037` |
| usage message load | `0x14007005d`, literal `0x141f371df`, len `0x36` |
| no-target message load | `0x14007004e`, literal `0x141f371b9`, len `0x26` |
| handler | `0x140f76e40`–`0x140f7741b` |
| mob vector | `[world+0x95a0]` / `[world+0x95a8]`, stride `0x2e0` |
| player position used | `client+0xe628` (x,y), `client+0xe630` (z) |
| search radius constant | `0x142198870` = `32.0f` |
| per-state multiplier table | `0x1421c2e14` = `[1.15, 1.15, 0.85, 0.85, 0.85, 0.85, 0.85, 0.85, 0.65]` |
| sub-command jump table | `0x1421988a4` (5 rel32 entries) |
| startle/hop helper | `0x140fd81f0`–`0x140fd8436` |
| damage/knockback helper | `0x140f496d0`–`0x140f49c98` |

# `/snowman` - Pebble build 2026121207 (installed image)

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (repo-root `Pebble.exe` is the older
2026121206 build - not used here).

Method: read-only static analysis. Small targeted capstone disassembly of the installed image
via `_re/peoff.py`; no Binary Ninja session, no byte-by-byte PowerShell scan, no client/service
attached or restarted, no binary/save/asset/tracked file modified. Address conversion is the
project convention (`docs/COMMANDS.md:13-15`):
`.text VA = file offset + 0x140000c00`, `.rdata VA = file offset + 0x140002400`.

## Executive summary

`/snowman` exists in 2026121207 as built-in help entry 53 and one local handler,
`0x140067970`-`0x1400685e0`, reached from a 7-byte dispatcher compare at `0x14006ae28` that
accepts both `snowman` and `snowmen`. The documented actions `wave|tip|shake|walk|stand|clear|row`
are joined by **hidden actions** `go x y z`, `hat` (alias of `tip`), `idle`, `wander`, `wizard`
and `people`. Wave/tip/shake/walk/stand apply to **every snowman within 40 blocks**; `go` uses
**24 blocks**; `clear` affects **all** snowman NPCs in the world; `row`/`wizard`/`people` spawn
new ones. No privilege, gamemode, realm, mirror or owner gate was found in the dispatch arm or
in the handler - it is a purely local command (no network send, absent from the multiplayer
command arrays).

## 1. Existence, help entry and dispatch

### 1.1 Help entry 53

`docs/COMMANDS.md:149` still lists it as pending:

> `/dungeon`, `/fossil`, `/sea`, `/grow`, `/chests`, `/frog`, `/snowman`, `/trader`,`

The built-in help table entry 53 (syntax row 106 / description row 107) at VA `0x141f39b50`:

- `0x141f39b50`: ptr `0x141f38e1c`, len 46 -> `/snowman [wave|tip|shake|walk|stand|clear|row]`
  (verbatim bytes `2f 73 6e 6f 77 6d 61 6e 20 5b 77 61 76 65 7c ...`, file offset `0x1f36a1c`).
- `0x141f39b60`: ptr `0x141f38e4a`, len 24 -> `snowmen near you do that`.
- Second client flavour copy: `0x142159090` -> `0x14215834c` (same 46-byte syntax string) and
  `0x1421590a0` -> `0x14215837a` (same description).
- Inventory cross-reference: `.opencode-findings/command-inventory-1207.md:99`
  `53 /snowman [wave|tip|shake|walk|stand|clear|row]        - snowmen near you do that`.

### 1.2 Dispatcher arm

Inside the dispatcher (`0x1400685e0`-`0x140073d0d`), the command word is matched at
`0x14006ae28`-`0x14006ae51` with two overlapping 8-byte compares (verbatim disassembly):

```
0x14006ae28 mov eax, 0x776f6e73        ; "snow"
0x14006ae2d mov ecx, dword ptr [r14]
0x14006ae30 xor ecx, eax
0x14006ae32 mov edx, 0x6e616d77        ; [r14+3..7] = "wman"
0x14006ae37 xor edx, dword ptr [r14 + 3]
0x14006ae3b or edx, ecx
0x14006ae3d je 0x14006c4a8             ; matches "snowman"
0x14006ae43 xor eax, dword ptr [r14]
0x14006ae46 mov ecx, 0x6e656d77        ; [r14+3..7] = "wmen"
0x14006ae4b xor ecx, dword ptr [r14 + 3]
0x14006ae4f or ecx, eax
0x14006ae51 je 0x14006c4a8             ; matches "snowmen"
```

So both `/snowman` and `/snowmen` dispatch to the same arm. The arm is:

```
0x14006c4a8 mov rcx, rsi        ; client
0x14006c4ab mov rdx, r15        ; args (&str slice)
0x14006c4ae mov r8, qword ptr [rsp + 0x40]   ; argc
0x14006c4b3 call 0x140067970
0x14006c4b8 jmp 0x14006c761
```

The handler is `0x140067970`-`0x1400685e0` (626 instructions, `ret` at `0x14006853f`).
No other call site to `0x140067970` exists inside the dispatcher (single-call function).

## 2. Syntax and action vocabulary

### 2.1 Usage strings (two of them)

- `0x141f369eb` (len `0x4e` = 78), printed by `0x140067e49`:
  `§cUsage: /snowman [wave|tip|shake|walk|stand|clear|row] (tip needs a top hat)`
  (verbatim start `c2 a7 63 55 73 61 67 65 3a 20 2f 73 6e 6f 77 6d 61 6e ...`; the parenthetical
  is not in the help table).
- `0x141f36a80` (len `0x1b` = 27), printed by `0x140067ff4`:
  `§cUsage: /snowman go x y z` - proves the hidden `go` action.

### 2.2 First-argument dispatch

The handler switches on the length of the first argument with a jump table at `0x141f1b790`
(`lea rax,[rbx-2]; cmp rax,4; ja generic` at `0x1400679be`-`0x1400679c6`):

| arg len | target | code |
|---|---|---|
| 2 | `0x1400679dc` | `go` (`cmp word ptr [rdi], 0x6f67`) |
| 3 | `0x140067c33` | `row` check, else generic (`0x140067cbb`) |
| 4 | `0x140067cbb` | generic action |
| 5 | `0x140067b7f` | `clear` check, else generic |
| 6 | `0x140067c89` | `wizard` / `people` check, else generic |

### 2.3 Full vocabulary

Handler-level (documented and hidden):

| action | evidence | effect |
|---|---|---|
| `wave` | generic applier | state 2 |
| `tip` | generic applier | state 3, needs hat |
| `shake` | generic applier | state 4 |
| `walk` | generic applier | state 1 |
| `stand` | generic applier | state 0 |
| `clear` | `0x140067b7f` | clears all snowmen |
| `row` | `0x140067c33` | spawns 7 snowmen in a line |
| `go x y z` | `0x1400679dc`, usage `0x141f36a80` | sends snowmen to a point |
| `wizard` | `0x140067e53` (6-byte compare `0x140067c89`-`0x140067c9c`) | spawns 1 snowman |
| `people` | `0x140067f92` (compare `0x140067ca2`-`0x140067cb5`) | spawns 5 snowmen in a row |
| `hat` | generic applier | alias of `tip` |
| `idle` | generic applier | alias of `stand` (state 0) |
| `wander` | generic applier | alias of `walk` (state 1) |

The generic applier `0x1408fa6a0` has its own length switch (`add r9,-3; cmp r9,3; ja fail` at
`0x1408fa6b0`), jump table `0x141f81d2c`, and matches exactly (verbatim):

```
0x1408fa6d1 movzx eax, word ptr [r8]      ; len 3: "tip" / "hat"
0x1408fa6d5 xor eax, 0x6974
0x1408fa6da movzx edx, byte ptr [r8 + 2]
0x1408fa6df xor edx, 0x70
0x1408fa6e2 mov r11b, 3
0x1408fa6e5 mov r9b, 1
0x1408fa6e8 or dx, ax
0x1408fa6eb je 0x1408fa79c
```

```
0x1408fa767 cmp dword ptr [r8], 0x656c6469   ; len 4: "idle"
0x1408fa76e je 0x1408fa78e
0x1408fa770 cmp dword ptr [r8], 0x6b6c6177   ; "walk"
0x1408fa777 je 0x1408fa796
0x1408fa779 xor r9d, r9d
0x1408fa77c cmp dword ptr [r8], 0x65766177   ; "wave"
0x1408fa783 jne 0x1408fa91f
```

```
0x1408fa710 mov eax, 0x6e617473   ; len 5: "stand"
...
0x1408fa724 mov eax, 0x6b616873   ; "shake"
```

```
0x1408fa744 mov eax, 0x646e6177   ; len 6: "wand"
0x1408fa749 xor eax, dword ptr [r8]
0x1408fa74c movzx edx, word ptr [r8 + 4]
0x1408fa751 xor edx, 0x7265       ; "er" -> "wander"
```

Matches are byte-exact and lower-case; no case folding was found on the action argument
(UNKNOWN whether the dispatcher lowercases arguments before the handler).

## 3. Radius

- `go`: `24.0` (`0x141f1b740`), compare at `0x140067aae` (`ucomiss xmm4, xmm5; jbe skip`) -
  applies to snowmen with distance < 24.0.
- generic actions (`wave/tip/shake/walk/stand/hat/idle/wander`): `40.0` (`0x141f1b78c`),
  compare at `0x140067d61` - every snowman with distance < 40.0.
- `clear`: no radius - iterates the whole `[client+0xda28]`/`[client+0xda30]` vector.
- `row`/`wizard`/`people`: no radius check (they spawn).

Cross-reference for the vector: `.opencode-findings/command-1207-summon.md:202`
`snowman spawn into NPC vectors [client+0xd9b0], [client+0xda90], [client+0xda20]` - here the
snowman vector is `client+0xda20` (ptr `+0xda28`, len `+0xda30`, stride `0x230`; confirmed by
`imul rdx, rax, 0x230` at `0x140067a4c` and `imul rsi, r10, 0x230` at `0x1408fa834`).

## 4. Local vs multiplayer routing

Local only. Evidence:

- The dispatcher arm simply calls the local handler (`0x14006c4b3 call 0x140067970`); no
  `tag`/`0x1411a1a70` protocol queue call appears in the arm or in the handler (complete call
  list of the handler: `0x140077a40`, `0x14021c670`, `0x1408fa6a0`, `0x1408fa970`,
  `0x1413541b0`, `0x141e5d5e0`, `0x141e69f6e`, `0x141e7e7d0`, `0x141e7eb80`, `0x141e7edc0` -
  coordinate parser, chat printer, applier, spawner, allocator, fmt/atomics/math helpers only).
- `snowman` is absent from both static multiplayer command arrays
  (`.opencode-findings/command-inventory-1207.md:135-142` lists array A and B contents:
  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat` and
  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`).
- All effects are writes into the local world/NPC state and local chat.

## 5. Gates

No privilege, gamemode, realm, mirror, owner or test gate was found. A scan of the whole handler
`0x140067970`-`0x1400685e0` for accesses to the known gate fields (`+0x3790`, `+0x5ec8`,
`+0x3bc0`, `+0x3bc8`, `+0x39c8`, `+0x7fe0`, `+0x3788`, `+0x3794`, `+0xee10`, `+0xe6e2`,
`+0x2780`) returned nothing; the only client fields touched are `+0xda20`-`+0xda30` (snowman
vector/RNG), `+0xe628`-`+0xe630` (player position) and `+0xe64c`/`+0xe650` (view angles, used by
`wizard`/`people`).

The only conditional checks are per-entity, not session gates:

- `0x140067ab3 cmp dword ptr [rcx + 0x178], 1` / `0x140067aba je skip` - `go` skips a snowman
  whose dword at `+0x178` is 1 (field meaning UNKNOWN).
- `0x1408fa844 movzx eax, byte ptr [rsi + 0x21d]` / `0x1408fa84b dec al` / `cmp al,1` / `ja fail` -
  `tip`/`hat` only works when the entity's hat byte at `+0x21d` is 1 or 2 (matches the help
  note "tip needs a top hat").

An outer session-level gate shared by all local commands (as seen for `/heal` in
`docs/COMMANDS.md:50`) was not traced and remains UNKNOWN; nothing command-specific exists.

## 6. Observable effects

### 6.1 Bare `/snowman` (argc 0)

`0x140067b1f`-`0x140067b74`: formats `[client+0xda30]` (snowman count) with the template at
`0x141f369c5` (`\x03§7\xc0\x19 snowman villagers about.`) through
`Arguments::new_v1` `0x141e5d5e0` (u32 formatter `0x141e7b920`) and prints via `0x14021c670`.
Rendered text is INFERRED: `§7<N> snowman villagers about.`.

### 6.2 Generic actions (wave/tip/shake/walk/stand/hat/idle/wander)

`0x140067cbb`-`0x140067d82`: for every snowman within 40.0 calls
`0x1408fa6a0(&client[0xda20], index, arg_ptr, arg_len)` and counts successes. Inside the
applier:

- `0x1408fa851`/`0x1408fa877`: `mov byte ptr [rsi + 0x229], r11b` - state byte
  (0 idle/stand, 1 walk/wander, 2 wave, 3 tip/hat, 4 shake).
- `0x1408fa858`/`0x1408fa87e`: `mov dword ptr [rsi + 0x1c4], 0` - timer reset.
- `0x1408fa914`: `movss dword ptr [rsi + 0x1c8], xmm7` - duration: stand/idle 6.0
  (`0x141f81d1c`), wave 1.8 (`0x141f81d24`), shake 1.1 (`0x141f81d20`), tip/hat 1.6
  (`0x141f81d28`); walk/wander compute a random target and use the default 6.0.
- walk/wander (`0x1408fa8b8`-`0x1408fa90c`): advances the target `[rsi+0x1d0]`/`[rsi+0x1d8]`
  from the home position `[rsi+0x1b8]` using `sincos` and a random angle seeded from
  `[rcx+0x60]` (`client+0xda80`), writing `[rsi+0x1d0..0x1d8]`.

Feedback after the scan (`0x140067d84`-`0x140067e34`): if at least one snowman accepted the
action, prints the template at `0x141f36a3d`
(`\x03§7\xc0\x06 snowm\xc0\x03 : \xc0\x01.`) with 3 arguments - count, `an`/`en`
(`0x141f36a39`/`0x141f36a3b`, singular/plural), and the action word. Rendered text is
INFERRED: `§7<N> snowman : <action>.` / `§7<N> snowmen : <action>.`.
If no snowman exists or none accepted, it prints the full usage string `0x141f369eb`
(`0x140067e39`-`0x140067e49`).

### 6.3 `/snowman clear`

`0x140067b7f`-`0x140067bb3`: exact 5-byte compare `mov eax, 0x61656c63` / `xor eax,[rdi]` /
`movzx ecx, byte [rdi+4]` / `xor ecx, 0x72`. It sets `[client+0xda30] = 0` and then drops each
snowman's three heap buffers with `0x1413541b0` (dealloc: `[+0]`/`[+8]`, `[+0x80]`/`[+0x88]`,
`[+0x18]`/`[+0x20]`), then prints `§7The snowmen have shuffled off.` (`0x141f36a9b`, len 0x21)
via `0x14021c670`. It prints even when the list was already empty (`test rbx,rbx; jne loop`
falls through to the print). The pointer at `+0xda28` is **not** zeroed - only the length is
reset (Rust `Vec::clear` semantics). This corrects the wording of
`.opencode-findings/command-1207-clear.md:186`:
> - `0x140067b7f`: `/snowman clear` - clears `[client+0xda28]`/`[client+0xda30]` and prints
>   `0x141f36a9b` (`§7The snowmen have shuffled off.`).

### 6.4 `/snowman go x y z`

`0x1400679dc`-`0x140067b1a`: after the 2-byte `go` compare it parses coordinates with the
shared parser `0x140077a40` (same parser as `/goto`, `/tp`). If parsing fails it prints
`§cUsage: /snowman go x y z` (`0x140067fe4`). For every snowman within 24.0 whose
`[+0x178] != 1` it writes:

- `[+0x1d0]`/`[+0x1d8]` = target position, `[+0x1b8]` = target, `[+0x229] = 1` (walk),
- `[+0x1c8] = 60.0` (`mov dword ptr [rcx + 0x1c8], 0x42700000` at `0x140067ad9`),
- zeroes `[+0x28]`, `[+0x40]`, `[+0x30]`, `[+0x7c]`, `[+0x48]`, `[+0x7e]`, `[+0x5c]`, `[+0x78]`.

Then prints `§7<N> set off.` from the template `0x141f36a70` (`\x03§7\xc0\t set off.`) with the
count (`0x140068542`-`0x140068589`); with no snowmen it prints the same template with 0
(`0x140068540`).

### 6.5 `/snowman row [x y z]`

`0x140067c33`-`0x14006830c`: optional coordinate parse; without coordinates the base is
`(player.x - 6.0, player.y, player.z - 4.0)` (`0x14006802e`-`0x14006805a`, constants
`0x141f1b770` = -6.0 and `0x141f1b748` = -4.0); with coordinates the base is
`(x + 0.5, y, z + 0.5)` (`0x140067c66`-`0x140067c84`, `movss xmm6, [0x141f1b74c]` = 0.5).
It then calls the spawner `0x1408fa970` **seven** times (`0x1400680d5`, `0x140068131`,
`0x140068188`, `0x1400681e4`, `0x140068240`, `0x1400682ac`, `0x140068505`) at x offsets
1.7, 3.4, 5.1, 6.8, 8.5, 10.2 (constants `0x141f1b774`-`0x141f1b788`) plus a final one at
`xmm6 + 6.0`, with packed appearance seeds `0x10100`, `0x2000501`, `0x10203030000`,
`0x304040200` and then position-derived seeds. The last spawn stores `xmm6`/`xmm7` swapped
relative to the first six (`0x1400684b2`-`0x1400684c7`: `addss xmm6, 6.0` then
`[rsp+0x20]=xmm6`, `[rsp+0x28]=xmm7`) - whether this is intentional is UNKNOWN.

### 6.6 `/snowman wizard` and `/snowman people`

- `wizard` (`0x140067e53`-`0x140067f8d`): computes a point about 3 blocks along the view
  direction from player yaw/pitch (`0x141f1b764` = 3.0, `sincos` `0x141e7eb80`), or uses the
  parsed coordinates + 0.5; faces the snowman at the player (`atan2` `0x141e7edc0`) and calls
  the spawner once with seed `0x6000000000000` (`0x140068502`-`0x140068505`).
- `people` (`0x140067f92`-`0x140068341`): same parse; with coordinates uses `(x+0.5, y, z+0.5)`,
  without them `(player.x - 3.0, player.y, player.z - 4.0)` (`0x140068311`-`0x14006833d`,
  constants `0x141f1b744` = -3.0 and `0x141f1b748` = -4.0), then spawns **five** snowmen in a
  row spaced 1.5 apart (`0x141f1b760` = 1.5, `0x141f1b764` = 3.0, `0x141f1b768` = 4.5,
  `0x141f1b76c` = 6.0) at `z - 4.0`, same seed `0x6000000000000`.
- Neither prints any chat feedback after spawning.

The spawner `0x1408fa970` takes `rcx = &client[0xda20]`, `rdx` = packed appearance/seed
(low byte 2 means randomize; otherwise fields are decoded from bits 8+), `r8` = position
pointer, `xmm3` = facing angle. It de-duplicates entity ids at `[entity+0x218]`
(`0x1408faf00 cmp dword ptr [rcx + rdx + 0x218], eax`).

## 7. Feedback strings (all local chat)

| VA | len | bytes / text |
|---|---|---|
| `0x141f36a9b` | `0x21` | `§7The snowmen have shuffled off.` |
| `0x141f369c5` | - | template `§7<N> snowman villagers about.` (INFERRED rendering) |
| `0x141f36a3d` | - | template `§7<N> snowm<an|en> : <action>.` (INFERRED rendering) |
| `0x141f36a70` | - | template `§7<N> set off.` |
| `0x141f369eb` | `0x4e` | `§cUsage: /snowman [wave|tip|shake|walk|stand|clear|row] (tip needs a top hat)` |
| `0x141f36a80` | `0x1b` | `§cUsage: /snowman go x y z` |

All are printed through the chat printer `0x14021c670`.

## 8. UNKNOWNs

- Exact rendered text of the three `Arguments` templates (`0x141f369c5`, `0x141f36a3d`,
  `0x141f36a70`): the format pieces/arguments are proven by disassembly, the final string
  rendering is inferred.
- Meaning of entity field `+0x178` (dword; `go` skips entities where it equals 1).
- Meaning of entity hat byte `+0x21d` beyond "must be 1 or 2 for tip/hat"; exact appearance
  fields encoded in the spawn seed `rdx`.
- Semantics/intent of `wizard` and `people` (single vs five spawned snowmen) - names are proven,
  gameplay intent is not.
- Whether an outer session-level gate (shared by all local commands) applies before the
  dispatcher arm; none is command-specific.
- Case sensitivity of action arguments (byte-exact lower-case compares only).
- The coordinate parser `0x140077a40` grammar (`~`/relative forms) is shared with `/goto`/`/tp`
  and not re-derived here.
- The apparent x/z register swap in the seventh `row` spawn.

## 9. Key addresses

| what | VA | file offset |
|---|---|---|
| help table row 106/107 (`/snowman`) | `0x141f39b50` / `0x141f39b60` | `0x1f37750` / `0x1f37760` |
| dispatcher `snowman`/`snowmen` compare | `0x14006ae28`-`0x14006ae51` | `0x6a228`-`0x6a251` |
| arm / call to handler | `0x14006c4a8` / `0x14006c4b3` | `0x6b8a8` / `0x6b8b3` |
| handler | `0x140067970`-`0x1400685e0` | `0x66d70`-`0x679e0` |
| action applier | `0x1408fa6a0`-`0x1408fa932` | `0x8f9aa0`-`0x8f9d32` |
| snowman spawner | `0x1408fa970`-... | `0x8f9d70`-... |
| coordinate parser | `0x140077a40` | `0x76e40` |
| chat printer | `0x14021c670` | `0x21ba70` |
| usage (full) | `0x141f369eb` | `0x1f345eb` |
| usage (`go`) | `0x141f36a80` | `0x1f34680` |
| `go` radius 24.0 | `0x141f1b740` | `0x1f1b340` |
| action radius 40.0 | `0x141f1b78c` | `0x1f1b38c` |

# /fireflies (alias /firefly) - Pebble 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Every VA below is for the installed 1207 image (the repo-root `Pebble.exe` is the older 2026121206 build).
Method: read-only static analysis - literal string scan of the image, capstone disassembly of the
dispatcher arm / handler / spawn helper, jump-table decoding, and an exhaustive `.text` scan for the
`+0xd9ac` displacement. No Binary Ninja run, no client attach, no writes outside this file.

## Executive summary

- **Exists.** Built-in help entry 55 (syntax VA `0x141f38ed7`, description VA `0x141f38efa`). The chat
  dispatcher has exactly two command-word arms that reach the handler: `/fireflies` (`0x14006b10a`) and
  the hidden 7-letter alias `/firefly` (`0x14006ae86`). Both jump to the arm `0x14006c133`, which calls
  the handler `0x1400756c0`.
- **Syntax:** `/fireflies` (no args) prints the current firefly count; `/fireflies <n> [x y z]` appends
  `n` firefly NPCs; `/fireflies on|off` toggles a "by day too" byte; `/fireflies clear` empties the
  firefly vector. The help only advertises `[n|on|off|clear] [x y z]`.
- **Clamp:** `n` is parsed as an unsigned decimal (`+` prefix allowed, `-` and non-digits rejected with
  usage). The value used is `n == 0 ? 1 : min(n, 60)` (`0x140075859`-`0x14007586c`). Very long values
  that overflow the parser also fall to usage.
- **on/off/clear:** `on` writes byte `1` to `client+0xd9ac` and prints "Fireflies come out whatever the
  hour."; `off` writes `0` and prints "Fireflies keep to the night again."; `clear` writes qword `0` to
  `client+0xd998` (the vector length) and prints "The fireflies are gone.".
- **Position:** the optional `[x y z]` is parsed by the shared coordinate parser `0x140077a40` from the
  **last three** arguments, and is used only when the total arg count is >= 4 and the parse succeeded;
  otherwise the player's own position (`client+0xe628`/`+0xe630`) is used. It only affects the spawn
  form - `on`/`off`/`clear` parse it and then ignore it.
- **Routing:** local-only. The whole command chain is reached only when `client+0x39c8 == -1`
  (`0x14006880a`), i.e. the local (non-realm) command chain selected by the length table at
  `0x141f1ba3c`; `/fireflies` is not in the 23-name multiplayer command arrays and the handler makes no
  network send.
- **Gates:** no privilege/operator, gamemode, mirror or owner check in the arm or handler. The only
  routing gate is the realm/connection check above; the spawn helper additionally applies world-bounds
  and block checks (not a privilege gate).
- **Effect:** appends 0x48-byte firefly records to the Vec at `client+0xd988` around the target
  position, with up to 8 placement attempts per firefly (silent skips on failure). The chat count
  reports the clamped `n`, not the number actually placed.
- **UNKNOWNs:** no reader of the `+0xd9ac` day flag was found in `.text` (the advertised day-time
  effect is unproven); whether the spawned fireflies replicate to other players; exact meaning of
  `client+0x39c8 == -1`; semantics of the extra helper fields.

## 1. Existence and dispatch path

### 1.1 Help entry (authoritative existence proof)

Help table at VA `0x141f394b0` (file `0x1f370b0`, 78 `(ptr,len)` pairs), entry 55 = rows 110/111.
Read back from the binary:

- syntax: VA `0x141f38ed7` (file `0x1f36ad7`), len 35: `/fireflies [n|on|off|clear] [x y z]`
- description: VA `0x141f38efa` (file `0x1f36afa`), len 35: `fireflies about you; on: by day too`
- second help copy: syntax VA `0x142158407`, description VA `0x14215842a` (file `0x2156008` region).

Inventory cross-reference (`command-inventory-1207.md:101`), verbatim:
`55 /fireflies [n|on|off|clear] [x y z]                   - fireflies about you; on: by day too`

The help text's `on: by day too` is the only documented meaning of `on`.

### 1.2 Dispatcher compares

`/fireflies` (9 chars), VA `0x14006b0f1`-`0x14006b10a`:

```
0x14006b0f1  48 b8 66 69 72 65 66 6c 69 65   movabs rax, 0x65696c6665726966   ; "fireflie"
0x14006b0fb  49 33 06                     xor rax, qword ptr [r14]
0x14006b0fe  41 0f b6 4e 08               movzx ecx, byte ptr [r14 + 8]
0x14006b103  48 83 f1 73                  xor rcx, 0x73                     ; "s"
0x14006b107  48 09 c1                     or rcx, rax
0x14006b10a  0f 84 23 10 00 00            je 0x14006c133
```

`/firefly` (7 chars, hidden alias), VA `0x14006ae70`-`0x14006ae86`:

```
0x14006ae70  4c 89 fa                     mov rdx, r15
0x14006ae73  b8 66 69 72 65               mov eax, 0x65726966               ; "fire"
0x14006ae78  41 33 06                     xor eax, dword ptr [r14]
0x14006ae7b  b9 65 66 6c 79               mov ecx, 0x796c6665               ; "efly"
0x14006ae80  41 33 4e 03                  xor ecx, dword ptr [r14 + 3]
0x14006ae84  09 c1                        or ecx, eax
0x14006ae86  0f 84 a7 12 00 00            je 0x14006c133
```

A branch scan over `.text` for every `E8/E9/0F84/0F85` targeting `0x14006c133` returns exactly these two
sites (`0x14006ae86`, `0x14006b10a`) - no other spelling or alias reaches this handler.

### 1.3 Arm and handler

```
0x14006c133  48 89 f1                     mov rcx, rsi          ; client
0x14006c136  4c 8b 44 24 40               mov r8, qword ptr [rsp + 0x40]   ; arg count
0x14006c13b  e8 80 95 00 00               call 0x1400756c0
0x14006c140  e9 ...                       jmp 0x14006c761       ; common dispatcher tail
```

Handler `0x1400756c0`-`0x1400758f0` (`ret` at `0x1400758f0`; panic tail `0x140075a22`-`0x140075a47`).
Signature: `rcx` = client state, `rdx` = `&str` args array (16-byte entries), `r8` = arg count
(`0x1400756c7 mov rbx, r8`, `0x1400756ca mov rdi, rdx`, `0x1400756cd mov rsi, rcx`).

The source module `src/fireflies.rs` is embedded at VA `0x141fd3043` (file `0x1fd0c43`,
`b'?src/fireflies.rs'`), and the entity name `firefly` is in the entity-name blob at file `0x21bb37c`
(VA `0x1421bd77c`). `monsters-entities-1207.md:149` records it as entity index 8:
`6 frog_moss | 7 frog_pond | 8 firefly | 9 frog_tongue | 10 snowman | 11 villager_1`
(`docs/ENTITIES.md:56` also lists `firefly` in the entity table).

## 2. Syntax and argument forms

Usage literal (printed on any parse failure), VA `0x141f377d0` (file `0x1f353d0`), len `0x2d` = 45:

```
c2 a7 63 55 73 61 67 65 3a 20 2f 66 69 72 65 66 6c 69 65 73 ...
= "§cUsage: /fireflies [n|on|off|clear] [x y z]"      (§ = C2 A7)
```

Grammar as implemented (`/firefly` is identical):

```
/fireflies                              -> print current count
/fireflies <n> [x y z]                   -> append n fireflies at position (1..60)
/fireflies on  [x y z]                   -> day flag = 1  (position ignored)
/fireflies off [x y z]                   -> day flag = 0  (position ignored)
/fireflies clear [x y z]                 -> vector length = 0 (position ignored)
```

Argument dispatch: after the optional position parse, `argc == 0` goes to the count query
(`0x140075731 test rbx, rbx` / `0x140075734 je 0x140075771`). Otherwise the handler switches on the
**length of the first token** (`0x14007573d cmp r8, 5` / `0x140075741 ja 0x1400757fb`, jump table
VA `0x141f1bb8c`, `0x140075747 lea rax, [rip + 0x1ea643e]`):

| first-token length | jump-table target | behaviour |
|---|---|---|
| 0 | `0x1400759d6` | usage message |
| 1 | `0x140075757` | lone `+`/`-` -> usage, else numeric |
| 2 | `0x1400757c3` | exact bytes `on` -> day flag on; else numeric |
| 3 | `0x1400757e3` | exact bytes `off` -> day flag off; else numeric |
| 4 | `0x1400757fb` | numeric |
| 5 | `0x14007593c` | exact bytes `clear` -> clear; else 5-char numeric fast path |
| >5 | `0x1400757fb` | numeric |

Comparisons are exact lowercase bytes - `ON`, `Off`, `Clear` are not accepted; they fall into the
numeric parser and fail to usage. Examples: `/fireflies 12` spawns 12; `/fireflies +7` spawns 7;
`/fireflies 0` spawns 1; `/fireflies 100` spawns 60; `/fireflies -1`, `/fireflies abc`,
`/fireflies 12abc` print usage; `/fireflies on` toggles the day flag.

## 3. `n` parsing and clamping

- Numeric parse starts at `0x1400757fb`/`0x1400757fe` (`movzx eax, byte ptr [rcx]`, `cmp al, 0x2b`
  for `+`). Digits are accumulated as `value = value*10 + digit`
  (`0x140075830`-`0x140075857`; `0x140075839 cmp r9d, 9` / `0x14007583d ja 0x1400759d6` -> usage).
  A leading `-` is not handled as a sign: `0x140075763 cmp eax, 0x2d` / `je 0x1400759d6` (usage).
- Overflow path for >= 17 digits at `0x1400758f1` (`mul r9` / `0x140075905 jo 0x1400759d6`).
- Clamp, verbatim:

```
0x140075859  48 83 f8 3c         cmp rax, 0x3c
0x14007585d  41 b9 3c 00 00 00   mov r9d, 0x3c
0x140075863  4c 0f 42 c8         cmovb r9, rax
0x140075867  48 85 c0            test rax, rax
0x14007586a  75 06               jne 0x140075872
0x14007586c  41 b9 01 00 00 00   mov r9d, 1
```

  i.e. effective count `n' = (n == 0) ? 1 : min(n, 60)`. No total cap on the vector exists in the
  handler - repeated calls keep appending.

## 4. `on`, `off`, `clear`, and the no-argument query

| form | branch | client field write | message |
|---|---|---|---|
| no args | `0x140075771` | reads `[rsi+0xd998]` (Vec len) | `§7<n> fireflies about.` |
| `on` | `0x1400757c3` `66 81 39 6f 6e` (`cmp word [rcx], 0x6e6f`) / `je` fallthrough | `0x1400757ca c6 86 ac d9 00 00 01` = `mov byte [rsi+0xd9ac], 1` | `§7Fireflies come out whatever the hour.` (len `0x28`) |
| `off` | `0x1400757e3`-`0x1400757f5` (xor `0x666f`/`0x66`) -> `0x1400759f2` | `0x1400759f2 c6 86 ac d9 00 00 00` = `mov byte [rsi+0xd9ac], 0` | `§7Fireflies keep to the night again.` (len `0x25`) |
| `clear` | `0x14007593c b8 63 6c 65 61` (`"clea"`) + `0x140075943` byte4 xor `0x72` -> `0x140075a08` | `0x140075a08 48 c7 86 98 d9 00 00 00 00 00 00` = `mov qword [rsi+0xd998], 0` | `§7The fireflies are gone.` (len `0x1a`) |

Notes:

- The Vec layout at `client+0xd988` is the standard Rust `Vec` header: ptr `+0xd988`, capacity
  `+0xd990`, length `+0xd998` (initialised at `0x1402376d0`: ptr 0, capacity 4, length 0 -
  `mov qword [rsi+0xd990], 4`). The no-arg query prints the length, so after two `/fireflies 60`
  calls it prints 120.
- `clear` only sets the length to 0; it does not deallocate the buffer nor reset the day flag.
- The day flag `client+0xd9ac` is initialised to 0 at `0x140237701` (`c6 86 ac d9 00 00 00`) -
  night-only is the default. An exhaustive `.text` scan for the 4-byte displacement `ac d9 00 00`
  finds only three sites: the two writes above and the init. **No reader of this byte was found**, so
  the "by day too" effect is statically unproven (see UNKNOWNs).

## 5. Optional `[x y z]` position

The position is parsed *before* the mode switch, from the **last three** arguments:

```
0x1400756d3  mov rax, rbx
0x1400756d6  sub rax, 3
0x1400756da  cmovae r8, rax            ; r8 = max(argc-3, 0)
0x1400756e4  shl r8, 4
0x1400756e8  add r8, rdx               ; &args[max(argc-3,0)]
0x1400756f3  e8 48 23 00 00            call 0x140077a40    ; out, client, args, count=min(argc,3)
```

The parse result is used only if `argc >= 4` **and** the parser reported success
(`0x1400756f8 48 83 fb 04` / `0x140075705 75 14 jne 0x14007571b`; `0x1400756ff and al, [rsp+0x20]`).
On success `[rsp+0x40..0x4b]` = x,y,z from `[rsp+0x24]`/`[rsp+0x2c]`; otherwise it is copied from the
player position `[rsi+0xe628]` (x,y) and `[rsi+0xe630]` (z) at `0x14007571b`-`0x14007572d`.

Consequences:

- `/fireflies 10 1 2 3` uses `(1,2,3)`; `/fireflies 10 1 2 3 4` uses `(2,3,4)` (always the last three).
- `/fireflies 10 1 2` (argc 3) parses `10 1 2` but ignores it - the player position is used.
- The parser is the shared `0x140077a40`: at least 3 arguments required
  (`command-1207-setblock.md:75`: "`0x140077a40` requires at least three arguments
  (`VA 0x140077a77: 49 83 f9 03  cmp r9, 3`) and supports"), absolute numbers, `~` relative and `^`
  local/facing forms (`command-1207-tp.md:81`: "Parser `sub_140077a40` supports three forms
  per axis:"). The help text does not advertise `~`/`^` but the parser accepts them.
- `on`/`off`/`clear` parse the position and then never use it.

## 6. Effect: spawn helper `0x140cce900`

Call site in the handler:

```
0x140075872  mov qword [rsp + 0x38], r9       ; clamped count
0x140075877  lea rcx, [rsi + 0xd988]          ; &firefly Vec
0x14007587e  lea rdx, [rsi + 0x88f0]          ; world object
0x140075885  lea r8,  [rsp + 0x40]            ; &position
0x14007588a  e8 71 90 c5 00                   call 0x140cce900
```

`0x140cce900` is a dedicated firefly spawner (its only caller in `.text` is `0x14007588a`):

- `0x140cce967 4d 85 c9 test r9, r9` / `je 0x140cceef4` - count 0 returns immediately.
- Outer loop runs exactly `r9` times (`0x140ccedf2 cmp rax, [rsp+0x40]`); each firefly gets up to
  8 placement attempts (`0x140ccede3 41 83 ff 08 cmp r15d, 8` / `jne 0x140ccea70`).
- Random offsets are generated with an inline xorshift-style RNG seeded from `[rbx+0x18]`
  (= `client+0xd9a0`, written back at `0x140cceb22`/`0x140ccee66`).
- Position validity: world flag `[rdi+0xc8f]` (`0x140cceba7`), y < 0x80 (`0x140ccebb0`), world size
  `[rdi+0xc74]` (the same world fields documented in `command-1207-setblock.md:90-91`: "`[rsi+0x957f]`
  and `[rsi+0x9564]` are fields of the world object at `client+0x88f0`"), block lookup `0x1407d2170`,
  and surface-height helpers `0x141143030` / `0x1409144b0`. Invalid spots are retried; after 8 fails
  the firefly is silently skipped (no chat message).
- Append: `0x140ccee6a mov r14, [rbx+0x10]` (len), `0x140ccee6e cmp r14, [rbx]` (capacity) /
  `0x140ccee73 call 0x140908600` (grow), then a 0x48-byte record is written
  (`0x140ccee88`-`0x140cceed7`): position x,y at `+0x00`, z at `+0x08`; the same triple again at
  `+0x0c`/`+0x14`; zeros at `+0x18`, `+0x20`; triple at `+0x24`/`+0x2c`; random floats at `+0x30`,
  `+0x34`; zeros at `+0x38` and `+0x3e`. Length is stored back at `0x140cceee0`.
- The success message is formatted with the **clamped** count (`[rsp+0x38]`), not the number actually
  appended, so a message can overstate the result when placement fails.

## 7. Local vs multiplayer routing

- The command chain is inside the **local** dispatcher branch gated by the realm/connection field:

```
0x14006880a  83 be c8 39 00 00 ff   cmp dword ptr [rsi + 0x39c8], -1
0x140068811  0f 84 67 16 00 00      je 0x140069e7e            ; local chain
```

  The non-`-1` path sets `r12 = &client+0x39c8` and calls the realm/send machinery
  (`0x140068880 call 0x140025e50`), i.e. it does not reach this arm. Existing findings document the
  same gate: `command-1207-fire-waterfx.md:176` "| realm/connection | **YES** - commands only exist in
  the `client+0x39c8 == -1` branch | `0x14006880a` `cmp dword ptr [rsi + 0x39c8], -1`;
  `0x140068811` `je 0x140069e7e` |", and `command-1207-mana.md:28-29` "Its arm lives in the local
  command chain selected by the word-length table at `0x141F1BA3C`; it is *not* in the realm/server
  command table at `0x141F1BA10`, and it is not in the 23-name multiplayer command arrays."
- In the local chain the command word is split off and dispatched by length:
  `0x140069fea 49 8d 45 ff` / `0x140069fee 48 83 f8 0b` / `0x140069ff2 0f 87 41 10 00 00`,
  `0x14006a008 48 8d 0d 2d 1a eb 01 lea rcx, [rip + 0x1eb1a2d]` (= `0x141f1ba3c`),
  `0x14006a016 ff e0 jmp rax`. Length 9 -> `0x14006b0ae` (`/fireflies`), length 7 -> `0x14006adbc`
  (`/firefly`).
- The handler and spawn helper call only local code: `0x140077a40` (coordinate parser),
  `0x14021c670` (chat print), `0x141e5d5e0` (format), `0x1413541b0` (dealloc), `0x140cce900` (spawn),
  math helpers `0x141e7ee30`, world lookups `0x1407d2170`/`0x141143030`/`0x1409144b0`, and
  `0x140908600` (Vec grow). No network send call appears in the handler range.
- The full-image literal scan finds `fireflies`/`firefly` only in the help tables, the message block,
  `src/fireflies.rs`, the entity-name blob, a world-rule id and frog dialogue - nothing in the
  multiplayer command-name data at file `0x2215ef0`/`0x2216018`.

## 8. Gates

| gate | present on this command path? | evidence |
|---|---|---|
| realm/connection (`client+0x39c8 == -1`) | **YES** (routing gate) | `0x14006880a` / `0x140068811 je 0x140069e7e` |
| privilege / operator (`client+0x3790`, `+0x5ec8`) | no | no reference in arm `0x14006c133`-`0x14006c145` or handler `0x1400756c0`-`0x1400758f0` |
| gamemode / spectator | no command-specific gate found | handler reads no gamemode field; only `0xe628`, `0xe630`, `0xd998`, `0xd9ac`, `0xd988`, `0x88f0` |
| mirror (`client+0x3bc0`) | no | not read in the arm or handler |
| owner / test realm | no | not read in the arm or handler |
| world bounds / block fit | yes, inside spawn helper | `[rdi+0xc8f]`, `[rdi+0xc74]`, y < 0x80, block lookups; failures silently skip |
| chat-level spectator restriction | general, UNVERIFIED for this command | `command-inventory-1207.md` notes a spectator cannot chat; not specific to `/fireflies` |

## 9. Feedback messages

`§` is the two bytes `C2 A7`; `C0 xx` is the client's argument placeholder (the following byte is the
length of the next literal).

| VA | file offset | len | raw bytes (start) | rendered |
|---|---|---|---|---|
| `0x141f3779d` | `0x1f3539d` | 23 | `03 c2 a7 37 c0 11 20 66 69 72 65 66 6c 69 65 73 ...` | `§7<n> fireflies about.` (query) |
| `0x141f377b5` | `0x1f353b5` | 26 | `03 c2 a7 37 c0 14 20 66 69 72 65 66 6c 69 65 73 ...` | `§7<n> fireflies drift in.` (spawn) |
| `0x141f377d0` | `0x1f353d0` | 45 | `c2 a7 63 55 73 61 67 65 3a 20 2f 66 69 72 65 66 6c 69 65 73 ...` | `§cUsage: /fireflies [n|on|off|clear] [x y z]` |
| `0x141f377fd` | `0x1f353fd` | 26 | `c2 a7 37 54 68 65 20 66 69 72 65 66 6c 69 65 73 ...` | `§7The fireflies are gone.` (clear) |
| `0x141f37817` | `0x1f35417` | 37 | `c2 a7 37 46 69 72 65 66 6c 69 65 73 20 6b 65 65 70 ...` | `§7Fireflies keep to the night again.` (off) |
| `0x141f3783c` | `0x1f3543c` | 40 | `c2 a7 37 46 69 72 65 66 6c 69 65 73 20 63 6f 6d 65 ...` | `§7Fireflies come out whatever the hour.` (on) |

No sound, particle burst or item change is triggered by the command itself - the observable effect is
the appended NPC records (and the day-flag byte whose consumer is unknown).

Note on the task's anchors: VA `0x141f377ca` maps to file `0x1f353ca` (inside the "drift in" message,
consistent with this command); VA `0x141f37b58` maps to file `0x1f35758`, which lies inside the `/dim`
usage string, so it was not used as evidence here.

## 10. Key address index (1207 image)

| item | VA |
|---|---|
| help table / entry 55 strings | `0x141f394b0` / `0x141f38ed7`, `0x141f38efa` |
| `/fireflies` compare -> arm | `0x14006b10a` -> `0x14006c133` |
| `/firefly` alias compare -> arm | `0x14006ae86` -> `0x14006c133` |
| handler | `0x1400756c0`-`0x1400758f0` |
| position parser call / use gate | `0x1400756f3` / `0x1400756f8`-`0x140075705` |
| first-token length table | `0x141f1bb8c` (`0x140075747`) |
| `on` write / `off` write / `clear` write | `0x1400757ca` / `0x1400759f2` / `0x140075a08` |
| numeric clamp | `0x140075859`-`0x14007586c` |
| spawn call | `0x14007588a` -> `0x140cce900` |
| day-flag init | `0x140237701` |
| Vec init (cap 4) | `0x1402376d0`-`0x1402376e8` |
| local-chain routing gate | `0x14006880a` / `0x140068811` |
| local length table | `0x141f1ba3c` (`0x14006a008`-`0x14006a016`) |

## 11. UNKNOWNs

- **Consumer of `client+0xd9ac`** (the `on`/`off` day flag): no read exists as a direct
  `[reg+0xd9ac]` access in `.text`; the advertised "by day too" effect could not be located. It may
  be dead in this build or accessed through a copied struct/base pointer with a different
  displacement.
- Whether the spawned firefly records replicate to other players or are purely local visuals.
- Exact meaning of `client+0x39c8 == -1` (offline vs "no realm"); the realm/connection label is
  inherited from previous findings, not re-proven here.
- Semantics of `client+0xd9a0` (RNG state) and `client+0xd9a8`, and of the non-position record fields
  (`+0x30`, `+0x34`, the zeroed slots).
- Exact placeholder rendering (`0xC0` markup) - the template structure is proven, the final glyphs
  are inferred from adjacent messages.
- Whether the general spectator-chat restriction blocks `/fireflies`.

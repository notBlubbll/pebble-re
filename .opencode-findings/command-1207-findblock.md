# /findblock in build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Every address below is for the installed 1207 image and is written `FA <file offset> / VA <virtual address>`
(module base `0x140000000`; in `.text` VA = FA + 0x140000c00). Method: read-only targeted disassembly
(Capstone over the PE), section-mapped string reads, and reuse of the existing reports. No binary, save,
asset or tracked file was modified; no client or service was attached to or restarted. The repo-root
`Pebble.exe` is the older 2026121206 build and was not used for any address below.

## Executive summary

`/findblock` exists in 1207 as help entry 71 (`/findblock <block>` - "move to the nearest matching block").
The dispatcher matches the exact 9-byte token `findblock` and calls handler `0x14006ce56` directly, with
**no privilege, gamemode, realm, mirror or operator gate in the dispatch arm or in the traced handler body**.
The handler requires at least one argument, resolves `<block>` with the **same shared block-state resolver
`0x140080be0`** used by `/setblock` and `/fill`, then scans the whole loaded world around the player for a
block of the **same block kind** (the 6-bit state is ignored), preferring an *exposed* one (air above or
beside it), in increasing Manhattan distance in x/z and from y=123 down to y=1. On a hit it **teleports the
player** to a standable spot at the found column (a 5x5x8 clearance search through `0x140028a60`, which
requires air at y, y+1 and y+2), makes the player face the block (yaw/pitch writes), sets a teleport flag,
and prints `§7Found it at <x> <y> <z>`. With no match it prints `§cNone in this world.`. With no argument,
or an unknown block name, it prints `§cUsage: /findblock <block>` (the resolver additionally prints
`§cUnknown block '<name>'.`). It is a purely local command (not one of the 23 multiplayer names, no network
send in the traced path); whether an internal callee gates it is UNKNOWN.

## 1. Existence, dispatch and handler entry

Help entry 71 (inventory): `.opencode-findings/command-inventory-1207.md:117`
> `71 /findblock <block>                                   - move to the nearest matching block`

Help-table string blob in the binary: FA `0x1f36f10` -
> `findblock <block>move to the nearest mat` (verbatim bytes `66 69 6e 64 62 6c 6f 63 6b 20 3c 62 6c 6f 63 6b 3e 6d 6f 76 65 20 74 6f 20 74 68 65 20 6e 65 61 72 65 73 74 20 6d 61 74`)

Dispatch arm (the only 9-byte `findblock` compare in the image, in the 9-byte-token chain):

```
FA 0x6a54e / VA 0x14006b14e: 48 b8 66 69 6e 64 62 6c 6f 63  movabs rax, 0x636f6c62646e6966   ; "findbloc"
VA 0x14006b158: 49 33 06                                    xor rax, qword ptr [r14]
VA 0x14006b15b: 41 0f b6 4e 08                              movzx ecx, byte ptr [r14 + 8]
VA 0x14006b160: 48 83 f1 6b                                 xor rcx, 0x6b                    ; 'k'
VA 0x14006b164: 48 09 c1                                    or rcx, rax
VA 0x14006b167: 0f 84 e9 1c 00 00                           je 0x14006ce56
```

Handler entry FA `0x6c256` / VA `0x14006ce56`:

```
VA 0x14006ce56: 41 bf 1c 00 00 00   mov r15d, 0x1c
VA 0x14006ce5c: 4c 8d 25 18 a2 ec 01 lea r12, [rip + 0x1eca218]   ; usage text, len 0x1c
VA 0x14006ce63: 48 83 7c 24 40 00   cmp qword ptr [rsp + 0x40], 0
VA 0x14006ce69: 48 89 74 24 38      mov qword ptr [rsp + 0x38], rsi
VA 0x14006ce6e: 48 89 7c 24 50      mov qword ptr [rsp + 0x50], rdi
VA 0x14006ce73: 0f 84 c8 08 00 00   je 0x14006d741            ; no args -> usage
```

Spelling evidence only - a separate 4-byte `/find` arm exists earlier in the same chain:
FA `0x69c29` / VA `0x14006a829` - `41 81 3e 66 69 6e 64  cmp dword ptr [r14], 0x646e6966` /
`0f 84 1f 6d 00 00  je 0x140071555`. It jumps to a different handler (`/find`, 4 bytes) and is **not**
`/findblock`; the token-length dispatch that separates the two arms was not traced (UNKNOWN).

## 2. Exact syntax and arguments

Usage literal, FA `0x1f34c7b` / VA `0x141f3707b` (len `0x1c` = 28):
> `c2 a7 63 55 73 61 67 65 3a 20 2f 66 69 6e 64 62 6c 6f 63 6b 20 3c 62 6c 6f 63 6b 3e` = `§cUsage: /findblock <block>`

- At least one argument is required (`cmp qword ptr [rsp + 0x40], 0` / `je 0x14006d741` above).
- Only the first argument is read: `VA 0x14006ce79: 48 8b 57 10 mov rdx, [rdi + 0x10]` /
  `VA 0x14006ce7d: 4c 8b 47 18 mov r8, [rdi + 0x18]` (ptr/len of argument 0). No upper argument-count
  check was observed, so extra arguments are ignored.
- No coordinate form: the argument is a block name, not `<x> <y> <z>` (the coordinate parser `0x140077a40`
  is not called on this path).

## 3. Block-name resolution (shared resolver)

```
VA 0x14006ce81: 48 89 f1            mov rcx, rsi          ; client
VA 0x14006ce84: e8 57 3d 01 00      call 0x140080be0      ; shared block resolver
VA 0x14006ce89: 89 54 24 58         mov dword ptr [rsp + 0x58], edx  ; packed block state
VA 0x14006ce8d: 66 83 f8 01         cmp ax, 1
VA 0x14006ce91: 0f 85 aa 08 00 00   jne 0x14006d741        ; failure -> usage
```

`0x140080be0` is the same resolver documented for `/setblock` (`.opencode-findings/command-1207-setblock.md:155`
- "### 4b. Normal resolution - `0x140080be0(client, name_ptr, name_len)`" - and `:158`
"also shared with `/fill`, caller `0x140079fcd`"). On failure it itself prints `§cUnknown block '<name>'.`
(`.opencode-findings/command-1207-setblock.md:174`), and the handler then prints the usage line as well.
The accepted block-name registry was not enumerated here (UNKNOWN; see the setblock report's UNKNOWNs).

## 4. Search algorithm - radius, limits, match rule

After resolution, the handler reads the player's block position and the world footprint:

- `VA 0x14006ce9c: f3 0f 10 86 28 e6 00 00 movss xmm0, [rsi + 0xe628]` (player x)
- `VA 0x14006cea4: f3 0f 10 b6 30 e6 00 00 movss xmm6, [rsi + 0xe630]` (player z)
- `VA 0x14006cefc: 8b 86 64 95 00 00 mov eax, [rsi + 0x9564]` / `VA 0x14006cf02: c1 e0 04 shl eax, 4`
  / `VA 0x14006cf05: 89 84 24 50 03 00 00 mov [rsp + 0x350], eax` (world horizontal size in blocks)

The floats are floored (`call 0x141e7e230`) and truncated (`cvttss2si`) to integers x0 (`[rsp+0x188]`)
and z0 (`[rsp+0x3a4]`). The world object is `client+0x88f0`.

- **Radius**: the whole loaded world, no hard cap - the z plane counter runs up to the world footprint
  (`cmp r12d, ecx` / `jge 0x14006e4ad`), and x runs over the same footprint. It is not a fixed-radius
  search like `/pig` (32) or `/goto` (48).
- **Ordering**: planes in increasing z-distance first (`r9d = |r12 - z0|`), then columns in x with
  `r13d = |x - x0| + r9d` (Manhattan distance in x/z). After a hit the scan only continues at
  `r8d > r13d` (`VA 0x14006cfdd: 44 39 e8  cmp r8d, r13d` / `VA 0x14006cfe0: 7f 38  jg 0x14006d01a`),
  i.e. it keeps the nearest-by-Manhattan hit. z planes step by 2 from 0 and x steps by `2 - x0`
  (paired-column scheme); the exact coverage of that stride is UNKNOWN (not fully traced).
- **Y range**: `VA 0x14006d02c: bf 7c 00 00 00  mov edi, 0x7c` / `VA 0x14006d031: 41 be 7d 00 00 00  mov r14d, 0x7d`,
  scanning downward with `VA 0x14006d039: 41 83 fe 02  cmp r14d, 2` / `VA 0x14006d03d: 0f 86 5d 01 00 00  jbe 0x14006d1a0`.
  The queried y is `r14-2`, so y = 123 down to 1; y = 0 and y >= 124 are never searched.
- **Block query**: `VA 0x14006d06a: e8 41 22 27 00 call 0x1402de6b0` (world get_block).
- **Match rule**: `VA 0x14006d074: 33 44 24 58  xor eax, dword ptr [rsp + 0x58]` /
  `VA 0x14006d078: 66 83 f8 3f  cmp ax, 0x3f` / `VA 0x14006d07c: 77 bb  ja 0x14006d039`.
  Packed state = kind<<6 | state (setblock report section 4b), so `xor <= 0x3f` means **same block kind**;
  the 6-bit state is ignored.
- **Exposure requirement**: a second get_block checks the block above; `VA 0x14006d0a7: 66 85 c0 test ax, ax` /
  `VA 0x14006d0aa: 0f 84 fa 00 00 00 je 0x14006d1aa` accepts when it is air. Otherwise neighbours
  (`x+1`, `x-1`, `z+1`) are checked and the scan continues while they are solid
  (`VA 0x14006d0dc: 0f 85 bc fe ff ff jne 0x14006cf9e` / `VA 0x14006d177: 0f 85 bc fe ff ff jne 0x14006d039`).
- On acceptance the coordinates are stored: `VA 0x14006d17d: 89 b4 24 9c 01 00 00 mov [rsp + 0x19c], esi` (x),
  `[rsp+0x348]` (y), `[rsp+0x50]` (z), with `ebp = 1` marking "found".

## 5. What "move" does to the player (teleport + facing)

Not a walk: the handler writes the player position fields directly.

Found coordinates are copied to `[rsp+0x1a8]` (x), `[rsp+0x1ac]` (y), `[rsp+0x1b0]` (z)
(`VA 0x14006e4c8: 8b 84 24 9c 01 00 00  mov eax, [rsp + 0x19c]` / `VA 0x14006e4cf: 89 84 24 a8 01 00 00  mov [rsp + 0x1a8], eax`).
Fallback stand position is `y+3`, `z+6`:
`VA 0x14006e4f1: 83 c0 03  add eax, 3` / `VA 0x14006e4f8: 8d 41 06  lea eax, [rcx + 6]`.

A standable spot is then searched over 5 radii x 5 y-offsets x 8 x/z direction pairs (up to 200 candidates),
each tested by `0x140028a60`:

```
VA 0x14006e5db: e8 80 a4 fb ff   call 0x140028a60
VA 0x14006e5e0: 84 c0            test al, al
VA 0x14006e5e2: 75 31            jne 0x14006e615      ; first clear candidate wins
```

`0x140028a60(world, pos)` is a headroom predicate: it returns 0 if the block at the position is not air, 0 if
the block at y+1 is not air, and otherwise `(block at y+2 == air)`:

```
0x140028a87: e8 24 68 2b 00   call 0x1402df2b0     ; get_block(world, pos)
0x140028a8c: 66 85 c0         test ax, ax
0x140028a8f: 75 22            jne 0x140028ab3      ; solid -> 0
0x140028a91: 41 8d 46 01      lea eax, [r14 + 1]
0x140028aa9: e8 02 68 2b 00   call 0x1402df2b0     ; get_block(world, pos + (0,1,0))
0x140028ab3: 31 c0            xor eax, eax
0x140028abf: 41 83 c6 02      add r14d, 2
0x140028ad8: e8 d3 67 2b 00   call 0x1402df2b0     ; get_block(world, pos + (0,2,0))
0x140028ae0: 0f 94 c0         sete al
```

The final position is written to the player:

```
VA 0x14006e62e: f3 0f 58 c3            addss xmm0, xmm3
VA 0x14006e632: f3 0f 58 cb            addss xmm1, xmm3
VA 0x14006e63b: f3 0f 11 86 28 e6 00 00 movss [rsi + 0xe628], xmm0   ; player x
VA 0x14006e643: f3 0f 11 96 2c e6 00 00 movss [rsi + 0xe62c], xmm2   ; player y
VA 0x14006e64b: f3 0f 11 8e 30 e6 00 00 movss [rsi + 0xe630], xmm1   ; player z
VA 0x14006e65e: 48 89 86 34 e6 00 00   mov qword ptr [rsi + 0xe634], rax  ; x,y copy
VA 0x14006e674: 89 86 3c e6 00 00      mov dword ptr [rsi + 0xe63c], eax  ; z copy
VA 0x14006e686: c6 86 e1 e6 00 00 01   mov byte ptr [rsi + 0xe6e1], 1     ; teleport flag
VA 0x14006e6d0: f3 0f 11 86 4c e6 00 00 movss [rsi + 0xe64c], xmm0        ; yaw
VA 0x14006e6ef: f3 0f 11 86 50 e6 00 00 movss [rsi + 0xe650], xmm0        ; pitch
```

x and z get the same float offset added (`xmm3`, constant at VA `0x141f1b880`; its exact value was not
established - UNKNOWN), y is used as-is. The second position copy at `+0xe634/+0xe63c` and the `+0xe6e1`
flag are written after the teleport. Yaw/pitch are computed from the found block centre minus the new eye
position (`atan2f 0x141e7edc0`, `sqrtf 0x141e7ef90`), i.e. the player is turned to face the block.

## 6. Local vs multiplayer routing

Local. `/findblock` is not one of the 23 names in the two multiplayer command arrays
(`.opencode-findings/command-inventory-1207.md:135-142` - "Array A ... `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`").
It is handled by the local chat dispatcher and reads the local world (`client+0x88f0`); no network send
call appears in the traced path. Callee-internal network effects are UNKNOWN.

## 7. Gates

- Dispatch arm: plain compare/`je` (section 1) - no gate.
- Handler body: reads only player position (`+0xe628`, `+0xe630`), world size (`+0x9564`), world
  (`+0x88f0`) and writes position/look/flag fields. It does **not** read the known gate fields
  `client+0x3790` (owner/`/test` gate - `.opencode-findings/command-inventory-1207.md:228`
  "gate is byte `client+0x3790`, written by a `PBTEST` event consumer"), `client+0x3bc0` or the Magic
  Mirror item `0x1f4` (`.opencode-findings/command-inventory-1207.md:235` "`/tpa` queue helper requires
  `client+0x3bc0` or inventory `0x1f4`"), and no gamemode field was observed.
- Callees were not audit-trailed, so a gate inside a callee cannot be excluded (UNKNOWN).

## 8. Feedback messages

| bytes | text | location | printed at |
|---|---|---|---|
| `c2 a7 63 ...` | `§cUsage: /findblock <block>` | FA `0x1f34c7b` / VA `0x141f3707b`, len `0x1c` | `VA 0x14006d741` (`mov rcx,[rsp+0x38]` / `mov rdx,r12` / `mov r8,r15` / `call 0x14021ba70`), reached on no args and on resolver failure |
| `c2 a7 63 ...` | `§cNone in this world.` | FA `0x1f34c97` / VA `0x141f37097`, len `0x16` | `VA 0x14006e4b6: 48 8d 15 da 8b ec 01 lea rdx, [rip + 0x1ec8bda]` then `jne 0x14006c2c8` when `ebp != 1` |
| `0f c2 a7 37 ...` | `§7Found it at <x> <y> <z>` | FA `0x1f34cad` region (`c2 a7 37 46 6f 75 6e 64 20 69 74 20 61 74 20 c0 01 20 c0 01 20 c0 00`) | formatted at `VA 0x14006e75d: e8 7e ee de 01 call 0x141e5d5e0` with args `[rsp+0x1a8]`, `[rsp+0x1ac]`, `[rsp+0x1b0]`, printed by `VA 0x14006e782: e8 e9 de 1a 00 call 0x14021c670` |

## 9. Observable effects

- The player is teleported to the found block's column (standable spot or the `y+3`/`z+6` fallback), the
  position copy at `+0xe634` is updated, a teleport flag `+0xe6e1` is set to 1, and yaw/pitch are set to
  face the block.
- A chat line: `§7Found it at x y z`, `§cNone in this world.`, or (no arg / unknown block)
  `§cUsage: /findblock <block>` plus the resolver's `§cUnknown block '<name>'.`.
- The command modifies no blocks; it only moves the player.

## 10. UNKNOWNs

- The exact value of the float offset added to x/z (`xmm3`, constant at VA `0x141f1b880`) - the bytes there
  did not read as a plausible constant; do not assume 0.5.
- The exact stride/coverage of the 2-step z planes and `2 - x0` x stride (paired-column scheme) - only the
  distance ordering and the full-world bounds are proven.
- The full block-name registry accepted by `0x140080be0`.
- Whether any callee (`0x140028a60` was checked: it is only a headroom test; other callees were not fully
  audited) contains a gate.
- Whether y=0 / y>=124 blocks are intentionally excluded (they are simply outside the scanned range).

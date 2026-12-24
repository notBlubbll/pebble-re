# /setblock in build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Every address below is for the installed 1207 image and is written `FA <file offset> / VA <virtual address>`
(module base `0x140000000`). Method: read-only static disassembly of the dispatcher and handler with
Capstone over the PE, plus targeted string reads. No binary, save, asset or tracked file was modified;
no client or service was attached to or restarted. The repo-root `Pebble.exe` is the older 2026121206 build
and was not used for any address below.

## Executive summary

`/setblock` exists in 1207 as help entry 42 (`/setblock <x> <y> <z> <block>` - "place one block"). It is a
purely local client command: the dispatcher compares the 8-byte token `setblock` at
`FA 0x69d8e / VA 0x14006a98e` and calls handler `0x140074dd0` directly, with **no privilege, gamemode,
realm', mirror or operator gate in the dispatch arm or in the handler body**. The handler requires at least
four arguments after the command name, parses `<x> <y> <z>` with the shared coordinate parser
`0x140077a40` (absolute numbers, `~` relative, `^` local/facing - even though the help only shows plain
`<x> <y> <z>`), resolves `<block>` with `0x140080be0` (case-insensitive; `air` special-cased; optional
`prefix:` and decimal suffix; unknown names print `§cUnknown block '<name>'.`), bounds-checks the position
against the local world, and writes the block state with `0x1407d5c70(client+0x88f0, &pos, state, 1)` at
`0x140075375`. A special block argument `break` (case-insensitive) instead routes to the block-removal
routine `0x1401d49b0`. Feedback is `§7Block placed.` (also printed when the target already holds the same
state), `§cThat position is outside the world.` and the usage line. Whether the local edit is later
uploaded to a server realm is UNKNOWN.

## 1. Existence, dispatch and exact syntax

Help entry 42 (help table strings, second copy also present at `FA 0x2155c36`):

> `FA 0x1f36706` - `setblock <x> <y> <z> <block>place one block`

Dispatch arm (single occurrence of the immediate in the whole image):

```
FA 0x69d8e / VA 0x14006a98e: 48 b8 73 65 74 62 6c 6f 63 6b   movabs rax, 0x6b636f6c62746573  ; "setblock"
VA 0x14006a998: 49 39 06                                       cmp qword ptr [r14], rax
VA 0x14006a99b: 0f 84 9b 24 00 00                              je 0x14006ce3c
VA 0x14006ce3c: 48 89 f1                                       mov rcx, rsi
VA 0x14006ce3f: e8 8c 7f 00 00                                 call 0x140074dd0
VA 0x14006ce44: e9 18 f9 ff ff                                 jmp 0x14006c761
```

`0x140074dd0` has exactly one caller in `.text` (`0x14006ce3f`), i.e. this arm is the only entry to the
handler. The match is an 8-byte compare; any separate token-length check happens earlier in the
dispatcher prologue and was not re-traced here.

Argument count check at the top of the handler:

```
VA 0x140074dff: 49 83 f8 04      cmp r8, 4
VA 0x140074e03: 73 12            jae 0x140074e17
VA 0x140074e05: 48 8d 15 6a 29 ec 01   lea rdx, [rip + 0x1ec296a]   ; usage text
VA 0x140074e0c: 41 b8 27 00 00 00      mov r8d, 0x27               ; 39 bytes
VA 0x140074e12: e9 4a 07 00 00         jmp 0x140075561
```

The shared tail ends in `VA 0x140075590: e9 db 70 1a 01  jmp 0x14021c670` (chat printer).
So the accepted form is `/setblock <x> <y> <z> <block>`, with four arguments after the command name.
An **undocumented optional 5th argument** is also accepted: `VA 0x14007545b: 48 83 fb 04  cmp rbx, 4` /
`VA 0x14007545f: 74 66  je 0x1400754c7`; when present it is parsed by `0x140ea0dd0` from
`[rdi+0x40]/[rdi+0x48]` and used in the state/neighbour path (`0x1400754b1 call 0x1407d1020`,
`0x1400754c2 call 0x1407d0cd0`). Its syntax and effect are UNKNOWN.

## 2. Coordinate forms

Both the normal path and the `break` path call the same parser:

```
VA 0x140074f78: 48 8d 4c 24 b0   lea rcx, [rsp + 0xb0]
VA 0x140074f89: e8 b2 2a 00 00   call 0x140077a40
VA 0x140074ec3: e8 78 2b 00 00   call 0x140077a40        ; break path
```

`0x140077a40` requires at least three arguments (`VA 0x140077a77: 49 83 f9 03  cmp r9, 3`) and supports
three forms per axis:

- absolute number - default path `VA 0x140077c72: e8 b9 ...  call 0x141e73530` (numeric parse);
- `~` relative - `VA 0x140077c49: 41 80 fe 7e  cmp r14b, 0x7e`; the base is the player's own
  coordinate (`VA 0x140077c30: f3 0f 10 87 28 e6 00 00  movd xmm0, dword ptr [rdi + 0xe628]`) and the
  remainder is added (`VA 0x140077c8d: f3 0f 58 f0  addss xmm6, xmm0`); bare `~` means "here";
- `^` local/facing - `VA 0x140077a9b: 41 80 fe 5e  cmp r14b, 0x5e`, with the yaw sin/cos at
  `VA 0x140077b9a: e8 e1 2f 11 00  call 0x141e7eb80`.

The parsed floats are truncated to integers with `cvttss2si` (`VA 0x140074f01: f3 41 0f 2c c0` for x, and
the same for y/z). The help text does not advertise `~`/`^`, but the parser accepts them.

## 3. Bounds check and gates

After block resolution the handler validates the position. `[rsi+0x957f]` and `[rsi+0x9564]` are fields of
the world object at `client+0x88f0` (0x88f0 + 0xc8f = 0x957f, 0x88f0 + 0xc74 = 0x9564):

```
VA 0x14007503a: 80 be 7f 95 00 00 00   cmp byte ptr [rsi + 0x957f], 0
VA 0x140075041: 75 31                  jne 0x140075074
VA 0x14007504f: 8b 86 64 95 00 00      mov r8d, dword ptr [rsi + 0x9564]
VA 0x140075056: 41 c1 e0 04            shl r8d, 4
VA 0x14007505a: 39 d0                  cmp edx, r8d              ; z >= size -> outside
VA 0x14007505d: 7d dc                  jge 0x14007553b
VA 0x140075063: 85 c9                  test ecx, ecx            ; y < 0 -> outside
VA 0x140075065: 78 d4                  js 0x14007553b
VA 0x14007506b: 39 c0                  cmp eax, r8d             ; x >= size -> outside
VA 0x14007506e: 7d cb                  jge 0x14007553b
VA 0x140075074: 83 f9 80               cmp ecx, 0x80            ; y >= 128 -> outside
VA 0x140075077: 0f 87 ...
```

- strict (non-wrap) mode: `x,z` must be in `[0, worldSize*16)`, `y` in `[0, 128)`;
- when the flag is non-zero only the `y < 128` check remains here; the wrap handling then happens inside
  `0x1407d5c70` (see section 6).

**No privilege/gamemode/realm/mirror gate**: the dispatch arm is a plain compare/je (section 1) and the
whole handler body `0x140074dd0`-`0x140075590` reads only position fields (`+0xe628`, `+0xe630`), world
fields (`+0x88f0`, `+0x9564`, `+0x957f`), block-entity registries (`+0x6d50`, `+0x6fd8`, `+0x9340`,
`+0x9400`, `+0x9420`) and the argument slice. It does not read the known gate fields `+0x3790`,
`+0x3bc0` or the Magic Mirror inventory item `0x1f4`. Callees were not audit-trailed, so a gate inside a
callee cannot be excluded (UNKNOWN).

**Local vs multiplayer routing**: `/setblock` is handled entirely by the local chat dispatcher and is not
one of the 23 names in the two multiplayer command arrays (`.opencode-findings/command-inventory-1207.md:130-147`).
The handler never calls a network send; it writes to the local world store at `client+0x88f0`. Whether the
resulting edit is queued and uploaded as an `edit_blocks` message in a server realm is UNKNOWN.

## 4. Block-name resolution

The 4th argument is read from the argument slice (16-byte `&str` entries: pointer at `+0x30`, length at
`+0x38`):

```
VA 0x140074e1a: 48 89 d7               mov rdi, rdx
VA 0x140074e1d: 4c 8b 72 38            mov r14, qword ptr [rdx + 0x38]
VA 0x140074e2b: 48 8b 47 30            mov rax, qword ptr [rdi + 0x30]
```

### 4a. Special name `break`

If the 4th argument is 5 bytes and ASCII-case-folds to `break` (`VA 0x140074e21: 49 83 fe 05 cmp r14, 5`,
then per-byte `cmp dl, 0x62/0x72/0x65/0x61/0x6b` with `A-Z` folding at `VA 0x140074e32`-`0x140074e40`), the
coordinates are parsed and the block-removal routine is called instead of a write:

```
VA 0x140074eb5: 48 8d 4c 24 60   lea rcx, [rsp + 0x60]
VA 0x140074ec3: e8 78 2b 00 00   call 0x140077a40
VA 0x140074f68: 48 89 f1         mov rcx, rsi
VA 0x140074f6b: 41 b0 01         mov r8b, 1
VA 0x140074f6e: e8 3d 50 08 00   call 0x1401d49b0
```

`0x1401d49b0` reads the existing block (`VA 0x1401d4a00: 48 81 c1 f0 88 00 00 add rcx, 0x88f0` /
`VA 0x1401d4a07: call 0x1402df2b0`), checks the block-entity kind against `0x27c`
(`VA 0x1401d4a35: 3d 7c 02 00 00 cmp eax, 0x27c`) and spawns an effect from `client+0x6550`
(`VA 0x1401d4a62: 48 8d 8b 50 65 00 00 lea rcx, [rbx + 0x6550]`). Exactly what it drops or removes is
UNKNOWN (not traced to the end).

### 4b. Normal resolution - `0x140080be0(client, name_ptr, name_len)`

Called at `VA 0x140074f98: e8 43 bc 00 00  call 0x140080be0` (also shared with `/fill`,
caller `0x140079fcd`). It returns `ax` = found flag and `edx` = packed block state. Algorithm:

- lowercase the input: `VA 0x140080c05: e8 16 8f 15 00  call 0x141e59b20` (owned-string result at
  `[rsp+0x58]`, pointer/len read at `VA 0x140080c0a`/`VA 0x140080c0f`);
- `air` special case: length 3 and bytes `a i r` (`VA 0x140080c1a: 66 41 8b 06 movzx eax, word ptr [r14]`
  / `VA 0x140080c1e: 35 61 69 00 00 xor eax, 0x6961` / `VA 0x140080c28: 80 f1 72 xor cl, 0x72`), then
  `VA 0x140080cd6: 66 41 b8 01 00 mov r14w, 1` / `VA 0x140080cdb: 31 db xor ebx, ebx` -> id 0;
- splits the name on `:` (`VA 0x140080c70: 80 3c 10 3a cmp byte ptr [rax + rdx], 0x3a`) and parses a
  trailing decimal component (`VA 0x140080fc2: b2 0a mov r11b, 0xa` / `mul r11b`); a numeric suffix is
  folded in as `VA 0x140080dfc: 41 83 e5 03 and bpl, 3` /
  `VA 0x140080e04: 8d 1c 85 81 29 00 00 lea ebx, [rax*4 + 0x2981]`;
- otherwise the name/id is validated through `VA 0x140080e1a: e8 71 e1 2a 00 call 0x140b6ef90`
  (`VA 0x140080e1f: 66 83 f8 01 cmp ax, 1` / `VA 0x140080e23: 75 ae jne 0x140080ed3`);
- block state packing is `kind << 6 | state` with a 6-bit state mask:
  `VA 0x140080e5c: 3c 3f cmp al, 0x3f` / `VA 0x140080e5e: ba 3f 00 00 00 mov edx, 0x3f` /
  `VA 0x140080e68: c1 e0 06 shl eax, 6` / `VA 0x140080e6e: 09 c3 or ebx, eax`;
- failure prints `§cUnknown block '<name>'.` (format template at `VA 0x141f3a2a4`, FA `0x1f37ea4`;
  bytes `12 c2 a7 63 "Unknown block '" c0 02 "'." 00`) via
  `VA 0x140080f1d: e8 4e b7 18 00 call 0x14021c670`, and returns `ax = 0`;
- success returns `VA 0x140080f75: 44 89 f0 mov eax, r14d` / `VA 0x140080f78: 89 da mov edx, ebx`.

The complete registry key list (all accepted block names) was **not enumerated** - UNKNOWN. The handler
accepts the result only when both the coordinate parse flag and the resolver flag are set:
`VA 0x140074f9d: 84 44 24 b0  test byte ptr [rsp + 0xb0], al` / `VA 0x140074fa4: 0f 84 64 05 00 00 je 0x14007550e`.

## 5. Handler flow and where the block write happens

1. `0x140074dff` argc check (section 1).
2. `0x140074e21`-`0x140074f73` `break` path (section 4a).
3. `0x140074f78`-`0x140074fa4` coordinate parse + block resolve (sections 2, 4b).
4. `0x14007503a`-`0x14007507a` bounds (section 3).
5. read the existing block:
   `VA 0x140075080: 48 8d 8e f0 88 00 00 lea rcx, [rsi + 0x88f0]` /
   `VA 0x14007508c: e8 1f a2 26 00 call 0x1402df2b0`; kind = `ax >> 6`
   (`VA 0x140075094: 66 c1 e9 06 shr cx, 6`).
6. kind gates: existing kind is special if `0x23`, `0xff` or `0x6e` (`VA 0x14007509b: 66 83 f9 23 cmp cx, 0x23`,
   `VA 0x1400750a1: 83 f9 ff cmp ecx, 0xff`, `VA 0x1400750a9: 83 f9 6e cmp ecx, 0x6e`); the new kind is
   checked against `0x23/0x6e/0xff` at `VA 0x1400750b7`-`0x1400750c8`. Identical state:
   `VA 0x14007554a: 66 44 39 e8 cmp ax, r13w` / `VA 0x14007554e: 75 89 jne 0x1400750d9`; if equal it
   jumps to the message without writing (`0x140075554`).
7. for special kinds a low-2-bit equality shortcut:
   `VA 0x1400750ce: 44 31 e8 xor eax, r13d` / `VA 0x1400750d1: a8 03 test al, 3` /
   `VA 0x1400750d3: 74 7f je 0x140075554` (no write, message only). Meaning of the 2 bits is UNKNOWN.
8. event construction: `0x1400750fb call 0x140054bf0`, `0x1400751c9 call 0x140ed0240`, vector append at
   `0x14007523c`-`0x14007527e`.
9. block-entity handling for special kinds: `VA 0x1400752bf: e8 cc 9c 3e 00 call 0x140b6ef90`,
   `VA 0x14007530d: call 0x141143030`, `VA 0x140075329: call 0x14098c4c0`,
   `VA 0x140075409: call 0x141079960`, `VA 0x140075430: call 0x140783b70`,
   `VA 0x140075456: call 0x14077f460`.
10. **the block write**:

```
VA 0x14007535e: c6 44 24 20 00            mov byte ptr [rsp + 0x20], 0
VA 0x140075363: 48 8d 54 24 2c            lea rdx, [rsp + 0x2c]      ; &position
VA 0x140075368: 48 8d 8e f0 88 00 00      lea rcx, [rsi + 0x88f0]   ; world
VA 0x14007536f: 45 89 e8                  mov r8d, r13d             ; block state
VA 0x140075372: 41 b1 01                  mov r9b, 1
VA 0x140075375: e8 f6 08 06 00            call 0x1407d5c70           ; world.set_block
```

11. optional 5th-argument state/neighbour updates (section 1).
12. finalize and feedback: `VA 0x1400754d4: call 0x140055c90`;
    `VA 0x1400754d9: 48 8d 15 86 22 ec 01 lea rdx, [rip + 0x1ec2286]` (message),
    `VA 0x1400754e0: 41 b8 10 00 00 00 mov r8d, 0x10`,
    `VA 0x1400754e9: e8 82 71 1a 00 call 0x14021c670`.

## 6. The world write `0x1407d5c70`

Entry checks (world in `rcx`, position in `rdx`, state in `r8d`, flag in `r9d`):

```
VA 0x1407d5c89: 0f b6 81 8f 0c 00 00   movzx eax, byte ptr [rcx + 0xc8f]   ; wrap flag
VA 0x1407d5c97: 83 fe 7f               cmp esi, 0x7f                       ; y <= 127
VA 0x1407d5cba: 44 8b 89 74 0c 00 00   mov r9d, dword ptr [rcx + 0xc74]   ; world size
VA 0x1407d5cc1: 41 c1 e1 04            shl r9d, 4
```

With the wrap flag set it reduces coordinates modulo `worldSize*16`
(`VA 0x1407d5d4e: f7 f8 idiv r8d`); chunk lookup follows at `VA 0x1407d5d16: call 0x140771840`.
The function is the common world-write entry point - it has hundreds of callers, including normal block
placement and `/loot` (`_re/commands-1207/command-1207-loot.md:223`). Whether it records an edit for
server upload is UNKNOWN (not traced).

## 7. Feedback messages

| bytes | text | location | printed at |
|---|---|---|---|
| `c2 a7 63 ...` | `§cUsage: /setblock <x> <y> <z> <block>` | FA `0x1f35379` / VA `0x141f37779`, len `0x27` | `0x140074e12` -> tail `0x140075590 jmp 0x14021c670` |
| `c2 a7 63 ...` | `§cThat position is outside the world.` | FA `0x1f35351` / VA `0x141f37740`, len `0x26` | `VA 0x14007553b: 48 8d 15 fe 21 ec 01 lea rdx, [rip + 0x1ec21fe]` / `VA 0x140075548: e9 14 00 00 00 jmp 0x140075561` |
| `c2 a7 37 ...` | `§7Block placed.` | FA `0x1f35366` / VA `0x141f37766` (marker; the ASCII text `Block placed.` starts at FA `0x1f35369`), len `0x10` | `VA 0x1400754d9` (success) and `VA 0x140075554` (no-op path) |
| `12 c2 a7 63 ...` | `§cUnknown block '<name>'.` | VA `0x141f3a2a4` / FA `0x1f37ea4` | `VA 0x140080f1d call 0x14021c670` |

Because the no-op branch (`0x140075554`) jumps to the same `§7Block placed.` text, the client reports
"Block placed." even when the existing state equals the requested state (or differs only in the low 2 bits
for special kinds).

## 8. Observable effects

- The block state in the local world at `client+0x88f0` is changed through `0x1407d5c70`.
- Block-entity/registry updates and neighbour updates for special kinds, and additional state updates
  when the undocumented 5th argument is supplied (`0x1407d1020`, `0x1407d0cd0`).
- A chat line: `§7Block placed.`, `§cThat position is outside the world.`, the usage line, or
  `§cUnknown block '<name>'.`.
- `break` instead runs the removal routine `0x1401d49b0` (reads the block, checks entity kind `0x27c`,
  spawns an effect from `client+0x6550`).

## 9. UNKNOWNs

- The full block-name registry key list and the exact hash/lookup used by `0x140b6ef90` (not enumerated).
- The exact syntax/meaning of the optional 5th argument (parsed by `0x140ea0dd0`).
- Whether `0x1407d5c70` records the edit for server upload, and therefore whether `/setblock` syncs in
  multiplayer realms.
- Exact meaning of world flag `+0xc8f` (behaviour proves a wrapping world mode) and of the low-2 state bits
  shortcut at `0x1400750ce`.
- What `break` drops/removes (routine not traced to completion).
- Whether a gate exists inside a callee (handler body itself has none).

# /fill - Pebble 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Read-only static analysis only: no client attached, no binary/save/asset modified.
Addresses are VAs for the 1207 image; `file offset = VA - 0x140002400`.

## Executive summary

`/fill` exists in 1207 as help-table entry 43 and is a **local-only** client command:
`/fill <x1> <y1> <z1> <x2> <y2> <z2> <block>` requires at least 7 tokens and fills the
normalised box `[min..max]` on each axis with one block state. It reuses the same three
shared primitives as `/setblock`: the 3-coordinate parser `0x140077a40` (absolute, `~`
and `^` forms), the block-name resolver `0x140080be0`, and the generic world block write
`0x1407d5c70`. The volume is capped at **32768** cells (`0x8000`), rejected with
`§cToo many blocks (<n>); the limit is 32768.`. Cells outside the loaded world are
skipped silently; there is no `/fill`-specific privilege, gamemode, realm, mirror or
owner check. It never calls the protocol send helper (`0x1411a1a70`). Success prints
`§7Filled <n> blocks.`.

## 1. Existence and exact syntax

Help table entry 43 (`command-inventory-1207.md:89`):

> 43 /fill <x1 y1 z1> <x2 y2 z2> <block>                   - fill a box (air clears)

The runtime usage literal is at VA `0x141f37dc8` (bytes `c2 a7 63 55 73 61 67 65 3a 20 2f 66 69 6c 6c ...`),
i.e. `§cUsage: /fill <x1> <y1> <z1> <x2> <y2> <z2> <block>`; it is loaded with length `0x35`:

> Pebble.exe (1207) VA 0x140079f30: `48 8d 15 91 de eb 01  lea rdx,[rip+0x1ebde91]  # 0x141f37dc8`
> Pebble.exe (1207) VA 0x140079f37: `41 b8 35 00 00 00     mov r8d, 0x35`

Argument count: the handler requires **more than 6** arguments (7 tokens), and does not
check for an exact count, so extra trailing tokens are ignored by this code path:

> Pebble.exe (1207) VA 0x140079f2a: `49 83 f8 06           cmp r8, 0x6`
> Pebble.exe (1207) VA 0x140079f2e: `77 5c                 ja 0x140079f8c`

The help-table spelling (`<x1 y1 z1>`) and the usage literal (`<x1> <y1> <z1>`) describe
the same seven tokens.

## 2. Dispatch

Dispatcher compare and arm:

> Pebble.exe (1207) VA 0x14006a802: `41 81 3e 66 69 6c 6c  cmpl [r14], 0x6c6c6966`   ; "fill"
> Pebble.exe (1207) VA 0x14006a809: `0f 84 d9 70 00 00     je 0x1400718e8`
> Pebble.exe (1207) VA 0x1400718e8: `48 8b 4c 24 38        mov rcx,[rsp+0x38]`  ... `e8 e6 85 00 00 call 0x140079ee0`

The arm (`0x1400718e8`) is a three-instruction thunk: `rcx` = client, `rdx` = args slice,
`r8` = argc, then `call 0x140079ee0`; the handler returns through the common epilogue
`0x14006c761`. The complete handler is `0x140079ee0`-`0x14007ad60`.

## 3. Coordinate forms

The handler parses two independent triples with the shared parser `0x140077a40`
(same function as `/tp`, `/goto`, `/crystal`, `/summon`):

> Pebble.exe (1207) VA 0x140079fa3: `e8 98 da ff ff        call 0x140077a40`   ; args[0..3] -> rsp+0x128
> Pebble.exe (1207) VA 0x140079fbd: `e8 7e da ff ff        call 0x140077a40`   ; args[3..6] -> rsp+0x138

The second call's argument pointer is `rdi+0x30` (`0x140079fa8: 4c 8d 47 30 lea r8,[rdi+0x30]`),
i.e. three `&str` slots (16 bytes each) after the first triple. Parser behaviour is
documented in `command-1207-goto.md:76`:

> Parser behaviour (`0x140077a40`, out = `{u32 ok; f32 x; f32 y; f32 z}`, args = slice of `&str`, count in `r9`):

- Absolute numbers: `command-1207-goto.md:83` > Absolute form: `12.5` is used as-is.
- `~` relative: `command-1207-goto.md:84` > `~` form: the base is `floorf(player coordinate)` and an optional offset is added
- `^` local/facing: `command-1207-goto.md:89` > `^ ^ ^` form: taken only when all three arguments start with `^`

Direct confirmation of the `^`/`~` immediates inside `0x140077a40`:

> Pebble.exe (1207) VA 0x140077a9b: `41 80 fe 5e           cmp r14b, 0x5e`
> Pebble.exe (1207) VA 0x140077c49: `41 80 fe 7e           cmp r14b, 0x7e`

The parser also clamps values (`command-1207-tp.md:88`):

> - Clamping: `0x140077e75  mov eax, dword ptr [rsi + 0x9564]` (`shl eax, 4` = world height in blocks) then `maxss`/`minss` against constants

After parsing, each component is floored (`0x141e7ee30` is the floorf thunk per
`command-1207-goto.md:87`: > `floorf` is the IAT thunk `0x141e7ee30` -> `api-ms-win-crt-math-l1-1-0.dll!floorf`) and
converted to i32 with NaN/overflow clamps:

> Pebble.exe (1207) VA 0x14007a028: `e8 03 4e e0 01        call 0x141e7ee30`
> Pebble.exe (1207) VA 0x14007a047: `f3 41 0f 2c fb        cvttss2si edi, xmm11`

The two triples are independently valid or not; all three halves must be valid:

> Pebble.exe (1207) VA 0x140079fd7: `8b 8c 24 38 01 00 00  mov ecx,[rsp+0x138]`
> Pebble.exe (1207) VA 0x140079fde: `23 8c 24 28 01 00 00  and ecx,[rsp+0x128]`
> Pebble.exe (1207) VA 0x140079fe7: `3c 01                 cmp al, 0x1`
> Pebble.exe (1207) VA 0x140079fe9: `0f 85 4e 0d 00 00     jne 0x14007ad3d`

`al` here is the block resolver's validity byte and `[rsp+0x128]/[rsp+0x138]` are the two
parsers' `ok` words. On any failure the handler jumps to the epilogue `0x14007ad3d`
(no `/fill`-specific error text; the resolver prints its own message, see §4).

## 4. Block resolution (shared with /setblock)

Argument 7 (`args[6]`, `&str` at `rdi+0x60`/`rdi+0x68`) is resolved by `0x140080be0`, the
same resolver used by `/setblock`:

> Pebble.exe (1207) VA 0x140079fc2: `48 8b 57 60           mov rdx,[rdi+0x60]`
> Pebble.exe (1207) VA 0x140079fc6: `4c 8b 47 68           mov r8,[rdi+0x68]`
> Pebble.exe (1207) VA 0x140079fcd: `e8 0e 6c 00 00        call 0x140080be0`
> Pebble.exe (1207) VA 0x140079fd2: `66 89 54 24 2c        mov [rsp+0x2c], dx`

`al` = valid flag, `dx` = 16-bit block state. Unknown names produce, from inside
`0x140080be0` (lea at `0x140080eef` -> `0x141f3a2a4`):

> Pebble.exe (1207) VA 0x141f3a2ac: `55 6e 6b 6e 6f 77 6e 20 62 6c 6f 63 6b 20 27  Unknown block '`

i.e. `§cUnknown block '<name>'.` (the `§c` marker and length prefix precede the text).
The resolver grammar (namespaces, numeric ids, case sensitivity) is UNKNOWN - only its
role and return convention were established here.

## 5. Volume limit (hard cap 32768)

After flooring, each axis is normalised to `min`/`max` with `cmovl`/`cmovg`
(`0x14007a0f1`-`0x14007a16b`), then the cell count is computed as a 64-bit product of
`(max-min+1)` per axis:

> Pebble.exe (1207) VA 0x14007a16d: `48 98                 cltq`
> Pebble.exe (1207) VA 0x14007a172: `48 0f af c8           imul rcx, rax`
> Pebble.exe (1207) VA 0x14007a179: `48 0f af c1           imul rax, rcx`
> Pebble.exe (1207) VA 0x14007a185: `48 3d 00 80 00 00     cmp rax, 0x8000`
> Pebble.exe (1207) VA 0x14007a18b: `7e 72                 jle 0x14007a1ff`

`> 0x8000` (32768) is rejected; exactly 32768 is accepted (`jle`). The rejection message
is at `0x141f37d9a` and is printed by the chat printer:

> Pebble.exe (1207) VA 0x141f37d9a: `§cToo many blocks (` `<arg>` `); the limit is 32768.`
> Pebble.exe (1207) VA 0x14007a1de: `e8 8d 24 1a 00        call 0x14021c670`

There is no other clamp on the box span; only the product is limited.

## 6. Iteration and bounds behaviour

The handler walks every cell of the box (x/y/z counters at `[rsp+0x94]`, `[rsp+0x60]`,
`[rsp+0x54]` etc.). Per cell it checks the loaded world bounds and **skips** out-of-world
cells silently:

> Pebble.exe (1207) VA 0x14007a416: `44 8b 86 64 95 00 00  mov r8d,[rsi+0x9564]`
> Pebble.exe (1207) VA 0x14007a423: `39 44 24 30           cmp [rsp+0x30], eax`
> Pebble.exe (1207) VA 0x14007a427: `0f 8d 36 ff ff ff     jge 0x14007a363`

(`0x9564` is the world height in chunks; `0x14007a363` is the loop-continue test.) When
`client+0x957f` is non-zero a different branch checks `y < 0x80`
(`0x14007a3a1: 3d 80 00 00 00 cmp eax, 0x80`) and the chunk index bounds. Unlike
`/setblock`, `/fill` has no "That position is outside the world." message
(`/setblock` uses `0x141f37740`); out-of-world cells are just skipped. The meaning of
`client+0x957f` is UNKNOWN (also flagged in `command-1207-create.md:232`:
> The meaning of `0xe6dd` and `0x957f` is not established.

## 7. Where writes happen

Per in-bounds cell the handler updates the chunk section bookkeeping and then writes the
block through the generic world write `0x1407d5c70` (the same function used by
`/setblock`, `/loot`, `/crystal`, `/mirror`):

> Pebble.exe (1207) VA 0x14007a980: `48 8d 8e 60 93 00 00  lea rcx,[rsi+0x9360]`
> Pebble.exe (1207) VA 0x14007a98c: `e8 9f 86 0c 01        call 0x141143030`
> Pebble.exe (1207) VA 0x14007a9a8: `e8 13 1b 91 00        call 0x14098c4c0`
> Pebble.exe (1207) VA 0x14007a9df: `48 8d 8e f0 88 00 00  lea rcx,[rsi+0x88f0]`
> Pebble.exe (1207) VA 0x14007a9eb: `44 0f b7 44 24 2c     movzx r8d,[rsp+0x2c]`
> Pebble.exe (1207) VA 0x14007a9f1: `41 b1 01              mov r9b, 1`
> Pebble.exe (1207) VA 0x14007a9f4: `e8 77 b2 75 00        call 0x1407d5c70`

Additional per-cell helpers (also present in the `/setblock` handler) maintain chunk
metadata and block-entity/registry data:

> Pebble.exe (1207) VA 0x14007a321: `e8 4a 98 70 00        call 0x140783b70`   ; rcx = client+0x6fd8
> Pebble.exe (1207) VA 0x14007a350: `e8 0b 51 70 00        call 0x14077f460`   ; rcx = client+0x9340
> Pebble.exe (1207) VA 0x14007a539: `e8 b2 a6 fd ff        call 0x140054bf0`
> Pebble.exe (1207) VA 0x14007a5eb: `e8 50 5c e5 00        call 0x140ed0240`
> Pebble.exe (1207) VA 0x14007ab25: `e8 e6 7c 70 00        call 0x140782810`   ; rcx = client+0x6fa8

The block-entity path is selected by comparisons against the old and new block ids
`0x23`, `0x6e`, `0xff`:

> Pebble.exe (1207) VA 0x14007a4b1: `83 f9 23              cmp ecx, 0x23`
> Pebble.exe (1207) VA 0x14007a4b6: `81 f9 ff 00 00 00     cmp ecx, 0xff`
> Pebble.exe (1207) VA 0x14007a4be: `83 f9 6e              cmp ecx, 0x6e`

Their meaning (block-entity families vs. replaceable blocks) is **inferred, not proven**.
`0x1407d5c70`'s interior was not reversed here; prior reports identify it as the world
set-block routine (`command-1207-loot.md:291`:
> | `0x1407d5c70` | world block write used by the handler |

and `command-1207-crystal.md:22`:
> placement routine `0x1407d5c70`. No privilege, gamemode, realm, mirror or owner check

## 8. Observable effects and feedback

- Usage (argc <= 6): `0x141f37dc8`, tail-jumped to the chat printer
  `0x140079f87: e9 e4 26 1a 00 jmp 0x14021c670`.
- Invalid block name: `§cUnknown block '<name>'.` (`0x141f3a2ac`, printed inside `0x140080be0`).
- Invalid coordinates/block: silent return through `0x14007ad3d` from `/fill`'s own code.
- Volume > 32768: `§cToo many blocks (<n>); the limit is 32768.` (`0x141f37d9a`).
- Success: `§7Filled <n> blocks.` (template `0x141f37d84`; bytes
  `0a c2 a7 37 46 69 6c 6c 65 64 20 c0 08 20 62 6c 6f 63 6b 73 2e 00`), formatted and printed at

> Pebble.exe (1207) VA 0x14007acc8: `48 8d 15 b5 d0 eb 01  lea rdx,[rip+0x1ebd0b5]  # 0x141f37d84`
> Pebble.exe (1207) VA 0x14007acdf: `e8 fc 28 de 01        call 0x141e5d5e0`
> Pebble.exe (1207) VA 0x14007ad02: `e8 69 19 1a 00        call 0x14021c670`

`<n>` is the per-cell counter `[rsp+0x64]` (`0x14007a35f: 89 44 24 64 mov [rsp+0x64], eax`,
incremented at `0x14007a355: ff c0 inc eax`), i.e. the number of cells processed (skipped
out-of-bounds cells do not reach the increment - inferred from the branch layout). The
message is printed after the loop on the parsed-success path, so `Filled 0 blocks.` is
reachable when every cell is out of world (inferred).

The only effect is the client-side block/chunk/entity state above. **No network send**:
the handler `0x140079ee0`-`0x14007ad60` contains no reference to the protocol queue helper
`0x1411a1a70` (searched the full range: zero matches).

## 9. Gates and routing

No `/fill`-specific privilege, operator, gamemode, realm, mirror or owner check exists in
`0x140079ee0`: the only client fields it touches are `+0x9564`, `+0x957f`, `+0x9000/+0x9008`,
`+0x9340/+0x9360/+0x9400/+0x9420`, `+0x88f0`, `+0x6fa8/+0x6fd8`, `+0x70c4` - no `+0x3790`,
`+0x3bc0`, `+0x5ec8` or `+0x39c8`.

Generic session routing (shared with every local command; see `command-1207-heal.md:15`):

> - **Routing:** the arm is client-local and is the *same* code in both routing paths. If the realm-key Option at `client+0x39c8` is None, the dispatcher jumps straight to the general chain (`0x140068811 -> 0x140069e7e`). If a realm key exists, it first passes the `client+0x5ec8` multiplayer interception, then gates on `client+0xee10 != 0` and `0x1411b0390(client+0x680)`, then a command deny-list `0x1411e3780`

Direct branch evidence:

> Pebble.exe (1207) VA 0x140068f34: `80 b8 10 ee 00 00 00  cmp byte [rax+0xee10], 0`
> Pebble.exe (1207) VA 0x140068f3b: `0f 84 f9 04 00 00     je 0x14006943a`
> Pebble.exe (1207) VA 0x140068f49: `e8 42 74 14 01        call 0x1411b0390`
> Pebble.exe (1207) VA 0x1400693e6: `e8 95 a3 17 01        call 0x1411e3780`

The deny-list allows `/fill` by default; its length-4 arm only special-cases `/dim`,
`/tpa`, `/msg`, `/new`:

> Pebble.exe (1207) VA 0x1411e37cd: `81 39 2f 64 69 6d        cmpl [rcx], 0x6d69642f`
> Pebble.exe (1207) VA 0x1411e37d9: `81 39 2f 74 70 61        cmpl [rcx], 0x6170742f`
> Pebble.exe (1207) VA 0x1411e37e5: `81 39 2f 6d 73 67        cmpl [rcx], 0x67736d2f`
> Pebble.exe (1207) VA 0x1411e37f1: `81 39 2f 6e 65 77        cmpl [rcx], 0x77656e2f`

(`0x1411e3ae3` is the default `al = 1` return, per `command-1207-heal.md:129`:
> `0x1411e3780` returns `al = 1` (allow) by default (`0x1411e3780 b001 mov al, 1`) and only denies specific names per length.)

If the `0xee10` / `0x1411b0390` gate fails, routing falls to the length table
`0x141f1ba10`; the length-4 entry is `0x14006950f`, which handles only `/top`, `/msg`,
`/tpa` and otherwise prints "unavailable in this session":

> Pebble.exe (1207) VA 0x14006950f: `81 3f 2f 74 6f 70        cmpl [rdi], 0x706f742f`
> Pebble.exe (1207) VA 0x14006952d: `0f 85 ce 04 00 00     jne 0x140069a01`
> Pebble.exe (1207) VA 0x140069a01: `48 8d 15 5a 9d ed 01  lea rdx,[rip+0x1ed9d5a]  # 0x141f43762`
> Pebble.exe (1207) VA 0x141f43762: `That command is unavailable in this session.`

`/fill` is **not** in either multiplayer command-name array
(`command-inventory-1207.md:135-138` lists array A
> `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`

and array B
> `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`

), so it is never forwarded to a server. The exact meanings of `client+0xee10`,
`0x1411b0390` and the `0x5ec8` interception are UNKNOWN (`command-1207-heal.md:253`).

## 10. Sharing with /setblock

| primitive | /fill call site | /setblock call site |
|---|---|---|
| coordinate parser `0x140077a40` | `0x140079fa3`, `0x140079fbd` | `0x140074ec3` |
| block resolver `0x140080be0` | `0x140079fcd` | `0x140074f98` |
| world set-block `0x1407d5c70` | `0x14007a9f4` | `0x140075375` |
| chunk/entity helpers `0x141143030`/`0x14098c4c0`/`0x140783b70`/`0x14077f460` | `0x14007a98c`-`0x14007a9d5`, `0x14007a321`, `0x14007a350` | `0x14007530d`-`0x140075375`, `0x140075430`, `0x140075456` |

Setblock dispatch and handler for reference:

> Pebble.exe (1207) VA 0x14006a98e: `48 b8 73 65 74 62 6c 6f 63 6b  movabs rax, 0x6b636f6c62746573`
> Pebble.exe (1207) VA 0x14006a99b: `0f 84 9b 24 00 00     je 0x14006ce3c`
> Pebble.exe (1207) VA 0x14006ce3f: `e8 8c 7f 00 00        call 0x140074dd0`

The handlers are distinct functions (`/fill` = `0x140079ee0`, `/setblock` = `0x140074dd0`):
`/setblock` requires only 4 tokens (`0x140074dff: 49 83 f8 04 cmp r8, 4`), resolves one
coordinate triple (`0x140074ec3`) and one block (`0x140074f98`), prints
`§cThat position is outside the world.` (`0x141f37740`) or `§7Block placed.`
(`0x141f37766`), and has no volume limit. `/fill` shares the parsing/resolution/write
layer but adds box normalisation, the 32768 cap, the per-cell skip loop and the
`Filled <n> blocks.` feedback.

## 11. UNKNOWNs

- Exact meaning of `client+0x957f` (bounds-mode branch) and `client+0x9564` semantics beyond "world height in chunks".
- Identity/meaning of block ids `0x23`, `0x6e`, `0xff` in the block-entity branch (inferred special families only).
- Whether `/fill` edits persist in the save file, and whether a connected server ever reconciles them (no network call exists in the handler; server-side behaviour not tested).
- Whether blocks replaced by `/fill` drop items: no item-spawn call was identified in the handler.
- Overflow behaviour for extreme coordinate spans (`max-min+1` computed in i32 before the 64-bit product).
- Whether `<n>` in `Filled <n> blocks.` excludes skipped out-of-bounds cells (inferred: excludes them).
- Exact block-name grammar accepted by `0x140080be0` (namespace, numeric ids, case sensitivity).
- Precise behavioural meaning of "air clears" at block-entity level (the code writes the resolved state into every cell and special-cases entity-bearing ids; a fill with `air` clears the box by writing air everywhere - plain reading of the code, not runtime-verified).
- Meaning of the routing fields `client+0xee10`, `client+0x5ec8`/`0x5eca` and predicate `0x1411b0390`.

## Sources

- `command-inventory-1207.md` (help entry 43, MP arrays).
- `docs/COMMANDS.md:142` (lists `/fill` as not yet investigated at the time).
- `command-1207-goto.md`, `command-1207-tp.md` (coordinate parser semantics).
- `command-1207-loot.md`, `command-1207-crystal.md` (`0x1407d5c70` = world block write).
- `command-1207-heal.md` (generic routing/deny-list gates).
- Direct read-only disassembly of the 1207 image with `objdump` (targeted ranges only; no full Binary Ninja analysis).

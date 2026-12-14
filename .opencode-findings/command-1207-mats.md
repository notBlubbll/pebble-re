# /mats (and /materials) - Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes). SHA256 re-checked in this session:
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`. All binary
offsets below are **file offset / VA** for that 1207 image (`.text` delta
`VA = file + 0x140000c00`, `.rdata` delta `VA = file + 0x140002400`; section table
read from the PE header). The repo-root `Pebble.exe` is the older 2026121206 build
and was NOT used for addresses.

Method: read-only static analysis. Reused the existing docs and findings; the
dispatcher/handler was disassembled with capstone 5.0.7 directly from the installed
exe, function bounds from the `.pdata` table of the same image. No Binary Ninja
server was running (port 8099 timed out) and none was started; no client was
attached or restarted; nothing was written except this report.

## Executive summary

`/mats` exists in the 1207 build as built-in help entry 15 ("inspect the current
world's materials"). The client-side command dispatcher matches the 4-byte word
`mats` and, in the 9-byte bucket, the word `materials` - both jump to the SAME
handler at VA `0x14006b688` (file `0x6aa88`). The handler is purely local: it never
touches the multiplayer command arrays or any network path, reads only local client
state (the currently held chunk vector, the material registry, the current realm
key) and finally pushes a chat message with the client's own message helper. It has
no privilege, gamemode, realm or mirror gate. It walks every held chunk's 4096
16-bit block states, maps each state to a material id, keeps only a filtered set of
ids, dedupes them through a `BTreeMap`-style structure, resolves names through the
material registry and prints:

- a header rendered from the template `\rmaterials of \xc0\x02:\n\0`
  (file `0x1f350e3` / VA `0x141f374e3`), where the argument is the current realm
  name (literal `home` when the realm-key field `client+0x7fe0` is `-1`), and
- one line per distinct material rendered from
  `\x02  \xc0\x01\n\0` (file `0x1f350f6` / VA `0x141f374f6`).

A hidden argument form `/mats find [name]` also exists (branch at VA
`0x14006b68d`); it diverts into shared search/UI code. Its exact purpose is
UNKNOWN (see section 7). Counts are NOT printed: the histogram is used only as a
sorted, deduplicated set - only its keys are collected.

## 1. Existence

### 1.1 Help table entry 15

The built-in help table (documented in
`.opencode-findings/command-inventory-1207.md`) has 78 `(syntax, description)`
pairs at file `0x1f370b0`. Entry 15 was re-read directly from the 1207 image in
this session:

- `/mats` - `inspect the current world's materials`

Cross-check from the existing inventory,
`.opencode-findings/command-inventory-1207.md:61`:

> `15 /mats                                                - inspect the current world's materials`

and the same file lists `mats` among the dispatcher string immediates,
`.opencode-findings/command-inventory-1207.md:180`:

> `` `help, ctab, time, give, loot, mats, wear, boat, trim, back, kill, echo, goto, hurt, ``

### 1.2 Dispatcher compare (4-byte word)

The top-level dispatcher is one giant function, `.pdata` range RVA
`0x685e0..0x73d0d` (VA `0x1400685e0..0x140073d0d`). It parses the line into a
token array and dispatches by the length of token[0] through a relative jump
table:

- VA `0x140069fee`: `cmp rax, 0xb` (with `rax = len(token[0]) - 1`)
- VA `0x140069ff2`: `ja 0x14006b039` (unknown-command path)
- VA `0x14006a008`: `lea rcx, [rip + 0x1eb1a2d]`
- VA `0x14006a00f`: `movsxd rax, dword ptr [rcx + rax*4]`
- VA `0x14006a013`: `add rax, rcx`
- VA `0x14006a016`: `jmp rax`

The 4-char bucket (index 3) begins at VA `0x14006a694`; inside it the `mats`
compare is at file `0x69ada` / VA `0x14006a6da`:

```
0x14006a6da: cmp dword ptr [r14], 0x7374616d     ; "mats"
0x14006a6e6: je 0x14006b688
```

(`r14` = token[0] data pointer, `r8` = argument count = token count - 1,
`rdi` = token array base, `rdx` = &token[1] - established from the dispatch
prologue at VA `0x140069ff8`: `lea r8, [rbp - 1]`, `lea rdx, [rdi + 0x10]`,
`mov r14, qword ptr [rsp + 0x400]`.)

### 1.3 Second spelling: `materials`

A separate 9-byte compare chain jumps to the same handler. At file `0x6a4ae` /
VA `0x14006b0ae`:

```
0x14006b0ae: movabs rax, 0x6c6169726574616d      ; "material"
0x14006b0b8: xor rax, qword ptr [r14]
0x14006b0bb: movzx ecx, byte ptr [r14 + 8]
0x14006b0c0: xor rcx, 0x73                       ; 's'
0x14006b0c4: or rcx, rax
0x14006b0c7: je 0x14006b688
```

So `/materials` is an alias of `/mats` (it is not listed in the help table).

## 2. Syntax

- `/mats` - documented form, no arguments described (help entry 15). Extra
  arguments are ignored by the handler unless they match the hidden `find` form.
- `/materials` - undocumented alias, identical handler (VA `0x14006b0c7`).
- `/mats find` / `/mats find <name>` - hidden argument form (section 6). No usage
  string for it was found in the binary; no `/mats` usage string exists at all.

No `/mats` entry appears in the two static multiplayer command-name arrays
(inventory section 2), so there is no server-side `/mats`.

## 3. Local vs multiplayer routing

**Local only.**

- The 23-name multiplayer arrays (`.opencode-findings/command-inventory-1207.md:135-142`)
  do not contain `mats` or `materials`. Union quoted there:
  `help, leaderboard, friends, home, list, realm, msg, r, tpa, tpaccept, mute, unmute, clearchat, visit, tp, gamemode, op, deop, kick, ban, unban, time, weather`.
- Discussion of the same behaviour in `docs/CHAT_RESEARCH.md:19-20`:
  > `client intercepted slash commands locally; server-side `/global`, `/world` and`
  > `/friends` are not established workarounds for that client.
- The handler makes no network call and sends no client message. Its only outward
  effect is the chat push at VA `0x14006bd70`:
  ```
  0x14006bd68: mov rcx, qword ptr [rsp + 0x38]    ; client
  0x14006bd6d: mov rdx, r13
  0x14006bd70: call 0x14021c670
  ```
  `0x14021c670` is the same local message helper used for command errors, e.g.
  the unknown-command path at VA `0x14006a670`: `call 0x14021c670`.
- Everything it reads is local client state: chunks at `client+0x9000/0x9008`,
  material registry at `client+0x9130`, realm key at `client+0x7fe0`.

Relevant module: `src/dims/mats.rs` (string at file `0x21b5460` / VA
`0x141b57860`). The module is listed in the dimension subsystem,
`docs/WORLD.md:168`:

> `` `src/dims/{cache,custom,deck,discovered,forms,hell_crystals,hub,mats,recipe,rich,skylands, ``

and in `docs/ENGINE.md:37`:

> `` `hub`, `mats`, `recipe`, `rich`, `skylands`, `streaming`, `themes`, ``

The shader source in the binary also names `dims::mats` constants, e.g. the
comment at file `0x21d582b`: `// a full bucket of a world's water or lava (dims::mats::LIQUID_ONLY):`
- consistent with `dims::mats` being the world material/palette module.

## 4. Handler walk-through (all read-only)

Entry: file `0x6aa88` / VA `0x14006b688`.

### 4.1 First check - hidden `find` argument

```
0x14006b688: test r8, r8
0x14006b68b: je 0x14006b6a3
0x14006b68d: cmp qword ptr [rdi + 0x18], 4     ; token[1].len == 4
0x14006b692: jne 0x14006b6a3
0x14006b694: mov rax, qword ptr [rdx]          ; token[1].ptr
0x14006b697: cmp dword ptr [rax], 0x646e6966   ; "find"
0x14006b69d: je 0x14006caa5
```

### 4.2 Chunk scan

```
0x14006b6a3: mov qword ptr [rsp + 0x358], 0    ; map root A
0x14006b6af: mov qword ptr [rsp + 0x368], 0    ; map root B
0x14006b6c0: mov rsi, qword ptr [rsi + 0x9008] ; client+0x9008 = chunk count
0x14006b6ca: je 0x14006baed                    ; no chunks -> still prints header
0x14006b6d5: mov rbx, qword ptr [rax + 0x9000] ; client+0x9000 = chunk array
0x14006b6dc: shl rsi, 5                        ; 0x20-byte entries
0x14006b706: cmp byte ptr [rbx], 0             ; skip empty chunk entry
0x14006b70b: mov r15, qword ptr [rbx + 8]      ; 4096 x u16 block states
0x14006b720: movzx ecx, word ptr [r15 + r12*2]
0x14006b725: call 0x140b6f690                  ; block state -> material id
0x14006b76c: cmp r12, 0x1000                   ; 4096 cells (16x16x16)
0x14006b773: jne 0x14006b720
```

So the vector at `client+0x9000` has 32-byte entries; each non-empty entry holds a
pointer (+8) to 4096 `u16` block states. Whether this vector is all world chunks
or only the currently streamed/loaded ones is UNKNOWN from this pass (it is the
chunks the client currently holds, so the output can depend on streaming state).

### 4.3 Material filter (per block state)

After `0x140b6f690` returns the material id in `eax`:

```
0x14006b72f: cmp edx, 0x200
0x14006b735: jb 0x14006b74f
0x14006b739: add edx, 0xfffffe00               ; id - 0x200
0x14006b741: cmp dx, 0x25
0x14006b745: ja 0x14006b74f
0x14006b74a: movzx ecx, word ptr [r14 + rcx*2] ; remap table at 0x141faaff6
0x14006b752: add edx, -0x3f
0x14006b755: cmp edx, 0xd
0x14006b758: ja 0x14006b777
0x14006b75a: bt ebp, edx                       ; ebp = 0x2087 (set at 0x14006aaeb)
0x14006b75d: jae 0x14006b777
0x14006b75f: ... call 0x140a56f50               ; keep
0x14006b777: add ecx, 0xffffff7f               ; id - 0x81
0x14006b77d: cmp cx, 0x22
0x14006b781: jbe 0x14006b75f                   ; 0x81..0xa3 keep
```

- Remap table for ids `0x200..0x225`: file `0x1fa8bf6` / VA `0x141faaff6`, 38 `u16`:
  `0x000b 0x000c 0x000d 0x000e 0x0013 0x0014 0x0015 0x0016 0x0017 0x0018 0x0019 0x001a 0x001b 0x001c 0x001d 0x001e 0x001f 0x0020 0x0021 0x0091 0x0092 0x0093 0x0094 0x0095 0x0096 0x0097 0x0098 0x0099 0x009a 0x009b 0x009c 0x009d 0x009e 0x009f 0x00a0 0x00a1 0x00a2 0x00a3`
- Kept after remap: ids in `{0x3f,0x40,0x41,0x46,0x4c}` (mask `0x2087` bits) or
  `0x81..0xa3`.
- Insert call:
  ```
  0x14006b75f: mov rcx, rdi                      ; &map
  0x14006b762: mov edx, eax                     ; original material id
  0x14006b764: call 0x140a56f50
  ```
  `0x140a56f50` walks a tree whose nodes hold `u16` keys at `[node+0xa]` - a
  `BTreeMap`-style insert. The map is only a dedupe/sort set; the counts are never
  read.

### 4.4 Output

After the scan (VA `0x14006baed` / file `0x6aeed`):

```
0x14006baf2: mov rsi, qword ptr [rdi + 0x7fe0] ; realm key field
0x14006bb1f: cmp rsi, -1
0x14006bb23: cmovne rdx, rcx
0x14006bb27: mov dword ptr [rax], 0x656d6f68   ; "home"
```

The same `client+0x7fe0` field is checked by `/seed` (VA `0x14006a87c`:
`cmp qword ptr [rsi + 0x7fe0], -1`). The exact type/format of that field is
UNKNOWN; what is proven is that the literal `home` is used when it is `-1`.

Then:

```
0x14006bb60: call 0x140002900                  ; resolve world name into [rsp+0x1a8]
0x14006bbee: call 0x140425f90                  ; map -> Vec<u16> keys, sorted
0x14006bc17: call 0x140f16ed0                  ; material ids -> display entries, registry at client+0x9130
0x14006bc51: lea rcx, [rip + 0x1ecb88b]        ; -> 0x141f374e3 header template
0x14006bc60: call 0x141e1bd40                  ; render header
0x14006bd1f: lea rcx, [rip + 0x1ecb7d0]        ; -> 0x141f374f6 per-material template
0x14006bd70: call 0x14021c670                  ; push line to chat
```

`0x140425f90` allocates `2 * map_len` bytes and copies each `u16` key
(`0x1404260c5: mov word ptr [rbx + r15*2], ax`), i.e. only keys, no counts.
`0x140f16ed0` allocates display entries and formats material descriptors that
reference strings such as `colours: ` (file `0x21b7f13`) and reads the registry
passed as `client+0x9130` (`0x14006bff8: lea rdx, [rax + 0x9130]`).

Templates (verbatim bytes):

- Header, file `0x1f350e3` / VA `0x141f374e3`:
  `0d 6d 61 74 65 72 69 61 6c 73 20 6f 66 20 c0 02 3a 0a 00`
  = `\rmaterials of \xc0\x02:\n\0`
- Per material, file `0x1f350f6` / VA `0x141f374f6`:
  `02 20 20 c0 01 0a 00` = `\x02  \xc0\x01\n\0`

The `\xc0 NN` bytes are the template engine's argument placeholders (the same
non-ASCII marker convention used for colour codes, e.g. `c2 a7 63` = `§c`).

## 5. Gates

**None found on the /mats path.** The handler reads no privilege flag, gamemode,
realm key, mirror capability or editable flag. The gate fields used by other
commands (`client+0x3790` for `/test`, `client+0x3bc0` for mirror commands - see
`.opencode-findings/owner-identity-gates.md` and
`.opencode-findings/mirror-bypass-1207.md`) do not appear anywhere in the
function range of the handler.

Branches in the path, with addresses:

| branch | address | condition |
|---|---|---|
| find-argument check | `0x14006b68b` `je 0x14006b6a3` | args == 0 -> normal |
| find-argument check | `0x14006b692` `jne 0x14006b6a3` | token[1].len != 4 |
| find-argument check | `0x14006b69d` `je 0x14006caa5` | token[1] == "find" |
| empty chunk vector | `0x14006b6ca` `je 0x14006baed` | client+0x9008 == 0 |
| skip empty chunk | `0x14006b709` `je 0x14006b6f9` | chunk entry byte == 0 |
| filter keep/skip | `0x14006b735/0x14006b745/0x14006b758/0x14006b75d/0x14006b781` | see 4.3 |
| entry sentinel | `0x14006bcec` `je 0x14006c38e` | entry first qword == -1 (loop end) |

Residual UNKNOWN: an input-layer gate that applies to ALL commands (for example
chat being blocked while spectating - the binary contains
`You are spectating, unseen: /gamemode 0 to chat.`) was not exhaustively traced;
the per-command handler itself is ungated.

## 6. Hidden `find` argument (observed, purpose UNKNOWN)

If token[1] is `find` (VA `0x14006b69d` -> `0x14006caa5`):

```
0x14006caa5: mov r15, rsi
0x14006caa8: cmp r8, 1
0x14006caac: jbe 0x14006d2df                    ; "/mats find" (no name)
0x14006cab2: mov rdx, qword ptr [rdi + 0x20]    ; token[2].ptr
0x14006cab6: mov r8, qword ptr [rdi + 0x28]     ; token[2].len
0x14006caba: jmp 0x14006d2ec
0x14006d2df: lea rdx, [rip + 0x1eca217]         ; -> 0x141f374fd "ugly"
0x14006d2e6: mov r8d, 4
0x14006d2ec: lea rdi, [rsp + 0x290]
0x14006d2f7: call 0x141e59b20                   ; build String from the name
0x14006d2fc: movabs rax, 0xfa000000001          ; params {1, 250}
0x14006d306: mov qword ptr [rsp + 0x60], rax
0x14006d328: call 0x140025ae0
```

So `/mats find <name>` (and `/mats find`, defaulting to the literal `ugly`,
file `0x1f350fd`, len 4) builds a two-int parameter block `{1, 250}` and calls
`0x140025ae0`. That callee iterates a numeric range (starts at `1`, upper bound
`250`) and formats text entries; it references dimension/UI strings such as
`strange land`, `InventoryShopAchievementsMapDimensionsLeaderboard` and
`difficulty` / `colours:`. It does not look like a block search. Its exact
meaning is **UNKNOWN**; resolving it would need a full decompile of
`0x140025ae0` or a dynamic test.

## 7. Observable effects

- Chat message header: `materials of <world name>:` (the name is `home` for the
  default realm, or derived from `client+0x7fe0`).
- One chat line per distinct material present in the chunks the client currently
  holds, sorted by material id, rendered from `\x02  \xc0\x01\n\0`.
- Empty world/no chunk data: the header is still printed, with no material lines.
- No file, no network, no inventory or world mutation is performed by the normal
  path.
- `/mats find ...`: diverts to the shared code above; its visible effect is
  UNKNOWN.

## 8. Unknowns

1. **Meaning of the material-id ranges and filter** - what material ids
   `0x3f/0x40/0x41/0x46/0x4c` and `0x81..0xa3` represent, and why the remapped
   `0x0b..0x22` ids are discarded. Would need a cross-reference with
   `material_catalog` data (`src/material_catalog.rs`, string at file `0x21b5360`).
2. **Exact per-line display text** - the `Display` vtable at `0x140352370` and the
   arg struct `{id, 16-byte field}` were not decompiled. Would need a dump of the
   vtable target and `0x140f16ed0`.
3. **`/mats find` semantics** - purpose of `0x140025ae0` and the `{1, 250}`
   params. Would need a full decompile or a dynamic run.
4. **World-name resolution for non-home realms** - the representation of
   `client+0x7fe0` is not established; only the `-1 -> "home"` default is proven.
5. **Chunk vector scope** - whether `client+0x9000/0x9008` is all chunks of the
   world or only streamed-in ones (the output is a snapshot of loaded data).
6. **Upstream input gate** - whether any global gate (e.g. spectator chat lock)
   blocks `/mats` before dispatch; the handler itself is ungated.
7. **Counts** - the histogram values are computed but never read; no count or
   percentage is printed in the path analysed.

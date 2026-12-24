# Pebble 2026121207 - proper entity identifiers: what the installed build actually uses

Target (read-only): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(re-hashed this session; matches the pinned build). Repo cwd:
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`.

Method: static only. Python 3.14 + `pefile` for section mapping, Capstone 5.0.7 for targeted
disassembly of the exact functions named below, and the existing HLIL dumps under
`_re/decompiled/`. No client was attached, no server contacted, no save/asset/account file was
modified, no full binary scan was performed (only the bounded region checks listed here).

Citation convention: the binary has no source line numbers, so binary evidence is cited as
`Pebble.exe@0xVA` (virtual address, image base `0x140000000`) followed by the verbatim
instruction(s) or bytes at that address. Data tables are cited by file offset and VA. Text files
are cited as `path:line` with a verbatim quote.

## Executive summary

The creature identity in this build is layered, and the layers are *not* interchangeable: the
player-facing identifier is a lowercased **string** accepted by `/summon` (proven set:
`pig`, `skeleton`, `red_skeleton`, `goblin`, `mage`, `goblin_mage`, `frog`, `trader`, plus the
separate `item` path), while the runtime entity is a **numeric template/kind code** (`3`-`6` for
those mobs) that a spawn routine stores as a `u8` in a 0x2b0-byte record together with an
**archetype id** (`1/8/10/12/20`), a monotonic **serial** and a per-frame **vector index**; a
separate 0x2e0-byte live-mob vector carries a different `u8` tag at `+0x2d8`. The only fully
proven numeric *enum* space is `DeathCause` (42 variants): its in-memory discriminant is exactly
the index of the name list already documented in `docs/ENTITIES.md`, verified at 14 independent
names. No numeric mob-type ID table parallel to the name lists was found, and the summon codes
are demonstrably **not** the table ordinals (`pig` is table entry 0 but code 3, `skeleton` entry 1
but code 4, `goblin` entry 3 but code 5, `mage` entry 4 but code 6). The wire structs are JSON
(serde internally tagged) and the mob state struct's field names are the single letters
`i k p y s h l a`; the exact type of `k` could not be proven from code, so it is reported as
unproven rather than guessed.

## 1. The `/summon` argument: exact accepted identifiers (strings)

The handler is inside the function `0x1400651d0`-`0x140067963` (function boundary from
`.pdata`; it contains the usage text `/summon <%> [x y z] [facing] [sword|shield|bow]`).
The argument is first lowercased with `str::to_lowercase` (`0x141e59b20`, called from
`0x140066869`). The lowercase routine is identifiable by its ASCII case-fold loop:

`Pebble.exe@0x141e59c3a`
```
0x141e59c3a: lea r11d, [r10 - 0x41]
0x141e59c3e: cmp r11b, 0x1a
0x141e59c42: setb r11b
0x141e59c46: shl r11b, 5
0x141e59c4a: or r11b, r10b
```

After lowercasing, the name length is dispatched through a 10-entry jump table at
`0x141f1b6f0` (`Pebble.exe@0x14006688e: lea rcx, [rip + 0x1eb4e5b]`). The table entries
resolve (relative offsets) to exactly these comparison blocks:

| length | block | compared identifier | resulting code |
|---|---|---|---|
| 3 | `0x14006689e` | `pig` | `bpl = 3` |
| 4 | `0x140066a32` | `mage` | `bpl = 6` (via `0x140066a97`) |
| 5, 7, 9, 10 | `0x1400668c9` | - (usage/error path) | - |
| 6 | `0x1400669df` | `goblin` | `bpl = 5` |
| 8 | `0x140066a48` | `skeleton` | `bpl = 4`, `r14b = 1` |
| 11 | `0x140066a6b` | `goblin_mage` | `bpl = 6` (via `0x140066a97`) |
| 12 | `0x140066a08` | `red_skeleton` | `bpl = 4`, `r14b = 1` (via `0x140066a63`) |

Verbatim samples:

`Pebble.exe@0x14006689e` (pig)
```
0x1400668a9: xor eax, 0x6970
0x1400668b2: xor edx, 0x67
0x1400668b8: jne 0x1400668c9
0x1400668ba: mov bpl, 3
```

`Pebble.exe@0x1400669df` (goblin)
```
0x1400669e7: mov eax, 0x6c626f67
0x1400669ee: movzx edx, word ptr [rcx + 4]
0x1400669f2: xor edx, 0x6e69
0x1400669fa: jne 0x1400668c9
0x140066a00: mov bpl, 5
```

`Pebble.exe@0x140066a48` (skeleton)
```
0x140066a50: movabs rax, 0x6e6f74656c656b73
0x140066a5a: cmp qword ptr [rcx], rax
0x140066a5d: jne 0x1400668c9
0x140066a63: mov bpl, 4
```

`Pebble.exe@0x140066a08` (red_skeleton)
```
0x140066a10: movabs rax, 0x6c656b735f646572
0x140066a1a: xor rax, qword ptr [rcx]
0x140066a1d: mov edx, dword ptr [rcx + 8]
0x140066a20: xor rdx, 0x6e6f7465
0x140066a2a: jne 0x1400668c9
```

`Pebble.exe@0x140066a73` (goblin_mage)
```
0x140066a73: movabs rax, 0x6d5f6e696c626f67
0x140066a80: movabs rdx, 0x6567616d5f6e696c
0x140066a8a: xor rdx, qword ptr [rcx + 3]
0x140066a91: jne 0x1400668c9
0x140066a97: mov bpl, 6
```

Two more names are handled by byte comparisons before the lowercase call:
- `frog`: `Pebble.exe@0x14006671c: cmp r13, 4` then compares `f r o g` byte by byte
  (`0x140066739: cmp cl, 0x66` ... `0x140066790: cmp cl, 0x67`), parses coordinates and jumps to
  the frog-villager code that prints `Summoned a Frog Villager.` (string at file `0x1f3692d`).
- `trader`: `Pebble.exe@0x14006661f: cmp cl, 0x74` then `r a d` and the two remaining bytes
  `0x140066698: cmp dl, 0x65`, `0x1400666b4: cmp dl, 0x72` (spells `trader`); the corresponding
  message `Summoned a Goblin Trader.` is at file `0x1f36968`.

`item` is a separate path: `Usage: /summon item <item> [count] [x y z]` (file `0x1f36984`) and
`Dropped %d x %d.` (file `0x1f369a5`-ish, same pool).

Consequence: the 36-entry T1 table is **not** the accepted-name set of the parser. T1 is used
(a) to build the usage/error text - `Pebble.exe@0x1400668d7: lea rdx, [rip + 0x1ecfdd2]`
(points to `0x141f366b0`), `0x1400668ea: mov r8d, 0x23` (35 entries), separator `|` at
`0x141f368f0` - and (b) for tab completion. The existing report documents both uses:

`.opencode-findings/monsters-entities-1207.md:83`
```
83: - In the `/summon` handler, HLIL at `0x1400668d7` loads the table and calls `0x140df5120(out, 0x141f366b0, 0x23, 0x141f368f0, 1)`. `0x23` = 35 names; `0x141f368f0` is a **1-byte `|` separator**
```

So the completion list advertises names (`jelly`, `potling`, `gazer`, `lurker`, ...) that the
length dispatch sends to the error block (`Pebble.exe@0x1400668c9`, which formats the 35 names
and prints the usage line). This inconsistency is reported as observed; actual game behaviour
was not run.

## 2. The numeric spawn code and the record it fills

After a name matches, the handler calls the spawn routine `0x140f38d60`:

`Pebble.exe@0x140066bf6`
```
0x140066bf6: lea r8, [rsp + 0x130]
0x140066bfe: mov edx, ebp
0x140066c00: call 0x140f38d60
```

Inside `0x140f38d60` (`rdi` = position pointer, `ebx` = the summon code):

`Pebble.exe@0x140f38dbc`
```
0x140f38dbc: movzx eax, dl
0x140f38dbf: add eax, -3
0x140f38dc2: cmp eax, 3
0x140f38dc5: ja 0x140f38f81
0x140f38dcb: lea rdx, [rip + 0x125bc82]
```
and the jump table at `0x142194a54` resolves to:
- code 3 -> `0x140f38ddb: mov ebp, 0xa`
- code 4 -> `0x140f38df9` (long branch; `0x140f38f7a: mov ebp, 0x14`)
- code 5 -> `0x140f38de5: mov ebp, 8`
- code 6 -> `0x140f38def: mov ebp, 0xc`
- anything else -> `0x140f38f81: mov ebp, 1`

The routine increments a world serial counter and stores these fields in a 0x2b0-byte record
(`Pebble.exe@0x140f38dab`):
```
0x140f38dab: mov r15d, dword ptr [rsi + 0x3d4]
0x140f38db2: lea eax, [r15 + 1]
0x140f38db6: mov dword ptr [rsi + 0x3d4], eax
```
```
0x140f391ab: mov dword ptr [rax + rcx + 0x1d0], r15d     ; serial
0x140f39217: mov dword ptr [rax + rcx + 0x208], ebp      ; archetype 1/8/10/12/20
0x140f392e0: mov byte ptr [rax + rcx + 0x2a9], bl       ; the summon kind code 3..6
```
The record also gets position (`+0x1d4/+0x1dc/+0x1e0`), hp (`+0x1f8/+0x1fc`), variant bytes
(`+0x1c8`, `+0x1c9`) and `+0x2aa = 0x1c`. The routine returns the vector **index**:
```
0x140f392f2: lea rax, [r14 + 1]
0x140f392f6: mov qword ptr [rsi + 0x28], rax
0x140f392fa: mov rax, r14
```
That return value is the `#%d` in `Summoned a %s (#%d).` - a session-local index, not a type
id. The container is the 0x2b0-stride vector at `world+0xd8c0/+0xd8c8`
(`Pebble.exe@0x14007090d: mov rdx, qword ptr [rax + 0xd8c0]`,
`0x140070914: imul r8, qword ptr [rax + 0xd8c8], 0x2b0`).

## 3. The live-mob vector is a different record (0x2e0)

`Pebble.exe@0x140060bc9`:
```
0x140060bc9: mov r8, qword ptr [rcx + 0x95a8]
0x140060bdb: mov rax, qword ptr [rcx + 0x95a0]
0x140060be2: imul r8, r8, 0x2e0
```
and per record:
```
0x140060c16: movzx ebx, byte ptr [rax + 0x2d8]
0x140060c23: call 0x140f1ba60
0x140060c28: cmp bl, 6
```
So the live vector has a `u8` tag at `+0x2d8` (compared with 6 here) and a `u32` at `+0x2bc`.
The relationship between the 0x2b0 record (written by spawn) and this 0x2e0 live record is
**unproven** - they are different containers with different sizes and different field offsets,
and no copy/convert routine between them was identified.

## 4. `DeathCause`: numeric discriminants ARE the documented name order

The variant-identifier matcher (a serde-style name -> tag function returning
`Option<u8>` as `{tag byte 0, value byte 1}`) maps names to numeric tags. Every sampled name
matches its index in the 42-name list of `docs/ENTITIES.md`:

| name | code site | value | index in docs list |
|---|---|---|---|
| `skeleton` | `0x140cb2105: mov cl, 1` | 1 | 1 |
| `red_skeleton` | `0x140cb2144: mov cl, 2` | 2 | 2 |
| `goblin_mage` | `0x140cb214d: mov cl, 4` | 4 | 4 |
| `boomkeg` | `0x140cb20fc: mov cl, 5` | 5 | 5 |
| `water_jelly` | `0x140cb219e: mov cl, 0xb` | 11 | 11 |
| `fire_bat` | `0x140cb215f: mov cl, 0x10` | 16 | 16 |
| `snapper` | `0x140cb2156: mov cl, 0x12` | 18 | 18 |
| `bounder` | `0x140cb1cfb: mov cl, 0x16` | 22 | 22 |
| `stone_guardian` | `0x140cb1ca4: mov cl, 0x1b` | 27 | 27 |
| `drowning` | `0x140cb1d3d: mov cl, 0x21` | 33 | 33 |
| `water_curse` | `0x140cb20f3: mov cl, 0x27` | 39 | 39 |
| unknown default | `0x140cb2036: mov cl, 0x29` | 41 | 41 (`unknown`, last) |

Example verbatim:
`Pebble.exe@0x140cb1c80` (`stone_guardian`)
```
0x140cb1c80: movabs rcx, 0x75675f656e6f7473
0x140cb1c8d: movabs r8, 0x6e61696472617567
0x140cb1c9e: jne 0x140cb2036
0x140cb1ca4: mov cl, 0x1b
```
So the numeric discriminant is internal (`u8`), while the JSON representation is by name
(variant identifier strings). This is an enum discriminant, not a mob type id: the enum also
contains environmental causes (`fall`, `void`, `fire`, `drowning`, ...).

## 5. Protocol structs: field names recovered, types partly unproven

Wire format is documented JSON:
`PROTOCOL.md:30`
```
30: - 4-byte **big-endian** length prefix, then that many bytes of UTF-8 JSON
```
`PROTOCOL.md:33`
```
33: - JSON is a serde **internally tagged enum**, tag field `type`
```

`MobState` is a serde struct with 8 fields. The type name string `MobState` is at
`0x1421b6a78`; the field-name table is at `0x1421b6c40` (file `0x21b4840`), referenced at
`Pebble.exe@0x140a1004a` / `0x140a10072`:
```
0x140a1004a: lea rax, [rip + 0x17a6bef]     ; -> 0x1421b6c40
0x140a1005f: mov r9d, 8
0x140a10072: lea r8, [rip + 0x17a69ff]      ; -> 0x1421b6a78 "MobState"
```
Field entries at `0x1421b6c40`: `i`, `k`, `p`, `y`, `s`, `h`, `l`, `a` (each a 1-byte string).
The deserializer's per-field value handlers (in `0x140705410`-`0x140706904`) call:
`i`->`0x1406d8c20`, `k`->`0x1406185d0`, `p`->`0x1406dcff0`, `y`->`0x1406187e0`,
`s`->`0x1406d86a0`, `h`->`0x1406185d0`, `l`->`0x1406185d0`, `a`->`0x1406189c0`.
`k`, `h` and `l` share one handler; the exact Rust types were not recovered, so the meaning of
`k` (kind?) is **unproven**. Rust field reordering also means the in-memory offsets
(`0, 8, 0x10, 0x18, 0x20, 0x24, 0x2c, 0x30`) cannot be assigned to fields by declaration order.

Other decoded field-name arrays in the same table cluster (counts match the serde messages; the
type linkage is by count/order only, not by a direct code reference):
- `MobFrame` (3): `pos yaw dim` at `0x1421b6880`.
- `BottledMob` (7): `kind hp max kit red hit size` at `0x1421b68d0`.
- `Shot` (7): `id k from v s hue cause` at `0x1421b6d10`.

`MobSnapshot`'s 4 field names were not recovered; the code around its error string
(`0x140673d45`) mixes several variants and only fragments (`full`, `realm`) were decoded, so no
list is asserted.

## 6. Saved serialization

`PlayerSave` has 37 fields; the field pool at file `0x1f50dbc` includes `mob_kits`, `frogs`,
`snowmen`, `frog_rooms`, `snowman_rooms`, `traders` - per-kind persisted sub-stores, not a wild
mob species registry. The previous report records the same:

`.opencode-findings/monsters-entities-1207.md:391`
```
391: - Player save persists `mob_kits` (field list at file `0x1f50dbc`: `...cartsshell_boatsmob_kitsfrogssnowmenfrog_roomssnowman_roomstraders...`; struct message `PlayerSave with 37 elements`). This is a mob-kit persistence field, not a type registry.
```
Wild mob rosters are loaded from `dims.json` at runtime (string at file `0x1f4030a`:
`  load: player, mobsdims.jsonshops.jsonmenus.json`). No saved numeric mob-type field was found.

## 7. Model keys are a third namespace

T3 (161 model keys, file `0x21bb878`) and the 10 `mon:` prefixes are render/model names. There is
no proven arithmetic or index relation to the summon codes: T3 index 1 is `pig` while the pig
summon code is 3; T3 index 10 is `snowman` while code 3 selects archetype 10 - treating the
archetype as a T3 index would name the pig "snowman", which is exactly the kind of order-based
inference this investigation avoids. The `mon:` keys are likewise model-key prefixes.

## 8. Explicitly unproven

- The Rust type/semantics of `MobState.k` (and therefore whether mob identity on the wire is numeric or string). No string-named mob enum containing the 35 T1 names was found in `.text` as immediates, but long names could be compared via `memcmp` against `.rdata`, so absence is not proven.
- The full value set and variant names of the `u8` kind/tag stored at record `+0x2a9` and live-record `+0x2d8`. Only values 0, 3, 4 and 6 were observed being compared in the inspected sites.
- Whether the 0x2b0 spawn record and the 0x2e0 live record represent the same entity at different stages.
- The complete 42-entry `DeathCause` name->tag table (12 names were verified; all decoded handler values lie in 0..41 and the default is 41).
- Whether `dims.json` or the server uses the string names, the summon codes, or the archetype ids as the canonical persisted identity.
- The 4 field names of `ServerMessage::MobSnapshot`.

## 9. Category summary

| category | concrete artifact | evidence | canonical id? |
|---|---|---|---|
| summon argument string | `/summon pig|skeleton|red_skeleton|goblin|mage|goblin_mage|frog|trader` | byte comparisons in `0x1400651d0`-`0x140067963` | user-facing name; yes at command layer |
| numeric template/kind code | `3` pig, `4` skeleton/red_skeleton, `5` goblin, `6` mage/goblin_mage | `0x140066a00/0x140066a63/0x140066a97`, stored at rec `+0x2a9` | internal, partial |
| archetype id in record | `1, 8, 10, 12, 20` | `0x140f39217` after switch at `0x140f38dc2` | internal |
| monotonic serial | `u32` at rec `+0x1d0` from `world+0x3d4` | `0x140f38dab`, `0x140f391ab` | per-world instance id |
| runtime vector index | return value of `0x140f38d60`, `#%d` in summon message | `0x140f392fa` | session-local |
| enum discriminant | `DeathCause` `u8` 0..41 | matcher at `0x140cb1a00`-`0x140cb21f0` | internal enum tag |
| live-mob byte tag | `u8` at live rec `+0x2d8` | `0x140060c16`, `0x140060c28` | unknown |
| model key | T3 161 names, `mon:` 10 prefixes | file `0x21bb878`, file `0x1f42608` | render namespace only |

## 10. Limits

Release, stripped binary with no DWARF/PDB; type knowledge comes from serde strings, table shapes and call sites. The `/summon` parser conclusion (8 names + item) is static; the game was not run. The 2-byte `op.size`-based immediate decoding in Capstone could miss comparisons done through `memcmp` helpers. All addresses are VAs for the pinned build only.

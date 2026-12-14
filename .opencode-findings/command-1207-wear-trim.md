# `/wear` and `/trim` - Pebble 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`, 40,893,440 bytes,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610` (re-hashed in this session).
The repo-root `Pebble.exe` is the older 2026121206 build; every address here is for 1207.

Method: read-only static analysis. An already-running headless Binary Ninja session had the 1207
binary open and was queried read-only (HLIL, linear disassembly, raw strings); no new analysis was
started. All claims were then re-checked at byte level with capstone/pefile over the same file
(non-destructive, no client attached, no file written except this report). Addresses are image-base
VAs (`0x140000000`). For `.text` the file offset is VA − `0x140000c00`; for `.rdata` it is
VA − `0x140002400`.

## Executive summary

Both commands exist in 2026121207 as **local client commands** in the 78-entry help table
(entries 23 and 24) and in the local command dispatcher. `/wear` (`sub_140080220`) equips an item
into its equipment slot(s) and has three hard-coded cape shortcuts (`gold_cape`, `early_days_cape`,
`pebble_cape`). `/trim` (`sub_14007f590`) writes the stack `trim` field of the matching equipment
slot(s); it accepts `none/off/clear`, `world` (alias `mystical`, `world_trim`), `bound`
(alias `bound_trim`), or a validated gear-effect id, and targets `all` (default), `hand`, `armor`,
`shield`, `ring`, `cape`/`back`, `accessory`. Neither handler contains any privilege, gamemode,
realm or mirror check, and neither sends a network message: they mutate the local inventory
(`client+0x6d50`), play a local sound and print local chat. Server-side synchronisation of the
resulting inventory change is **UNKNOWN** from these functions. The exact set of 60 trim effect
names is loaded at runtime into a record array; only the static 60-entry index table survives.

## 1. Existence and dispatch

### 1.1 Help table

The built-in help table lists both commands (1207 help descriptor strings):

- entry 23: `/wear <item>` - "put on armor, a ring or a bag" (VA `0x141f38614`, duplicate copy at
  `0x142157b44`).
- entry 24: `/trim <effect-id|world|bound|none> [slot]` - "set a trim on hand, armor, shield, ring,
  cape, or all" (VA `0x141f3863d`, duplicate copy at `0x142157b6d`).

Recorded in `.opencode-findings/command-inventory-1207.md:69`:

```
23 /wear <item>                                         - put on armor, a ring or a bag
24 /trim <effect-id|world|bound|none> [slot]             - set a trim on hand, armor, shield, ring, cape, or all
```

(`.opencode-findings/command-inventory-1207.md:69-70`; same table in `docs/ITEMS.md:187` for the
`/trim` usage form: `Usage: /trim <effect-id|world|bound|none> [hand|armor|shield|ring|cape|all]`.)

### 1.2 Dispatcher

Inside the local command dispatcher (`cmp dword [r14], imm32` chain, `.text` file `0x69a94`):

```
file 0x69aec  41 81 3e 77 65 61 72  0f 84 e9 18 00 00   cmp dword [r14], 'wear' ; je 0x14006bfe2
file 0x69b13  41 81 3e 74 72 69 6d  0f 84 d4 3c 00 00   cmp dword [r14], 'trim' ; je 0x14006e3f4
```

(hexdump of the 1207 file; VA `0x14006a6ec` and `0x14006a713`).

The `je` targets are stub blocks that call the real handlers:

```
0x14006bfe2  mov rcx, rsi ; call 0x140080220 ; jmp 0x14006c761        (/wear)
0x14006e3f4  mov rcx,[rsp+0x38] ; mov rdx,r15 ; mov r8,[rsp+0x40] ; call 0x14007f590  (/trim)
```

A full `call rel32` scan of `.text` finds exactly one call site for each handler
(`0x14006bfe5` → wear, `0x14006e401` → trim), i.e. the dispatcher is the only caller - there is no
second, gated entry point.

## 2. `/wear <item>` - handler `sub_140080220`

### 2.1 Syntax strings

| string (bytes) | VA | reference |
|---|---|---|
| `§cUsage: /wear <item>` (len 0x16 = 22) | `0x141f3a215` | printed when arg count r8 == 0 (`0x140080234 test r8,r8; je 0x1400802c2`, `lea rdx,[rip+0x1eb9f4c]` at `0x1400802c2`, `mov r8d,0x16` at `0x1400802c9`) |
| `/wear ring [adjective]` (len 0x16) | `0x141f3e850` | fallback usage for the ring creator (`lea rax,[rip+0x1ebe202]` at `0x140080647`, stored as the usage literal passed to `0x14013f2f0` at `0x14008066e`) |
| `§7Wearing §f<name>§7.` (format) | `0x141f3a234` | chat after normal equip (`lea rdx,[rip+0x1eb9de5]` at `0x140080448`, print call `0x14008046e`) |
| `§7Wearing §d<name>§7.` (format) | `0x141f3e866` | chat after ring creation (`lea rdx,[rip+0x1ebdfd9]` at `0x140080886`, print call `0x1400808da`) |
| `§cUnknown item '<name>'.` | `0x141f37fa8` | item-token lookup failed (`0x1400804b8 je 0x14008050d`, `lea rdx,[rip+0x1eb7a7b]` at `0x140080526`) |
| `§c<name> isn't something you wear.` | `0x141f3a24a` | known item but no equipment slot (`lea rdx,[rip+0x1eb9c4c]` at `0x1400805f7`) |

The help-table description is the only place that mentions a bag: the handler itself has no bag
branch beyond whatever slot keys `sub_1410760c0(item_id)` returns.

### 2.2 Hard-coded cape names (before the item lookup)

Argument 1 is length-dispatched (`0x140080262 mov rcx,[rsp+0x48]; mov rax,[rsp+0x50]`):

- len 9 → `gold_cape` (`0x140080478`, compare `0x7061635f646c6f67` + byte `'e'`) → variant 0
- len 11 → `pebble_cape` (`0x1400802e8`, compare `0x635f656c62626570` / `0x657061635f656c62` at +3) → variant 2
- len 15 → `early_days_cape` (`0x140080286`, compare `0x61645f796c726165` / `0x657061635f737961` at +7) → variant 1

All three take the same branch (`0x140080326`): they write the "selected/wearing" record at
`client+0x6de8`:

```
0x14008035f  mov qword [rsi+0x6de8], 0
0x14008036a  mov dword [rsi+0x6df0], edi        ; 0/1/2 cape variant
0x140080370  mov dword [rsi+0x6df4], 6          ; slot 6
0x14008037a  mov qword [rsi+0x6df8], 0x10129    ; id 0x129 (=297 'cape'), n=1
```

and refresh the previous slot via `0x14107b930` / `0x1401cd440`. The display name is chosen from
two 3-entry tables indexed by the variant: length bytes at `0x141f49fc0` (`09 0f 0b`) and pointers
at `0x141f4aef0` (`0x141f489a4`, `0x141f489ad`, `0x141f489bc`) → `Gold Cape`, `Early Days Cape`,
`Pebble Cape` (read verbatim: `Gold CapeEarly Days CapePebble CapeGolden Pickax`).

*Inferred:* slot value 6 matching the 6th `Inventory` field (`cape`) in the serialized field run
`main backpack quiver armor ring shield cape …` (`docs/ITEMS.md:112-117`), and `0x10129` being
packed `{id:297, n:1}`. Both are consistent but not independently proven.

### 2.3 Ring path

If the looked-up item id is `0x255` (597, `ring` - `docs/ITEMS.md:615`), the handler parses the
remaining words as an adjective (`0x141317960` at `0x1400804e3`), builds a ring with
`0x14013f2f0` (`0x14008066e`, usage `/wear ring [adjective]`), stores it in the struct at
`client+0x6ea8`, plays `inv_equip`, and prints `§7Wearing §d<name>§7.`.

### 2.4 General item path

`sub_1410b9680(name)` at `0x1400804b1` resolves the item token. Then:

1. `sub_1410760c0(item_id)` returns candidate equipment slot keys (16-byte entries).
2. The loop `0x140080596`-`0x1400805b4` checks each key against the inventory
   (`sub_14107c5e0`) and stops on an existing non-empty match.
3. If no slot exists, the first candidate key is used; if none is valid, print
   `§c<name> isn't something you wear.`.
4. The stack `{id, n=1}` is written with `sub_14107c8a0` (`0x140080987`).
5. Special case `0x256` (598, `world_trim` - `docs/ITEMS.md:616`): the extra dword written at
   `[rsp+0x48]` is set to 1 (`0x140080967 cmp ebp,0x256; jne 0x140080977; mov dword [rsp+0x48],1`).
   The meaning of this flag is **UNKNOWN**.
6. Sound `inv_equip` (`0x141f3a22b`, `lea rdx,[rip+0x1eb99d9]` at `0x14008084b`) and chat
   `§7Wearing §f<display name>§7.`.

### 2.5 Gates

No privilege, gamemode, realm, mirror, operator or world-kind check appears anywhere in
`sub_140080220` (whole function disassembled, 485 instructions). The only branches are: no args
(usage), item lookup success, ring id, slot found, and the `world_trim` flag.

## 3. `/trim <effect-id|world|bound|none> [slot]` - handler `sub_14007f590`

### 3.1 Syntax strings

| string (bytes) | VA | reference |
|---|---|---|
| `§cUsage: /trim <effect-id|world|bound|none> [hand|armor|shield|ring|cape|all]` (len 0x4e = 78) | `0x141f3a113` | no args (`0x14007f5a6 test r8,r8; je 0x14007f620`, `mov r8d,0x4e` at `0x14007f627`); also when no slot selector was parsed (`0x14007fb98`-`0x14007fba8`) |
| `§cUnknown trim '<id>'.` | `0x141f3a161` | effect-id validator rejected the name (`0x14007f7e6 lea rdx,[rip+0x1eba974]`, print `0x14007f820`) |
| `§7Nothing to change (tools, weapons, shields and armor take trims).` (len 0x44) | `0x141f3a178` | zero slots were changed (`0x14007fef0 lea rdx,[rip+0x1eba281]`, `mov r8d,0x44`) |
| `trim_on` / `trim_off` | `0x141f3a1bc` / `0x141f3a1c3` | sound id, `cmove` on source==0 at `0x14007fdfd`-`0x14007fe16` |
| `§7Took the trim out of <slot>.` | `0x141f3a1f8` | feedback when source == 0 |
| `§7Put the §b<trim>§7 into <slot>.` | `0x141f3a1da` | feedback when source != 0 |
| `thing` … ` things` (count fragment) | `0x141f3a1d0` | used for the multi-slot feedback (`0x14007ff20`) |

### 3.2 Trim source parsing

Argument 1 length gate `0x14007f5e5 add rax,-3; cmp rax,0xa; ja 0x14007f723`: lengths 3-13 go
through the 11-entry jump table at `0x141f6be50` (`0x14007f5f3 lea rcx,[rip+0x1e9c856]`,
`movsxd rax,[rcx+rax*4]; add rax,rcx; jmp rax`); longer names go directly to the effect-id
validator.

| source string | length | branch | stored `r12d` |
|---|---|---|---|
| `off` | 3 | `0x14007f603` → `0x14007f6b8` | 0 |
| `none` | 4 | `0x14007f6b0` → `0x14007f6b8` | 0 |
| `clear` | 5 | `0x14007f648` → `0x14007f6b8` | 0 |
| `world` | 5 | `0x14007f65a` → `0x14007f857` | 1 |
| `bound` | 5 | `0x14007f670` → `0x1400800cb` | 2 |
| `mystical` | 8 | `0x14007f68b` → `0x14007f857` | 1 |
| `world_trim` | 10 | `0x14007f6e2` → `0x14007f857` | 1 |
| `bound_trim` | 10 | `0x14007f706` → `0x1400800cb` | 2 |
| `mystical_trim` | 13 | `0x14007f6ce` → `0x14007f857` | 1 |
| any other name | any | `0x14007f729 call 0x141286360` | effect id |

For an effect id, `sub_141286360` returns `(bool ok, u16 id)`; on success the stored value is
`0x80000000 | (hash32<<10) | id` (`0x14007f7a6 movzx r12d,dx` … `0x14007f7ad or r12d,0x80000000`),
where `hash32` hashes a client state word (`[r13+0x8100]`, or `[r13+0xe948]` when
`[r13+0x7fe0] == -1`). On failure: `§cUnknown trim '<id>'.`

### 3.3 Trim effect registry (partially resolved)

`sub_141286360` is a case-insensitive name lookup over a **60-entry table**:

```
0x14128637e  lea r11,[rip+0xfa70d3]        ; table VA 0x14222d458
0x1412863b0  add r13,0xc
0x1412863b4  cmp r13,0x2d0                 ; 60 entries * 12 bytes
0x1412863c1  movzx esi,word [r13+r11]      ; 1-based index into a record array
0x1412863e9  imul rax,rax,0x38             ; record stride 0x38
0x1412863ed  add rax,[rip+0xbfd0f4]        ; runtime record-array base
0x1412863f4  mov r15,[rax+8]               ; name pointer
0x1412863f8  mov rbp,[rax+0x10]            ; name length
```

The record array is runtime-populated (pointer at `[rip+0xbfd0f4]`, count at `[rip+0xbfd109]`), so
the 60 actual names are not present statically. The comparison strips a `gear-effect-` prefix:

```
0x14128640b  movabs rdx,0x6666652d72616567   ; "gear-eff"
0x14128641c  xor rdx,0x2d746365              ; "ect-"
```

so the trim effect names are gear-effect ids. The static index table at `0x14222d458` (60 u16,
1-based) is:

```
1, 2, 3, 4, 26, 31, 42, 152, 153, 154, 156, 160, 168, 276, 301, 326, 351, 352, 353, 354,
357, 371, 381, 382, 401, 402, 423, 431, 432, 447, 448, 451, 452, 461, 469, 474, 481, 483,
484, 486, 487, 531, 532, 547, 551, 611, 612, 616, 621, 631, 632, 641, 642, 643, 651, 655,
661, 662, 676, 691
```

The binary also embeds a 1000-entry `"id": "gear-effect-…"` JSON catalogue (first entries
`silk-touch, midas-touch, flame-touch, gravel-reader, core-sample, timber-peeler, fossil-brush,
lumen-catcher, …` at file `0x1fd4540` onward). **INFERRED only:** if the runtime array preserves
that JSON order, the 60 trim effects would be the JSON entries at those indices-1 (first few:
`silk-touch, midas-touch, flame-touch, gravel-reader, ore-lantern, vein-terminus, ore-moth,
bright-warning, work-rhythm, hard-stop, …`). This is unproven: the loader may filter or reorder.

Trim display names are hard-coded next to `0x14218d75e`:
`World Trim`, `Bound`, `Soulbound`, `Heart Mending`, `Mana Mending`, `Gold Mending`
(the first two are used for source 1 and 2: `0x14007ffbc lea rcx,[rip+0x210d79b]` → `0x14218d75e`,
`0x14007fee6 lea rcx,[rip+0x210d882]` → `0x14218d768`). Other effect ids get their name from
`sub_1412883e0` (`0x14007ffcd`).

### 3.4 Slot selectors

With a single argument (`r15 == 1`, `0x14007f875`) the slot list defaults to `all`
(`0x14007f87b`-`0x14007f8d3`: allocates `"all"`, 3 bytes). Otherwise argument 2 is parsed
(`0x14007f8dd lea rcx,[rsp+0x58] … call 0x141e59b20`). Each selector entry is 16 bytes and the
accepted names append:

| name | branch | entries appended (class, value) |
|---|---|---|
| `all` | `0x14007f926`/`0x14007f996`/`0x14007fa4e`/`0x14007fad4`/`0x14007fbcf` | hand, armor[0..3], shield, ring, cape |
| `hand` | `0x14007f918` → `0x14007f93b` | (0, `[client+0x70b8]`) |
| `armor` | `0x14007f97e` → `0x14007f9af` | (4,0),(4,1),(4,2),(4,3) |
| `shield` | `0x14007fa34` → `0x14007fa63` | (3, -) |
| `ring` | `0x14007faef` → `0x14007faff` | (5, -) |
| `cape` | `0x14007faef` → `0x14007faff`, then `0x14007fb4e` → `0x14007fb62` | (5, -) **and** (2, -) |
| `back` | `0x14007fb4e` → `0x14007fb62` | (2, -) |
| `accessory` | `0x14007fab4` → `0x14007faff` | (5, -) |

So the usage line's `[hand|armor|shield|ring|cape|all]` is not exhaustive: `back` and
`accessory` are also accepted, and `cape` targets both the ring and cape classes. Class meanings
are read from the code: 0 = hand, 2 = cape/back, 3 = shield, 4 = armor index, 5 = ring
(the exact `Inventory` field each class resolves to is not proven - only cape = index 6 is shown by
the `/wear` cape path).

### 3.5 Apply loop and gates

`0x14007fbf2`-`0x14007fd33` iterates the selectors:

- slot lookup `sub_14107c5e0` (`0x14007fc78`); empty slots are skipped (`0x14007fc85`/`0x14007fc92`).
- item class byte `[item_record+0x20]` must be ≤ 0xf and have a bit in mask `0x9598`
  (`0x14007fc9e`-`0x14007fcaf`: `movzx eax,byte [rax+0x20]; cmp eax,0xf; ja skip; mov ecx,0x9598;
  bt ecx,eax; jae skip`). Bits set in `0x9598`: 3,4,7,8,10,12,15. The meaning of the class byte is
  **UNKNOWN**.
- a slot already holding the requested trim is skipped (`0x14007fcb1 cmp [rsp+0x7c],r12d; je skip`).
- for an effect id (`r12d != 0`) `sub_140ea9cd0(trim, item_id)` must accept it for that item
  (`0x14007fcbd`-`0x14007fcc9`); otherwise the slot is skipped.
- on success the slot is written with `sub_14107c8a0` (`0x14007fd2a`) and a counter is incremented
  (`0x14007fd2f`).

If the counter is 0 → `§7Nothing to change …`. No privilege, gamemode, realm, mirror or operator
check appears in `sub_14007f590` (whole function disassembled, 627 instructions).

## 4. Local vs multiplayer routing

Both commands are **local**: neither `wear` nor `trim` is in the 23-name multiplayer command
arrays (`.opencode-findings/command-inventory-1207.md:135-142`):

```
Array A, file 0x2215ef0 / VA 0x1422182f0:
  /help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat
Array B, file 0x2216018 / VA 0x142218418:
  /visit/tp/gamemode/op/deop/kick/ban/unban/time/weather
```

Every side effect in the two handlers is local: inventory/equipment writes at `client+0x6d50`
(and `+0x6de8`/`+0x6ea8`), the chat printer `0x14021c670`, the sound player `0x1411c1e60`, and pure
helpers (`0x141e59b20`, `0x14107b930`, `0x14107c5e0`, `0x14107c8a0`, `0x1410ace70`,
`0x1410b9680`, `0x14286360`, `0x140ea9cd0`, `0x1412883e0`). No socket/send call is present in
either function. Whether the changed inventory is later uploaded by the progress/realm sync code
is outside these functions - **UNKNOWN** (would need the inventory-sync path).

## 5. Gate summary

| gate | `/wear` | `/trim` | evidence |
|---|---|---|---|
| privilege/operator | none | none | no branch in either handler; single call site from dispatcher |
| gamemode | none | none | same |
| realm | none | none | no `realm`/`Realm` field access in either handler |
| mirror | none | none | no mirror capability byte access (`client+0x3bc0`-class) |
| arg count | usage if 0 | usage if 0 | `0x140080237`, `0x14007f5a9` |
| name valid | item token must exist (`0x1400804b8`) | source name must be a known word or valid effect id (`0x14007f730`) | see above |
| slot exists / non-empty | `0x1400805cd` | `0x14007fc85`, `0x14007fc92` | see above |
| item supports trim | - | class mask `0x9598` at `0x14007fca7` | see above |
| trim differs | - | `0x14007fcb1` | see above |
| trim allowed on item | - | `0x14007fcc2` | see above |

## 6. Observable effects

`/wear`:
- equips the named item into its slot(s) (or the hard-coded cape slot with variant 0/1/2);
  `world_trim` also sets an extra flag; a ring is generated from an adjective.
- sound `inv_equip`; chat `§7Wearing §f<name>§7.` or `§7Wearing §d<name>§7.` (ring).
- failure chat: `§cUnknown item '<name>'.` / `§c<name> isn't something you wear.` / usage.

`/trim`:
- writes the `trim` field of one or more equipment stacks (0 clears).
- sound `trim_on` (or `trim_off` when clearing).
- chat `§7Put the §b<trim>§7 into <slot>.`, `§7Took the trim out of <slot>.`,
  `§7Nothing to change (…)`, `§cUnknown trim '<id>'.`, or the usage line.

## 7. Unknowns and what would resolve them

1. **The 60 trim effect names.** The index table is static but the record array is runtime data;
   the JSON-order mapping is inferred only. Resolve by running the client and dumping the array at
   `[rip+0xbfd0f4]` (count `[rip+0xbfd109]`), or by reversing the loader that fills it.
2. **Item class byte at `[item_record+0x20]` and mask `0x9598`.** Resolve by reversing the item
   record initializer (`sub_1410ad700`) / the class enum.
3. **Selector class → `Inventory` field** (0 hand, 2 cape/back, 3 shield, 4 armor, 5 ring). Only
   cape = field 6 is supported (via the `/wear` cape path). Resolve by reversing `sub_14107c5e0`.
4. **`client+0x70b8`** used as the hand item id. Field meaning UNKNOWN (inside/next to the
   `Inventory` at `+0x6d50`).
5. **`world_trim` extra dword** set by `/wear world_trim` (`0x140080967`). UNKNOWN.
6. **Server sync** of inventory/trim changes. UNKNOWN; resolve by tracing the inventory dirty/save
   path or by an in-game multiplayer test.
7. **Ring adjective grammar** (`/wear ring [adjective]`, parser `0x141317960`, creator
   `0x14013f2f0`). Only the fallback usage string is proven.
8. **Exact wording of multi-slot feedback** (format templates `0x141f3a1d0`/`0x141f3a1da`/`0x141f3a1f8`
   are Rust format blobs with runtime placeholders). The readable literal fragments are quoted above.
9. **Any dispatcher-level global gate** (e.g. spectator/chat-mode) before the command chain - not
   inspected in this pass; the handlers themselves have none.

## 8. Related existing research

- `.opencode-findings/command-inventory-1207.md` - command list, help table, dispatcher names.
- `.opencode-findings/item-catalog-ids-slots-1207.md:118` - trim usage and slot classes.
- `docs/ITEMS.md:1189-1212` - trim ids section: "Trims are applied to gear and stored in the
  stack's `trim` field." and "The exact `Trim` enum (all ids and their numeric values) is
  **unverified**".
- `docs/ITEMS.md:615-616` - `597 (0x255) | ring | Ring` and `598 (0x256) | world_trim | World Trim`.
- `docs/CHARACTER.md:304` - outfit `held` field `{id, data, mat, trim}`.

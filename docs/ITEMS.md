# Pebble item system and catalogue

> **Incomplete research catalogue:** the full item and block ID maps and most
> item-to-slot bindings are not yet known. Candidate IDs and name-based slot
> guesses below are not authoritative game data.

Jump to the [item token table](#item-table), [candidate numeric IDs](#candidate-ids),
or [inventory and equipment fields](#equipment-slots).

Target of this revision: **build `2026121207`**, `Pebble.exe` PE32+ x86-64,
40,893,440 bytes, SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(installed at `%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe`).

Binary copies in this workspace, for disambiguation:

| build | location | size | SHA256 |
|---|---|---|---|
| 2026121207 | `%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe` | 40,893,440 | `8ADE0046...535610` |
| 2026121206 | repository root `Pebble.exe` | 40,798,208 | `7749E10C25CD3F271E0388AF6E32D9B91C95DB97CBBCF4F077E4B72F370A7DCA` |
| 2026121203 | `_re/binaries/Pebble-5faee8db...558270f3.exe` | 40,777,216 | `5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3` |

How to read addresses and line numbers in this file:

- Sections marked **[1207]** were derived from the 1207 build for this revision:
  the `Inventory` field run in §1.4, §1.5, §2.5 and §10. Their VAs are 1207
  image-base VAs (`0x140000000` base).
- The remaining sections were written against build **2026121203** and have not
  been reverified against 1207. Their addresses (where any) and their
  `%TEMP%\pebble_strings.txt` line numbers are 1203-era evidence. A line number
  alone does not prove which build it was read from.
- The address of a literal moves between builds. Re-derive it; never reuse an
  address across builds without checking.

Evidence sources used below:

- `%TEMP%\pebble_strings.txt` - printable-string dump (UTF-16LE, CR line endings;
  line numbers refer to that dump). Only VAs in sections marked [1207] were
  checked against the 1207 binary.
- `_re/extracted/embedded_tables.jsonl` - 4,500 extracted JSON rows.
- `PROTOCOL.md` - wire message catalog recovered from the serde tag table.
- `assets/` - shipped content in the local checkout (not committed to this repo).
- `_re/item_catalog.py` and `_re/test_item_catalog.py` - generator and synthetic
  tests added with this revision; the generator re-derives §10 and the §2.5.4
  candidate table from the binary.

Evidence is cited inline. String adjacency and UI labels are clues, not proof of
item IDs, aliases, slot membership, field types or numeric limits.

---

## 1. Stack representation

### 1.1 `SavedStack` - 8 fields

The serde field runs recovered from the binary:

- `%TEMP%\pebble_strings.txt:88507` - `idndatatrimmatsurface_styleorigincosmeticSavedStack`
- `%TEMP%\pebble_strings.txt:78575` - `datatrimmatsurface_styleorigincosmeticstruct SavedStack with 8 elements`
- `%TEMP%\pebble_strings.txt:87583` - `surface_stylestruct SavedStack with 8 elements`

Field order: `id`, `n`, `data`, `trim`, `mat`, `surface_style`, `origin`, `cosmetic`.

There is **no 7-field stack struct** in the string table. The set quoted in the brief
(`id`, `n`, `data`, `trim`, `mat`, `armor_style`, `surface_style`) does not match a
recovered struct: `armor_style` occurs only on `AuctionItem`, while `origin` and
`cosmetic` occur only on `SavedStack`. A possible explanation is that optional fields
are skipped when a stack is serialized to the wire (**unverified**; no item-stack
JSON was decoded for this revision).

### 1.2 `AuctionItem` - 8 fields

- `%TEMP%\pebble_strings.txt:87139` - `AuctionItemtrimmatarmor_stylesurface_stylecosmetic`
- `%TEMP%\pebble_strings.txt:87597` - `armor_stylestruct AuctionItem with 8 elements`

Five field names are recovered: `trim`, `mat`, `armor_style`, `surface_style`,
`cosmetic`. The other three are not visible in the string dump (**unverified**).
`AuctionItem` is declared alongside the auction types `AuctionLot` (6 elements) and
`AuctionReceipt` (3 elements) (`%TEMP%\pebble_strings.txt:87537`).

### 1.3 Field notes

| Field | Evidence | What is known |
|---|---|---|
| `id` | first field in `%TEMP%\pebble_strings.txt:88507` | Item identifier. The string ids are the keys of the name table (§4) and the shop grants (§2.1). In wire JSON the stack id is numeric (§2.5); the exact serde type in the binary is **not reverified** for this revision. |
| `n` | `%TEMP%\pebble_strings.txt:88507` | Stack count. Used by shop grants: `"n": 1` (`:78154`), `"n": 16` (`:78250`), `"n": 64` (`:78351`). `n` also appears in the merged drop field run `itemncoinsstackiddatatrimmat` (`:93348`). |
| `data` | `%TEMP%\pebble_strings.txt:78575`, `:88507` | Opaque per-stack integer. The same field name appears in saved drops (`%TEMP%\pebble_strings.txt:93348`) and saved carts (`:93659`). No bit layout, mask or meaning was recovered from strings - **unverified**. |
| `trim` | `:78575`, `:88507`, `:87139` | Trim id applied to the stack. Trims are changed with `/trim` (§8). |
| `mat` | `:78575`, `:88507`, `:87139` | Material id. The material family table lives in `src/metals.rs` and is dumped at `%TEMP%\pebble_strings.txt:88531` (§7). Exact numeric encoding **unverified**. |
| `surface_style` | `:78575`, `:87583`, `:87139` | Surface/decorative style of the stack. The value enum was not recovered - **unverified**. |
| `origin` | `:78575`, `:88507` | `SavedStack` only. Probably provenance; no enum values recovered - **unverified**. |
| `cosmetic` | `:78575`, `:88507`, `:87139` | Cosmetic overlay id (`cosmetic:*` grants, §2.1). |
| `armor_style` | `:87139`, `:87597` | `AuctionItem` only. Armor appearance style; values not recovered - **unverified**. |

### 1.4 Related stack/container structs

All from the serde metadata in the string dump:

- `struct GroundStack with 9 elements` - `%TEMP%\pebble_strings.txt:87632`
- `struct GroundItem with 8 elements` - `:87633`
- `struct ChestItem with 12 elements` - `:87631`
- `struct ChestSlot with 2 elements` - `:87629` (`slot` is one field)
- `struct Listing with 6 elements` - `:78619`
- `struct Ware with 3 elements` - `:78577`
- `struct SavedDrop with 4 elements` - `:78617`
- `struct Inventory with 18 elements` - `:78586`
- `struct Wallet with 4 elements` - `:78628` (`ground`, `stacks`, `cursor` visible)

`Inventory` has 18 fields, all recovered from the concatenated field run at
`%TEMP%\pebble_strings.txt:88508` (VA `0x1421c9058`):

```
main backpack quiver armor ring shield cape lantern cart pouch coins production wallet sel containers next_id chests bottles
```

That is exactly 18: `main`, `backpack`, `quiver`, `armor`, `ring`, `shield`, `cape`,
`lantern`, `cart`, `pouch`, `coins`, `production`, `wallet`, `sel`, `containers`,
`next_id`, `chests`, `bottles`. The earlier 16-field reading was a truncated quote -
`next_id` and `chests` are the two that had been missing. `docs/SAVES.md:381-384`
lists the same keys in the server-owned progress JSON.

`GroundItem`/`GroundStack` are the on-the-floor item forms used by the ground item
messages (§6); `ChestItem`/`ChestSlot` are the chest container forms.

---

<a id="equipment-slots"></a>
## 1.5 Inventory and equipment slots [1207]

Scope: the slot model only. No player inventory, progress JSON, player id or
position is reproduced. All VAs here are 1207 VAs.

### 1.5.1 The 18 `Inventory` fields

The field names are verified: the run at `%TEMP%\pebble_strings.txt:88508` (VA
`0x1421c9058`) is exactly
`main backpack quiver armor ring shield cape lantern cart pouch coins production wallet sel containers next_id chests bottles`.
A field name proves a field exists. It does **not** prove which items go in it,
how many entries it holds, or its order.

| field | supported by the name | not established |
|---|---|---|
| `main` | holds stacks (progress schema has `main` as an array, `docs/SAVES.md:381-384`) | slot count, order, hotbar split |
| `backpack` | a backpack-related field | item list, whether it is a container |
| `quiver` | a quiver-related field | item list; `Only arrows go in a quiver` (VA `0x141f415ea`) is a contents rule, not a slot binding |
| `armor` | armor-related field | array length and index order (§1.5.2) |
| `ring`, `shield`, `cape` | equipment-related fields | item membership |
| `lantern` | lantern-related field | item membership; the ghost icon is a placeholder (§1.5.3) |
| `cart` | cart-related field | item membership |
| `pouch` | storage-pouch-related field | item membership; `Can't go in a pouch` (VA `0x141f40e9d`) is a negative rule |
| `coins` | coin-related field | currency shape |
| `production` | - | meaning; **unverified** |
| `wallet` | wallet sub-struct | `%TEMP%\pebble_strings.txt:78628` (`groundstackscursorstruct Wallet with 4 elements`) - field meanings unverified |
| `sel` | - | meaning; **unverified** |
| `containers` | - | meaning; **unverified** |
| `next_id` | allocator-like name | exact role; it is **not** an item type id (§2.5) |
| `chests` | chest-related field | record schema |
| `bottles` | bottle-related field | whether it stores bottle *items* or bottle *state* is **unverified** |

### 1.5.2 Armor slot order - inferred

`%TEMP%\pebble_strings.txt:77699` (VA `0x141f3eaea`) is exactly:

```
Armor, headArmor, chestArmor, legsArmor, feet
```

The four slot *names* exist. The mapping `armor[0]=head`, `[1]=chest`, `[2]=legs`,
`[3]=feet` is **inferred from that name order**; no code indexing the array was
recovered to confirm it. The outfit message carries an `armor` list
(`docs/CHARACTER.md:304-308`; example values there are capture data and are not
reproduced here).

### 1.5.3 Equipment fields on the wire (`outfit`/`outfits`)

The field run `heldarmorshieldshield_outbacklookleft` at VA `0x141f62ef4`
(`%TEMP%\pebble_strings.txt` same region) proves these `Outfit` fields exist:
`held`, `armor`, `shield`, `shield_out`, `back`, `look`, `left`. It does not prove
the length of `armor` or that `armor[0]` is the head. `held` and `back` carry item
stacks; the slot comes from the field, not from an id. Cape choice travels in the
separate `wearing` message's `cape` string (`docs/CHARACTER.md:302-310`).

### 1.5.4 Trim targets - slot classes verified to exist

`%TEMP%\pebble_strings.txt:77453` (VA `0x141f3a116`):

```
Usage: /trim <effect-id|world|bound|none> [hand|armor|shield|ring|cape|all]
```

This proves the client has equipment classes named `hand`, `armor`, `shield`,
`ring` and `cape` (plus `all`). It does not prove which item ids belong to each.
A related message (`:77888`, `This trim needs a different equipment slot`) shows
trims are slot-checked.

### 1.5.5 Ghost icons - possible UI placeholders, not item membership

The binary contains adjacent ghost-icon and item-like names
(`%TEMP%\pebble_strings.txt:86341`, VA `0x14218d3e0`):

| ghost-icon string | adjacent item-like string |
|---|---|
| `ghost_helmet` | `iron_helmet` |
| `ghost_chestplate` | `iron_chestplate` |
| `ghost_leggings` | `iron_leggings` |
| `ghost_boots` | `iron_boots` |
| `ghost_ring` | `ring_band` |
| `gear_backpack` | `backpack` |
| `ghost_quiver` | `quiver` |
| `ghost_shield` | `shield` |
| `ghost_cape` | `cape` |
| `ghost_lantern` | `fairy_bottle` |
| `ghost_minecart` | `minecart` |
| `ghost_coin_pouch` | `coin_pouch` |

These appear to be placeholder icons for empty slots, but adjacency alone does
not prove which item is drawn or equippable there. In particular `ghost_lantern`
appears next to `fairy_bottle`: this does not establish membership for either
fairy bottles or `unlit_lantern`, which is **not** verified as a lantern-slot item.

The matching UI texture names are at `%TEMP%\pebble_strings.txt:92891` (VA
`0x142208600`): `ui/gear_backpack ui/ghost_backpack ui/ghost_shield ui/ghost_helmet
ui/ghost_chestplate ui/ghost_leggings ui/ghost_boots ui/ghost_ring`.

### 1.5.6 Equipment tab labels

`%TEMP%\pebble_strings.txt:78431` (VA `0x141f49030`):

```
AfternoonNoonMorningBackpack or quiverHelmetChestplateLeggingsBootsRing or trinket
```

These are UI tab labels that group backpack/quiver and ring/trinket. A label is
not a binding: it does not prove which item goes in which slot. `Storage
PouchBackpack` (`:86331`, VA `0x14218d0ab`) and `Storage PouchEquipment`
(`:77134`) are further inventory-screen labels.

### 1.5.7 Item-to-slot: name-based inferences only

No item membership is verified in this revision. The table lists what the item
name suggests, given the slot classes of §1.5.4-§1.5.6. Every row is
**inferred**; a plausible slot name is not a binding.

| item class (id pattern) | plausible slot | status |
|---|---|---|
| `*_helmet`, `*_chestplate`, `*_leggings`, `*_boots` | armor (head/chest/legs/feet by suffix) | **inferred** from the item name; armor index order itself inferred (§1.5.2) |
| `shield`, `hero_shield`/`heros_shield`, `golem_shield` | shield | **inferred** from the name; the shield slot exists |
| `ring_of_*`, `bone_ring`, `ring_band` | ring | **inferred** from the name; the ring slot exists |
| `cape`, `*_cape` | cape | **inferred** from the name; the cape slot exists |
| `quiver` | quiver | **inferred** from the name; the field and UI slot exist |
| `backpack` | backpack | **inferred** from the name; the field and UI slot exist |
| `minecart` | cart | **inferred** from the name; the field and UI slot exist |
| `coin_pouch` | pouch | **inferred** from the name; the field and UI slot exist |
| lantern-named items (`unlit_lantern`, ...) | lantern | **inferred** from the name only; the ghost icon is a placeholder |
| bottle-named items (`*_bottle`, `empty_jar`) | - | **no assignment**: whether `bottles` holds bottle items is unverified |
| `retired_*_shell_cart` | - | **no assignment**: no evidence they are equippable |
| tools, weapons, wands, bow | hand / `held` | **inferred** from the name; `/trim ... hand` shows a hand class exists |
| everything else | - | **unassigned**: no slot-specific evidence |

---

## 2. Id space

### 2.1 Item ids and the shop prefixes

Shop grants are namespaced strings. The 16 distinct `"item"` values in the string dump
are:

```
cape:snowfall
cosmetic:candy_cane_pickaxe   cosmetic:christmas_jumper   cosmetic:elf_boots
cosmetic:reindeer_antlers    cosmetic:santa_hat          cosmetic:snow_body
cosmetic:snow_boots          cosmetic:snow_head          cosmetic:snowman_hat
cosmetic:snowman_scarf       cosmetic:wizard_hat
item:candy_cane              item:christmas_bed          item:christmas_tree
item:present
```

Example (`%TEMP%\pebble_strings.txt:78153`):

```
     "item": "cosmetic:santa_hat",
```

So there are three grant namespaces - `item:` (ordinary items), `cosmetic:`
(cosmetic overlays) and `cape:` (capes). The plain ids used by the name table
(`stick`, `wood_pickaxe`, `cape`, ...) are the same names without a prefix.

### 2.2 Block ids are a separate registry

Blocks are registered separately from items; they have their own registry and name
table:

- Block name table: `%TEMP%\pebble_strings.txt:92864` onward -
  `airAirstoneStonecobbleCobblestonedirtDirtgrass_sidegrass_topgrassGrass BlocksandSandplanks ...`
- The block/material catalog is a 24-value-per-entry table. Example row
  (`_re/extracted/embedded_tables.jsonl:2001`):

  ```
  ["ore-glassvein","Glassvein",0,"Glass seams","thin cavity fans","fine translucent needles with thin edge flecks",1,[153,208,212],0.52,0,1.1,1,2,[1,2],[4,6],[1.5,0.45,0.9,0.8],[0.55,0.58,1],1.0,0.0,false,0,"Silica-rich stone or sandstone","Exposed cliffs to shallow","Stone"]
  ```

  (2,500 such array rows are in `_re/extracted/embedded_tables.jsonl`; a
  `block-cleftstone-paver` row is also visible at `%TEMP%\pebble_strings.txt:84878`.)
- The `Entry` struct has 24 elements; the visible field run is
  `%TEMP%\pebble_strings.txt:93011`:
  `Entryfamilysubtypeformtexturerarityrgbopacityglowtoolharvest_tieryield_rangedeposit_rangegearpickaxe_opacityfrictionblast_resistancefallsfuel_secondshabitatformationsound`
  and `:78560` repeats the tail ending in `struct Entry with 24 elements`.

`Entry` fields include `rarity`, `harvest_tier`, `yield_range`, `deposit_range`,
`friction`, `blast_resistance`, `falls`, `fuel_seconds`, `habitat`, `formation` and
`sound` - i.e. the block/item definition table carries most per-type gameplay data.

### 2.3 `BlockEdit` vs stack `id`

- `BlockEdit` is a block edit, not an item stack. It has 3 elements
  (`%TEMP%\pebble_strings.txt:87607` - `materialstruct BlockEdit with 3 elements`;
  `:87154` - `BlockEditmaterial`). `material` is one field; the other two field names
  are not visible in the dump (**unverified**).
- The string `state` was not found as a `BlockEdit` field name. The only
  `blockstate`/`stateblock` strings in the binary are graphics type names
  (`SamplerState`, `stateblock`, `block_state` in the HLSL/DXBC type list).
- `SavedStack.id` names an item; `BlockEdit.material` names a block material. The
  `edit_blocks` client message carries `edits` (`PROTOCOL.md:95`); `BlockEdit` is
  presumably the element type of that list (**unverified**).

### 2.4 Namespace string

`%TEMP%\pebble_strings.txt:92847` contains the single string `minecraft:pebble:` - a
resource namespace used with the asset lookup. No other namespace forms occur.

### 2.5 Numeric item type ids [1207]

#### 2.5.1 The distinct id spaces

| id | where | evidence |
|---|---|---|
| **item type id** | `Stack.id` / `SavedStack.id`, `creative_stack.item`, outfit `held`/`armor`/`back` entries | numeric field; the item-record field at `+0x28` is a 16-bit `word` (§2.5.2). The exact serde integer width on the wire is **not re-derived** here |
| **ground/instance id** | `GroundItem.id`, `ground_news[].id`, `take_ground_item.id` | a separate object field in the same message (`PROTOCOL.md:100-117`) |
| **player id** | roster/outfits `id` | 32-hex string or server-assigned; never an item id |
| **slot index** | position inside a slot list (e.g. the armor list) | index semantics are **inferred** (§1.5.2) |
| **registration index** | value stored in the name registry | returned by `sub_140e8a9a0`; only an item type id when associated with an item record |

The first two are easy to confuse because both fields are called `id` in the
same JSON object. The shape (`PROTOCOL.md:100-117`), with synthetic placeholders -
these are not captured values:

```
{"type":"throw_ground_item","realm":{...},
 "item":{"id":<ground entity>,"stack":{"id":<item type>,"n":<count>},...}}
```

Here `item.id` is the ground entity and `item.stack.id` is the item type. An
`Inventory.main` entry is `{id,n,data}` (`docs/SAVES.md:381-384`); which of its
integers is the type id is **not re-derived** here.
`Inventory.next_id` is allocator-like, not an item type id (exact role
**unverified**).

The claim that the item type id is a `u16` rests on the 16-bit record field and
on protocol notes, not on a re-derived wire schema. Treat it as "small numeric
id", with `u16` the working range.

#### 2.5.2 How names and numbers relate (code reading)

- `sub_140e8a9a0` at `0x140e8a9a0` is a lookup, not an insert. It hashes
  `(ptr,len)` with `sub_141144530` (`0x141144530`), walks a hash map, and returns
  `movzx eax, word ptr [r14 - 8]` (the stored word). Two miss paths call
  `sub_141188d20` (the logged literal at `0x1418ac508` is `tile`); the second also
  looks up the key `missing` (`mov edx, 0x7373696d` / `mov r8d, 0x676e6973`,
  `"miss"`/`"sing"`) and returns its value, or 0 if that key is absent too.
- `sub_140e90130` (`0x140e90130`) inserts a name. The value passed for the entry
  is read from `[rdi + 0x28]`, and that counter is then incremented:
  `movzx r8d, word ptr [rdi + 0x28]` ... `inc r14` /
  `mov qword ptr [rdi + 0x28], r14`. This reads as an **insertion index**; it is
  not a hash and not a name-table position.
- `sub_1410ad700` (`0x1410ad700`) is the registry initialiser. It walks the
  concatenated name literal (§10), looks tokens up with `sub_140e8a9a0`, and
  stores some results in locals. The assertion literal `item ids out of order`
  (VA `0x142205a38`) is referenced at `0x1410b8f57` inside this function.
- The only direct call found is from `0x140ea61aa` in `0x140ea17c0`, after nine
  `sub_140e90130` call sites in that function. The registry is used for more
  than item ids: the initialiser also looks up field-like names such as `quiver`.
  It reads as a general name registry, so a number from it is an item type id
  only when it is stored in an item stack.

No full `name -> number` table has been recovered yet. The registry value appears
to be an insertion counter, but its full registration order has not been
recovered. That is a recorded gap, not proof that it can never be recovered.

#### 2.5.3 Specific numbers: what is actually established

Only one number has a manually reviewed name pairing: **`0x1f4` (500) =
`magic_mirror`**, with high confidence from static analysis, not an in-game test.
In the
record built at `0x1410b4723` the id literal is loaded at `0x1410b4686`
(`magic_mirror`, len 12) and the display name at `0x1410b4730` (`Magic Mirror`,
len 12), followed by:

```
0x1410b474a  movabs rdx, 0x10000000101f4
0x1410b4754  mov    qword ptr [rax + rcx + 0x28], rdx
```

The low word is `0x1f4`. The `/home` command separately tests an inventory count
for `0x1f4` (`sub_14107cd10(inventory, 0x1f4)` at the arm reached from
`0x140069d61`) and its message names a magic mirror. That corroborates the
number, but it does not verify the rest of the id space.

Do not guess other IDs from table position:
`magic_mirror` is at byte offset `0x7eb` (2027) of the main literal and group 93
in the token stream (§10) - neither 2027 nor 93 is 500. It is also not a texture
index (index 71, 0-based, of the 169 shipped item textures).

The `id token` in the generated candidate table is a literal that the extractor
associates with a record. It may be a texture name or alias rather than a
canonical item name and must not be treated as one.

<a id="candidate-ids"></a>
#### 2.5.4 Candidate numeric ids (generated)

The item records contain numeric ids, so a subset can be extracted statically.
The rows below come from `_re/item_catalog.py`. For each record it keeps only
ones where the id and display-name literals were both set after the last jump
target, using block-local register tracking. **These are candidates, not
verified pairs.** The tracking can still mispair a literal with a number in a
block with register aliasing or changing destination pointers, and it does not
cover records whose fields span blocks. The store address is shown for review.
The generator never adds hand-written values to this candidate table.
The manually reviewed `magic_mirror` = 500 is instead shown separately above
and in the catalogue table.

The table is sparse - the record builder does not emit a record for every item.
The first recovered number is 256 for `stick`, but that does **not** prove that
block ids occupy 0..255; the reason for the starting value is not established.

Where a number here also appears elsewhere as a wire stack id, that is only a
number coincidence. It does not give the wire id a name.

<!-- NUMERIC-IDS:BEGIN -->
| item id | id token | display name | record store | status |
|---|---|---|---|---|
| 256 (0x100) | `stick` | Stick | `0x1410aeaa8` | candidate |
| 293 (0x125) | `wooden_hoe` | Wooden Hoe | `0x1410afbff` | candidate |
| 309 (0x135) | `mana_potion` | Mana Potion | `0x1410b0992` | candidate |
| 311 (0x137) | `fire_wand` | Fire Wand | `0x1410b0b64` | candidate |
| 312 (0x138) | `ice_wand` | Ice Wand | `0x1410b0c4d` | candidate |
| 327 (0x147) | `cushion` | Cushion | `0x1410b1995` | candidate |
| 328 (0x148) | `blue_cushion` | Blue Cushion | `0x1410b1a7c` | candidate |
| 329 (0x149) | `green_cushion` | Green Cushion | `0x1410b1b6a` | candidate |
| 330 (0x14a) | `cream_cushion` | Cream Cushion | `0x1410b1c58` | candidate |
| 337 (0x151) | `soul_crystal` | Soul Crystal | `0x1410b228d` | candidate |
| 339 (0x153) | `canvas` | Canvas | `0x1410b23d0` | candidate |
| 340 (0x154) | `canvas_2x1` | Wide Canvas (2x1) | `0x1410b24b0` | candidate |
| 341 (0x155) | `canvas_1x2` | Tall Canvas (1x2) | `0x1410b2597` | candidate |
| 342 (0x156) | `canvas_2x2` | Large Canvas (2x2) | `0x1410b267e` | candidate |
| 343 (0x157) | `canvas_3x3` | Grand Canvas (3x3) | `0x1410b2765` | candidate |
| 344 (0x158) | `canvas_3x2` | Long Canvas (3x2) | `0x1410b284c` | candidate |
| 350 (0x15e) | `water_bucket` | Bucket of Water | `0x1410b2d97` | candidate |
| 351 (0x15f) | `lava_bucket` | Bucket of Lava | `0x1410b2e80` | candidate |
| 495 (0x1ef) | `heros_shield` | Hero's Shield | `0x1410b42df` | candidate |
| 496 (0x1f0) | `fairy_in_a_bottle` | Fairy in a Bottle | `0x1410b43c6` | candidate |
| 503 (0x1f7) | `neon_red` | Red Neon Light | `0x1410b4906` | candidate |
| 504 (0x1f8) | `neon_green` | Green Neon Light | `0x1410b496e` | candidate |
| 505 (0x1f9) | `neon_blue` | Blue Neon Light | `0x1410b49d6` | candidate |
| 506 (0x1fa) | `neon_purple` | Purple Neon Light | `0x1410b4a3e` | candidate |
| 507 (0x1fb) | `lamp` | Lamp | `0x1410b4aa6` | candidate |
| 508 (0x1fc) | `lamp_red` | Red Lamp | `0x1410b4b0e` | candidate |
| 509 (0x1fd) | `lamp_green` | Green Lamp | `0x1410b4b76` | candidate |
| 510 (0x1fe) | `lamp_blue` | Blue Lamp | `0x1410b4bde` | candidate |
| 511 (0x1ff) | `lamp_purple` | Purple Lamp | `0x1410b4c46` | candidate |
| 553 (0x229) | `empty_bottle` | Empty Bottle | `0x1410b537f` | candidate |
| 554 (0x22a) | `dungeon_map` | Dungeon Map | `0x1410b5461` | candidate |
| 563 (0x233) | `burnt_log` | Burnt Log | `0x1410b5ba3` | candidate |
| 564 (0x234) | `ash_block` | Ash Block | `0x1410b5c0b` | candidate |
| 566 (0x236) | `bomb` | Bomb | `0x1410b5d4f` | candidate |
| 568 (0x238) | `mana_crystal` | Mana Crystal | `0x1410b5f13` | candidate |
| 570 (0x23a) | `gold_chest` | Gold Chest | `0x1410b6050` | candidate |
| 587 (0x24b) | `spikes` | Spikes | `0x1410b65b6` | candidate |
| 588 (0x24c) | `iron_bars` | Iron Bars | `0x1410b661e` | candidate |
| 589 (0x24d) | `chain` | Chain | `0x1410b6686` | candidate |
| 590 (0x24e) | `ladder` | Rope | `0x1410b6776` | candidate |
| 591 (0x24f) | `skull_post` | Skull on a Stake | `0x1410b67d8` | candidate |
| 592 (0x250) | `explosive_barrel` | Explosive Barrel | `0x1410b6840` | candidate |
| 594 (0x252) | `unlit_lantern` | Unlit Lantern | `0x1410b6985` | candidate |
| 595 (0x253) | `purple_maple_log` | Maple Log | `0x1410b69ed` | candidate |
| 596 (0x254) | `moss_block` | Moss Block | `0x1410b6a55` | candidate |
| 598 (0x256) | `world_trim` | World Trim | `0x1410b6c28` | candidate |
| 612 (0x264) | `dungeon_chart` | Dungeon Chart | `0x1410b74dc` | candidate |
| 615 (0x267) | `canvas_2x3` | Tall Canvas (2x3) | `0x1410b778a` | candidate |
| 616 (0x268) | `canvas_1x3` | Tall Canvas (1x3) | `0x1410b7871` | candidate |
| 617 (0x269) | `cauldron` | Cauldron | `0x1410b78d3` | candidate |
| 626 (0x272) | `maple_planks` | Maple Planks | `0x1410b8046` | candidate |
| 627 (0x273) | `redwood_planks` | Redwood Planks | `0x1410b80ae` | candidate |
| 628 (0x274) | `mangrove_planks` | Mangrove Planks | `0x1410b8116` | candidate |
| 629 (0x275) | `pine_sapling` | Pine Sapling | `0x1410b81ef` | candidate |
| 630 (0x276) | `redwood_sapling` | Redwood Sapling | `0x1410b82d0` | candidate |
| 631 (0x277) | `mangrove_sapling` | Mangrove Sapling | `0x1410b83b1` | candidate |
| 644 (0x284) | `christmas_bed` | Christmas Bed | `0x1410b881c` | candidate |
<!-- NUMERIC-IDS:END -->

A runtime dump of the registry (entry counter plus key), or a decoded
creative-menu interaction that pairs a visible item with the `creative_stack`
id, would close the remaining gaps. The full mapping is **not yet recovered**.

---

## 3. Catalogue by family

Counts from the local content checkout: `assets/textures/items/` 169 item textures,
`assets/textures/blocks/` 753 block textures, `assets/models/*.bbmodel` 287 models.
`assets/` is not committed to this repo. The names in this older, 1203-era
section include texture and model tokens; their canonical item IDs and slot
bindings were not independently established.

### 3.1 Blocks

- Sources: `assets/textures/blocks/*` (753 texture files, not necessarily 753
  blocks), block name table at
  `%TEMP%\pebble_strings.txt:92864`-`:92869`, material catalog
  (`_re/extracted/embedded_tables.jsonl:2001`).
- Examples from the block table: `air`, `stone`, `cobble`, `dirt`, `grass`,
  `sand`, `planks`, `wool`, `glass_red`, `obsidian`, `basalt`, `keep_bricks`,
  `candy_cane`, `chocolate_block`, `present`, `wreath`, `pumpkin`,
  `jack_o_lantern`, `gravestone`, `dead_log`, `slot_machine`.

### 3.2 Tools

- Name table (`%TEMP%\pebble_strings.txt:92840`-`:92842`) pairs ids with display
  names: `wood_pickaxewooden_pickaxeWooden Pickaxe`, `wood_axewooden_axeWooden Axe`,
  `stone_pickaxeStone Pickaxe`, `iron_pickaxeIron Pickaxe`, `iron_hoeIron Hoe`, and -
  further down the same table - `copper_pickaxeCopper Pickaxe`,
  `bone_pickaxeBone Pickaxe`, `crude_pickaxeCrude Pickaxe`.
- `xmas_candy_pickaxe` (`%TEMP%\pebble_strings.txt:88050`):
  `candy_cane_pickaxeCandy Canexmas_candy_pickaxeheld_candy_cane`
- Textures: `assets/textures/items/wood_pickaxe.png`, `stone_pickaxe.png`,
  `iron_pickaxe.png`, `xmas_candy_pickaxe.png` (plus `_axe`, `_shovel`, `_sword`,
  `_hoe` variants).

### 3.3 Armor

- Model names (`%TEMP%\pebble_strings.txt:84891`):
  `armor_leatherarmor_ironarmor_speedarmor_shell_redarmor_shell_green`
- Name table: `leather_helmetLeather Cap`, `leather_chestplateLeather Tunic`,
  `leather_leggingsLeather Pants`, `leather_bootsLeather Boots`,
  `iron_helmetIron Helmet`, `iron_chestplateIron Chestplate`, `iron_leggingsIron
  Leggings`, `iron_bootsIron Boots` (`%TEMP%\pebble_strings.txt:92840`).
- Armor slots (`%TEMP%\pebble_strings.txt:77699`):
  `Armor, headArmor, chestArmor, legsArmor, feet`
- Textures include `leather_*.png`, `iron_*.png`, `green_shell.png`,
  `red_shell.png`, `speed_boots.png`, `snow_head.png`, `snow_body.png`,
  `snow_boots.png`.
- The inventory screen also has "ghost" preview icons for empty equipment slots
  (`%TEMP%\pebble_strings.txt:86341`):
  `ghost_helmetiron_helmetghost_chestplateiron_chestplate...ghost_capecapeghost_lanternfairy_bottle...`

### 3.4 Potions

- 12 potion ids occur in the dump: `potion_healing`, `potion_regeneration`,
  `potion_swiftness`, `potion_leaping`, `potion_night_vision`,
  `potion_strength`, `potion_mana`, `potion_fire_resistance`,
  `potion_water_breathing`, `potion_poison`, `potion_resistance`,
  `potion_slow_fall`.
- Names and descriptions (`%TEMP%\pebble_strings.txt:92838`, repeated at `:86960`):

  ```
  potion_healingPotion of HealingHeals 4 hearts at once
  potion_regenerationPotion of RegenerationMends a heart every 3 s
  potion_swiftnessPotion of SwiftnessRun 30% faster
  potion_leapingPotion of LeapingJump higher, land softer
  potion_night_visionPotion of Night VisionSee in the dark
  potion_strengthPotion of StrengthHit 3 harder
  ```

  and `%TEMP%\pebble_strings.txt:88546`:

  ```
  potion_fire_resistancePotion of Fire ResistanceProtects against fire and lava
  potion_water_breathingPotion of Water BreathingBreathe underwater
  potion_poisonPotion of PoisonDeals damage over time
  potion_resistancePotion of ResistanceReduces incoming damage by 25%
  potion_slow_fallPotion of Slow FallingFall slowly and land safely
  ```

- The effect command (`%TEMP%\pebble_strings.txt:77253`):
  `Usage: /effect <healing|regeneration|swiftness|leaping|night_vision|strength|poison|clear> [seconds]`
- Textures: `assets/textures/items/potion_{healing,regeneration,swiftness,leaping,night_vision,strength,mana}.png`;
  the jar models are `assets/models/jar_liquid_*.bbmodel` (`jar_liquid_healing`,
  `..._regeneration`, `..._swiftness`, `..._leaping`, `..._night_vision`,
  `..._strength` per `%TEMP%\pebble_strings.txt:86961`).

### 3.5 Food

- Name table pairs: `appleApple`, `breadBread`, `pork_rawporkchopRaw Porkchop`,
  `pork_cookedcooked_porkchopCooked Porkchop`, `chocolate_barChocolate Bar`,
  `sugarSugar`, `wheatWheat` (`%TEMP%\pebble_strings.txt:92840`, `:92838`).
- Textures: `apple.png`, `bread.png`, `pork_raw.png`, `pork_cooked.png`,
  `chocolate_bar.png`, `sugar.png`, `wheat.png` in `assets/textures/items/`.
- Models include `assets/models/chocolate.bbmodel`.

### 3.6 Utility

From the name table (`%TEMP%\pebble_strings.txt:92840`-`:92842`) and item textures:

- `flint_and_steel` - "Flint and Steel"; `watering_can` - "Watering Can";
  `fishing_rod` - "Fishing Rod"; `minecart` - "Minecart"; `furnace` - "Furnace";
  `candle` - "Candle"; `tool_rack` - "Tool Rack"; `planter` - "Planter";
  `skybell` - "Skybell"; `wind_chime` - "Wind Chime"; `camera` - "Camera";
  `photo` - "Photo"; `map` - "Map"; `paper` - "Paper".
- Magic items: `magic_key` - "Magic Key"; `magic_mirror` - "Magic Mirror";
  `magic_dust` - "Magic Dust"; `magic_dye` - "Magic Dye"; `magical_pencil` -
  "Magical Pencil".
- Buckets: `bucket` - "Bucket", `bucket_water`/`water_bucket` - "Bucket of Water",
  `bucket_lava`/`lava_bucket` - "Bucket of Lava".
- `portal_wand` is a separate asset id (`%TEMP%\pebble_strings.txt:86358` -
  `items/portal_wand`; `:86359` - `items/portal_wand_hue_`).
- Wands: `wand_basic`, `wand_fire`/`fire_wand` - "Fire Wand", `wand_ice`/`ice_wand` -
  "Ice Wand" (`%TEMP%\pebble_strings.txt:92840`). The wand spell names are
  `HealingMagic BoltFireballFrost BoltSoul FireLightning`
  (`%TEMP%\pebble_strings.txt:77705`).

### 3.7 Rings

- Items: `bone_ring` - "Bone Ring", `ring_of_magic` - "Ring of Magic",
  `ring_of_healing` - "Ring of Healing" (`%TEMP%\pebble_strings.txt:92840`);
  components `ring_band` - "Ring" and `ring_gem` (`:92842`, `:86341`).
- Ring stats (`%TEMP%\pebble_strings.txt:87214`):
  `VitalitySorceryFocusMendingSwiftnessDelvingMightWardingFirewardSteadfastnessFortune`
- Ring name prefixes (`%TEMP%\pebble_strings.txt:87410`):
  `HaleArcaneFocusedSwiftDelver'sMightyFireproofSteadfastLucky` - used in the
  `"	 Ring of "` templates (`:87409`, `:87411`, `:87412`).
- The ring equipment slot is part of `Inventory` (`%TEMP%\pebble_strings.txt:78586`).

### 3.8 Trims

- Trim items in the name table: `world_trim` - "World Trim"
  (`%TEMP%\pebble_strings.txt:92842` - `ring_bandRingworld_trimWorld Trim`) and
  `mycelium_trim` (`:92840`).
- Trim display names (`%TEMP%\pebble_strings.txt:86349`):
  `World TrimBoundSoulboundHeart MendingMana MendingGold Mending`
- `%TEMP%\pebble_strings.txt:77431` contains `fBound Trim`.
- Trim textures: `assets/textures/items/mycelium_trim.png`, `gold_trim` /
  `silver_lining` block textures (`%TEMP%\pebble_strings.txt:87015`, `:93385`), and
  the `items/world_trim_` asset prefix (`:86347`).
- Player profile has a `trim_rewards` field (`%TEMP%\pebble_strings.txt:78566`).
- Command: see §8.

### 3.9 Capes

- Cape-related name - display "Cape" (`%TEMP%\pebble_strings.txt:92840`:
  `wheatWheatCapemycelium_trim`).
- Shop grant `cape:snowfall` (`%TEMP%\pebble_strings.txt:78218`).
- Cape looks enum (`%TEMP%\pebble_strings.txt:87147`): `CapeLooknonesnowfall`.
- Cape textures/asset ids: `items/supporter_gold_cape`, `items/early_days_cape`,
  `items/pebble_cape`, `items/snowfall_cape` (`%TEMP%\pebble_strings.txt:88314` -
  `items/supporter_gold_capeitems/early_days_capeitems/pebble_capeitems/snowfall_cape`),
  plus `assets/textures/items/snowfall_cape.png`, `assets/models/cape.bbmodel`.
  Model paths repeat at `%TEMP%\pebble_strings.txt:93203`:
  `model/supporter_gold_capemodel/early_days_capemodel/pebble_capemodel/snowfall_cape`.
- Server message `tier_cape` and enum `TierCapeearly_days`
  (`PROTOCOL.md:133`; `%TEMP%\pebble_strings.txt:87146`).
- Supporter rewards string (`%TEMP%\pebble_strings.txt:78420`):
  `Gold Supporter PouchGold CapeEarly Days CapePebble CapeGolden PickaxeGolden Trophy`.

### 3.10 Cosmetics

- `cosmetic_*` models in `assets/models/`: `cosmetic_antlers`, `cosmetic_elf_boots`,
  `cosmetic_jumper`, `cosmetic_santa_hat`, `cosmetic_snow_body`,
  `cosmetic_snow_boots`, `cosmetic_snow_head`, `cosmetic_snowman_hat`,
  `cosmetic_snowman_scarf`, `cosmetic_wizard_hat`.
- Matching item textures: `xmas_antlers.png`, `xmas_elf_boots.png`,
  `xmas_jumper.png`, `xmas_santa_hat.png`, `snow_head.png`, `snow_body.png`,
  `snow_boots.png`, `snowman_hat.png`, `snowman_scarf.png`, `wizard_hat.png`.
- Cosmetic grants use the `cosmetic:` prefix (§2.1); `cosmetic` is also a
  `SavedStack`/`AuctionItem` field (§1.3).
- Keybind actions include `Insert Cosmetic`, `Apply Cosmetic`, `Remove Cosmetic`
  (`%TEMP%\pebble_strings.txt:87469`).

### 3.11 Collectibles

- Name table / textures: `soul` - "Soul", `dark_soul` - "Dark Soul",
  `heart_crystal` - "Heart Crystal", `soul_crystal` - "Soul Crystal",
  `mana_crystal`, `statue` - "Stone Statue", `trophy_gold` - "Gold Trophy",
  `trophy_silver` - "Silver Trophy", `trophy_copper` - "Copper Trophy",
  `magma_crystal` - "Magma Crystal", `eyeball` - "Eyeball",
  `golem_shield` - "Golem Shield" (`%TEMP%\pebble_strings.txt:92840`-`:92843`).
- Textures: `soul.png`, `dark_soul_anim1..5.png`, `heart_crystal.png`,
  `mana_crystal.png`, `statue.png`, `trophy_{gold,silver,copper}.png`,
  `magma_crystal.png`, `eyeball.png`, `golem_shield.png` in `assets/textures/items/`.
- Models: `heart_crystal.bbmodel`, `mana_crystal.bbmodel`, `statue.bbmodel`,
  `trophy_*.bbmodel`, `magma_crystal_*.bbmodel`.

### 3.12 Books, bottles, paintings

- Books: `book` - "Book", `written_book` - "Written Book", `old_book` - "Old Book",
  `book_of_healing` - "Book of Healing" (`%TEMP%\pebble_strings.txt:92840`).
  Protocol: `open_book`, `book_opened`, `shared_book` (`PROTOCOL.md:91`, `:121`).
- Bottles: `empty_bottle` - "Empty Bottle", `message_bottle` - "Message in a Bottle",
  `fairy_bottle` - "Fairy in a Bottle", `genie_bottle` - "Genie Bottle",
  `genie_bottle_full` (`%TEMP%\pebble_strings.txt:92841`, `:92840`).
  Protocol: `send_bottle`, `find_bottle`, `receive_bottle`, `seal`,
  `bottle_sent`, `bottle_returned`, `shore_bottle` (`PROTOCOL.md:91-92`, `:121`).
- Paintings/canvases: `canvas` - "Canvas", `canvas_2x1` - "Wide Canvas (2x1)",
  `canvas_1x2` - "Tall Canvas (1x2)", `canvas_2x2` - "Large Canvas (2x2)",
  `canvas_3x3` - "Grand Canvas (3x3)", `canvas_3x2` - "Long Canvas (3x2)"
  (`%TEMP%\pebble_strings.txt:92840`). `assets/paintings/` exists; protocol has
  `publish_painting`, `painting_shared`, `recent_paintings` (`PROTOCOL.md:90`, `:120`).

### 3.13 `pebble` / coin currency

- Coin items: `gold_coin` - "Gold Coin", `old_coin_a`, `old_coin_b`, `old_coin_c`,
  `coin_pouch` - "Coin Pouch" (`%TEMP%\pebble_strings.txt:92840`).
- The shop sells "Pebbles" as a coin product: `"kind": "coins"` at
  `%TEMP%\pebble_strings.txt:78123`, `:78131`, `:78139`; product names
  `"2,200 Pebbles"` (`:78132`) and `"3,600 Pebbles"` (`:78140`).
- Coin models: `assets/models/pebble_2x2.bbmodel`, `pebble_2x3.bbmodel`,
  `pebble_3x3.bbmodel`, `coin_2x2.bbmodel`, `coin_2x3.bbmodel`, `coin_3x3.bbmodel`.
- Protocol: server messages `pebble_showered` (`PROTOCOL.md:140`), client
  `pebble_shower` (`PROTOCOL.md:114`).

---

## 4. Item name table and its order

The binary contains a concatenated id → display-name table with no separators, split
across several string runs:

- Items: `%TEMP%\pebble_strings.txt:92840`-`:92844`. It starts:

  ```
  stickStickcoalCoalappleApplebreadBreadpork_rawporkchopRaw Porkchoppork_cookedcooked_porkchopCooked PorkchopboneBonearrowArrowbowBowBackpackQuiverwood_pickaxewooden_pickaxeWooden Pickaxe...
  ```

  and ends (line 92844) with `torch_redtorch_greentorch_bluetorch_purplecopper_ingotCopper
  Ingotingot_coppergold_ingotGold Ingotingot_golditems/torch`.

- Blocks: `%TEMP%\pebble_strings.txt:92864`-`:92869`, starting
  `airAirstoneStonecobbleCobblestonedirtDirtgrass_sidegrass_topgrassGrass BlocksandSandplanks...`

An assertion string at `%TEMP%\pebble_strings.txt:92843` reads
`item ids out of order`. It suggests an ordering check, but the string alone does
not establish the complete registration order or how to decode this text.

Format caveats:

- The run contains lowercase names, display names and other strings without
  separators. Adjacency does not prove which token is the canonical item name or
  whether two tokens are aliases. For example,
  `pork_rawporkchopRaw Porkchop` alone cannot establish the roles of `pork_raw`
  and `porkchop`.
- The 1207 token scan in §10 is incomplete and flags ambiguous groups; it does not
  establish the original table's entry boundaries by itself.
- Asset filenames (`assets/textures/items/*.png` and `assets/models/*.bbmodel`)
  help locate visuals but are not a source of truth for numeric item IDs or
  item-to-slot bindings.

---

## 5. Durability, stack limits, rarity, gear effects

### 5.1 Durability / wear

Tooltips baked into the binary (`%TEMP%\pebble_strings.txt:93166`, adjacent to
`src/inventory.rs`) describe wear behaviour:

```
Cracks and chimes at 20% durability
Same block 5 times in a row: less wear
Stops before it breaks (sneak to force)
Soft blocks 8% faster, rock wears more
Less wear after a 30 s rest
Sparks when a hit costs extra wear
```

also `Cracks and chimes at 12% durability` and `Small hits do 8% less while new`.
`%TEMP%\pebble_strings.txt:77719` contains `Unbreakable Wand`. Exact per-item
durability values and the storage location (presumably `data` or a separate field) are
**unverified**.

### 5.2 Stack limits

No max-stack constant was recovered from the string table - **unverified**. Evidence
that stacks are normal gameplay: `n` counts up to 64 in shop grants
(`%TEMP%\pebble_strings.txt:78351`), UI actions `Add to Stack`, `Split Stack`,
`Drop Stack` (`:87469`), and the quiver capacity strings `Holds up to ` / ` Arrows`
(`:77695`-`:77697`).

### 5.3 Rarity / tier

- `Entry` (block/item definition) has a `rarity` field
  (`%TEMP%\pebble_strings.txt:93011`); items show a `Rarity: ` line in the UI
  (`:77722`, `:77868`).
- Jelly rarity enum: `CommonUncommonRareEpic` (`%TEMP%\pebble_strings.txt:77502`).
- Loot tiers: `/loot <family> [tier] [normal|stacks|single]`
  (`%TEMP%\pebble_strings.txt:87465`) and `6: bad, mid, good, better, best, rare.`
  (`:87469`).
- Capes are tiered: `tier_cape` server message and `TierCapeearly_days`
  (`PROTOCOL.md:133`; `%TEMP%\pebble_strings.txt:87146`).

### 5.4 Gear effects (`gear-effect-*`)

`_re/extracted/embedded_tables.jsonl` contains **1,000** `gear-effect-*` rows (802
with `"intrinsic": true`, 198 with `"intrinsic": false`). First row
(`_re/extracted/embedded_tables.jsonl:1`):

```
{"id": "gear-effect-silk-touch","name": "Silk Touch","description": "Recover the intact eligible block instead of its normal drops","intrinsic": true}
```

The same table also appears in the string dump (e.g.
`%TEMP%\pebble_strings.txt:78934` `gear-effect-trim-socket-wash`,
`:79075` `gear-effect-rationed-sweep`, `:79428` `gear-effect-nail-spring`).
Effects cover tool, armor, ring and movement behaviour, and many are phrased around
durability (e.g. `Spend more durability when cutting eligible ice immediately after a
hot action`, `%TEMP%\pebble_strings.txt:79066`).

---

## 6. Messages that move items

From `PROTOCOL.md` (message catalog recovered at `0x14212c098` client / following
block server, `PROTOCOL.md:85-86`). Client messages are requests, server messages are
notifications/replies.

| Message | Side | Evidence | Role |
|---|---|---|---|
| `get_ground_items` | C | `PROTOCOL.md:109` | ask for items on the floor |
| `drop_ground_item` | C | `PROTOCOL.md:109` | drop a stack |
| `mine_ground_item` | C | `PROTOCOL.md:110` | mine a ground item |
| `throw_ground_item` | C | `PROTOCOL.md:111` | throw a stack |
| `settle_ground_item` | C | `PROTOCOL.md:111` | let a stack settle |
| `take_ground_item` | C | `PROTOCOL.md:111` | pick a stack up |
| `release_ground_items` | C | `PROTOCOL.md:111` | with `ids` |
| `break_loot` | C | `PROTOCOL.md:109` | break a loot cell (`cell`, `state`, `living_mobs` follow it) |
| `edit_chest` | C | `PROTOCOL.md:97` | chest edit; field run `edit_chestgameeditslotitem` at `%TEMP%\pebble_strings.txt:87129` (`game`, `edit`, `slot`, `item`) |
| `shop_ask` | C | `PROTOCOL.md:114` | shop interaction with `act` |
| `folk_buy` | C | `PROTOCOL.md:108` | buy from a folk trader, field `buy` |
| `get_auction` / `auction_order` / `auction_claimed` | C | `PROTOCOL.md:92-93` | auction house requests |
| `ground_items` | S | `PROTOCOL.md:136` | full ground list |
| `ground_news` | S | `PROTOCOL.md:136` | ground delta |
| `ground_dropped` | S | `PROTOCOL.md:137` | a stack was dropped |
| `ground_taken` | S | `PROTOCOL.md:137` | a stack was picked up |
| `chests` / `chests_changed` / `chest_opened` / `chest_refused` / `chest_prepared` / `chest_committed` / `chest_slots` / `chest_edited` | S | `PROTOCOL.md:127-129` | chest container state updates |
| `shop_grants` / `shop_state` | S | `PROTOCOL.md:133` | shop grants and state |
| `auction_board` / `auction_declined` | S | `PROTOCOL.md:120` | auction responses |
| `dungeon_prize` | S | `PROTOCOL.md:136` | dungeon reward item |
| `supporter_reward` / `tier_cape` | S | `PROTOCOL.md:133` | supporter item/cape grants |

Supporting stack fields in drops (`%TEMP%\pebble_strings.txt:93348`):
`notehurtdmgcauseshotpushvhexignitesecsdiedposbigdropitemncoinsstackiddatatrimmat...` -
ground drops carry `item`, `n`, `coins`, `stack`, `id`, `data`, `trim`, `mat`.
Saved drops (`%TEMP%\pebble_strings.txt:93016`):
`SavedDropstackvelcauldron_dropInTransititemfromto`.

---

## 7. Material families (`src/metals.rs`)

`src/metals.rs` is a real source module in the binary (`src/metals.rs` appears at
`%TEMP%\pebble_strings.txt:78515`, `:88532`). The material table is dumped as one
concatenated id/display-name run at `%TEMP%\pebble_strings.txt:88531` (820 chars,
repeated with the server address at `:87213`). The 49 pairs are:

```
iron Iron, gold Gold, copper Copper, tin Tin, manganese Manganese, zinc Zinc,
silver Silver, platinum Platinum, ignatius Ignatius, shadow_iron Shadow Iron,
lemurite Lemurite, midasium Midasium, vyroxeres Vyroxeres, ceruclase Ceruclase,
adluorite Adluorite, kalendrite Kalendrite, vulcanite Vulcanite, sanguinite Sanguinite,
prometheum Prometheum, deep_iron Deep Iron, infusolium Infusolium, oureclase Oureclase,
aredrite Aredrite, astral_silver Astral Silver, carmot Carmot, mithril Mithril,
rubracium Rubracium, orichalcum Orichalcum, adamantine Adamantine, atlarus Atlarus,
eximite Eximite, meutoite Meutoite, sulfur Sulfur, bronze Bronze, hepatizon Hepatizon,
angmallen Angmallen, damascus_steel Damascus Steel, steel Steel, brass Brass,
electrum Electrum, shadow_steel Shadow Steel, inolashite Inolashite,
amordrine Amordrine, black_steel Black Steel, quicksilver Quicksilver,
haderoth Haderoth, celenegil Celenegil, tartarite Tartarite, desichalkos Desichalkos
```

`mat` in `SavedStack`/`AuctionItem` is presumably an index into this table, but the
encoding is **unverified**. Note the game also has a separate block material catalog
(`src/material_catalog.rs`, `%TEMP%\pebble_strings.txt:84879` -
`bundled material catalog is valid`, rows such as `_re/extracted/embedded_tables.jsonl:2001`).

---

## 8. Trim ids (`src/trims.rs`)

`src/trims.rs` appears at `%TEMP%\pebble_strings.txt:78730`, `:88573`, `:93445`.
Trims are applied to gear and stored in the stack's `trim` field.

- Command (`%TEMP%\pebble_strings.txt:77453`):

  ```
  cUsage: /trim <effect-id|world|bound|none> [hand|armor|shield|ring|cape|all]
  ```

  So the accepted trim identifiers are `none`, `world`, `bound`, or a gear-effect id
  (`gear-effect-*`, §5.4), and the target slots are `hand`, `armor`, `shield`, `ring`,
  `cape`, `all`.
- Result strings (`%TEMP%\pebble_strings.txt:77455`):
  `7Nothing to change (tools, weapons, shields and armor take trims).trim_ontrim_offthing`
  - i.e. trims attach to tools, weapons, shields and armor; `trim_on`/`trim_off` are
  the toggle ids.
- Trim display names found in the dump (`%TEMP%\pebble_strings.txt:86349`):
  `World Trim`, `Bound`, `Soulbound`, `Heart Mending`, `Mana Mending`,
  `Gold Mending`. `%TEMP%\pebble_strings.txt:77431` has `fBound Trim`.
- Keybind actions `Remove Trim` / `Apply Trim` (`%TEMP%\pebble_strings.txt:87469`).
- The exact `Trim` enum (all ids and their numeric values) is **unverified** - it
  would need the decompiled `src/trims.rs` counterpart.

---

## 9. Unverified / open questions

- **Full `name -> u16` item type id mapping** - unknown. Numeric ids appear to be
  runtime map-insertion indices; `0x1f4` = `magic_mirror` is supported by
  independent static evidence, while other extracted pairs are candidates (§2.5).
- `data` bit usage - no masks or meanings recovered from strings.
- `origin`, `surface_style`, `armor_style` value enums.
- The 3 unrecovered `AuctionItem` field names and the 2 unrecovered `BlockEdit`
  field names. (`Inventory` is now complete: 18 fields, §1.4.)
- Per-item max stack size and durability values.
- Trim enum table and material index encoding.
- The exact item-record layout built by `0x1410ad700` (fields at 56-byte stride
  include id/name `&str`, a packed `u64` and a `u16` id) - partially read, not
  fully typed.

Revised since the previous revision: `Inventory`'s 18 field names are verified
(from the field run, not from contents); the armor slot *names* exist but their
index order is inferred; `/trim` proves the slot classes `hand|armor|shield|ring|cape`
exist; the ghost strings suggest UI placeholders, not item membership; and the item
records yield 57 *candidate* numeric id anchors (the only manually reviewed
anchor is `magic_mirror` = 500). Item-to-slot membership remains unresolved.

---

<a id="item-table"></a>
## 10. Item token catalogue (generated) [1207]

This table is derived mechanically by `_re/item_catalog.py` from the 1207
binary. The largest item-name literal starts at VA `0x1422043f8`; the registry
initialiser `0x1410ad700` contains byte sequences resembling RIP-relative `lea`
references to individual tokens in it. This table covers that literal's span
`0x1422043f8`-`0x142205b28` (`0x1730` bytes). The same initialiser also
references related literals outside this span (potion names around
`0x1421ca3d8`, `Inventory` field names around `0x1421c9065`, item preview names
around `0x142203fec`), which are not part of this generated table. Within the
span there are **382 distinct candidate token offsets**: 201 lowercase tokens,
172 Title Case tokens and 9 others. The table groups each Title Case token with
the lowercase token(s) immediately before it.

Reading rules:

- This is **not an exhaustive item list**. `#` is a token-group ordinal, not
  an item type ID.
- The grouping is **not** a canonical id/alias decision. A lowercase token can be
  a canonical item id, a texture alias, or an id-only entry. Adjacency is never
  used to claim an alias. Groups with more than one lowercase token are marked
  ambiguous and get no slot and no numeric id.
- When the scan misses a token boundary, a token can include several entries.
  Heuristics flag some merged rows, but the absence of a warning does not prove
  a group is correct. IDs in a detected merged tail are **not** attributed to
  the named item.
- `item texture +` means `assets/textures/items/<token>.png` exists in the local
  checkout (assets are not committed). `-` means no such texture in an examined
  directory; `?` means no texture directory was available for the scan.
- The slot column is a **name-based inference** from §1.5.7. `unassigned` means
  there is no slot-specific evidence. No row claims verified item membership.
- The numeric id column shows `~N?` for a *candidate* from the block-local record
  extraction (§2.5.4), `500 (reviewed)` for the separately reviewed Magic Mirror
  anchor (§2.5.3), and `?` when no ID is safely attributable.
- A name of `-` means the token(s) had no following display name.

<!-- ITEM-CATALOG:BEGIN -->
<!-- generated by _re/item_catalog.py from Pebble.exe (40893440 bytes, sha256 8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610) -->

| # | display name | lowercase token(s) | item texture | slot | slot evidence | numeric id |
|---|---|---|---|---|---|---|
| 0 | Stick | stick | + | unassigned | no slot-specific evidence | ~256? |
| 1 | Coal | coal | + | unassigned | no slot-specific evidence | ? |
| 2 | Apple | apple | + | unassigned | no slot-specific evidence | ? |
| 3 | Bread | bread | + | unassigned | no slot-specific evidence | ? |
| 4 | Raw Porkchop | pork_raw porkchop | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 5 | Cooked Porkchop | pork_cooked cooked_porkchop | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 6 | Bone | bone | + | unassigned | no slot-specific evidence | ? |
| 7 | Arrow | arrow | + | unassigned | no slot-specific evidence | ? |
| 8 | Bow | bow | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 9 | Backpack | - | - | unassigned | name-only token; no id to bind | ? |
| 10 | Quiver | - | - | unassigned | name-only token; no id to bind | ? |
| 11 | Wooden Pickaxe | wood_pickaxe wooden_pickaxe | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 12 | Wooden Axe | wood_axe wooden_axe | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 13 | Wooden Shovel | wood_shovel wooden_shovel | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 14 | Wooden Sword | wood_sword wooden_sword | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 15 | Stone Pickaxe | stone_pickaxe | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 16 | Stone Axe | stone_axe | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 17 | Stone Shovel | stone_shovel | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 18 | Stone Sword | stone_sword | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 19 | Iron Ingot | iron_ingot | + | unassigned | no slot-specific evidence | ? |
| 20 | Leather | leather | + | unassigned | no slot-specific evidence | ? |
| 21 | Leather Cap | leather_helmet | + | armor slot (head by name) | name suffix only; armor index order is inferred | ? |
| 22 | Leather Tunic | leather_chestplate | + | armor slot (chest by name) | name suffix only; armor index order is inferred | ? |
| 23 | Leather Pants | leather_leggings | + | armor slot (legs by name) | name suffix only; armor index order is inferred | ? |
| 24 | Leather Boots | leather_boots | + | armor slot (feet by name) | name suffix only; armor index order is inferred | ? |
| 25 | Iron Helmet | iron_helmet | + | armor slot (head by name) | name suffix only; armor index order is inferred | ? |
| 26 | Iron Chestplate | iron_chestplate | + | armor slot (chest by name) | name suffix only; armor index order is inferred | ? |
| 27 | Iron Leggings | iron_leggings | + | armor slot (legs by name) | name suffix only; armor index order is inferred | ? |
| 28 | Iron Boots | iron_boots | + | armor slot (feet by name) | name suffix only; armor index order is inferred | ? |
| 29 | Bone Ring | bone_ring | + | ring slot family | slot exists (trim target/ghost icon); item membership inferred from name | ? |
| 30 | Shield | - | - | unassigned | name-only token; no id to bind | ? |
| 31 | Wooden Hoe | wood_hoe wooden_hoe | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 32 | Stone Hoe | stone_hoe | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 33 | Wheat Seeds | wheat_seeds | + | unassigned | no slot-specific evidence | ? |
| 34 | Wheat | wheat | + | unassigned | no slot-specific evidence | ? |
| 35 | Cape | - | - | unassigned | name-only token; no id to bind | ? |
| 36 | Gold Coin | mycelium_trim gold_coin | + + | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 37 | Coin Pouch | old_coin_a old_coin_b old_coin_c coin_pouch | - - - + | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 38 | Ring of Magic | ring_of_magic | + | ring slot family | slot exists (trim target/ghost icon); item membership inferred from name | ? |
| 39 | Ring of Healing | ring_of_healing | + | ring slot family | slot exists (trim target/ghost icon); item membership inferred from name | ? |
| 40 | Speed Boots | speed_boots | + | armor slot (feet by name) | name suffix only; armor index order is inferred | ? |
| 41 | Book of Healing | book_of_healing | + | unassigned | no slot-specific evidence | ? |
| 42 | Mana Potion | potion_mana mana_potion | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 43 | Fire Wand | wand_basic wand_fire fire_wand | + + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 44 | Ice Wand | wand_ice ice_wand | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 45 | Minecart | minecart | + | cart slot family | slot exists (Inventory field/ghost icon); item membership inferred | ? |
| 46 | Flint and Steel | flint_and_steel | + | unassigned | no slot-specific evidence | ? |
| 47 | Magma Crystal | magma_crystal | + | unassigned | no slot-specific evidence | ? |
| 48 | Book | book | + | unassigned | no slot-specific evidence | ? |
| 49 | Written Book | written_book | + | unassigned | no slot-specific evidence | ? |
| 50 | Candle | candle | + | unassigned | no slot-specific evidence | ? |
| 51 | Tool Rack | tool_rack | + | unassigned | no slot-specific evidence | ? |
| 52 | Armor Stand | - | - | unassigned | name-only token; no id to bind | ? |
| 53 | Stone Statue | - | - | unassigned | name-only token; no id to bind | ? |
| 54 | Cushion | cushion | + | unassigned | no slot-specific evidence | ~327? |
| 55 | Blue Cushion | blue_cushion | - | unassigned | no slot-specific evidence | ~328? |
| 56 | Green Cushion | green_cushion | - | unassigned | no slot-specific evidence | ~329? |
| 57 | Cream Cushion | cream_cushion | - | unassigned | no slot-specific evidence | ~330? |
| 58 | Planter | planter | + | unassigned | no slot-specific evidence | ? |
| 59 | Skybell | skybell | + | unassigned | no slot-specific evidence | ? |
| 60 | Watering Can | watering_can | + | unassigned | no slot-specific evidence | ? |
| 61 | Furnace | furnace | + | unassigned | no slot-specific evidence | ? |
| 62 | Fishing Rod | fishing_rod | + | unassigned | no slot-specific evidence | ? |
| 63 | Heart Crystal | heart_crystal | + | unassigned | no slot-specific evidence | ? |
| 64 | Soul Crystal | mana_crystal soul_crystal | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 65 | Canvas | canvas | + | unassigned | no slot-specific evidence | ~339? |
| 66 | Wide Canvas (2x1) | canvas_2x1 | - | unassigned | no slot-specific evidence | ~340? |
| 67 | Tall Canvas (1x2) | canvas_1x2 | - | unassigned | no slot-specific evidence | ~341? |
| 68 | Large Canvas (2x2) | canvas_2x2 | - | unassigned | no slot-specific evidence | ~342? |
| 69 | Grand Canvas (3x3) | canvas_3x3 | - | unassigned | no slot-specific evidence | ~343? |
| 70 | Long Canvas (3x2) | canvas_3x2 | - | unassigned | no slot-specific evidence | ~344? |
| 71 | Paper | paper | + | unassigned | no slot-specific evidence | ? |
| 72 | Camera | camera | + | unassigned | no slot-specific evidence | ? |
| 73 | Photo | photo | + | unassigned | no slot-specific evidence | ? |
| 74 | Map | map | + | unassigned | no slot-specific evidence | ? |
| 75 | Bucket | bucket | + | unassigned | no slot-specific evidence | ? |
| 76 | Bucket of Water | bucket_water water_bucket | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 77 | Bucket of Lava | bucket_lava lava_bucket | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 78 | Iron Pickaxe | iron_pickaxe | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 79 | Iron Axe | iron_axe | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 80 | Iron Shovel | iron_shovel | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 81 | Iron Sword | iron_sword | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 82 | Iron Hoe | iron_hoe | + | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 83 | Fire Jelly | jelly fire_jelly | + + | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 84 | Magic Key | magic_key | + | unassigned | no slot-specific evidence | ? |
| 85 | Genie Bottle | genie_bottle | + | unassigned | bottle-named; whether `bottles` holds bottle items is unverified | ? |
| 86 | Grass Seeds | genie_bottle_full grass_seeds | + + | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 87 | Old Book | old_book | + | unassigned | no slot-specific evidence | ? |
| 88 | Hero's Shield | hero_shield heros_shield | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 89 | Fairy in a Bottle | fairy_bottle fairy_in_a_bottle | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 90 | Magic Dye | magic_dye | - | unassigned | no slot-specific evidence | ? |
| 91 | Sugar | sugar | + | unassigned | no slot-specific evidence | ? |
| 92 | Wind Chime | wind_chime | + | unassigned | no slot-specific evidence | ? |
| 93 | Magic Mirror | magic_mirror | + | unassigned | no slot-specific evidence | 500 (reviewed) |
| 94 | Sporecap | - | - | unassigned | name-only token; no id to bind | ? |
| 95 | Chocolate BarneonYellow Neon Light | chocolate_bar | + | unassigned | ambiguous group: display name runs into a following entry | ? |
| 96 | Red Neon Light | neon_red | - | unassigned | no slot-specific evidence | ~503? |
| 97 | Green Neon Light | neon_green | - | unassigned | no slot-specific evidence | ~504? |
| 98 | Blue Neon Light | neon_blue | - | unassigned | no slot-specific evidence | ~505? |
| 99 | Purple Neon Light | neon_purple | - | unassigned | no slot-specific evidence | ~506? |
| 100 | Lamp | lamp | - | unassigned | no slot-specific evidence | ~507? |
| 101 | Red Lamp | lamp_red | - | unassigned | no slot-specific evidence | ~508? |
| 102 | Green Lamp | lamp_green | - | unassigned | no slot-specific evidence | ~509? |
| 103 | Blue Lamp | lamp_blue | - | unassigned | no slot-specific evidence | ~510? |
| 104 | Purple Lamp | lamp_purple | - | unassigned | no slot-specific evidence | ~511? |
| 106 | Empty Bottle | torch_pink torch_orange torch_cyan empty_jar empty_bottle | + + + + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 107 | Dungeon Map | dungeon_map | + | unassigned | no slot-specific evidence | ~554? |
| 108 | Small Key | small_key | + | unassigned | no slot-specific evidence | ? |
| 109 | Master Key | big_key | + | unassigned | no slot-specific evidence | ? |
| 110 | Magic Dust | magic_dust | + | unassigned | no slot-specific evidence | ? |
| 111 | Red Shell | red_shell | + | unassigned | no slot-specific evidence | ? |
| 112 | Green Shell | green_shell | + | unassigned | no slot-specific evidence | ? |
| 113 | Spike | spike | + | unassigned | no slot-specific evidence | ? |
| 114 | Burnt Log | retired_red_shell_cart retired_green_shell_cart burnt_log | - - - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 115 | Ash Block | ash_block | - | unassigned | no slot-specific evidence | ~564? |
| 116 | Ash Pile | ash_pile | + | unassigned | no slot-specific evidence | ? |
| 117 | Bomb | bomb | - | unassigned | no slot-specific evidence | ~566? |
| 118 | Golem Shield | golem_shield | + | shield slot family | slot exists (trim target/ghost icon); item membership inferred from name | ? |
| 119 | Mana Crystal | - | - | unassigned | name-only token; no id to bind | ? |
| 120 | Magical Pencil | magical_pencil | + | unassigned | no slot-specific evidence | ? |
| 121 | Gold Chest | gold_chest | - | unassigned | no slot-specific evidence | ~570? |
| 122 | Gold Trophy | trophy_gold | + | unassigned | no slot-specific evidence | ? |
| 123 | Silver Trophy | trophy_silver | + | unassigned | no slot-specific evidence | ? |
| 124 | Copper TrophypoppyPoppyalliumemberspireEmbers... | trophy_copper | + | unassigned | ambiguous group: display name runs into a following entry | ? |
| 126 | Spikes | spikes | - | unassigned | no slot-specific evidence | ~587? |
| 127 | Iron Bars | iron_bars | - | unassigned | no slot-specific evidence | ~588? |
| 128 | Chain | chain | - | unassigned | no slot-specific evidence | ~589? |
| 129 | Rope | rope ladder | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 130 | Skull on a Stake | skull_post | - | unassigned | no slot-specific evidence | ~591? |
| 131 | Explosive Barrel | explosive_barrel | - | unassigned | no slot-specific evidence | ~592? |
| 132 | Unlit Lantern | unlit_lantern | - | lantern slot family | slot exists (Inventory field/ghost icon); the fairy_bottle ghost icon is a placeholder; item membership inferred from name | ~594? |
| 133 | Maple Log | purple_maple_log | - | unassigned | no slot-specific evidence | ~595? |
| 134 | Moss Block | moss_block | - | unassigned | no slot-specific evidence | ~596? |
| 135 | Ring | ring_band | + | ring slot family | slot exists (trim target/ghost icon); item membership inferred from name | ? |
| 136 | World Trim | world_trim | - | unassigned | no slot-specific evidence | ~598? |
| 137 | Flint | flint | + | unassigned | no slot-specific evidence | ? |
| 138 | Crude Pickaxe | crude_pickaxe | - | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 139 | Crude Axe | crude_axe | - | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 140 | Bone Pickaxe | bone_pickaxe | - | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 141 | Bone Axe | bone_axe | - | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 142 | Copper Pickaxe | copper_pickaxe | - | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 143 | Copper Axe | copper_axe | - | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 144 | Copper Shovel | copper_shovel | - | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 145 | Copper Sword | copper_sword | - | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 146 | Copper Hoe | copper_hoe | - | unassigned | hand tool/weapon by name; no slot binding recovered | ? |
| 147 | Wooden Sign | wooden_sign | - | unassigned | no slot-specific evidence | ? |
| 148 | Water Jelly | water_jelly | - | unassigned | no slot-specific evidence | ? |
| 149 | Player Head | player_head | - | unassigned | no slot-specific evidence | ? |
| 150 | Dungeon Chart | dungeon_chart | - | unassigned | no slot-specific evidence | ~612? |
| 151 | String | string | + | unassigned | no slot-specific evidence | ? |
| 152 | Reed | reed | + | unassigned | no slot-specific evidence | ? |
| 153 | Tall Canvas (2x3) | canvas_2x3 | - | unassigned | no slot-specific evidence | ~615? |
| 154 | Tall Canvas (1x3) | canvas_1x3 | - | unassigned | no slot-specific evidence | ~616? |
| 155 | Cauldron | cauldron | - | unassigned | no slot-specific evidence | ~617? |
| 156 | Message in a Bottle | message_bottle | + | unassigned | bottle-named; whether `bottles` holds bottle items is unverified | ? |
| 157 | Snowball | snowball | - | unassigned | no slot-specific evidence | ? |
| 158 | Magma Dust | magma_dust | + | unassigned | no slot-specific evidence | ? |
| 159 | Maple Planks | maple_planks | - | unassigned | no slot-specific evidence | ~626? |
| 160 | Redwood Planks | redwood_planks | - | unassigned | no slot-specific evidence | ~627? |
| 161 | Mangrove Planks | mangrove_planks | - | unassigned | no slot-specific evidence | ~628? |
| 162 | Pine Sapling | pine_sapling | - | unassigned | no slot-specific evidence | ~629? |
| 163 | Redwood Sapling | redwood_sapling | - | unassigned | no slot-specific evidence | ~630? |
| 164 | Mangrove Sapling | mangrove_sapling | - | unassigned | no slot-specific evidence | ~631? |
| 167 | Christmas Bed | christmas_bed | - | unassigned | no slot-specific evidence | ~644? |
| 168 | Christmas Tree | christmas_tree | + | unassigned | no slot-specific evidence | ? |
| 169 | Village Chart | village_chart | + | unassigned | no slot-specific evidence | ? |
| 170 | Soul | soul | + | unassigned | no slot-specific evidence | ? |
| 171 | Dark Soul | dark_soul | + | unassigned | no slot-specific evidence | ? |
| 172 | Eyeball | eyeball | + | unassigned | no slot-specific evidence | ? |
| 178 | Copper Ingot | torch_red torch_green torch_blue torch_purple copper_ingot | + + + + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 179 | Gold Ingot | ingot_copper gold_ingot | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 180 | - | ingot_gold items/torch | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
<!-- ITEM-CATALOG:END -->

To regenerate, install the Python `capstone` package and supply the exact 1207
client binary. For the installed Windows build:

```powershell
python -m pip install capstone
python _re/item_catalog.py --exe "$env:APPDATA\Pebble\updates\2026121207\Pebble\Pebble.exe" --check
python _re/item_catalog.py --exe "$env:APPDATA\Pebble\updates\2026121207\Pebble\Pebble.exe" --update docs/ITEMS.md
```

`--check` validates generator invariants without writing, but it does **not**
independently verify every numeric pair or compare the generated tables with the
document. Run `python -m unittest _re.test_item_catalog` for focused tests. The
generator rejects other client hashes; the 1206 repository-root client is not a
valid input. If no private asset tree is present, texture results are unknown.

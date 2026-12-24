# Pebble item catalogue, numeric item ids and slots - build 2026121207

Target: `%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe`, PE32+ x86-64,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
The repository-root `Pebble.exe` is build 2026121206 (40,798,208 bytes, SHA256
`7749E10C25CD3F271E0388AF6E32D9B91C95DB97CBBCF4F077E4B72F370A7DCA`); the 2026121203
binary is preserved under `_re/binaries/`. All addresses below are 1207 VAs.

## Executive summary

- `docs/ITEMS.md` was updated in place: the `Inventory` field list is now complete
  (18 fields), and new sections document the slot model (§1.5), numeric item type ids
  (§2.5), and a generated item token catalogue (§10).
- The numeric item type id is a `u16` stored in the low word of the item-record
  qword at record offset `+0x28`. 58 id-to-name anchors were recovered directly
  from those immediates; `stick` = 256 (0x100) is the first item id and
  `magic_mirror` = 500 (0x1f4) is verified.
- The full `name -> u16` mapping is still **unknown**. Item ids are assigned at
  runtime by the name registry's insertion counter, and the record table does not
  cover every item.
- Slots are documented from slot-specific binary strings: `armor[0..3]` =
  head/chest/legs/feet, plus shield, ring, cape, quiver, backpack, lantern, cart,
  pouch and bottles.
- A generator was added: `_re/item_catalog.py` (with a `--check` mode and an
  `--update docs/ITEMS.md` mode). It is the only new file; nothing was committed
  or pushed.

## 1. Numeric item type ids

### 1.1 What the number is (and is not)

The wire uses numeric stack ids: `{"id":3,"n":1}`. The same JSON object also has a
ground-entity `id`, e.g. `PROTOCOL.md:100-117`:

```
{"type":"throw_ground_item", ... "item":{"id":123,"stack":{"id":3,"n":1}, ...}}
```

`item.id` is the ground instance, `item.stack.id` is the item type. Player ids are
32-hex strings. `Inventory.next_id` is an allocator field, not an item type id.

### 1.2 Registry internals (1207)

- `sub_140e8a9a0` @ `0x140e8a9a0` is a name lookup returning a u16:
  `movzx eax, word ptr [r14 - 8]`.
- `sub_141144530` @ `0x141144530` is the custom string hash.
- `sub_140e90130` @ `0x140e90130` inserts a name; the value is the entry counter:
  `movzx r8d, word ptr [rdi + 0x28]` ... `inc r14` / `mov qword ptr [rdi + 0x28], r14`.
- `sub_1410ad700` @ `0x1410ad700` is the registry initialiser that walks the
  concatenated item-name literal and stores selected results. The assertion literal
  `item ids out of order` is at VA `0x142205a38`, referenced at `0x1410b8f57`.
- It is called from `0x140ea61aa` in `0x140ea17c0`, after nine `sub_140e90130`
  registration sites in that function.

Because ids are insertion indices, and insertion order is runtime asset
registration order, a complete static map is not recoverable from this build.

### 1.3 Item-record immediates (the recovered anchors)

The same initialiser fills a dense record table (record stride `0x38`). A record
carries:

- `+0x00` id `&str`, `+0x10` display-name `&str`
- `+0x28` qword whose **low word is the item type id**
- `+0x30` u16 texture/tile id (a different id space)

Verbatim example for `magic_mirror` at `0x1410b4723`:

```
0x1410b474a  movabs rdx, 0x10000000101f4
0x1410b4754  mov    qword ptr [rax + rcx + 0x28], rdx
```

Low word `0x01f4` = 500. The id literal `magic_mirror` (len 12) is loaded at
`0x1410b4686` and the name `Magic Mirror` (len 12) at `0x1410b4730`, both in the
same block. `/home` independently checks inventory item `0x1f4`
(`.opencode-findings/home-command-1207.md:39-44,90-94`), so the field
interpretation is anchored, not guessed.

58 anchors are emitted by the generator, including:

| item id | id token | display name | record immediate |
|---|---|---|---|
| 256 (0x100) | `stick` | Stick | `0x1410aeaa8` |
| 293 (0x125) | `wooden_hoe` | Wooden Hoe | `0x1410afbff` |
| 309 (0x135) | `mana_potion` | Mana Potion | `0x1410b0992` |
| 339 (0x153) | `canvas` | Canvas | `0x1410b23d0` |
| 495 (0x1ef) | `heros_shield` | Hero's Shield | `0x1410b42df` |
| 500 (0x1f4) | `magic_mirror` | Magic Mirror | `0x1410b474a` |
| 511 (0x1ff) | `lamp_purple` | Purple Lamp | `0x1410b4c46` |
| 590 (0x24e) | `ladder` | Rope | `0x1410b6776` |
| 644 (0x284) | `christmas_bed` | Christmas Bed | `0x1410b881c` |

The full 58-row table is in `docs/ITEMS.md` under `NUMERIC-IDS:BEGIN/END`.
`stick` = 256 implies 0..255 are block ids (inferred from the first item id; the
block registry itself was not enumerated here). Id tokens may be aliases
(`ladder` for `rope`, `heros_shield` for `hero_shield`).

Observed wire ids with no recovered name remain unknown: 3, 5, 45, 266, 281, 282,
295, 339, 353, 355, 559, 599, 600 (cited from `docs/CHARACTER.md:304-308` and
`.opencode-findings/creative-server-grant-options.md:138-151`; item type ids only,
no player data).

## 2. Inventory and equipment slots

- `Inventory` has exactly 18 fields (`%TEMP%\pebble_strings.txt:88508`, VA
  `0x1421c9058`):
  `main backpack quiver armor ring shield cape lantern cart pouch coins production wallet sel containers next_id chests bottles`.
  The previous 16-field reading was a truncated quote; `next_id` and `chests` were
  missing.
- Armor order is verified at `%TEMP%\pebble_strings.txt:77699` (VA
  `0x141f3eaea`): `Armor, headArmor, chestArmor, legsArmor, feet` ->
  `armor[0]` head, `[1]` chest, `[2]` legs, `[3]` feet.
- Outfit wire slots (`heldarmorshieldshield_outbacklookleft` at VA
  `0x141f62ef4`): `held`, `armor[4]`, `shield`, `shield_out`, `back`, `look`,
  `left`. Cape travels separately in `wearing.cape`.
- Trim targets are the binary's own slot list (`VA 0x141f3a116`):
  `Usage: /trim <effect-id|world|bound|none> [hand|armor|shield|ring|cape|all]`.
- Ghost slot icons (`VA 0x14218d3e0`) map slots to representative items:
  head=`iron_helmet`, chest=`iron_chestplate`, legs=`iron_leggings`,
  feet=`iron_boots`, ring=`ring_band`, back=`backpack`, quiver=`quiver`,
  shield=`shield`, cape=`cape`, lantern=`fairy_bottle` (placeholder),
  cart=`minecart`, pouch=`coin_pouch`.
- Container rules: `Only arrows go in a quiver` (VA `0x141f415ea`),
  `Can't go in a pouch` (VA `0x141f40e9d`), `Storage Pouch (any colour)`.
- Equipment tab labels (VA `0x141f49030`) group `Backpack or quiver` and
  `Ring or trinket`.

Only armor, shield, ring, cape, quiver, backpack, lantern, cart, pouch and bottles
are **verified** slots. Tool/wand hand placement and the `main` default are
**inferred**.

## 3. Blocks vs items

Blocks and items are separate registries. The block name table starts at VA
`0x142206490` (dump line 92864, `airAirstoneStonecobbleCobblestone...`); the item
name literal starts at `0x1422043f8`. The block/material `Entry` struct has 24
fields (`Entryfamilysubtypeformtexturerarity...sound` at file offset
`0x21b41b0`). `BlockEdit.material` names a block material; `SavedStack.id` names
an item. The numeric id spaces are likewise separate (item type id vs block id);
only the item id field at record `+0x28` is established here.

## 4. Files changed

- `docs/ITEMS.md` - updated in place (+553/-17 lines): build header corrected to
  1207 with the 1206/1203 copies disambiguated; `Inventory` 18 fields; new §1.5
  slots; new §2.5 numeric ids; generated §10 token catalogue; §9 updated.
- `_re/item_catalog.py` - **new** generator (token catalogue + numeric anchors,
  `--check`, `--update`). No other file was touched.

Nothing was committed or pushed.

## 5. Checks / tests

- `python _re/item_catalog.py --exe <1207> --check` -> `181 groups, 201 lowercase
  tokens, anchors ok` (also 58 numeric anchors).
- `git diff --check -- docs/ITEMS.md` -> clean (exit 0).
- The generator refuses a build it was not pinned to: on the 1206 repo binary it
  exits with `no table references found ... pinned to build 2026121207`.
- No unit tests were added; the `--check` invariants (group count, token count,
  `stick`/`magic_mirror`/`iron_helmet` anchors) are the synthetic test.

## 6. Unknowns

- Full `name -> u16` item id map (only 58 anchors recovered).
- Names for the observed wire ids (3, 5, 45, 266, 281, 282, 295, 339, 353, 355,
  559, 599, 600).
- `data` bit layout, `origin`/`surface_style`/`armor_style` enums, per-item
  durability and max stack.
- Exact `Inventory.wallet`/`production`/`sel`/`containers`/`next_id` semantics.
- Whether the 0..255 block-id range is exactly full.

No captures, assets, player ids, seeds, coordinates, account data or the binary
were published in this report. Static analysis only; no client, server or proxy
was attached to or restarted.

# Pebble item system and catalogue

> **Incomplete research catalogue:** 214 item records with token and display
> name have been decoded statically for the 1207 baseline build. The full item
> and block ID maps and most item-to-slot bindings are not yet known; slot
> guesses are not authoritative.
>
> For the current **1602** build the id space is 256-749: ids 650-749 are new
> and id 625 is renamed Magnetic Dust (see §2.5.7).
>
> Every table in this document describes build **1602** unless a section names
> another build (see "Build 2001" and "Build 2301 and 2801"). Since 2026-12-31
> the default build is **2801** (`2026122801`); on 2301 the id space is 256-755
> and on 2801 it is 256-815.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001` (`Pebble.exe`, 54,460,928 bytes, SHA-256
`25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`) keeps the
1602 table index-stable and grows it. The record array moved from
`0x14257CF40` to **`0x142DFEB00`** and now holds **500** records, ids
**256-755** (1602: 494 records, ids 256-749), stride `0x60`. Added (750-755):
`beanstalk`, `bean_leaf`, `cloud_jelly`, `magic_bean`, `pumpkin_seeds`,
`stone_knight_shield`. 0 removed, 39 changed records, and **no id in 256-749 was
renumbered**. `magic_dust` moved from id **557 to 625**; 656/657/659/670/676 are
now `retired_*` tokens (no longer `steel`, `steel_block`, `wire`,
`magnetic_battery`, `creative_magnetic_battery`). Full diff, complete 2001 table
and confidence/gaps: [`docs/builds/2001/items.md`](../../builds/2001/items.md).

## Build 2301 and 2801

> Derived from the 2301 exe SHA-256 `ec7ed143...` and the 2801 exe SHA-256
> `bd189af2...`, 2026-12-31 (static harvest: no game launched, no code edited).
> Machine-readable data: `_re/registry_ids_2301_vs_2801.json`; full report:
> [`docs/builds/2801/registry-ids.md`](../../builds/2801/registry-ids.md).
> Since 2026-12-31 **2801** (`2026122801`) is the default build; **2301**
> (`2026122301`) is the previous one. Every table in this document describes
> build 1602 unless a section names another build.

### Item definition tables (2301 and 2801)

The static item definition table is an array of `0x60`-byte records. Fields read:
`+0x08/+0x10` token ptr/len, `+0x18/+0x20` slot, `+0x28/+0x30` kind,
`+0x38/+0x40` source, `+0x48` packed qword (`low16` = item id).

| | 2301 | 2801 |
|---|---|---|
| table VA (id 256) | `0x142E2D228` | `0x14371F958` |
| record stride | `0x60` | `0x60` |
| id field | qword at `+0x48`, low 16 bits | qword at `+0x48`, low 16 bits |
| records | 500 | 560 |
| id range | 256-755 | 256-815 |
| common ids | 500 | 500 |
| new in 2801 | - | 60 (ids 756-815) |
| removed in 2801 | - | 0 |
| changed in common ids | - | 69 (token/slot/kind/source/packed only, never the id) |

**Ids <= 755 are unchanged between 2301 and 2801.** The 2301 table holds ids
256-755 (500 records); the 2801 table holds ids 256-815 (560 records). No item
id was renumbered: 2301 and 2801 share all 500 ids 256-755, with 69 field-only
changes and 60 new ids 756-815 on 2801.

### Named ids (unchanged on both builds)

| id | token | display name | kind | source | record 2301 | record 2801 |
|---:|---|---|---|---|---|---|
| 263 | `arrow` | Arrow | None | craft,purchase,loot | `0x142e2d4c8` | `0x14371fbf8` |
| 264 | `bow` | Bow | Bow | craft,purchase,loot | `0x142e2d528` | `0x14371fc58` |
| 270 | `wooden_sword` | Wooden Sword | Tool | world | `0x142e2d768` | `0x14371fe98` |
| 274 | `stone_sword` | Stone Sword | Tool | world | `0x142e2d8e8` | `0x143720018` |
| 344 | `canvas_3x2` | Long Canvas (3x2) | None | world | `0x142e2f328` | `0x143721a58` |
| 355 | `iron_sword` | Iron Sword | Tool | craft,purchase | `0x142e2f748` | `0x143721e78` |
| 553 | `empty_bottle` | Empty Bottle | None | craft | `0x142e34188` | `0x1437268b8` |
| 569 | `magical_pencil` | Magical Pencil | None | purchase,quest | `0x142e34788` | `0x143726eb8` |
| 607 | `copper_sword` | Copper Sword | Tool | craft | `0x142e355c8` | `0x143727cf8` |
| 609 | `wooden_sign` | Wooden Sign | Prop | craft | `0x142e35688` | `0x143727db8` |

In particular `wooden_sign` is id **609**, `canvas_3x2` is id **344**, the swords
are 270 (`wooden_sword`), 274 (`stone_sword`), 355 (`iron_sword`) and 607
(`copper_sword`), bow is 264, arrow is 263, Empty Bottle is 553 and Magical
Pencil is 569 - all with the same ids on 2301 and 2801.

Display names are not a record field; they come from the concatenated name table
(2301 `0x142713CF0`, 2,348 printable bytes; 2801 `0x14304B548`, 2,258 printable
bytes). In 2801 the literal `Raw Porkchop` count is 0 (`Meat` 26) and `Cooked
Porkchop` is 0 (`Cooked Meat` 13), so the report infers 260 `porkchop` display
`Raw Porkchop` -> `Meat` and 261 `cooked_porkchop` display `Cooked Porkchop` ->
`Cooked Meat` (inferred by position; tokens, kinds, sources and ids are exact).
`Wooden Sign` and `Long Canvas (3x2)` still appear 13 times each in both builds.

### 60 new items in 2801 (ids 756-815)

Display names are given only where the report's name-table section gives them, and
are inferred by position; otherwise the token is the only known name.

| id | token | display name | kind | source | packed |
|---:|---|---|---|---|---|
| 756 | `plastic_bricks` | Plastic Bricks | Block | mine,creative | `0x01010000004002f4` |
| 757 | `peach` | - | Food | mine | `0x01010000000102f5` |
| 758 | `plum` | - | Food | mine | `0x01010000000102f6` |
| 759 | `pear` | - | Food | mine | `0x01010000000102f7` |
| 760 | `apple_sapling` | - | Block | craft,mine | `0x01010000004002f8` |
| 761 | `orange_sapling` | - | Block | craft,mine | `0x01010000004002f9` |
| 762 | `peach_sapling` | - | Block | craft,mine | `0x01010000004002fa` |
| 763 | `plum_sapling` | - | Block | craft,mine | `0x01010000004002fb` |
| 764 | `pear_sapling` | - | Block | craft,mine | `0x01010000004002fc` |
| 765 | `giant_apple` | - | Block | craft,mine | `0x01010000004002fd` |
| 766 | `giant_orange` | - | Block | craft,mine | `0x01010000004002fe` |
| 767 | `giant_peach` | - | Block | craft,mine | `0x01010000004002ff` |
| 768 | `giant_plum` | - | Block | craft,mine | `0x0101000000400300` |
| 769 | `giant_pear` | - | Block | craft,mine | `0x0101000000400301` |
| 770 | `oats` | - | None | harvest | `0x0101000000400302` |
| 771 | `grapes` | - | Food | harvest | `0x0101000000010303` |
| 772 | `tomato` | - | Food | harvest | `0x0101000000010304` |
| 773 | `strawberry` | - | Food | harvest | `0x0101000000010305` |
| 774 | `moon_turnip` | - | Food | harvest | `0x0101000000010306` |
| 775 | `lantern_pepper` | - | Food | harvest | `0x0101000000010307` |
| 776 | `oat_seeds` | - | Seeds | craft,mine | `0x0101000000400308` |
| 777 | `grape_seeds` | - | Seeds | craft,mine | `0x0101000000400309` |
| 778 | `tomato_seeds` | - | Seeds | craft,mine | `0x010100000040030a` |
| 779 | `strawberry_seeds` | - | Seeds | craft,mine | `0x010100000040030b` |
| 780 | `moon_turnip_seeds` | - | Seeds | craft,mine | `0x010100000040030c` |
| 781 | `lantern_pepper_seeds` | - | Seeds | craft,mine | `0x010100000040030d` |
| 782 | `orange` | - | Food | mine | `0x010100000001030e` |
| 783 | `retired_783` | - | None | legacy | `0x000001000040030f` |
| 784 | `retired_784` | - | None | legacy | `0x0000010000400310` |
| 785 | `retired_785` | - | None | legacy | `0x0000010000400311` |
| 786 | `retired_786` | - | None | legacy | `0x0000010000400312` |
| 787 | `retired_787` | - | None | legacy | `0x0000010000400313` |
| 788 | `retired_788` | - | None | legacy | `0x0000010000400314` |
| 789 | `retired_789` | - | None | legacy | `0x0000010000400315` |
| 790 | `retired_790` | - | None | legacy | `0x0000010000400316` |
| 791 | `retired_791` | - | None | legacy | `0x0000010000400317` |
| 792 | `signed_canvas` | - | None | world | `0x0101000000010318` |
| 793 | `alligator_gar` | - | None | world | `0x0101000000010319` |
| 794 | `beluga_whale` | - | None | world | `0x010100000001031a` |
| 795 | `blue_lobster` | - | None | world | `0x010100000001031b` |
| 796 | `blue_whale` | - | None | world | `0x010100000001031c` |
| 797 | `box_jellyfish` | - | None | world | `0x010100000001031d` |
| 798 | `colossal_squid` | - | None | world | `0x010100000001031e` |
| 799 | `crawfish` | - | None | world | `0x010100000001031f` |
| 800 | `dolphin` | - | None | world | `0x0101000000010320` |
| 801 | `giant_squid` | - | None | world | `0x0101000000010321` |
| 802 | `goldfish` | - | None | world | `0x0101000000010322` |
| 803 | `great_white_shark` | - | None | world | `0x0101000000010323` |
| 804 | `hammerhead_shark` | - | None | world | `0x0101000000010324` |
| 805 | `humpback_whale` | - | None | world | `0x0101000000010325` |
| 806 | `narwhal` | - | None | world | `0x0101000000010326` |
| 807 | `orca` | - | None | world | `0x0101000000010327` |
| 808 | `reef_shark` | - | None | world | `0x0101000000010328` |
| 809 | `sablefish` | - | None | world | `0x0101000000010329` |
| 810 | `sea_horse` | - | None | world | `0x010100000001032a` |
| 811 | `sperm_whale` | - | None | world | `0x010100000001032b` |
| 812 | `mailbox` | Mailbox | Prop | craft | `0x010100000010032c` |
| 813 | `guestbook` | Guestbook | Prop | craft | `0x010100000010032d` |
| 814 | `clay_golem` | - | None | world | `0x010100000001032e` |
| 815 | `printing_press` | Printing Press | Prop | craft | `0x010100000010032f` |

Ids 783-791 are `retired_783`-`retired_791` (kind `None`, source `legacy`). The
report also notes 2801 adds localisation keys `item.PLASTIC_BRICKS`,
`item.MAILBOX`, `item.GUESTBOOK`, `item.PRINTING_PRESS` and `item.SIGN`.

### 69 field-only changes in common ids (2301 -> 2801)

The `token` column is the 2301 token; no id changed. 50 are fish token renames,
6 are retirements (source -> `legacy`, packed flag bit set), 12 are source-only
edits and 1 is a slot edit (297 `cape`: slot `Back` -> `Cape`).

| id | token (2301) | field | 2301 value | 2801 value |
|---:|---|---|---|---|
| 258 | `apple` | source | `purchase,loot` | `purchase,loot,mine` |
| 297 | `cape` | slot | `Back` | `Cape` |
| 320 | `magma_crystal` | source | `purchase,mine` | `purchase,mine,loot` |
| 336 | `heart_crystal` | source | `world` | `world,loot` |
| 441 | `gold_ingot` | source | `craft,smelt,mine` | `craft,smelt,mine,loot` |
| 442 | `copper_ingot` | source | `craft,smelt,mine` | `craft,smelt,mine,loot` |
| 493 | `grass_seeds` | source | `purchase` | `purchase,loot` |
| 558 | `red_shell` | source | `world` | `world,loot` |
| 559 | `green_shell` | source | `world` | `world,loot` |
| 560 | `spike` | source | `world` | `world,loot` |
| 568 | `mana_crystal` | source | `purchase` | `purchase,loot` |
| 649 | `eyeball` | source | `world` | `world,loot` |
| 653 | `gold_plate` | source; packed | `world`; `0x010100000040028d` | `legacy`; `0x010101000040028d` |
| 658 | `engine` | source; packed | `craft`; `0x0101000000400292` | `legacy`; `0x0101010000400292` |
| 663 | `conveyor_belt` | source; packed | `craft`; `0x0101000000400297` | `legacy`; `0x0101010000400297` |
| 665 | `steel_crusher` | source; packed | `craft`; `0x0101000000400299` | `legacy`; `0x0101010000400299` |
| 666 | `steel_assembler` | source; packed | `craft`; `0x010100000040029a` | `legacy`; `0x010101000040029a` |
| 669 | `magnetic_generator` | source; packed | `craft`; `0x010100000040029d` | `legacy`; `0x010101000040029d` |
| 680 | `silver_sardine` | token | `silver_sardine` | `sardine` |
| 681 | `blue_mackerel` | token | `blue_mackerel` | `mackerel` |
| 682 | `kelp_cod` | token | `kelp_cod` | `cod` |
| 683 | `sunfin_tuna` | token | `sunfin_tuna` | `tuna` |
| 684 | `coral_snapper` | token | `coral_snapper` | `snapper` |
| 685 | `river_perch` | token | `river_perch` | `perch` |
| 686 | `brook_trout` | token | `brook_trout` | `trout` |
| 687 | `golden_carp` | token | `golden_carp` | `carp` |
| 688 | `whisker_catfish` | token | `whisker_catfish` | `catfish` |
| 689 | `reed_minnow` | token | `reed_minnow` | `minnow` |
| 690 | `mangrove_goby` | token | `mangrove_goby` | `goby` |
| 691 | `moss_guppy` | token | `moss_guppy` | `guppy` |
| 692 | `lily_gourami` | token | `lily_gourami` | `gourami` |
| 693 | `frost_char` | token | `frost_char` | `char` |
| 694 | `snowwhite_dace` | token | `snowwhite_dace` | `dace` |
| 695 | `oasis_pupfish` | token | `oasis_pupfish` | `pupfish` |
| 696 | `sandstripe_loach` | token | `sandstripe_loach` | `loach` |
| 697 | `redwood_salmon` | token | `redwood_salmon` | `salmon` |
| 698 | `maple_darter` | token | `maple_darter` | `darter` |
| 699 | `ember_koi` | token | `ember_koi` | `koi` |
| 700 | `ash_eel` | token | `ash_eel` | `eel` |
| 701 | `obsidian_grouper` | token | `obsidian_grouper` | `grouper` |
| 702 | `cinder_bonefish` | token | `cinder_bonefish` | `bonefish` |
| 703 | `cloudray` | token | `cloudray` | `stingray` |
| 704 | `inkscale` | token | `inkscale` | `squid` |
| 714 | `moon_jellyfish` | token | `moon_jellyfish` | `jellyfish` |
| 715 | `blackfin_tuna` | token | `blackfin_tuna` | `swordfish` |
| 716 | `silver_anchovy` | token | `silver_anchovy` | `anchovy` |
| 717 | `speckled_bream` | token | `speckled_bream` | `bream` |
| 718 | `sunny_bluegill` | token | `sunny_bluegill` | `bluegill` |
| 719 | `rootfin_mullet` | token | `rootfin_mullet` | `mullet` |
| 720 | `glass_goby` | token | `glass_goby` | `shrimp` |
| 721 | `icebound_pike` | token | `icebound_pike` | `pike` |
| 722 | `snowcap_whitefish` | token | `snowcap_whitefish` | `whitefish` |
| 723 | `dune_killifish` | token | `dune_killifish` | `land_fish` |
| 724 | `fern_smelt` | token | `fern_smelt` | `smelt` |
| 725 | `sulfur_skate` | token | `sulfur_skate` | `skate` |
| 726 | `molten_bream` | token | `molten_bream` | `red_lobster` |
| 727 | `basalt_lamprey` | token | `basalt_lamprey` | `lamprey` |
| 728 | `caldera_sturgeon` | token | `caldera_sturgeon` | `sturgeon` |
| 729 | `furnace_angler` | token | `furnace_angler` | `angler_fish` |
| 730 | `sootscale_gar` | token | `sootscale_gar` | `gar` |
| 731 | `comet_dace` | token | `comet_dace` | `starfish` |
| 732 | `halo_koi` | token | `halo_koi` | `butterfly_koi` |
| 733 | `stratus_manta` | token | `stratus_manta` | `manta_ray` |
| 734 | `starlit_eel` | token | `starlit_eel` | `electric_eel` |
| 735 | `rift_carp` | token | `rift_carp` | `platinum_butterfly_koi` |
| 736 | `hollow_angler` | token | `hollow_angler` | `octopus` |
| 737 | `veil_puffer` | token | `veil_puffer` | `puffer_fish` |
| 738 | `eclipse_trout` | token | `eclipse_trout` | `composite_lobster` |
| 753 | `magic_bean` | source | `mine` | `world` |

Confirmed counts from the JSON: 69 changed ids, 60 added ids, 0 removed ids, and
0 moved ids in 256-755.

Jump to the [numeric item table](#254-named-numeric-item-records-generated),
[item token table](#10-item-token-catalogue-generated-1207), or
[inventory and equipment fields](#15-inventory-and-equipment-slots-1207).

Target of this revision: **build `2026121602`**, `Pebble.exe` PE32+ x86-64,
45,645,824 bytes, SHA256
`DDDA72D416682BEFDC914A4129C1613493B32EB7446ACD2AC88463AB206F23BD`
(installed at `D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe`,
image base `0x140000000`).

Previous revision target (kept as historical baseline): **build `2026121207`**,
`Pebble.exe` PE32+ x86-64, 40,893,440 bytes, SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(installed at `%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe`).

Binary copies in this workspace, for disambiguation:

| build | location | size | SHA256 |
|---|---|---|---|
| 2026121602 | `D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe` | 45,645,824 | `DDDA72D4...6F23BD` |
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
- Sections and notes marked **[1602]** are current-build findings for
  `2026121602`; their VAs use the `0x140000000` image base. Sections marked
  **[1207]**, or written against the 1203 build, are kept as historical evidence
  and may not hold for the installed build.

Evidence sources used below:

- `%TEMP%\pebble_strings.txt` - printable-string dump (UTF-16LE, CR line endings;
  line numbers refer to that dump). Only VAs in sections marked [1207] were
  checked against the 1207 binary.
- `_re/extracted/embedded_tables.jsonl` - 4,500 extracted JSON rows.
- `docs/protocol/PROTOCOL.md` - wire message catalog recovered from the serde tag table.
- `assets/` - shipped content in the local checkout (not committed to this repo).
- `_re/item_catalog.py` and `_re/test_item_catalog.py` - hash-pinned generator and
  tests; the generator re-derives the §10 token scan and §2.5.4 record table.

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
`next_id` and `chests` are the two that had been missing. `docs/src/save/SAVES.md:381-384`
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
| `main` | holds stacks (progress schema has `main` as an array, `docs/src/save/SAVES.md:381-384`) | slot count, order, hotbar split |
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
(`docs/src/models/CHARACTER.md:304-308`; example values there are capture data and are not
reproduced here).

### 1.5.3 Equipment fields on the wire (`outfit`/`outfits`)

The field run `heldarmorshieldshield_outbacklookleft` at VA `0x141f62ef4`
(`%TEMP%\pebble_strings.txt` same region) proves these `Outfit` fields exist:
`held`, `armor`, `shield`, `shield_out`, `back`, `look`, `left`. It does not prove
the length of `armor` or that `armor[0]` is the head. `held` and `back` carry item
stacks; the slot comes from the field, not from an id. Cape choice travels in the
separate `wearing` message's `cape` string (`docs/src/models/CHARACTER.md:302-310`).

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

The 1207 UI code also indexes a label table: at `0x1401bd368`, a value
selects `Helmet` for 0, `Chestplate` for 1, `Leggings` for 2 and `Boots` for
values at least 3. The first three strings are selected via the length and
relative-pointer tables at `0x141f4a078` and `0x141f4a07c`; the fallback
starts at `0x1401bdb36`. This verifies **UI label selection**, not the order
of `Inventory.armor` or the equipment acceptance rules.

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
  `edit_blocks` client message carries `edits` (`docs/protocol/PROTOCOL.md:95`); `BlockEdit` is
  presumably the element type of that list (**unverified**).

### 2.4 Namespace string

`%TEMP%\pebble_strings.txt:92847` contains the single string `minecraft:pebble:` - a
resource namespace used with the asset lookup. No other namespace forms occur.

### 2.5 Numeric item type ids [1207]

#### 2.5.1 The distinct id spaces

| id | where | evidence |
|---|---|---|
| **item type id** | `Stack.id` / `SavedStack.id`, `creative_stack.item`, outfit `held`/`armor`/`back` entries | numeric field; the item-record field at `+0x28` is a 16-bit `word` (§2.5.2). The exact serde integer width on the wire is **not re-derived** here |
| **ground/instance id** | `GroundItem.id`, `ground_news[].id`, `take_ground_item.id` | a separate object field in the same message (`docs/protocol/PROTOCOL.md:100-117`) |
| **player id** | roster/outfits `id` | 32-hex string or server-assigned; never an item id |
| **slot index** | position inside a slot list (e.g. the armor list) | index semantics are **inferred** (§1.5.2) |
| **registration index** | value stored in the name registry | returned by `sub_140e8a9a0`; only an item type id when associated with an item record |

The first two are easy to confuse because both fields are called `id` in the
same JSON object. The shape (`docs/protocol/PROTOCOL.md:100-117`), with synthetic placeholders -
these are not captured values:

```
{"type":"throw_ground_item","realm":{...},
 "item":{"id":<ground entity>,"stack":{"id":<item type>,"n":<count>},...}}
```

Here `item.id` is the ground entity and `item.stack.id` is the item type. An
`Inventory.main` entry is `{id,n,data}` (`docs/src/save/SAVES.md:381-384`); which of its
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
- `sub_1410ad700` (`0x1410ad700`) builds item records with stride `0x38`. At
  offsets `+0x00`/`+0x08` and `+0x10`/`+0x18` are the token and display-name
  pointer/length pairs; the low word at `+0x28` carries the numeric ID. The
  separate lookup result goes at `+0x30`; it is not the ID in the table below.
  The assertion literal `item ids out of order` (VA `0x142205a38`) is referenced
  at `0x1410b8f57` inside this function.
- The only direct call found is from `0x140ea61aa` in `0x140ea17c0`, after nine
  `sub_140e90130` call sites in that function. The registry is used for more
  than item ids: the initialiser also looks up field-like names such as `quiver`.
  It reads as a general name registry, so a number from it is an item type id
  only when it is stored in an item stack.

The full name-to-item-ID map has not been recovered. In particular, the general
name-registry insertion index is not interchangeable with the item-record ID.

#### 2.5.3 Specific numbers: what is actually established

One number has independent corroboration: **`0x1f4` (500) =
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
number, but it does not independently verify the rest of the id space.

Do not guess other IDs from table position:
`magic_mirror` is at byte offset `0x7eb` (2027) of the main literal and group 93
in the token stream (§10) - neither 2027 nor 93 is 500. It is also not a texture
index (index 71, 0-based, of the 169 shipped item textures).

The §2.5.4 tokens are taken from the records themselves, not from adjacent
texture names. This establishes the strings used in those records, but does not
by itself prove which other strings the game accepts as aliases.

<a id="item-ids"></a>
<a id="candidate-ids"></a>
#### 2.5.4 Named numeric item records (generated)

The **214 rows** below come from `_re/item_catalog.py`: 178 use five exact
record fields (token pointer and length, display-name pointer and length, and
the low word of the packed ID); three more follow the material loops described
in §2.5.5, and 33 follow the late loops described in §2.5.6. The direct
extractor handles the first 30-record allocation and vector appends indexed by
`rcx` or `r8`. The field stores must
share a basic block; a pointer in a Windows x64 nonvolatile register may be
traced back across calls only when there is no intervening write or direct jump
into the window. The record-store VA is included for review. No display name is
inferred by cutting the concatenated literal at a guessed boundary.

These are **static record decodes**, not live-client tests. The conservative
analysis does not fully model indirect branches or all runtime-computed records.
Missing IDs are **unknown**, not necessarily unused. Material-family loops
construct both named and empty-name records; see §2.5.5. The first named number
here is 256; that does not establish how IDs below it work.

The slot column is **inferred from the token name only**, not from an
item-to-slot predicate. `not established` means the slot is unknown, not that
the item cannot be held or stored. For the separate, less reliable token scan
and its older `~N?` candidates, see §10.

<!-- NUMERIC-IDS:BEGIN -->
| item id | record token | display name | likely equipment slot (inferred) | record store |
|---|---|---|---|---|
| 256 (0x100) | `stick` | Stick | not established | `0x1410aeaa8` |
| 257 (0x101) | `coal` | Coal | not established | `0x1410aeaec` |
| 258 (0x102) | `apple` | Apple | not established | `0x1410aeb3d` |
| 259 (0x103) | `bread` | Bread | not established | `0x1410aeb9a` |
| 260 (0x104) | `porkchop` | Raw Porkchop | not established | `0x1410aebfc` |
| 261 (0x105) | `cooked_porkchop` | Cooked Porkchop | not established | `0x1410aec59` |
| 262 (0x106) | `bone` | Bone | not established | `0x1410aecb2` |
| 263 (0x107) | `arrow` | Arrow | not established | `0x1410aed0b` |
| 264 (0x108) | `bow` | Bow | not established | `0x1410aed68` |
| 265 (0x109) | `backpack` | Backpack | backpack slot family | `0x1410aedbb` |
| 266 (0x10a) | `quiver` | Quiver | quiver slot family | `0x1410aee16` |
| 267 (0x10b) | `wooden_pickaxe` | Wooden Pickaxe | not established | `0x1410aee73` |
| 268 (0x10c) | `wooden_axe` | Wooden Axe | not established | `0x1410aeed0` |
| 269 (0x10d) | `wooden_shovel` | Wooden Shovel | not established | `0x1410aef2d` |
| 270 (0x10e) | `wooden_sword` | Wooden Sword | not established | `0x1410aef8a` |
| 271 (0x10f) | `stone_pickaxe` | Stone Pickaxe | not established | `0x1410aefe7` |
| 272 (0x110) | `stone_axe` | Stone Axe | not established | `0x1410af044` |
| 273 (0x111) | `stone_shovel` | Stone Shovel | not established | `0x1410af0a1` |
| 274 (0x112) | `stone_sword` | Stone Sword | not established | `0x1410af0fe` |
| 275 (0x113) | `iron_ingot` | Iron Ingot | not established | `0x1410af157` |
| 276 (0x114) | `leather` | Leather | not established | `0x1410af1b0` |
| 277 (0x115) | `leather_helmet` | Leather Cap | armor slot (head by name) | `0x1410af20d` |
| 278 (0x116) | `leather_chestplate` | Leather Tunic | armor slot (chest by name) | `0x1410af26a` |
| 279 (0x117) | `leather_leggings` | Leather Pants | armor slot (legs by name) | `0x1410af2c7` |
| 280 (0x118) | `leather_boots` | Leather Boots | armor slot (feet by name) | `0x1410af324` |
| 281 (0x119) | `iron_helmet` | Iron Helmet | armor slot (head by name) | `0x1410af381` |
| 282 (0x11a) | `iron_chestplate` | Iron Chestplate | armor slot (chest by name) | `0x1410af3d6` |
| 283 (0x11b) | `iron_leggings` | Iron Leggings | armor slot (legs by name) | `0x1410af42c` |
| 284 (0x11c) | `iron_boots` | Iron Boots | armor slot (feet by name) | `0x1410af482` |
| 285 (0x11d) | `bone_ring` | Bone Ring | ring slot family | `0x1410af4d1` |
| 286 (0x11e) | `potion_healing` | Potion of Healing | not established | `0x1410af5c7` |
| 287 (0x11f) | `potion_regeneration` | Potion of Regeneration | not established | `0x1410af6a9` |
| 288 (0x120) | `potion_swiftness` | Potion of Swiftness | not established | `0x1410af78b` |
| 289 (0x121) | `potion_leaping` | Potion of Leaping | not established | `0x1410af86d` |
| 290 (0x122) | `potion_night_vision` | Potion of Night Vision | not established | `0x1410af94f` |
| 291 (0x123) | `potion_strength` | Potion of Strength | not established | `0x1410afa31` |
| 292 (0x124) | `shield` | Shield | shield slot family | `0x1410afb11` |
| 293 (0x125) | `wooden_hoe` | Wooden Hoe | not established | `0x1410afbff` |
| 294 (0x126) | `stone_hoe` | Stone Hoe | not established | `0x1410afce6` |
| 295 (0x127) | `wheat_seeds` | Wheat Seeds | not established | `0x1410afdcd` |
| 296 (0x128) | `wheat` | Wheat | not established | `0x1410afead` |
| 297 (0x129) | `cape` | Cape | cape slot family | `0x1410aff8d` |
| 298 (0x12a) | `lantern` | Lantern | lantern slot family | `0x1410affe8` |
| 300 (0x12c) | `gold_coin` | Gold Coin | not established | `0x1410b01b0` |
| 301 (0x12d) | `old_coin_a` | Gold Coin | not established | `0x1410b0289` |
| 302 (0x12e) | `old_coin_b` | Gold Coin | not established | `0x1410b0362` |
| 303 (0x12f) | `old_coin_c` | Gold Coin | not established | `0x1410b043b` |
| 304 (0x130) | `coin_pouch` | Coin Pouch | pouch slot family | `0x1410b051b` |
| 305 (0x131) | `ring_of_magic` | Ring of Magic | ring slot family | `0x1410b05fb` |
| 306 (0x132) | `ring_of_healing` | Ring of Healing | ring slot family | `0x1410b06db` |
| 307 (0x133) | `speed_boots` | Speed Boots | armor slot (feet by name) | `0x1410b07c2` |
| 308 (0x134) | `book_of_healing` | Book of Healing | not established | `0x1410b08a4` |
| 309 (0x135) | `mana_potion` | Mana Potion | not established | `0x1410b0992` |
| 310 (0x136) | `wand` | Wand | not established | `0x1410b0a7b` |
| 311 (0x137) | `fire_wand` | Fire Wand | not established | `0x1410b0b64` |
| 312 (0x138) | `ice_wand` | Ice Wand | not established | `0x1410b0c4d` |
| 315 (0x13b) | `minecart` | Minecart | cart slot family | `0x1410b0eef` |
| 316 (0x13c) | `flint_and_steel` | Flint and Steel | not established | `0x1410b0fcf` |
| 320 (0x140) | `magma_crystal` | Magma Crystal | not established | `0x1410b1352` |
| 321 (0x141) | `book` | Book | not established | `0x1410b1432` |
| 322 (0x142) | `written_book` | Written Book | not established | `0x1410b1512` |
| 323 (0x143) | `candle` | Candle | not established | `0x1410b15f2` |
| 324 (0x144) | `tool_rack` | Tool Rack | not established | `0x1410b16d9` |
| 325 (0x145) | `armor_stand` | Armor Stand | not established | `0x1410b17c0` |
| 326 (0x146) | `statue` | Stone Statue | not established | `0x1410b18a7` |
| 327 (0x147) | `cushion` | Cushion | not established | `0x1410b1995` |
| 328 (0x148) | `blue_cushion` | Blue Cushion | not established | `0x1410b1a7c` |
| 329 (0x149) | `green_cushion` | Green Cushion | not established | `0x1410b1b6a` |
| 330 (0x14a) | `cream_cushion` | Cream Cushion | not established | `0x1410b1c58` |
| 331 (0x14b) | `planter` | Planter | not established | `0x1410b1d3f` |
| 332 (0x14c) | `skybell` | Skybell | not established | `0x1410b1e1f` |
| 333 (0x14d) | `watering_can` | Watering Can | not established | `0x1410b1eff` |
| 334 (0x14e) | `furnace` | Furnace | not established | `0x1410b1fe6` |
| 335 (0x14f) | `fishing_rod` | Fishing Rod | not established | `0x1410b20c6` |
| 336 (0x150) | `heart_crystal` | Heart Crystal | not established | `0x1410b21a6` |
| 337 (0x151) | `soul_crystal` | Soul Crystal | not established | `0x1410b228d` |
| 339 (0x153) | `canvas` | Canvas | not established | `0x1410b23d0` |
| 340 (0x154) | `canvas_2x1` | Wide Canvas (2x1) | not established | `0x1410b24b0` |
| 341 (0x155) | `canvas_1x2` | Tall Canvas (1x2) | not established | `0x1410b2597` |
| 342 (0x156) | `canvas_2x2` | Large Canvas (2x2) | not established | `0x1410b267e` |
| 343 (0x157) | `canvas_3x3` | Grand Canvas (3x3) | not established | `0x1410b2765` |
| 344 (0x158) | `canvas_3x2` | Long Canvas (3x2) | not established | `0x1410b284c` |
| 345 (0x159) | `paper` | Paper | not established | `0x1410b292c` |
| 346 (0x15a) | `camera` | Camera | not established | `0x1410b2a0c` |
| 347 (0x15b) | `photo` | Photo | not established | `0x1410b2aec` |
| 348 (0x15c) | `map` | Map | not established | `0x1410b2bcc` |
| 349 (0x15d) | `bucket` | Bucket | not established | `0x1410b2cae` |
| 350 (0x15e) | `water_bucket` | Bucket of Water | not established | `0x1410b2d97` |
| 351 (0x15f) | `lava_bucket` | Bucket of Lava | not established | `0x1410b2e80` |
| 352 (0x160) | `iron_pickaxe` | Iron Pickaxe | not established | `0x1410b2f67` |
| 353 (0x161) | `iron_axe` | Iron Axe | not established | `0x1410b304e` |
| 354 (0x162) | `iron_shovel` | Iron Shovel | not established | `0x1410b3135` |
| 355 (0x163) | `iron_sword` | Iron Sword | not established | `0x1410b321c` |
| 356 (0x164) | `iron_hoe` | Iron Hoe | not established | `0x1410b3303` |
| 387 (0x183) | `sulfur` | Sulfur | not established | `0x1410b3658` |
| 441 (0x1b9) | `gold_ingot` | Gold Ingot | not established | `0x1410b389a` |
| 442 (0x1ba) | `copper_ingot` | Copper Ingot | not established | `0x1410b389a` |
| 488 (0x1e8) | `jelly` | Jelly | not established | `0x1410b3cb1` |
| 489 (0x1e9) | `fire_jelly` | Fire Jelly | not established | `0x1410b3d98` |
| 490 (0x1ea) | `magic_key` | Magic Key | not established | `0x1410b3e78` |
| 491 (0x1eb) | `genie_bottle` | Genie Bottle | not established | `0x1410b3f58` |
| 492 (0x1ec) | `genie_bottle_full` | Genie Bottle | not established | `0x1410b4031` |
| 493 (0x1ed) | `grass_seeds` | Grass Seeds | not established | `0x1410b4118` |
| 494 (0x1ee) | `old_book` | Old Book | not established | `0x1410b41f8` |
| 495 (0x1ef) | `heros_shield` | Hero's Shield | shield slot family | `0x1410b42df` |
| 496 (0x1f0) | `fairy_in_a_bottle` | Fairy in a Bottle | not established | `0x1410b43c6` |
| 497 (0x1f1) | `magic_dye` | Magic Dye | not established | `0x1410b44a6` |
| 498 (0x1f2) | `sugar` | Sugar | not established | `0x1410b458d` |
| 499 (0x1f3) | `wind_chime` | Wind Chime | not established | `0x1410b4674` |
| 500 (0x1f4) | `magic_mirror` | Magic Mirror | not established | `0x1410b4754` |
| 501 (0x1f5) | `sporecap` | Sporecap | not established | `0x1410b47b6` |
| 502 (0x1f6) | `chocolate_bar` | Chocolate Bar | not established | `0x1410b48a4` |
| 503 (0x1f7) | `neon_red` | Red Neon Light | not established | `0x1410b4906` |
| 504 (0x1f8) | `neon_green` | Green Neon Light | not established | `0x1410b496e` |
| 505 (0x1f9) | `neon_blue` | Blue Neon Light | not established | `0x1410b49d6` |
| 506 (0x1fa) | `neon_purple` | Purple Neon Light | not established | `0x1410b4a3e` |
| 507 (0x1fb) | `lamp` | Lamp | not established | `0x1410b4aa6` |
| 508 (0x1fc) | `lamp_red` | Red Lamp | not established | `0x1410b4b0e` |
| 509 (0x1fd) | `lamp_green` | Green Lamp | not established | `0x1410b4b76` |
| 510 (0x1fe) | `lamp_blue` | Blue Lamp | not established | `0x1410b4bde` |
| 511 (0x1ff) | `lamp_purple` | Purple Lamp | not established | `0x1410b4c46` |
| 553 (0x229) | `empty_bottle` | Empty Bottle | not established | `0x1410b537f` |
| 554 (0x22a) | `dungeon_map` | Dungeon Map | not established | `0x1410b5461` |
| 555 (0x22b) | `small_key` | Small Key | not established | `0x1410b553c` |
| 556 (0x22c) | `big_key` | Master Key | not established | `0x1410b5617` |
| 557 (0x22d) | `magic_dust` | Magic Dust | not established | `0x1410b56f2` |
| 558 (0x22e) | `red_shell` | Red Shell | not established | `0x1410b57d4` |
| 559 (0x22f) | `green_shell` | Green Shell | not established | `0x1410b58b6` |
| 560 (0x230) | `spike` | Spike | not established | `0x1410b5991` |
| 563 (0x233) | `burnt_log` | Burnt Log | not established | `0x1410b5ba3` |
| 564 (0x234) | `ash_block` | Ash Block | not established | `0x1410b5c0b` |
| 565 (0x235) | `ash_pile` | Ash Pile | not established | `0x1410b5cf4` |
| 566 (0x236) | `bomb` | Bomb | not established | `0x1410b5d4f` |
| 567 (0x237) | `golem_shield` | Golem Shield | shield slot family | `0x1410b5e31` |
| 568 (0x238) | `mana_crystal` | Mana Crystal | not established | `0x1410b5f13` |
| 569 (0x239) | `magical_pencil` | Magical Pencil | not established | `0x1410b5fee` |
| 570 (0x23a) | `gold_chest` | Gold Chest | not established | `0x1410b6050` |
| 571 (0x23b) | `trophy_gold` | Gold Trophy | not established | `0x1410b6139` |
| 572 (0x23c) | `trophy_silver` | Silver Trophy | not established | `0x1410b621b` |
| 573 (0x23d) | `trophy_copper` | Copper Trophy | not established | `0x1410b62fd` |
| 574 (0x23e) | `poppy` | Poppy | not established | `0x1410b6387` |
| 575 (0x23f) | `emberspire` | Emberspire | not established | `0x1410b6387` |
| 576 (0x240) | `mintfrost` | Mintfrost | not established | `0x1410b6387` |
| 577 (0x241) | `velvet_spur` | Velvet Spur | not established | `0x1410b6387` |
| 578 (0x242) | `flower` | Flower | not established | `0x1410b6387` |
| 579 (0x243) | `oasis_crown` | Oasis Crown | not established | `0x1410b6387` |
| 580 (0x244) | `meadow_freckles` | Meadow Freckles | not established | `0x1410b6387` |
| 581 (0x245) | `duskcap` | Duskcap | not established | `0x1410b6387` |
| 582 (0x246) | `ambercap` | Ambercap | not established | `0x1410b6387` |
| 583 (0x247) | `peachplume` | Peachplume | not established | `0x1410b6387` |
| 584 (0x248) | `butter_ruffle` | Butter Ruffle | not established | `0x1410b6387` |
| 585 (0x249) | `nightbriar` | Nightbriar | not established | `0x1410b6387` |
| 586 (0x24a) | `sunflower` | Sunflower | not established | `0x1410b6387` |
| 587 (0x24b) | `spikes` | Spikes | not established | `0x1410b65b6` |
| 588 (0x24c) | `iron_bars` | Iron Bars | not established | `0x1410b661e` |
| 589 (0x24d) | `chain` | Chain | not established | `0x1410b6686` |
| 590 (0x24e) | `ladder` | Rope | not established | `0x1410b6776` |
| 591 (0x24f) | `skull_post` | Skull on a Stake | not established | `0x1410b67d8` |
| 592 (0x250) | `explosive_barrel` | Explosive Barrel | not established | `0x1410b6840` |
| 594 (0x252) | `unlit_lantern` | Unlit Lantern | lantern slot family | `0x1410b6985` |
| 595 (0x253) | `purple_maple_log` | Maple Log | not established | `0x1410b69ed` |
| 596 (0x254) | `moss_block` | Moss Block | not established | `0x1410b6a55` |
| 597 (0x255) | `ring` | Ring | ring slot family | `0x1410b6b3e` |
| 598 (0x256) | `world_trim` | World Trim | not established | `0x1410b6c28` |
| 599 (0x257) | `flint` | Flint | not established | `0x1410b6d03` |
| 600 (0x258) | `crude_pickaxe` | Crude Pickaxe | not established | `0x1410b704c` |
| 601 (0x259) | `crude_axe` | Crude Axe | not established | `0x1410b704c` |
| 602 (0x25a) | `bone_pickaxe` | Bone Pickaxe | not established | `0x1410b704c` |
| 603 (0x25b) | `bone_axe` | Bone Axe | not established | `0x1410b704c` |
| 604 (0x25c) | `copper_pickaxe` | Copper Pickaxe | not established | `0x1410b704c` |
| 605 (0x25d) | `copper_axe` | Copper Axe | not established | `0x1410b704c` |
| 606 (0x25e) | `copper_shovel` | Copper Shovel | not established | `0x1410b704c` |
| 607 (0x25f) | `copper_sword` | Copper Sword | not established | `0x1410b704c` |
| 608 (0x260) | `copper_hoe` | Copper Hoe | not established | `0x1410b704c` |
| 609 (0x261) | `wooden_sign` | Wooden Sign | not established | `0x1410b722e` |
| 610 (0x262) | `water_jelly` | Water Jelly | not established | `0x1410b7315` |
| 611 (0x263) | `player_head` | Player Head | not established | `0x1410b73f5` |
| 612 (0x264) | `dungeon_chart` | Dungeon Chart | not established | `0x1410b74dc` |
| 613 (0x265) | `string` | String | not established | `0x1410b75bc` |
| 614 (0x266) | `reed` | Reed | not established | `0x1410b76a3` |
| 615 (0x267) | `canvas_2x3` | Tall Canvas (2x3) | not established | `0x1410b778a` |
| 616 (0x268) | `canvas_1x3` | Tall Canvas (1x3) | not established | `0x1410b7871` |
| 617 (0x269) | `cauldron` | Cauldron | not established | `0x1410b78d3` |
| 618 (0x26a) | `potion_fire_resistance` | Potion of Fire Resistance | not established | `0x1410b79bc` |
| 619 (0x26b) | `potion_water_breathing` | Potion of Water Breathing | not established | `0x1410b7a9e` |
| 620 (0x26c) | `potion_poison` | Potion of Poison | not established | `0x1410b7b80` |
| 621 (0x26d) | `potion_resistance` | Potion of Resistance | not established | `0x1410b7c62` |
| 622 (0x26e) | `potion_slow_fall` | Potion of Slow Falling | not established | `0x1410b7d44` |
| 623 (0x26f) | `message_bottle` | Message in a Bottle | not established | `0x1410b7e24` |
| 624 (0x270) | `snowball` | Snowball | not established | `0x1410b7f04` |
| 625 (0x271) | `magma_dust` | Magma Dust | not established | `0x1410b7fe4` |
| 626 (0x272) | `maple_planks` | Maple Planks | not established | `0x1410b8046` |
| 627 (0x273) | `redwood_planks` | Redwood Planks | not established | `0x1410b80ae` |
| 628 (0x274) | `mangrove_planks` | Mangrove Planks | not established | `0x1410b8116` |
| 629 (0x275) | `pine_sapling` | Pine Sapling | not established | `0x1410b81ef` |
| 630 (0x276) | `redwood_sapling` | Redwood Sapling | not established | `0x1410b82d0` |
| 631 (0x277) | `mangrove_sapling` | Mangrove Sapling | not established | `0x1410b83b1` |
| 632 (0x278) | `santa_hat` | Santa Hat | not established | `0x1410b8594` |
| 633 (0x279) | `reindeer_antlers` | Reindeer Antlers | not established | `0x1410b8594` |
| 634 (0x27a) | `christmas_jumper` | Christmas Jumper | not established | `0x1410b8594` |
| 635 (0x27b) | `elf_boots` | Elf Boots | armor slot (feet by name) | `0x1410b8594` |
| 636 (0x27c) | `candy_cane_pickaxe` | Candy Cane | not established | `0x1410b8594` |
| 638 (0x27e) | `wizard_hat` | Wizard Hat | not established | `0x1410b8594` |
| 639 (0x27f) | `snowman_hat` | Snowman Hat | not established | `0x1410b8594` |
| 640 (0x280) | `snowman_scarf` | Snowman Scarf | not established | `0x1410b8594` |
| 641 (0x281) | `snow_head` | Snowman Head | not established | `0x1410b8594` |
| 642 (0x282) | `snow_body` | Snowman Body | not established | `0x1410b8594` |
| 643 (0x283) | `snow_boots` | Snowman Base | armor slot (feet by name) | `0x1410b8594` |
| 644 (0x284) | `christmas_bed` | Christmas Bed | not established | `0x1410b881c` |
| 645 (0x285) | `christmas_tree` | Christmas Tree | not established | `0x1410b8903` |
| 646 (0x286) | `village_chart` | Village Chart | not established | `0x1410b89e3` |
| 647 (0x287) | `soul` | Soul | not established | `0x1410b8ac3` |
| 648 (0x288) | `dark_soul` | Dark Soul | not established | `0x1410b8ba3` |
| 649 (0x289) | `eyeball` | Eyeball | not established | `0x1410b8c84` |
<!-- NUMERIC-IDS:END -->

#### 2.5.5 Material-loop and empty records

Three loops in `sub_1410ad700` iterate two equivalent 54-entry tables at
`0x1421cad28` and `0x141fa5360` (stride `0x48`; category byte `+0x40`). The
first loop selects categories 1, 2 and 4. The second and third select categories
0, 1 and 3, assigning consecutive IDs starting at `392` and `440` respectively.
The first loop starts after the 101 explicitly decoded `256..356` records;
its zero-length branch adds `0x100` to the current append index at
`0x1410b340b..0x1410b3442`. Its sole category-2 row, sulfur, computes the
same ID using a rank over categories 1/2/4 plus `0x165` at
`0x1410b3488..0x1410b350c` and copies the table's exact-length strings at
`0x1410b3530..0x1410b3658`.

In the second loop `0x1410b36d0..0x1410b371d` stores zero-length token and
display-name fields for every selected material. In the third loop, the gold
and copper branches load exact token/name literals at `0x1410b39d3` and
`0x1410b3bad`; their computed IDs and lengths are stored at
`0x1410b3869..0x1410b389a`. The iron branch stores empty fields at ID 440,
not `iron_ingot`: the separately named iron ingot is ID 275. All other third
loop records also have empty token/name fields. Altogether the three loops
produce 131 IDs: the three named entries in §2.5.4 and 128 empty-field records.

The source material token below identifies the **table iteration**, not a
token, name, appearance, category or usability for the resulting item. A dash
means the loop skips that table row. Except for sulfur 387, gold ingot 441 and
copper ingot 442, these cells have empty item-token and display-name fields.
Empty fields do **not** prove the IDs are unused or unusable; other code and the
separate lookup field may still give them meaning.

<!-- MATERIAL-IDS:BEGIN -->
| table index | source material token | first loop | second loop | third loop |
|---|---|---|---|---|
| 0 | `iron` | — | 392 | 440 |
| 1 | `gold` | — | 393 | 441 |
| 2 | `copper` | — | 394 | 442 |
| 3 | `tin` | 357 | 395 | 443 |
| 4 | `manganese` | 358 | 396 | 444 |
| 5 | `zinc` | 359 | 397 | 445 |
| 6 | `silver` | 360 | 398 | 446 |
| 7 | `platinum` | 361 | 399 | 447 |
| 8 | `ignatius` | 362 | 400 | 448 |
| 9 | `shadow_iron` | 363 | 401 | 449 |
| 10 | `lemurite` | 364 | 402 | 450 |
| 11 | `midasium` | 365 | 403 | 451 |
| 12 | `vyroxeres` | 366 | 404 | 452 |
| 13 | `ceruclase` | 367 | 405 | 453 |
| 14 | `adluorite` | 368 | 406 | 454 |
| 15 | `kalendrite` | 369 | 407 | 455 |
| 16 | `vulcanite` | 370 | 408 | 456 |
| 17 | `sanguinite` | 371 | 409 | 457 |
| 18 | `prometheum` | 372 | 410 | 458 |
| 19 | `deep_iron` | 373 | 411 | 459 |
| 20 | `infusolium` | 374 | 412 | 460 |
| 21 | `oureclase` | 375 | 413 | 461 |
| 22 | `aredrite` | 376 | 414 | 462 |
| 23 | `astral_silver` | 377 | 415 | 463 |
| 24 | `carmot` | 378 | 416 | 464 |
| 25 | `mithril` | 379 | 417 | 465 |
| 26 | `rubracium` | 380 | 418 | 466 |
| 27 | `orichalcum` | 381 | 419 | 467 |
| 28 | `adamantine` | 382 | 420 | 468 |
| 29 | `atlarus` | 383 | 421 | 469 |
| 30 | `eximite` | 384 | 422 | 470 |
| 31 | `meutoite` | 385 | 423 | 471 |
| 32 | empty | 386 | — | — |
| 33 | `sulfur` | 387 | — | — |
| 34 | empty | 388 | — | — |
| 35 | empty | 389 | — | — |
| 36 | empty | 390 | — | — |
| 37 | empty | 391 | — | — |
| 38 | `bronze` | — | 424 | 472 |
| 39 | `hepatizon` | — | 425 | 473 |
| 40 | `angmallen` | — | 426 | 474 |
| 41 | `damascus_steel` | — | 427 | 475 |
| 42 | `steel` | — | 428 | 476 |
| 43 | `brass` | — | 429 | 477 |
| 44 | `electrum` | — | 430 | 478 |
| 45 | `shadow_steel` | — | 431 | 479 |
| 46 | `inolashite` | — | 432 | 480 |
| 47 | `amordrine` | — | 433 | 481 |
| 48 | `black_steel` | — | 434 | 482 |
| 49 | `quicksilver` | — | 435 | 483 |
| 50 | `haderoth` | — | 436 | 484 |
| 51 | `celenegil` | — | 437 | 485 |
| 52 | `tartarite` | — | 438 | 486 |
| 53 | `desichalkos` | — | 439 | 487 |
<!-- MATERIAL-IDS:END -->

The following records also have pointer value `1` and length
`0` for **both** token and display name. The addresses are the packed-ID
stores. An earlier lookup using a string is not proof that the record carries
that string as its name. All are direct decodes except 637, the conditional
cosmetic-loop record described in §2.5.6.

<!-- EMPTY-IDS:BEGIN -->
| item id | record store |
|---|---|
| 299 (0x12b) | `0x1410b00d0` |
| 313 (0x139) | `0x1410b0d2e` |
| 314 (0x13a) | `0x1410b0e0f` |
| 317 (0x13d) | `0x1410b10b0` |
| 318 (0x13e) | `0x1410b1191` |
| 319 (0x13f) | `0x1410b1272` |
| 338 (0x152) | `0x1410b22e2` |
| 593 (0x251) | `0x1410b6923` |
| 637 (0x27d) | `0x1410b8594` |
<!-- EMPTY-IDS:END -->

#### 2.5.6 Late loops, blank displays and remaining unknowns [1207]

The 574–586 flower loop takes 13 pointer/length pairs from `0x142205080`
(stride `0x60`) and writes IDs at `0x1410b6387`. The 600–608 tool loop uses
nine stack descriptors set at `0x1410b6d2d..0x1410b6fce` and stores the
packed IDs at `0x1410b704c`. The 632–643 cosmetic loop uses a pointer table at
`0x142208fc0` and stores IDs at `0x1410b8594`. Its entry 5 is a NULL
descriptor, but the branch at `0x1410b8690` **still appends** ID 637 with both
record strings empty; it does not skip that ID. The `stick` lookup in that
branch is not its record token or display name. All these loops are modeled
specifically for the pinned build; the shared store addresses appear in §2.5.4.

Two more records have a decoded token but an explicitly empty display name:

<!-- BLANK-DISPLAY-IDS:BEGIN -->
| item id | record token | display name | record store |
|---|---|---|---|
| 561 (0x231) | `retired_red_shell_cart` | empty | `0x1410b5a69` |
| 562 (0x232) | `retired_green_shell_cart` | empty | `0x1410b5b41` |
<!-- BLANK-DISPLAY-IDS:END -->

These fields alone do not prove that the records are unusable or equippable.
The loop at `0x1410b4c5f..0x1410b4cda` appends 38 IDs 512–549, and three
following records have IDs 550–552; their string fields are copied from a
runtime-populated descriptor table whose contents have not yet been recovered.
They are **unknown**, not automatically absent or empty. The initializer
constructs a record for each ID 256–649: 214 have both names decoded, 137 have
both fields empty (including the 128 material-loop entries), two have a token
but an empty display, and 41 have unresolved fields. This static accounting
does not establish how any entry behaves at runtime, nor the meaning of IDs
below 256 or outside this range. The full item and block maps remain unresolved.

#### 2.5.7 Build 2026121602 (current): anchors, record table and new items [1602]

Statically verified for `2026121602` (`Pebble.exe` PE32+ x86-64, 45,645,824
bytes, SHA-256 `DDDA72D416682BEFDC914A4129C1613493B32EB7446ACD2AC88463AB206F23BD`,
image base `0x140000000`, installed at
`D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe`). The 1207
findings above are kept unchanged; the addresses below are 1602 addresses and
supersede the 1207 ones when working against the installed build.

**Moved anchors**

| what | 1602 VA | evidence |
|---|---|---|
| item name pool marker (`stickStickcoalCoalappleApple`) | `0x1425689C8` | literal occurs exactly once, file offset `0x25671C8`, `.rdata`; many xrefs from the initializer |
| item registry initializer | `0x140BDE4A0`-`0x140BEC6A6` | `.pdata` function, size `0xE206`; the `item ids out of order` assertion is at `0x14256BF9E` with its only code xref at `0x140BEC0E7` |

The 1207 initializer started at `0x1410AD700` (§2.5.2); do not reuse that
address on 1602.

**Item id space**

The 1207 documentation (above, §2.5.6) constructs records for ids 256-649. For
1602 the static record table is contiguous and ends at id 749: the next
0x60-byte record at `0x142588880` is not an item record (packed low word
27999), and the dynamic initializer's highest explicit id is 745. So the 1602
item id space is **256-749**, with **100 new ids 650-749**. This relies on the
documented 1207 bound because no 1207 binary is installed; it is not a byte
diff against 1207.

**Record table (1602)**

Item records are `0x60` bytes in `.rdata`, contiguous from `0x142585040` for
ids 600-749 (first table record, id 256, at `0x14257cf40`; id 638 at
`0x142585e80`; id 650 at `0x142586300`; id 671 at `0x142586ae0`; id 749 at
`0x142588820`). Fields:

- `+0x00` u64: stored slice length (token length + 5 for normal entries)
- `+0x08` ptr: start of the concatenated token/name pool text
- `+0x10` u64: token length
- `+0x18` ptr / `+0x20` len: equipment-slot string (e.g. `Armor(0)`), usually empty (ptr 1, len 0)
- `+0x28` ptr / `+0x30` len: auxiliary string (`None`, or a display name when the name is not adjacent)
- `+0x38` ptr / `+0x40` len: source/category string (`craft`, `legacy`, ...)
- `+0x48` u64: packed record word; the low 16 bits are the numeric item id (id 650: `0x010100000040028a` -> `0x28a`)
- `+0x58` ptr: texture/asset path string

The `0x60` record stride differs from the `0x38` runtime record stride
described in §2.5.2; whether the two are the same structure is **UNKNOWN**.

**Name change in the old id range**

| id | token | 1207 name | 1602 name | evidence |
|---|---|---|---|---|
| 625 (0x271) | `magma_dust` | Magma Dust | **Magnetic Dust** | record VA `0x1425859a0`, pool `magma_dustMagnetic Dust`, id word `0x0101000000400271` |

The numeric table above (generated from 1207) still shows `Magma Dust` for 625.
No other name change was found among ids 600-649; ids 256-599 were not
exhaustively re-decoded, so changes there are **UNKNOWN**.

**New items (ids 650-749)**

Token confidence is high (exact token pointer and length from each record). Name
confidence is high when the display name is adjacent in the pool, medium when
reconstructed from pool context, and low/UNKNOWN when no display name is
adjacent.

| id | token | display name | name confidence |
|---|---|---|---|
| 650 (0x28a) | `gold_rail` | Gold Magnetic Rail | high |
| 651 (0x28b) | `gold_cart` | Gold Minecart | high |
| 652 (0x28c) | `boost_rail` | Booster Rail | high |
| 653 (0x28d) | `gold_plate` | Gold Pressure Plate | high |
| 654 (0x28e) | `furnace` | Copper Furnace | high |
| 655 (0x28f) | `creative_battery` | Creative Steam Tank | high |
| 656 (0x290) | `steel_ingot` | Magnetic Steel Ingot | high |
| 657 (0x291) | `steel_block` | Magnetic Steel Block | high |
| 658 (0x292) | `engine` | Magnetic Engine | high |
| 659 (0x293) | `wire` | Magnetic Wiring | high |
| 660 (0x294) | `core` | Magnetic Steel Core | high |
| 661 (0x295) | `steel_magnet` | Magnetic Steel Magnet | high |
| 662 (0x296) | `steel_field` | Magnetic Steel Field Block | high |
| 663 (0x297) | `conveyor_belt` | Conveyor Belt | high |
| 664 (0x298) | `steel_machine` | Magnetic Steel Machine | high |
| 665 (0x299) | `steel_crusher` | Magnetic Steel Crusher | high |
| 666 (0x29a) | `steel_assembler` | Magnetic Steel Assembler | high |
| 667 (0x29b) | `steel_furnace` | Magnetic Steel Furnace | high |
| 668 (0x29c) | `iron_plate` | Iron Pressure Plate | high |
| 669 (0x29d) | `magnetic_generator` | Magnetic Generator | high |
| 670 (0x29e) | `magnetic_battery` | Magnetic Battery | high |
| 671 (0x29f) | `copper_wrench` | Copper Wrench | high |
| 672 (0x2a0) | `balloons` | Balloon Bundle | high |
| 673 (0x2a1) | `knight_head` | Stone Knight Head | high |
| 674 (0x2a2) | `gear_gem` | Common Gem | high |
| 675 (0x2a3) | `trap_plate` | Trap Plate | high |
| 676 (0x2a4) | `creative_magnetic_battery` | Creative Magnetic Battery | high |
| 677 (0x2a5) | `spawner` | Spawner | high |
| 678 (0x2a6) | `mage_wand` | Mage Wand | high |
| 679 (0x2a7) | `eyeball_arrow` | UNKNOWN (no adjacent display name) | low |
| 680 (0x2a8) | `silver_sardine` | Silver Sardine | high |
| 681 (0x2a9) | `blue_mackerel` | Blue Mackerel | high |
| 682 (0x2aa) | `kelp_cod` | Kelp Cod | high |
| 683 (0x2ab) | `sunfin_tuna` | Sunfin Tuna | high |
| 684 (0x2ac) | `coral_snapper` | Coral Snapper | high |
| 685 (0x2ad) | `river_perch` | River Perch | high |
| 686 (0x2ae) | `brook_trout` | Brook Trout | high |
| 687 (0x2af) | `golden_carp` | Golden Carp | high |
| 688 (0x2b0) | `whisker_catfish` | Whisker Catfish | high |
| 689 (0x2b1) | `reed_minnow` | Reed Minnow | high |
| 690 (0x2b2) | `mangrove_goby` | Mangrove Goby | high |
| 691 (0x2b3) | `moss_guppy` | Moss Guppy | high |
| 692 (0x2b4) | `lily_gourami` | Lily Gourami | high |
| 693 (0x2b5) | `frost_char` | Frost Char | high |
| 694 (0x2b6) | `snowwhite_dace` | Snowwhite Dace | high |
| 695 (0x2b7) | `oasis_pupfish` | Oasis Pupfish | high |
| 696 (0x2b8) | `sandstripe_loach` | Sandstripe Loach | high |
| 697 (0x2b9) | `redwood_salmon` | Redwood Salmon | high |
| 698 (0x2ba) | `maple_darter` | Maple Darter | high |
| 699 (0x2bb) | `ember_koi` | Ember Koi | high |
| 700 (0x2bc) | `ash_eel` | Ash Eel | high |
| 701 (0x2bd) | `obsidian_grouper` | Obsidian Grouper | high |
| 702 (0x2be) | `cinder_bonefish` | Cinder Bonefish | high |
| 703 (0x2bf) | `cloudray` | Cloudray | high |
| 704 (0x2c0) | `inkscale` | Inkscale | medium |
| 705 (0x2c1) | `fishing_crate` | Common Fishing Crate | high |
| 706 (0x2c2) | `uncommon_fishing_crate` | Uncommon Fishing Crate | high |
| 707 (0x2c3) | `rare_fishing_crate` | Rare Fishing Crate | high |
| 708 (0x2c4) | `epic_fishing_crate` | Epic Fishing Crate | high |
| 709 (0x2c5) | `legendary_fishing_crate` | Legendary Fishing Crate | high |
| 710 (0x2c6) | `green_jelly_bucket` | Bucket of Green Jelly | high |
| 711 (0x2c7) | `blue_jelly_bucket` | Bucket of Blue Jelly | high |
| 712 (0x2c8) | `fire_jelly_bucket` | Bucket of Fire Jelly | high |
| 713 (0x2c9) | `fishing_bait` | Fishing Bait | high |
| 714 (0x2ca) | `moon_jellyfish` | Moon Jellyfish | high |
| 715 (0x2cb) | `blackfin_tuna` | Blackfin Tuna | high |
| 716 (0x2cc) | `silver_anchovy` | Silver Anchovy | high |
| 717 (0x2cd) | `speckled_bream` | Speckled Bream | high |
| 718 (0x2ce) | `sunny_bluegill` | Sunny Bluegill | high |
| 719 (0x2cf) | `rootfin_mullet` | Rootfin Mullet | high |
| 720 (0x2d0) | `glass_goby` | Glass Goby | high |
| 721 (0x2d1) | `icebound_pike` | Icebound Pike | high |
| 722 (0x2d2) | `snowcap_whitefish` | Snowcap Whitefish | high |
| 723 (0x2d3) | `dune_killifish` | Dune Killifish | high |
| 724 (0x2d4) | `fern_smelt` | Fern Smelt | high |
| 725 (0x2d5) | `sulfur_skate` | Sulfur Skate | high |
| 726 (0x2d6) | `molten_bream` | Molten Bream | high |
| 727 (0x2d7) | `basalt_lamprey` | Basalt Lamprey | high |
| 728 (0x2d8) | `caldera_sturgeon` | Caldera Sturgeon | high |
| 729 (0x2d9) | `furnace_angler` | Furnace Angler | high |
| 730 (0x2da) | `sootscale_gar` | Sootscale Gar | high |
| 731 (0x2db) | `comet_dace` | Comet Dace | high |
| 732 (0x2dc) | `halo_koi` | Halo Koi | high |
| 733 (0x2dd) | `stratus_manta` | Stratus Manta | high |
| 734 (0x2de) | `starlit_eel` | Starlit Eel | high |
| 735 (0x2df) | `rift_carp` | Rift Carp | high |
| 736 (0x2e0) | `hollow_angler` | Hollow Angler | high |
| 737 (0x2e1) | `veil_puffer` | Veil Puffer | high |
| 738 (0x2e2) | `eclipse_trout` | Eclipse Trout | medium |
| 739 (0x2e3) | `uncommon_fishing_bait` | Uncommon Fishing Bait | high |
| 740 (0x2e4) | `rare_fishing_bait` | Rare Fishing Bait | high |
| 741 (0x2e5) | `epic_fishing_bait` | Epic Bait | high |
| 742 (0x2e6) | `legendary_fishing_bait` | Master Bait | medium |
| 743 (0x2e7) | `cooked_fish` | Cooked Fish | high |
| 744 (0x2e8) | `grey_oak_log` | Ash Log | medium |
| 745 (0x2e9) | `grey_oak_planks` | Ash Planks | medium |
| 746 (0x2ea) | `grey_oak_sapling` | Ash Sapling | medium |
| 747 (0x2eb) | `wayfarer_wand` | Wayfarer Wand | high |
| 748 (0x2ec) | `tool_handle` | Tool Handle | high |
| 749 (0x2ed) | `magnetic_ingot` | Magnetic Ingot | medium |

Notes:

- 656: the record token slice is `steel`; the pool text is
  `steel_ingotMagnetic Steel Ingot`, so the canonical token is `steel_ingot`.
- 679 `eyeball_arrow`: no adjacent display name; **UNKNOWN**, possibly empty.
- 704 `inkscale`: name taken from adjacent pool text `inkscaleInkscalemoon_jellyfish`.
- 738, 742, 744-746, 749: names taken from adjacent pool text rather than the
  record gap.
- 744-746 keep tokens `grey_oak_log`, `grey_oak_planks`, `grey_oak_sapling`
  but display `Ash Log`, `Ash Planks`, `Ash Sapling`.

**Assets**

Installed 1602 assets: `textures/items/balloons.png` and
`textures/items/copper_wrench.png` exist (tokens 672, 671);
`textures/items/magma_dust.png` still exists (token 625 unchanged). No shipped
PNG was found for the fishing / bait / crate / magnetic-steel tokens
(**UNKNOWN**). `models/` has 297 entries (287 in 1207); no exact file-to-item
binding was established.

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
  (`docs/protocol/PROTOCOL.md:133`; `%TEMP%\pebble_strings.txt:87146`).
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
  Protocol: `open_book`, `book_opened`, `shared_book` (`docs/protocol/PROTOCOL.md:91`, `:121`).
- Bottles: `empty_bottle` - "Empty Bottle", `message_bottle` - "Message in a Bottle",
  `fairy_bottle` - "Fairy in a Bottle", `genie_bottle` - "Genie Bottle",
  `genie_bottle_full` (`%TEMP%\pebble_strings.txt:92841`, `:92840`).
  Protocol: `send_bottle`, `find_bottle`, `receive_bottle`, `seal`,
  `bottle_sent`, `bottle_returned`, `shore_bottle` (`docs/protocol/PROTOCOL.md:91-92`, `:121`).
- Paintings/canvases: `canvas` - "Canvas", `canvas_2x1` - "Wide Canvas (2x1)",
  `canvas_1x2` - "Tall Canvas (1x2)", `canvas_2x2` - "Large Canvas (2x2)",
  `canvas_3x3` - "Grand Canvas (3x3)", `canvas_3x2` - "Long Canvas (3x2)"
  (`%TEMP%\pebble_strings.txt:92840`). `assets/paintings/` exists; protocol has
  `publish_painting`, `painting_shared`, `recent_paintings` (`docs/protocol/PROTOCOL.md:90`, `:120`).

### 3.13 `pebble` / coin currency

- Coin items: `gold_coin` - "Gold Coin", `old_coin_a`, `old_coin_b`, `old_coin_c`,
  `coin_pouch` - "Coin Pouch" (`%TEMP%\pebble_strings.txt:92840`).
- The shop sells "Pebbles" as a coin product: `"kind": "coins"` at
  `%TEMP%\pebble_strings.txt:78123`, `:78131`, `:78139`; product names
  `"2,200 Pebbles"` (`:78132`) and `"3,600 Pebbles"` (`:78140`).
- Coin models: `assets/models/pebble_2x2.bbmodel`, `pebble_2x3.bbmodel`,
  `pebble_3x3.bbmodel`, `coin_2x2.bbmodel`, `coin_2x3.bbmodel`, `coin_3x3.bbmodel`.
- Protocol: server messages `pebble_showered` (`docs/protocol/PROTOCOL.md:140`), client
  `pebble_shower` (`docs/protocol/PROTOCOL.md:114`).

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
  (`docs/protocol/PROTOCOL.md:133`; `%TEMP%\pebble_strings.txt:87146`).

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

From `docs/protocol/PROTOCOL.md` (message catalog recovered at `0x14212c098` client / following
block server, `docs/protocol/PROTOCOL.md:85-86`). Client messages are requests, server messages are
notifications/replies.

| Message | Side | Evidence | Role |
|---|---|---|---|
| `get_ground_items` | C | `docs/protocol/PROTOCOL.md:109` | ask for items on the floor |
| `drop_ground_item` | C | `docs/protocol/PROTOCOL.md:109` | drop a stack |
| `mine_ground_item` | C | `docs/protocol/PROTOCOL.md:110` | mine a ground item |
| `throw_ground_item` | C | `docs/protocol/PROTOCOL.md:111` | throw a stack |
| `settle_ground_item` | C | `docs/protocol/PROTOCOL.md:111` | let a stack settle |
| `take_ground_item` | C | `docs/protocol/PROTOCOL.md:111` | pick a stack up |
| `release_ground_items` | C | `docs/protocol/PROTOCOL.md:111` | with `ids` |
| `break_loot` | C | `docs/protocol/PROTOCOL.md:109` | break a loot cell (`cell`, `state`, `living_mobs` follow it) |
| `edit_chest` | C | `docs/protocol/PROTOCOL.md:97` | chest edit; field run `edit_chestgameeditslotitem` at `%TEMP%\pebble_strings.txt:87129` (`game`, `edit`, `slot`, `item`) |
| `shop_ask` | C | `docs/protocol/PROTOCOL.md:114` | shop interaction with `act` |
| `folk_buy` | C | `docs/protocol/PROTOCOL.md:108` | buy from a folk trader, field `buy` |
| `get_auction` / `auction_order` / `auction_claimed` | C | `docs/protocol/PROTOCOL.md:92-93` | auction house requests |
| `ground_items` | S | `docs/protocol/PROTOCOL.md:136` | full ground list |
| `ground_news` | S | `docs/protocol/PROTOCOL.md:136` | ground delta |
| `ground_dropped` | S | `docs/protocol/PROTOCOL.md:137` | a stack was dropped |
| `ground_taken` | S | `docs/protocol/PROTOCOL.md:137` | a stack was picked up |
| `chests` / `chests_changed` / `chest_opened` / `chest_refused` / `chest_prepared` / `chest_committed` / `chest_slots` / `chest_edited` | S | `docs/protocol/PROTOCOL.md:127-129` | chest container state updates |
| `shop_grants` / `shop_state` | S | `docs/protocol/PROTOCOL.md:133` | shop grants and state |
| `auction_board` / `auction_declined` | S | `docs/protocol/PROTOCOL.md:120` | auction responses |
| `dungeon_prize` | S | `docs/protocol/PROTOCOL.md:136` | dungeon reward item |
| `supporter_reward` / `tier_cape` | S | `docs/protocol/PROTOCOL.md:133` | supporter item/cape grants |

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
  would need the `src/trims.rs` pseudocode counterpart (regenerate per
  `docs/tooling/UPDATING.md`).

---

## 9. Unverified / open questions

- **Full item type ID mapping** - unknown. §2.5.4 statically decodes 214 named
  records; `0x1f4` = `magic_mirror` has independent static corroboration. The
  general name-registry index is a separate value.
- **Item-to-equipment-slot bindings and armor list order** - unverified; names
  and UI labels are not acceptance predicates or array-layout proof.
- `data` bit usage - no masks or meanings recovered from strings.
- `origin`, `surface_style`, `armor_style` value enums.
- The 3 unrecovered `AuctionItem` field names and the 2 unrecovered `BlockEdit`
  field names. (`Inventory` is now complete: 18 fields, §1.4.)
- Per-item max stack size and durability values.
- Trim enum table and material index encoding.
- The exact item-record layout built by `0x1410ad700` (fields at 56-byte stride
  include id/name `&str`, a packed `u64` and a `u16` id) - partially read, not
  fully typed.

`Inventory`'s 18 field names are verified from the field run, not from contents;
the armor slot names exist but their inventory-array order is inferred. Ghost
strings suggest UI placeholders, not item membership. The new item-record
table is still incomplete, and item-to-slot membership remains unresolved.

---

<a id="item-table"></a>
## 10. Item token catalogue (generated) [1207]

This table is derived mechanically by `_re/item_catalog.py` from the 1207
binary. For 1602 the item-name marker has moved to `0x1425689C8` (§2.5.7);
this table remains the 1207 scan. `_re/item_names.py` (used by the proxy for
`.give`/`.d`/`.s item`) has been extended with the 1602 ids 650-749 and the
625 rename from §2.5.7. The largest item-name literal starts at VA `0x1422043f8`; the registry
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
- The numeric id column shows `N (static record)` when the separate record
  extraction supports the unambiguous token (§2.5.4), `500 (reviewed)` for the
  corroborated Magic Mirror anchor (§2.5.3), `~N?` for an older heuristic
  candidate, and `?` when no ID is safely attributable. The record table is the
  better source for numeric IDs, especially for ambiguous groups here.
- A name of `-` means the token(s) had no following display name.

<!-- ITEM-CATALOG:BEGIN -->
<!-- generated by _re/item_catalog.py from Pebble.exe (40893440 bytes, sha256 8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610) -->

| # | display name | lowercase token(s) | item texture | slot | slot evidence | numeric id |
|---|---|---|---|---|---|---|
| 0 | Stick | stick | + | unassigned | no slot-specific evidence | 256 (static record) |
| 1 | Coal | coal | + | unassigned | no slot-specific evidence | 257 (static record) |
| 2 | Apple | apple | + | unassigned | no slot-specific evidence | 258 (static record) |
| 3 | Bread | bread | + | unassigned | no slot-specific evidence | 259 (static record) |
| 4 | Raw Porkchop | pork_raw porkchop | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 5 | Cooked Porkchop | pork_cooked cooked_porkchop | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 6 | Bone | bone | + | unassigned | no slot-specific evidence | 262 (static record) |
| 7 | Arrow | arrow | + | unassigned | no slot-specific evidence | 263 (static record) |
| 8 | Bow | bow | + | unassigned | hand tool/weapon by name; no slot binding recovered | 264 (static record) |
| 9 | Backpack | - | - | unassigned | name-only token; no id to bind | ? |
| 10 | Quiver | - | - | unassigned | name-only token; no id to bind | ? |
| 11 | Wooden Pickaxe | wood_pickaxe wooden_pickaxe | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 12 | Wooden Axe | wood_axe wooden_axe | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 13 | Wooden Shovel | wood_shovel wooden_shovel | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 14 | Wooden Sword | wood_sword wooden_sword | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 15 | Stone Pickaxe | stone_pickaxe | + | unassigned | hand tool/weapon by name; no slot binding recovered | 271 (static record) |
| 16 | Stone Axe | stone_axe | + | unassigned | hand tool/weapon by name; no slot binding recovered | 272 (static record) |
| 17 | Stone Shovel | stone_shovel | + | unassigned | hand tool/weapon by name; no slot binding recovered | 273 (static record) |
| 18 | Stone Sword | stone_sword | + | unassigned | hand tool/weapon by name; no slot binding recovered | 274 (static record) |
| 19 | Iron Ingot | iron_ingot | + | unassigned | no slot-specific evidence | 275 (static record) |
| 20 | Leather | leather | + | unassigned | no slot-specific evidence | 276 (static record) |
| 21 | Leather Cap | leather_helmet | + | armor slot (head by name) | name suffix only; armor index order is inferred | 277 (static record) |
| 22 | Leather Tunic | leather_chestplate | + | armor slot (chest by name) | name suffix only; armor index order is inferred | 278 (static record) |
| 23 | Leather Pants | leather_leggings | + | armor slot (legs by name) | name suffix only; armor index order is inferred | 279 (static record) |
| 24 | Leather Boots | leather_boots | + | armor slot (feet by name) | name suffix only; armor index order is inferred | 280 (static record) |
| 25 | Iron Helmet | iron_helmet | + | armor slot (head by name) | name suffix only; armor index order is inferred | 281 (static record) |
| 26 | Iron Chestplate | iron_chestplate | + | armor slot (chest by name) | name suffix only; armor index order is inferred | 282 (static record) |
| 27 | Iron Leggings | iron_leggings | + | armor slot (legs by name) | name suffix only; armor index order is inferred | 283 (static record) |
| 28 | Iron Boots | iron_boots | + | armor slot (feet by name) | name suffix only; armor index order is inferred | 284 (static record) |
| 29 | Bone Ring | bone_ring | + | ring slot family | slot exists (trim target/ghost icon); item membership inferred from name | 285 (static record) |
| 30 | Shield | - | - | unassigned | name-only token; no id to bind | ? |
| 31 | Wooden Hoe | wood_hoe wooden_hoe | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 32 | Stone Hoe | stone_hoe | + | unassigned | hand tool/weapon by name; no slot binding recovered | 294 (static record) |
| 33 | Wheat Seeds | wheat_seeds | + | unassigned | no slot-specific evidence | 295 (static record) |
| 34 | Wheat | wheat | + | unassigned | no slot-specific evidence | 296 (static record) |
| 35 | Cape | - | - | unassigned | name-only token; no id to bind | ? |
| 36 | Gold Coin | mycelium_trim gold_coin | + + | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 37 | Coin Pouch | old_coin_a old_coin_b old_coin_c coin_pouch | - - - + | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 38 | Ring of Magic | ring_of_magic | + | ring slot family | slot exists (trim target/ghost icon); item membership inferred from name | 305 (static record) |
| 39 | Ring of Healing | ring_of_healing | + | ring slot family | slot exists (trim target/ghost icon); item membership inferred from name | 306 (static record) |
| 40 | Speed Boots | speed_boots | + | armor slot (feet by name) | name suffix only; armor index order is inferred | 307 (static record) |
| 41 | Book of Healing | book_of_healing | + | unassigned | no slot-specific evidence | 308 (static record) |
| 42 | Mana Potion | potion_mana mana_potion | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 43 | Fire Wand | wand_basic wand_fire fire_wand | + + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 44 | Ice Wand | wand_ice ice_wand | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 45 | Minecart | minecart | + | cart slot family | slot exists (Inventory field/ghost icon); item membership inferred | 315 (static record) |
| 46 | Flint and Steel | flint_and_steel | + | unassigned | no slot-specific evidence | 316 (static record) |
| 47 | Magma Crystal | magma_crystal | + | unassigned | no slot-specific evidence | 320 (static record) |
| 48 | Book | book | + | unassigned | no slot-specific evidence | 321 (static record) |
| 49 | Written Book | written_book | + | unassigned | no slot-specific evidence | 322 (static record) |
| 50 | Candle | candle | + | unassigned | no slot-specific evidence | 323 (static record) |
| 51 | Tool Rack | tool_rack | + | unassigned | no slot-specific evidence | 324 (static record) |
| 52 | Armor Stand | - | - | unassigned | name-only token; no id to bind | ? |
| 53 | Stone Statue | - | - | unassigned | name-only token; no id to bind | ? |
| 54 | Cushion | cushion | + | unassigned | no slot-specific evidence | 327 (static record) |
| 55 | Blue Cushion | blue_cushion | - | unassigned | no slot-specific evidence | 328 (static record) |
| 56 | Green Cushion | green_cushion | - | unassigned | no slot-specific evidence | 329 (static record) |
| 57 | Cream Cushion | cream_cushion | - | unassigned | no slot-specific evidence | 330 (static record) |
| 58 | Planter | planter | + | unassigned | no slot-specific evidence | 331 (static record) |
| 59 | Skybell | skybell | + | unassigned | no slot-specific evidence | 332 (static record) |
| 60 | Watering Can | watering_can | + | unassigned | no slot-specific evidence | 333 (static record) |
| 61 | Furnace | furnace | + | unassigned | no slot-specific evidence | 334 (static record) |
| 62 | Fishing Rod | fishing_rod | + | unassigned | no slot-specific evidence | 335 (static record) |
| 63 | Heart Crystal | heart_crystal | + | unassigned | no slot-specific evidence | 336 (static record) |
| 64 | Soul Crystal | mana_crystal soul_crystal | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 65 | Canvas | canvas | + | unassigned | no slot-specific evidence | 339 (static record) |
| 66 | Wide Canvas (2x1) | canvas_2x1 | - | unassigned | no slot-specific evidence | 340 (static record) |
| 67 | Tall Canvas (1x2) | canvas_1x2 | - | unassigned | no slot-specific evidence | 341 (static record) |
| 68 | Large Canvas (2x2) | canvas_2x2 | - | unassigned | no slot-specific evidence | 342 (static record) |
| 69 | Grand Canvas (3x3) | canvas_3x3 | - | unassigned | no slot-specific evidence | 343 (static record) |
| 70 | Long Canvas (3x2) | canvas_3x2 | - | unassigned | no slot-specific evidence | 344 (static record) |
| 71 | Paper | paper | + | unassigned | no slot-specific evidence | 345 (static record) |
| 72 | Camera | camera | + | unassigned | no slot-specific evidence | 346 (static record) |
| 73 | Photo | photo | + | unassigned | no slot-specific evidence | 347 (static record) |
| 74 | Map | map | + | unassigned | no slot-specific evidence | 348 (static record) |
| 75 | Bucket | bucket | + | unassigned | no slot-specific evidence | 349 (static record) |
| 76 | Bucket of Water | bucket_water water_bucket | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 77 | Bucket of Lava | bucket_lava lava_bucket | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 78 | Iron Pickaxe | iron_pickaxe | + | unassigned | hand tool/weapon by name; no slot binding recovered | 352 (static record) |
| 79 | Iron Axe | iron_axe | + | unassigned | hand tool/weapon by name; no slot binding recovered | 353 (static record) |
| 80 | Iron Shovel | iron_shovel | + | unassigned | hand tool/weapon by name; no slot binding recovered | 354 (static record) |
| 81 | Iron Sword | iron_sword | + | unassigned | hand tool/weapon by name; no slot binding recovered | 355 (static record) |
| 82 | Iron Hoe | iron_hoe | + | unassigned | hand tool/weapon by name; no slot binding recovered | 356 (static record) |
| 83 | Fire Jelly | jelly fire_jelly | + + | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 84 | Magic Key | magic_key | + | unassigned | no slot-specific evidence | 490 (static record) |
| 85 | Genie Bottle | genie_bottle | + | unassigned | bottle-named; whether `bottles` holds bottle items is unverified | 491 (static record) |
| 86 | Grass Seeds | genie_bottle_full grass_seeds | + + | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 87 | Old Book | old_book | + | unassigned | no slot-specific evidence | 494 (static record) |
| 88 | Hero's Shield | hero_shield heros_shield | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 89 | Fairy in a Bottle | fairy_bottle fairy_in_a_bottle | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 90 | Magic Dye | magic_dye | - | unassigned | no slot-specific evidence | 497 (static record) |
| 91 | Sugar | sugar | + | unassigned | no slot-specific evidence | 498 (static record) |
| 92 | Wind Chime | wind_chime | + | unassigned | no slot-specific evidence | 499 (static record) |
| 93 | Magic Mirror | magic_mirror | + | unassigned | no slot-specific evidence | 500 (reviewed) |
| 94 | Sporecap | - | - | unassigned | name-only token; no id to bind | ? |
| 95 | Chocolate BarneonYellow Neon Light | chocolate_bar | + | unassigned | ambiguous group: display name runs into a following entry | ? |
| 96 | Red Neon Light | neon_red | - | unassigned | no slot-specific evidence | 503 (static record) |
| 97 | Green Neon Light | neon_green | - | unassigned | no slot-specific evidence | 504 (static record) |
| 98 | Blue Neon Light | neon_blue | - | unassigned | no slot-specific evidence | 505 (static record) |
| 99 | Purple Neon Light | neon_purple | - | unassigned | no slot-specific evidence | 506 (static record) |
| 100 | Lamp | lamp | - | unassigned | no slot-specific evidence | 507 (static record) |
| 101 | Red Lamp | lamp_red | - | unassigned | no slot-specific evidence | 508 (static record) |
| 102 | Green Lamp | lamp_green | - | unassigned | no slot-specific evidence | 509 (static record) |
| 103 | Blue Lamp | lamp_blue | - | unassigned | no slot-specific evidence | 510 (static record) |
| 104 | Purple Lamp | lamp_purple | - | unassigned | no slot-specific evidence | 511 (static record) |
| 106 | Empty Bottle | torch_pink torch_orange torch_cyan empty_jar empty_bottle | + + + + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 107 | Dungeon Map | dungeon_map | + | unassigned | no slot-specific evidence | 554 (static record) |
| 108 | Small Key | small_key | + | unassigned | no slot-specific evidence | 555 (static record) |
| 109 | Master Key | big_key | + | unassigned | no slot-specific evidence | 556 (static record) |
| 110 | Magic Dust | magic_dust | + | unassigned | no slot-specific evidence | 557 (static record) |
| 111 | Red Shell | red_shell | + | unassigned | no slot-specific evidence | 558 (static record) |
| 112 | Green Shell | green_shell | + | unassigned | no slot-specific evidence | 559 (static record) |
| 113 | Spike | spike | + | unassigned | no slot-specific evidence | 560 (static record) |
| 114 | Burnt Log | retired_red_shell_cart retired_green_shell_cart burnt_log | - - - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 115 | Ash Block | ash_block | - | unassigned | no slot-specific evidence | 564 (static record) |
| 116 | Ash Pile | ash_pile | + | unassigned | no slot-specific evidence | 565 (static record) |
| 117 | Bomb | bomb | - | unassigned | no slot-specific evidence | 566 (static record) |
| 118 | Golem Shield | golem_shield | + | shield slot family | slot exists (trim target/ghost icon); item membership inferred from name | 567 (static record) |
| 119 | Mana Crystal | - | - | unassigned | name-only token; no id to bind | ? |
| 120 | Magical Pencil | magical_pencil | + | unassigned | no slot-specific evidence | 569 (static record) |
| 121 | Gold Chest | gold_chest | - | unassigned | no slot-specific evidence | 570 (static record) |
| 122 | Gold Trophy | trophy_gold | + | unassigned | no slot-specific evidence | 571 (static record) |
| 123 | Silver Trophy | trophy_silver | + | unassigned | no slot-specific evidence | 572 (static record) |
| 124 | Copper TrophypoppyPoppyalliumemberspireEmbers... | trophy_copper | + | unassigned | ambiguous group: display name runs into a following entry | ? |
| 126 | Spikes | spikes | - | unassigned | no slot-specific evidence | 587 (static record) |
| 127 | Iron Bars | iron_bars | - | unassigned | no slot-specific evidence | 588 (static record) |
| 128 | Chain | chain | - | unassigned | no slot-specific evidence | 589 (static record) |
| 129 | Rope | rope ladder | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 130 | Skull on a Stake | skull_post | - | unassigned | no slot-specific evidence | 591 (static record) |
| 131 | Explosive Barrel | explosive_barrel | - | unassigned | no slot-specific evidence | 592 (static record) |
| 132 | Unlit Lantern | unlit_lantern | - | lantern slot family | slot exists (Inventory field/ghost icon); the fairy_bottle ghost icon is a placeholder; item membership inferred from name | 594 (static record) |
| 133 | Maple Log | purple_maple_log | - | unassigned | no slot-specific evidence | 595 (static record) |
| 134 | Moss Block | moss_block | - | unassigned | no slot-specific evidence | 596 (static record) |
| 135 | Ring | ring_band | + | ring slot family | slot exists (trim target/ghost icon); item membership inferred from name | ? |
| 136 | World Trim | world_trim | - | unassigned | no slot-specific evidence | 598 (static record) |
| 137 | Flint | flint | + | unassigned | no slot-specific evidence | 599 (static record) |
| 138 | Crude Pickaxe | crude_pickaxe | - | unassigned | hand tool/weapon by name; no slot binding recovered | 600 (static record) |
| 139 | Crude Axe | crude_axe | - | unassigned | hand tool/weapon by name; no slot binding recovered | 601 (static record) |
| 140 | Bone Pickaxe | bone_pickaxe | - | unassigned | hand tool/weapon by name; no slot binding recovered | 602 (static record) |
| 141 | Bone Axe | bone_axe | - | unassigned | hand tool/weapon by name; no slot binding recovered | 603 (static record) |
| 142 | Copper Pickaxe | copper_pickaxe | - | unassigned | hand tool/weapon by name; no slot binding recovered | 604 (static record) |
| 143 | Copper Axe | copper_axe | - | unassigned | hand tool/weapon by name; no slot binding recovered | 605 (static record) |
| 144 | Copper Shovel | copper_shovel | - | unassigned | hand tool/weapon by name; no slot binding recovered | 606 (static record) |
| 145 | Copper Sword | copper_sword | - | unassigned | hand tool/weapon by name; no slot binding recovered | 607 (static record) |
| 146 | Copper Hoe | copper_hoe | - | unassigned | hand tool/weapon by name; no slot binding recovered | 608 (static record) |
| 147 | Wooden Sign | wooden_sign | - | unassigned | no slot-specific evidence | 609 (static record) |
| 148 | Water Jelly | water_jelly | - | unassigned | no slot-specific evidence | 610 (static record) |
| 149 | Player Head | player_head | - | unassigned | no slot-specific evidence | 611 (static record) |
| 150 | Dungeon Chart | dungeon_chart | - | unassigned | no slot-specific evidence | 612 (static record) |
| 151 | String | string | + | unassigned | no slot-specific evidence | 613 (static record) |
| 152 | Reed | reed | + | unassigned | no slot-specific evidence | 614 (static record) |
| 153 | Tall Canvas (2x3) | canvas_2x3 | - | unassigned | no slot-specific evidence | 615 (static record) |
| 154 | Tall Canvas (1x3) | canvas_1x3 | - | unassigned | no slot-specific evidence | 616 (static record) |
| 155 | Cauldron | cauldron | - | unassigned | no slot-specific evidence | 617 (static record) |
| 156 | Message in a Bottle | message_bottle | + | unassigned | bottle-named; whether `bottles` holds bottle items is unverified | 623 (static record) |
| 157 | Snowball | snowball | - | unassigned | no slot-specific evidence | 624 (static record) |
| 158 | Magma Dust | magma_dust | + | unassigned | no slot-specific evidence | 625 (static record) |
| 159 | Maple Planks | maple_planks | - | unassigned | no slot-specific evidence | 626 (static record) |
| 160 | Redwood Planks | redwood_planks | - | unassigned | no slot-specific evidence | 627 (static record) |
| 161 | Mangrove Planks | mangrove_planks | - | unassigned | no slot-specific evidence | 628 (static record) |
| 162 | Pine Sapling | pine_sapling | - | unassigned | no slot-specific evidence | 629 (static record) |
| 163 | Redwood Sapling | redwood_sapling | - | unassigned | no slot-specific evidence | 630 (static record) |
| 164 | Mangrove Sapling | mangrove_sapling | - | unassigned | no slot-specific evidence | 631 (static record) |
| 167 | Christmas Bed | christmas_bed | - | unassigned | no slot-specific evidence | 644 (static record) |
| 168 | Christmas Tree | christmas_tree | + | unassigned | no slot-specific evidence | 645 (static record) |
| 169 | Village Chart | village_chart | + | unassigned | no slot-specific evidence | 646 (static record) |
| 170 | Soul | soul | + | unassigned | no slot-specific evidence | 647 (static record) |
| 171 | Dark Soul | dark_soul | + | unassigned | no slot-specific evidence | 648 (static record) |
| 172 | Eyeball | eyeball | + | unassigned | no slot-specific evidence | 649 (static record) |
| 178 | Copper Ingot | torch_red torch_green torch_blue torch_purple copper_ingot | + + + + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 179 | Gold Ingot | ingot_copper gold_ingot | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
| 180 | - | ingot_gold items/torch | + - | unassigned | ambiguous group: multiple lowercase tokens; no alias/canonical decision is made | ? |
<!-- ITEM-CATALOG:END -->

To regenerate, install the Python `capstone` package and supply the exact 1207
client binary. For the installed Windows build:

```powershell
python -m pip install capstone
python _re/item_catalog.py --exe "$env:APPDATA\Pebble\updates\2026121207\Pebble\Pebble.exe" --check
python _re/item_catalog.py --exe "$env:APPDATA\Pebble\updates\2026121207\Pebble\Pebble.exe" --update docs/src/items/ITEMS.md
```

`--check` validates generator invariants without writing, but it does **not**
independently verify every numeric pair or compare the generated tables with the
document. Run `python -m unittest _re.test_item_catalog` for focused tests. The
generator rejects other client hashes; the 1206 repository-root client is not a
valid input. If no private asset tree is present, texture results are unknown.

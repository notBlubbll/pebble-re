# Book and dimension naming

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001` keeps the title vocabulary identical: the 16 adjectives and
12 nouns (same words, same order at `0x1426CF020` / `0x1426CF168`) and the 16
built-in world names (`Golden Meadow` ... `Pale Harbour`). `BOOK_TITLES.json`
**cannot be regenerated from a binary**; since no build-2001 captures exist,
its 3712-title inventory is unchanged. The 2001 binary's Book record has 21
elements (20 in 1602). Full evidence:
[`docs/builds/2001/world-dimensions.md`](../../builds/2001/world-dimensions.md).

## Build 2103

> Derived from the 2103 exe `3781888a...`, 2026-12-23.

The book key is the seed: `book-<16 hex>` on the wire, `r-<16 hex>` in the
client save, and `DimensionInfo.seed` equals the hex digits (no separate id).
The top 24 bits keep the constant tag `0xb3e62f` (four client checks
`(id >> 40) == 0xb3e62f`, `0x14074e52b`, `0x14074fdeb`, `0x140f34f00`,
`0x141ac707c`); the low 40 bits vary. The client mints seeds with the tag
itself (`0x14116d7f0`: `ProcessPrng` then
`(r & 0xffffffffff) | 0xb3e62f0000000000`, inlined at `0x1402f6a4f`), so the
seed and key are created by the client when a dimension is made, not assigned
by the server. Titles are server data, not a function of the seed: one
title was seen under several keys and one key under two spellings. A written
book (item 322) carries the destination; signing is the in-game "Sign book"
action (`Signing locks this book`), and the Dimensions tab says
`Throw a signed book into a portal`. A signed book's save record
(`book.lost.list[]`, 12 fields on the wire: `id,title,author,pages,seal,dim,
dim_name,ink,from,day,art,out`) always names a dimension that is already in
`book.list[]`, and `book.book_destinations[book.id]` repeats the same `r-` key,
so signing binds a book to an existing dimension.

## Book titles are free text

The user-provided example `gjkljlvndfbjklbnsfs` occurs in captured
`DimensionInfo.title` fields. In those records the dimension key and numeric
seed are separate fields. It is therefore a title, not a terrain preset or the
dimension key. Captures do not establish who chose the text or the exact rule
for deriving a title from a book.

The client supports player-supplied book titles, rather than a fixed built-in
vocabulary. There is no finite list of every possible title. The actual limit,
the origin of any particular dimension title, and any server-side normalization
are not yet established.

[`BOOK_TITLES.json`](BOOK_TITLES.json) is the title-only inventory from 87
captured proxy text logs, published with the owner's approval. It contains
observed titles, including player-created names; it is not a built-in list or a
complete list of all possible titles. It includes no keys, seeds, player IDs,
capture records, or source-log metadata. Titles retain their original spelling
and capitalization.

For a **private inventory of titles observed in local proxy logs**, run:

```powershell
python _re/book_title_inventory.py
```

The script reads fixed-size snapshots of `_re/captures/session-*.log` and
`handshake.log`, extracts titles only from objects with an observed
`book-<16 lowercase hex digits>` key, and writes a new timestamped JSON file
under the gitignored `_re/captures/` directory. It does not include keys,
seeds, account details or chat text. Titles themselves may be private: keep
the inventory and captures private. The report covers only matching records
in the local text logs; it is not a complete list of official worlds, and
captures may include modified as well as transparent sessions.

## Related built-in names

Current target: the installed `Pebble.exe` build `2026121602`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`
(45,645,824 bytes, image base `0x140000000`). The earlier 1207 analysis is
kept below as historical where noted.

The 2026121207 client and the older root executable documented earlier both
contained the following eight built-in dimension-pack IDs. The installed
2026121602 client still contains each of them exactly once, inside the same
embedded pack shape `{ "version": 1, "chance": 0.25, "dimensions": [ … ] }`:

`statue-garden`, `liminal-statues`, `tiny-islands`, `floating-tree-grid`,
`bare-woods`, `grey-city`, `sky-stilts`, `violet-isles`.

Custom packs can contain other IDs. The 1602 binary also contains these 16
world-name strings (`Rosewater` and `Starfall` occur twice); their precise
relationship to book titles is unverified:

`Golden Meadow`, `The Quiet Deep`, `Ember Hollow`, `Mosslight`, `Rosewater`,
`Glass Tundra`, `Violet Hour`, `Saltwind`, `Old Orchard`, `Lantern Marsh`,
`Starfall`, `Coral Shelf`, `Thistledown`, `Copper Dunes`, `Frogsong`,
`Pale Harbour`.

The extracted `_re/extracted/embedded_tables.jsonl` lists 300 recovered
terrain preset rows (30 groups × 10), including each `id`, `name` and
`group`. In 1207 all 300 IDs and names were also found as strings in the
installed binary. That was re-checked for 1602: only three preset names
(`Cubes`, `Spheres`, `Skyblock`) and none of the `world-…` IDs or group names
occur as plain strings in the 1602 binary or the installed assets. Where the
1602 preset table is stored, and whether the preset set changed, is therefore
**UNKNOWN**. Whether every preset is reachable in book generation, and how
the wire `terrain` integer maps to them, also remain unverified. See
[`WORLD.md`](../world/WORLD.md#3-terrain-presets) for the groups and examples. These
preset names are not the same thing as a free-text book title.

Book-related registry entries: the 1602 model-key table (159 entries) still
contains `book_brown` and `book_blue`, and no book item appears among the 100
new 1602 item ids (650–749). The 1602 item rename at id 625
(`magma_dust` → display name Magnetic Dust) is not book-related.

Observed dimension keys use `book-` plus 16 hexadecimal digits; they are
separate from titles. Who assigns keys and how legacy words map to numeric
seeds are not yet established.

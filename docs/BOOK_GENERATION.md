# Book and dimension naming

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

[`BOOK_TITLES.json`](BOOK_TITLES.json) is the title-only inventory from 61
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

The installed 2026121207 client and the older root executable both contain
the following eight built-in dimension-pack IDs:

`statue-garden`, `liminal-statues`, `tiny-islands`, `floating-tree-grid`,
`bare-woods`, `grey-city`, `sky-stilts`, `violet-isles`.

Custom packs can contain other IDs. The binaries also contain these 16
world-name strings; their precise relationship to book titles is unverified:

`Golden Meadow`, `The Quiet Deep`, `Ember Hollow`, `Mosslight`, `Rosewater`,
`Glass Tundra`, `Violet Hour`, `Saltwind`, `Old Orchard`, `Lantern Marsh`,
`Starfall`, `Coral Shelf`, `Thistledown`, `Copper Dunes`, `Frogsong`,
`Pale Harbour`.

The extracted `_re/extracted/embedded_tables.jsonl` lists all 300 recovered
terrain preset rows, including each `id`, `name` and `group`; all 300 IDs and
names were also found as strings in the installed 1207 binary. Whether every
preset is reachable in book generation, and how the wire `terrain` integer
maps to them, remain unverified. See [`WORLD.md`](WORLD.md#3-terrain-presets)
for the groups and examples. These preset names are not the same thing as a
free-text book title.

Observed dimension keys use `book-` plus 16 hexadecimal digits; they are
separate from titles. Who assigns keys and how legacy words map to numeric
seeds are not yet established.

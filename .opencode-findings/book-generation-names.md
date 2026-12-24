# Book generation name values — what they are and which are finite

Target: current `Pebble.exe` in the repo root (PE32+ x86-64, stripped Rust). Offsets below
are **file offsets into `Pebble.exe`** unless written as an address (`0x14...` = VA with
image base `0x140000000`). Capture-derived facts are sanitized: no dimension keys, seeds,
player IDs, account data or world values are reproduced.

## Executive summary

The sample `gjkljlvndfbjklbnsfs` is **not** a seed, hash, dimension key, terrain config or
generated name from a finite list. It is a **book / dimension title**: free-text input
stored in `DimensionInfo.title`. Every occurrence in the private captures sits in the
`title` field of a dimension entry whose other fields are `key`, `seed` and `terrain`:

- sanitized record shape (8 session captures, 42 occurrences total): `{ "key": <book-…>, "title": "gjkljlvndfbjklbnsfs", "seed": <u64>, "terrain": <int> }`
- verbatim matched fragment: `"title":"gjkljlvndfbjklbnsfs","seed"`
- the sibling `key` is a separate `book-<16 hex>` string and the sibling `seed` is a separate
  integer, so the sample is neither of those.
- All 42 matches have the same signature: previous field is a title value and the next field
  is `seed`; none occur inside a `book` item, `pages`, `author` or a terrain field.

So the value class is **input text (book title) surfaced as a dimension display title**.
It is unbounded user text, not enumerable from the binary.

## Book-related name domains (inventory)

### 1. Book dimension key — `book-` + 64-bit value (not enumerable)
- Prefix literal `book-` at file offset `0x1f8c7d8` (also `0x1f38262`); observed keys are
  `book-` followed by 16 lowercase hex digits, i.e. a `u64` rendered in hex
  (`docs/WORLD.md:185-187`).
- The client does not mint the key in the spot BN found; it **recognises** the prefix. At
  `0x14039d028` a 0x60-byte entry loop compares the first five bytes of an entry string to
  the literal:
  `mov 0x1bf0fa9(%rip),%r12d   # 0x141f8dfd8` (bytes `book`) and
  `movzbl 0x1bf0fa1(%rip),%ebp  # 0x141f8dfdc` (byte `-`), then XOR-compares.
- Domain size 2^64; not enumerable. Who assigns it: server-owned dimension directory
  (`dims.json`, `docs/WORLD.md:349`), client only parses/looks up (`lookup_dimensions names`).

### 2. Book / dimension title and author — arbitrary text (not enumerable)
- Commands: `/book [title | text]` ("give yourself a signed book") and
  `/tossbook [title | text]` ("throw a signed book where you are facing") in the embedded
  help run.
- The book item struct (`Art`, 13 elements) field run at `0x1f3d0ab`:
  `what wh px pages signed player_signed title author online_book bottle_mail region res`.
- Defaults: `Untitled Book` at `0x200880a`, author fallback `Unknown` (same region:
  `xUnknown | by `), and `Untitled` in the book UI.
- Domain: any UTF-8 string the player types; default is the only finite value.

### 3. Built-in dimension-pack ids — 8 (finite)
Embedded JSON pack at `0x21c7461` (`"version": 1`, `"chance": 0.25`):
`statue-garden, liminal-statues, tiny-islands, floating-tree-grid, bare-woods, grey-city,
sky-stilts, violet-isles`.
These are the only finite "dimension name" ids in the client.

### 4. Terrain preset names — 300 (finite)
300 rows, all `"category":"terrain"`, in 30 groups of 10, at `0x20cb008`–`0x20d860a`
(`docs/WORLD.md:107-151`; rows mirrored in `_re/extracted/embedded_tables.jsonl`). Example
row: `{"id":"world-pillar-forest","name":"Pillar Forest",...}`. The wire `terrain` is an
integer (all captures show `8`); the index→preset mapping is **unverified**.

### 5. Offline world display names — 16 (finite)
`0x1f7ec53`: `Golden Meadow, The Quiet Deep, Ember Hollow, Mosslight, Rosewater,
Glass Tundra, Violet Hour, Saltwind, Old Orchard, Lantern Marsh, Starfall, Coral Shelf,
Thistledown, Copper Dunes, Frogsong, Pale Harbour`
(also `New World`, `dims.json`, and the create-world UI `Name` / `Seed (blank for random)`
at `0x1f2d41e`). These are default names for offline worlds, not book titles.

### 6. World-code alphabet (not a book domain)
32 symbols at `0x1f8c7ef`: `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` (Crockford-style base32, no
I/O/0/1). Used for save/world codes (`New World {n} ({code})`), adjacent to `PEBBLE_SAVES`
and `src/main.rs`. Do **not** confuse it with book keys, which are hex.

### 7. "Legacy words" seed mode (text → seed, mapping unverified)
`/dim <random | seed number | legacy words | hub | hall | home>` (usage literal at
`0x1f21ff4`) and `Use /dim random or /dim seed <number>.` So a word string can be used as a
seed source. The exact string→`u64` hash is **unverified** (no decompiled evidence yet); a
sample like the one given would be hashed, not stored verbatim, if it were used this way.
The capture evidence above shows the sample was stored verbatim as a title, so this mode is
not what produced it.

### 8. Terrain custom config
`DimensionInfo.custom` echoes a pack entry (`weight`, `kind`, sky/fog/time, `place` rules)
(`docs/WORLD.md:217-225`). This is structured config, not a name; the pack schema is the
finite domain in item 3.

## Classification of `gjkljlvndfbjklbnsfs`

| candidate | verdict | evidence |
|---|---|---|
| book title | **yes** | stored in `DimensionInfo.title`; book `title` field; `/book`/`/tossbook` take free text |
| generated world name | no | not among the 16 default world names, not a pack id, not a terrain preset |
| seed | no | sibling `seed` is a separate numeric field; `legacy words` would hash, not store verbatim |
| hash | no | 19 lowercase letters, stored verbatim as a title; not a hex digest |
| client-generated dimension key | no | keys are `book-<16 hex>`; this has no prefix and is not hex |
| terrain custom config | no | it is a plain string in `title`, not in `custom` |
| input text | **yes (the general class)** | arbitrary player-typed title |

## Limitations
- The book title is free text, so "all values" cannot be enumerated; only the defaults and
  the finite id tables above are recoverable.
- The `terrain` integer → preset row mapping and the `legacy words` → seed hash are
  unverified without decompiled code.
- The capture inspection was counts/shape only; whether the same title was typed by one
  player or is a server echo across sessions was not determined (and would need private
  identity data, which is out of scope).

## Action items
1. Decompile the `legacy words` seed path (xref to the usage literal VA `0x141f237f4`) when
   the machine is idle or a `.bndb` is persisted, to recover the string→`u64` hash. The
   one-shot BN analysis is slow under full CPU load (took >10 min), so do not block on it.
2. Treat book titles as unbounded user text in any tooling; validate/limit length instead
   of enumerating.
3. Keep book keys (`book-<16 hex>`) distinct from world codes (32-char base32 alphabet) and
   from dimension-pack ids.
4. If a finite list of dimension names is needed, use the 8 pack ids; if a finite list of
   world names is needed, use the 16 defaults at `0x1f7ec53`.

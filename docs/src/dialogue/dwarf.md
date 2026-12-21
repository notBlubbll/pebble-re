# Dwarf / forge dialogue - build 2026121602

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

The forge-master 15-line blob is **unchanged and still byte-exact** (2001 file
`0x2705A38`-`0x2705C5F`); smith-shopkeeper greetings are unchanged but their
attribution remains unverified. The 1602 code address was **not re-located**.
`src/models/dwarf.rs` is still in the source map. Details:
[`docs/builds/2001/dialogue-character.md`](../../builds/2001/dialogue-character.md).

Exact dialogue strings recovered from `Pebble.exe`
(SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`).
The dwarf/forge lines are **not** stored in a `(ptr, len)` table: one function builds a
15-element `&'static str` array on the stack, so each line's start and length come from the
`lea` / `mov` immediates in that code. The 15 lines tile the whole blob
`0x2562250`–`0x2562476` with no gaps and end exactly where the snowman flirt strings begin
(`0x2562477`), so the boundaries are byte-exact.

## Forge-master idle lines

- Strings: file `0x2562250`–`0x2562476` (VA `0x142563a50`–`0x142563c76`).
- Code: array built at VA `0x140b83f0b`–`0x140b84085` (`.text`); each entry is stored as
  `(ptr, len)` at `[rsp+0x58]` … `[rsp+0x140]`.
- Nearest source `Location` record: `src/snowfolk.rs` line 778, col 30
  (record at file `0x2562238`, file pointer `0x142560623`).

```text
Bet you dent every lintel in town.
Duck. I just fixed that beam.
All that height and you still missed the iron.
The maps are upstairs. Should be one step for you.
Quit reading over my head.
We keep the tall tales on your shelf.
Mind the bell, you walking ladder.
Stand back. You're blocking the whole forge.
Did the ceiling hit you first?
Through the gate. Watch your stupidly tall head.
Try a world with higher ceilings.
Go on, stretch. Hit another beam.
Two stools for those knees?
I charge tall folk double for stew.
You're letting all the warm air out up there.
```

| # | File offset | Length |
|---|-------------|--------|
| 1 | `0x2562250` | 34 |
| 2 | `0x2562272` | 29 |
| 3 | `0x256228f` | 46 |
| 4 | `0x25622bd` | 50 |
| 5 | `0x25622ef` | 26 |
| 6 | `0x2562309` | 37 |
| 7 | `0x256232e` | 34 |
| 8 | `0x2562350` | 44 |
| 9 | `0x256237c` | 30 |
| 10 | `0x256239a` | 48 |
| 11 | `0x25623ca` | 33 |
| 12 | `0x25623eb` | 33 |
| 13 | `0x256240c` | 27 |
| 14 | `0x2562427` | 35 |
| 15 | `0x256244a` | 45 |

## Likely forge/smith shopkeeper lines (attribution unverified)

Table at file `0x2368aa0` (VA `0x14236a2a0`), 2 entries. They sit in the shared
shopkeeper greeting pool next to the snowman, frog, goblin and general-store greetings and
sound smith-themed, but no `Location` record or NPC id ties them to the dwarf.

```text
Good steel, honest prices. Well, honest-ish.
Mind the edges, they're sharp. That's the point.
```

## Related strings that are NOT dialogue

- `dwarf_talk` — animation/vocalisation id, in the id pools at file `0x235e2a1`
  (`snow_talk dwarf_talk frog_talk gob_talk …`) and `0x25620b3`
  (`snow_hello snow_talk dwarf_talk cat_meow cat_chirp`).
- `src/models/dwarf.rs` at file `0x25aa8d7` — model source path inside a list of dwarf
  body-part names (`forge`, `cuirass`, `belt`, `buckle`, `crest`, `locks`, `braid`,
  `clasp`, `tuft`, `greave`, `glove`, `cuff`, `pauldron`, `guard`, `sideburn`,
  `moustache`, `cheek`, `stud`, `rivet`, `lock`). Not text.
- `Dwarven Forge` at file `0x235ce80` — stall/shop label in the shop-name list
  (`Food Stall`, `Smith's Stall`, … `Dwarven Forge`).
- `Dwarf` at file `0x2561260` — mob/NPC name in the mob list
  (`Pig Skeleton Red Skeleton Dwarf Goblin …`).
- `Dwarf` at file `0x2364ff8` — beard-style option in the character creator.

## Completeness / confidence

- **Exact and complete for the 15-line blob.** Every line boundary is a `(ptr, len)`
  immediate in code, and the entries tile `0x2562250`–`0x2562476` exactly.
- Whole-binary searches found no other dwarf/forge dialogue: all 8-byte-aligned
  `(ptr, len)` tables in the PE were enumerated (none point into the blob), every
  RIP-relative `lea` into the surrounding string pool was decoded (only these 15 target
  the blob), and a forge/smith/anvil/hammer vocabulary scan found no other natural-language
  pool.
- **Limit:** inline literals are only caught through `lea` + immediate-length references;
  a dwarf line referenced in a more exotic way cannot be ruled out 100%, but nothing in
  the binary suggests one.

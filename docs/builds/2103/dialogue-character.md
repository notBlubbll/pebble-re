# Dialogue & character models - build 2103 documentation pass

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-21.

Re-derivation of the 2001 dialogue docs (`docs/builds/2001/dialogue-character.md`)
and `docs/src/models/CHARACTER.md` against build **2026122103**.

## 0. Inputs, method, address convention

| build | exe | size | SHA-256 |
|---|---|---|---|
| 2001 (baseline) | `Pebble.exe (build 2001 install)` | 54,460,928 B | `25bc1854…1816` |
| 2103 (new) | `Pebble.exe (build 2103 install)` | 54,910,976 B | `3781888a…dada` |

Both are PE32+ x86-64 with preferred image base `0x140000000`. The 2103
`.rdata` is `VA 0x1426df000 / file 0x26dd800`, so
**`VA = file_offset + 0x140001800`** (`RVA = file + 0x1800`) - the same
convention as 1602; 2001 used `+0x140002000`.

Method (read-only; no game, save or process touched):

- Enumerated every 8-byte-aligned 16-byte `(ptr, len)` record in
  `.rdata`/`.data`/`.text` of both PEs, validated `ptr` as an in-image address
  and the `len` bytes as UTF-8 without NUL.
- For each 2001 table, decoded its `(ptr, len)` records, then searched for that
  exact string sequence as a consecutive record run in 2103. A match proves
  every entry unchanged and gives the new table VA.
- Diffed the **whole record run** around each relocated table (not only the
  documented entries), so added or removed lines next to a pool would show up.

## 1. Headline: every relocated dialogue table is unchanged

All twelve table-owned pools and the frog-haiku re-reference table are
byte-identical between 2001 and 2103 (`difflib` ratio `1.0000`, identical
record counts). No documented English line was deleted and no line was added
next to a pool. Only the addresses moved.

The localization layer described for 2001 (`src/language.rs`, five 7,406-key
language packs) is still present in 2103 by count: every dialogue line I
checked occurs **7 times** in the image (one live pool + the English key + five
translated packs), the wizard-cat guide blob 1 time - the same multiplicity as
2001. The packs themselves were not re-parsed in this pass.

## 2. 2001 -> 2103 pool relocation

| pool (from the 2001 doc) | 2001 table | 2103 table | 2103 strings |
|---|---:|---:|---|
| Wizard idle A (12) | `0x1427085D8` | `0x142730488` | `0x1427301F8…` |
| Wizard idle B (12) | `0x1427089E0` | `0x142730890` | `0x142730560…` |
| Wizard's tower, Pencil quest (3) | `0x1426A43A8` | `0x1427070F0` | `0x142706F83…` |
| Villager idle (14) | `0x142708250` | `0x142730100` | `0x14272FEA8…` |
| Villager exchange (14) | `0x142708EC0` | `0x142730D70` | `0x142730C58…` |
| Frog haiku A (10) | `0x142706CA8` | `0x14272F0E0` | `0x14272EE20…` |
| Frog haiku B (6 re-refs) | `0x142706D58` | `0x14272F190` | `0x14272EE61…` |
| Snowman flirt (16) | `0x142707EF8` | `0x14272FDA8` | `0x14272FB0F…` |
| Snowman exchange (16) | `0x142708CA8` | `0x142730B58` | `0x1427309C8…` |
| Goblin Trader chat (14) | `0x142703B30` | `0x14272D2F8` | `0x14272D06A…` |
| Generic Shopkeeper farewells (3) | `0x1426B36A0` | `0x142716710` | `0x1427166C1…` |
| Snowman Shopkeeper farewells (2) | `0x1426B3720` | `0x142716790` | `0x142716740…` |
| Goblin Shopkeeper farewells (2) | `0x1426B37D0` | `0x142716840` | `0x142716800…` |
| Smith Shopkeeper greetings (2) | `0x1426B39B0` | `0x142716A20` | `0x1427169C0…` |
| Generic Shopkeeper greetings (3) | `0x1426B3AC8` | `0x142716B38` | `0x142716AB0…` |
| Snowman Shopkeeper greetings (3) | `0x1426B3CA8` | `0x142716D18` | `0x142716C88…` |
| Frog Shopkeeper greetings (3) | `0x1426B3DC8` | `0x142716E38` | `0x142716DC0…` |
| Goblin Shopkeeper greetings (3) | `0x1426B3E78` | `0x142716EE8` | `0x142716E68…` |
| Greeter-cat waiting (2) | `0x1426B4478` | `0x1427174E8` | `0x142717450…` |

Example run diff (snowman flirt, the "snowman speech" pool):

```text
== 2001 table 0x142707EF8 run 0x142707EF8-0x142707FE8 (16 recs)
   2103 table 0x14272FDA8 run 0x14272FDA8-0x14272FE98 (16 recs) ratio 1.0000
      (no removed or added records)
```

Wizard idle A has 13 records for 12 lines in both builds (the 13th is the
`src/snowfolk.rs` literal), villager idle 15 records (14 lines + `src/snowfolk.rs`),
goblin greetings 4 records (3 lines + `src/steel.rs`) - the same trailing
source-location records as in 2001.

## 3. Inline dialogue literals

These are not table records; each was checked by exact byte search in the 2103
image. All are present, with the same multiplicity as in 2001 (7 copies for a
localized line):

| line (2001 doc) | 2103 first VA | copies |
|---|---:|---:|
| `Meow! The wizard has a Magical Pencil for you.` | `0x142706E50` | 7 |
| `See the orange copper? Smelt one piece.` | `0x142717338` | 7 |
| `Those orange flecks are copper.` | `0x1427173C2` | 7 |
| `Keeps for ages in the cold. Like me.` | `0x142716C18` | 7 |
| `That's {} coins, love, and you've only {}.` | `0x142716860` | 7 |
| `Follow me.directionfollowHey, nice tools!` (wizard-cat guide blob) | `0x142706DA1` | 1 |
| `Ooooo, that just makes me MELLLLT.` | `0x14272FB0F` | 7 |
| `Morning! Still in one piece?` | `0x1427309C8` | 7 |
| `Psst. You buying? No? Good, I've nothing unpacked.` | `0x14272D06A` | 7 |
| `A fly on my nose` (haiku) | `0x14272EE61` | 7 |

## 4. `docs/src/models/CHARACTER.md` for 2103

The model-key table is **159 entries, unchanged**, now at
`0x142777810` (2001 `0x14273AD60`) - `stone_knight` is still index 89 and
`golem_boss_awake` is still absent (`docs/builds/2103/entities.md` section 2).

Not re-located in this pass (would need the 2103 Binary Ninja database): the
appearance field-name blob, `settings.json` / settings-key pool, the character
creator label pool, the look decoder/encoder, the head-mesh builder and the
settings loader/serializer. They are **UNKNOWN** for 2103.

## 5. Confidence and gaps

**High confidence**: every table-owned dialogue pool is unchanged and its 2103
VA is exact (whole-run diff, ratio 1.0000); the inline literals listed above are
present at the quoted VAs.

**Limits / gaps**:

- Inline literals referenced only from code can never be ruled out 100%; a very
  short new bark is not excluded.
- Speaker routing and when each pool is shown were not verified (static
  analysis only).
- The language packs were not re-parsed; "7 copies" is a count, not a parse.
- The CHARACTER anchors, look decoder/encoder and character-creator lists are
  unknown for 2103.
- The frog haiku B table's 6 re-references were matched as a sequence, but the
  individual re-reference targets were not re-decoded.

# Villager dialogue - Pebble 2026121602

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe`
Build 2026121602, SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`.
Deliverable: `docs/dialogue/villager.md` (same content, written to the repo).

Method: read-only PE scan. String pools are contiguous blobs, so exact line
boundaries were recovered from the `(ptr, len)` `&'static str` tables that
reference them (each table entry is 16 bytes: 8-byte VA + 8-byte length).
File-offset -> VA mapping for `.rdata`: `VA = 0x140000000 + RVA`, file offset +
`0x1800` = RVA. No game files or processes were modified.

All 28 villager-specific lines are grouped below by the table that owns them.

---

## 1. Villager idle / "hello" lines

Table: file `0x2562a68` (VA `0x142564268`), 14 entries, ending at `0x2562b48`.
Strings: file `0x2562810`-`0x2562a62` (VA `0x142564010`-`0x142564262`).
The 14 entries tile the blob exactly (595 bytes).

1. Morning! Or is it afternoon?
2. Mind the gravel, it's fresh laid.
3. The wheat's coming on well this year.
4. You're not from round here, are you?
5. The smith's been at it since dawn.
6. Try the tavern. Tell them I sent you.
7. We keep the lanterns lit. Nothing comes near.
8. My grandmother's out in the churchyard. She liked the quiet.
9. They say there's an empty village past the hills. Nobody goes.
10. Lovely day for it. Whatever it is you're doing.
11. If you see a pig, it's probably mine.
12. The well's good water. Cold, mind.
13. I'd not go down under the church if I were you.
14. Stay as long as you like. There's always a bed at the inn.

## 2. Villager conversation exchange lines

Table: file `0x25636d8` (VA `0x142564ed8`), 14 entries, ending at `0x25637b8`.
Strings: file `0x25635c0`-`0x25636d4` (VA `0x142564dc0`-`0x142564ed4`).
The 14 entries tile the blob exactly (277 bytes).
The lines alternate speaker (player / villager) as seven question-and-answer
pairs; the binary stores them as one flat `&str` array, so which index is the
villager's voice is not encoded in the table.

1. Morning!
2. Morning. Sleep well?
3. How's the wheat?
4. Taller than yesterday.
5. Heard the bell last night?
6. It was the wind. Probably.
7. Coming to the tavern later?
8. Am I ever not?
9. That roof of yours still leaking?
10. Only when it rains.
11. Hello, neighbour!
12. Hello, hello!
13. Seen the smith?
14. Follow the hammering.

## 3. Frog villager haiku (related pool, `src/folk.rs`)

The frog villager (`/summon frog`, "a frog villager (right-click to talk)",
`docs/COMMANDS.md:216`) has its own haiku pools.

Pool A: table file `0x25c6350` (VA `0x1425c7b50`), 10 entries. Strings:
file `0x25c6090`-`0x25c634d` (VA `0x1425c7890`-`0x1425c7b4d`), exact tiling
(702 bytes).

1. Rain taps on my roof / I count every silver drop / Then I fall asleep
2. A fly on my nose / I was saving it for lunch / Now it is your turn
3. Still pond in moonlight / One small frog forgets to swim / The stars shake with him
4. Deep beneath the reeds / A fat snail is going home / I will race him there
5. Soft mud on my feet / The whole pond knows where I went / So much for my plan
6. You have such long legs / Yet you walk from place to place / Have you tried a hop?
7. One leaf on the pond / Big enough for both of us / Leave your boots on shore
8. Cold mist on the hill / I sing to the empty sky / Rain sings back to me
9. My lunch flew away / I shall sit here very still / Lunch may change its mind
10. Green upon the green / I was hiding very well / Then I had to sneeze

Pool B: table file `0x25c6400` (VA `0x1425c7c00`), 6 entries. No new text: it
re-references pool A entries in this order (1-based): 2, 9, 6, 4, 7, 1.

## 4. What the tables are attached to

- Villager model variants are `villager_1`-`villager_5` (model-key blob at
  file `0x25a52b8`). No per-variant dialogue table exists.
- `src/snowfolk.rs` is the source-path literal adjacent to both villager tables
  (idle table: entry at file `0x2562b48`, VA `0x142564348`); the modules are
  `src/snowfolk.rs` for the villager NPC and `src/folk.rs` for the frog.
- Code references to the tables (RIP-relative `lea` scan): villager idle table
  at code file `0xb83681` (VA `0x140b84281`), villager exchange table at code
  file `0xb83ae8` (VA `0x140b846e8`), snowman idle table at code file `0xb836a3`
  (VA `0x140b842a3`) - one shared dialogue dispatcher region.
- Frog haiku pools have no direct RIP-relative reference (likely reached via a
  descriptor/base-offset); their existence as `(ptr, len)` tables is verified.

---

## 5. Related pools that are NOT villager dialogue

| Pool | Table | Note |
|---|---|---|
| Goblin trader lines (15 entries, e.g. `Not all goblins nip, you know. Only most.`) | file `0x25c3478` (VA `0x1425c4c78`), `src/villages.rs` | goblin trader NPC |
| 6 visitor lines with `{}` placeholders (e.g. `They've {} here! Back home that's worth a hat.`) | file `0x25c3188` (VA `0x1425c3d88`) | sits beside `src/goblins.rs`; ownership unverified, no code xref found |
| Snowman flirt / exchange / shopkeeper lines | file `0x2562710`, `0x25634c0`, `0x2368d98`, `0x2368810` | see `docs/dialogue/snowman.md` |
| Wizard lines | file `0x2562df0`, `0x25631f8` | `src/snowfolk.rs` pool |
| Dwarf / forge lines | blob `0x2562250`-`0x2562476` | no `(ptr,len)` entries, heuristic split |
| Shopkeeper / greeter-cat lines | file `0x2368790`+, `0x2369508` | not villagers |

## 6. Non-dialogue villager/frog strings

- Frog villager names: `Mr. Croaks`, `Ribbert`, `Lily`, `Hopscotch`, `Pippin`,
  `Bogart`, `Fern` at file `0x2672fc0`.
- Frog vocalisation ids: `frog_croak` (file `0x25c63f0`), `frog_gulp`,
  `frog_talk` (file `0x25c6588`).
- Model keys: `frog`, `frog_moss`, `frog_pond` (file `0x25c6018` table;
  `frog_tongue` at `0x25c6060`), `villager_1`-`villager_5` (file `0x25a52b8`).
- A name pool `Pip PuddlefootTansyBramble CappWickHalla FrostwickBjarnOld
  SigrunUlla PinecoatTove` at file `0x25cb498` (villager-name candidates; not
  proven).
- `villager ` UI/debug label at file `0x2367511` (`...villager  at ...`).

## 7. Completeness / confidence

- Exact for the four `(ptr, len)` tables above (villager idle, villager
  exchange, frog haiku A/B reference array).
- Full `.rdata` scan for `(ptr, len)` tables: no other table references either
  villager string pool, and no per-village-type (`plain|frog|snow|ruin`)
  villager pool exists.
- Inline string literals referenced from code (not stored in a `(ptr, len)`
  table) cannot be ruled out 100%, but a full-text scan for `villager`,
  `village`, `frog`, `pond`, `moss`, `croak` and `hop` found no additional
  villager dialogue.

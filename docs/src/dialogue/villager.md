# Villager dialogue - build 2026121602

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

All villager pools are **unchanged**: idle 14 lines, conversation exchange 14
lines, frog haiku A (10) and pool B (6 re-references in the order 2, 9, 6, 4,
7, 1). Only the addresses moved. 2001 adds five 7,406-key language packs, so
every English line is now also a localization key. Addresses:
[`docs/builds/2001/dialogue-character.md`](../../builds/2001/dialogue-character.md).

Exact dialogue strings recovered from the `(ptr, len)` `&'static str` tables in
`Pebble.exe` (SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`).
All 28 villager lines are listed below, grouped by the table that owns them. The
line boundaries come from each table's `(ptr, len)` entries, so the text is
byte-exact. Both villager tables live in the `snowfolk.rs` string pool (each is
followed by a `src/snowfolk.rs` source-path literal).

## Idle / "hello" lines

Table: file `0x2562a68` (VA `0x142564268`), 14 entries. Strings:
file `0x2562810`–`0x2562a62` (VA `0x142564010`–`0x142564262`).

```text
Morning! Or is it afternoon?
Mind the gravel, it's fresh laid.
The wheat's coming on well this year.
You're not from round here, are you?
The smith's been at it since dawn.
Try the tavern. Tell them I sent you.
We keep the lanterns lit. Nothing comes near.
My grandmother's out in the churchyard. She liked the quiet.
They say there's an empty village past the hills. Nobody goes.
Lovely day for it. Whatever it is you're doing.
If you see a pig, it's probably mine.
The well's good water. Cold, mind.
I'd not go down under the church if I were you.
Stay as long as you like. There's always a bed at the inn.
```

## Conversation exchange lines

Table: file `0x25636d8` (VA `0x142564ed8`), 14 entries. Strings:
file `0x25635c0`–`0x25636d4` (VA `0x142564dc0`–`0x142564ed4`).
The lines alternate speaker (player / villager) as seven question-and-answer
pairs; the binary stores them as one flat `&str` array, so which index is the
villager's voice is not encoded in the table.

```text
Morning!
Morning. Sleep well?
How's the wheat?
Taller than yesterday.
Heard the bell last night?
It was the wind. Probably.
Coming to the tavern later?
Am I ever not?
That roof of yours still leaking?
Only when it rains.
Hello, neighbour!
Hello, hello!
Seen the smith?
Follow the hammering.
```

## Frog villager haiku (related)

The frog villager (`/summon frog`, "a frog villager (right-click to talk)") has
its own haiku pools in `src/folk.rs`.

Pool A: table file `0x25c6350` (VA `0x1425c7b50`), 10 entries. Strings:
file `0x25c6090`–`0x25c634d` (VA `0x1425c7890`–`0x1425c7b4d`).

```text
Rain taps on my roof
I count every silver drop
Then I fall asleep

A fly on my nose
I was saving it for lunch
Now it is your turn

Still pond in moonlight
One small frog forgets to swim
The stars shake with him

Deep beneath the reeds
A fat snail is going home
I will race him there

Soft mud on my feet
The whole pond knows where I went
So much for my plan

You have such long legs
Yet you walk from place to place
Have you tried a hop?

One leaf on the pond
Big enough for both of us
Leave your boots on shore

Cold mist on the hill
I sing to the empty sky
Rain sings back to me

My lunch flew away
I shall sit here very still
Lunch may change its mind

Green upon the green
I was hiding very well
Then I had to sneeze
```

Blank lines above separate entries; every haiku is exactly three lines.

Pool B: table file `0x25c6400` (VA `0x1425c7c00`), 6 entries. It introduces no
new text: it re-references six of the ten haiku above, in this order (1-based
indices into pool A): 2, 9, 6, 4, 7, 1.

## Notes

- The table VAs are `0x142564268` and `0x142564ed8`; the values
  `0x142564a68` / `0x1425656d8` quoted in earlier notes do not match this binary
  (`.rdata` mapping in this build: VA = `0x140000000` + RVA, file offset + `0x1800`
  = RVA).
- Each table is immediately followed by a `src/snowfolk.rs` `(ptr, len)` entry
  (idle table: file `0x2562b48`, VA `0x142564348`). That is a source-path
  literal, not dialogue; the dialogue arrays are 14 entries each.
- The 14 idle entries tile their string blob exactly (595 bytes) and the 14
  exchange entries tile theirs exactly (277 bytes), so no line is hidden
  between entries.
- The villager NPC has five model variants `villager_1`–`villager_5` (model-key
  blob at file `0x25a52b8`). No per-variant dialogue table exists, so all five
  share the lines above.
- No other `(ptr, len)` table in the binary references either villager string
  pool (full `.rdata` table scan); there is no separate villager pool per
  village type (`plain|frog|snow|ruin`).
- Nearby pools that are NOT villager dialogue: goblin trader lines at table
  file `0x25c3478` (15 entries, `src/villages.rs`, e.g.
  `Not all goblins nip, you know. Only most.`), a 6-line visitor pool
  with `{}` placeholders at table file `0x25c3188` (sits beside the
  `src/goblins.rs` path string; ownership unverified, e.g.
  `They've {} here! Back home that's worth a hat.`),
  snowman/wizard/dwarf lines (see `docs/src/dialogue/snowman.md`), and
  shopkeeper/greeter-cat lines.
- Frog villager names (`Mr. Croaks`, `Ribbert`, `Lily`, `Hopscotch`, `Pippin`,
  `Bogart`, `Fern`) at file `0x2672fc0` are name-pool strings, not dialogue;
  `frog_croak`, `frog_gulp`, `frog_talk` (file `0x25c63f0`, `0x25c6588`) are
  vocalisation ids.
- Completeness: exact for the tables above. Inline string literals referenced
  from code (not stored in a `(ptr, len)` table) cannot be ruled out 100%, but
  a full-text scan for `villager`, `village`, `frog`, `pond`, `moss`, `croak`
  and `hop` found no additional villager dialogue.

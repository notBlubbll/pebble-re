# Wizard / wizard-cat dialogue - build 2026121602

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Wizard idle A/B and the wizard's-tower (Pencil quest) table are **unchanged**
(12/12/3 lines). 2001 adds five 7,406-key language packs, so every quoted
English line is now also a localization key. The wizard-cat guide line was
**reworded** (`\xC0` substitution bytes became `{direction}`/`{follow}`,
"something" -> "a Magical Pencil") and **one new cat line** was added.
Full table addresses and the per-line diff:
[`docs/builds/2001/dialogue-character.md`](../../builds/2001/dialogue-character.md).

Exact dialogue strings recovered from the `(ptr, len)` `&'static str` tables in
`Pebble.exe` (SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`).
27 wizard lines are table-delimited and byte-exact. The wizard-cat lines are
inline literals (no table owns them), so they are quoted verbatim from the string
pool and split at the visible seams.

## Wizard idle A

Table: file `0x2562df0` (VA `0x1425645f0`), 12 entries, ending at `0x2562eb0`.
Strings: file `0x2562b60`–`0x2562deb` (VA `0x142564360`–`0x1425645eb`).

```text
Mind the hat. It bends that way on purpose.
I had a spell for that once. I wrote it down somewhere.
Portals! Never go through one on an empty stomach.
The crystals hum when it's going to rain. Or when they're bored.
Don't touch the pots. Not the green one, anyway.
A book is a door, you know. Some of mine more than most.
Three hundred years and I still can't find my other boot.
Mana's like soup. Better warm, and never enough of it.
The stars were out of order last night. I've written to complain.
You've the look of someone who digs. Bring me anything that glows.
My tower leans? Nonsense. The village leans.
Hm? Oh, hello. I was somewhere else for a moment.
```

## Wizard idle B

Table: file `0x25631f8` (VA `0x1425649f8`), 12 entries, ending at `0x25632b8`.
Strings: file `0x2562ec8`–`0x25631f8` (VA `0x1425646c8`–`0x1425649f8`).

```text
Heh. You're early. That's a relief. Yesterday came late.
That kettle's been whistling since winter. I think it wants tenure.
Mind the west window. I taught it to look back.
I put a door in the pantry once. We ate very well until its owner came looking.
If a book starts muttering, turn it face down. Works on apprentices too.
The blue bottles are remedies. The green ones are experiments. Yes, I mix them up.
I once brewed a potion for patience. I drank it before it was done.
There's a chair upstairs with my name on it. It wrote it there itself.
I asked the cat to keep an eye on the tower. He knocked a flowerpot off it.
The stars make a fine clock. Shame they can't agree what time it is.
Rain in the chimney again. I'll have a word with the cloud.
You're welcome to borrow a book. Bring it back before it learns your name.
```

## Wizard's-tower dialogue (Pencil quest)

Table: file `0x235c330` (VA `0x14235db30`), 3 entries, ending at `0x235c360`.
Strings: file `0x235c1c3`–`0x235c32d` (VA `0x14235d9c3`–`0x14235db2d`).
Spoken by the wizard in his tower when the player arrives with the cat.

```text
Heh. The cat sent you, did he? Watch the little portal. That's a Magical Pencil. Trace a closed doorway on stone and it'll open.
I keep my best pencils one room over from reality. Here comes yours. Draw a closed doorway on stone to open it.
Ah, a visitor with steady hands. Out you come, little Pencil. Trace a closed doorway on stone. Give the line a proper join.
```

## Wizard-cat lines

No `(ptr, len)` table owns these; they are adjacent inline literals in the pool
at file `0x235c030`–`0x235c4a8` (VA `0x14235d830`–`0x14235dba8`). `\xC0` is an
unprintable control/substitution byte (shown escaped) and `\x00` bytes are NUL
padding between literals.

### Cat guide lines (on the way to the tower)

Raw bytes, starting at file `0x235c030` (VA `0x14235d830`):

```text
 Follow me.'Hey, nice tools! The wizard's tower is \xC0> of here. He's got something for you. I marked it on your map.\xC0\x00 Follow my tail.\x00\x00\x00\xFC\xFF\x00\x00(Meow! Nice tools. The wizard's tower is \xC0) of here. I marked it on your map. Press \xC0\x0B to see it.\xC0
```

Inferred split (seams at the `\xC0` / `\x00` boundaries; the leading apostrophe
before `Hey` is stored exactly as shown):

```text
 Follow me.
'Hey, nice tools! The wizard's tower is \xC0> of here. He's got something for you. I marked it on your map.
 Follow my tail.
(Meow! Nice tools. The wizard's tower is \xC0) of here. I marked it on your map. Press \xC0\x0B to see it.
```

### Cat lines in the tower

Raw bytes, starting at file `0x235c150` (VA `0x14235d950`):

```text
Here we are. The wizard's upstairs.Go on in. The wizard's at the very top. I'll be right here the whole time. Meow.
```

Inferred split:

```text
Here we are. The wizard's upstairs.
Go on in. The wizard's at the very top. I'll be right here the whole time. Meow.
```

### Cat lines with the Magical Pencil

Raw bytes, starting at file `0x235c360` (VA `0x14235db60`):

```text
Wasn't I just outside? Oh, um... you must be thinking of a different cat. Ahem. This Magical Pencil opens a doorway if you trace one on stone. Meow.A Magical Pencil, for you. Trace a closed doorway on stone.Draw me a door somewhere good.Draw me a door to a sunny windowsill, will you? No, the other sunny windowsill. Meow.Player
```

Inferred split:

```text
Wasn't I just outside? Oh, um... you must be thinking of a different cat. Ahem. This Magical Pencil opens a doorway if you trace one on stone. Meow.
A Magical Pencil, for you. Trace a closed doorway on stone.
Draw me a door somewhere good.
Draw me a door to a sunny windowsill, will you? No, the other sunny windowsill. Meow.
```

`Player` at the end is a UI speaker label, not a line.

## Notes

- Speaker / variants: `Wizard idle A` and `Wizard idle B` are two separate
  12-line pools (A/B variants); the table does not encode which NPC instance
  uses which. The tower table is the wizard speaking to the player during the
  Magical Pencil quest.
- The wizard-cat is a real actor/model: `wizard_cat` appears in the model/actor
  name pools (file `0x256212b`, `0x25a6740`). It has its own `Meow` lines above;
  `cat_meow`, `cat_chirp`, `cat_purr` are vocalisation ids, not text.
- Related but not wizard dialogue: the villager idle table (14 entries, file
  `0x2562a68`) sits in the same `src/snowfolk.rs` module, and the snowman pools
  are documented in `docs/src/dialogue/snowman.md`. The camp greeter is a separate
  black cat (`src/greeter.rs`), not the wizard's cat.
- Non-dialogue wizard strings: `Wizard's Tower` map labels, the `Find wizard`
  map command, achievements `The Wizard's Door` / `Reach the wizard's tower` and
  `The Pencil` / `Be given the Pencil`, the `wizard_hat` / `Wizard Hat` cosmetic,
  `CampsiteHovelWizardFarmsteadCache` village kinds, and source paths
  `src/villages/wizard_path.rs`, `src/towerbooks.rs`, `src/pencil_quest.rs`.
- VA convention: `VA = file offset + 0x140001800` for `.rdata` (verified against
  the snowman tables), so the two idle tables are at `0x1425645f0` and
  `0x1425649f8`.
- Completeness: exact for the three tables (27 lines). A scan of all 3,562
  `(ptr,len)` tables in the PE found no other wizard / wizard-cat dialogue pool.
  Inline literals cannot be enumerated exhaustively, but every `Meow` / `wizard`
  occurrence in the string pool was checked; the only wizard-cat prose is quoted
  above. The `\xC0` substitution bytes are unresolved (runtime formatting), so the
  rendered text at those points is not recoverable statically.

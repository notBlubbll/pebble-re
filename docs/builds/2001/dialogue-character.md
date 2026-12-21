# Dialogue & character models — build 2001 documentation pass

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Re-derivation of the 1602 dialogue docs (`docs/src/dialogue/*.md`) and
`docs/src/models/CHARACTER.md` against build **2026122001**.

## 0. Inputs, method, address convention

| build | exe | size | SHA-256 |
|---|---|---|---|
| 1602 (baseline) | `Pebble.exe (build 1602 baseline)` | 45,645,824 B | `ddda72d4…6f23bd` |
| 2001 (new) | `Pebble.exe (build 2001 install)` | 54,460,928 B | `25bc1854…1816` (per task) |

The 2001 build path embedded in the source map is
`/build/pebble-stability/build/release-2026122001/win-cargo/x86_64-pc-windows-gnu/…`,
which confirms the build id. Both are PE32+ x86-64 with preferred image base
`0x140000000`.

Method (read-only; no game, save or process touched):

- Enumerated every 8-byte-aligned 16-byte `(ptr, len)` record in `.rdata`/`.data`/`.text`
  of both PEs, validated `ptr` as an in-image address and the `len` bytes as printable
  UTF-8. My enumerator finds **30,825 valid entries in 19,311 runs (1602)** and
  **32,256 entries in 20,266 runs (2001)**. (Counts differ slightly from the earlier
  docs' 30,748 because my validator accepts UTF-8, not only ASCII; all comparisons here
  are like-for-like within my scan.)
- Extracted all printable ASCII runs (≥10 bytes, natural-language filter) from both
  images and diffed them.
- Located each documented line by exact byte search, normally excluding the five
  embedded language packs (see §1), so "present" means in a live string pool, not only
  in a translation table.

**Address convention (important, changed).** In 2001 `.rdata` is
`VA 0x14267c000 / file 0x267a000`, so `VA = file_offset + 0x140002000`
(RVA = file + 0x2000). In 1602 it was `VA = file_offset + 0x140001800`
(`.rdata` VA `0x14233c000`, file `0x233a800`). All VAs below are preferred-base VAs.
Full 2001 section table: `.text 0x140001000/0x400`, `.data 0x1425e3000/0x25e1600`,
`.rdata 0x14267c000/0x267a000`, `.pdata 0x143140000/0x313da00`,
`.xdata 0x1431de000/0x31db200`, `.bss 0x1433c6000`, `.idata 0x1433c7000`,
`.tls 0x1433cd000`, `.rsrc 0x1433ce000`, `.reloc 0x1433dd000`.

## 1. Headline: a localization layer was added (affects every dialogue doc)

2001 embeds **five complete language packs** as plain JSON:
`{"language": "<name>", "text": {"<English source string>": "<translation>", …}}`.

| language | `"language"` literal file offset | JSON extent (file) | keys |
|---|---|---|---|
| English | `0x2793114` | `0x2793110`–`0x2853ef8` | 7406 |
| Español | `0x2853efd` | `0x2853ef9`–`0x2930bd3` | 7406 |
| Русский | `0x2930bd8` | `0x2930bd4`–`0x2a94fac` | 7406 |
| 日本語 | `0x2a94fb1` | `0x2a94fad`–`0x2b70b34` | 7406 |
| Português | `0x2b70b39` | `0x2b70b35`–`0x2c4c366` | 7406 |

Every pack parses as valid JSON and carries exactly the same 7406 keys, i.e. all five
are complete translations of the same English key set. The new modules
`src/language.rs` and `src/language/names.rs` are in the 2001 source map (absent in
1602). English dialogue text is unchanged and is now the key set; the translations are
new. Example: `"Keeps for ages in the cold. Like me."` has 6 translation copies in 2001
(one live pool + English key + 4 translated packs) but 1 in 1602.

Consequence for the dialogue docs: every English line quoted in the 1602 docs still
exists, but each is now also a localization key, so a raw "string exists" hit no longer
proves the line is still used. The per-line checks below therefore separate
"live pool" from "language pack only".

## 2. 1602 → 2001 diff per dialogue document

### 2.1 `docs/src/dialogue/wizard.md`

- Wizard idle A: **unchanged**, 12 lines. 2001 table `0x1427085d8`
  (file record `0x27065d8`), strings `0x142708348`–`0x1427085d3`.
- Wizard idle B: **unchanged**, 12 lines. 2001 table `0x1427089e0`
  (`0x27069e0`), strings `0x1427086b0`–`0x1427089e0`.
- Wizard's-tower (Pencil quest) table: **unchanged**, 3 lines. 2001 table
  `0x1426a43a8` (`0x26a23a8`), strings `0x1426a423b`–`0x1426a43a5`.
- Every entry is followed by the `src/snowfolk.rs` literal `0x142703deb` in the idle
  tables (13 records each), which is why the tables have 13 entries for 12 lines.
- Wizard-cat pool (`0x1426a4059`–`0x1426a451a`, file `0x26a2059`–`0x26a251a`):
  - **guide line reworded.** 1602 raw at file `0x235c030`: `" Follow me.'Hey, nice
    tools! The wizard's tower is \xC0> of here. He's got something for you. I marked it
    on your map.\xC0\x00 Follow my tail."` → 2001 at `0x26a2058`: `" Follow
    me.directionfollowHey, nice tools! The wizard's tower is {direction} of here. He's
    got a Magical Pencil for you. I marked it on your map.{follow} Follow my tail."`
    The `\xC0` substitution bytes became named `{direction}` / `{follow}` placeholders
    (the literal names `direction` and `follow` sit adjacent in the pool), and
    "something" became "a Magical Pencil".
  - **one new line** at `0x26a2108` (VA `0x1426a4108`), absent in 1602:
    `Meow! The wizard has a Magical Pencil for you. His tower is {direction} of here.
    I marked it on your map. Press {arg1} to see it.{follow}`
  - All other cat lines (tower, Magical Pencil) are unchanged; the old raw blob still
    exists (only the joined concatenation is not a single string any more).

### 2.2 `docs/src/dialogue/villager.md`

- Idle/"hello": **unchanged**, 14 lines. 2001 table `0x142708250` (`0x2706250`),
  strings `0x142707ff8`–`0x14270824b`; followed by `src/snowfolk.rs` `0x142703deb`.
- Conversation exchange: **unchanged**, 14 lines. 2001 table `0x142708ec0`
  (`0x2706ec0`), strings `0x142708da8`–`0x142708ebd`.
- Frog haiku pool A: **unchanged**, 10 haiku (each with embedded `\n`). 2001 table
  `0x142706ca8` (`0x2704ca8`), strings `0x1427069e8`–`0x142706ca6`.
- Frog haiku pool B: 2001 table `0x142706d58` (`0x2704d58`), 6 re-references in the
  same order **2, 9, 6, 4, 7, 1** (1-based into A), followed by `src/folk.rs`
  `0x14270693a`.

### 2.3 `docs/src/dialogue/snowman.md`

All four pools are **unchanged**; only addresses moved:

| pool | 2001 table VA | 2001 strings |
|---|---|---|
| idle / flirt (16) | `0x142707ef8` | `0x142707c5f`–`0x142707ef2` |
| conversation exchange (16) | `0x142708ca8` | `0x142708b18`–`0x142708ca3` |
| shopkeeper greetings (3) | `0x1426b3ca8` | `0x1426b3c18`–`0x1426b3ca5` |
| shopkeeper farewells (2) | `0x1426b3720` | `0x1426b36d0`–`0x1426b371d` |

The greeting variant pool mentioned in the shop doc ("Keeps for ages in the cold. Like
me." / "All fresh! Well. Fresh-ish. It's chilly.") is also unchanged (1602 file
`0x2368c98`/`0x2368cbc` → 2001 `0x26b1ba8`/`0x26b1bcc`); the variant tables themselves
were not re-located (unverified).

### 2.4 `docs/src/dialogue/greeter-cat.md`

Same 16 lines (8 pairs), but **the copper-hint pair was replaced**:

| 1602 line (file offset) | 2001 status |
|---|---|
| `Copper shows orange on bare stone. Make a tool of it and I'll have news for you.` (`0x23693c0`) | **gone from the live pool**; exists only as an English-pack key (`0x27ad153`) |
| `See the orange flecks in the stone? Copper. Make a tool with it and I'll let you in on a secret.` (`0x2369410`) | **gone from the live pool**; English-pack key only (`0x27e4e8d`) |

New pair (absent in 1602), both inline literals in the greeter pool
`0x26b2100`–`0x26b2892`:

- `See the orange copper? Smelt one piece. One ingot and two sticks make a shovel at the workbench. Then see the wizard for a Magical Pencil.` — file `0x26b22c8`, VA `0x1426b42c8`
- `Those orange flecks are copper. Smelt one, then make a shovel with two sticks at the workbench. The wizard has a Magical Pencil for you. Meow!` — file `0x26b2352`, VA `0x1426b4352`

The other 14 lines (warning, camp, waiting, flint, chest, friend, first meeting) are
unchanged; the waiting pair's table is `0x1426b4478` (`0x26b2478`), strings
`0x1426b43e0`–`0x1426b4471`, followed by `src/greeter.rs` `0x1426a2bb8`.
The code VAs quoted in the 1602 doc (`0x1403955c9` etc.) were **not** re-located.

### 2.5 `docs/src/dialogue/goblin-trader.md`

Every table and pool is **unchanged** in content:

| pool | 2001 table VA | 2001 strings |
|---|---|---|
| Goblin Trader greetings (3) | `0x1426b3e78` | `0x1426b3df8`–`0x1426b3e77` (followed by `src/steel.rs` `0x1426aa683`) |
| Goblin Trader farewells (2, inferred) | `0x1426b37d0` | `0x1426b3790`–`0x1426b37cf` |
| Goblin Trader chat (14) | `0x142703b30` | `0x1427038a2`–`0x142703b2e` |
| Frog Shopkeeper greetings (3) | `0x1426b3dc8` | `0x1426b3d50`–`0x1426b3dc3` |
| Generic Shopkeeper greetings (3) | `0x1426b3ac8` | `0x1426b3a40`–`0x1426b3ac8` |
| Generic Shopkeeper farewells (3) | `0x1426b36a0` | `0x1426b3651`–`0x1426b3699` |

- The 6 contextual `{}` lines are also unchanged and still use `{}` in the live pool
  (e.g. `They've {} here! Back home that's worth a hat.` at file `0x2701728`; 1602
  `0x25c3070`). The `{arg1}` rewrites exist **only inside the language packs**, so they
  are not (yet) evidence of a live format change.
- The 2001 goblin chat table is exactly 14 records; the 1602 table had a 15th record
  that was a `src/villages.rs` `Location` reference. The Location is no longer adjacent
  (not a dialogue change).
- Frog Shopkeeper greeting variant (2) and the food/smith/builder/general-store tables
  were not re-located as table records (their string pools are present at
  `0x1426b3cd8`-ish region); marked **unverified** for exact 2001 table addresses.
- The packed sold-out / coin-insufficient pools (inferred boundaries in 1602) are
  present in the same 2001 shop cluster `0x1426b35b1` onwards (e.g. coin line
  `That's {} coins, love, and you've only {}.` at file `0x26b17f0`).

### 2.6 `docs/src/dialogue/dwarf.md`

- Forge-master 15-line blob: **unchanged and still byte-exact**, 2001 file
  `0x2705a38`–`0x2705c5f` (VA `0x142707a38`–`0x142707c5f`), immediately followed by the
  snowman flirt pool at `0x142707c5f`. The 15 lines are inline `(ptr, len)` immediates
  built on the stack, not a table (same as 1602); the code address
  `0x140b83f0b`-ish from the 1602 doc was **not** re-located.
- Smith-shopkeeper greetings (2, attribution unverified): unchanged, 2001 table
  `0x1426b39b0`, strings `0x1426b3950`–`0x1426b39ac`.
- `dwarf_talk` vocalisation id and `src/models/dwarf.rs` path are still present (source
  map still lists `src/models/dwarf.rs`).

### 2.7 `docs/src/dialogue/other-mobs.md`

- Frog haiku: unchanged (see §2.2); pool A `0x1427069e8`–`0x142706ca6`, pool B table
  `0x142706d58`.
- Verdict for the 27 dimension mobs and the other creatures is **unchanged: no
  dialogue found**. No new `(ptr, len)` table attributes speech to any dim mob in 2001.
  The many new creature strings in 2001 are NOT dialogue: e.g. new fish item names
  (`Glass Goby`, `Obsidian Grouper`, …), new terrain feature names
  (`Lantern Constellations`, `Fault Quilt`, …) and the new `stone_knight` model key.
- The `That's only a chest... isn't it?` / `This Lurker is bound to the dungeon` pair is
  still present (now near `skull_roll`), still a dungeon message, not creature speech.

## 3. Complete 2001 dialogue tables

All line text below is byte-identical to the 1602 docs; only the addresses are new.
Format: `VA  length  text`. `VA = file_offset + 0x140002000` for `.rdata`.

### 3.1 Wizard idle A (table `0x1427085d8`, 12 entries)

```text
0x142708348  43  Mind the hat. It bends that way on purpose.
0x142708373  55  I had a spell for that once. I wrote it down somewhere.
0x1427083aa  50  Portals! Never go through one on an empty stomach.
0x1427083dc  64  The crystals hum when it's going to rain. Or when they're bored.
0x14270841c  48  Don't touch the pots. Not the green one, anyway.
0x14270844c  56  A book is a door, you know. Some of mine more than most.
0x142708484  57  Three hundred years and I still can't find my other boot.
0x1427084bd  54  Mana's like soup. Better warm, and never enough of it.
0x1427084f3  65  The stars were out of order last night. I've written to complain.
0x142708534  66  You've the look of someone who digs. Bring me anything that glows.
0x142708576  44  My tower leans? Nonsense. The village leans.
0x1427085a2  49  Hm? Oh, hello. I was somewhere else for a moment.
```

### 3.2 Wizard idle B (table `0x1427089e0`, 12 entries)

```text
0x1427086b0  56  Heh. You're early. That's a relief. Yesterday came late.
0x1427086e8  67  That kettle's been whistling since winter. I think it wants tenure.
0x14270872b  47  Mind the west window. I taught it to look back.
0x14270875a  79  I put a door in the pantry once. We ate very well until its owner came looking.
0x1427087a9  72  If a book starts muttering, turn it face down. Works on apprentices too.
0x1427087f1  82  The blue bottles are remedies. The green ones are experiments. Yes, I mix them up.
0x142708843  67  I once brewed a potion for patience. I drank it before it was done.
0x142708886  70  There's a chair upstairs with my name on it. It wrote it there itself.
0x1427088cc  75  I asked the cat to keep an eye on the tower. He knocked a flowerpot off it.
0x142708917  68  The stars make a fine clock. Shame they can't agree what time it is.
0x14270895b  59  Rain in the chimney again. I'll have a word with the cloud.
0x142708996  74  You're welcome to borrow a book. Bring it back before it learns your name.
```

### 3.3 Wizard's tower, Pencil quest (table `0x1426a43a8`, 3 entries)

```text
0x1426a423b  128  Heh. The cat sent you, did he? Watch the little portal. That's a Magical Pencil. Trace a closed doorway on stone and it'll open.
0x1426a42bb  111  I keep my best pencils one room over from reality. Here comes yours. Draw a closed doorway on stone to open it.
0x1426a432a  123  Ah, a visitor with steady hands. Out you come, little Pencil. Trace a closed doorway on stone. Give the line a proper join.
```

### 3.4 Villager idle (table `0x142708250`, 14 entries)

```text
0x142707ff8  28  Morning! Or is it afternoon?
0x142708014  33  Mind the gravel, it's fresh laid.
0x142708035  37  The wheat's coming on well this year.
0x14270805a  36  You're not from round here, are you?
0x14270807e  34  The smith's been at it since dawn.
0x1427080a0  37  Try the tavern. Tell them I sent you.
0x1427080c5  45  We keep the lanterns lit. Nothing comes near.
0x1427080f2  60  My grandmother's out in the churchyard. She liked the quiet.
0x14270812e  62  They say there's an empty village past the hills. Nobody goes.
0x14270816c  47  Lovely day for it. Whatever it is you're doing.
0x14270819b  37  If you see a pig, it's probably mine.
0x1427081c0  34  The well's good water. Cold, mind.
0x1427081e2  47  I'd not go down under the church if I were you.
0x142708211  58  Stay as long as you like. There's always a bed at the inn.
```

### 3.5 Villager exchange (table `0x142708ec0`, 14 entries)

```text
0x142708da8   8  Morning!
0x142708db0  20  Morning. Sleep well?
0x142708dc4  16  How's the wheat?
0x142708dd4  22  Taller than yesterday.
0x142708dea  26  Heard the bell last night?
0x142708e04  26  It was the wind. Probably.
0x142708e1e  27  Coming to the tavern later?
0x142708e39  14  Am I ever not?
0x142708e47  33  That roof of yours still leaking?
0x142708e68  19  Only when it rains.
0x142708e7b  17  Hello, neighbour!
0x142708e8c  13  Hello, hello!
0x142708e99  15  Seen the smith?
0x142708ea8  21  Follow the hammering.
```

### 3.6 Snowman flirt (table `0x142707ef8`, 16 entries)

```text
0x142707c5f  34  Ooooo, that just makes me MELLLLT.
0x142707c81  32  Cold hands? Put them right here.
0x142707ca1  52  Keep looking at me like that and I will be a puddle.
0x142707cd5  40  You can press ONE button. Choose wisely.
0x142707cfd  34  I was rolled up last night. Twice.
0x142707d1f  45  Is it hot in here or are you holding a torch?
0x142707d4c  39  Stop staring at my carrot. It gets shy.
0x142707d73  44  I like my nights long and my windows frosty.
0x142707d9f  45  Come closer. A little closer. Bring a bucket.
0x142707dcc  50  I used to have a six pack. Now it is one big ball.
0x142707dfe  29  You had me at below freezing.
0x142707e1b  37  You smell like trouble and hot cocoa.
0x142707e40  38  I saved a spot for you in my snowbank.
0x142707e66  39  Was that a wink or did my eye fall out?
0x142707e8d  50  One more compliment and there goes my bottom half.
0x142707ebf  51  All this armour and you still make me feel exposed.
```

### 3.7 Snowman exchange (table `0x142708ca8`, 16 entries)

```text
0x142708b18  28  Morning! Still in one piece?
0x142708b34  22  Three pieces. As ever.
0x142708b4a  18  Is it hot in here?
0x142708b5c  30  That is my hand. Give it back.
0x142708b7a  20  Is that a new scarf?
0x142708b8e  21  Same scarf. New knot.
0x142708ba3  24  Seen my carrot anywhere?
0x142708bbb  18  It's on your face.
0x142708bcd  25  Mind the hearth in there.
0x142708be6  25  I always mind the hearth.
0x142708bff  28  You made me melt last night.
0x142708c1b  23  I kept you in a bucket!
0x142708c32  27  They say more snow tonight.
0x142708c4d  33  Oh, good. I could use the height.
0x142708c6e  19  Your hat's crooked.
0x142708c81  34  It's rakish. There's a difference.
```

### 3.8 Goblin Trader chat (table `0x142703b30`, 14 entries)

```text
0x1427038a2  50  Psst. You buying? No? Good, I've nothing unpacked.
0x1427038d4  53  Finest wares this side of the hills. Soon. Very soon.
0x142703909  27  Mind the lantern. It bites.
0x142703924  53  I had a cart once. Long story. There was a pig in it.
0x142703959  44  Shiny things, I like. You have shiny things?
0x142703985  41  Not all goblins nip, you know. Only most.
0x1427039ae  53  Come back when I've sorted the pack. It's a big sort.
0x1427039e3  52  My cousins? Never met them. Why, what did they take?
0x142703a17  50  I carry the light so nothing sneaks up. Except me.
0x142703a49  56  A good hat is half the trade. The other half is running.
0x142703a81  33  You're tall. Is it nice up there?
0x142703aa2  48  I'll have a stall one day. With a roof! Imagine.
0x142703ad2  57  Everything has a price. I just haven't written them down.
0x142703b0b  35  Don't tell the frogs where I sleep.
```

### 3.9 Frog haiku A (table `0x142706ca8`, 10 entries) and B (table `0x142706d58`)

The ten haiku texts are byte-identical to `villager.md`/`other-mobs.md`; pool B
re-references A in the order 2, 9, 6, 4, 7, 1 (2001 pool B records at
`0x142706d58`, refs `0x142706a29`, `0x142706c1e`, `0x142706b45`, `0x142706ab6`,
`0x142706b93`, `0x1427069e8`).

### 3.10 Shopkeeper tables (2001)

```text
Generic farewells   table 0x1426b36a0: Thank you kindly! | There you are. Mind how you go. | Pleasure doing business.
Snowman farewells   table 0x1426b3720: Thank you! Keep it somewhere cool. | Sold! That warms me up. Not too much, mind.
Goblin farewells    table 0x1426b37d0: Pleasure. Don't say where you got it. | Sold! No take-backs. Ever.
Smith greetings     table 0x1426b39b0: Good steel, honest prices. Well, honest-ish. | Mind the edges, they're sharp. That's the point.
Generic greetings   table 0x1426b3ac8: Morning! If we haven't got it, you don't need it. | Come in, come in. New stock every week. | Have a good look round. Shout when you're ready.
Snowman greetings   table 0x1426b3ca8: Oh! A customer. Mind the drips on the counter. | Hello hello. Everything's cold to the touch, sorry. | Have a look. No haggling, my nose falls off.
Frog greetings      table 0x1426b3dc8: Ribbit. I mean: welcome! Have a look. | Mind the puddle. Now then, what'll it be? | Everything's damp, but it's all good.
Goblin greetings    table 0x1426b3e78: Psst. Over here. Best prices under the hill. | Everything's honestly come by. Mostly. | Buying? Course you're buying. Look at it all.
```

### 3.11 Greeter-cat table entries (table `0x1426b4478`, 2 entries)

```text
0x1426b43e0  99  Wow. Standing around waiting for you is exhausting. If only someone knew how to put down a cushion.
0x1426b4443  46  Four paws and every single one is tired. Meow.
```

The other 14 greeter lines are inline literals in `0x1426b4100`–`0x1426b4892`; 12 are
unchanged and 2 are the new copper lines in §2.4.

## 4. `docs/src/models/CHARACTER.md` for 2001

### 4.1 Anchor strings (verified by exact byte search; preferred-base VAs)

| item | 1602 VA | 2001 VA (file offset) |
|---|---|---|
| appearance field-name blob (`Appearance` + 13 names) | `0x14259f432` | **`0x142702dba`** (`0x2700dba`) |
| same 13 names in settings-key pool | `0x142657df4` | **`0x142def5f9`** (`0x2ded5f9`) |
| `settings.json` | `0x142511d28` | **`0x1426e00f3`** (`0x26de0f3`) and a second copy **`0x14276f756`** (`0x276d756`) |
| `character_customizedchat_filters` | `0x14237d27b`, `0x142657d1d` | **`0x1426db3a3`** (`0x26d93a3`), **`0x142def522`** (`0x2ded522`) |
| cape enum `plaingoldpebble` | `0x14237e301` | **`0x142e57779`** (`0x2e55779`) |
| `bbmodel missing` | `0x1425a8e32` | **`0x142de85da`** (`0x2de65da`) |
| `models/player.png` | `0x1425a8e42` | **`0x142de85ea`** (`0x2de65ea`) |
| `model/player_local/0round_eyelids` | `0x1425a9810` | **`0x14270cce0`** (`0x270ace0`) |
| `model/player_local/0` | `0x1425ee9b0` | **`0x142e64250`** (`0x2e62250`) |
| `src/head_model.rs` | `0x1423842c4`, `0x142686055` | **`0x14270324c`** (`0x270124c`, single copy) |
| `src/multiplayer/player_heads.rs` | `0x14235c885` | **`0x1426a2e99`** (`0x26a0e99`) |
| `src/character.rs` | `0x1425601c2`, `0x1425a13dc` | **`0x142705626`**, **`0x142732c30`** |

The `Appearance` blob content is unchanged:
`eye_shapeear_sizenose_sizeeye_colorhair_colorskin_colorhair_typeshirt_colorboot_colorbrowsmouthleft_handedbeard`.

### 4.2 Model-key table

The table (first key `player`) is still **159 entries**, now at record file
`0x2738d60` → **VA `0x14273ad60`** (1602 `0x1425a6f58`). Keys diff:

- **Added:** `stone_knight` (matches the new `assets/models/stone_knight.bbmodel` and
  `stone_knight_shield.bbmodel`)
- **Removed:** `golem_boss_awake`
- 158 keys common, `player` still entry 0, last key still `lantern_off`.

### 4.3 Assets (2001 install)

- Player appearance assets are byte-size-identical: `models/player.bbmodel` 12,944 B,
  `player.png` 2,238 B, `cape.bbmodel` 2,522 B.
- Added: `stone_knight.bbmodel` (962,093 B), `stone_knight_shield.bbmodel` (35,185 B),
  `magma_crystal.png`; icons `snowman_hat.png`, `snowman_scarf.png`, `snow_head.png`,
  `wizard_hat.png`, `minecart_model.png`.
- Changed character/creature models: `mimic.bbmodel` 8,152 → 159,281 B,
  `thornback.bbmodel` 30,930 → 79,094 B, `pig.bbmodel` 12,357 → 12,749 B,
  `horse.bbmodel` 17,593 → 17,573 B, `golem_shield.bbmodel` 4,976 → 4,982 B,
  `held_sword.bbmodel` 4,802 → 4,914 B, `held_bow.bbmodel` 8,882 → 8,738 B,
  `held_fishing_rod.bbmodel` 4,197 → 4,225 B, `backpack*.bbmodel`, `chest*`,
  `workbench`, `arrow`.
- Assets overall: 2,774 files (1602) → 3,261 (2001); 491 added, 4 removed (the four
  removed are music mp3s).

### 4.4 Character-creator option labels (pool moved; list changes UNVERIFIED)

The creator label pool moved from the 1602 cluster at file `0x2364c20` to the 2001
cluster at `0x26aed19`–`0x26af5a0` (VA `0x1426b0d19`–`0x1426b15a0`). Packed runs in
2001 include:

```text
0x26aee11  Restart to updateUpdate availableYour characterRandomize appearanceEye shapeClassicRoundNarrow
0x26aeea0  Eye colorDark brownHazelAmberGray
0x26aef70  EyebrowsThinBushyUnibrowr
0x26aefc8  MouthSmileFrownSmirk
0x26af030  Ear sizeFlatMedium
0x26af088  Nose sizeHair typeCroppedSide sweepCurlsLongShavedSpikesMohawk
0x26af148  BeardShortStubblyMutton chopsGoateeDwarfr
0x26af1f0  Hair colorChestnutBlondRoseTealPlum
0x26af2d8  Skin colorPeachSandOliveGoldenUmberDeep brownDeep umber
0x26af3d0  Shirt colorFernBurgundyIndigoOchreCharcoalLinen
0x26af4c0  Boot colorWalnutTanOxideSlate
```

Compared with the 1602 runs (`Eye colorDark brownHazelAmberGreenBlueGrayViolet`,
`EyebrowsNoneThinBushyUnibrow`, `MouthSmileFrownSmirkOpen` + `Flat`,
`Hair colorBlackChestnutBlondRoseTealPlum`, …) this suggests trimmed lists
(eye colour 4 vs 7, mouth 3 vs 5, eyebrows 3 vs 4, hair colour 5 vs 6) and a new
`Ear sizeFlatMedium` pair. However a packed run can be split across several literals,
so **these list changes are unverified**; only the pool's location is verified. Note
that all labels are also keys in the language packs, so the creator may read them
from the language layer and the packed literals may be stale.

### 4.5 Not verified for 2001

- The look **decoder** and **encoder** code chains (`0x14170e933`-`0x14170e9ef` and
  `0x1405c20f0` in 1602) were not re-located: this needs the shared 2001 Binary Ninja
  database, which was still building at the time of writing. The packed bit layout
  (§2.1 of CHARACTER.md) is therefore **assumed unchanged, unverified**.
- The head-mesh builder / clamp function (1602 call target `0x140d5fc20`) and the
  settings loader/serializer (1602 `FUN_140d1b280`/`FUN_140d1bd80`) are **UNKNOWN** for
  2001.
- `src/character.rs` now has 7 functions / 27 Location records in the 2001 source map
  (1602: 4 / 24) and `src/head_model.rs` 5 / 6 (1602: 3 / 5), i.e. new code was added
  in both modules, but the functions themselves were not read.

## 5. Confidence and gaps

**High confidence (verified by exact bytes and full table enumeration):**

- No documented English dialogue line was deleted: every line from all seven dialogue
  docs is still present in the 2001 live pools (the only exception is the joined
  wizard-cat raw blob, whose individual lines are all present).
- All table-owned dialogue pools keep exactly their 1602 shape (same entry counts,
  same order, only addresses changed); the 2001 VAs are listed above.
- The greeter copper-hint pair was replaced by the two new lines (old ones survive
  only as English-pack keys).
- The wizard-cat guide line was reworded (`\xC0` → `{direction}`/`{follow}`,
  "something" → "a Magical Pencil") and one new cat line was added.
- Five complete 7,406-key language packs (English, Español, Русский, 日本語,
  Português) were added; `src/language.rs` and `src/language/names.rs` are new
  modules.
- CHARACTER anchors moved as tabulated; the model-key table is still 159 entries
  with `stone_knight` added and `golem_boss_awake` removed.

**Limits / gaps:**

- Inline literals referenced only from code can never be ruled out 100%; I checked
  every documented line and every natural-language run in the pool regions, but a
  very short new bark is not excluded.
- Speaker routing and when each pool is shown were not verified (static analysis
  only; the running game was not touched).
- Code-level facts (greeter code VAs, dwarf blob code, look decoder/encoder, head
  builder, settings loader) need the 2001 Binary Ninja database and are marked
  UNKNOWN/unverified above.
- Character-creator option-list changes are a packed-run observation only,
  unverified.
- Pack member counts (7406) are exact; the JSON extents are brace-matched byte
  ranges, exact for the English pack and computed the same way for the others.

# Snowman / snowfolk dialogue - Pebble 2026121602

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe`
Build 2026121602, SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`.

Method: read-only PE scan. String pools are contiguous blobs, so exact line
boundaries were recovered from the `(ptr, len)` `&'static str` tables that
reference them (each table entry is 16 bytes: 8-byte VA + 8-byte length).
File-offset -> VA mapping for `.rdata`: `VA = 0x140000000 + (off - 0x233a800 + 0x233c000)`.
No game files or processes were modified.

All snowman-specific lines are grouped below by the table that owns them.

---

## 1. Snowman idle / "hello" (flirt) lines

Table: file `0x2562710` (VA `0x142563f10`), 16 entries, ending at `0x2562810`.
Strings: file `0x2562477`-`0x256270a` (VA `0x142563c77`-`0x142563f0a`).

1. Ooooo, that just makes me MELLLLT.
2. Cold hands? Put them right here.
3. Keep looking at me like that and I will be a puddle.
4. You can press ONE button. Choose wisely.
5. I was rolled up last night. Twice.
6. Is it hot in here or are you holding a torch?
7. Stop staring at my carrot. It gets shy.
8. I like my nights long and my windows frosty.
9. Come closer. A little closer. Bring a bucket.
10. I used to have a six pack. Now it is one big ball.
11. You had me at below freezing.
12. You smell like trouble and hot cocoa.
13. I saved a spot for you in my snowbank.
14. Was that a wink or did my eye fall out?
15. One more compliment and there goes my bottom half.
16. All this armour and you still make me feel exposed.

## 2. Snowman conversation exchange lines

Table: file `0x25634c0` (VA `0x142564cc0`), 16 entries, ending at `0x25635c0`.
Strings: file `0x2563330`-`0x25635b7` (VA `0x142564b30`-`0x142564cb7`).
The lines alternate speaker (player / snowman); the binary stores them as one
flat `&str` array, so which index is the snowman's voice is not encoded in the table.

1. Morning! Still in one piece?
2. Three pieces. As ever.
3. Is it hot in here?
4. That is my hand. Give it back.
5. Is that a new scarf?
6. Same scarf. New knot.
7. Seen my carrot anywhere?
8. It's on your face.
9. Mind the hearth in there.
10. I always mind the hearth.
11. You made me melt last night.
12. I kept you in a bucket!
13. They say more snow tonight.
14. Oh, good. I could use the height.
15. Your hat's crooked.
16. It's rakish. There's a difference.

## 3. Snowman Shopkeeper greeting lines

Table: file `0x2368d98` (VA `0x14236a598`), 3 entries, ending at `0x2368dc8`.
Strings: file `0x2368d08`-`0x2368d97` (VA `0x14236a508`-`0x14236a597`).

1. Oh! A customer. Mind the drips on the counter.
2. Hello hello. Everything's cold to the touch, sorry.
3. Have a look. No haggling, my nose falls off.

## 4. Snowman Shopkeeper farewell lines

Table: file `0x2368810` (VA `0x14236a010`), 2 entries, ending at `0x2368830`.
Strings: file `0x23687c0`-`0x236880c` (VA `0x142369fc0`-`0x14236a00c`).

1. Thank you! Keep it somewhere cool.
2. Sold! That warms me up. Not too much, mind.

---

## 5. Screenshot line check

`Was that a wink or did my eye fall out?` IS present in the binary:
file offset `0x256267e` (VA `0x142563e7e`), entry 14 (1-based) of the
snowman flirt table in section 1.

---

## 6. Related snowman strings that are NOT dialogue

| Strings | Where | Note |
|---|---|---|
| `Snowman Shopkeeper` | 0x235e302 (VA 0x14235fb02), with `Shopkeeper`, `Frog Shopkeeper`, `Goblin Trader`, `Click to buy`, `Esc to leave` | shop UI labels |
| `snow_hello`, `snow_talk` | 0x25620a0 (VA 0x1425638a0); also 0x235e298 / 0x235e3d8 | vocalisation/animation ids, not text |
| `snow_hop` | 0x2563948 (VA 0x142565148), 0x236977e, 0x25a26ec | animation/sound id |
| `Snowman` category | 0x259d940 (VA 0x1425ff140) | shop category list (`...PersonSnowmanFrog...`) |
| `MeltyFlurryDriftFrostyMittensSnowdropSleet` | 0x2673060 (VA 0x142674860) | likely snowfolk name pool; also `icesnowcoldfrostwinterfrozen` at 0x2646e88 |
| `snowman_hat`, `snowman_scarf`, `snow_head`, `snow_body`, `snow_boots` | 0x2527028 (VA 0x142527028), shop JSON 0x250940a+ | cosmetic item ids / shop descriptions, not NPC dialogue |
| `snowmen`, `snowman_rooms` | 0x2655dc0, 0x26836e8 | PlayerSave field names |

---

## 7. Adjacent pool that is NOT snowman: forge / dwarf lines

Immediately before the snowman flirt strings is another dialogue blob at
file `0x2562250`-`0x2562476` (VA `0x142563a50`-`0x142563c76`). No absolute
`(ptr,len)` entry points into this range, so its line boundaries are inferred
from sentence punctuation only (heuristic split; the raw blob is exact).
The content addresses a very tall visitor in a forge, and the snowman table
starts exactly after it at `0x2562477`, so it is treated as a different NPC
(dwarf/forge), not snowman.

Raw blob (exact bytes, unescaped):

```
Bet you dent every lintel in town.Duck. I just fixed that beam.All that height and you still missed the iron.The maps are upstairs. Should be one step for you.Quit reading over my head.We keep the tall tales on your shelf.Mind the bell, you walking ladder.Stand back. You're blocking the whole forge.Did the ceiling hit you first?Through the gate. Watch your stupidly tall head.Try a world with higher ceilings.Go on, stretch. Hit another beam.Two stools for those knees?I charge tall folk double for stew.You're letting all the warm air out up there.
```

Heuristic split (16 sentences, boundaries unverified):

1. Bet you dent every lintel in town.
2. Duck. I just fixed that beam.
3. All that height and you still missed the iron.
4. The maps are upstairs. Should be one step for you.
5. Quit reading over my head.
6. We keep the tall tales on your shelf.
7. Mind the bell, you walking ladder.
8. Stand back. You're blocking the whole forge.
9. Did the ceiling hit you first?
10. Through the gate. Watch your stupidly tall head.
11. Try a world with higher ceilings.
12. Go on, stretch. Hit another beam.
13. Two stools for those knees?
14. I charge tall folk double for stew.
15. You're letting all the warm air out up there.

## 8. Other `src/snowfolk.rs` NPC pools (NOT snowman-specific)

These are in the same source module but are villager / wizard dialogue.
Listed for completeness, not as snowman lines.

- Villager idle, table file `0x2562a68` (VA `0x142564a68`), 14 entries:
  `Morning! Or is it afternoon?` / `Mind the gravel, it's fresh laid.` /
  `The wheat's coming on well this year.` / `You're not from round here, are you?` /
  `The smith's been at it since dawn.` / `Try the tavern. Tell them I sent you.` /
  `We keep the lanterns lit. Nothing comes near.` /
  `My grandmother's out in the churchyard. She liked the quiet.` /
  `They say there's an empty village past the hills. Nobody goes.` /
  `Lovely day for it. Whatever it is you're doing.` /
  `If you see a pig, it's probably mine.` / `The well's good water. Cold, mind.` /
  `I'd not go down under the church if I were you.` /
  `Stay as long as you like. There's always a bed at the inn.`
- Wizard idle A, table file `0x2562df0` (VA `0x142564df0`), 12 entries
  (`Mind the hat. It bends that way on purpose.` ... `Hm? Oh, hello. I was somewhere else for a moment.`)
- Wizard idle B, table file `0x25631f8` (VA `0x1425651f8`), 12 entries
  (`Heh. You're early. That's a relief. Yesterday came late.` ... `You're welcome to borrow a book. Bring it back before it learns your name.`)
- Villager exchange, table file `0x25636d8` (VA `0x1425656d8`), 14 entries
  (`Morning!` / `Morning. Sleep well?` / ... / `Follow the hammering.`)
- Greeter cat (inline references, no table): `0x2369200`-`0x2369900`, e.g.
  `New here, huh? Well you better start by creating some tools with flint or bones.`,
  `That's my camp up by the smoke. Come on up when you're ready.`,
  `I'm waiting on a friend of mine. Lives round here.` - the greeter is a cat
  (`Meow`, `Four paws`), not a snowman.

The `src/snowfolk.rs` path string itself is at file `0x255ee23`
(VA `0x142560623`), referenced by many Rust `Location` records throughout
`.rdata`.

---

## 9. Completeness / confidence

- **Exact and complete** for the four snowman tables above (37 lines total):
  each line is delimited by its own `(ptr, len)` entry, so boundaries and text
  are byte-exact.
- Other snowman-specific dialogue tables were searched for by enumerating all
  `(ptr,len)` tables in the whole PE and filtering for snow vocabulary
  (`snow`, `carrot`, `melt`, `puddle`, `cocoa`, `frost`, `wink`, ...). No
  additional snowman-specific pool was found.
- **Limit:** string literals referenced inline from code (RIP-relative `lea`
  plus an immediate length, not stored in a `(ptr,len)` table) would not be
  caught by this scan. The forge blob in section 7 is exactly such a case, so
  an un-tabulated snowman literal cannot be ruled out 100%; the full-text
  snow-vocabulary scan found none.
- Generic shop lines (`Thank you kindly!`, `There you are. Mind how you go.`,
  `Pleasure doing business.`, sold-out variants at `0x2368694`) are shared by
  all shopkeepers; the snowman has its own greeting and farewell tables above.
- No weather-specific snowman table was found; the only weather remark is
  `They say more snow tonight.` inside the conversation table.

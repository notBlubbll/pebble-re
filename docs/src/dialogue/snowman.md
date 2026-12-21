# Snowman / snowfolk dialogue - build 2026121602

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

All four pools are **unchanged** in content: idle/flirt (16), conversation
exchange (16), shopkeeper greetings (3), shopkeeper farewells (2); only the
table addresses moved. The greeting variant strings are unchanged, but the
variant tables were **not re-located (unverified)**. 2001 adds five 7,406-key
language packs. Tables: [`docs/builds/2001/dialogue-character.md`](../../builds/2001/dialogue-character.md).

Exact dialogue strings recovered from the `(ptr, len)` `&'static str` tables in
`Pebble.exe` (SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`).
All 37 snowman-specific lines are listed below, grouped by the table that owns
them. The line boundaries come from each table's `(ptr, len)` entries, so the
text is byte-exact.

## Idle / "hello" (flirt) lines

Table: file `0x2562710` (VA `0x142563f10`), 16 entries. Strings:
file `0x2562477`–`0x256270a` (VA `0x142563c77`–`0x142563f0a`).

```text
Ooooo, that just makes me MELLLLT.
Cold hands? Put them right here.
Keep looking at me like that and I will be a puddle.
You can press ONE button. Choose wisely.
I was rolled up last night. Twice.
Is it hot in here or are you holding a torch?
Stop staring at my carrot. It gets shy.
I like my nights long and my windows frosty.
Come closer. A little closer. Bring a bucket.
I used to have a six pack. Now it is one big ball.
You had me at below freezing.
You smell like trouble and hot cocoa.
I saved a spot for you in my snowbank.
Was that a wink or did my eye fall out?
One more compliment and there goes my bottom half.
All this armour and you still make me feel exposed.
```

## Conversation exchange lines

Table: file `0x25634c0` (VA `0x142564cc0`), 16 entries. Strings:
file `0x2563330`–`0x25635b7` (VA `0x142564b30`–`0x142564cb7`).
The lines alternate speaker (player / snowman); the binary stores them as one
flat `&str` array, so which index is the snowman's voice is not encoded in the
table.

```text
Morning! Still in one piece?
Three pieces. As ever.
Is it hot in here?
That is my hand. Give it back.
Is that a new scarf?
Same scarf. New knot.
Seen my carrot anywhere?
It's on your face.
Mind the hearth in there.
I always mind the hearth.
You made me melt last night.
I kept you in a bucket!
They say more snow tonight.
Oh, good. I could use the height.
Your hat's crooked.
It's rakish. There's a difference.
```

## Snowman Shopkeeper greetings

Table: file `0x2368d98` (VA `0x14236a598`), 3 entries. Strings:
file `0x2368d08`–`0x2368d97` (VA `0x14236a508`–`0x14236a597`).

```text
Oh! A customer. Mind the drips on the counter.
Hello hello. Everything's cold to the touch, sorry.
Have a look. No haggling, my nose falls off.
```

## Snowman Shopkeeper farewells

Table: file `0x2368810` (VA `0x14236a010`), 2 entries. Strings:
file `0x23687c0`–`0x236880c` (VA `0x142369fc0`–`0x14236a00c`).

```text
Thank you! Keep it somewhere cool.
Sold! That warms me up. Not too much, mind.
```

## Notes

- `Was that a wink or did my eye fall out?` is entry 14 of the idle/flirt table
  (file offset `0x256267e`, VA `0x142563e7e`).
- `Snowman Shopkeeper`, `Shopkeeper`, `Frog Shopkeeper`, `Goblin Trader`,
  `Click to buy`, `Esc to leave` are shop UI labels, not dialogue.
- `snow_hello`, `snow_talk`, `snow_hop` are vocalisation/animation ids, not text.
- Generic shopkeeper lines (`Thank you kindly!`, `There you are. Mind how you go.`,
  `Pleasure doing business.`, sold-out variants at file `0x2368694`) are shared
  by all shopkeepers; the snowman has its own greeting and farewell tables above.
- Completeness: exact for the four tables above. Inline string literals
  referenced from code (not stored in a `(ptr, len)` table) cannot be ruled out
  100%, but a full-text snow-vocabulary scan found no additional snowman line.

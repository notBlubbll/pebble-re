# Goblin Trader / Frog Shopkeeper / Generic Shopkeeper dialogue - build 2026121602

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Every documented table and pool is **unchanged** in content (goblin greetings,
farewells, chat; frog and generic shopkeeper greetings/farewells); only the
addresses moved. The 2001 goblin chat table is exactly 14 records (the 1602
15th record was a `src/villages.rs` `Location` reference, not dialogue). The
`{arg1}` rewrites exist **only inside the language packs**, not in the live
pool. Frog greeting variants and several shop tables are **unverified** for
exact 2001 addresses. Full table list:
[`docs/builds/2001/dialogue-character.md`](../../builds/2001/dialogue-character.md).

Exact dialogue strings recovered from the `(ptr, len)` `&'static str` tables and packed
string pools in `Pebble.exe` (SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`, build 2026121602,
45,645,824 bytes). Line boundaries come from the binary's own `(ptr, len)` fat-pointer
entries wherever a table exists, so those strings are byte-exact. Packed pools without a
table (sold-out and coin lines) are marked as such and split on sentence punctuation.

There is **no `Goblin Shopkeeper` literal anywhere in the binary**: the UI label is
`Goblin Trader` (packed label run at file `0x235e348`, VA `0x14235fc48`). "Goblin
shopkeeper" and "goblin trader" are the same NPC. `Frog Shopkeeper` does exist as a UI
label.

## How the strings were recovered

Rust stores these as static arrays of fat pointers, each entry 16 bytes: `u64 ptr`
followed by `u64 len`. Every 8-byte-aligned record in every PE section was tested
(`ptr` maps into a section, `len` bytes at that address are printable ASCII):

- 30,748 valid `(ptr, len)` entries, grouped into 3,458 runs of consecutive entries.
- `VA = ImageBase (0x140000000) + RVA`; file offsets from the PE section table
  (`.rdata` raw `0x233a800`, VA `0x14233c000`).
- Speaker attribution was cross-checked by disassembling the referencing code with
  Capstone (see the "Code evidence" notes below), not by guessing from the text alone.

## Goblin Trader

Four tables. The first two are shop greeting/farewell tables in the `.rdata` shop
cluster; the last two are the trader's talk lines, both loaded by the same function.

### Greetings (3 entries)

Table: file `0x2368f68`–`0x2368f98` (VA `0x14236a768`), 3 entries. Strings:
file `0x2368ee8`–`0x2368f67` (VA `0x14236a6e8`–`0x14236a766`).

```text
Psst. Over here. Best prices under the hill.
Everything's honestly come by. Mostly.
Buying? Course you're buying. Look at it all.
```

Code evidence: the shopkeeper greeting selector loads this table as the default
before an 8-arm jump table at `0x1423425b4`; only the Snowman and Frog arms replace it:

```text
0x1400dc06c: lea r8, [rip + 0x228e6f5]   ; r8 = 0x14236a768  Goblin Trader greetings
0x1400dc0fc: lea r8, [rip + 0x228e495]   ; arm 1: r8 = 0x14236a598  Snowman
0x1400dc116: lea r8, [rip + 0x228e59b]   ; arm 2: r8 = 0x14236a6b8  Frog
```

### Farewells (2 entries, inferred)

Table: file `0x23688c0`–`0x23688e0` (VA `0x14236a0c0`), 2 entries. Strings:
file `0x2368880`–`0x23688bf` (VA `0x14236a080`–`0x14236a0be`).

```text
Pleasure. Don't say where you got it.
Sold! No take-backs. Ever.
```

Attribution note: this table sits in a run of four consecutive farewell tables ordered
`generic (3) → snowman (2) → frog (2) → this one (2)` at file `0x2368790`, `0x2368810`,
`0x2368860`, `0x23688c0`; the UI label run names the four shopkeeper kinds in the same
order (`Shopkeeper`, `Snowman Shopkeeper`, `Frog Shopkeeper`, `Goblin Trader`). The
content is goblin-flavoured, but no direct code xref to this table was found, so this
attribution is **inferred, not proven**.

### Trader chat lines (14 entries)

Table: file `0x25c3478`–`0x25c3568` (VA `0x1425c4c78`), 15 consecutive 16-byte records.
The first 14 are dialogue; the 15th is a `src/villages.rs` panic-location reference
(entry `0x25c3558` → file `0x25c1948`), not dialogue. Dialogue strings:
file `0x25c31ea`–`0x25c3476` (VA `0x1425c49ea`–`0x1425c4c75`).

```text
Psst. You buying? No? Good, I've nothing unpacked.
Finest wares this side of the hills. Soon. Very soon.
Mind the lantern. It bites.
I had a cart once. Long story. There was a pig in it.
Shiny things, I like. You have shiny things?
Not all goblins nip, you know. Only most.
Come back when I've sorted the pack. It's a big sort.
My cousins? Never met them. Why, what did they take?
I carry the light so nothing sneaks up. Except me.
A good hat is half the trade. The other half is running.
You're tall. Is it nice up there?
I'll have a stall one day. With a roof! Imagine.
Everything has a price. I just haven't written them down.
Don't tell the frogs where I sleep.
```

Code evidence: the goblin trader dialogue function loads this table at
`0x140de5ebf`:

```text
0x140de5ebf: lea rcx, [rip + 0x17dedb2]   ; rcx = 0x1425c4c78  chat table
```

Notable offsets: `I had a cart once...` at file `0x25c326c` (VA `0x1425c4a6c`) — the
context VA `0x1425c4a97` is 0x2b bytes into this line, inside "pig in it"; `Not all
goblins nip...` at file `0x25c32cd` (VA `0x1425c4acd`).

### Contextual lines with `{}` (6 entries)

Table: file `0x25c3188`–`0x25c31e8` (VA `0x1425c4988`), 6 entries. Strings:
file `0x25c3070`–`0x25c3183` (VA `0x1425c4870`–`0x1425c4982`).

```text
They've {} here! Back home that's worth a hat.
Picked up some {} on the way. Not for sale. Yet.
You find any {}, I know a goblin who'd pay.
Just passing through. The {} caught my eye.
Funny place. Even the {} looks at you sideways.
I walked here. Don't ask which way. Mind the {}.
```

Code evidence: same function as the chat table, loaded at `0x140de5e46`:

```text
0x140de5e46: lea r8, [rip + 0x17deb3b]    ; r8 = 0x1425c4988  {} lines
```

The `{}` slots are filled at runtime with a nearby item/material name.

## Frog Shopkeeper

### Greetings (3 entries)

Table: file `0x2368eb8`–`0x2368ee8` (VA `0x14236a6b8`), 3 entries. Strings:
file `0x2368e40`–`0x2368eb3` (VA `0x14236a640`–`0x14236a6b2`).

```text
Ribbit. I mean: welcome! Have a look.
Mind the puddle. Now then, what'll it be?
Everything's damp, but it's all good.
```

Code evidence: jump-table arm 2 at `0x1400dc116` (see the Goblin Trader section).

### Greeting variant (2 entries)

Table: file `0x2368e20`–`0x2368e40` (VA `0x14236a620`), 2 entries. Strings:
file `0x2368dc8`–`0x2368e1c` (VA `0x14236a5c8`–`0x14236a61b`).

```text
Fresh from the marsh! Well, near it.
Hungry? Everything here is very nearly fly-free.
```

Attribution note: arm 2 of the greeting selector picks between this table
(`0x14236a620`) and the main Frog table (`0x14236a6b8`) on a runtime condition. The
marsh/hungry content is frog-flavoured; the second line has no explicit frog word.

### Farewells (2 entries)

Table: file `0x2368860`–`0x2368880` (VA `0x14236a060`), 2 entries. Strings:
file `0x2368830`–`0x236885f` (VA `0x14236a030`–`0x14236a05e`).

```text
Ribbit! Thank you kindly.
Lovely. Pop back soon!
```

## Generic Shopkeeper

The UI label run starts with plain `Shopkeeper`, so this is a real shopkeeper type, not
just a catch-all. These lines are shared/generic shop UI dialogue.

### Shared greetings (3 entries)

Table: file `0x2368bb8`–`0x2368be8` (VA `0x14236a3b8`), 3 entries. Strings:
file `0x2368b30`–`0x2368bb8` (VA `0x14236a330`–`0x14236a3b7`).

```text
Morning! If we haven't got it, you don't need it.
Come in, come in. New stock every week.
Have a good look round. Shout when you're ready.
```

### Shared farewells (3 entries)

Table: file `0x2368790`–`0x23687c0` (VA `0x142369f90`), 3 entries. Strings:
file `0x2368742`–`0x236878a` (VA `0x142369f42`–`0x142369f89`).

```text
Thank you kindly!
There you are. Mind how you go.
Pleasure doing business.
```

### Sold-out / restock lines (4 lines)

Packed string pool: file `0x2368694` (VA `0x142369e94`). No `(ptr, len)` entry points at
these lines (only the three generic farewells at `0x2368742` have table entries), so the
boundaries below are split on sentence punctuation and are **inferred, not table-exact**.
The pool is prefixed by unrelated UI key hints ` WASDExit View`.

```text
Sold out, I'm afraid. New stock next week.
That one's gone. New stock in a week.
Sold out, sorry! New things next week.
Gone. Someone else's now. Next week, maybe.
```

First line starts at file `0x23686a2` (VA `0x142369ea2`). There is no separate "closed"
line in the binary; restocking is expressed only by these "New stock ... next week"
sentences.

### Insufficient-coin lines (4 lines)

Packed string pool: file `0x23688e0`–`0x23689d6` (VA `0x14236a0e0`–`0x14236a1d6`). No
`(ptr, len)` entry points into this pool either; boundaries are split on punctuation.
`{}` slots are filled at runtime with the price and the player's coin count.

```text
That's {} coins, love, and you've only {}. Come back when your pouch jingles.
Ah. It's {} coins, and you've {}. Come back when you've more.
Oh dear. That's {} coins, and you've only {}.
That's {} coins. You've got {}. I don't do credit. Or feelings.
```

### Other shopkeeper greeting tables (non-special; speaker not individually identified)

These belong to the generic shopkeeper family (different shop inventories) but the
binary does not encode which label owns each table. Quoted for completeness, not
attributed to Goblin or Frog.

Food/goods:

```text
Baked this morning, picked yesterday.
Something to eat for the road?
```

Smith:

```text
Good steel, honest prices. Well, honest-ish.
Mind the edges, they're sharp. That's the point.
```

Builder:

```text
Building something? Course you are.
Blocks by the stack, cheaper than digging.
```

General-store variants:

```text
You look like one of the good ones. What are you buying?
```

```text
Bits and bobs! Have a rummage.
A little of this, a little of that.
```

Their tables: `0x2368a20` (2 entries, VA `0x14236a220`), `0x2368aa0` (2, VA
`0x14236a2a0`), `0x2368b10` (2, VA `0x14236a310`), `0x2368c20` (1, VA `0x14236a420`),
`0x2368c78` (2, VA `0x14236a478`).

## Snowman Shopkeeper (reference only)

Snowman-specific lines are not repeated here. Tables: main greetings `0x2368d98`
(3 entries), greeting variant `0x2368ce8` (2, cold-themed: "Keeps for ages in the
cold..." / "All fresh! ... It's chilly."), another greeting variant `0x2368a4e8`
(2, selected on the Snowman arm), farewells `0x2368810` (2). See
`docs/src/dialogue/snowman.md` for the exact lines already documented there.

## Shop UI labels (not dialogue)

Packed run at file `0x235e302`–`0x235e378` (VA `0x14235fb02`–`0x14235fb78`):

```text
Your coinsYour PebblesLeaveShopkeeperSnowman ShopkeeperFrog ShopkeeperGoblin TraderClick to buy   Esc to leaveFreeSold
```

These are HUD labels (`Your coins`, `Your Pebbles`, `Leave`, `Shopkeeper`,
`Snowman Shopkeeper`, `Frog Shopkeeper`, `Goblin Trader`, `Click to buy`,
`Esc to leave`, `Free`, `Sold`), not spoken lines. Vocalisation/animation ids
(`snow_hello`, `frog_croak`, `gob_grunt`, `first_trade`, `coin`) are also not text.

## Completeness notes

- Exact and complete for every table quoted above (entry counts and byte ranges given
  per table).
- A full-text scan of all printable runs for `goblin`, `frog`, `shopkeeper`, `trader`,
  `restock`, `sold out`, `pig in it`, `come back when`, `nip` found no other dialogue
  tables. Goblin-worded hits elsewhere are entity ids (`goblin`, `goblin_mage`,
  `goblin_trader`, `goblin_wanderer`, `goblin_warned`, `goblin_watchtower`,
  `goblin_settlement`), quest text (`New Here, Huh?`, `Meet the black cat at the tree`)
  and JSON gameplay/gear rows, not trader lines.
- `Frog Shopkeeper` has the greeting/variant/farewell tables above; no separate
  multi-line frog chat table (analogous to the goblin's 14 lines) was found.
- Limits: the `(ptr,len)` scan requires a table entry to be exactly a printable
  `ptr+len` record; inline literals referenced only from code (no table) can never be
  ruled out 100%. Packed pools (sold-out, coin) have no encoded line boundaries.

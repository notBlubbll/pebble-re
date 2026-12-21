# Greeter cat dialogue - build 2026121602

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Still 16 lines (8 pairs), but the **copper-hint pair was replaced**: the two
1602 copper lines survive only as English language-pack keys, and two new
copper lines are inline in the 2001 greeter pool. The other 14 lines are
unchanged. The code VAs quoted in the 1602 doc were **not re-located** for
2001. Details: [`docs/builds/2001/dialogue-character.md`](../../builds/2001/dialogue-character.md).

Exact dialogue strings recovered from `Pebble.exe`
(SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`).
All 16 greeter-cat lines live in the `src/greeter.rs` string pool at file
`0x23691f8`–`0x2369922` (VA `0x14236a9f8`–`0x14236b122`). 14 are inline literals
(code does `lea` + an immediate length, or computes the length from a boolean); 2 are
stored in a `(ptr, len)` table at file `0x2369508` (VA `0x14236ad08`). Every line below is
byte-exact.

The lines come in 8 pairs; the two entries of a pair are alternative wordings for the same
event, selected at runtime.

## World-travel warning

Inline literals, file `0x23691f8` (132 bytes) and `0x236927c` (112 bytes).
Code: VA `0x140394af1` (`mov r9d, 0x84`) and `0x140394ae2` (`mov r9d, 0x70`).

```text
Careful where that takes you. Other worlds have monsters, places with no way back, even dangerous players. Watch yourself out there.
Stay sharp. Some worlds have monsters, nasty players, or no way back. You only get the one life at a time. Meow.
```

## Camp invitation

Inline literals, file `0x2369318` (61 bytes) and `0x2369355` (76 bytes).
Code: VA `0x140395385` (`mov r9d, 0x3d`) and `0x140395316` (`mov r9d, 0x4c`).

```text
That's my camp up by the smoke. Come on up when you're ready.
See that smoke? My camp. Follow me. Try to keep up on those two little legs.
```

## Copper hint

Inline literals, file `0x23693c0` (80 bytes) and `0x2369410` (96 bytes).
Code: VA `0x1403955c9` / `0x1403955c2`; length is `0x50 + 0x10 * flag`.

```text
Copper shows orange on bare stone. Make a tool of it and I'll have news for you.
See the orange flecks in the stone? Copper. Make a tool with it and I'll let you in on a secret.
```

## Waiting / impatience

Table `0x2369508` entries 0–1, file `0x2369470` (99 bytes) and `0x23694d3` (46 bytes).

```text
Wow. Standing around waiting for you is exhausting. If only someone knew how to put down a cushion.
Four paws and every single one is tired. Meow.
```

## Flint hint

Inline literals, file `0x2369540` (103 bytes) and `0x23695a7` (102 bytes).
Code: VA `0x140395527` / `0x140395520`; length is `flag xor 0x67`.

```text
Flint's lying about on the ground, and sticks under the trees. Bones do as well. Knock a tool together.
Flint on the ground. Sticks under trees. Or use bones. I'd make you a tool, but I just washed my paws.
```

## Chest

Inline literals, file `0x2369628` (73 bytes) and `0x2369671` (84 bytes).
Code: VA `0x140395566` (`mov r9d, 0x49`) and `0x14039555f` (`mov eax, 0x54`).

```text
Help yourself to the chest. There's a chart in it to the nearest village.
Go on, open the chest. There's a village chart inside. I call dibs on the empty box.
```

## Waiting for a friend

Inline literals, file `0x23696f8` (50 bytes) and `0x236972a` (46 bytes).
Code: VA `0x14039502b` (`mov r9d, 0x32`) and `0x140394da1` (`mov r9d, 0x2e`).

```text
I'm waiting on a friend of mine. Lives round here.
I'm waiting for my human. You smell different.
```

## First meeting

Inline literals, file `0x2369860` (80 bytes) and `0x23698b0` (114 bytes).
Code: VA `0x140397600` (`mov r9d, 0x50`) and `0x1403975f1` (`mov r9d, 0x72`).

```text
New here, huh? Well you better start by creating some tools with flint or bones.
Yeah, I know. A cat chopping wood. Weird. Oh, it's the TALKING? Meow. Better? Grab flint or bones and make a tool.
```

## Notes

- Non-dialogue strings in the same pool: `greeter post ` (file `0x23692ed`),
  `PEBBLE_GREETER` (`0x2369770`) and `snow_hop` (`0x236977e`) — a message id, the entity id
  and an animation id.
- The greeter is the black cat of the `New Here, Huh?` / `Meet the black cat at the tree`
  milestone (file `0x23590e2`).
- `src/greeter.rs` `Location` records are interleaved with the pool (line 924 before the
  warning pair, 971 before camp, 982 before copper, 980 after the waiting pair, 984 after
  flint, 978 after chest, 935/721 around the friend pair, and more around the ids). They
  are debug metadata, not dialogue.
- Save/progress fields named `greeter` (file `0x263fc84`, `0x2655ccc`) and the achievement
  comment `goblin_met … Met the goblin greeter` (`0x2507b19`) refer to progress state, not
  text.
- **Completeness:** all 16 dialogue literals in the pool are listed. A whole-binary
  vocabulary scan (`Meow`, `paws`, `cat`) found no other `src/greeter.rs` line, and every
  RIP-relative `lea` into the pool was decoded.

## Appendix — pencil-quest cat (NOT the greeter)

The same cat model appears in the wizard-tower quest, but those lines come from a different
module: `src/pencil_quest.rs` (`Location` records at file `0x235c018`, `0x235c120`,
`0x235c138`). They are listed only so nothing cat-voiced is lost; the greeter module is
`src/greeter.rs`.

Exact cat-voiced lines (inline, length from code immediates):

| File offset | Length | Text |
|---|---|---|
| `0x235c150` | 35 | Here we are. The wizard's upstairs. |
| `0x235c173` | 80 | Go on in. The wizard's at the very top. I'll be right here the whole time. Meow. |
| `0x235c360` | 148 | Wasn't I just outside? Oh, um... you must be thinking of a different cat. Ahem. This Magical Pencil opens a doorway if you trace one on stone. Meow. |
| `0x235c42f` | 30 | Draw me a door somewhere good. |
| `0x235c44d` | 85 | Draw me a door to a sunny windowsill, will you? No, the other sunny windowsill. Meow. |

The surrounding pool also holds wizard lines (e.g. the table at `0x235c330`) and
format-string prefixes with placeholders at `0x235c03b` and `0x235c0bc`, which are not
plain dialogue.

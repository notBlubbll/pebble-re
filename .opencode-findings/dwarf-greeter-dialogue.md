# Dwarf / forge and greeter-cat dialogue - Pebble 2026121602

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe`
Build 2026121602, SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`
(45,645,824 bytes).

Deliverables written:
- `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\docs\dialogue\dwarf.md`
- `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\docs\dialogue\greeter-cat.md`

Method: read-only PE scan (no game files or processes modified).
- Section map: `.text` RVA `0x1000` / file `0x400`; `.rdata` RVA `0x233c000` / file `0x233a800`.
- `.rdata` file-offset -> VA: `VA = off + 0x140001800` (verified against the known
  snowman table entry `0x2562710 -> 0x142563f10`).
- Enumerated every 8-byte-aligned `(ptr, len)` pair in the whole file whose pointer lands
  in a string region and whose bytes are printable; grouped consecutive pairs into tables.
- Decoded every RIP-relative `lea` in `.text` with capstone 5.0.7 and kept targets inside
  the string pools; read the following `mov reg, imm` instructions for exact lengths.
- Parsed Rust `Location` records (`(ptr, len)` source path + `u32 line` + `u32 col`) that
  are interleaved with the string pools.

---

## 1. Dwarf / forge idle lines - 15 lines, exact

The dwarf lines are NOT in a `(ptr, len)` table. One function builds a 15-element
`&'static str` array on the stack, storing each `(ptr, len)` at `[rsp+0x58]` ...
`[rsp+0x140]`:

`Pebble.exe` code VA `0x140b83f0b`:
```
0x140b83f0b: lea r9, [rip + 0x19dfb3e]
0x140b83f12: mov qword ptr [rsp + 0x58], r9
0x140b83f17: mov qword ptr [rsp + 0x60], 0x22
```

Strings: file `0x2562250`-`0x2562476` (VA `0x142563a50`-`0x142563c76`).
Nearest Location record: `src/snowfolk.rs` line 778, col 30 (record at file `0x2562238`,
path pointer `0x142560623`).

```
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

Exactness: offsets/lengths `0x2562250+0x22=0x2562272`, `0x2562272+0x1d=0x256228f`,
`0x256228f+0x2e=0x25622bd`, `0x25622bd+0x32=0x25622ef`, `0x25622ef+0x1a=0x2562309`,
`0x2562309+0x25=0x256232e`, `0x256232e+0x22=0x2562350`, `0x2562350+0x2c=0x256237c`,
`0x256237c+0x1e=0x256239a`, `0x256239a+0x30=0x25623ca`, `0x25623ca+0x21=0x25623eb`,
`0x25623eb+0x21=0x256240c`, `0x256240c+0x1b=0x2562427`, `0x2562427+0x23=0x256244a`,
`0x256244a+0x2d=0x2562477` - the blob is fully tiled and ends exactly where the snowman
flirt table's first string begins (`0x2562477`).

## 2. Dwarf-related strings that are NOT dialogue

| String | Offset(s) | Evidence |
|---|---|---|
| `dwarf_talk` | file `0x235e2a1`, `0x25620b3` | id pools: `snow_talkdwarf_talkfrog_talkgob_talk` and `snow_hellosnow_talkdwarf_talkcat_meowcat_chirp` |
| `src/models/dwarf.rs` | file `0x25aa8d7` | model path inside body-part list `...forgecuirassbeltbucklecrestlocks...` |
| `Dwarven Forge` | file `0x235ce80` | shop/stall label list `...Winter StallArt SuppliesDwarven Forge` |
| `Dwarf` | file `0x2561260` | mob list `PigSkeletonRed SkeletonDwarfGoblin...` |
| `Dwarf` | file `0x2364ff8` | beard-style table `...Mutton chopsGoateeDwarf` |

Likely forge/smith shopkeeper greeting (attribution UNVERIFIED): table at file `0x2368aa0`
(VA `0x14236a2a0`), 2 entries:
```
Good steel, honest prices. Well, honest-ish.
Mind the edges, they're sharp. That's the point.
```
It sits in the shared shopkeeper pool (snowman/frog/goblin/general store greetings) with no
Location record or NPC id tying it to the dwarf.

## 3. Greeter cat - 16 lines, exact

Pool: file `0x23691f8`-`0x2369922` (VA `0x14236a9f8`-`0x14236b122`), all in
`src/greeter.rs` (path string at file `0x235af28`). 14 lines are inline literals,
2 are table-backed (`(ptr,len)` table at file `0x2369508`).

| # | File offset | Len | Code reference | Exactness source |
|---|---|---|---|---|
| 1 | `0x23691f8` | 132 | `0x140394af1` | `mov r9d, 0x84` |
| 2 | `0x236927c` | 112 | `0x140394ae2` | `mov r9d, 0x70` |
| 3 | `0x2369318` | 61 | `0x140395385` | `mov r9d, 0x3d` |
| 4 | `0x2369355` | 76 | `0x140395316` | `mov r9d, 0x4c` |
| 5 | `0x23693c0` | 80 | `0x1403955c9` | `add r9, 0x50` (flag=0) |
| 6 | `0x2369410` | 96 | `0x1403955c2` | `add r9, 0x60` (flag=1) |
| 7 | `0x2369470` | 99 | table `0x2369508` entry 0 | `(ptr,len)` |
| 8 | `0x23694d3` | 46 | table `0x2369508` entry 1 | `(ptr,len)` |
| 9 | `0x2369540` | 103 | `0x140395527` | `xor r9, 0x67` (flag=0) |
| 10 | `0x23695a7` | 102 | `0x140395520` | `xor r9, 0x67` (flag=1) |
| 11 | `0x2369628` | 73 | `0x140395566` | `mov r9d, 0x49` |
| 12 | `0x2369671` | 84 | `0x14039555f` | `mov eax, 0x54` |
| 13 | `0x23696f8` | 50 | `0x14039502b` | `mov r9d, 0x32` |
| 14 | `0x236972a` | 46 | `0x140394da1` | `mov r9d, 0x2e` |
| 15 | `0x2369860` | 80 | `0x140397600` | `mov r9d, 0x50` |
| 16 | `0x23698b0` | 114 | `0x1403975f1` | `mov r9d, 0x72` |

Exact (pairs, selected at runtime):
```
Careful where that takes you. Other worlds have monsters, places with no way back, even dangerous players. Watch yourself out there.
Stay sharp. Some worlds have monsters, nasty players, or no way back. You only get the one life at a time. Meow.

That's my camp up by the smoke. Come on up when you're ready.
See that smoke? My camp. Follow me. Try to keep up on those two little legs.

Copper shows orange on bare stone. Make a tool of it and I'll have news for you.
See the orange flecks in the stone? Copper. Make a tool with it and I'll let you in on a secret.

Wow. Standing around waiting for you is exhausting. If only someone knew how to put down a cushion.
Four paws and every single one is tired. Meow.

Flint's lying about on the ground, and sticks under the trees. Bones do as well. Knock a tool together.
Flint on the ground. Sticks under trees. Or use bones. I'd make you a tool, but I just washed my paws.

Help yourself to the chest. There's a chart in it to the nearest village.
Go on, open the chest. There's a village chart inside. I call dibs on the empty box.

I'm waiting on a friend of mine. Lives round here.
I'm waiting for my human. You smell different.

New here, huh? Well you better start by creating some tools with flint or bones.
Yeah, I know. A cat chopping wood. Weird. Oh, it's the TALKING? Meow. Better? Grab flint or bones and make a tool.
```

Adjacent greeter strings that are NOT dialogue: `greeter post ` (file `0x23692ed`),
`PEBBLE_GREETER` (`0x2369770`), `snow_hop` (`0x236977e`). The `src/greeter.rs` Location
records interleaved with the pool name lines 924, 971, 982, 980, 984, 978, 935, 721, 805,
817, 836, 847, 841, 645, 883, 678, 595, 600.

## 4. Pencil-quest cat (NOT the greeter) - appendix only

Same cat model, different module `src/pencil_quest.rs` (Locations at file `0x235c018`,
`0x235c120`, `0x235c138`). Exact cat-voiced lines:
- `0x235c150` (35): `Here we are. The wizard's upstairs.`
- `0x235c173` (80): `Go on in. The wizard's at the very top. I'll be right here the whole time. Meow.`
- `0x235c360` (148): `Wasn't I just outside? Oh, um... you must be thinking of a different cat. Ahem. This Magical Pencil opens a doorway if you trace one on stone. Meow.`
- `0x235c42f` (30): `Draw me a door somewhere good.`
- `0x235c44d` (85): `Draw me a door to a sunny windowsill, will you? No, the other sunny windowsill. Meow.`

The pool also contains wizard lines (table `0x235c330`) and format-string prefixes with
placeholders at `0x235c03b` / `0x235c0bc`.

---

## 5. Completeness / confidence

- **Dwarf: exact and complete** for the 15-line blob (all boundaries are code
  `(ptr,len)` immediates; the blob is fully tiled, ending at the next pool's first string).
  Whole-binary `(ptr,len)` table enumeration found no table entry into the blob, and a
  forge/smith/anvil/hammer vocabulary scan found no other natural-language pool.
- **Greeter: exact and complete** for the pool: every dialogue literal in
  `0x23691f8`-`0x2369922` is listed, all `lea` references into the pool were decoded, and
  no other `src/greeter.rs` line exists outside the pool (only 18 Location records point
  at `src/greeter.rs`, all in this pool plus one generic location table at `0x235af38`).
- **Limit:** inline literals are only observable through `lea` + immediate-length
  references; a string referenced in a more exotic way cannot be ruled out 100%. No
  evidence of one was found for either NPC.

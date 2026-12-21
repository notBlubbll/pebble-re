# Other mobs and creatures: spoken/written dialogue

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

The verdict is **unchanged: no dialogue found** for the 27 dimension mobs or
the other creatures. No new `(ptr, len)` table attributes speech to any dim mob
in 2001; new creature strings are item/terrain names, not dialogue. Frog haiku
pools are unchanged. Details:
[`docs/builds/2001/dialogue-character.md`](../../builds/2001/dialogue-character.md).

Build `2026121602`, `Pebble.exe`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`
(45,645,824 bytes, image base `0x140000000`). Target:
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe`.

This is the companion to `docs/src/dialogue/snowman.md` and
`docs/src/dialogue/villager.md`. It covers every other mob/creature type: the 27
dimension mobs, pig, skeleton, red skeleton, goblin, goblin mage/mage, horse,
deer, frog, birds, mawkin, kin, paintling and the remaining creature-ish names.

## Method

Read-only PE scan; no game file, save or process was modified. The installed
build has no companion source tree in this workspace, so "source" evidence is
the `src/...rs` path strings embedded in the binary.

- Enumerated every 16-byte `(ptr, len)` `&'static str` table in the PE:
  **3515 tables, 15029 entries**. Each entry was validated as an in-image
  pointer plus a length whose bytes are printable UTF-8.
- Read every natural-language entry: **252 sentence-like strings** in the whole
  binary. They fall into known NPC dialogue pools (snowman, villager, wizard,
  dwarf, goblin trader, shopkeepers, greeter cat, magical pencil), the frog
  haiku pools, world-generation progress UI, painting titles and country names.
- Scanned every printable ASCII run in the binary for the mob names and for
  creature onomatopoeia (`oink`, `moo`, `ribbit`, `hiss`, `growl`, `screech`,
  `squeak`, `chirp`, `croak`, ...), then reviewed the inline literals that no
  `(ptr, len)` table covers.
- Resolved RIP-relative code references to the frog pools with Capstone
  (x86-64) to confirm attribution.
- `.rdata` file offset -> VA in this build: `VA = 0x140000000 + file_offset +
  0x1800` (equivalently `VA = 0x140000000 + RVA`; `docs/src/entities/ENTITIES.md` uses the
  same mapping).

## Verdict

- **Frog villagers are the only remaining creature group with true
  dialogue**: two haiku pools in `src/folk.rs` (10 haiku, plus a 6-entry pool
  that re-references them).
- **All 27 dimension mobs have no dialogue.** Their text in the binary is
  limited to kind names, sound/vocalisation ids, model keys, death-cause
  labels and debug/UI strings.
- **Pig, skeleton, red skeleton, goblin, goblin mage/mage, horse, deer, birds,
  mawkin, kin, paintling** and the other creature names below have no
  dialogue. NPC speech from the goblin trader, frog shopkeeper, greeter cat,
  snowman, villager, wizard and dwarf is real dialogue but belongs to the
  sibling documents.
- No speech-bubble text system was found. The 48 `bubble` occurrences in the
  binary are unrelated (`sea_bubbles`, ore descriptions such as "bubbled
  nodules", `Bubble Suit Outline`).

## 1. Frog villager haiku (the only other-creature dialogue)

`docs/src/dialogue/villager.md` already lists these pools. They are repeated here
because frog is one of the requested creatures, and this document adds the
code cross-reference that pins them to frog.

### Pool A

Table: file `0x25c6350` (VA `0x1425c7b50`), 10 entries, ending at file
`0x25c63f0` (VA `0x1425c7bf0`, where the `frog_croak` literal starts).
Strings: file `0x25c6090`-`0x25c634d` (VA `0x1425c7890`-`0x1425c7b4d`).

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

Each entry is exactly three lines; the `\n` line breaks are part of the stored
string.

### Pool B

Table: file `0x25c6400` (VA `0x1425c7c00`), 6 entries, ending at file
`0x25c6460`. It introduces no new text: it re-references six of Pool A, in this
order (1-based Pool A indices): **2, 9, 6, 4, 7, 1**. The 16-byte slot at
`0x25c6460` is not a seventh haiku: it is a Rust `Location` record
(`src/folk.rs`, length 11, line 441, column 38). Another `Location`
(`src/folk.rs:622:37`) sits at file `0x25c6558`.

### Code evidence that these are frog lines

- `0x140ddf883`: `lea rcx, [rip + 0x17e82c6]` -> VA `0x1425c7b50` (Pool A).
- `0x140ddfd36`: `lea rax, [rip + 0x17e7ec3]` -> VA `0x1425c7c00` (Pool B).
- The same code window also references `frog_croak` (VA `0x1425c7bf0`) at
  `0x140ddf96f`, and `src/folk.rs` `Location` records at VA `0x1425c7878`
  (`src/folk.rs:339:30`) and `0x1425c7d58` (`src/folk.rs:622:37`).
- Adjacent frog data in the same `.rdata` neighbourhood: model keys
  `frog`, `frog_moss`, `frog_pond`, `frog_tongue` (file `0x25c6018`,
  `0x25c6060`) and the frog villager name pool (`Mr. Croaks`, `Ribbert`,
  `Lily`, `Hopscotch`, `Pippin`, `Bogart`, `Fern` at file `0x2672fc0`,
  table `0x2672ff0`).
- Limit: the binary stores the haiku as a flat `&str` array with no speaker
  field. `One small frog forgets to swim` is the only line that names the
  speaker; attribution to frog rests on the code/data locality above, not on
  a per-line speaker tag.

### Related frog strings that are not dialogue

| String | Offset (VA) | What it is |
|---|---|---|
| `frog_croak` | file `0x25c63f0` (`0x1425c7bf0`) | vocalisation id |
| `frog_gulp`, `frog_talk` | file `0x25c6588` (`0x1425c7d88`) | vocalisation ids |
| `frog_talk` (shared NPC voice list) | file `0x235e2af` (`0x14235faaf`) | voice id beside `snow_talk`, `dwarf_talk`, `gob_talk` |
| `frog`, `frog_moss`, `frog_pond` | file `0x25c6018`, `0x23721a8` | model keys |
| Mr. Croaks / Ribbert / Lily / Hopscotch / Pippin / Bogart / Fern | file `0x2672fc0` | frog villager name pool |
| `Ribbit! Thank you kindly.` / `Lovely. Pop back soon!` | table `0x2368860` (`0x14236a060`) | frog shopkeeper farewell, covered by the shopkeeper doc |
| `Ribbit. I mean: welcome! Have a look.` / `Mind the puddle. Now then, what'll it be?` / `Everything's damp, but it's all good.` | table `0x2368eb8` (`0x14236a6b8`) | frog shopkeeper greeting, covered by the shopkeeper doc |

## 2. The 27 dimension mobs: no dialogue found

Shared facts for every row below:

- The name is in the concatenated creature/kind-name blob starting at file
  `0x25a05ff` (VA `0x1425a1dff`), which begins
  `boomkegbumperspikebackshellbackmimicpot_snappersnappersneak_bombsneak_stone...`
  and contains all 27 1602 kind names. The kind list itself is documented in
  `docs/src/entities/ENTITIES.md`.
- No `(ptr, len)` table in the PE holds a dialogue string for the mob.
- The neighbouring strings are packed snake_case sound ids, e.g. file
  `0x25a0e78` (VA `0x1425a2678`):
  `peeper_steppeeper_risepeeper_watchpeeper_lashpeeper_idlepeeper_alertbounder_springbounder_landbounder_idlebounder_alertbounder_deathpeeper_death`
  followed by `src/dimmobs/kin.rs`.
- Model keys and death-cause labels are separate namespaces; a matching name
  is not proof of identity (`docs/src/entities/ENTITIES.md`).

| # | Mob | Other text/data found (all non-dialogue) | Dialogue |
|---|---|---|---|
| 0 | `sneak_bomb` | kind-name blob; no model key; no death-cause entry; no mob-specific sound id found | none |
| 1 | `sneak_stone` | kind-name blob; no model key; no death-cause entry; no mob-specific sound id found | none |
| 2 | `sneak_redshell` | kind-name blob; shell item/model names `sneak_red_shell` (file `0x25a66bd`) | none |
| 3 | `sneak_greenshell` | kind-name blob; shell item/model names `sneak_green_shell` (file `0x25a66bd`) | none |
| 4 | `jelly` | death cause `jelly`; `item.JELLY`; block names `Jelly Jelly`, `Jelly Pad`, ...; `green_jelly_bucket`/`Bucket of Green Jelly` (file `0x25216e8`); hint `Melt one jelly over a lit campfire, then use an empty bucket` (file `0x2369f80`) | none |
| 5 | `fire_jelly` | death cause `fire_jelly`; `item.FIRE_JELLY`; `Bucket of Fire Jelly` | none |
| 6 | `water_jelly` | death cause `water_jelly`; `item.WATER_JELLY`; `items/water_jelly` (file `0x25a7688`) | none |
| 7 | `gold_jelly` | kind-name blob only | none |
| 8 | `sneak` / `sneak_chest` | both names in the kind-name blob; kind 8 is `sneak_chest` when `[record+0xA8] != 0` (`docs/src/entities/ENTITIES.md`); sound id `sneak_squeak` in `arrow_strikesneak_squeakui_move` (file `0x253572b`, VA `0x142536f2b`); source path `src/models/sneak_shell.rs` (file `0x26717b0`) | none |
| 9 | `ghost` | death cause `ghost`; model key `ghost`; sound ids `ghost_moanghost_whooshghost_grabmimic_plopPEBBLE_MOBS` (file `0x25a2548`) and `ghost_hurt ... ghost_fade` (file `0x25a2720`); debug text `ghost cage at ` / `: a ghost at ` (file `0x25a21f1`/`0x25a2201`) | none |
| 10 | `lava_monster` | death cause `lava_monster`; generic `lava_pop`, `sizzle_lava` sound ids | none |
| 11 | `skull` | death cause `skull`; sound ids `skull_bonkskel_dissolve` (file `0x25a1898`); debug text `skull winds up at age ` (file `0x25a257e`) | none |
| 12 | `fire_bat` | death cause `fire_bat`; generic `fire_crackle` sound id | none |
| 13 | `potted_bitebloom` | kind-name blob; the death-cause labels `pot_snapper` / `snapper` are separate names | none |
| 14 | `bitebloom` | kind-name blob; same namespace note as `potted_bitebloom` | none |
| 15 | `potling` | model key `potling`; sound ids `potling_idle potling_fold potling_yelp potling_step potling_unfold` (file `0x25a1148`); source path `src/dimmobs/potling.rs` (file `0x25ab40a`) | none |
| 16 | `angler` | model key `angler`; death cause `angler`; sound ids `angler_swish ... angler_alert` (file `0x25a0f1b`); source path `src/dimmobs/fish.rs` | none |
| 17 | `angler_pup` | model key `angler_pup`; sound ids `angler_pup_idle angler_pup_peep angler_pup_squeal` | none |
| 18 | `flying_fish` | model key `flying_fish`; death cause `flying_fish`; sound ids `flyfish_death flyfish_leap flyfish_flutter flyfish_nip flyfish_plop flyfish_flop` | none |
| 19 | `peeper` | model key `peeper`; death cause `peeper`; sound ids `peeper_step rise watch lash idle alert death`; source path `src/dimmobs/kin.rs` (file `0x25a0f08`) | none |
| 20 | `bounder` | model key `bounder`; death cause `bounder`; sound ids `bounder_spring land idle alert death` | none |
| 21 | `thornback` | model key `thornback`; death cause `thornback`; sound ids `thornback_slam land prick gather idle alert step death`; source path `src/dimmobs/crawl.rs` (file `0x25a102a`) | none |
| 22 | `lurker` | model key `lurker`; death cause `lurker`; sound ids `lurker_moan vanish step scream grab drag breath stab death` (file `0x25a1148`); source path `src/dimmobs/lurker.rs`; dungeon message `That's only a chest... isn't it?` / `This Lurker is bound to the dungeon` (file `0x25a41ff`) | none |
| 23 | `spiderling` | model key `spiderling`; death cause `spiderling`; sound ids `spider_leap idle alert step death bite` | none |
| 24 | `gazer` | model key `gazer`; death cause `gazer`; sound ids `gazer_death splat idle gather launch alert`; source path `src/dimmobs/gazer.rs` (file `0x25ab2b0`) | none |
| 25 | `bat` | death cause `bat`; model part `bat_wing`; no bat-specific sound id found | none |
| 26 | `paintling` | kind-name blob; source path `src/dimmobs/paintling.rs` (file `0x2530c30`); no model key | none |

The packed sound-id runs are concatenations with no separators, so `peeper_step`
and the next id are adjacent in the raw bytes. They are audio/vocalisation ids,
not text the game displays.

## 3. Other creatures and animals: no dialogue found

Checked the same way: every `(ptr, len)` table containing the name, every
printable ASCII run containing it, and the creature onomatopoeia scan.

| Creature | Other text/data found (all non-dialogue) | Dialogue |
|---|---|---|
| `pig` | model key `pig`; death cause `pig`; sound ids `pig_oink` (file `0x25a20f8`), `pig_squeal pig_sniff pig_hop pig_hurt` (file `0x25a2860`) | none |
| `skeleton` | model key `skeleton`; death cause `skeleton`; sound ids `skel_clackskel_rattle` (file `0x25a16a0`), `skel_scrape bones_fall` (file `0x25a2124`), `skel_death` (file `0x25a2720`); combat/credit text `a skeleton's blow`, `a skeleton, off to the left` | none |
| `red_skeleton` | death cause `red_skeleton`; packed run `red_skeletongoblins` (file `0x25a18c8`); model key `skeleton_red` (different namespace) | none |
| `goblin` | model key `goblin`; death cause `goblin`; sound ids `gob_grunt` (file `0x25a0578`), `gob_cackle` (file `0x25a05a0`), `gob_talk` (file `0x25c6943`) | none as a mob; goblin trader/greeter speech is covered by the trader/villager docs |
| `goblin_mage` / `mage` | model key `goblin_mage`; death cause `goblin_mage`; `Mage's Blow` is a wand/spell label (file `0x26450e8`, `src/wands.rs`) | none |
| `horse` | model key `horse`; sound ids `horse_step horse_snort horse_neigh horse_hurt` (file `0x259fdd7`); source path `src/horse.rs` (file `0x252382c`) | none |
| `deer` | model key `deer`; sound ids `deer_step deer_land deer_chew deer_stamp deer_snort deer_hurt` (file `0x259fd90`); source path `src/deer.rs` (file `0x235ce5b`, `0x2666e90`); variant names `deer_doe`, `deer_buck` | none |
| `frog` | haiku in section 1; model keys `frog frog_moss frog_pond frog_tongue`; `frog_croak`, `frog_gulp`, `frog_talk` | **yes** (section 1) |
| `bird`, `bird_blue`, `bird_pecker` | model keys; sound ids `bird_flap` (file `0x25a12f8`), `bird_flock bird_chirp` (file `0x25a1320`), `bird_peck bird_tok` (file `0x25a1578`); source path `src/birds.rs` (file `0x25a1850`) | none |
| `mawkin` | sound ids `cuddly_snarl chew bite sing screech sting hurt death` (file `0x25a1758` onward); texture `mob/mawkin_fur`; source path `src/mawkin.rs` (file `0x25a1758`) | none |
| `kin` | source path `src/dimmobs/kin.rs`; peeper/bounder sound ids; no own name or model | none |
| `slime` | model key `slime`; sound ids `slime_squish`, `slime_splat`; renderer comments only | none |
| `mimic`, `snapper`, `pot_snapper` | model key `mimic`, `snapper`; death causes `mimic`, `snapper`, `pot_snapper`; sound ids `mimic_chomp squeak plop hop`, `pot_snapper` | none |
| `boomkeg`, `bumper`, `spikeback`, `shellback` | names and death causes; sound ids `keg_hiss fizzle bonk punt light`, `bumper_snort shove step`, `shell_stomp spike clack flip`, `burr_curl squeak rev bonk` | none |
| `stone_guardian` | death cause `stone_guardian`; no dialogue | none |
| `jellyfish_blue/orange/green`, `fish_*`, `crab` | sealife model keys and textures; no dialogue | none |

## 4. Mob-related written text that is NOT dialogue

| String (verbatim) | Offset (VA) | Classification |
|---|---|---|
| `That's only a chest... isn't it?` / `This Lurker is bound to the dungeon` | file `0x25a41ff` (`0x1425a59ff`) | dungeon event/UI message about a mimic/lurker, not speech |
| `skull winds up at age ` | file `0x25a257e` (`0x1425a3d7e`) | debug log |
| `ghost cage at ` / `: a ghost at ` | file `0x25a21f1` / `0x25a2201` | debug log |
| `this world's creatures: ` / ` (crowd ` / `%, rate ` | file `0x25a231b`-`0x25a233f` | debug spawn summary |
| `has no animations` | file `0x2562073` | model-loader warning |
| `missing icon model ` | file `0x259f7a9` | model-loader warning |
| `PigSkeletonRed SkeletonDwarfGoblinGoblin MageBomb Sneak...` | file `0x2561260` (`0x142562a60`) | mob display-name pool (UI labels such as `Pig`, `Red Skeleton`, `Bomb Sneak`, `Stone Guardian`), not creature speech |
| 43 death-cause labels (`pig`, `skeleton`, ... `unknown`) | table file `0x255e4d0` (`0x14255fcd0`) | cause labels (`docs/src/entities/ENTITIES.md`) |
| 159 model keys (`player`, `pig`, `horse`, ...) | table file `0x25a5758` (`0x1425a6f58`) | asset keys (`docs/src/entities/ENTITIES.md`) |
| `Melt one jelly over a lit campfire, then use an empty bucket` | file `0x2369f80` | item hint |
| `Bucket of Green Jelly`, `Bucket of Blue Jelly`, `Bucket of Fire Jelly` | file `0x25216e8` | item names |
| `Furnace Angler`, `Hollow Angler` | file `0x236d108`, `0x236d220` | fishing catch/item names, not the angler mob |
| `The Skeleton Painter\|James Ensor` | file `0x264d930` | painting title and artist |
| `bat_wing`, `skull_eye`, `skull_post`, ... | model part names | model parts |

Book text (`docs/src/dims/BOOK_GENERATION.md`), painting titles and grave/grave-marker models are
separate written-text systems; none of the tables reviewed here attributes them
to a creature.

## 5. Completeness and confidence

- **Exact** for the frog haiku: each line is delimited by its own `(ptr, len)`
  entry, and the code references confirm the pools are used by `src/folk.rs`
  frog code.
- **No dialogue found** for the 27 dimension mobs and the other creatures
  listed above. This rests on a whole-PE enumeration of `(ptr, len)` string
  tables, a whole-binary name/onomatopoeia scan, and review of the inline
  literals that no table covers.
- **Limit:** an inline literal referenced from code as an immediate
  `(pointer, length)` pair (rather than through a table) would not be caught by
  the table scan. That is exactly how the dwarf/forge blob at file `0x2562250`
  is stored. I scanned the uncovered inline sentences for this case and found
  no mob dialogue, but I cannot rule out a very short inline bark (for example
  a four-character exclamation) 100%.
- **Not verified here:** live in-game behaviour, speaker routing or when a
  pool is shown. The table and code evidence only establishes what text exists
  and which module references it.

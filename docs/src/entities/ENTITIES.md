# Creature and entity names

This is an **incomplete, static** catalogue. The current installed build is
`2026121602`, SHA256
`DDDA72D416682BEFDC914A4129C1613493B32EB7446ACD2AC88463AB206F23BD` (45,645,824
bytes, image base `0x140000000`). Decodes from the previous installed build
`2026121207` (SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`) are kept
below and labelled where 1602 has not been re-verified.
No creature combat, multiplayer behaviour or visual appearance was verified in
the game. The 1602 `summon-1602` mod calls the local spawn routine for the
27 known 1602 mob kinds, but full in-game visual verification is still pending.
The tables below are different namespaces: table order alone does not establish
a mob type ID, and a similar name in another list is not proof of an alias or
relationship.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001` (54,460,928 bytes) keeps every entity table's content, with
one rename: the **27 mob kinds** (`0..26`), the **43 death causes** and the
**9 mob rules** are unchanged; **model keys stay 159** but index 89 changed
`golem_boss_awake` -> `stone_knight` (the old string is gone from the image).
The multiplayer command table dropped `/realm` (**13 -> 12** entries). New
name override: `cloud_jelly` when `byte [record+0x34D] != 0` (not a new mob
kind). The mob record grew **`0x320` -> `0x360`** and its fields were
**reordered, not uniformly shifted** (kind `+0x318` -> `+0x356`, position
`+0x198` -> `+0x1D0`, ...); do not apply one delta. `client+0x400` container
base, the realm discriminant (`+0x8570` has no literal reference in 2001) and
the mob destructor/NPC constructor remain **unverified**. Full tables and
offsets: [`docs/builds/2001/entities.md`](../../builds/2001/entities.md).

## Summon names

**1602 status: the 1207 36-entry summon completion table and `/summon` command
are gone.** The 1602 client has no built-in `/summon` arm, completion table or
local spawn handler; the 27 mob-kind names are still recoverable from the
kind-name getter and concatenated name pool. The new clientside `summon-1602`
mod intercepts `.s <mob>` (and `/summon <mob>` after `slash-prefix` rewrites
it) for those 27 known 1602 mob kinds `0..26` and decimal ids `0..26`,
spawning through `0x140CD6670` and sending the `SUMMON_SYNC` ping. Anything
else, notably `.s item ...`, falls through to the proxy's summon-item mirror.
The 1602 names are:

<!-- ENTITY-TABLE:summon1602 -->
```text
0 sneak_bomb
1 sneak_stone
2 sneak_redshell
3 sneak_greenshell
4 jelly
5 fire_jelly
6 water_jelly
7 gold_jelly
8 sneak sneak_chest
9 ghost
10 lava_monster
11 skull
12 fire_bat
13 potted_bitebloom
14 bitebloom
15 potling
16 angler
17 angler_pup
18 flying_fish
19 peeper
20 bounder
21 thornback
22 lurker
23 spiderling
24 gazer
25 bat
26 paintling
```

There is no snowman, frog, villager or trader entry in this 1602 mob-kind
enum. `snowman` exists separately as model key 11 and in the snowfolk system
(see the 1602 mobs section).

The following 1207 decode is preserved as historical:

The 36 `(pointer, length)` pairs at file offset `0x1f342b0` (VA `0x141f366b0`)
decode to these strings, in table order. Code at `0x1400668d7` passes the first
35 entries to a formatting helper; a duplicate 36-entry table is copied at
`0x1411e36ef` for completion. The last entry, `item`, has a separate item path;
it is not evidence of a 36th creature type. The list does not establish that
every name spawns successfully under all circumstances.

<!-- ENTITY-TABLE:summon -->
```text
pig skeleton red_skeleton goblin mage trader frog snowman
sneak sneak_chest sneak_stone sneak_bomb sneak_greenshell sneak_redshell
jelly fire_jelly water_jelly gold_jelly ghost lava_monster skull fire_bat bat
pot_snapper snapper potling angler angler_pup flying_fish peeper bounder
thornback spiderling gazer lurker item
```

The 1207 `.s <id>` client hook mapped numeric ids as follows: `0`-`25`
were the client mob-kind values (`0 sneak_bomb` ... `25 bat`), then
`26 pig`, `27 skeleton`, `28 red_skeleton`, `29 goblin`, `30 mage`,
`31 trader`, `32 frog`, `33 snowman`, `34 sneak_chest`. That mapping is
historical; 1602's `summon-1602` accepts only `0..26` from the table above.

## Client mob-kind values

### 1602 current build

The 1602 mob-kind name getter is `0x140C79D10`: it reads the kind byte at
`record+0x318` (special-casing kind 8 with `[record+0xA8] != 0` as
`sneak_chest`) and dispatches through a 27-entry jump table at
`0x14258EDDC` (kinds `0..26`). Kinds `15..24` and `26` use length/pointer
arrays at `0x1425ADB48`/`0x1425ADB58`; kind `25` (`bat`) is a separate
direct arm at `0x140C79E46`. The 1602 spawn routine `0x140CD6670` takes the
kind in `r8d`, stores its low byte at `record+0x318`, and pushes the new
`0x320`-byte record into the mob Vec at `client+0x400` (cap/ptr/len
`client+0x410/+0x418/+0x420`). There is no upper-bound check for kinds above
26, but the name getter's jump table has no valid entries past 26.

The 1602 kind values are the table under "Summon names" above
(`0 sneak_bomb` ... `26 paintling`).

### 1207 historical parser

The following are **internal 1207 client spawn-parser values**, not completion
table positions, live instance IDs, or proven network/save IDs. The 1207
`/summon` path called the name matcher at `0x140ef8af0`, rejected `0xff` from
that matcher, and passed a successful result to the spawn routine at
`0x140f6cf40`. That routine passed the value to a constructor at
`0x140f1bc60`, which stored its low byte at output offset `+0x2d8`
(`0x140f1bffc`).

The mappings below were checked by emulating the 1207 matcher's machine code
with synthetic, already-lowercased ASCII inputs and an isolated stack. They
cover only the 1207 completion names, not every name the parser may accept:

<!-- ENTITY-KIND-PARSER -->
```text
0 sneak_bomb
1 sneak_stone
2 sneak_redshell
3 sneak_greenshell
4 jelly
5 fire_jelly
6 water_jelly
7 gold_jelly
8 sneak sneak_chest
9 ghost
10 lava_monster
11 skull
12 fire_bat
13 pot_snapper
14 snapper
15 potling
16 angler
17 angler_pup
18 flying_fish
19 peeper
20 bounder
21 thornback
22 lurker
23 spiderling
24 gazer
25 bat
```

The parser returns `0xff` for `pig`, `skeleton`, `red_skeleton`, `goblin`,
`mage`, `trader`, `frog`, `snowman` and `item`; that is **not** proof that
`/summon` rejects them, because its handler has separate paths. `sneak` and
`sneak_chest` share a parser value, but that alone does not establish identical
spawned state. The additional strings `keg`, `rooted_snapper`,
`ground_snapper` and `eye` produce values 0, 14, 14 and 24 respectively in this
parser; their complete spawn semantics have not been established.

### Separate summon branch

There is also a **different** summon branch for another set of creatures. Its
post-lowercase string matcher at `0x14006687c` reaches `0x140066a9d` with the
following low-byte codes, then the handler passes its code to a different spawn
routine, `0x140f38d60` (`0x140066bfe`–`0x140066c00`). That routine contains a
store of the input byte into a record at `+0x2a9` (`0x140f392e0`). These codes
are not interchangeable with the `+0x2d8` mob-kind values above: for example,
`pig` here and `sneak_greenshell` above both produce 3 on different paths.

<!-- ENTITY-LEGACY-KIND-PARSER -->
```text
3 pig
4 skeleton red_skeleton
5 goblin
6 mage goblin_mage
```

These six names were independently checked by bounded emulation starting after
the branch's lowercase helper. For this branch, `jelly`, `trader` and `nonsense`
reach its failure path; that is **not** proof that `/summon` rejects them, since
other branches are tested separately. A shared code does not establish
identical spawned state. Other names and branches are not exhaustively traced.
These are internal client values, not proven wire IDs, save IDs, or instance IDs.

## Death-cause variants

In 1602 the table is 43 `(pointer, length)` pairs at file offset `0x255e4d0`
(VA `0x14255fcd0`), referenced from `0x140b47018` in function `0x140b47010`.
The 1207 table had 42 pairs at file offset `0x1fb1b10` (VA `0x141fb3f10`),
associated with the enum name `DeathCause` at
`0x140caf7b8`–`0x140caf7da`; that enum-name address has not been re-checked
in 1602. These are cause labels, **not a list of mobs**: some refer to
environmental or other causes.

`dwarf` was added at index 3 (after `red_skeleton`); no entry was removed, so
every 1207 index at or above 3 is shifted by +1 in 1602 (`goblin` 3 -> 4,
`goblin_mage` 4 -> 5, ... `bat` 40 -> 41, `unknown` 41 -> 42).

The 1207 emulation finding is historical: independent isolated emulation of
the label matcher at `0x140cb1000` produced a two-byte result beginning with
zero and a second byte equal to each label's **zero-based position**
(0 through 41), an internal death-cause label value rather than a mob type ID.
The sampled inputs `""`, `PIG`, and `not_a_cause` all produced 41, also
returned for `unknown`, because the matcher did not lowercase those inputs.
The matcher was not re-emulated for 1602, so the index-to-value mapping above
is inferred from table order only. These tests do not establish the wire or
save encoding.

<!-- ENTITY-TABLE:death_cause -->
```text
pig skeleton red_skeleton dwarf goblin goblin_mage boomkeg bumper spikeback shellback
jelly fire_jelly water_jelly mimic ghost lava_monster skull fire_bat pot_snapper
snapper angler flying_fish peeper bounder thornback spiderling lurker gazer
stone_guardian projectile fall void fire lava drowning poison cactus spikes
lightning explosion water_curse bat unknown
```

## Model-related keys

In 1602 the table is 159 `(pointer, length)` pairs at file offset `0x25a5758`
(VA `0x1425a6f58`), referenced at `0x140d1c406` inside function
`0x140d1c2b0`–`0x140d442c9`. The 1207 table had 161 pairs at file offset
`0x21bb878` (VA `0x1421bdc78`), referenced at `0x140faeb39`; the consumer has
not been fully traced in either build. Each 1602 name also matches a `.bbmodel`
filename in the installed asset tree (all 159 checked), but file presence
alone does not prove that a model is loaded or used for a particular creature.
The list mixes players, animals, props, equipment and other assets, and is not
an entity roster. Model files themselves are not included here.

Relative to 1207, 7 keys were added and 9 removed (161 - 9 + 7 = 159):

- Added: `horse` (index 2), `deer` (3), `crusher` (32), `copper_pipe` (33),
  `stone_furnace` (35), `held_fishing_rod` (60), `fishing_bobber` (61).
- Removed: `firefly`, `candle`, `genie_bottle`, `genie_bottle_glass`,
  `boss_door`, `keg`, `bumper`, `burr`, `wreath`.

These are model-key-table changes, not proof that the concepts were deleted:
several removed names still occur as unrelated strings elsewhere in 1602
(`keg`, `burr`, `bumper`, `genie_bottle`, `boss_door`, `candle`, `firefly`),
and `bumper` is still a death cause. `horse` and `deer` are creature models;
`crusher`, `copper_pipe` and `stone_furnace` are block/prop models; the
fishing keys belong to new fishing content (see the 1602 mobs section).

<!-- ENTITY-TABLE:model_keys -->
```text
player pig horse deer bird bird_blue bird_pecker frog frog_moss frog_pond
frog_tongue snowman villager_1 villager_2 villager_3 villager_4 villager_5
ghost_cage wizard goblin goblin_mage goblin_trader tool_rack armor_stand statue
ingot planter plant_skybell plant_wheat_0 plant_wheat_1 plant_wheat_2 plant_dead
crusher copper_pipe furnace stone_furnace cushion trophy_gold trophy_silver
trophy_copper book_brown book_blue bottle_ghost bottle_lava skeleton
skeleton_red mob_wings backpack backpack_block quiver quiver_side armor_leather
armor_iron held_bow arrow held_axe held_pickaxe held_shovel held_hoe
held_sword held_fishing_rod fishing_bobber cosmetic_santa_hat cosmetic_antlers
cosmetic_jumper cosmetic_elf_boots cosmetic_wizard_hat christmas_tree
christmas_tree_lights_0 christmas_tree_lights_1 christmas_tree_lights_2
christmas_tree_lights_3 christmas_tree_lights_off cosmetic_snowman_hat
cosmetic_snowman_scarf cosmetic_snow_head cosmetic_snow_body cosmetic_snow_boots
held_candy_cane armor_speed crate crate_small present_red present_green shield
hero_shield chest chest_gold golem_boss golem_boss_awake golem_boss_red
red_metal_block genie_chest campfire minecart bone_cage jellyfish_blue
jellyfish_orange jellyfish_green fish_tiny_silver fish_tiny_coral fish_big_olive
fish_big_blue fish_bone crab cape lantern mushroom workbench anvil snow_layer
ash_layer lily_pad lily_flower giant_lily_pad coin_2x2 coin_2x3 coin_3x3
pebble_2x2 pebble_2x3 pebble_3x3 pickup_heart pickup_star door door_r
spike_shell green_shell armor_shell_red armor_shell_green slime mimic ghost
snapper potling angler angler_pup flying_fish peeper bounder thornback
spiderling lurker gazer blue_mushroom bed_foot bed_head giant_mushroom
purple_mushroom giant_purple_mushroom green_mushroom giant_green_mushroom
sporecap grave small_grave large_grave cross_grave broken_grave wind_chime
lantern_off
```

For example, `red_skeleton` and `skeleton_red`, or `mage` and `goblin_mage`,
appear in different tables. We have not established that either pair is an
alias. A matching string across tables is likewise not proof of shared runtime
identity. Other model keys and creature names may exist outside these tables.

## `MobRules` field names

In 1602 the nine fields are at file offset `0x2531470` (VA `0x142532c70`),
referenced from `0x140914168` and `0x1409141a8` in functions `0x140914160` /
`0x1409141a0`; the order and names are unchanged from 1207. The 1207 table was
at file offset `0x1fa2860` (VA `0x141fa4c60`) and was passed with the type name
`MobRules` at `0x140ab2578`–`0x140ab259a` (that type-name address was not
re-checked in 1602):

<!-- ENTITY-TABLE:mob_rules -->
```text
only hostile_pigs pose winged quiet_arrival solitary reverse_walkers
sunlit_hoppers big_jelly
```

These names do not establish field types, default values, which world types use
them, or their actual effects. Those remain separate questions for runtime and
code-path verification.

## Mobs and entities observed in 1602

Static evidence only; no behaviour was verified. `model key` and `death cause`
refer to the tables above.

| Name | Evidence in 1602 | Model key | Death cause | Assessment |
|---|---|---|---|---|
| `dwarf` | death cause index 3; `src/models/dwarf.rs`; `dwarf_talk_1..5` sounds | none found | index 3 | **new**; model UNKNOWN (no `dwarf.bbmodel`; built from parts) |
| `horse` | model key index 2; `horse.bbmodel`; `src/horse.rs`; `horse_*` sounds | index 2 | not listed | **new** |
| `deer` | model key index 3; `deer.bbmodel`; `src/deer.rs`; `deer_*` sounds | index 3 | not listed | **new** |
| `deer_doe`, `deer_buck` | name pools at VA `0x14268631c` and near `0x14259fc85` | - | not listed | variant names; no separate model files |
| `mawkin` | `src/mawkin.rs`; `mob/mawkin_fur`; `cuddly_snarl`, `cuddly_chew` strings | none found | not listed | entity module; model UNKNOWN |
| `paintling` | `src/dimmobs/paintling.rs`; 1602 mob kind **26** | none found | not listed | 1602 mob kind; dimension mob; live behaviour unverified |
| `kin` | `src/dimmobs/kin.rs` | none found | not listed | dimension mob; not in the 1602 0..26 mob-kind enum; status UNKNOWN |
| `snowfolk` / `snowman` | `src/snowfolk.rs` source-path records; snow sounds; `snowman.bbmodel`; `snowmen`/`snowman_rooms` progress fields; 0x90-byte shopkeeper records in client vector `+0x10A58`/`+0x10A60`/`+0x10A68` (kind `+0x8C`, variant `+0x8D`, position `+0x78`, yaw `+0x84`, state `+0x88`); record helper `0x1400DAD00`; 0x2F0-byte visible NPC actors in `+0x130F8`/`+0x13100`/`+0x13108` (live `+0x190`, position `+0x194`/`+0x1EC`, home `+0x218`, walk `+0x2DC`, kind `+0x2E2`); actor constructor `0x140B85350` | `snowman` (index 11) | not listed | separate snowfolk/NPC system, **not** a 1602 mob kind; the 1207 snowman was mob kind 33 |
| `crusher` | model key 32; `crusher.bbmodel`; block token `crusher` | index 32 | not listed | block/prop model |
| `copper_pipe` | model key 33; `copper_pipe.bbmodel`; block token | index 33 | not listed | block model |
| `stone_furnace` | model key 35; `stone_furnace.bbmodel` | index 35 | not listed | block model |
| `held_fishing_rod`, `fishing_bobber` | model keys 60/61; `src/fishing.rs`; `assets/fishing/` | indices 60/61 | not listed | new fishing content |

1602 snowmen are not monster mobs: shopkeepers are 0x90-byte snowfolk
records in the client vector at `client+0x10A58` (cap/ptr/len
`+0x10A58/+0x10A60/+0x10A68`). Fields observed live: `+0x78` position (three
floats), `+0x84` yaw, `+0x88` state (0 for snowmen), `+0x8C` kind (`1` =
Snowman Shopkeeper; `2` = Frog Shopkeeper; `3` = Goblin Trader), `+0x8D`
variant, `+0x70` position hash, and three Vecs at `+0x18`/`+0x30`/`+0x48`
(room points / trade items). `0x1400DAD00(client, &pos)` appends a record
(goblin kind 3, variant 5 by default) and grows the vector via `0x140B182A0`.

The visible NPC actors are separate 0x2F0-byte records in the vector at
`client+0x130F8` (cap/ptr/len `+0x130F8/+0x13100/+0x13108`). The actor
constructor `0x140B85350` appends one; live fields include `+0x190` live flag,
`+0x194` position, `+0x1EC` moving position, `+0x218` home position,
`+0x2DC` walk flag and `+0x2E2` actor kind (`0` = snowman model; `1..5` =
walking dwarf/villager actors; `6`/`7` = wizard cat actors). A snowman actor
with kind `0` and walk flag `1` wanders using the snowman-villager AI. The
Hub snowman spawn/immunity/right-click stubs that use this actor are
server-owned mods in `znw_pb-server/mods/hub_snowman` (see its README for the
addresses and the `0x14262E5F3` startup-panic lesson); other actor kinds are
unaffected.

A model key, death-cause label or source-module string is not proof that an
entity is spawnable, has a stable ID, or behaves as its name suggests. The
`dwarf`, `mawkin`, `paintling` and `kin` models and the newness of `snowfolk`
remain UNKNOWN.

The checker scripts in this repository are pinned to the 1602 build (SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`, 1602 table
offsets and counts) and reproduce the tables above:
`_re/entity_catalog.py --check` verifies `summon1602` (27 kinds / 28 names),
`death_cause` (43), `model_keys` (159) and `mob_rules` (9) against this
document; `_re/entity_kinds.py --check` (optional Python `unicorn`) emulates
the 1602 mob-kind getter `0x140C79D10` on synthetic records, including the
kind-8 `sneak_chest` variant, and does not start or attach to the game. Neither
script accesses or modifies saves, clients, assets or services. The 1207
parser/legacy blocks above remain historical notes and are not re-emulated.

# Creature and entity names

This is an **incomplete, static** catalogue for installed build `2026121207`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
No creature spawning, combat, multiplayer behaviour or visual appearance was
verified in the game. The tables below are different namespaces: table order
alone does not establish a mob type ID, and a similar name in another list is
not proof of an alias or relationship.

## Summon completion names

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

The `.s <id>` client hook maps numeric ids as follows: `0`-`25` are the
client mob-kind values in the next section (`0 sneak_bomb` ... `25 bat`), then
`26 pig`, `27 skeleton`, `28 red_skeleton`, `29 goblin`, `30 mage`, `31 trader`,
`32 frog`, `33 snowman`, `34 sneak_chest`. Names still work too, and `item` is
not a mob id (use `.g`/`.d` for items).

## Client mob-kind values

The following are **internal 1207 client spawn-parser values**, not completion
table positions, live instance IDs, or proven network/save IDs. The `/summon`
path calls the name matcher at `0x140ef8af0`, rejects `0xff` from that matcher,
and passes a successful result to the spawn routine at `0x140f6cf40`. That
routine passes the value to a constructor at `0x140f1bc60`; the constructor
contains a store of its low byte at output offset `+0x2d8`
(`0x140f1bffc`). The parser and constructor use have been traced statically;
actual game execution and serialization remain unverified.

The mappings below were checked by emulating the matcher's machine code with
synthetic, already-lowercased ASCII inputs and an isolated stack, beginning
after its lowercase helper and stopping before cleanup. They cover only the
36 completion names above, not every name the parser may accept:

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

The 42 `(pointer, length)` pairs at file offset `0x1fb1b10` (VA
`0x141fb3f10`) are associated with the enum name `DeathCause` at
`0x140caf7b8`–`0x140caf7da`. These are cause labels, **not a list of mobs**:
some refer to environmental or other causes. Independent isolated emulation of
the label matcher at `0x140cb1000` produced a two-byte result beginning with
zero and a second byte equal to each label's **zero-based position** below
(0 through 41). This is an internal death-cause label value, not a mob type ID.
The sampled inputs `""`, `PIG`, and `not_a_cause` all produced 41, the value
also returned for `unknown`; the matcher did not lowercase these test inputs.
These tests do not establish the wire or save encoding.

<!-- ENTITY-TABLE:death_cause -->
```text
pig skeleton red_skeleton goblin goblin_mage boomkeg bumper spikeback shellback
jelly fire_jelly water_jelly mimic ghost lava_monster skull fire_bat pot_snapper
snapper angler flying_fish peeper bounder thornback spiderling lurker gazer
stone_guardian projectile fall void fire lava drowning poison cactus spikes
lightning explosion water_curse bat unknown
```

## Model-related keys

The 161 `(pointer, length)` pairs at file offset `0x21bb878` (VA
`0x1421bdc78`) contain the names below. The table is referenced at `0x140faeb39`;
its consumer has not been fully traced. Each name also matches a `.bbmodel`
filename in the locally inspected asset tree, but file presence alone does not
prove that a model is loaded or used for a particular creature. The list mixes
players, animals, props, equipment and other assets, and is not an entity roster.
Model files themselves are not included here.

<!-- ENTITY-TABLE:model_keys -->
```text
player pig bird bird_blue bird_pecker frog frog_moss frog_pond firefly frog_tongue
snowman villager_1 villager_2 villager_3 villager_4 villager_5 ghost_cage wizard
goblin goblin_mage goblin_trader tool_rack armor_stand statue ingot candle planter
plant_skybell plant_wheat_0 plant_wheat_1 plant_wheat_2 plant_dead furnace cushion
trophy_gold trophy_silver trophy_copper book_brown book_blue genie_bottle
genie_bottle_glass bottle_ghost bottle_lava skeleton skeleton_red mob_wings backpack
backpack_block quiver quiver_side armor_leather armor_iron held_bow arrow held_axe
held_pickaxe held_shovel held_hoe held_sword cosmetic_santa_hat cosmetic_antlers
cosmetic_jumper cosmetic_elf_boots cosmetic_wizard_hat christmas_tree
christmas_tree_lights_0 christmas_tree_lights_1 christmas_tree_lights_2
christmas_tree_lights_3 christmas_tree_lights_off cosmetic_snowman_hat
cosmetic_snowman_scarf cosmetic_snow_head cosmetic_snow_body cosmetic_snow_boots
held_candy_cane armor_speed crate crate_small present_red present_green shield
hero_shield chest chest_gold golem_boss golem_boss_awake golem_boss_red boss_door
red_metal_block genie_chest campfire minecart bone_cage jellyfish_blue
jellyfish_orange jellyfish_green fish_tiny_silver fish_tiny_coral fish_big_olive
fish_big_blue fish_bone crab cape lantern mushroom workbench anvil snow_layer
ash_layer lily_pad lily_flower giant_lily_pad coin_2x2 coin_2x3 coin_3x3 pebble_2x2
pebble_2x3 pebble_3x3 pickup_heart pickup_star door door_r keg bumper burr
spike_shell green_shell armor_shell_red armor_shell_green slime mimic ghost snapper
potling angler angler_pup flying_fish peeper bounder thornback spiderling lurker
gazer blue_mushroom bed_foot bed_head giant_mushroom purple_mushroom
giant_purple_mushroom green_mushroom giant_green_mushroom sporecap grave small_grave
large_grave cross_grave broken_grave wreath wind_chime lantern_off
```

For example, `red_skeleton` and `skeleton_red`, or `mage` and `goblin_mage`,
appear in different tables. We have not established that either pair is an
alias. A matching string across tables is likewise not proof of shared runtime
identity. Other model keys and creature names may exist outside these tables.

## `MobRules` field names

The nine fields at file offset `0x1fa2860` (VA `0x141fa4c60`) are passed with
the type name `MobRules` at `0x140ab2578`–`0x140ab259a`:

<!-- ENTITY-TABLE:mob_rules -->
```text
only hostile_pigs pose winged quiet_arrival solitary reverse_walkers
sunlit_hoppers big_jelly
```

These names do not establish field types, default values, which world types use
them, or their actual effects. Those remain separate questions for runtime and
code-path verification.

To reproduce the string-table check using the exact installed build, run
`python _re/entity_catalog.py --check`. This reads the executable and this
document; it does not access or modify saves, clients, assets or services.
For the bounded machine-code checks, run `python _re/entity_kinds.py --check`
with the optional Python `unicorn` package. It uses synthetic inputs, does not
start or attach to the game, and verifies all 42 death-cause outputs as well as
the two documented spawn-branch tables.

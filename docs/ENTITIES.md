# Creature and entity names

This is an **incomplete, static** catalogue for installed build `2026121207`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
No creature spawning, combat, multiplayer behaviour or visual appearance was
verified at runtime. The lists below are different namespaces: their order is
not a proven numeric type ID, and a similar name in another list is not proof
of an alias or relationship.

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

## Death-cause variants

The 42 `(pointer, length)` pairs at file offset `0x1fb1b10` (VA
`0x141fb3f10`) are associated with the enum name `DeathCause` at
`0x140caf7b8`–`0x140caf7da`. These are cause labels, **not a list of mobs**:
some refer to environmental or other causes. Discriminant values are unknown.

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

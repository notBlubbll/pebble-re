# Pebble 2026121207 - monsters and entities: static catalog

Binary under analysis (read-only):

- `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
- SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610` (matches the pinned hash)
- size 40,893,440 bytes, PE x86-64, image base `0x140000000`
- `.rdata`: RVA `0x1f19000`, raw `0x1f16c00` -> **VA = file offset + `0x140002400`**
- `.text`: RVA `0x1000`, raw `0x400` -> **VA = file offset + `0x140000c00`**

Method: static only. Python 3.14 + `pefile` for section mapping and table decoding, Capstone 5.0.7 for instruction checks, and the headless Binary Ninja 5.3 session (`bn` MCP tools) for xrefs and HLIL. No client was attached, no service was contacted, no file in the repository was modified. The installed asset tree was only listed/read.

## Executive summary

- Four bounded string tables carry the entity naming:
  - **T1** - 36 names at file `0x1f342b0` (VA `0x141f366b0`); entries 0-34 are mob names, entry 35 is `item`. A byte-identical copy is at file `0x22185c8`.
  - **T2** - 42 names at file `0x1fb1b10` (VA `0x141fb3f10`), the variant list of the enum named **`DeathCause`**.
  - **T3** - 161 names at file `0x21bb878` (VA `0x1421bdc78`), render/model keys (all 161 have a matching `<name>.bbmodel` in the pinned install).
  - **T4** - 9 field names at file `0x1fa2860` (VA `0x141fa4c60`) belonging to the struct **`MobRules`**.
- **10 `mon:` keys** are materialised as ten `&str` slices in code at `0x1402e3e66`..`0x1402e3f68` (107 bytes total, exactly the size of the pool).
- **No numeric mob-type IDs were found.** There is no `MobKind`/`MobType` enum in the binary, no integer array parallel to any mob-name table, and the runtime mob record is addressed by a live-vector index (`0x2e0`-byte records, count at `[world+0x95a8]`). Identity is compared as strings (e.g. `goblin`, `red_skeleton`, `goblin_mage`, `skeleton`, `mage` in the `/summon` handler).
- The name spaces are layered and inconsistent: `red_skeleton` (T1/T2) vs `skeleton_red` (T3), `mage`/`trader` (T1) vs `goblin_mage`/`goblin_trader` (T3), `sneak_bomb` (T1) vs `boomkeg` (T2) vs `keg` (T3). These are naming layers, not proven aliases.
- Bounded does not mean complete: T3 is one of several model arrays, and names such as `golem_boss_idol` exist in the binary outside T3. The full set of spawnable entities is not provably enumerable from these tables.

## 1. Evidence map

| artifact | file offset | VA | entries | boundary evidence |
|---|---|---|---|---|
| T1 mob names | `0x1f342b0` | `0x141f366b0` | 36 | 36 x 16 = `0x240`; next literal pool begins at `0x1f344f0` |
| T1 duplicate | `0x22185c8` | `0x14221a9c8` | 36 | same 36 entries, byte-identical names |
| T2 `DeathCause` | `0x1fb1b10` | `0x141fb3f10` | 42 | 42 x 16 = `0x2a0`; next pool at `0x1fb1db0` |
| T2 enum name | `0x1fb19d0` | `0x141fb3dd0` | - | ASCII `DeathCause` immediately followed by variant 0 `pig` |
| T3 model keys | `0x21bb878` | `0x1421bdc78` | 161 | 161 x 16 = `0xA10`; next pool at `0x21bc288` = VA `0x1421be688` |
| T4 `MobRules` fields | `0x1fa2860` | `0x141fa4c60` | 9 | code passes (ptr, 9) with type name `MobRules` |
| T4 struct name | `0x1fa2800` | `0x141fa4c00` | 8 chars | `MobRules` followed by the 9 field names |
| mon: pool | `0x1f42608` | `0x141f44a08` | 10 keys | 107 bytes = sum of the 10 lengths; pool ends at `0x1f42673` |

## 2. T1 - summon/mob name list (35 mobs + `item`)

Table at file `0x1f342b0` (VA `0x141f366b0`), 36 `(ptr,len)` fat pointers. Every string address and length below was read from that table (exact, not guessed):

| # | name | string VA | len |
|---|---|---|---|
| 0 | `pig` | `0x141f345c6` | 3 |
| 1 | `skeleton` | `0x141f345c9` | 8 |
| 2 | `red_skeleton` | `0x141f317b0` | 12 |
| 3 | `goblin` | `0x141f33de7` | 6 |
| 4 | `mage` | `0x141f3656b` | 4 |
| 5 | `trader` | `0x141f3179f` | 6 |
| 6 | `frog` | `0x141f317ac` | 4 |
| 7 | `snowman` | `0x141f317a5` | 7 |
| 8 | `sneak` | `0x141f3650b` | 5 |
| 9 | `sneak_chest` | `0x141f36500` | 11 |
| 10 | `sneak_stone` | `0x141f365d8` | 11 |
| 11 | `sneak_bomb` | `0x141f365e3` | 10 |
| 12 | `sneak_greenshell` | `0x141f365ed` | 16 |
| 13 | `sneak_redshell` | `0x141f365fd` | 14 |
| 14 | `jelly` | `0x141f3660b` | 5 |
| 15 | `fire_jelly` | `0x141f36610` | 10 |
| 16 | `water_jelly` | `0x141f3661a` | 11 |
| 17 | `gold_jelly` | `0x141f36625` | 10 |
| 18 | `ghost` | `0x141f3662f` | 5 |
| 19 | `lava_monster` | `0x141f36634` | 12 |
| 20 | `skull` | `0x141f36378` | 5 |
| 21 | `fire_bat` | `0x141f36640` | 8 |
| 22 | `bat` | `0x141f36648` | 3 |
| 23 | `pot_snapper` | `0x141f3664b` | 11 |
| 24 | `snapper` | `0x141f36656` | 7 |
| 25 | `potling` | `0x141f3665d` | 7 |
| 26 | `angler` | `0x141f36664` | 6 |
| 27 | `angler_pup` | `0x141f3666a` | 10 |
| 28 | `flying_fish` | `0x141f36674` | 11 |
| 29 | `peeper` | `0x141f3667f` | 6 |
| 30 | `bounder` | `0x141f36685` | 7 |
| 31 | `thornback` | `0x141f3668c` | 9 |
| 32 | `spiderling` | `0x141f36695` | 10 |
| 33 | `gazer` | `0x141f3669f` | 5 |
| 34 | `lurker` | `0x141f366a4` | 6 |
| 35 | `item` | `0x141f31793` | 4 |

Evidence for the `35 + item` split:

- In the `/summon` handler, HLIL at `0x1400668d7` loads the table and calls `0x140df5120(out, 0x141f366b0, 0x23, 0x141f368f0, 1)`. `0x23` = 35 names; `0x141f368f0` is a **1-byte `|` separator** (`7c 13 c2 a7 ...` at file `0x1f344f0`), so this call formats the 35 mob names joined by `|`. `item` (entry 35) is excluded and is handled by the separate `/summon item` path.
- The tab-completion path at `0x1411e36ef` loads the duplicate table, then `0x1411e36e4..0x1411e3704` allocates `0x240` bytes (36 x 16), memcpys the whole table, and stores `len = 0x24` (36). So the completion list does include `item`.
- Help text at file `0x215588f` says verbatim: `/summon <mob> [x y z]spawn a mob: press Tab after it for the names (potling, angler, gazer, lurker...)`.
- The confirmation format is at file `0x1f341a0`: `Summoned a %s (#%d).` (the `#%d` is the runtime mob index, not a type id - see section 10).

The table order is exact, but is not proven to be a persisted/wire type id. It is a display/completion list.

## 3. T2 - `DeathCause` enum variant list (42)

Table at file `0x1fb1b10` (VA `0x141fb3f10`). The enum name is stored immediately before variant 0: file `0x1fb19d0` reads `DeathCausepigskeletonred_skeletongoblingoblin_mageboomkeg...`, i.e. `DeathCause` (10 bytes) then `pig`.

| # | name | string VA | len |
|---|---|---|---|
| 0 | `pig` | `0x141fb3dda` | 3 |
| 1 | `skeleton` | `0x141fb3ddd` | 8 |
| 2 | `red_skeleton` | `0x141fb3de5` | 12 |
| 3 | `goblin` | `0x141fb3df1` | 6 |
| 4 | `goblin_mage` | `0x141fb3df7` | 11 |
| 5 | `boomkeg` | `0x141fb3e02` | 7 |
| 6 | `bumper` | `0x141fb3e09` | 6 |
| 7 | `spikeback` | `0x141fb3e0f` | 9 |
| 8 | `shellback` | `0x141fb3e18` | 9 |
| 9 | `jelly` | `0x141fb36d0` | 5 |
| 10 | `fire_jelly` | `0x141fb3e21` | 10 |
| 11 | `water_jelly` | `0x141fb3e2b` | 11 |
| 12 | `mimic` | `0x141fb3e36` | 5 |
| 13 | `ghost` | `0x141fb3e3b` | 5 |
| 14 | `lava_monster` | `0x141fb3e40` | 12 |
| 15 | `skull` | `0x141fb3e4c` | 5 |
| 16 | `fire_bat` | `0x141fb3e51` | 8 |
| 17 | `pot_snapper` | `0x141fb3e59` | 11 |
| 18 | `snapper` | `0x141fb3e64` | 7 |
| 19 | `angler` | `0x141fb3e6b` | 6 |
| 20 | `flying_fish` | `0x141fb3e71` | 11 |
| 21 | `peeper` | `0x141fb3e7c` | 6 |
| 22 | `bounder` | `0x141fb3e82` | 7 |
| 23 | `thornback` | `0x141fb3e89` | 9 |
| 24 | `spiderling` | `0x141fb3e92` | 10 |
| 25 | `lurker` | `0x141fb3e9c` | 6 |
| 26 | `gazer` | `0x141fb3ea2` | 5 |
| 27 | `stone_guardian` | `0x141fb3ea7` | 14 |
| 28 | `projectile` | `0x141fb3eb5` | 10 |
| 29 | `fall` | `0x141fb3ebf` | 4 |
| 30 | `void` | `0x141fb3ec3` | 4 |
| 31 | `fire` | `0x141fb3ec7` | 4 |
| 32 | `lava` | `0x141fb3ecb` | 4 |
| 33 | `drowning` | `0x141fb3ecf` | 8 |
| 34 | `poison` | `0x141fb3ed7` | 6 |
| 35 | `cactus` | `0x141fb3edd` | 6 |
| 36 | `spikes` | `0x141fb3ee3` | 6 |
| 37 | `lightning` | `0x141fb3ee9` | 9 |
| 38 | `explosion` | `0x141fb3ef2` | 9 |
| 39 | `water_curse` | `0x141fb3efb` | 11 |
| 40 | `bat` | `0x141fb3f06` | 3 |
| 41 | `unknown` | `0x141fb3f09` | 7 |

Evidence of use: at `0x140caf7b8` the code loads the table, `0x2a` (42) and the pair `0x141fb3dd0`/`0xa` ("DeathCause", 10) and calls `0x1406d8dd0`, an enum-error/format helper (it branches on tag bytes `0xc`, `0xd`, `0x15` and builds "unknown variant" style messages). This proves the enum name and the variant list; it does **not** expose discriminant values.

## 4. T3 - render/model keys (161)

Table at file `0x21bb878` (VA `0x1421bdc78`), 161 `(ptr,len)` fat pointers, exactly `0xA10` bytes. Code at `0x140faeb39` loads its address into `rdx`, then `0x140faeb40` loads the following pool (`0x1421be688`, starting `spikes...`) into `r8`, and calls `0x14040af60`. The consumer's exact semantics were not fully reversed, but the data is unambiguous.

All 161 names (index order; full list):

```
0 player | 1 pig | 2 bird | 3 bird_blue | 4 bird_pecker | 5 frog
6 frog_moss | 7 frog_pond | 8 firefly | 9 frog_tongue | 10 snowman | 11 villager_1
12 villager_2 | 13 villager_3 | 14 villager_4 | 15 villager_5 | 16 ghost_cage | 17 wizard
18 goblin | 19 goblin_mage | 20 goblin_trader | 21 tool_rack | 22 armor_stand | 23 statue
24 ingot | 25 candle | 26 planter | 27 plant_skybell | 28 plant_wheat_0 | 29 plant_wheat_1
30 plant_wheat_2 | 31 plant_dead | 32 furnace | 33 cushion | 34 trophy_gold | 35 trophy_silver
36 trophy_copper | 37 book_brown | 38 book_blue | 39 genie_bottle | 40 genie_bottle_glass | 41 bottle_ghost
42 bottle_lava | 43 skeleton | 44 skeleton_red | 45 mob_wings | 46 backpack | 47 backpack_block
48 quiver | 49 quiver_side | 50 armor_leather | 51 armor_iron | 52 held_bow | 53 arrow
54 held_axe | 55 held_pickaxe | 56 held_shovel | 57 held_hoe | 58 held_sword | 59 cosmetic_santa_hat
60 cosmetic_antlers | 61 cosmetic_jumper | 62 cosmetic_elf_boots | 63 cosmetic_wizard_hat | 64 christmas_tree | 65 christmas_tree_lights_0
66 christmas_tree_lights_1 | 67 christmas_tree_lights_2 | 68 christmas_tree_lights_3 | 69 christmas_tree_lights_off | 70 cosmetic_snowman_hat | 71 cosmetic_snowman_scarf
72 cosmetic_snow_head | 73 cosmetic_snow_body | 74 cosmetic_snow_boots | 75 held_candy_cane | 76 armor_speed | 77 crate
78 crate_small | 79 present_red | 80 present_green | 81 shield | 82 hero_shield | 83 chest
84 chest_gold | 85 golem_boss | 86 golem_boss_awake | 87 golem_boss_red | 88 boss_door | 89 red_metal_block
90 genie_chest | 91 campfire | 92 minecart | 93 bone_cage | 94 jellyfish_blue | 95 jellyfish_orange
96 jellyfish_green | 97 fish_tiny_silver | 98 fish_tiny_coral | 99 fish_big_olive | 100 fish_big_blue | 101 fish_bone
102 crab | 103 cape | 104 lantern | 105 mushroom | 106 workbench | 107 anvil
108 snow_layer | 109 ash_layer | 110 lily_pad | 111 lily_flower | 112 giant_lily_pad | 113 coin_2x2
114 coin_2x3 | 115 coin_3x3 | 116 pebble_2x2 | 117 pebble_2x3 | 118 pebble_3x3 | 119 pickup_heart
120 pickup_star | 121 door | 122 door_r | 123 keg | 124 bumper | 125 burr
126 spike_shell | 127 green_shell | 128 armor_shell_red | 129 armor_shell_green | 130 slime | 131 mimic
132 ghost | 133 snapper | 134 potling | 135 angler | 136 angler_pup | 137 flying_fish
138 peeper | 139 bounder | 140 thornback | 141 spiderling | 142 lurker | 143 gazer
144 blue_mushroom | 145 bed_foot | 146 bed_head | 147 giant_mushroom | 148 purple_mushroom | 149 giant_purple_mushroom
150 green_mushroom | 151 giant_green_mushroom | 152 sporecap | 153 grave | 154 small_grave | 155 large_grave
156 cross_grave | 157 broken_grave | 158 wreath | 159 wind_chime | 160 lantern_off
```

Entry `i` is at VA `0x1421bdc78 + 16*i`; each entry is `(string VA, u64 len)`. Mob-related entries with exact string addresses:

| # | name | string VA | len |
|---|---|---|---|
| 1 | `pig` | `0x1421b7be9` | 3 |
| 5 | `frog` | `0x1421bd766` | 4 |
| 6 | `frog_moss` | `0x1421bd76a` | 9 |
| 7 | `frog_pond` | `0x1421bd773` | 9 |
| 10 | `snowman` | `0x1421bc680` | 7 |
| 18 | `goblin` | `0x1421b7bf4` | 6 |
| 19 | `goblin_mage` | `0x1421b7bfa` | 11 |
| 20 | `goblin_trader` | `0x1421bd7ca` | 13 |
| 43 | `skeleton` | `0x1421b7bec` | 8 |
| 44 | `skeleton_red` | `0x1421bd89e` | 12 |
| 85 | `golem_boss` | `0x1421bda48` | 10 |
| 86 | `golem_boss_awake` | `0x1421bda52` | 16 |
| 87 | `golem_boss_red` | `0x1421bda62` | 14 |
| 94 | `jellyfish_blue` | `0x1421bdaac` | 14 |
| 95 | `jellyfish_orange` | `0x1421bdaba` | 16 |
| 96 | `jellyfish_green` | `0x1421bdaca` | 15 |
| 97 | `fish_tiny_silver` | `0x1421bdad9` | 16 |
| 98 | `fish_tiny_coral` | `0x1421bdae9` | 15 |
| 99 | `fish_big_olive` | `0x1421bdaf8` | 14 |
| 100 | `fish_big_blue` | `0x1421bdb06` | 13 |
| 101 | `fish_bone` | `0x1421bdb13` | 9 |
| 102 | `crab` | `0x1421bdb1c` | 4 |
| 123 | `keg` | `0x1421b9bf2` | 3 |
| 124 | `bumper` | `0x1421b9af4` | 6 |
| 125 | `burr` | `0x1421b9bf5` | 4 |
| 126 | `spike_shell` | `0x1421b9343` | 11 |
| 127 | `green_shell` | `0x1421b9338` | 11 |
| 128 | `armor_shell_red` | `0x1421bdb9c` | 15 |
| 129 | `armor_shell_green` | `0x1421bdbab` | 17 |
| 130 | `slime` | `0x1421b9bed` | 5 |
| 131 | `mimic` | `0x1421b9b0c` | 5 |
| 132 | `ghost` | `0x1421b9b6d` | 5 |
| 133 | `snapper` | `0x1421b9b96` | 7 |
| 134 | `potling` | `0x1421b9b9d` | 7 |
| 135 | `angler` | `0x1421b9ba4` | 6 |
| 136 | `angler_pup` | `0x1421b9baa` | 10 |
| 137 | `flying_fish` | `0x1421b9bb4` | 11 |
| 138 | `peeper` | `0x1421b9bbf` | 6 |
| 139 | `bounder` | `0x1421b9bc5` | 7 |
| 140 | `thornback` | `0x1421b9bcc` | 9 |
| 141 | `spiderling` | `0x1421b9bd5` | 10 |
| 142 | `lurker` | `0x1421b9be4` | 6 |
| 143 | `gazer` | `0x1421b9bdf` | 5 |

Asset corroboration (pinned install, read-only): all **161/161** names have a matching `assets\models\<name>.bbmodel`; the models directory contains 287 `.bbmodel` files, so 126 models are outside T3. This confirms T3 is a model-key registry, not a texture list: the `.png` files next to them are textures, the `.bbmodel` files are geometry.

## 5. `mon:` model-key prefixes (10)

Pool at file `0x1f42608` (VA `0x141f44a08`), 107 bytes ending at `0x1f42673`. Code materialises exactly ten slices; each `lea` is followed by the length immediate:

| # | key | pool off | VA | len | lea / length |
|---|---|---|---|---|---|
| 0 | `mon:jelly` | `0x1f42608` | `0x141f44a08` | 9 | `0x1402e3e66` / `0x1402e3e75` |
| 1 | `mon:boomkeg` | `0x1f42611` | `0x141f44a11` | 11 | `0x1402e3e81` / `0x1402e3e90` |
| 2 | `mon:bumper` | `0x1f4261c` | `0x141f44a1c` | 10 | `0x1402e3e9c` / `0x1402e3eab` |
| 3 | `mon:burr` | `0x1f42626` | `0x141f44a26` | 8 | `0x1402e3eb7` / `0x1402e3ec6` |
| 4 | `mon:ghost` | `0x1f4262e` | `0x141f44a2e` | 9 | `0x1402e3ed2` / `0x1402e3ee1` |
| 5 | `mon:skull` | `0x1f42637` | `0x141f44a37` | 9 | `0x1402e3eed` / `0x1402e3efc` |
| 6 | `mon:fire_bat` | `0x1f42640` | `0x141f44a40` | 12 | `0x1402e3f08` / `0x1402e3f17` |
| 7 | `mon:mimic` | `0x1f4264c` | `0x141f44a4c` | 9 | `0x1402e3f23` / `0x1402e3f32` |
| 8 | `mon:lava_monster` | `0x1f42655` | `0x141f44a55` | 16 | `0x1402e3f3e` / `0x1402e3f4d` |
| 9 | `mon:fire_jelly` | `0x1f42665` | `0x141f44a65` | 14 | `0x1402e3f59` / `0x1402e3f68` |

Sum of lengths = 107 = pool size, so the ten keys account for the entire pool. What consumes the array afterwards was not fully traced; treat these as model-key namespace prefixes, not entity type ids.

## 6. `MobRules` struct fields (9)

Code at `0x140ab2578` and `0x140ab25b8` loads the 9-entry table and the pair (`0x141fa4c00`, 8) = `MobRules`, then calls `0x1404d1570` / `0x140536160` respectively. The struct name string and the 9 field names are contiguous in the pool at file `0x1fa2800`: `MobRulesonlyhostile_pigsposewingedquiet_arrivals...`.

| # | field | string VA | len |
|---|---|---|---|
| 0 | `only` | `0x141fa4c08` | 4 |
| 1 | `hostile_pigs` | `0x141fa4c0c` | 12 |
| 2 | `pose` | `0x141fa4c18` | 4 |
| 3 | `winged` | `0x141fa4c1c` | 6 |
| 4 | `quiet_arrival` | `0x141fa4c22` | 13 |
| 5 | `solitary` | `0x141fa4c2f` | 8 |
| 6 | `reverse_walkers` | `0x141fa4c37` | 15 |
| 7 | `sunlit_hoppers` | `0x141fa4c46` | 14 |
| 8 | `big_jelly` | `0x141fa4c54` | 9 |

The serde message at file `0x1f5207c` (VA `0x141f5447c`) reads `MobRules with 9 elements`, matching the count.

## 7. Consolidated creature catalog

Sources: `T1` = summon list, `T2` = DeathCause, `T3[n]` = model key index, `mon` = mon: key. This union includes non-entity damage causes from T2 (marked in the notes where obvious) and model-only variants.

| name | binary sources | notes |
|---|---|---|
| `angler` | T1, T2, T3[135] | fish-like hostile; `src/dimmobs/fish.rs` exists |
| `angler_pup` | T1, T3[136] | juvenile model |
| `armor_shell_green` | T3[129] | shell model variant |
| `armor_shell_red` | T3[128] | shell model variant |
| `bat` | T1, T2 | no `bat.bbmodel` in the install |
| `bird` | T3[2] | ambient bird |
| `bird_blue` | T3[3] | bird variant |
| `bird_pecker` | T3[4] | bird variant |
| `boomkeg` | T2 | DeathCause attacker name; T1 uses `sneak_bomb`, T3 uses `keg` |
| `bounder` | T1, T2, T3[139] | |
| `bumper` | T2, T3[124] | also `mon:bumper` |
| `burr` | T3[125] | also `mon:burr` |
| `cactus` | T2 | environment death cause, not an entity |
| `crab` | T3[102] | sea life |
| `drowning` | T2 | death cause, not an entity |
| `explosion` | T2 | death cause, not an entity |
| `fall` | T2 | death cause, not an entity |
| `fire` | T2 | death cause, not an entity |
| `fire_bat` | T1, T2 | also `mon:fire_bat`; no `fire_bat.bbmodel` |
| `fire_jelly` | T1, T2 | also `mon:fire_jelly` |
| `firefly` | T3[8] | ambient |
| `fish_big_blue` | T3[100] | sea life |
| `fish_big_olive` | T3[99] | sea life |
| `fish_bone` | T3[101] | decorative fish skeleton |
| `fish_tiny_coral` | T3[98] | sea life |
| `fish_tiny_silver` | T3[97] | sea life |
| `flying_fish` | T1, T2, T3[137] | |
| `frog` | T1, T3[5] | NPC/frog villager |
| `frog_moss` | T3[6] | frog variant |
| `frog_pond` | T3[7] | frog variant |
| `frog_tongue` | T3[9] | frog model part |
| `gazer` | T1, T2, T3[143] | `src/dimmobs/gazer.rs` |
| `ghost` | T1, T2, T3[132] | also `mon:ghost` |
| `ghost_cage` | T3[16] | prop/cage, not a mob |
| `goblin` | T1, T2, T3[18] | |
| `goblin_mage` | T2, T3[19] | T1 calls it `mage` |
| `goblin_trader` | T3[20] | T1 calls it `trader` |
| `gold_jelly` | T1 | no T3 model key |
| `golem_boss` | T3[85] | boss |
| `golem_boss_awake` | T3[86] | boss state variant |
| `golem_boss_red` | T3[87] | boss variant |
| `green_shell` | T3[127] | shell model |
| `jelly` | T1, T2 | also `mon:jelly`; T3 has jellyfish_* instead |
| `jellyfish_blue` | T3[94] | sea life variant |
| `jellyfish_green` | T3[96] | sea life variant |
| `jellyfish_orange` | T3[95] | sea life variant |
| `keg` | T3[123] | model; T2 calls the attacker `boomkeg` |
| `lava` | T2 | death cause, not an entity |
| `lava_monster` | T1, T2 | also `mon:lava_monster` |
| `lightning` | T2 | death cause, not an entity |
| `lurker` | T1, T2, T3[142] | `src/dimmobs/lurker.rs` |
| `mage` | T1 | alias layer; T3/T2 use `goblin_mage` |
| `mimic` | T2, T3[131] | also `mon:mimic` |
| `mob_wings` | T3[45] | cosmetic/model part, not a mob |
| `mon:boomkeg` | mon | model-key prefix |
| `mon:bumper` | mon | model-key prefix |
| `mon:burr` | mon | model-key prefix |
| `mon:fire_bat` | mon | model-key prefix |
| `mon:fire_jelly` | mon | model-key prefix |
| `mon:ghost` | mon | model-key prefix |
| `mon:jelly` | mon | model-key prefix |
| `mon:lava_monster` | mon | model-key prefix |
| `mon:mimic` | mon | model-key prefix |
| `mon:skull` | mon | model-key prefix |
| `peeper` | T1, T2, T3[138] | |
| `pig` | T1, T2, T3[1] | passive mob |
| `player` | T3[0] | |
| `poison` | T2 | death cause, not an entity |
| `pot_snapper` | T1, T2 | no exact T3 key (`snapper` exists) |
| `potling` | T1, T3[134] | `src/dimmobs/potling.rs` |
| `projectile` | T2 | death cause category, not a mob |
| `red_skeleton` | T1, T2 | T3 uses `skeleton_red` |
| `shellback` | T2 | DeathCause attacker; T3 has shell models |
| `skeleton` | T1, T2, T3[43] | |
| `skeleton_red` | T3[44] | T1/T2 use `red_skeleton` |
| `skull` | T1, T2 | also `mon:skull` |
| `slime` | T3[130] | |
| `snapper` | T1, T2, T3[133] | |
| `sneak` | T1 | base sneak name |
| `sneak_bomb` | T1 | T2 `boomkeg`, T3 `keg` |
| `sneak_chest` | T1 | |
| `sneak_greenshell` | T1 | T3 `green_shell` |
| `sneak_redshell` | T1 | T3 `armor_shell_red` |
| `sneak_stone` | T1 | T2 `spikeback`, T3 `spike_shell` |
| `snowman` | T1, T3[10] | |
| `spiderling` | T1, T2, T3[141] | `src/dimmobs/crawl.rs` |
| `spike_shell` | T3[126] | shell model |
| `spikeback` | T2 | DeathCause attacker |
| `spikes` | T2 | death cause, not an entity |
| `stone_guardian` | T2 | no T3 key; boss/guardian relationship unverified |
| `thornback` | T1, T2, T3[140] | |
| `trader` | T1 | T3 uses `goblin_trader` |
| `unknown` | T2 | sentinel |
| `villager_1`..`villager_5` | T3[11..15] | five NPC variants |
| `void` | T2 | death cause, not an entity |
| `water_curse` | T2 | death cause, not an entity |
| `water_jelly` | T1, T2 | |
| `wizard` | T3[17] | NPC |

Cross-reference cautions:

- `red_skeleton` and `skeleton_red` both exist; they are different strings in different name spaces, and no code was found that equates them.
- `mage`/`trader` in T1 vs `goblin_mage`/`goblin_trader` in T2/T3 is the same kind of layering.
- `sneak_*` in T1, `boomkeg/bumper/spikeback/shellback` in T2 and `keg/bumper/spike_shell/green_shell/armor_shell_*` in T3 look like three layers of the same creature family, but the mapping is inferred from naming, not verified.
- `jelly` (T1/T2) vs `jellyfish_*` (T3) is likewise unproven as either the same or different creatures.

## 8. Spawn / creation / use conditions (verified strings)

Command-level:

- `/summon <mob> [x y z] [facing] [sword|shield|bow]` - usage literal at file `0x1f344f2` (`§cUsage: /summon <%> [x y z] [facing] [sword|shield|bow]`). The `/summon` handler parses `facing`, `sword`, `shield`, `bow` options (string comparisons in HLIL at `0x140067560`).
- `/summon item <item> [count] [x y z]` - drops an item instead of a mob; `item` is T1 entry 35.
- `/summon frog [x y z] [green|moss|pond]` - frog variant selector (help text at file `0x1f37470` table; HLIL compares `green`, `moss`, `pond`).
- `/pig <sit|lie|sleep|sniff|play|ride|wiggle> [all]`, `/goto <x> <y> <z>` - nearest pig/skeleton behaviour.
- `/new boss stone_knights [seed]` - "enter a fresh Stone Knights practice arena" (help text; `stone_knights` offsets `0x1f35276`, `0x1f35e81`, `0x21553b1`). The boss entity spawned by this arena is not named in the binary evidence; `stone_guardian` only appears as a DeathCause variant.

World/dimension-level:

- File `0x1f4030a`: `  load: player, mobsdims.jsonshops.jsonmenus.json` - per-dimension mob rosters are loaded from `dims.json` at runtime.
- `MobRules` (section 6) is a 9-field world rules struct: `only`, `hostile_pigs`, `pose`, `winged`, `quiet_arrival`, `solitary`, `reverse_walkers`, `sunlit_hoppers`, `big_jelly`.
- Terrain spawn camp: `src/terrain/spawn_camp.rs` and literals at file `0x1f79c81`: `spawn camp fire %d %d %d (%d from spawn, lifted %d, score %d)` and `spawn camp: no site round %d %d %d (%d looked at)`.
- Player save persists `mob_kits` (field list at file `0x1f50dbc`: `...cartsshell_boatsmob_kitsfrogssnowmenfrog_roomssnowman_roomstraders...`; struct message `PlayerSave with 37 elements`). This is a mob-kit persistence field, not a type registry.

Creature world rules (current-binary embedded JSON; 25 entries in the "Creature spawning" group, each with exact id, offset and parameters):

| world rule id | file off | parameters |
|---|---|---|
| `world-one-natural-species` | `0x2169d43` | Species allowlist of one entry |
| `world-dusk-replacement` | `0x2169de6` | Disjoint day and dusk rosters with a transition window |
| `world-island-representatives` | `0x2169e9b` | Island identity to resident species mapping |
| `world-two-of-a-kind` | `0x2169f51` | Pair roles and a shared spawn budget |
| `world-odd-one-out` | `0x2169fee` | Host group and guest slot |
| `world-echoing-herds` | `0x216a07c` | Herd anchor, resting condition and population cap |
| `world-empty-first-minute` | `0x216a126` | Arrival grace period and hostile spawn cap |
| `world-watch-the-ground` | `0x216a1d3` | Departure radius and recent footprint window |
| `world-well-lit-nursery` | `0x216a27e` | Minimum light exposure and passive young cap |
| `world-unclaimed-ground` | `0x216a329` | Bed area and recovery duration |
| `world-surface-tension` | `0x216a3c6` | Shoreline spawn anchors and amphibious species |
| `world-doorstep-watch` | `0x216a471` | Door usage threshold and spawn offset |
| `world-one-at-a-time` | `0x216a511` | One live marked creature and a replacement cooldown |
| `world-territory-vacancy` | `0x216a5bd` | Territory adjacency and vacancy timer |
| `world-passing-strangers` | `0x216a663` | Visitor residence time and travel route |
| `world-rock-refuge` | `0x216a70b` | Crevice anchors and absence condition |
| `world-reservoir-of-life` | `0x216a7a5` | Regional population cap and overflow adjacency |
| `world-quiet-corners` | `0x216a854` | Recent noise window and room occupancy |
| `world-shared-brood` | `0x216a8f3` | Parent role and alternating brood schedule |
| `world-rain-shelter-arrival` | `0x216a994` | Cover marker and event threshold |
| `world-expedition-followers` | `0x216aa3b` | Roost sequence and follower cap |
| `world-unused-burrows` | `0x216aae1` | Burrow occupancy and cooldown |
| `world-moths-at-new-lights` | `0x216ab79` | New lit object event and group cap |
| `world-stranded-shoals` | `0x216ac20` | Water connectivity check and refuge capacity |
| `world-only-the-elders` | `0x216acc9` | Allowed adult variants and age behavior set |

Additional creature rule groups exist with 25 entries each: **Creature movement**, **Creature combat**, **Creature instincts**, **Creature relationships** (100 further ids). Examples with exact parameters:

- `world-winged-monsters` @ `0x216ad71` - "Winged species, flight envelope and landing checks"
- `world-sideways-monsters` @ `0x216ae20` - "Rotation axis, anchor position and transformed hitbox"
- `world-upside-down-monsters` @ `0x216aed6` - "Ceiling path graph, attachment bounds and inverted combat"
- `world-hostile-pigs` @ `0x216bdf1` - "Territory radius, readable windup and recovery time"
- `world-sunlit-hoppers` @ `0x216b17c` - "Light transition threshold and landing checks"
- `world-reverse-walkers` @ `0x216b57b` - "Reverse movement state and attack windup"
- `world-lantern-shy-monsters` @ `0x216be9c` - "Light threshold and escape behavior"
- `world-relay-hunting` @ `0x216ce02` - "Pursuit handoff state and stamina threshold"
- `world-shared-hunt-line` @ `0x216e3d4` - "Drive role, shoreline ambush and abort condition"
- `world-monster-and-mount` @ `0x216dde8` - "Rider roles, mount attachment and dismount trigger"

The "Big Jelly" entry is a useful verbatim example (file `0x1fa473f`): `world-big-jellyBig JellyCreature spawninga jelly three blocks across rolls the land by day, one at a time`.

All 989 unique `world-*` JSON objects in this binary were parsed; the 125 "Creature *" rules are the mob-relevant subset. The rule names and parameter text describe intent, not verified runtime behaviour.

## 9. Non-entity name spaces (do not count these as monsters)

- **Protocol / serde names** (from the serde strings and the tag table documented in `PROTOCOL.md:441-497`): `ServerMessage::MobSnapshot`, `::MobHit`, `::MobNotes`, `::MobFrame`, `::MobBottle`, `::MobRoles`; structs `MobState` (8 elements), `MobHit` (6), `BottledMob` (7), `MobRules` (9); internally tagged enums `MobNote` and `Bottle`; client tags `mob_snapshot full mobs gone`, `mob_hit hit`, `mob_notes notes`, `mob_frame frame`, `mob_bottle bottle`, `living_mobs live`, `mob_fell mob`.
- **MobNote variants** (protocol events, not entities): `Hurt`, `Shot`, `Push`, `Sold`, `Bottled`, `Released`, `Swallowed`, `Hex`, `Ignite`, `Died`, `Drop`, `Coins`, `Stack`, `PotShatter`, `Bang`, `Loot`.
- **Textures vs models**: `assets\models\<name>.png` are textures; `assets\models\<name>.bbmodel` are models. T3 keys match `.bbmodel` names, not texture paths.
- **Presets / rules / modifiers**: every `world-*` id is a world-generation/gameplay preset (989 unique), `MobRules` is a rules struct, and `mon:` keys are model-key prefixes. None of these is an entity type.
- **Variants**: `jellyfish_blue/orange/green`, `frog`/`frog_moss`/`frog_pond`, `villager_1..5`, `golem_boss`/`_awake`/`_red`, `skeleton_red`, `angler_pup`, `bird_*`, `fish_*` are model variants, not separate verified mob types.
- **Command pseudo-target**: `item` in T1 is not a mob.

## 10. Numeric type IDs - assessment

No numeric mob-type ID table was found in this binary. Specific evidence:

- No symbol or string `MobKind`, `MobType`, `mob_kind`, `mob_type`, `MobId` or `MobVariant` exists (searched all 40,893,440 bytes).
- No integer array is parallel to T1, T2 or T3: every 16-byte entry in those tables is `(string pointer, length)` and the tables are bounded by the next literal pool (section 1).
- The mob identity at runtime is a string. In the `/summon` handler (HLIL of `0x140067560`) the type is compared with 64-bit immediates spelling `goblin`, `red_skeleton`, `goblin_mage`, `skeleton`, `mage` (e.g. `0x6c626f67` = `gobl`, `0x6e6f7465` = `eton`, `0x6e6f74656c656b73` = `skeleton`).
- The live mob array is `[world+0x95a0]` (data) with count `[world+0x95a8]`, stride `0x2e0` bytes; the `#%d` in `Summoned a %s (#%d).` is that live-vector index, returned by the lookup at `0x140f6cf40` - it is a session-local instance index, not a type id.
- T1's table positions 0-35 are exact, but the only code that consumes the complete table copies it into a 36-element `Vec<&str>` for tab completion (section 2); nothing proves those positions are persisted or sent on the wire.
- T2 is a real enum (`DeathCause`) with 42 named variants in exact order, but the only use found is error formatting at `0x140caf7b8`; discriminant values were not recovered. Do not assume 0-41 without further evidence.

## 11. Uncertainty and limits

- The binary is release, stripped, with no DWARF/PDB; all type knowledge comes from serde error strings and data patterns.
- T3's consumer `0x14040af60` was not fully reversed. "Render/model key registry" is supported by the 161/161 `.bbmodel` match, not by recovered type definitions.
- The `mon:` array's consumer was not traced; the keys are exact, their meaning is not.
- `src/dimmobs/*.rs` names are only those with panic sites: `potling.rs`, `kin.rs`, `crawl.rs`, `gazer.rs`, `lurker.rs`, `traits.rs`, `fish.rs`. Modules without panics leave no path string, so this is not the complete mob-module set.
- Animation/clip identifiers in the literal pools (e.g. `potling_idle`, `potling_fold`, `potling_yelp`, `potling_step`, `potling_unfold`, `lurker_moan`, `lurker_step`, `lurker_scream`, `lurker_grab`, `lurker_drag`, `lurker_vanish`, `lurker_breath`, `gazer_death`, `gazer_splat`, `gazer_idle`, `gazer_gather`, `gazer_launch`, `gazer_alert`, `thornback_slam`, `thornback_land`, `thornback_prick`, `thornback_gather`) are readable in the pools but their exact boundaries come from the naming convention, not from length records. Treat them as family-level evidence only.
- The union in section 7 is not provably complete. T3 is one of several model arrays (12-entry arrays exist at `0x1421be710` and `0x1421bea40`), the install has 287 `.bbmodel` files, and names such as `golem_boss_idol` (file `0x1f3a6ba`) exist outside T3. There is no verified global registry boundary.
- World-rule semantics are the game's own parameter descriptions embedded as JSON; actual spawn behaviour was not observed (no client was attached, no server was contacted).
- Numeric discriminants for `DeathCause` and any wire encoding of mob identity remain unverified.

## 12. Reproducing the key reads

- Decode a `(ptr,len)` table: map `VA - 0x140000000` through the section table (`.rdata` raw `0x1f16c00`, RVA `0x1f19000`), then read `struct.unpack_from("<QQ", data, file_off + 16*i)` and slice the string.
- The four primary tables are at file offsets `0x1f342b0`, `0x22185c8`, `0x1fb1b10`, `0x21bb878`, `0x1fa2860`.
- The `mon:` boundaries are verified by the `lea`/length immediate pairs listed in section 5.
- Binary Ninja was used only for xrefs/HLIL: `0x1400668d7`, `0x1411e36ef`, `0x140faeb39`, `0x140ab2578`, `0x140ab25b8`, `0x140caf7b8`, `0x1402e3e66`, `0x140ef68e2`.

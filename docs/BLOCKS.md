# Pebble block-state catalogue

> **Partial reconstruction, not a complete list of existing or placeable blocks.**
> The tables below give the client definition selected for data value **0**
> for IDs 0–255 and examples of additional nonzero-data names. They were
> recovered by executing bounded 1207 code in an isolated emulator with modeled
> helpers, and have **not** been checked against a live
> client, server validation, or saved worlds. Values beyond this range and
> many nonzero-data variants remain unresolved.

Target: installed **build 2026121207**, SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
PE32+ x86-64. Addresses below are 1207 image-base virtual addresses
(image base `0x140000000`). The repository-root 1206 binary is a different
build; do not reuse these addresses for it.

## Encoding and limitations

The inspected lookup at `0x1403471a0` decodes a u16 state using
`data = state & 63` and `block_id = state >> 6` (`0x1403471bb` and
`0x1403471bf`). Thus `state = (block_id << 6) | data`, with a 10-bit
encoded ID and 6-bit data field. For example, `0x1d80` and `0x1d84`
both encode ID 118, with data 0 and 4 respectively. The inspected
`/mirror bed` path writes both states (`0x1402dfcec`, `0x1402dfd13`).

**Do not use a registry index as an ID.** The lookup has data-dependent
remapping before it multiplies the selected index by 64 (`0x14034724b`
through `0x1403475d4`); it also has special definitions outside the array.
For example, the synthetic lookup of ID 11, data 0 selects registry index 256,
while ID 6 selects index 6 for data 0 and indices 317–319 for data 1–3.
Whether a server accepts a particular encoded state is not established by this
lookup. A token, registry index, item ID, instance ID and packed state are
separate concepts; no formula relating block IDs to item IDs is claimed.

## How this table was reconstructed

The constructor beginning at `0x1410c1b90` creates 64-byte records. The first
record receives explicit `air` / `Air` pointers and lengths at
`0x1410c1bff`–`0x1410c1c1c`; the lookup selects it for state zero.
The constructor checks that the initial vector has 256 entries at
`0x1410d37bd`. It then copies selected earlier records to later indexes and
clears their original name pairs (`0x1410d38e7`–`0x1410d3938`). This is
why simple constructor order or a scan of the concatenated string pool is not
sufficient to map IDs to names.

`_re/block_constructor_probe.py` runs the constructor **only through
`0x1410d4cdd`**, before name-to-index map construction and later
initialization, in Unicorn. It executes the additional record producer at
`0x140393410` and its generation loop at `0x140d63470`.
Allocation, formatting, texture lookup and several record-building calls are
modeled or stubbed; no process is started or attached, and no game assets,
player data or network are accessed. The simulated prefix has 329 entries;
nonempty names must point into the executable's file-backed `.rdata`. The
same probe executes the lookup separately with those entries' count as a
synthetic bound. Its 329-entry count and the constructor-written global at
`0x1426d9140` (value 323, written at `0x1410d4bd0`) are carried into
that isolated lookup. The first table has 211 entries with both token and
display name, one with an empty token, and 44 with both fields empty. The
constructor and lookup results are **reconstructed candidates**, not an independent runtime
measurement. Later initialization and external helper behavior are not fully
modeled.

The simulated allocator reserves capacity for 1,024 records up front, rather
than reproducing the real vector's growth and allocation history. Texture
lookup is forced to zero and parts of some record-building outputs are zeroed,
so texture/material fields from this probe are **not** reliable. The table
uses only the first 32 bytes of each record (the two name pointer/length
pairs); allocator failures, real reallocation side effects and later writes
remain unverified. Static disassembly independently confirms that the modeled
record builder copies those four name fields from its arguments
(stores at 0x14106bd16–0x14106bd21) and that the separately modeled texture
helper writes outside those name fields (0x14106ba70–0x14106ba84).

The table shows the definition selected for **data 0 only**. An *empty* field
is what this bounded reconstruction found; it does not prove an ID is unused.
Both an ID and an index are shown so their distinction remains visible. Adjacent
empty rows are grouped only when both the IDs and indexes are consecutive; each
ID in such a range maps to the corresponding index in the displayed range.

## Data-zero lookup results

<!-- BEGIN ZERO-DATA TABLE -->
| Block ID | Definition index | Token | Display name |
|---:|---:|---|---|
| 0 | 0 | `air` | Air |
| 1 | 1 | `stone` | Stone |
| 2 | 2 | `cobble` | Cobblestone |
| 3 | 3 | `dirt` | Dirt |
| 4 | 4 | `grass` | Grass Block |
| 5 | 5 | `sand` | Sand |
| 6 | 6 | `planks` | Oak Planks |
| 7 | 7 | `log` | Oak Log |
| 8 | 8 | `glass` | Glass |
| 9 | 9 | `bedrock` | Bedrock |
| 10 | 10 | `torch` | Torch |
| 11 | 256 | `red_torch` | Red Torch |
| 12 | 257 | `green_torch` | Green Torch |
| 13 | 258 | `blue_torch` | Blue Torch |
| 14 | 259 | `purple_torch` | Purple Torch |
| 15 | 15 | `box` | Storage Pouch |
| 16 | 16 | `clay_pot` | Clay Pot |
| 17 | 17 | `crate` | Crate |
| 18 | 18 | `white_pouch` | White Pouch |
| 19 | 260 | `light_gray_pouch` | Light Gray Pouch |
| 20 | 261 | `gray_pouch` | Gray Pouch |
| 21 | 262 | `black_pouch` | Black Pouch |
| 22 | 263 | `brown_pouch` | Brown Pouch |
| 23 | 264 | `red_pouch` | Red Pouch |
| 24 | 265 | `orange_pouch` | Orange Pouch |
| 25 | 266 | `yellow_pouch` | Yellow Pouch |
| 26 | 267 | `lime_pouch` | Lime Pouch |
| 27 | 268 | `green_pouch` | Green Pouch |
| 28 | 269 | `cyan_pouch` | Cyan Pouch |
| 29 | 270 | `light_blue_pouch` | Light Blue Pouch |
| 30 | 271 | `blue_pouch` | Blue Pouch |
| 31 | 272 | `purple_pouch` | Purple Pouch |
| 32 | 273 | `magenta_pouch` | Magenta Pouch |
| 33 | 274 | `pink_pouch` | Pink Pouch |
| 34 | 34 | `placed_backpack` | Backpack |
| 35 | 35 | `chest` | Chest |
| 36 | 36 | `campfire` | Campfire |
| 37 | 37 | `genie_chest` | Genie's Chest |
| 38 | 38 | `farmland` | Farmland |
| 39 | 39 | `wheat_crop` | Wheat Crop |
| 40 | 40 | `mushroom` | Mushroom |
| 41 | 41 | `workbench` | Workbench |
| 42 | 42 | `anvil` | Anvil |
| 43 | 43 | `placed_lantern` | Lantern |
| 44 | 44 | `mob_ice` | Block of Ice |
| 45 | 45 | `rail` | Rail |
| 46 | 46 | `minecart_model` | Minecart |
| 47 | 47 | `bone_cage` | Bone Cage |
| 48 | 48 | `mossy_cobble` | Mossy Cobblestone |
| 49 | 49 | `canvas` | Canvas |
| 50 | 50 | `door` | Wooden Door |
| 51 | 51 | `portal_stand` | Portal Stand |
| 52 | 52 | `portal_stand_lit` | Portal Stand |
| 53 | 53 | `water` | Water |
| 54 | 54 | `lava` | Lava |
| 55 | 55 | `hardened_clay` | Hardened Clay |
| 56 | 56 | `clay` | Clay |
| 57 | 57 | `sandstone` | Sandstone |
| 58 | 58 | `gravel` | Gravel |
| 59 | 59 | `magma_stone` | Magma Stone |
| 60 | 60 | `blue_mushroom` | Blue Mushroom |
| 61 | 61 | `mud` | Mud |
| 62 | 62 | `giant_mushroom` | Giant Mushroom |
| 63 | 63 | `iron_ore` | Iron Ore |
| 64 | 64 | `gold_ore` | Gold Ore |
| 65 | 65 | `copper_ore` | Copper Ore |
| 66 | 66 | `mycelium` | Mycelium |
| 67 | 67 | `cave_foliage` | Cave Foliage |
| 68 | 68 | `vine` | Cave Vine |
| 69 | 69 | `mycelium_vine` | Mycelium Vine |
| 70 | 70 | `coal_ore` | Coal Ore |
| 71 | 71 | `purple_lichen` | Purple Lichen |
| 72 | 72 | `purple_mushroom` | Purple Mushroom |
| 73 | 73 | `giant_purple_mushroom` | Giant Purple Mushroom |
| 74 | 74 | `purple_vine` | Purple Vine |
| 75 | 75 | `purple_foliage` | Purple Foliage |
| 76 | 76 | `magma_crystal` | Magma Crystal |
| 77 | 77 | `lichen_grass` | Lichen Grass |
| 78 | 78 | `tree_log` | Log |
| 79 | 79 | `leaves` | Oak Leaves |
| 80 | 80 | `sapling` | Oak Sapling |
| 81 | 81 | `short_grass` | Short Grass |
| 82 | 82 | `maple_leaves` | Purple Maple Leaves |
| 83 | 83 | `maple_sapling` | Maple Sapling |
| 84 | 84 | `magma_crystal_block` | Magma Crystal Block |
| 85 | 85 | `snow_layer` | Snow |
| 86 | 86 | `snowy_grass` | Snowy Grass Block |
| 87 | 87 | `pine_leaves` | Pine Needles |
| 88 | 88 | `frost_grass` | Frosty Grass |
| 89 | 89 | `redwood_log` | Redwood Log |
| 90 | 90 | `redwood_leaves` | Redwood Leaves |
| 91 | 91 | `mangrove_log` | Mangrove Log |
| 92 | 92 | `hanging_vine` | Hanging Vine |
| 93 | 93 | `lily_pad` | Lily Pad |
| 94 | 94 | `lily_flower` | Flowering Lily Pad |
| 95 | 95 | `giant_lily_pad` | Giant Lily Pad |
| 96 | 96 | `wool` | Wool |
| 97 | 97 | `cactus` | Cactus |
| 98 | 98 | `fallen_log` | Fallen Log |
| 99 | 99 | `roots` | Roots |
| 100 | 100 | `ice` | Ice |
| 101 | 101 | `mushroom_cap` | Mushroom Cap |
| 102 | 102 | `snow_block` | Snow Block |
| 103 | 103 | *empty* | Oak Planks |
| 104 | 104 | `mushroom_stem` | Mushroom Stem |
| 105 | 105 | `stone_bricks` | Stone Bricks |
| 106 | 106 | `sandstone_bricks` | Sandstone Bricks |
| 107 | 107 | `polished_stone` | Polished Stone |
| 108 | 108 | `clay_bricks` | Clay Bricks |
| 109 | 109 | `campfire_out` | Campfire |
| 110 | 110 | `chest_back` | Chest |
| 111 | 111 | `wool_red` | Red Wool |
| 112 | 112 | `wool_blue` | Blue Wool |
| 113 | 113 | `wool_yellow` | Yellow Wool |
| 114 | 114 | `wool_green` | Green Wool |
| 115 | 115 | `wool_light_blue` | Light Blue Wool |
| 116 | 116 | `wool_purple` | Purple Wool |
| 117 | 117 | `wool_orange` | Orange Wool |
| 118 | 118 | `bed` | Bed |
| 119 | 119 | `chalkstone` | Chalkstone |
| 120 | 120 | `cinderstone` | Cinderstone |
| 121-124 | 121-124 | *empty* | *empty* |
| 125 | 125 | `cloudbloom` | Cloudbloom |
| 126 | 126 | `honeyreed` | Honeyreed |
| 127 | 127 | `glowsprout` | Glowsprout |
| 128 | 128 | `cinderfern` | Cinderfern |
| 129-144 | 129-144 | *empty* | *empty* |
| 145-163 | 275-293 | *empty* | *empty* |
| 164 | 164 | *empty* | *empty* |
| 165 | 165 | `glow_vine` | Glow Vine |
| 166 | 166 | `green_mushroom` | Green Mushroom |
| 167 | 167 | `giant_green_mushroom` | Giant Green Mushroom |
| 168 | 168 | `mycelium_leaves` | Mycelium Leaves |
| 169 | 169 | `cold_stone` | Cold Stone |
| 170 | 170 | `ice_stone` | Ice Stone |
| 171-172 | 171-172 | *empty* | *empty* |
| 173 | 173 | `pale_log` | Pale Log |
| 174 | 174 | `black_ice` | Black Ice |
| 175 | 175 | `icy_lava` | Icy Lava |
| 176 | 176 | `black_snow` | Black Snow |
| 177 | 177 | `crimson_stem` | Crimson Stem |
| 178 | 178 | `crimson_cap` | Crimson Leaves |
| 179 | 179 | `crimson_moss` | Crimson Moss |
| 180 | 180 | `sulfur` | Sulfur Block |
| 181 | 181 | `basalt` | Basalt |
| 182 | 182 | `keep_bricks` | Keep Bricks |
| 183 | 183 | `ember_bricks` | Ember Bricks |
| 184 | 184 | `rime_crystal_block` | Crystal Block |
| 185 | 185 | `bone_block` | Bone Block |
| 186 | 186 | `soot` | Soot |
| 187 | 187 | `red_cactus` | Red Cactus |
| 188 | 188 | `coral` | Coral |
| 189 | 189 | `coral_green` | Green Coral |
| 190 | 190 | `coral_blue` | Blue Coral |
| 191 | 191 | `coral_red` | Red Coral |
| 192 | 192 | `coral_yellow` | Yellow Coral |
| 193 | 193 | `coral_orange` | Orange Coral |
| 194 | 194 | `kelp` | Kelp |
| 195 | 195 | `seagrass` | Seagrass |
| 196 | 196 | `urchin` | Urchin |
| 197 | 197 | `coral_fan` | Coral Fan |
| 198 | 198 | `anemone` | Anemone |
| 199 | 199 | `blue_stone` | Blue Stone Bricks |
| 200 | 200 | `white_stone` | White Stone Bricks |
| 201 | 201 | `glass_red` | Red Stained Glass |
| 202 | 202 | `glass_blue` | Blue Stained Glass |
| 203 | 203 | `glass_yellow` | Yellow Stained Glass |
| 204 | 204 | `glass_green` | Green Stained Glass |
| 205 | 205 | `glass_purple` | Purple Stained Glass |
| 206 | 206 | `obsidian` | Obsidian |
| 207 | 207 | `wild_bloom` | Bloom |
| 208 | 208 | `wild_reed` | Reed |
| 209 | 209 | `wild_bell` | Bells |
| 210 | 210 | `wild_puff` | Puff |
| 211 | 211 | `flower_pink` | Pink Flower |
| 212 | 212 | `flower_red` | Red Flower |
| 213 | 213 | `candy_red` | Red Hard Candy |
| 214 | 214 | `candy_blue` | Blue Hard Candy |
| 215 | 215 | `candy_cane` | Candy Cane Block |
| 216 | 216 | `chocolate_block` | Chocolate Block |
| 217 | 217 | `gumdrop` | Gumdrop |
| 218 | 218 | `gumdrop_bush` | Gumdrop Bush |
| 219 | 219 | `candy_stick` | Candy Stick |
| 220 | 220 | `lollipop` | Lollipop Swirl |
| 221 | 221 | `sugar_block` | Sugar Block |
| 222 | 222 | `sponge_vanilla` | Vanilla Sponge |
| 223 | 223 | `sponge_chocolate` | Chocolate Sponge |
| 224 | 224 | `frosting_white` | Cream Frosting |
| 225 | 225 | `frosting_pink` | Strawberry Frosting |
| 226 | 226 | `frosting_chocolate` | Chocolate Frosting |
| 227 | 227 | `frosting_lemon` | Lemon Frosting |
| 228 | 228 | `frosting_mint` | Mint Frosting |
| 229 | 229 | `present` | Present |
| 230 | 230 | *empty* | *empty* |
| 231 | 231 | `string_lights` | String Lights |
| 232 | 232 | `gingerbread` | Gingerbread |
| 233 | 233 | `wreath` | Wreath |
| 234 | 234 | `pumpkin` | Pumpkin |
| 235 | 235 | `jack_o_lantern` | Jack o'Lantern |
| 236 | 236 | `cobweb` | Cobweb |
| 237 | 237 | `gravestone` | Gravestone |
| 238 | 238 | `dead_log` | Dead Log |
| 239 | 239 | `spooky_glow` | Spooky Glow |
| 240 | 240 | *empty* | *empty* |
| 241 | 241 | `felt_red` | Red Felt |
| 242 | 242 | `felt_green` | Green Felt |
| 243 | 243 | `gold_trim` | Gold Trim |
| 244 | 244 | `chip_stack` | Chip Stack |
| 245 | 245 | `slot_machine` | Slot Machine |
| 246 | 246 | `neon` | Yellow Neon Light |
| 247 | 247 | `checker_floor` | Checker Floor |
| 248 | 248 | `jelly_red` | Red Jelly |
| 249 | 249 | `jelly_green` | Bouncy Jelly |
| 250 | 250 | `jelly_blue` | Blue Jelly |
| 251 | 251 | `cloud` | Cloud |
| 252 | 252 | `rain_cloud` | Rain Cloud |
| 253 | 253 | `silver_lining` | Silver Lining |
| 254 | 254 | `fire_block` | Fire |
| 255 | 255 | `silver_chest` | Silver Chest |
<!-- END ZERO-DATA TABLE -->

## Additional names selected by nonzero data

The probe executes all 64 data values for each ID in 0–255 and selects one
representative state for each additional record with both name fields present
that was not already selected by any data-zero row. These 35 entries plus
the 211 named data-zero entries account for the 246 records with both name
fields in this bounded reconstruction. This is **not** a list of all data
values selecting each name, a proof that the states are valid in gameplay,
or a complete list of all existing blocks. It does not cover IDs above 255,
special definitions, or names possibly changed by later initialization.

<!-- BEGIN ADDITIONAL-NAMES TABLE -->
| Block ID | Example data | Definition index | Token | Display name |
|---:|---:|---:|---|---|
| 6 | 1 | 317 | `maple_planks` | Maple Planks |
| 6 | 2 | 318 | `redwood_planks` | Redwood Planks |
| 6 | 3 | 319 | `mangrove_planks` | Mangrove Planks |
| 7 | 1 | 300 | `purple_maple_log` | Maple Log |
| 10 | 40 | 294 | `pink_torch` | Pink Torch |
| 10 | 48 | 295 | `orange_torch` | Orange Torch |
| 10 | 56 | 296 | `cyan_torch` | Cyan Torch |
| 46 | 4 | 323 | `spikes` | Spikes |
| 46 | 8 | 324 | `iron_bars` | Iron Bars |
| 46 | 12 | 325 | `chain` | Chain |
| 46 | 20 | 326 | `ladder` | Rope |
| 46 | 24 | 327 | `skull_post` | Skull on a Stake |
| 46 | 28 | 328 | `tnt_barrel` | Explosive Barrel |
| 48 | 7 | 301 | `moss_block` | Moss Block |
| 58 | 7 | 298 | `ash_block` | Ash Block |
| 76 | 24 | 302 | `heart_crystal` | Heart Crystal |
| 76 | 28 | 303 | `mana_crystal` | Mana Crystal |
| 80 | 2 | 320 | `pine_sapling` | Pine Sapling |
| 80 | 4 | 321 | `redwood_sapling` | Redwood Sapling |
| 80 | 6 | 322 | `mangrove_sapling` | Mangrove Sapling |
| 85 | 32 | 299 | `ash_pile` | Ash Pile |
| 98 | 6 | 297 | `burnt_log` | Burnt Log |
| 212 | 32 | 304 | `poppy` | Poppy |
| 212 | 33 | 305 | `emberspire` | Emberspire |
| 212 | 34 | 306 | `mintfrost` | Mintfrost |
| 212 | 35 | 307 | `velvet_spur` | Velvet Spur |
| 212 | 36 | 308 | `flower` | Flower |
| 212 | 37 | 309 | `oasis_crown` | Oasis Crown |
| 212 | 38 | 310 | `meadow_freckles` | Meadow Freckles |
| 212 | 39 | 311 | `duskcap` | Duskcap |
| 212 | 40 | 312 | `ambercap` | Ambercap |
| 212 | 41 | 313 | `peachplume` | Peachplume |
| 212 | 42 | 314 | `butter_ruffle` | Butter Ruffle |
| 212 | 43 | 315 | `nightbriar` | Nightbriar |
| 212 | 44 | 316 | `sunflower` | Sunflower |
<!-- END ADDITIONAL-NAMES TABLE -->

ID 46 data 4, 8, 12, 20, 24 and 28 select the six later records only
when the constructor-written global is supplied to the separate lookup.
If that global is zero, the same synthetic lookup for ID 46/data 4 selects
index 46 instead. The constructor writes the global before producing those
records; this is still an emulated result, not a live-world measurement.

## Other examples of nonzero data

These are synthetic executions of the lookup, using the reconstructed record
names; they do not demonstrate that every state can occur in gameplay.

| Block ID | Data | Selected definition |
|---:|---:|---|
| 6 | 0 | index 6: `planks` / Oak Planks |
| 6 | 1, 2, 3 | indices 317, 318, 319: Maple, Redwood, Mangrove Planks |
| 7 | 1, 2, 3 | indices 300, 89, 91: Maple, Redwood, Mangrove Log |
| 18 | 4 | index 260: Light Gray Pouch |
| 70 | 24–27 | special definition at `0x141e82ef0`, name not established here |
| 85 | 16–22 | special definition at `0x141e82fb0`, name not established here |
| 118 | 0, 4 | index 118: `bed` / Bed |

For ID 6, the data 1–3 remapping is visible at `0x140347276`–`0x140347294`;
ID 70 and 85 special cases begin at `0x1403471c3`. Avoid assuming any
untested data value has the same name as data 0.

## Water and other families

In the bounded 1207 lookup model, **all** data values 0–63 for block ID 53
select definition 53, `water`. Likewise ID 54 selects `lava` and ID 175
selects `icy_lava` for all 64 values. This checks **definition selection
only**: the game could still use the data bits or neighboring blocks to change
shape, rendering or behavior. It does not identify water heights, flow,
sources, waterfalls, valid states or any missing in-game variation. There are
31 numbered `water_0.png`–`water_30.png` and 43 numbered
`lava_0.png`–`lava_42.png` texture files in the installed 1207 assets;
the filenames alone do not establish their use or mean 31 or 43 block types.

There is also a **separate cauldron-water texture path**, not another
established water block ID. In 1207, the routine at `0x14095cdc0` looks up
`blocks/water_0` and, if available, generates tinted image variants for
indices 2–15 using a color table and registers names of the form
`blocks/cauldron_water_<index>` (`0x14095d1d3`–`0x14095d826`). A
separate name formatter maps selector 1 to `blocks/water_0` and other
selectors to the cauldron-water naming pattern (`0x1408cb210`). These are
static texture-generation observations; the mapping of cauldron contents to
selectors and their in-game appearance are unverified. They do not prove
additional placeable water IDs or state meanings. The item catalog separately
lists a Cauldron item, ID 617; that is an **item ID**, not a block ID.

The same modeled lookup does select **different named definitions** for some
other families. Examples below are representative data values, not all valid
states; the selected definitions and live gameplay remain unverified:

| Block ID | Examples of data and selected definitions |
|---:|---|
| 6 | 0 Oak Planks; 1 Maple, 2 Redwood, 3 Mangrove Planks |
| 7 | 0 Oak Log; 1 Maple, 2 Redwood, 3 Mangrove Log |
| 10 | 0 Torch; 8 Red, 16 Green, 24 Blue, 32 Purple, 40 Pink, 48 Orange, 56 Cyan Torch |
| 18 | 0 White Pouch; multiples of 4 through 60 select 15 other pouch colors |
| 46 | 0 Minecart; 4 Spikes, 8 Iron Bars, 12 Chain, 20 Rope, 24 Skull on a Stake, 28 Explosive Barrel |
| 48, 58 | data 7 selects Moss Block and Ash Block respectively |
| 76 | 0 Magma Crystal; 24 Heart Crystal, 28 Mana Crystal |
| 80 | 0 Oak Sapling; 2 Pine, 4 Redwood, 6 Mangrove Sapling |
| 85, 98 | data 32 selects Ash Pile; data 6 selects Burnt Log respectively |
| 212 | 0 Red Flower; data 32–44 select Poppy, Emberspire and other flowers through Sunflower |

## Reproduce

Install Python packages `capstone` and `unicorn`, then on Windows:

```powershell
python -m _re.block_constructor_probe --exe "$env:APPDATA\Pebble\updates\2026121207\Pebble\Pebble.exe" --zero-data markdown
python -m _re.block_constructor_probe --exe "$env:APPDATA\Pebble\updates\2026121207\Pebble\Pebble.exe" --additional markdown
python -m unittest _re.test_block_constructor_probe -v
```

The tool refuses other executable hashes. Set `PEBBLE_1207_EXE` to another
copy of the same binary for the tests. The tests include hash rejection,
constructor and remapping checks, selected direct instruction/string checks,
volatile-register sensitivity for modeled calls (excluding RAX), and a
comparison with the tables above. They do not validate an actual game
session, all helper stubs, block placement, or the complete ID space.

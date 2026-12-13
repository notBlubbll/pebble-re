# Pebble item system and catalogue

Target: `Pebble.exe`, PE32+ x86-64, build `2026121203`, SHA256
`5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`.

Evidence sources used below:

- `%TEMP%\pebble_strings.txt` - the printable-string dump of the binary (line numbers
  refer to that dump; regenerate with `_re/extract.py`).
- `_re/extracted/embedded_tables.jsonl` - 4,500 extracted JSON rows.
- `PROTOCOL.md` - wire message catalog recovered from the serde tag table.
- `assets/` - shipped content in the local checkout (not committed to this repo).

Facts are cited inline. Anything that would need decompiled code (field types, bit
layouts, numeric limits) is marked **unverified** - the headless Binary Ninja server
exited with code 1 while opening the 40 MB target in this environment, so no item
functions were decompiled for this report.

---

## 1. Stack representation

### 1.1 `SavedStack` - 8 fields

The serde field runs recovered from the binary:

- `%TEMP%\pebble_strings.txt:88507` - `idndatatrimmatsurface_styleorigincosmeticSavedStack`
- `%TEMP%\pebble_strings.txt:78575` - `datatrimmatsurface_styleorigincosmeticstruct SavedStack with 8 elements`
- `%TEMP%\pebble_strings.txt:87583` - `surface_stylestruct SavedStack with 8 elements`

Field order: `id`, `n`, `data`, `trim`, `mat`, `surface_style`, `origin`, `cosmetic`.

There is **no 7-field stack struct** in the string table. The set quoted in the brief
(`id`, `n`, `data`, `trim`, `mat`, `armor_style`, `surface_style`) does not match a
recovered struct: `armor_style` occurs only on `AuctionItem`, while `origin` and
`cosmetic` occur only on `SavedStack`. A possible explanation is that optional fields
are skipped when a stack is serialized to the wire (**unverified** - no captured item
JSON exists in `_re/captures/`).

### 1.2 `AuctionItem` - 8 fields

- `%TEMP%\pebble_strings.txt:87139` - `AuctionItemtrimmatarmor_stylesurface_stylecosmetic`
- `%TEMP%\pebble_strings.txt:87597` - `armor_stylestruct AuctionItem with 8 elements`

Five field names are recovered: `trim`, `mat`, `armor_style`, `surface_style`,
`cosmetic`. The other three are not visible in the string dump (**unverified**).
`AuctionItem` is declared alongside the auction types `AuctionLot` (6 elements) and
`AuctionReceipt` (3 elements) (`%TEMP%\pebble_strings.txt:87537`).

### 1.3 Field notes

| Field | Evidence | What is known |
|---|---|---|
| `id` | first field in `%TEMP%\pebble_strings.txt:88507` | Item identifier. Item ids are the strings used by the name table (§4) and by shop grants (§2.1). Whether the serialized value is the string or a registration index is **unverified**. |
| `n` | `%TEMP%\pebble_strings.txt:88507` | Stack count. Used by shop grants: `"n": 1` (`:78154`), `"n": 16` (`:78250`), `"n": 64` (`:78351`). `n` also appears in the merged drop field run `itemncoinsstackiddatatrimmat` (`:93348`). |
| `data` | `%TEMP%\pebble_strings.txt:78575`, `:88507` | Opaque per-stack integer. The same field name appears in saved drops (`%TEMP%\pebble_strings.txt:93348`) and saved carts (`:93659`). No bit layout, mask or meaning was recovered from strings - **unverified**. |
| `trim` | `:78575`, `:88507`, `:87139` | Trim id applied to the stack. Trims are changed with `/trim` (§8). |
| `mat` | `:78575`, `:88507`, `:87139` | Material id. The material family table lives in `src/metals.rs` and is dumped at `%TEMP%\pebble_strings.txt:88531` (§7). Exact numeric encoding **unverified**. |
| `surface_style` | `:78575`, `:87583`, `:87139` | Surface/decorative style of the stack. The value enum was not recovered - **unverified**. |
| `origin` | `:78575`, `:88507` | `SavedStack` only. Probably provenance; no enum values recovered - **unverified**. |
| `cosmetic` | `:78575`, `:88507`, `:87139` | Cosmetic overlay id (`cosmetic:*` grants, §2.1). |
| `armor_style` | `:87139`, `:87597` | `AuctionItem` only. Armor appearance style; values not recovered - **unverified**. |

### 1.4 Related stack/container structs

All from the serde metadata in the string dump:

- `struct GroundStack with 9 elements` - `%TEMP%\pebble_strings.txt:87632`
- `struct GroundItem with 8 elements` - `:87633`
- `struct ChestItem with 12 elements` - `:87631`
- `struct ChestSlot with 2 elements` - `:87629` (`slot` is one field)
- `struct Listing with 6 elements` - `:78619`
- `struct Ware with 3 elements` - `:78577`
- `struct SavedDrop with 4 elements` - `:78617`
- `struct Inventory with 18 elements` - `:78586`
- `struct Wallet with 4 elements` - `:78628` (`ground`, `stacks`, `cursor` visible)

`Inventory` field names visible in the run at `%TEMP%\pebble_strings.txt:78586`:
`main`, `backpack`, `quiver`, `armor`, `ring`, `shield`, `cape`, `lantern`, `cart`,
`pouch`, `coins`, `production`, `wallet`, `sel`, `containers`, `bottles` (16 of the 18
fields; the remaining two are not visible in the dump).

`GroundItem`/`GroundStack` are the on-the-floor item forms used by the ground item
messages (§6); `ChestItem`/`ChestSlot` are the chest container forms.

---

## 2. Id space

### 2.1 Item ids and the shop prefixes

Shop grants are namespaced strings. The 16 distinct `"item"` values in the string dump
are:

```
cape:snowfall
cosmetic:candy_cane_pickaxe   cosmetic:christmas_jumper   cosmetic:elf_boots
cosmetic:reindeer_antlers    cosmetic:santa_hat          cosmetic:snow_body
cosmetic:snow_boots          cosmetic:snow_head          cosmetic:snowman_hat
cosmetic:snowman_scarf       cosmetic:wizard_hat
item:candy_cane              item:christmas_bed          item:christmas_tree
item:present
```

Example (`%TEMP%\pebble_strings.txt:78153`):

```
     "item": "cosmetic:santa_hat",
```

So there are three grant namespaces - `item:` (ordinary items), `cosmetic:`
(cosmetic overlays) and `cape:` (capes). The plain ids used by the name table
(`stick`, `wood_pickaxe`, `cape`, ...) are the same names without a prefix.

### 2.2 Block ids are a separate registry

Blocks are registered separately from items; they have their own registry and name
table:

- Block name table: `%TEMP%\pebble_strings.txt:92864` onward -
  `airAirstoneStonecobbleCobblestonedirtDirtgrass_sidegrass_topgrassGrass BlocksandSandplanks ...`
- The block/material catalog is a 24-value-per-entry table. Example row
  (`_re/extracted/embedded_tables.jsonl:2001`):

  ```
  ["ore-glassvein","Glassvein",0,"Glass seams","thin cavity fans","fine translucent needles with thin edge flecks",1,[153,208,212],0.52,0,1.1,1,2,[1,2],[4,6],[1.5,0.45,0.9,0.8],[0.55,0.58,1],1.0,0.0,false,0,"Silica-rich stone or sandstone","Exposed cliffs to shallow","Stone"]
  ```

  (2,500 such array rows are in `_re/extracted/embedded_tables.jsonl`; a
  `block-cleftstone-paver` row is also visible at `%TEMP%\pebble_strings.txt:84878`.)
- The `Entry` struct has 24 elements; the visible field run is
  `%TEMP%\pebble_strings.txt:93011`:
  `Entryfamilysubtypeformtexturerarityrgbopacityglowtoolharvest_tieryield_rangedeposit_rangegearpickaxe_opacityfrictionblast_resistancefallsfuel_secondshabitatformationsound`
  and `:78560` repeats the tail ending in `struct Entry with 24 elements`.

`Entry` fields include `rarity`, `harvest_tier`, `yield_range`, `deposit_range`,
`friction`, `blast_resistance`, `falls`, `fuel_seconds`, `habitat`, `formation` and
`sound` - i.e. the block/item definition table carries most per-type gameplay data.

### 2.3 `BlockEdit` vs stack `id`

- `BlockEdit` is a block edit, not an item stack. It has 3 elements
  (`%TEMP%\pebble_strings.txt:87607` - `materialstruct BlockEdit with 3 elements`;
  `:87154` - `BlockEditmaterial`). `material` is one field; the other two field names
  are not visible in the dump (**unverified**).
- The string `state` was not found as a `BlockEdit` field name. The only
  `blockstate`/`stateblock` strings in the binary are graphics type names
  (`SamplerState`, `stateblock`, `block_state` in the HLSL/DXBC type list).
- `SavedStack.id` names an item; `BlockEdit.material` names a block material. The
  `edit_blocks` client message carries `edits` (`PROTOCOL.md:95`); `BlockEdit` is
  presumably the element type of that list (**unverified**).

### 2.4 Namespace string

`%TEMP%\pebble_strings.txt:92847` contains the single string `minecraft:pebble:` - a
resource namespace used with the asset lookup. No other namespace forms occur.

---

## 3. Catalogue by family

Counts from the local content checkout: `assets/textures/items/` 169 item textures,
`assets/textures/blocks/` 753 block textures, `assets/models/*.bbmodel` 287 models.
`assets/` is not committed to this repo.

### 3.1 Blocks

- Source of truth: `assets/textures/blocks/*` (753 files), block name table at
  `%TEMP%\pebble_strings.txt:92864`-`:92869`, material catalog
  (`_re/extracted/embedded_tables.jsonl:2001`).
- Examples from the block table: `air`, `stone`, `cobble`, `dirt`, `grass`,
  `sand`, `planks`, `wool`, `glass_red`, `obsidian`, `basalt`, `keep_bricks`,
  `candy_cane`, `chocolate_block`, `present`, `wreath`, `pumpkin`,
  `jack_o_lantern`, `gravestone`, `dead_log`, `slot_machine`.

### 3.2 Tools

- Name table (`%TEMP%\pebble_strings.txt:92840`-`:92842`) pairs ids with display
  names: `wood_pickaxewooden_pickaxeWooden Pickaxe`, `wood_axewooden_axeWooden Axe`,
  `stone_pickaxeStone Pickaxe`, `iron_pickaxeIron Pickaxe`, `iron_hoeIron Hoe`, and -
  further down the same table - `copper_pickaxeCopper Pickaxe`,
  `bone_pickaxeBone Pickaxe`, `crude_pickaxeCrude Pickaxe`.
- `xmas_candy_pickaxe` (`%TEMP%\pebble_strings.txt:88050`):
  `candy_cane_pickaxeCandy Canexmas_candy_pickaxeheld_candy_cane`
- Textures: `assets/textures/items/wood_pickaxe.png`, `stone_pickaxe.png`,
  `iron_pickaxe.png`, `xmas_candy_pickaxe.png` (plus `_axe`, `_shovel`, `_sword`,
  `_hoe` variants).

### 3.3 Armor

- Model names (`%TEMP%\pebble_strings.txt:84891`):
  `armor_leatherarmor_ironarmor_speedarmor_shell_redarmor_shell_green`
- Name table: `leather_helmetLeather Cap`, `leather_chestplateLeather Tunic`,
  `leather_leggingsLeather Pants`, `leather_bootsLeather Boots`,
  `iron_helmetIron Helmet`, `iron_chestplateIron Chestplate`, `iron_leggingsIron
  Leggings`, `iron_bootsIron Boots` (`%TEMP%\pebble_strings.txt:92840`).
- Armor slots (`%TEMP%\pebble_strings.txt:77699`):
  `Armor, headArmor, chestArmor, legsArmor, feet`
- Textures include `leather_*.png`, `iron_*.png`, `green_shell.png`,
  `red_shell.png`, `speed_boots.png`, `snow_head.png`, `snow_body.png`,
  `snow_boots.png`.
- The inventory screen also has "ghost" preview icons for empty equipment slots
  (`%TEMP%\pebble_strings.txt:86341`):
  `ghost_helmetiron_helmetghost_chestplateiron_chestplate...ghost_capecapeghost_lanternfairy_bottle...`

### 3.4 Potions

- 12 potion ids occur in the dump: `potion_healing`, `potion_regeneration`,
  `potion_swiftness`, `potion_leaping`, `potion_night_vision`,
  `potion_strength`, `potion_mana`, `potion_fire_resistance`,
  `potion_water_breathing`, `potion_poison`, `potion_resistance`,
  `potion_slow_fall`.
- Names and descriptions (`%TEMP%\pebble_strings.txt:92838`, repeated at `:86960`):

  ```
  potion_healingPotion of HealingHeals 4 hearts at once
  potion_regenerationPotion of RegenerationMends a heart every 3 s
  potion_swiftnessPotion of SwiftnessRun 30% faster
  potion_leapingPotion of LeapingJump higher, land softer
  potion_night_visionPotion of Night VisionSee in the dark
  potion_strengthPotion of StrengthHit 3 harder
  ```

  and `%TEMP%\pebble_strings.txt:88546`:

  ```
  potion_fire_resistancePotion of Fire ResistanceProtects against fire and lava
  potion_water_breathingPotion of Water BreathingBreathe underwater
  potion_poisonPotion of PoisonDeals damage over time
  potion_resistancePotion of ResistanceReduces incoming damage by 25%
  potion_slow_fallPotion of Slow FallingFall slowly and land safely
  ```

- The effect command (`%TEMP%\pebble_strings.txt:77253`):
  `Usage: /effect <healing|regeneration|swiftness|leaping|night_vision|strength|poison|clear> [seconds]`
- Textures: `assets/textures/items/potion_{healing,regeneration,swiftness,leaping,night_vision,strength,mana}.png`;
  the jar models are `assets/models/jar_liquid_*.bbmodel` (`jar_liquid_healing`,
  `..._regeneration`, `..._swiftness`, `..._leaping`, `..._night_vision`,
  `..._strength` per `%TEMP%\pebble_strings.txt:86961`).

### 3.5 Food

- Name table pairs: `appleApple`, `breadBread`, `pork_rawporkchopRaw Porkchop`,
  `pork_cookedcooked_porkchopCooked Porkchop`, `chocolate_barChocolate Bar`,
  `sugarSugar`, `wheatWheat` (`%TEMP%\pebble_strings.txt:92840`, `:92838`).
- Textures: `apple.png`, `bread.png`, `pork_raw.png`, `pork_cooked.png`,
  `chocolate_bar.png`, `sugar.png`, `wheat.png` in `assets/textures/items/`.
- Models include `assets/models/chocolate.bbmodel`.

### 3.6 Utility

From the name table (`%TEMP%\pebble_strings.txt:92840`-`:92842`) and item textures:

- `flint_and_steel` - "Flint and Steel"; `watering_can` - "Watering Can";
  `fishing_rod` - "Fishing Rod"; `minecart` - "Minecart"; `furnace` - "Furnace";
  `candle` - "Candle"; `tool_rack` - "Tool Rack"; `planter` - "Planter";
  `skybell` - "Skybell"; `wind_chime` - "Wind Chime"; `camera` - "Camera";
  `photo` - "Photo"; `map` - "Map"; `paper` - "Paper".
- Magic items: `magic_key` - "Magic Key"; `magic_mirror` - "Magic Mirror";
  `magic_dust` - "Magic Dust"; `magic_dye` - "Magic Dye"; `magical_pencil` -
  "Magical Pencil".
- Buckets: `bucket` - "Bucket", `bucket_water`/`water_bucket` - "Bucket of Water",
  `bucket_lava`/`lava_bucket` - "Bucket of Lava".
- `portal_wand` is a separate asset id (`%TEMP%\pebble_strings.txt:86358` -
  `items/portal_wand`; `:86359` - `items/portal_wand_hue_`).
- Wands: `wand_basic`, `wand_fire`/`fire_wand` - "Fire Wand", `wand_ice`/`ice_wand` -
  "Ice Wand" (`%TEMP%\pebble_strings.txt:92840`). The wand spell names are
  `HealingMagic BoltFireballFrost BoltSoul FireLightning`
  (`%TEMP%\pebble_strings.txt:77705`).

### 3.7 Rings

- Items: `bone_ring` - "Bone Ring", `ring_of_magic` - "Ring of Magic",
  `ring_of_healing` - "Ring of Healing" (`%TEMP%\pebble_strings.txt:92840`);
  components `ring_band` - "Ring" and `ring_gem` (`:92842`, `:86341`).
- Ring stats (`%TEMP%\pebble_strings.txt:87214`):
  `VitalitySorceryFocusMendingSwiftnessDelvingMightWardingFirewardSteadfastnessFortune`
- Ring name prefixes (`%TEMP%\pebble_strings.txt:87410`):
  `HaleArcaneFocusedSwiftDelver'sMightyFireproofSteadfastLucky` - used in the
  `"	 Ring of "` templates (`:87409`, `:87411`, `:87412`).
- The ring equipment slot is part of `Inventory` (`%TEMP%\pebble_strings.txt:78586`).

### 3.8 Trims

- Trim items in the name table: `world_trim` - "World Trim"
  (`%TEMP%\pebble_strings.txt:92842` - `ring_bandRingworld_trimWorld Trim`) and
  `mycelium_trim` (`:92840`).
- Trim display names (`%TEMP%\pebble_strings.txt:86349`):
  `World TrimBoundSoulboundHeart MendingMana MendingGold Mending`
- `%TEMP%\pebble_strings.txt:77431` contains `fBound Trim`.
- Trim textures: `assets/textures/items/mycelium_trim.png`, `gold_trim` /
  `silver_lining` block textures (`%TEMP%\pebble_strings.txt:87015`, `:93385`), and
  the `items/world_trim_` asset prefix (`:86347`).
- Player profile has a `trim_rewards` field (`%TEMP%\pebble_strings.txt:78566`).
- Command: see §8.

### 3.9 Capes

- Item id `cape` - display "Cape" (`%TEMP%\pebble_strings.txt:92840`:
  `wheatWheatCapemycelium_trim`).
- Shop grant `cape:snowfall` (`%TEMP%\pebble_strings.txt:78218`).
- Cape looks enum (`%TEMP%\pebble_strings.txt:87147`): `CapeLooknonesnowfall`.
- Cape textures/asset ids: `items/supporter_gold_cape`, `items/early_days_cape`,
  `items/pebble_cape`, `items/snowfall_cape` (`%TEMP%\pebble_strings.txt:88314` -
  `items/supporter_gold_capeitems/early_days_capeitems/pebble_capeitems/snowfall_cape`),
  plus `assets/textures/items/snowfall_cape.png`, `assets/models/cape.bbmodel`.
  Model paths repeat at `%TEMP%\pebble_strings.txt:93203`:
  `model/supporter_gold_capemodel/early_days_capemodel/pebble_capemodel/snowfall_cape`.
- Server message `tier_cape` and enum `TierCapeearly_days`
  (`PROTOCOL.md:133`; `%TEMP%\pebble_strings.txt:87146`).
- Supporter rewards string (`%TEMP%\pebble_strings.txt:78420`):
  `Gold Supporter PouchGold CapeEarly Days CapePebble CapeGolden PickaxeGolden Trophy`.

### 3.10 Cosmetics

- `cosmetic_*` models in `assets/models/`: `cosmetic_antlers`, `cosmetic_elf_boots`,
  `cosmetic_jumper`, `cosmetic_santa_hat`, `cosmetic_snow_body`,
  `cosmetic_snow_boots`, `cosmetic_snow_head`, `cosmetic_snowman_hat`,
  `cosmetic_snowman_scarf`, `cosmetic_wizard_hat`.
- Matching item textures: `xmas_antlers.png`, `xmas_elf_boots.png`,
  `xmas_jumper.png`, `xmas_santa_hat.png`, `snow_head.png`, `snow_body.png`,
  `snow_boots.png`, `snowman_hat.png`, `snowman_scarf.png`, `wizard_hat.png`.
- Cosmetic grants use the `cosmetic:` prefix (§2.1); `cosmetic` is also a
  `SavedStack`/`AuctionItem` field (§1.3).
- Keybind actions include `Insert Cosmetic`, `Apply Cosmetic`, `Remove Cosmetic`
  (`%TEMP%\pebble_strings.txt:87469`).

### 3.11 Collectibles

- Name table / textures: `soul` - "Soul", `dark_soul` - "Dark Soul",
  `heart_crystal` - "Heart Crystal", `soul_crystal` - "Soul Crystal",
  `mana_crystal`, `statue` - "Stone Statue", `trophy_gold` - "Gold Trophy",
  `trophy_silver` - "Silver Trophy", `trophy_copper` - "Copper Trophy",
  `magma_crystal` - "Magma Crystal", `eyeball` - "Eyeball",
  `golem_shield` - "Golem Shield" (`%TEMP%\pebble_strings.txt:92840`-`:92843`).
- Textures: `soul.png`, `dark_soul_anim1..5.png`, `heart_crystal.png`,
  `mana_crystal.png`, `statue.png`, `trophy_{gold,silver,copper}.png`,
  `magma_crystal.png`, `eyeball.png`, `golem_shield.png` in `assets/textures/items/`.
- Models: `heart_crystal.bbmodel`, `mana_crystal.bbmodel`, `statue.bbmodel`,
  `trophy_*.bbmodel`, `magma_crystal_*.bbmodel`.

### 3.12 Books, bottles, paintings

- Books: `book` - "Book", `written_book` - "Written Book", `old_book` - "Old Book",
  `book_of_healing` - "Book of Healing" (`%TEMP%\pebble_strings.txt:92840`).
  Protocol: `open_book`, `book_opened`, `shared_book` (`PROTOCOL.md:91`, `:121`).
- Bottles: `empty_bottle` - "Empty Bottle", `message_bottle` - "Message in a Bottle",
  `fairy_bottle` - "Fairy in a Bottle", `genie_bottle` - "Genie Bottle",
  `genie_bottle_full` (`%TEMP%\pebble_strings.txt:92841`, `:92840`).
  Protocol: `send_bottle`, `find_bottle`, `receive_bottle`, `seal`,
  `bottle_sent`, `bottle_returned`, `shore_bottle` (`PROTOCOL.md:91-92`, `:121`).
- Paintings/canvases: `canvas` - "Canvas", `canvas_2x1` - "Wide Canvas (2x1)",
  `canvas_1x2` - "Tall Canvas (1x2)", `canvas_2x2` - "Large Canvas (2x2)",
  `canvas_3x3` - "Grand Canvas (3x3)", `canvas_3x2` - "Long Canvas (3x2)"
  (`%TEMP%\pebble_strings.txt:92840`). `assets/paintings/` exists; protocol has
  `publish_painting`, `painting_shared`, `recent_paintings` (`PROTOCOL.md:90`, `:120`).

### 3.13 `pebble` / coin currency

- Coin items: `gold_coin` - "Gold Coin", `old_coin_a`, `old_coin_b`, `old_coin_c`,
  `coin_pouch` - "Coin Pouch" (`%TEMP%\pebble_strings.txt:92840`).
- The shop sells "Pebbles" as a coin product: `"kind": "coins"` at
  `%TEMP%\pebble_strings.txt:78123`, `:78131`, `:78139`; product names
  `"2,200 Pebbles"` (`:78132`) and `"3,600 Pebbles"` (`:78140`).
- Coin models: `assets/models/pebble_2x2.bbmodel`, `pebble_2x3.bbmodel`,
  `pebble_3x3.bbmodel`, `coin_2x2.bbmodel`, `coin_2x3.bbmodel`, `coin_3x3.bbmodel`.
- Protocol: server messages `pebble_showered` (`PROTOCOL.md:140`), client
  `pebble_shower` (`PROTOCOL.md:114`).

---

## 4. Item name table and its order

The binary contains a concatenated id → display-name table with no separators, split
across several string runs:

- Items: `%TEMP%\pebble_strings.txt:92840`-`:92844`. It starts:

  ```
  stickStickcoalCoalappleApplebreadBreadpork_rawporkchopRaw Porkchoppork_cookedcooked_porkchopCooked PorkchopboneBonearrowArrowbowBowBackpackQuiverwood_pickaxewooden_pickaxeWooden Pickaxe...
  ```

  and ends (line 92844) with `torch_redtorch_greentorch_bluetorch_purplecopper_ingotCopper
  Ingotingot_coppergold_ingotGold Ingotingot_golditems/torch`.

- Blocks: `%TEMP%\pebble_strings.txt:92864`-`:92869`, starting
  `airAirstoneStonecobbleCobblestonedirtDirtgrass_sidegrass_topgrassGrass BlocksandSandplanks...`

The table is order-sensitive: the assertion message at
`%TEMP%\pebble_strings.txt:92843` is `item ids out of order`. That is direct evidence
that the ids are kept in a defined registration order and validated.

Format details:

- Each entry is `id` (lowercase snake_case) immediately followed by the display name
  (Title Case, spaces allowed), e.g. `pork_rawporkchopRaw Porkchop` = id `pork_raw`,
  sprite `porkchop`, name `Raw Porkchop`.
- Some entries carry an extra sprite alias between id and name
  (`wood_pickaxewooden_pickaxeWooden Pickaxe`), others do not
  (`stone_pickaxeStone Pickaxe`).
- Some ids map to display strings without a separate sprite
  (`heart_crystalHeart Crystal`).

Asset naming is the practical id source of truth: `assets/textures/items/*.png`
(169 files) and `assets/models/*.bbmodel` (287 files) are named after the same ids
(`wood_pickaxe.png`, `xmas_candy_pickaxe.png`, `armor_iron.bbmodel`,
`cosmetic_santa_hat.bbmodel`, `trophy_gold.bbmodel`).

---

## 5. Durability, stack limits, rarity, gear effects

### 5.1 Durability / wear

Tooltips baked into the binary (`%TEMP%\pebble_strings.txt:93166`, adjacent to
`src/inventory.rs`) describe wear behaviour:

```
Cracks and chimes at 20% durability
Same block 5 times in a row: less wear
Stops before it breaks (sneak to force)
Soft blocks 8% faster, rock wears more
Less wear after a 30 s rest
Sparks when a hit costs extra wear
```

also `Cracks and chimes at 12% durability` and `Small hits do 8% less while new`.
`%TEMP%\pebble_strings.txt:77719` contains `Unbreakable Wand`. Exact per-item
durability values and the storage location (presumably `data` or a separate field) are
**unverified**.

### 5.2 Stack limits

No max-stack constant was recovered from the string table - **unverified**. Evidence
that stacks are normal gameplay: `n` counts up to 64 in shop grants
(`%TEMP%\pebble_strings.txt:78351`), UI actions `Add to Stack`, `Split Stack`,
`Drop Stack` (`:87469`), and the quiver capacity strings `Holds up to ` / ` Arrows`
(`:77695`-`:77697`).

### 5.3 Rarity / tier

- `Entry` (block/item definition) has a `rarity` field
  (`%TEMP%\pebble_strings.txt:93011`); items show a `Rarity: ` line in the UI
  (`:77722`, `:77868`).
- Jelly rarity enum: `CommonUncommonRareEpic` (`%TEMP%\pebble_strings.txt:77502`).
- Loot tiers: `/loot <family> [tier] [normal|stacks|single]`
  (`%TEMP%\pebble_strings.txt:87465`) and `6: bad, mid, good, better, best, rare.`
  (`:87469`).
- Capes are tiered: `tier_cape` server message and `TierCapeearly_days`
  (`PROTOCOL.md:133`; `%TEMP%\pebble_strings.txt:87146`).

### 5.4 Gear effects (`gear-effect-*`)

`_re/extracted/embedded_tables.jsonl` contains **1,000** `gear-effect-*` rows (802
with `"intrinsic": true`, 198 with `"intrinsic": false`). First row
(`_re/extracted/embedded_tables.jsonl:1`):

```
{"id": "gear-effect-silk-touch","name": "Silk Touch","description": "Recover the intact eligible block instead of its normal drops","intrinsic": true}
```

The same table also appears in the string dump (e.g.
`%TEMP%\pebble_strings.txt:78934` `gear-effect-trim-socket-wash`,
`:79075` `gear-effect-rationed-sweep`, `:79428` `gear-effect-nail-spring`).
Effects cover tool, armor, ring and movement behaviour, and many are phrased around
durability (e.g. `Spend more durability when cutting eligible ice immediately after a
hot action`, `%TEMP%\pebble_strings.txt:79066`).

---

## 6. Messages that move items

From `PROTOCOL.md` (message catalog recovered at `0x14212c098` client / following
block server, `PROTOCOL.md:85-86`). Client messages are requests, server messages are
notifications/replies.

| Message | Side | Evidence | Role |
|---|---|---|---|
| `get_ground_items` | C | `PROTOCOL.md:109` | ask for items on the floor |
| `drop_ground_item` | C | `PROTOCOL.md:109` | drop a stack |
| `mine_ground_item` | C | `PROTOCOL.md:110` | mine a ground item |
| `throw_ground_item` | C | `PROTOCOL.md:111` | throw a stack |
| `settle_ground_item` | C | `PROTOCOL.md:111` | let a stack settle |
| `take_ground_item` | C | `PROTOCOL.md:111` | pick a stack up |
| `release_ground_items` | C | `PROTOCOL.md:111` | with `ids` |
| `break_loot` | C | `PROTOCOL.md:109` | break a loot cell (`cell`, `state`, `living_mobs` follow it) |
| `edit_chest` | C | `PROTOCOL.md:97` | chest edit; field run `edit_chestgameeditslotitem` at `%TEMP%\pebble_strings.txt:87129` (`game`, `edit`, `slot`, `item`) |
| `shop_ask` | C | `PROTOCOL.md:114` | shop interaction with `act` |
| `folk_buy` | C | `PROTOCOL.md:108` | buy from a folk trader, field `buy` |
| `get_auction` / `auction_order` / `auction_claimed` | C | `PROTOCOL.md:92-93` | auction house requests |
| `ground_items` | S | `PROTOCOL.md:136` | full ground list |
| `ground_news` | S | `PROTOCOL.md:136` | ground delta |
| `ground_dropped` | S | `PROTOCOL.md:137` | a stack was dropped |
| `ground_taken` | S | `PROTOCOL.md:137` | a stack was picked up |
| `chests` / `chests_changed` / `chest_opened` / `chest_refused` / `chest_prepared` / `chest_committed` / `chest_slots` / `chest_edited` | S | `PROTOCOL.md:127-129` | chest container state updates |
| `shop_grants` / `shop_state` | S | `PROTOCOL.md:133` | shop grants and state |
| `auction_board` / `auction_declined` | S | `PROTOCOL.md:120` | auction responses |
| `dungeon_prize` | S | `PROTOCOL.md:136` | dungeon reward item |
| `supporter_reward` / `tier_cape` | S | `PROTOCOL.md:133` | supporter item/cape grants |

Supporting stack fields in drops (`%TEMP%\pebble_strings.txt:93348`):
`notehurtdmgcauseshotpushvhexignitesecsdiedposbigdropitemncoinsstackiddatatrimmat...` -
ground drops carry `item`, `n`, `coins`, `stack`, `id`, `data`, `trim`, `mat`.
Saved drops (`%TEMP%\pebble_strings.txt:93016`):
`SavedDropstackvelcauldron_dropInTransititemfromto`.

---

## 7. Material families (`src/metals.rs`)

`src/metals.rs` is a real source module in the binary (`src/metals.rs` appears at
`%TEMP%\pebble_strings.txt:78515`, `:88532`). The material table is dumped as one
concatenated id/display-name run at `%TEMP%\pebble_strings.txt:88531` (820 chars,
repeated with the server address at `:87213`). The 49 pairs are:

```
iron Iron, gold Gold, copper Copper, tin Tin, manganese Manganese, zinc Zinc,
silver Silver, platinum Platinum, ignatius Ignatius, shadow_iron Shadow Iron,
lemurite Lemurite, midasium Midasium, vyroxeres Vyroxeres, ceruclase Ceruclase,
adluorite Adluorite, kalendrite Kalendrite, vulcanite Vulcanite, sanguinite Sanguinite,
prometheum Prometheum, deep_iron Deep Iron, infusolium Infusolium, oureclase Oureclase,
aredrite Aredrite, astral_silver Astral Silver, carmot Carmot, mithril Mithril,
rubracium Rubracium, orichalcum Orichalcum, adamantine Adamantine, atlarus Atlarus,
eximite Eximite, meutoite Meutoite, sulfur Sulfur, bronze Bronze, hepatizon Hepatizon,
angmallen Angmallen, damascus_steel Damascus Steel, steel Steel, brass Brass,
electrum Electrum, shadow_steel Shadow Steel, inolashite Inolashite,
amordrine Amordrine, black_steel Black Steel, quicksilver Quicksilver,
haderoth Haderoth, celenegil Celenegil, tartarite Tartarite, desichalkos Desichalkos
```

`mat` in `SavedStack`/`AuctionItem` is presumably an index into this table, but the
encoding is **unverified**. Note the game also has a separate block material catalog
(`src/material_catalog.rs`, `%TEMP%\pebble_strings.txt:84879` -
`bundled material catalog is valid`, rows such as `_re/extracted/embedded_tables.jsonl:2001`).

---

## 8. Trim ids (`src/trims.rs`)

`src/trims.rs` appears at `%TEMP%\pebble_strings.txt:78730`, `:88573`, `:93445`.
Trims are applied to gear and stored in the stack's `trim` field.

- Command (`%TEMP%\pebble_strings.txt:77453`):

  ```
  cUsage: /trim <effect-id|world|bound|none> [hand|armor|shield|ring|cape|all]
  ```

  So the accepted trim identifiers are `none`, `world`, `bound`, or a gear-effect id
  (`gear-effect-*`, §5.4), and the target slots are `hand`, `armor`, `shield`, `ring`,
  `cape`, `all`.
- Result strings (`%TEMP%\pebble_strings.txt:77455`):
  `7Nothing to change (tools, weapons, shields and armor take trims).trim_ontrim_offthing`
  - i.e. trims attach to tools, weapons, shields and armor; `trim_on`/`trim_off` are
  the toggle ids.
- Trim display names found in the dump (`%TEMP%\pebble_strings.txt:86349`):
  `World Trim`, `Bound`, `Soulbound`, `Heart Mending`, `Mana Mending`,
  `Gold Mending`. `%TEMP%\pebble_strings.txt:77431` has `fBound Trim`.
- Keybind actions `Remove Trim` / `Apply Trim` (`%TEMP%\pebble_strings.txt:87469`).
- The exact `Trim` enum (all ids and their numeric values) is **unverified** - it
  would need the decompiled `src/trims.rs` counterpart.

---

## 9. Unverified / open questions

- Field types of `SavedStack`/`AuctionItem` (string vs numeric id, integer widths).
- `data` bit usage - no masks or meanings recovered from strings.
- `origin`, `surface_style`, `armor_style` value enums.
- The 3 unrecovered `AuctionItem` field names; the 2 unrecovered `Inventory` fields;
  the 2 unrecovered `BlockEdit` field names.
- Per-item max stack size and durability values.
- Trim enum table and material index encoding.
- Binary Ninja decompilation of the `src/items.rs` / `src/inventory.rs` /
  `src/trims.rs` / `src/metals.rs` counterparts - attempted, but the headless BN
  server exited with code 1 while opening `Pebble.exe` in this environment.

# Pebble player skins and appearances (build 2026121207)

Target: installed client `%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe` (SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`), its `assets/` tree, the repo
docs/findings, `%TEMP%\pebble_strings.txt` and the private captures under `_re/captures/` (read-only;
no client state changed). Offsets marked **exe @** are byte offsets in the installed binary.

## Executive summary

- **There is no selectable avatar "skin" system and no "Pebble skin".** A player has exactly one
  model (`assets/models/player.bbmodel`, 14 elements, 64x64 `player.png`) plus 13 customizable
  appearance fields, equipment, a cape and cosmetic overlays.
- The strings `Pebble Skin`, `Pebble skin` and `pebble_skin` **do not occur anywhere in the installed
  binary** (byte scan). The only place "Pebble" and "skin" meet is the **Pebble Cape's `void_skin`
  shader**: `// The Pebble Cape's wearer (tier_capes.rs mark_void): drawn all over as`
  (`_re/extracted/shader_02_0x21a2bfd.wgsl:16`).
- **What "Pebble" actually denotes:** the **Pebble Cape** (a tier cape, with the void-skin visual),
  the **`pebble` name style**, the **Pebbles currency**, and pebble-named world/terrain content.
  None of these is a player skin, and `pebble` is not one of the skin-color options.
- The nearest legitimate reading of "Pebble skin" is the **Pebble Cape**: it is a special outfit
  effect that repaints the whole wearer as the void dimension's sky, not a selectable body/avatar.

## 1. What a player can look like

### 1.1 One model, one texture

`assets/models/player.bbmodel` declares 14 cube elements and a single 64x64 texture:

```
elements: body, head, pupil_r, pupil_l, eyelid_r, eyelid_l, right_sleeve, right_hand,
          left_sleeve, left_hand, right_leg, right_foot, left_leg, left_foot
textures: player.png   resolution: 64x64
```

There is no second player model, no skin pack and no per-account avatar model. The only other
player-related model paths are internal variants:
`%TEMP%\pebble_strings.txt:88048` `model/player_local/0round_eyelids` and `:88594`
`model/player_local/0PEBBLE_TRAVEL`. The latter is the travel/loading tag, not a skin:
`_re/extracted/panic_anchors.txt:1331` has `PEBBLE_TRAVEL	loadbar:  took`.

The bundled `assets/packs/local/FA+Player-v1.1.zip` is an OptiFine/EMF animation pack and
explicitly supplies no appearance:
`assets/packs/README.md:19` `Only the motion is used: the pack's models and textures are not.`

### 1.2 The character editor (the only thing the game calls "skin")

`settings.json` holds one `character` object (13 fields) and `character_customized`
(`docs/CHARACTER.md:35-54`, `.opencode-findings/character-data.md:22-29`). The serde field table is
the literal at VA `0x1421552f2`:

```
0x1421552f2  'eye_shapeear_sizenose_sizeeye_colorhair_colorskin_colorhair_typeshirt_colorboot_colorbrowsmouthleft_handedbeard'
```

The only "skin" field is `skin_color` (3 bits, bits 12-14 of the packed `look` u32,
`docs/CHARACTER.md:111`). The UI labels are 8 contiguous literals
(`%TEMP%\pebble_strings.txt:88046`):

```
PeachSandRoseOliveGoldenUmberDeep brownDeep umber
```

No `Pebble` option exists. (`docs/SAVES.md:132` lists 7 of the 8 labels, omitting `Rose`; traffic
max is 7, `_re/lookdec.txt:7` `skin max 7`, so the 8th entry is valid but unobserved.) The other
option lists (same string dump, lines 77960-77965 and 88044-88048) are:

| field | labels found |
|---|---|
| `eye_shape` | 3 (UI "Eye shape") |
| `ear_size` | 4 max |
| `nose_size` | 4 max |
| `eye_color` | Dark brown, Hazel, Amber, Green, Blue, Gray, Violet |
| `hair_color` | Black, Chestnut, Blond, Rose, Teal, Plum (+ Copper/Silver literals nearby; list may be incomplete) |
| `skin_color` | Peach, Sand, Rose, Olive, Golden, Umber, Deep brown, Deep umber |
| `hair_type` | Cropped, Side sweep, Curls, Long, Shaved, Spikes, Mohawk |
| `shirt_color` | Fern, Burgundy, Indigo, Ochre, Teal, Plum, Charcoal, Linen |
| `boot_color` | Chestnut, Walnut, Black, Tan, Oxide, Slate |
| `brows` | None, Thin, Bushy, Unibrow |
| `mouth` | Smile, Frown, Smirk, Open, Flat |
| `left_handed` | bool, not packed into `look` |
| `beard` | Short, Stubbly, Mutton chops, Goatee |

The full appearance travels as one `look` u32 (`outfit`/`outfits`, `publish_head_look`,
`player_head_look`), layout in `docs/CHARACTER.md:99-117`.

## 2. Capes - where "Pebble" is real

### 2.1 `Pebble` is a cape/name tier

The only `plain/gold/pebble` enum in the binary is `NameStyle`
(**exe @0x220dad1**: `NameStyleplaingoldpebble`, `%TEMP%\pebble_strings.txt:87131`), used by
`Styled { style }` (`:87132` `Styledstyle`) and the `name_styles` message.

The server-to-client `wearing` cape uses the same three values in traffic
(`.opencode-findings/supporter-protocol.md:60-78`):

```
_re/captures/session-20261213-022347.log:161  {"type":"wearing","players":[...{"id":"f24e…","cape":"pebble"}]}
handshake.log:31                              {"type":"wearing","players":[...{"id":"7177…","cape":"gold"}...]}
```

Counts over all `_re/captures/*.log`: `plain` 609, `gold` 109, `none` 37, `pebble` 2. The client's
own C→S `wearing` is a different enum, `CapeLook` = `none | snowfall`
(`%TEMP%\pebble_strings.txt:87147` `CapeLooknonesnowfall`), and it sends `none`
(`handshake.log:55` `{"type":"wearing","cape":"none"}`). A third enum, `TierCape`, is
`early_days | pebble` (`:87146` `TierCapeearly_days`; `.opencode-findings/supporter-protocol.md:68`
records the enum table at VA `0x142210488` as exactly `early_days` and `pebble`), delivered by the
`tier_cape` server message (`PROTOCOL.md:298`).

### 2.2 The Pebble Cape is a special outfit, not a skin

Supporter rewards text (**exe @0x1f465bc**):

```
Gold Supporter PouchGold CapeEarly Days CapePebble CapeGolden PickaxeGolden Trophy
```

Cape asset ids and model paths (`%TEMP%\pebble_strings.txt:88314`, `:93203`; **exe @0x1fa822c**):

```
items/supporter_gold_capeitems/early_days_capeitems/pebble_capeitems/snowfall_cape
model/supporter_gold_capemodel/early_days_capemodel/pebble_capemodel/snowfall_cape
```

The Pebble Cape's wearer is repainted with the void dimension's sky effect:

```
_re/extracted/shader_02_0x21a2bfd.wgsl:16   // The Pebble Cape's wearer (tier_capes.rs mark_void): drawn all over as
                                            // the void's sky (void_skin.wgsl), as the void dimension's sky turns with
_re/extracted/shader_02_0x21a2bfd.wgsl:1237 // The void, painted onto a figure (the Pebble Cape's wearer, tier_capes.rs):
_re/extracted/shader_01_0x219416f.wgsl:128   // the Pebble Cape's wearer, the void all over (tier_capes.rs)
```

That is a cape-driven visual override of the existing figure - the closest thing to a "Pebble
skin" - not a separate avatar or a selectable skin. The `pebble` name style is also used by staff
and server announcements (`_re/captures/session-20261212-230752.log:1184`,
`session-20261213-032639.log:2520`), which is why it can look like a "Pebble identity".

### 2.3 Cape assets actually shipped

`assets/models/cape.bbmodel`, `cape.png`, `cape_cloth.png` and
`assets/textures/items/{cape,snowfall_cape}.png` exist. No `pebble_cape.png` file is shipped in
2026121207's `assets/`; only the binary's path strings reference it (whether it is embedded or
generated from `cape.png` is **unverified**).

## 3. Cosmetics (overlays, not skins)

11 cosmetic grants exist in the shop strings (`%TEMP%\pebble_strings.txt:78153-78331`):
`santa_hat`, `reindeer_antlers`, `christmas_jumper`, `elf_boots`, `candy_cane_pickaxe`,
`wizard_hat`, `snowman_hat`, `snowman_scarf`, `snow_head`, `snow_body`, `snow_boots`.
Models: `assets/models/cosmetic_*.bbmodel` (`docs/ITEMS.md:314-326`). They are worn on top of the
player model; none is named Pebble.

## 4. Other things called "skin" - none is a player skin

| string | what it is | evidence |
|---|---|---|
| `head_skins` | texture/asset name used by the player-head block renderer (next to `src/head_model.rs`) | `%TEMP%\pebble_strings.txt:87990`; **exe @0x1fb4e28**; `_re/extracted/panic_anchors.txt:1025` |
| `fx/skin` | particle texture for the void-skin cape effect | `%TEMP%\pebble_strings.txt:86342` `...fx/heart_whitefx/skin` |
| `blocks/stone_skin_`, `blocks/planks_skin_`, `blocks/leaves_skin_` | block texture variants (`stone_skin_alien.png`, `planks_skin_pile.png`, …) | `%TEMP%\pebble_strings.txt:84888-84890`; installed `assets/textures/blocks/` |
| `Snowdrift Skin` | a gear effect, not an avatar skin | `_re/extracted/embedded_tables.jsonl:439` `{"id": "gear-effect-snowdrift-skin","name": "Snowdrift Skin",...}` |
| `Pebbles` | coin currency; `pebble_2x2/2x3/3x3.bbmodel` are coin models | `docs/ITEMS.md:358-368`; shop JSON `%TEMP%\pebble_strings.txt:78112` |
| `Pebble Charge`, `Pebble Volley`, `Recall Pebble`, `Pebblebell Markers`, `Pebbled Dots`, … | gear/world-generation feature names | `_re/extracted/embedded_tables.jsonl:591,1382,1610,1794,1114` |

The shop sells cosmetics and the `cape:snowfall` grant - no `skin` product
(`%TEMP%\pebble_strings.txt:78218`, `78264-78331`).

## 5. Wire tags that carry appearance

| tag | direction | carries |
|---|---|---|
| `outfits` / `outfit` | S→C / C→S | `look` u32, `left`, held/armor/shield/back items |
| `wearing` | S→C / C→S | cape (`plain/gold/pebble` seen S→C; `none/snowfall` for CapeLook C→S) |
| `name_styles` | S→C | `style` = `plain/gold/pebble` |
| `tier_cape` | S→C | `cape` = `early_days/pebble` |
| `publish_head_look` / `player_head_look` | C→S / S→C | the packed `look` for player-head items |

`PROTOCOL.md:297-299` lists `name_styles`, `tier_cape`, `wearing`, `outfits`.

## 6. Verified vs unverified

| claim | status |
|---|---|
| No `Pebble Skin`/`pebble_skin` string in build 2026121207 | **verified** (byte scan) |
| One player model, 13 appearance fields, 8 skin-color labels, no Pebble option | **verified** (assets + strings) |
| `NameStyle = plain/gold/pebble`; `pebble` cape observed on the wire | **verified** (exe strings + capture) |
| `TierCape = early_days/pebble`, `CapeLook = none/snowfall` | **verified enum tables** (prior BN analysis) |
| Pebble Cape applies the void-skin shader to its wearer | **verified** (shader comments + code path names) |
| Exact Rust type of `Worn.cape` (whether it is `NameStyle`) | **unverified** (values and enum literals match) |
| Whether `tier_cape` actually equips the cape / records `tier_capes_received` | **unverified** (handler not traced) |
| Source of `pebble_cape.png` (embedded vs recolored `cape.png`) | **unverified** (no shipped file) |
| `head_skins` exact consumer | **unverified** (name sits beside `src/head_model.rs`) |

## 7. References

- `docs/CHARACTER.md:35-54,99-117,408-421` - appearance fields, `look` layout, render assets.
- `.opencode-findings/character-data.md:22-29,123-136` - settings schema and field table.
- `.opencode-findings/supporter-protocol.md:24-30,60-78` - `NameStyle`, cape, `tier_cape`, `CapeLook`.
- `docs/ITEMS.md:297-326,358-368` - capes, cosmetics, Pebbles currency.
- `PROTOCOL.md:283-299` - server tag table.
- `_re/extracted/shader_02_0x21a2bfd.wgsl:16-20,1237-1247`; `shader_01_0x219416f.wgsl:128` - Pebble Cape void skin.
- Installed exe offsets: `Pebble Cape` @0x1f465bc, `items/pebble_cape` @0x1fa822c, `NameStyle…` @0x220dad1,
  `TierCape…CapeLook…` @0x220e0a8, `head_skins` @0x1fb4e28, `player_local` @0x1fbafd8.
- Captures: `handshake.log:31,55`; `session-20261213-022347.log:154,161`.
- Reproduce the negative: read the installed exe as ASCII and search for `Pebble Skin` / `pebble_skin`
  (read-only; no modification).

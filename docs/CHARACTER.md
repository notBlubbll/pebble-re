# Character and appearance format

How Pebble stores, packs, sends and renders a player's appearance. All binary
addresses are image-base VAs (`0x140000000` base, matching `_re/FINDINGS.md`).
Everything below is from the shipped `Pebble.exe` (SHA256
`5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`), the
`assets/` tree, or captured traffic in `_re/captures/*.log`.

**Headline:** appearance persists in exactly one place, the `character` object
in `%APPDATA%\Pebble\settings.json`. On the wire it travels as one packed `u32`
named `look` (12 fields, 2/3 bits each, LSB-first, exactly 32 bits).
`left_handed` is *not* in `look`; it travels as the separate `left` bool of an
outfit. There is no per-world or per-account appearance storage.

---

## 1. `settings.json` → `character`

The settings file is `<config>/settings.json`; the path literal is
`0x142156fa0` (`'settings.json'`). The `character` object sits beside
`character_customized` in the same JSON document. The settings key pool at
`0x141f38d40` lists `…player_name character character_customized …
eye_shape ear_size … beard…` (file offset `0x1f37340`).

The serde field table for the appearance struct is the plain string at
`0x1421552f2` (13 names, in this order):

```
0x1421552f2  'eye_shapeear_sizenose_sizeeye_colorhair_colorskin_colorhair_typeshirt_colorboot_colorbrowsmouthleft_handedbeard'
0x142154ff3  'character_customizedchat_filtersvoice_modemicrophone_volume…'
```

### 1.1 Keys

`character` has 13 fields: 12 `u8` numbers and one bool. The live sample is
`_re/settings.backup.json:23-37`; the observed maxima are from
`_re/lookdec.txt` (127 distinct `look` values seen in traffic); the labels are
from the UI string lists documented in `docs/SAVES.md:125-139`.

| key | type | live value | max seen in `look` traffic | option labels found in the binary |
|---|---|---|---|---|
| `eye_shape` | int | `1` | 2 | "Eye shape" (3 options implied) |
| `ear_size` | int | `2` | 3 | "Ear size" (≥4 options) |
| `nose_size` | int | `2` | 3 | "Nose size" (≥4 options) |
| `eye_color` | int | `3` | 6 | Dark brown, Hazel, Amber, Green, Blue, Gray, Violet |
| `hair_color` | int | `4` | 7 | Black, Chestnut, Blond, Rose, Teal, Plum (list may be incomplete) |
| `skin_color` | int | `3` | 7 | Peach, Sand, Olive, Golden, Umber, Deep brown, Deep umber |
| `hair_type` | int | `4` | 7 | Cropped, Side sweep, Curls, Long, Shaved, Spikes, Mohawk |
| `shirt_color` | int | `2` | 7 | Fern, Burgundy, Indigo, Ochre, Charcoal, Linen (list may be incomplete) |
| `boot_color` | int | `4` | 5 | six entries in the same list family |
| `brows` | int | `0` | 3 | None, Thin, Bushy, Unibrow |
| `mouth` | int | `4` | 4 | Smile, Frown, Smirk, Open (`Flat` also appears) |
| `left_handed` | bool | `false` | — (not packed) | — |
| `beard` | int | `0` | 6 | Short, Stubbly, Mutton chops, Goatee |

`character_customized` is a bool on disk (`docs/SAVES.md:108`). In memory it is
a tri-state: `2` means "not customised" (`_re/ghidra_at.txt:156-168`).

### 1.2 Defaults and repair on load

There are no fixed default constants for the 13 fields that this analysis
found. The settings loader `FUN_140d1b280` repairs a loaded appearance in two
ways (`_re/ghidra_at.txt:169-176`):

```c
if (2 < bStack_134) { bStack_134 = 0; }   /* eye_shape > 2 -> 0 */
if (6 < bStack_129) { bStack_129 = 0; }   /* beard     > 6 -> 0 */
```

Every other field is taken verbatim from JSON (a `u8`, so 0-255 in the file).
When `character_customized` is `2` (not customised), the loader also checks the
whole appearance for zeroes and re-rolls it randomly; the random bounds appear
as `rand*3`, `rand*7`, `rand*6`, `rand*5` sites (`_re/ghidra_at.txt:157-168`,
`:430-460`). The exact per-field rolls are **unverified**.

The settings serializer `FUN_140d1bd80` writes `character` and then, unless
the flag is `2`, `character_customized` (`_re/ghidra_at.txt:504`).

### 1.3 Nothing else stores appearance

| file | contents | carries appearance? |
|---|---|---|
| `settings.json` | all settings incl. `character` | **yes** |
| `multiplayer\account-<64hex>.json` | `{"name","token"}` | no |
| `multiplayer\install-id` | 32 hex | no |
| world `player.json` | `PlayerSave` (37 fields) | no |

`PlayerSave` has no `character`/`look` member (`_re/FINDINGS.md`,
`docs/SAVES.md`); appearance is global, not per-world.

---

## 2. The packed `look` integer

`look` is a `u32` on the wire and in the outfit struct. 32 bits are fully used:
12 fields, LSB-first, in the same order as the serde field table minus
`left_handed`.

### 2.1 Bit layout

Masks below are verbatim from the look decoder's HLIL (BN HLIL of
`0x140d6f260`; same body in `_re/decompiled/look_decode__140d6f260.c:35-50`):

| bits | mask | width | field |
|---|---|---|---|
| 0-1 | `& 3` | 2 | `eye_shape` |
| 2-3 | `>> 2 & 3` | 2 | `ear_size` |
| 4-5 | `>> 4 & 3` | 2 | `nose_size` |
| 6-8 | `>> 6 & 7` | 3 | `eye_color` |
| 9-11 | `>> 9 & 7` | 3 | `hair_color` |
| 12-14 | `>> 0xc & 7` | 3 | `skin_color` |
| 15-17 | `>> 0xf & 7` | 3 | `hair_type` |
| 18-20 | `>> 0x12 & 7` | 3 | `shirt_color` |
| 21-23 | `>> 0x15 & 7` | 3 | `boot_color` |
| 24-25 | `>> 0x18 & 3` | 2 | `brows` |
| 26-28 | `>> 0x1a & 7` | 3 | `mouth` |
| 29-31 | `>> 0x1d` (byte) | 3 | `beard` |

In the `Appearance` struct itself the fields sit at `+0` `left_handed`
(bool, never packed), `+1` `eye_shape`, `+2` `ear_size`, `+3` `nose_size`,
`+4` `eye_color`, `+5` `hair_color`, `+6` `skin_color`, `+7` `hair_type`,
`+8` `shirt_color`, `+9` `boot_color`, `+0xa` `brows`, `+0xb` `mouth`,
`+0xc` `beard` (serde `Serialize` impl at `0x140cfc730`).

The decoder HLIL, verbatim:

```
int32_t rax = *(arg4 + 0x10)
char var_74_1 = rax.b & 3
uint8_t var_73_1 = rax.b u>> 2 & 3
uint8_t var_72_1 = rax.b u>> 4 & 3
uint8_t var_71_1 = (rax u>> 6).b & 7
uint8_t var_70_1 = (rax u>> 9).b & 7
uint8_t var_6f_1 = (rax u>> 0xc).b & 7
uint8_t var_6e_1 = (rax u>> 0xf).b & 7
uint8_t var_6d_1 = (rax u>> 0x12).b & 7
uint8_t var_6c_1 = (rax u>> 0x15).b & 7
uint8_t var_6b_1 = (rax u>> 0x18).b & 3
uint8_t var_6a_1 = (rax u>> 0x1a).b & 7
uint8_t var_69_1 = (rax u>> 0x1d).b
```

### 2.2 Decode function

- `FUN_140d6f260` at `0x140d6f260` (`_re/decompiled/look_decode__140d6f260.c`).
  It reads the `u32` from `param_4 + 0x10`, masks the fields above, and passes
  the 12 bytes plus a left-handed byte to the head-mesh builder
  `FUN_140d58430` (`0x140d58430`).
- The mesh builder clamps out-of-range fields before indexing its tables
  (`_re/decompiled/head_mesh_clamp__140d58430.c:152-188`): `> 7 -> row 0` for
  hair/skin/shirt, `> 6 -> row 0` for boot, `hair_type >= 7 -> row 7`.

### 2.3 Encode function

The encode side is inlined in the outfit builder. The function starts at
`0x140ff1940`; its shift chain is the only place in `.text` containing the
ordered immediates `2, 4, 6, 9, 12, 15, 18, 21, 24, 26, 29` (found by scanning
all `shl reg, imm` instructions). Verbatim disassembly:

```
0x140ff197f  movzx   r15d, byte [r14+0x2]
0x140ff1984  movzx   r12d, byte [r14+0x3]
0x140ff1989  movzx   ebp, byte [r14+0x4]
0x140ff198e  movzx   ebx, byte [r14+0x5]
0x140ff1993  movzx   r11d, byte [r14+0x6]
0x140ff1998  movzx   eax, byte [r14+0x7]
0x140ff199d  movzx   r10d, byte [r14+0x8]
0x140ff19a2  movzx   r9d, byte [r14+0x9]
0x140ff19a7  movzx   r8d, byte [r14+0xa]
0x140ff19ac  movzx   edx, byte [r14+0xb]
0x140ff19b1  movzx   ecx, byte [r14+0xc]
0x140ff19b6  movzx   r14d, byte [r14+0x1]
0x140ff19bb  and     r14d, 0x3
0x140ff19bf  and     r15d, 0x3
0x140ff19c3  lea     r14d, [r14+r15*4]
0x140ff19c7  shl     r12d, 0x4
0x140ff19cb  and     r12d, 0x30
0x140ff19cf  or      r12d, r14d
0x140ff19d2  and     ebp, 0x7
0x140ff19d5  shl     ebp, 0x6
0x140ff19d8  or      ebp, r12d
0x140ff19db  and     ebx, 0x7
0x140ff19de  shl     ebx, 0x9
0x140ff19e1  or      ebx, ebp
0x140ff19e3  and     r11d, 0x7
0x140ff19e7  shl     r11d, 0xc
0x140ff19eb  or      r11d, ebx
0x140ff19ee  and     eax, 0x7
0x140ff19f1  shl     eax, 0xf
0x140ff19f4  or      eax, r11d
0x140ff19f7  and     r10d, 0x7
0x140ff19fb  shl     r10d, 0x12
0x140ff19ff  and     r9d, 0x7
0x140ff1a03  shl     r9d, 0x15
0x140ff1a07  or      r9d, r10d
0x140ff1a0a  and     r8d, 0x3
0x140ff1a0e  shl     r8d, 0x18
0x140ff1a12  or      r8d, r9d
0x140ff1a15  and     edx, 0x7
0x140ff1a18  shl     edx, 0x1a
0x140ff1a1b  or      edx, r8d
0x140ff1a1e  shl     ecx, 0x1d
0x140ff1a21  or      ecx, edx
0x140ff1a23  or      ecx, eax
0x140ff1a25  mov     dword [rsi+0x40], ecx
```

It reads bytes `+1` through `+0xc` of the struct at `[arg2+0x48]` and never
reads `+0`. The masks line up with the layout above, so `+0` is the one field
not packed into `look`; since `left_handed` travels separately as `left`, `+0`
is most plausibly `left_handed` (**interpretation**, the byte at `+0` is not
proven). The result is stored at `[rsi+0x40]` of the output outfit struct.

### 2.4 Worked examples

All four values named in traffic, decoded with the table above:

| `look` | hex | eye_shape | ear | nose | eye_color | hair_color | skin | hair_type | shirt | boot | brows | mouth | beard |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 243970132 | `0x0e8ab054` | 0 | 1 | 1 | 1 | 0 | 3 | 5 | 2 | 4 | 2 | 3 | 0 |
| 4194837 | `0x00400215` | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 2 | 0 | 0 | 0 |
| 223883176 | `0x0d582fa8` | 0 | 2 | 2 | 6 | 7 | 2 | 0 | 6 | 2 | 1 | 3 | 0 |
| 106246017 | `0x06552f81` | 1 | 0 | 0 | 6 | 7 | 2 | 2 | 5 | 2 | 2 | 1 | 0 |

Where they came from:

- `243970132` is the local player's look published in the handshake
  (`_re/captures/handshake.log:72`) and again in a later session
  (`_re/captures/session-20261212-224756.log:273`), and sent back by the server
  after publishing (`session-20261212-224756.log:282`).
- `4194837` belongs to player `d78eb8322c78876f235408fa984849ed`
  (`handshake.log:47`, repeated at `session-20261212-224756.log:317,324,342`).
- `223883176` and `106246017` belong to players
  `223beb6159ed82ef0837d1da279a91c6` and `99c4c3bd5384ed7bc2da51cf8927a9bb`,
  both in the same `outfits` frame (`session-20261212-224756.log:162`).

A useful check of the encoder: `277493994` (`0x108a38ea`) decodes to
`eye_shape 2, ear 2, nose 2, eye_color 3, hair_color 4, skin 3, hair_type 4,
shirt 2, boot 4, brows 0, mouth 4, beard 0`, which is exactly the character in
`_re/settings.backup.json:23-37`. `277493993` is the same value with
`eye_shape 1`.

### 2.5 Observed maxima

Over 127 distinct looks (4817 occurrences in `_re/captures/*.log`,
`_re/looks.py`): `eye_shape 2, ear 3, nose 3, eye_color 6, hair_color 7,
skin 7, hair_type 7, shirt 7, boot 5, brows 3, mouth 4, beard 6`
(`_re/lookdec.txt:1-13`). Every value fits its width, and `mouth`/`beard`
genuinely use their third bit. Some maxima exceed the documented UI option
counts (e.g. `hair_type 7`), so out-of-range rows are reachable from the wire
and are handled by the clamps in §4.

### 2.6 Stability across sessions

The encoding is deterministic; the number changes only when the character
changes.

- Same character, different sessions: `243970132` is published in the
  handshake and again 8 minutes later (`handshake.log:72`,
  `session-20261212-224756.log:273`). `277493993` appears in two consecutive
  sessions (`session-20261212-230234.log:295`,
  `session-20261212-230752.log:276`).
- After an edit: the next session publishes `277493994`
  (`session-20261213-004531.log:468`), exactly one field (`eye_shape`) higher.
- Other players keep their look too: `4194837` for the same player id in
  `handshake.log:47` and `session-20261212-224756.log:317`.

The server also stores published head looks: after the client publishes
`243970132`, `player_head_look` returns it for the owner
(`session-20261212-224756.log:282`); before any publish the same message
carries `look: null` (`handshake.log:59`).

---

## 3. Messages carrying appearance

Directions: S→C server to client, C→S client to server. Message names are from
`PROTOCOL.md:93-94,104-105,123,134`.

| dir | message | fields | meaning |
|---|---|---|---|
| S→C | `outfits` | `players:[{id, outfit:{held, armor[4], shield, shield_out, back, look, left}}]` | live appearance of other players |
| C→S | `outfit` | `{outfit:{held, armor[4], …, look, left}}` | the local player's own outfit/look |
| S→C | `wearing` | `players:[{id, cape}]` | cape per player |
| C→S | `wearing` | `{cape}` | local cape choice (`"none"` in the capture) |
| C→S | `publish_head_look` | `{look: u32}` | upload your look for the head-item feature |
| C→S | `get_player_head_look` | `{owner: <id>}` | ask for a stored head look |
| S→C | `player_head_look` | `{owner: <id>, look: u32 \| null}` | stored head look, `null` if never published |
| C→S | `get_player_heads` | `{realm}` (request) | list placed player heads |
| S→C | `player_heads` | `{realm, heads, next}` | paginated placed-head list |

Serde element counts in the binary: `Outfits with 1 element`
(`0x142148d96`), `Wearing with 1 element` (`0x142148f6e`), `PlayerHeadLook
with 2 elements` (`0x14214a736`), `PlayerHeads with 3 elements`
(`0x14214a78b`), `PlayerHead with 4 elements` (`0x142147a60`), `RealmHead
with 5 elements` (`0x142146ca5`). `player_head_look.look` is an
`Option<u32>` (`ServerMessage::PlayerHeadLookNone` / `Some` variants at
`0x142138c26`).

### 3.1 `outfit` / `outfits`

`Outfit` fields, all observed in traffic:

- `held` — item in hand, `{id, data, mat, trim}` (`{"held":{"id":355}}`).
- `armor` — exactly four slots; an empty slot is `{}`
  (`"armor":[{},{"id":282,"mat":57850},…]`).
- `shield` — shield item; `shield_out` is a bool (`"shield_out":true`).
- `back` — item in the back slot (`{"back":{"id":266}}`).
- `look` — the packed `u32` from §2.
- `left` — bool, left-handed (`"left":true`).

Captured, verbatim:

```
session-20261212-224756.log:162  {"type":"outfits","players":[{"id":"170a…","outfit":{"held":{"id":355},"armor":[{"id":281},…],"look":547498514}},{"id":"223beb…","outfit":{"held":{"id":353,"mat":57414},"look":223883176}},
session-20261212-224756.log:1216 22:49:04.142 C>S 61: {"type":"outfit","outfit":{"held":{"id":3},"look":243970132}}
```

`held`/`back` ids are resolved against the item table; `mat`/`trim` are raw
`u32` tint values.

### 3.2 `wearing` and capes

The cape name is an enum. The three server-side values are the adjacent literals `'plaingoldpebble'` at `0x14212c8c1` (`plain`, `gold`, `pebble`). The
client sends `none` for no cape (`handshake.log:55`:

```
22:40:20.244 C>S json frame 32: b'{"type":"wearing","cape":"none"}'
```

Server frames look like `handshake.log:31`:
`{"type":"wearing","players":[{"id":"…","cape":"plain"},…,{"id":"7177…","cape":"gold"},…]}`.

### 3.3 Head-look messages

`publish_head_look`, `get_player_head_look`, `player_head_look` and
`player_heads` support placeable player-head items
(`claim_player_head`, `use_player_head`, `place_player_head`,
`take_player_head` in `PROTOCOL.md:93-94`). `player_heads` is paginated
(`_re/server.py:160-161` sends `{"type":"player_heads","realm":…,"heads":[],"next":None}`);
the fields of a `heads` entry are **unverified** because every capture so far
has an empty list. `player_head_look` is keyed by owner id and carries the look
that owner published (or `null`).

---

## 4. What a custom server can send safely

### 4.1 Safe

- Any `look` value in `0..=4294967295`. The decoder masks each field (§2.1), so
  high bits cannot bleed into the next field. `0xFFFFFFFF` decodes to all-max
  and the renderer clamps.
- Any `id`/`mat`/`trim` on items: unknown ids render as an empty slot, absurd
  tints just change the colour (**unverified**: no tint clamp was found).
- Any cape from `plain`/`gold`/`pebble`.
- A non-empty `outfits` list with arbitrary player ids; `_re/look_probe.py:105-107`
  does exactly this to probe a look:

```python
send(c, {'type': 'outfits', 'players': [
     {'id': …, 'outfit': {'armor': [{'id': 559}, {}, {}, {}], 'look': 218212160}}]})
```

The bundled emulator sends a cape and an empty outfit list
(`_re/server.py:114-115`):

```python
send(c, {"type": "wearing", "players": [{"id": state["id"], "cape": "gold"}]})
send(c, {"type": "outfits", "players": []})
```

### 4.2 Clamped (safe but not what was asked)

- Values above the option count render as row 0 for most fields
  (`_re/decompiled/head_mesh_clamp__140d58430.c:152-188`):
  `if (7 < *(byte *)(lStack_140 + 6)) { uVar30 = 0; }`, `if (6 < bStack_191) { bVar21 = 0; }`.
  `hair_type` clamps to row 7 instead (`uStack_164 = 7; if (bVar21 < 7) …`).
- The local-settings loader only repairs `eye_shape > 2` and `beard > 6`
  (`_re/ghidra_at.txt:170-175`), so a hand-edited `settings.json` can still
  hold other out-of-range values.

### 4.3 Rejected

- `look` is a serde `u32`. `-1`, `4294967296`, `1.5` or a string fail frame
  decoding with `invalid protocol message` (`PROTOCOL.md:25-30`). Whether that
  drops the frame or disconnects is handler-dependent (**unverified**).
- `left`/`shield_out` must be JSON bools.
- An unknown cape string fails deserialization of the whole `wearing` frame
  rather than falling back (**unverified**: no `#[serde(other)]` string was
  found).
- Frames are capped at 16384 bytes (`PROTOCOL.md:28`), so a very large
  `outfits` list can exceed the frame limit and error.

### 4.4 What the client never accepts from the server

The client does not re-upload a look it received. `publish_head_look` always
carries the local `settings.json` character (the same `243970132` before and
after receiving other players' looks), so a server-side override of your own
appearance is local-only and is overwritten on the next publish.

---

## 5. Where the client renders from

| asset/module | evidence |
|---|---|
| `assets/models/player.bbmodel` (22 244 B) + `assets/models/player.png` | shipped in `assets/models/`; the binary references `models/player.png` at `0x1420fab0a` (`'bbmodel missing\nmodels/player.pngitems/player_headitems/jelly'`) and the updater path list contains `models/player.bbmodel` (`docs/DISTRIBUTION.md:33`). 14 cube elements (64×64 texture): `body, head, pupil_r, pupil_l, eyelid_r, eyelid_l, right_sleeve, right_hand, left_sleeve, left_hand, right_leg, right_foot, left_leg, left_foot`; the model builder at `0x1409df1a0` (`_re` probe) references element names such as `right_sleeve` (`0x142120e8e`) |
| `player_local` texture | `0x14215e2e0` `'player_local…'`, `0x14215e9be` `'player_local/0round_eyelids'` |
| `assets/models/cape.bbmodel` + cape textures | `docs/ITEMS.md:306` (`cape.bbmodel`, `snowfall_cape.png`) |
| cosmetics | `assets/models/cosmetic_*.bbmodel` (`cosmetic_antlers`, `cosmetic_elf_boots`, `cosmetic_jumper`, `cosmetic_santa_hat`, `cosmetic_snow_*`, `cosmetic_snowman_*`, `cosmetic_wizard_hat`; `docs/ITEMS.md:316-319`) |
| `src/character.rs` (body parts) | `_re/extracted/source_modules.txt:129`; ear/nose builder `FUN_14062f7f0` `0x14062f7f0` |
| `src/head_model.rs` (head block) | `0x142157c74` `'head_model.rs'`; renderer `FUN_140d44f00` `0x140d44f00` |
| `src/cosmetics.rs` | `_re/extracted/panic_anchors.txt:983-998` |
| `src/multiplayer/player_heads.rs` | `0x141f1a11c` `'player_heads.rs'` |

The head mesh builder `FUN_140d58430` (`0x140d58430`) is the common path for
both the local player and other players: it takes the 12 decoded fields and
indexes its tables at `0x14215e6e0` (hair), `0x14215e7b8` (skin/shirt),
`0x14215e8a0` (boot), `0x14215e478` (eye parts) etc. Exact model-to-entity
binding for `player.bbmodel` is **unverified**.

---

## 6. Reference index

| item | location |
|---|---|
| appearance field table | `0x1421552f2` |
| settings path | `0x142156fa0` (`settings.json`) |
| `character_customized` key | `0x142154ff3` |
| cape enum literals | `0x141f95469` (`plaingoldpebble`) |
| settings loader | `FUN_140d1b280` `0x140d1b280` |
| settings serializer | `FUN_140d1bd80` `0x140d1bd80` |
| **look decoder** | `FUN_140d6f260` `0x140d6f260` |
| head mesh builder / clamp | `FUN_140d58430` `0x140d58430` |
| **look encoder** (inlined) | `0x140ff1940`, shift chain `0x140ff19bb`-`0x140ff1a23` |
| outfit serializer | `FUN_140b3d880` `0x140b3d880` |
| outfit deserializer | `FUN_140c03c70` `0x140c03c70` |
| local saved character | `_re/settings.backup.json:23-37` |
| observed look maxima | `_re/lookdec.txt` |
| decode helper | `_re/lookdec.py` |
| look distribution | `_re/looks.py` |
| custom-server look probe | `_re/look_probe.py:105-107` |
| captures | `_re/captures/handshake.log`, `_re/captures/session-*.log` |

Reproduction: `python _re/looks.py` (distinct looks), `python _re/lookdec.py`
(field maxima), and BN queries against `0x140d6f260` / `0x140ff1940`.

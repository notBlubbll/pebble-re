# Pebble — player character / appearance data map

Scope: read-only static + capture analysis of `Pebble.exe` (stripped PE32+ Rust) and the live
`%APPDATA%\Pebble` config. All addresses are image-base VAs (`0x140000000` base), matching the
convention already used in `_re/FINDINGS.md`. Decompiled bodies used as evidence are saved in
`_re/decompiled/`.

**Headline:** the *only* place the client persists appearance is `%APPDATA%\Pebble\settings.json`
(`character` object + `character_customized`). The wire format is a single packed `u32` named
`look`; the layout is 12 fields × 2/3 bits, LSB-first, total exactly 32 bits, and
`left_handed` is **not** in it (it travels as a separate bool). There is no per-world, per-account
or per-pack appearance storage.

---

## 1. Local files/fields holding character data

### 1.1 `%APPDATA%\Pebble\settings.json` — the only appearance store

Live file (captured from the running install) contains a nested object plus a flag:

```json
  "character": {
    "eye_shape": 1, "ear_size": 2, "nose_size": 2, "eye_color": 3, "hair_color": 4,
    "skin_color": 3, "hair_type": 4, "shirt_color": 2, "boot_color": 4,
    "brows": 0, "mouth": 4, "left_handed": false, "beard": 0
  },
  "character_customized": true,
```

13 fields, all `u8` except `left_handed: bool`.

Schema proof — the serde field table for the `Appearance` struct is a plain string in `.rdata`
at `0x1421552f2` (length 111, followed by its `(ptr,len,line,col)` panic record at `0x142155368`):

```
0x1421552f2  'eye_shapeear_sizenose_sizeeye_colorhair_colorskin_colorhair_typeshirt_colorboot_colorbrowsmouthleft_handedbeard'
```

The `Settings` struct embeds it as key `character`, and `character_customized` sits beside it.
Settings serializer `FUN_140d1bd80` (`_re/ghidra_at.txt:504`) writes them in order:

```c
puVar5 = ... FUN_1412298f0(&pplStack_a0,&DAT_142154fea,9,param_1 + 0xb3);   /* "character" */
if (cVar1 != '\x02') {
  puVar5 = ... FUN_1412226d0(&pplStack_a0,&DAT_142154ff3,0x14,param_1 + 0xc4); /* "character_customized" */
}
```

Key literals: `0x142154fea` = `"character"` (9), `0x142155007`… `0x142154ff3` = `"character_customized"` (20).
The write is `<config>/settings.json` (`0x142156fa0`, len 13), serialized then flushed
(`_re/ghidra_at.txt:633`).

Loader `FUN_140d1b280` (`_re/ghidra_at.txt:47`) reads the same path (`:116`) and then **repairs**
out-of-range values from disk — but only two of them:

```c
if (2 < bStack_134) { bStack_134 = 0; }        /* _re/ghidra_at.txt:170  eye_shape > 2 -> 0 */
if (6 < bStack_129) { bStack_129 = 0; }        /* _re/ghidra_at.txt:174  beard   > 6 -> 0 */
```

Every other field is taken verbatim from JSON (0–255). `left_handed` is a bool; `character_customized`
is a tri-state (`2` = "not customised" → the loader also zero-checks the whole appearance and
re-rolls it randomly, `_re/ghidra_at.txt:157-168` and the `rand*3`, `rand*7`, `rand*6`, `rand*5`
sites at `:430-460`).

`Appearance` has a deserializer thunk `FUN_140cfc6f0` → `FUN_1404a0af0(..., 0x1421552e8, 10, 0x142155368, 0xd)`.

### 1.2 Other files under `%APPDATA%\Pebble` — no appearance

| file | contents | carries appearance? |
|---|---|---|
| `settings.json` | all settings incl. `character` | **yes** |
| `multiplayer\account-<64hex>.json` | `{"name":"…","token":"<64hex>"}` | no |
| `multiplayer\install-id` | 32 hex | no |
| `gpu.txt`, `startup.txt`, `music-history.txt` | renderer/diagnostics | no |
| `updates\<build>\…` | downloaded full copy of the game | no |
| worlds (`<world>\player.json`) | `PlayerSave` (37 fields) | no |

`PlayerSave` field list (`_re/extracted` string table, `.rdata` `0x1421…`), verbatim:

```
blocks_revhealthmanaflyingcreativetimespawnhome_layoutinventorybound_returnpersistent_dropscartshell_boatsmob_kitsfrogssnowmenfrog_roomssnowman_roomstraderslast_playedloopingspectatorartsbonus_healthbonus_manastruct PlayerSave with 37 elements
```

No `character`/`look` member — appearance is global, not per-world. `assets/packs` are
`dimension-pack.json` terrain packs only.

### 1.3 Runtime-only

`SavedHeads` / `HeadHome` / `DisplayEdit` structs exist (`…HeadHomeseedterrainSavedHeadsitemshomesdisplay_edit…`)
but are **not** in the `Settings` serializer above; *unverified* where they persist (probably the
server profile — the strings sit next to the protocol struct list).

---

## 2. The packed `look` value

### 2.1 Decoder — `FUN_140d6f260` (`_re/decompiled/look_decode__140d6f260.c:35`)

```c
uVar2 = *(uint *)(param_4 + 0x10);       /* the look u32 */
bStack_74 = bVar5 & 3;                   /* bits 0-1   */
bStack_73 = bVar5 >> 2 & 3;              /* bits 2-3   */
bStack_72 = bVar5 >> 4 & 3;              /* bits 4-5   */
bStack_71 = (byte)(uVar2 >> 6) & 7;      /* bits 6-8   */
bStack_70 = (byte)(uVar2 >> 9) & 7;      /* bits 9-11  */
bStack_6f = (byte)(uVar2 >> 0xc) & 7;    /* bits 12-14 */
bStack_6e = (byte)(uVar2 >> 0xf) & 7;    /* bits 15-17 */
bStack_6d = (byte)(uVar2 >> 0x12) & 7;   /* bits 18-20 */
bStack_6c = (byte)(uVar2 >> 0x15) & 7;   /* bits 21-23 */
bStack_69 = (byte)(uVar2 >> 0x18);       /* bits 24-31 */
bStack_6b = bStack_69 & 3;               /* bits 24-25 */
bStack_6a = bStack_69 >> 2 & 7;          /* bits 26-28 */
bStack_69 = bStack_69 >> 5;              /* bits 29-31 */
```

Called per record by `FUN_1403df010` over a slice of `0x18`-byte records (look at `+0x10`),
which is the player-outfit / sign-appearance renderer.

### 2.2 Layout (LSB-first, 32 bits total, Appearance field order)

| bits | width | field | option count (UI) |
|---|---|---|---|
| 0-1 | 2 | `eye_shape` | 3 (Classic/Round/Narrow) |
| 2-3 | 2 | `ear_size` | 4 (max seen 3) |
| 4-5 | 2 | `nose_size` | 4 (max seen 3) |
| 6-8 | 3 | `eye_color` | 7 |
| 9-11 | 3 | `hair_color` | 8 |
| 12-14 | 3 | `skin_color` | 8 |
| 15-17 | 3 | `hair_type` | 8 |
| 18-20 | 3 | `shirt_color` | 8 |
| 21-23 | 3 | `boot_color` | 6 |
| 24-25 | 2 | `brows` | 4 |
| 26-28 | 3 | `mouth` | 5 |
| 29-31 | 3 | `beard` | 7 |

`left_handed` is **not** in the look — it is the `left` bool on the `Outfit` struct (below).
Bit 31 is the top bit of `beard`; there are no spare bits.

Worked example, the captured publish `look = 243970132` = `0x0E8AB054` decodes to
`eye_shape 0, ear 1, nose 1, eye_color 1, hair_color 0, skin 3, hair_type 5, shirt 2,
boot 4, brows 2, mouth 3, beard 0`.

Field maxima over the 127 distinct looks in `_re/captures/*.log` (n=4817 occurrences) all fit the
widths and the option counts above: `eye_shape 2, ear 3, nose 3, eye_color 6, hair_color 7,
skin 7, hair_type 7, shirt 7, boot 5, brows 3, mouth 4, beard 6` — i.e. the layout is
self-consistent, and `mouth`/`beard` genuinely use their 3rd bit.

### 2.3 Encoder

The inverse (`look = f0 | f1<<2 | f2<<4 | f3<<6 | … | f11<<29`) is inlined into the outfit
builder; a standalone 12-shift function was not isolated (`unverified: exact encoder address`).
`look` is a plain `u32` on the wire and in the struct (`FUN_1412372b0(...,4,param_1)` writes it,
`_re/decompiled` / `ghidra_at.txt` outfits serializer `FUN_140b3d880`).

### 2.4 The `Outfit` struct (server→client `outfits`)

`FUN_140b3d880` serializes, in order, keys read from `.rdata`:

```
0x14214664e len 4  "held"        0x1421466eb len 10 "shield_out"
0x14214656b len 5  "armor"       0x14214640c len 4  "back"
0x1421466e5 len 6  "shield"      0x1421466f5 len 4  "look"
                                 0x1421466f9 len 4  "left"
```

`look` is a `u32` at struct offset 0, `left` a bool at `+0x79`. Armor entries are
`{id, mat, trim}` (seen in traffic: `{"id":282,"trim":2361290197}`, `{"id":282,"mat":57850}`).

---

## 3. Server-side messages carrying appearance

From the client tag table (`0x14212c199`) and the server table (`0x14217168`), all confirmed in
`_re/captures/session-20261212-224756.log`:

| direction | message | fields | meaning |
|---|---|---|---|
| S→C | `outfits` | `players:[{id, outfit:{held,armor[4],shield,shield_out,back,look,left}}]` | live appearance of other players; `look` is the packed u32 above; `left` = left-handed |
| S→C | `wearing` | `players:[{id, cape}]` | cape only; `cape` ∈ `plain` / `gold` / `pebble` (`NameStyleplaingoldpebble`) |
| C→S | `wearing` | `{cape:"none"}` | local player's cape choice |
| C→S | `publish_head_look` | `{look: u32}` | client uploads its own look for the head-item feature |
| C→S | `get_player_head_look` | `{owner: <id>}` | ask for a stored head look |
| S→C | `player_head_look` | `{owner: <id>, look: u32 \| null}` | stored head look, `null` when never published |

Captured, verbatim:

```
273: 22:48:32.674 C>S 45: {"type":"publish_head_look","look":243970132}
258: 22:48:32.452 S>C 82: {"type":"player_head_look","owner":"1b823d82bf53eb6a077add671caaae23","look":null}
134: 22:48:32.196 S>C 655: {"type":"wearing","players":[{"id":"2348459dcfb5437fd58bb2e935c0a318","cape":"plain"},…
162: 22:48:32.213 S>C 4334: {"type":"outfits","players":[{"id":"170a89516741e001bd50ac8391c5351c","outfit":{"held":{"id":355},"armor":[{"id":281},…],"look":547498514}},…
```

### Where the client validates / clamps

- **Load from settings:** only `eye_shape > 2 → 0` and `beard > 6 → 0` (`_re/ghidra_at.txt:170,174`).
- **Render (mesh build)** `FUN_140d58430` clamps per field before indexing its tables
  (`_re/decompiled/head_mesh_clamp__140d58430.c:153-181`):

```c
uVar30 = (uint)*(byte *)(lStack_140 + 6);
if (7 < *(byte *)(lStack_140 + 6)) { uVar30 = 0; }        /* >7 -> row 0 */
if (7 < *(byte *)(lStack_140 + 5)) { uStack_144 = 0; }    /* >7 -> row 0 */
if (6 < bStack_191) { bVar21 = 0; }                       /* >6 -> row 0 */
uStack_164 = 7; if (bVar21 < 7) uStack_164 = bVar21;      /* >=7 -> row 7 */
```

- **Decode** itself masks (`&3` / `&7`), so a look can never produce a value wider than its field.
- The `outfits` deserializer `FUN_140c03c70` applies no range check to `look`; it copies the
  u32 and the flags through.

---

## 4. What breaks if a custom server sends arbitrary appearance values

1. **`look` > 32 bits / negative** — `look` is a serde `u32`. `4294967296` or `-1` is not a valid
   `u32` and fails frame decode ("invalid protocol message", `PROTOCOL.md:29`); depending on the
   handler that is a dropped frame or a disconnect. `0xFFFFFFFF` is fine and decodes to all-max.
2. **Values above the option count** — safe but ugly: every renderer clamps to row `0` (or row `7`)
   as shown above, so e.g. `eye_shape = 3` (only 3 options) silently renders as "Classic", and
   `beard = 7` renders as row 7 of a 7-entry table (`unverified: row 7 exists for beard` — the
   loader clamps >6 to 0 but the mesh path clamps only ≥7, so 7 is reachable and must be a valid row).
3. **`left` as a non-bool** — `left` is a serde bool; `"left": 1` or `"yes"` fails the same way.
4. **Cape names** — `cape` is an enum (`plain`/`gold`/`pebble`); an unknown string fails
   deserialization of the whole `wearing` frame rather than falling back (`unverified: exact
   serde attribute — no `#[serde(other)]` string found`).
5. **Armor/held ids** — resolved against the item table; an unknown `id` yields an empty slot in
   traffic (`"armor":[{},{"id":282,…}]` shows slot 0 empty is legal). `mat`/`trim` are raw `u32`
   and are not range-checked, so absurd values just change the tint (`unverified: tint clamp`).
6. **No appearance is echoed back by the client.** The client never re-uploads a look it received;
   `publish_head_look` always carries the local `settings.json` character, so a server-side
   override of your own look is local-only and is overwritten on the next publish.
7. **Bit 31 is live** — a look with bit 31 set (`beard` ≥ 4) is not a sign bit; do not treat the
   value as `i32`.

---

## 5. Reference index

| item | location |
|---|---|
| appearance field table | `0x1421552f2` (record `0x142155368`) |
| settings path literal | `0x142156fa0` (`settings.json`, 13) |
| settings loader | `FUN_140d1b280` `0x140d1b280` |
| settings serializer | `FUN_140d1bd80` `0x140d1bd80` |
| Appearance deserializer thunk | `FUN_140cfc6f0` `0x140cfc6f0` |
| **look decoder** | `FUN_140d6f260` `0x140d6f260` |
| outfit serializer | `FUN_140b3d880` `0x140b3d880` |
| outfit deserializer | `FUN_140c03c70` `0x140c03c70` |
| head mesh builder (clamps) | `FUN_140d58430` `0x140d58430` |
| ear/nose part builder (`src/character.rs`) | `FUN_14062f7f0` `0x14062f7f0` |
| head-block renderer (`src/head_model.rs`) | `FUN_140d44f00` `0x140d44f00` |
| module anchors | `src/character.rs` `0x141f40f3d`, `src/head_model.rs` `0x142157c70`, `src/signs/appearance.rs` `0x141f40b88`, `src/multiplayer/player_heads.rs` `0x141f1a10c` |

Reproduction: `_re/leascan.py` (rip-relative `lea` scanner), `_re/scripts/DumpAt.java`,
`_re/scripts/FindDec.java`, `_re/scripts/Callers2.java`, `_re/lookdec.py`.

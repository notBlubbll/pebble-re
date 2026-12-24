# `/structure` - Pebble 2026121207 build

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (the repo-root `Pebble.exe` is the older
2026121206 build and was NOT used). All addresses are file offset / VA for the 1207 image.

Method: read-only static inspection - PE section parsing, `.pdata` function-bound lookup, targeted
literal matching and capstone decoding of the specific windows around the `/structure` literals,
the dispatcher match and the handler. No Binary Ninja analysis was started, no bn server was used,
no client/service was attached or restarted, and nothing in the target tree was modified.
Address mapping in this image (verified from the section headers in this session):
`.text` file offset = VA - `0x140000C00` (`.text` RVA `0x1000` at file `0x400`); `.rdata` file
offset = VA - `0x140002400` (`.rdata` RVA `0x1F19000` at file `0x1F16C00`).

## Executive summary

`/structure` exists in the 1207 build as a **local, client-side world-building command**.
The built-in help entry 44 is `/structure <dungeon|catacombs|campsite|hovel|ruin|wizard>` -
"build one a few blocks ahead", but the command's own usage string accepts a much larger
vocabulary (farmstead, cache, watchtower, goblin_tower, settlement family, stones/ruins family)
plus a set of hidden aliases (tent, home, crypt, large, tower, small, dungeon, catacomb, cavehome,
underhome, cave_home, abandoned, abandoned_home, wizard_tower, small_dungeon, large_dungeon,
farmhouse, stand, supplies, supply_cache, human_tower, lookout, village_tower, gobtower,
goblin_watchtower, human_settlement, human_cave_settlement, goblin_camp, goblin_cave,
underwater, underground ...). The name is matched in the local dispatch chain at VA `0x14006B1D8`
(9-byte immediate `structur` + `e`) and branches straight to the handler
`0x140075A50`-`0x1400766FF` with **no privilege, gamemode, mirror or operator gate in between**.
The only dispatcher-level gate is the global "command available in this realm" predicate
`0x1411E3780`, whose length-9 branch refuses only `/newworld` and `/tpaccept`, so `/structure`
passes. The handler rounds the player's position, computes a facing offset, optionally searches
downward for ground, builds the structure into the local world and prints
`§7Built <name> at <x> <y> <z>.` or `§cNo ground fit for <name> near here.`. The only realm
branch is `[client+0x7FE0] == -1` (Home vs a dimension realm), which selects between two thin
build wrappers. Nothing on the path sends a network message; whether the resulting block edits
are later uploaded as `edit_blocks` is not established here (UNKNOWN).

## 1. Existence and identity

- **Help table entry 44.** The help descriptor table is at file `0x1F370B0` (78 `(ptr,len)`
  pairs, 32 bytes per entry). Entry 44 row at file `0x1F37630`:
  `6b 8b f3 41 01 00 00 00 39 00 00 00 00 00 00 00  a4 8b f3 41 01 00 00 00 1c 00 00 00 00 00 00 00`
  = syntax ptr `0x141F38B6B` len `0x39` (57), description ptr `0x141F38BA4` len `0x1C` (28).
  Syntax string (file `0x1F3676B`): `/structure <dungeon|catacombs|campsite|hovel|ruin|wizard>`;
  description (file `0x1F367A4`): `build one a few blocks ahead`.
- **Dispatcher match.** File `0x6A5D8` (VA `0x14006B1D8`):
  `48 b8 73 74 72 75 63 74 75 72` = `movabs rax, "structur"`; `49 33 06` = `xor rax, [r14]`;
  `41 0f b6 4e 08` = `movzx ecx, byte [r14+8]`; `48 83 f1 65` = `xor rcx, 0x65` ('e');
  `48 09 c1` = `or rcx, rax`; `0f 84 ac 35 00 00` = `je 0x14006E7A3`.
  This is an exact 9-byte match of `structure` (no shorter prefix alias was found in `.text`;
  the only `struct` immediate in `.text` is this one at file `0x6A5DA`).
- **Call site.** VA `0x14006E7A3` (file `0x6DBA3`):
  `48 8b 4c 24 38` = `mov rcx, [rsp+0x38]`; `4c 89 fa` = `mov rdx, r15`;
  `4c 8b 44 24 40` = `mov r8, [rsp+0x40]`; `e8 9b 72 ...` = `call 0x140075A50`.
  The three arguments are (client pointer, argument blob, argument count).
- **Handler.** `.pdata` entry RVA `0x75A50`-`0x766FF` -> VA `0x140075A50`-`0x1400766FF`,
  file `0x74E50`-`0x75AFF`. Prologue at file `0x74E50`:
  `41 57 41 56 41 55 41 54 56 57 55 53 48 81 ec 58 01 00 00`
  (`push r15/r14/r13/r12/rsi/rdi/rbp/rbx; sub rsp, 0x158`).
- **Name parser.** Helper `0x1407C2FF0`-`0x1407C32C0` (`.pdata` RVA range, file
  `0x7C23F0`-`0x7C26C0`) parses the first argument; on no match it tail-calls the extended
  parser `0x1412EDF30`-`0x1412EE613` (file `0x12ED330`-`0x12EDA13`). A return value with low
  byte `0xFF` means "unknown name".
- **Structure builder.** `0x1412D4220`-`0x1412D5083` (`.pdata`, file `0x12D3620`-`0x12D4483`)
  builds the extended structure ids; the classic ids go through `0x1407E28B0` /
  `0x1407DD820` (thin wrappers) into `0x1407E14A0`.
- **Module evidence.** `src/structures.rs` exists as a module string, e.g.
  `_re/extracted/source_modules.txt:677`: `   3  src/structures.rs` and
  `_re/extracted/panic_anchors.txt:628`: `0x0210b960  src/structures.rs`. That the handler
  belongs to that module is an inference from the structure-specific literals, not a
  symbol-level proof.

## 2. Syntax and full structure-name vocabulary

Canonical form: `/structure <name> [seed]`.

- **Usage string** (VA `0x141F378CB`, file `0x1F354CB`, length `0xCE` = 206, the length is
  `mov r8d, 0xce` at VA `0x140075E6A`):
  `§cUsage: /structure <dungeon|catacombs|campsite|hovel|ruin|wizard|farmstead|cache|watchtower|goblin_tower|settlement|goblin_settlement|cave_settlement|goblin_cave_settlement|stones[0-5][_cave|_sea]> [seed]`
  followed by `§cUse /new dungeon [numeric seed] or /new village [numeric seed].`
- No name argument (r8 == 0 at `0x140075A7F` `test r8, r8; je 0x140075E63`) -> usage.
- Unknown name (parser low byte `0xFF`, `0x140075A9A cmp al, 0xff; je 0x140075E63`) -> usage.
- `[seed]` is optional: with exactly one argument the seed is derived from the client RNG state
  `[client+0xEA20]` (wyhash-style update with constants `0x2D358DCCAA6C78A5` /
  `0x8BB84B93962EACC9`, `0x140075B6F`-`0x140075B9D`). A second argument is parsed as a decimal
  with optional `+`/`-` (`0x14007631E`-`0x1400763D6`); an invalid or overflowing seed silently
  falls back to the RNG seed (`ja 0x140075B6F` at `0x14007636B` and `0x1400763BD`), it does not
  print an error. No explicit check for more than two arguments was seen - extra args are
  ignored.

### 2.1 Name -> id map of the primary parser (`0x1407C2FF0`, ids 0..5)

The parser switches on string length (jump table at VA `0x141F70EBC` for lengths 4..14) and
returns a small id in `edi`:

| id | names (exact compares, all proven by the decoded immediates) |
|---|---|
| 0 | `small`, `dungeon`, `small_dungeon` |
| 1 | `crypt`, `large`, `catacomb` (8-byte compare), `catacombs`, `large_dungeon` |
| 2 | `camp`, `tent`, `campsite` |
| 3 | `hovel`, `underhome`, `cave_home`, `cavehome` (computed `0x656d6f685f64656e + 0x611FBF5`) |
| 4 | `ruin`, `home`, `abandoned`, `abandoned_home` |
| 5 | `wizard`, `tower`, `wizard_tower` |

Example evidence: `0x1407C3050 cmp dword [rsi], 0x6e697572` ("ruin") / `je return`;
`0x1407C31F1 mov ecx, 0x6e6f6567` ("geon") / `xor ecx, [rsi+3]` -> `dungeon`;
`0x1407C3074 movzx ecx, word [rsi+4]; xor ecx, 0x6472` ("rd") -> `wizard` (length 6).

### 2.2 Extended parser (`0x1412EDF30`, ids 6..10 + variant byte)

Returns `eax = cl | (dx << 8)` (`0x1412EE3C8`-`0x1412EE3DB`), where `cl` is the structure id
and `dx` a variant flag. Names proven by decoded immediates:

| id (cl) | variant (dx) | names |
|---|---|---|
| 6 | 0 | `farm` (length 4), `farmstead`, `farmhouse` |
| 7 | 0 | `cache`, `stand`, `supplies`, `supply_cache` |
| 8 | 0 | `watchtower`, `human_tower`, `lookout`, `village_tower` |
| 8 | 1 | `goblin_watchtower`, `gobtower` (computed `0x7265776f745f6567 + 0x30A00`), `goblin_tower` |
| 9 | 0 | `settlement`, `human_settlement`, `goblin_settlement`, `goblin_cave_settlement` |
| 9 | 1 | `goblin_camp`, `goblin_watchtower`? no - `goblin_camp`; `goblin_cave` is dx `0x101` |
| 9 | 0x100 | `cave_settlement`, `human_cave_settlement` |
| 9 | 0x101 | `goblin_cave` |
| 10 | 0 | `stones`/`ruins` + number + `_surface`/`_land` (no suffix) |
| 10 | 0x100 | `stones`/`ruins` + number + `_cave`, `_under`, `_underground` |
| 10 | 0x200 | `stones`/`ruins` + number + `_sea`, `_water`, `_underwater` |

Evidence snippets: `0x1412EE06D movabs rax, 0x616574736d726166` ("farmstea") + `movzx edx,
byte [rsi+8]; xor rdx, 0x64` ('d') -> `farmstead` with `mov cl, 6`;
`0x1412EE112 movabs rax, 0x776f746863746177` ("watchtow") + `movzx ecx, word [rsi+8];
xor rcx, 0x7265` ("er") -> `watchtower` -> `0x1412EE28B mov cl, 8`;
`0x1412EE2B2 movabs rax, 0x745f6e696c626f67` ("goblin_t") + `xor rcx, 0x7265776f` ("ower")
-> `goblin_tower` -> `0x1412EE3DC mov cl, 8; mov dx, 1`;
`0x1412EE2D2 mov eax, 0x6e6f7473` ("ston") + `movzx ecx, word [rsi+4]; xor ecx, 0x7365`
("es") -> `stones`, then `0x1412EE300 add rdi, -6` strips the prefix and the digit/suffix
parser follows (`cmp al, 5` limits the number to 0..5 at `0x1412EE4B4`).

The `stones`/`ruins` grammar: prefix `stones` (6) or `ruins` (5), a digit 0..5, then optional
`_word`: `sea` -> variant `0x200`, `cave`/`under`/`water`/`underground` -> `0x100`,
`surface`/`land` -> 0. This is exactly the usage form `stones[0-5][_cave|_sea]` plus extra
hidden suffix words.

### 2.3 What the handler does with the id

`0x140075B33 lea eax, [r12-6]; cmp al, 5; jae 0x140075EA4` splits the id space:
- low byte 6..10 (extended structures): direct build path at `0x140075B40`, position = the
  player's rounded block position, builder `0x1412D4220` (`call` at `0x140075C6D`).
- low byte 0..5 (the six documented structures): "a few blocks ahead" path at `0x140075EA4`
  with a distance table and optional ground search (section 5).

## 3. Local vs multiplayer routing

- The command is matched only in the **local dispatch chain** (section 1) and the handler is
  called directly in the same function. It is **not** in the two static multiplayer command
  arrays (array A `0x1422182F0`: `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`;
  array B `0x142218418`: `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather` - see
  `.opencode-findings/command-inventory-1207.md:136` and `:138`).
- The handler's call graph is local: `0x1412D4220` (structure builder), `0x1407E14A0` (classic
  builder), `0x140208E70` (post-build world update), `0x14021C670` (chat printer),
  `0x141E5D5E0` (message formatting), plus math helpers. No socket/send call appears in the
  handler.
- Whether the placed blocks are later uploaded to a server as `edit_blocks` through the normal
  block-edit pipeline is **UNKNOWN** - that pipeline is outside this handler and was not traced.

## 4. Gates

1. **Realm/availability predicate (global, passes).** The dispatcher calls `0x1411E3780`
   before splitting the command (`.opencode-findings/command-1207-rareloot.md:123`:
   `0x1400693DD`: `call 0x1411E3780`). It switches on command length; for length 9 the branch
   is `0x1411E388E`-`0x1411E38C7`: it compares `/newworld` (`0x1411E388E movabs rax,
   0x6c726f7777656e2f`; `xor rdx, 0x64`) and `/tpaccept` (`0x1411E38AC movabs rax,
   0x706563636170742f`; `xor rcx, 0x74`), then `0x1411E38C4 setne al; ret`. `/structure` is
   neither, so it returns true and is dispatched.
2. **Privilege/operator:** none. Between the name match at `0x14006B1D8` and the call at
   `0x14006E7B0` there is no test - the `je` target is the call site itself.
3. **Gamemode:** none found in the dispatcher path or handler entry.
4. **Mirror:** none (the mirror gate belongs to `/home`).
5. **Realm-key branch inside the handler (not a gate - selects a build variant).**
   `0x140075AB0` (file `0x74EB0`): `48 83 be e0 7f 00 00 ff` = `cmp qword [rsi+0x7FE0], -1`;
   then `lea rax, 0x1407DD820; lea r13, 0x1407E28B0; cmove r13, rax` (`0x140075AB8`-
   `0x140075AC6`). `[client+0x7FE0]` is the current realm key (`Option<RealmKey>`, `-1` = Home;
   see `.opencode-findings/command-1207-worldrules.md:96` and
   `.opencode-findings/command-1207-dim.md:244`). Home selects `0x1407DD820` (passes
   `mov byte [rsp+0x30], 1`), a dimension realm selects `0x1407E28B0` (`mov byte [rsp+0x30], 0`);
   both call `0x1407E14A0`. The meaning of that extra byte is **UNKNOWN** (a build-mode flag).
6. **Placement failure is not a gate:** "No ground fit" is a build-time result (section 5/6).

## 5. Where the structure is placed

Player inputs: position floats `[client+0xE628]` (x), `[client+0xE62C]` (y), `[client+0xE630]`
(z), yaw `[client+0xE64C]`, pitch `[client+0xE650]`. Positions are rounded to blocks
(`call 0x141E7EE30`, `cvttss2si`, `0x140075BB5`-`0x140075C30` and `0x140076017`-`0x14007606D`).

Facing quadrant (`bl` 0..3 from the sign comparisons of yaw/pitch at `0x140075ACA`-
`0x140075B22`) selects one of four offsets (jump table at VA `0x141F1BBD8`,
`0x140076073`): `(-d,0)`, `(0,+d)`, `(+d,0)`, `(0,-d)`.

Distance `d` for the six documented structures (jump table VA `0x141F1BBC4`,
`0x140075EBC`):

| id | structure | d | Y handling |
|---|---|---|---|
| 0 | dungeon | 6 | rounded player Y (`mov r15b, 1` at `0x140075FF3`) |
| 1 | catacombs | 5 | rounded player Y (`0x140075ECC`) |
| 2 | campsite | 7 | ground search (`0x140075FFE`, `xor r15d, r15d`) |
| 3 | hovel | 5 | rounded player Y (`0x140075ECC`) |
| 4 | ruin | 5 | ground search (`0x140075FEB`) |
| 5 | wizard | 8 | ground search (`0x140076006`) |

- Ground search (`0x1400760E3`-`0x14007613C`): scan `y` from 127 downward with
  `call 0x1407D2170` (block lookup) until `[blockinfo+0x36] != 0`; the structure is placed at
  `ground_y + 1` (counter starts at `0x81` and is decremented, `0x140076109 lea eax,
  [r13-2]`). If nothing is found the Y is 0.
- Final position: `x = round(player.x) + dx*d`, `z = round(player.z) + dz*d`, `y` as above
  (`0x1400760AE add ebp, ecx; imul r12d, r14d; add r12d, eax`), stored at
  `[rsp+0x48..0x50]` for the builder call.
- For ids 6..10 the position passed to `0x1412D4220` is the player's rounded block position
  (`[rsp+0xDC..0xE4]`); whether that builder offsets the structure further is **UNKNOWN**
  (its internal layout tables at `0x1422283A0`, `0x142233AF0`, `0x142233AC0` were not
  analyzed).

## 6. Observable effects and feedback

Effects (all local):
- Structure blocks are generated into the world by `0x1412D4220` (ids 6..10) or
  `0x1407E14A0` via the realm-selected wrapper (ids 0..5).
- After a successful build the handler calls `0x140208E70(client, result)` at
  `0x140075CC9` / `0x1400761DA` (post-build world update; exact role **UNKNOWN**).
- Seed: from `[seed]` or the client RNG state `[client+0xEA20]` (section 2).

Feedback messages (format strings in `.rdata`):
- Success, VA `0x141F37864` (file `0x1F35464`): `§7Built <name> at <x> <y> <z>.`
  (printed via `0x141E5D5E0` at `0x140075D65` then chat printer `0x14021C670` at
  `0x140075D80`). `<name>` for ids 0..5 comes from the table at VA `0x141F49880`
  (ptr array) / `0x141F498B0` (lengths): `a dungeon`, `the catacombs`, `a campsite`,
  `an abandoned home in the rock`, `an abandoned home`, `a wizard's tower`. For ids 6..10
  the description pool is at VA `0x141F7B7F0`: `a farmstead`, `a supply cache`, `a watchtower`,
  `a goblin watchtower`, `a settlement`, `a settlement in a cave`, `a goblin settlement`,
  `a goblin settlement in a cave`, `stone ruins`, `a broken wall corner`, `a fallen archway`,
  `a ring of pillars`, `a half-buried tower`, `a ruined room`, `a stair to nowhere`,
  `stone ruins in a cave`, `stone ruins under the sea`, `a structure`.
- Failure, VA `0x141F378A7` (file `0x1F354A7`): `§cNo ground fit for <name> near here.`
  (printed at `0x140075F40`-`0x140075F55`). Selected when the build result discriminant
  `[rsp+0x48] != 1` (`0x140075C72 cmp dword [rsp+0x48], 1; jne 0x140075EDA`).
- Usage: VA `0x141F378CB` (section 2), also printed when the name is unknown.
- Diagnostic line, VA `0x141F3787E` (file `0x1F3547E`): `built <name> at <x> <y> <z> facing
  <dir> seed <n>` - emitted only after a lookup of the environment variable name
  `PEBBLE_LANDS` (12 bytes at VA `0x141F35C34`, read with `mov r8d, 0xc; call 0x141E210A0` at
  `0x140075DA0`) returns something present (`cmp rdx, -1; je 0x1400762AB`). The exact purpose
  of `PEBBLE_LANDS` and the destination of the line (call `0x141E1BD40` at `0x140075E59`) are
  **UNKNOWN**.
- The string `PEBBLE_WIZARD` exists at VA `0x141F7B989` (single occurrence, no code reference
  found); its role is **UNKNOWN**.

## 7. UNKNOWNs (and what would resolve them)

- Exact semantics of the variant byte(s) (`dx` in the name parser, the `[rsp+0x30]` flag passed
  to `0x1407E14A0`): UNKNOWN; needs decompilation of `0x1407E14A0` / `0x1412D4220`.
- Internal placement rules of `0x1412D4220` for ids 6..10 (whether it offsets from the given
  position): UNKNOWN; needs analysis of the layout tables at `0x1422283A0`, `0x142233AF0`,
  `0x142233AC0`.
- Whether the placed blocks are uploaded to a server as `edit_blocks`: UNKNOWN; needs tracing
  of the block-edit queue outside this handler.
- Complete enumeration of every extended name: the table above lists every compare decoded in
  `0x1412EDF30`, but a few reconstructed names (`gobtower`, `village_tower`, `lookout`) are
  inferred from overlapping 8-byte compares and should be treated as high-confidence
  reconstructions, not exact spellings.
- The role of `PEBBLE_LANDS` and `PEBBLE_WIZARD`: UNKNOWN.
- Identification of client fields `0xE628`-`0xE650`, `0xEA20`, `0x7FE0`: names from other
  findings (`0x7FE0` = realm key); the others are position/yaw/pitch and RNG state by usage,
  names not established.

## 8. Evidence index (file:line citations)

- `.opencode-findings/command-inventory-1207.md:90`:
  `44 /structure <dungeon|catacombs|campsite|hovel|ruin|wizard> - build one a few blocks ahead`
- `.opencode-findings/command-inventory-1207.md:136`:
  `  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat``
- `.opencode-findings/command-inventory-1207.md:138`:
  `  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather``
- `docs/WORLD.md:317`:
  ``plain|frog|snow|ruin` (`offset 0x1f1dfd8`). `/structure``
- `docs/WORLD.md:318`:
  ``<dungeon|catacombs|campsite|hovel|ruin|wizard|farmstead|cache|watchtower|goblin_tower|``
- `docs/WORLD.md:320`:
  ``[seed]` places a named structure (`offset 0x1f1ba20`). A `village chart` item exists``
- `_re/extracted/source_modules.txt:677`:
  `   3  src/structures.rs`
- `_re/extracted/panic_anchors.txt:628`:
  `0x0210b960  src/structures.rs`
- `.opencode-findings/command-1207-rareloot.md:123`:
  `  - **Realm (connected test realm) check.** In the dispatcher, before the command is split:`
  and `0x1400693DD`: `call 0x1411E3780` (rcx = command text, rdx = length, r8 = args)`
- `.opencode-findings/command-1207-worldrules.md:96`:
  `| realm slot | 0x6abb1 / 0x14006b7b1 | `cmp qword [rsi+0x7fe0], -1` | `je` 0x6b6bb / 0x14006c2bb | prints Home rules, returns |`
- `.opencode-findings/command-1207-dim.md:244`:
  `0x140078809  cmp qword ptr [rdi + 0x7fe0], -1   ; Option<HomeKey> is None?`

Binary windows (1207 image, all quoted verbatim in sections 1-6): `0x6A5D8`, `0x6DBA3`,
`0x74E50`, `0x74EB0`, `0x74E50`-`0x75AFF`, `0x1F37630`, `0x1F3676B`, `0x1F367A4`,
`0x1F354CB`, `0x1F35464`, `0x1F3547E`, `0x1F354A7`, `0x141F70EBC`, `0x141F1BBC4`,
`0x141F1BBD8`, `0x141F49880`, `0x141F498B0`, `0x141F7B7F0`, `0x141F35C34`, `0x1412EE3DB`,
`0x1407C325B`, `0x1412EDF47`.

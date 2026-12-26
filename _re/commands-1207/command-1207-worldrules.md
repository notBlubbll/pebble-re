# /worldrules - command report, Pebble 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(40,893,440 bytes - size re-checked in this session). The repo-root `Pebble.exe` is the
older 2026121206 build and was NOT used.

Method: read-only static inspection. PE section mapping used throughout:
`.text` raw 0x400 <-> RVA 0x1000 (VA = file + 0x140000C00),
`.rdata` raw 0x1f16c00 <-> RVA 0x1f19000 (VA = file + 0x140002400),
`.data` raw 0x1e7f800 <-> RVA 0x1e81000. Disassembly was done read-only with
capstone 5.0.7 on the target bytes; no Binary Ninja analysis was started, no client
was attached or restarted, and nothing on disk was modified.

## Executive summary

`/worldrules` is a real built-in **local** chat command (help entry 14, syntax
`/worldrules`, no arguments). The main local command matcher compares the exact 9-byte
string `worldrules` at file 0x69709 / VA 0x14006a309 and branches to one handler at
file 0x6abb1 / VA 0x14006b7b1. It is not in the two static multiplayer command-name
arrays, and the handler only looks up client/world state and formats chat text. In the
Home realm (`[client+0x7fe0] == -1`) it prints `Home uses the regular world rules.` and
returns. Otherwise it prints, conditionally, world-property lines (terrain finish,
`Burns...`/`Its rock`, `World trim`), then the current dimension's modifier list; an
empty list prints `This dimension uses legacy rules.`. No operator/privilege, gamemode
or magic-mirror check exists in the handler - the only realm-style gate is the
`[client+0x7fe0]` check.

## 1. Existence and help entry

The built-in help is a table of 78 `(syntax, description)` `&str` pairs. Entry 14
(0-based, row pair 28/29):

- Main table at file 0x1f370b0 / VA 0x141f394b0:
  - row 28 -> `0x141f38449` len 11 -> `/worldrules`
  - row 29 -> `0x141f38454` len 47 -> `show the current dimension's modifiers and trim`
- Second copy of strings+table at file 0x21565f0 / VA 0x1421589f0 (strings from
  file 0x2155203): row 28 -> `0x142157979` len 11 `/worldrules`, row 29 ->
  `0x142157984` len 47 `show the current dimension's modifiers and trim` (identical).

Verbatim file bytes of the help string (`file 0x1f36040`):

```
... discovered worlds/worldrulesshow the current dimension's modifiers and trim/mats ...
```

The inventory agrees: `.opencode-findings/command-inventory-1207.md:60`
`14 /worldrules                                          - show the current dimension's modifiers and trim`.
The string `worldrules` occurs exactly twice in the whole image (file 0x1f3604a and
0x215557a, both in the two help copies); there is no other spelling, alias or usage
string for it.

## 2. Syntax

- Exact command word: `/worldrules` (9 bytes after the slash), matched case-sensitively
  by exact byte comparison (see section 3).
- No argument grammar: the help syntax is just `/worldrules`, and the handler never
  reads an argument string - it only reads client state fields.
- No `Usage: /worldrules ...` error literal exists (the only two `worldrules`
  occurrences are the help entries), and no short alias (`wr`, `world`, ...) was found:
  a scan for a `cmp word [r14], "wr"` compare in `.text` returned no hit.

## 3. Dispatch and routing

Dispatch compare in the main local command matcher (same match that dispatches
`/help`), file 0x69709 / VA 0x14006a309 - verbatim bytes:

```
48 b8 77 6f 72 6c 64 72 75 6c   movabs rax, 0x6c7572646c726f77  ; "worldrul"
49 33 06                        xor    rax, qword [r14]
41 0f b7 4e 08                  movzx  ecx, word [r14+8]
48 81 f1 65 73 00 00            xor    rcx, 0x7365                ; "es"
48 09 c1                        or     rcx, rax
0f 84 86 14 00 00               je     0x14006b7b1
```

So only the exact 9-byte command `worldrules` reaches the handler at
file 0x6abb1 / VA 0x14006b7b1 (neighbouring arms are `/regen` just before and
`/newdungeon`, `/keepbricks`, `/spawnpoint` just after).

Routing: local, not multiplayer. `/worldrules` is absent from the two static
multiplayer/chat command-name arrays
(`.opencode-findings/command-inventory-1207.md:135-138`:
`Array A ... /help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
and `Array B ... /visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`).
The handler formats strings and hands them to local chat output
(call 0x1402d6bf0) / print helpers (0x14021c670); no network send, no realm edit, no
save is performed on the paths examined.

## 4. Gates and branches

All addresses are file offset / VA of the 1207 image.

| gate | code address | test | branch | effect |
|---|---|---|---|---|
| realm slot | 0x6abb1 / 0x14006b7b1 | `cmp qword [rsi+0x7fe0], -1` | `je` 0x6b6bb / 0x14006c2bb | prints Home rules, returns |
| context slot | 0x6ac1a / 0x14006b81a | `cmp qword [r12+0x8028], -1` | `je` 0x6adc2 / 0x14006b9c2 | skips the property lines |
| finish flag | 0x6ac29 / 0x14006b829 | `movzx ecx, byte [rsi+0x80d7]`; `test cl,cl` | `je` 0x6ac99 | prints `Terrain finish: ...` |
| block flag | 0x6ac99 / 0x14006b899 | `cmp byte [rsi+0x80d4], 0` | `je` 0x6ad2b | prints `Burns...` + `Its rock ...` |
| trim flag | 0x6ad2b / 0x14006b92b | `cmp byte [rsi+0x8050], 0` | `je` 0x6adc2 | prints `World trim: ...` from dword `[rsi+0x8054]` |
| modifier list | 0x6adc2 / 0x14006b9c2 | list length at `[rsp+0x2a0]` == 0 | - | prints legacy-rules line |

Privilege (op/owner): none checked. Gamemode: none checked. Magic mirror: none checked
(no `client+0x3bc0` or inventory `0x1f4` test appears). Realm: only the
`[client+0x7fe0]` gate above. The only other branch before the gates is a lazy-init
check (`mov eax,[rip+0x1e15ba8]; test eax,eax; jne 0x140070e1e`), not a user gate.

## 5. Observable effects

All output is chat text; no world/save/network side effect was found.

- Home (gate 1 taken): `§7Home uses the regular world rules.` - printed from
  file 0x1f34d20 / VA 0x141f37120 with length 0x25=37 (`mov r8d, 0x25`; the 37 bytes
  include the next message's `§c` marker after the 35-byte text).
- Empty modifier list: `§7This dimension uses legacy rules.` - from file 0x1f34cfc /
  VA 0x141f370fc, length 0x24=36.
- Terrain-finish line (flag `[0x80d7]` non-zero): message `§7Terrain finish: {}`
  (length-prefixed 0x13 at file 0x1f34cc5, text at 0x1f34cc6), filled with a name from
  the 15-entry runtime table at file 0x1f47130 (u8 lengths) / 0x1f47140 (i32 offsets):
  `Glass Crystal Jelly Liquid Icy Flowing Potion Time Dissolving Brittle Corrupted
  Fertile Wavy Sparkling Burning` (index = flag byte - 1; flag 0 = empty string).
- Block line (flag `[0x80d4]` non-zero): literal `Burns: fire on top never goes out`
  (file 0x1f32690 / VA 0x141f34a90, length 0x21=33) followed by the length-prefixed
  message `§6Its rock {}` (0x0c at file 0x1f34cdb, text at 0x1f34cdc).
- Trim line (flag `[0x8050]` non-zero): `§bWorld trim: {}` (0x0f at file 0x1f34cea,
  text at 0x1f34ceb), the argument being dword `[client+0x8054]` formatted through
  calls 0x140eac0c0 and 0x1410a6090.
- Modifier list: built at file 0x6ac12 by a call to 0x1403a26c0 with the current realm
  key and the dimension table (base, end, key ptr); that function walks 0x78-byte
  dimension records, tests each with 0x140c14310 and formats a value into a string.
  The returned list is a heap array of 24-byte records; each record's string pointer is
  at +8 and length at +0x10, and each is printed through 0x14021c670.

## 6. Supporting data: modifiers, WorldRules and trim

- Source module: `_re/extracted/source_modules.txt:252` -> `   2  src/dims/world_rules.rs`;
  `docs/WORLD.md:169` lists it among the dimension system:
  `src/dims/{cache,custom,deck,discovered,forms,hell_crystals,hub,mats,recipe,rich,skylands,streaming,themes,world_rules}.rs (239–252)`.
- Embedded modifier catalog (validated by `src/dims/world_rules.rs`), quoted from
  `_re/extracted/panic_anchors.txt:509`:
  `world modifier catalog must deserializesrc/dims/world_rules.rs | W | B | world-cave-low-gravityLightfoot CavesGravity40% player gravity under a natural cave roofworld-dimension-silk-harvestSilk Harve`.
  In the 1207 image the rows are concatenated `&str` data at file 0x2187ec0 /
  VA 0x14218a2c0, e.g.
  `world-cave-low-gravity` `Lightfoot Caves` `Gravity` `40% player gravity under a natural cave roof`
  `world-dimension-silk-harvest` `Silk Harvest` `Gathering and tools` `mine blocks intact without a trim`
  `world-always-drop-blocks` `Everything Drops` `all broken blocks drop, including liquids and fire`
  `world-upward-liquids` `Rising Liquids` `Air and water traversal` `water and lava flow upward`
  `world-potion-rain` `Potion Rain` `Weather events` `one of ten potion and magical effects in the rain cycle`
  `world-poison-rain` `Poison Rain` `poisons the exposed player`
  `world-fire-rain` `Fire Rain` `burns the exposed player and can ignite wood`
  `world-daylight-lightning` `Daylight Lightning` `daytime strikes even under a clear sky`
  `world-lightning-near-player` `Close Lightning` `every bolt strikes 5–14 blocks from the player`
  `world-lightning-targets-player` `Player-Seeking Lightning` `every bolt strikes the player, even inside shelter`
  `world-lightning-targets-mobs` `Mob-Seeking Lightning` `aims at an exposed mob within 36 blocks`
  `world-lightning-from-void` `Lightning from the Void` `Sky dimension bolts start below the islands`
  `world-big-jelly` `Big Jelly` `Creature spawning` `a jelly three blocks across rolls the land by day, one at a time`
  The exact number of runtime rows is UNKNOWN (the strings share one merged blob with
  terrain-preset ids); field boundaries above are inferred from the concatenation.
- Serde metadata for the types: `struct WorldRules` and `struct Modifier` appear at
  file 0x1faa615 (`uct LightningRules struct MobRules struct WorldRules struct Modifier`)
  and the `Modifier` field-name run `Modifiercategorygroupparameters` at ~0x1fa29b9.
  A world-rule field-name run at file 0x2227233 includes `...world_rules
  gravity_flip_ticks slow_breath_at_rest trim materials deal burns...` - i.e. `trim`
  is one of the world-rule fields.
- Trim as an item: `world_trimWorld Trim` at file 0x2203224 (item/material name table).
- Design workbook (not the runtime catalog): `_re/extracted/embedded_tables.jsonl`
  holds 1000 `world-` rows (350 gameplay + 350 ecology + 300 terrain); the gameplay
  rows form 14 groups x 25 (Creature spawning, Creature movement, Creature instincts,
  Creature combat, Creature relationships, Ground traversal, Gravity, Air and water
  traversal, Survival, Gathering and tools, Player combat, Timed events, Portals and
  discovery, World reactions). `_re/FINDINGS.md:28`:
  `gameplay data: 2 500 ore rows, 1 000 gear effects, 700 world rules, 300 terrain presets (all rows re-parsed as valid JSON)`.

## 7. Unknowns

- Exact semantics of the client fields used: `+0x7fe0` (inferred: `Option<realm key>`,
  None = Home - proven only by the Home message on the None branch), `+0x8028`
  (inferred: some optional current context/target; when None the property lines are
  skipped), `+0x80d7` (material-finish index, 1-based into the Glass..Burning table),
  `+0x80d4` (block-rule flag), `+0x8050`/`+0x8054` (trim present flag and trim value).
- The element type of the 24-byte modifier list records and whether the printed string
  is a modifier name, a formatted description, or something else.
- Whether the 13 catalog rows quoted above are all runtime modifiers, and whether
  `/worldrules` lists catalog names or per-dimension stored strings.
- No evidence of any other `/worldrules` path (multiplayer pre-filter, UI tab); only
  the single handler at 0x14006b7b1 was found.
- What would resolve these: a decompiler pass over 0x14006b7b1 and 0x1403a26c0, or a
  live test in Home, a normal dimension, and a legacy dimension (not done here -
  read-only constraint).

## 8. Reuse

- `.opencode-findings/command-inventory-1207.md` - help entry 14, multiplayer arrays.
- `.opencode-findings/command-dispatch-1207.md:84` - `/worldrules` was listed as
  "not yet launched"; this report fills that gap.
- `docs/WORLD.md` - dimension system and Dim record background.
- `_re/extracted/panic_anchors.txt:508-509`, `_re/extracted/source_modules.txt:252`,
  `_re/extracted/embedded_tables.jsonl` - embedded catalog/workbook data.

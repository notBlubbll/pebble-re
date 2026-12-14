# `/rareloot` - Pebble 2026121207 build

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (repo-root `Pebble.exe` is the older
2026121206 build and was NOT used). All addresses below are file offset / VA for the 1207 image.

Method: read-only static inspection - PE section + `.pdata` parsing, raw-byte matching, and
capstone decoding of the specific windows around the `/rareloot` literals and handler. No Binary
Ninja analysis was started, no bn server was used (`http://127.0.0.1:8099/status` did not answer),
no client/service was attached or restarted, and nothing on disk in the target tree was modified.
Address mapping in this image: `.text` file offset = VA - `0x140000C00`; `.rdata` file offset =
VA - `0x140002400`.

## Executive summary

`/rareloot` exists in the 1207 build as a **local, client-side** command implemented by one
function, `0x1400D07B0`-`0x1400D16E7` (file `0xCFBB0`-`0xD0AE7`), which references both
`/rareloot` usage literals. The command is matched in the local dispatch chain twice - a 4-byte
`rare` compare at `0x14006A81C` and the full 8-byte `rareloot` compare at `0x14006AA24` - and both
branches jump to the same call site `0x14006F0BC`. It is **not** in the two multiplayer command
arrays, and the handler only touches local world/client structures. The only gate found on the
path is the global "command available in this realm" predicate `0x1411E3780` (test realm); for a
9-byte command it explicitly allows everything except `/newworld` and `/tpaccept`, so `/rareloot`
passes. No privilege, gamemode, mirror or operator branch exists between the name match and the
handler, and the handler entry performs no such check. Subcommands proven by the parser:
`sword`, `gold`, `chest`, `shop`, `goldchest`; `sword` optionally takes
`[ice|fire|magic] [single|burst|rapid|explosive] [s1-5] [d1-5] [aoe] [metal]`.
`sword`/`gold`/`chest` end in the give-item routine that prints `§7Gave §d...`; `shop` and
`goldchest` instead spawn/register local shop entities and adjust client-side view fields.

## 1. Existence and identity

- Dispatcher function (contains the command-name compares): `.pdata` range RVA `0x685E0`-
  `0x73D0D` -> VA `0x1400685E0`-`0x140073D0D`, file `0x679E0`-`0x72D0D`.
- Handler function: `.pdata` range RVA `0xD07B0`-`0xD16E7` -> VA `0x1400D07B0`-`0x1400D16E7`,
  file `0xCFBB0`-`0xD0AE7`. Prologue bytes at file `0xCFBB0`:
  `41 57 41 56 41 55 41 54 56 57 55 53 48 81 ec 38 02 00 00`
  (`push r15/r14/r13/r12/rsi/rdi/rbp/rbx; sub rsp, 0x238`).
- Only one caller of the handler exists in the whole `.text`: the `call` at file `0x6E4BC`
  (VA `0x14006F0BC`), bytes `e8 ef 16 06 00` (`call 0x1400D07B0`).
- The command name literal is embedded inline in the dispatcher at file `0x69E24`
  (VA `0x14006AA24`):
  `48 b8 72 61 72 65 6c 6f 6f 74 49 39 06 0f 84 78 46 00 00`
  = `movabs rax, "rareloot"; cmp qword ptr [r14], rax; je 0x14006F0AF`.
- The 4-byte prefix compare at file `0x69C1C` (VA `0x14006A81C`):
  `41 81 3e 72 61 72 65 0f 84 86 48 00 00`
  = `cmp dword ptr [r14], "rare"; je 0x14006F0AF` (target recomputed:
  `0x14006A829 + 0x4886 = 0x14006F0AF`). This is the `rare` prefix immediate from
  `command-inventory-1207.md` section 4; it is spelling evidence only - whether `/rare`
  alone is accepted depends on the per-length bucket guard, which is **UNKNOWN** (see 6).
- Module evidence: the literal `src/rareloot.rs` exists at file `0x1F88FF8` and in the panic
  anchors. `_re/extracted/source_modules.txt:625`:
  `   1  src/rareloot.rs`
  `_re/extracted/panic_anchors.txt:721`:
  `0x0211d0bf  src/rareloot.rs`
  That the handler belongs to that module is an inference from the usage-string references
  (the only function in the image referencing them), not a symbol-level proof.
- The command is **not** in the built-in help table (78 entries, `command-inventory-1207.md`
  section 1) and **not** in the multiplayer command arrays (checked below).

## 2. Syntax forms

Two usage literals, both UTF-8 `§` = `c2 a7`:

1. File `0x1F38ED5` (VA `0x141F3B2D5`), length `0x37` (55) - the length is the `mov r8d, 0x37`
   at file `0xCFE90`:
   `§cUsage: /rareloot sword|gold|chest|shop|goldchest ...`
   Raw bytes:
   `c2 a7 63 55 73 61 67 65 3a 20 2f 72 61 72 65 6c 6f 6f 74 20 73 77 6f 72 64 7c 67 6f 6c 64 7c 63 68 65 73 74 7c 73 68 6f 70 7c 67 6f 6c 64 63 68 65 73 74 20 2e 2e 2e`
   (The inventory's `0x1f38edf` anchor points inside this same literal, at the `/` of
   `/rareloot`; the full colored string starts at `0x1F38ED5`.)
2. File `0x1F38F0C` (VA `0x141F3B30C`), length `0x65` (101) - `mov r8d, 0x65` at file
   `0xD03E3`:
   `§cUsage: /rareloot sword [ice|fire|magic] [single|burst|rapid|explosive] [s1-5] [d1-5] [aoe] [metal]`

Argument parsing in the handler (all VA addresses inside `0x1400D07B0`):

| step | address | evidence |
|---|---|---|
| split args | `0x1400D0887` | `call 0x1403F7090` |
| first arg length 4 -> `gold`/`shop` | `0x1400D08C3` | `cmp rcx, 4; je 0x1400D09A8` |
| first arg length 9 -> `goldchest` | `0x1400D08CD` | `cmp rcx, 9; je 0x1400D0A6C` |
| first arg length 5 -> `sword`/`chest` | `0x1400D08D7` | `cmp rcx, 5; jne 0x1400D0A8A` (usage) |
| `sword` | `0x1400D08E1`-`0x1400D08F1` | `mov ecx,0x726F7773` ("swor") / `[rax+4]^'d'`; `je 0x1400D0C64`; bytes at file `0xCFCE1`: `b9 73 77 6f 72 33 08 0f b6 50 04 83 f2 64 09 ca 0f 84 6d 03 00 00` |
| `chest` | `0x1400D08F7`-`0x1400D0907` | `mov ecx,0x73656863` ("ches") / `[rax+4]^'t'`; `jne 0x1400D0A8A`; else `0x1400D090D` |
| `gold` | `0x1400D09A8` | `cmp dword [rax], 0x646C6F67` ("gold"); `je 0x1400D0C13`; bytes at file `0xCFDA8`: `81 38 67 6f 6c 64 0f 84 5f 02 00 00` |
| `shop` | `0x1400D09B4` | `cmp dword [rax], 0x706F6873` ("shop"); `jne usage`; else `0x1400D09C0`; bytes: `81 38 73 68 6f 70 0f 85 ca 00 00 00` |
| `goldchest` | `0x1400D0A6C` | `movabs rcx, 0x73656863646C6F67` ("goldches") / `[rax+8]^'t'`; `je 0x1400D0B49`; bytes at file `0xCFE6C`: `48 b9 67 6f 6c 64 63 68 65 73 48 33 08 0f b6 40 08 48 83 f0 74 48 09 c8 0f 84 bf 00 00 00` |
| anything else | `0x1400D0A8A` | print usage 1 (`mov r8d, 0x37; call 0x14021C670`); bytes at file `0xCFE8A`: `48 8d 15 44 a8 e6 01 41 b8 37 00 00 00 48 89 f1 e8 d1 bb 14 00` |
| sword options only when >= 2 args | `0x1400D0C64` | `cmp r12, 2; jae 0x1400D0F12`; bytes at file `0xD0064`: `49 83 fc 02 0f 83 a4 02` |
| sword option parse failure -> usage 2 | `0x1400D0FD7` | `cmp bl, 2; jne 0x1400D0FF6` then `0x1400D0FDC` print usage 2 (`mov r8d, 0x65`); bytes at file `0xD03DC`: `48 8d 15 29 a3 e6 01 41 b8 65 00 00 00 48 89 f1` |

The option parser itself is `call 0x1410BDB20` at `0x1400D0FCF` with `r8 = 0x303000200`; its
internal grammar is not analyzed (UNKNOWN).

## 3. Local vs multiplayer routing

- The two multiplayer `&str` arrays contain no `rareloot`/`rare` entry. Verified from the
  installed image: array A at VA `0x1422182F0` begins
  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
  and array B at VA `0x142218418` begins
  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`.
- The command is matched in the local dispatch chain and the handler is called directly:
  `0x14006A81C`/`0x14006AA24` -> `je 0x14006F0AF` -> `mov rcx,[rsp+0x38]; mov rdx,r15;
  mov r8,[rsp+0x40]; call 0x1400D07B0` (`0x14006F0AF`-`0x14006F0BC`).
- There is no server-send call on that path, and the handler's call graph is local:
  `0x14021C670` (chat text), `0x1400299C0` (give/feedback), `0x14095F8C0`, `0x140960770`
  (loot rollers), `0x1408E8700` (world entity spawn), `0x1407D5C70`, `0x14077D690`
  (shop-view/mesh), `0x141275040`, `0x14095FED0`, `0x1400D4D00`, plus allocator/free helpers.
  It mutates the client/world pointed to by `rsi`, e.g. `[rsi+0xDA90]` passed to the spawn
  routine at `0x1400D1105` (`call 0x1408E8700`, bytes at file `0xD0505`:
  `e8 f6 75 81 00 48 c7 44`).

Conclusion: `/rareloot` is handled entirely client-side in this build; nothing routes it to a
server.

## 4. Gates

Only one gate is on the path; it **allows** the command.

- **Realm (connected test realm) check.** In the dispatcher, before the command is split:
  `0x1400693DD`: `call 0x1411E3780` (rcx = command text, rdx = length, r8 = args)
  `0x1400693EB`: `test al, al`
  `0x1400693F2`: `je 0x140069478` -> prints
  `That command is unavailable in the connected test realm. /test returns you to your previous realm.`
  (string VA `0x141F439E3`, `mov r8d, 0x62` at `0x14006947F`).
  The predicate `0x1411E3780` switches on `rdx-2` (length-2, jump table at VA `0x14220D1E0`).
  For length 9 (`/rareloot`, index 7) the target is `0x1411E388E`:
  `movabs rax, "/newworld"; ... je 0x1411E3C4A` (returns false for `/newworld`) and
  `movabs rax, "/tpaccept"; ... setne al; ret` (returns false for `/tpaccept`, true for
  everything else). `/rareloot` therefore returns `al = 1` and is dispatched.
- **Privilege (operator):** none in the `/rareloot` path. Operator-gated commands are matched
  in the multiplayer region (e.g. `/tp`, `/gamemode`, `/op` at `0x140069...`), not here. The
  rareloot match branches straight to the call with no test in between.
- **Gamemode:** none found in dispatch or handler entry. No reference to a gamemode check
  appears between `0x14006A81C`/`0x14006AA24` and `0x14006F0BC`, and the handler prologue
  (`0x1400D07B0`-`0x1400D0897`) only parses arguments.
- **Mirror:** none (the mirror gate is `/home`-specific; string
  `§cYou can't use /home here unless you have a magic mirror.` at `0x141F43877`, referenced at
  `0x14006C48E`).
- **Other state branches inside the handler (not entry gates):**
  - `0x1400D114F`: `cmp qword ptr [rsi+0x7FE0], -1; je ...` in the `shop` tail.
  - `0x1400D1453`: `cmp dword ptr [rsi+0xC8B0], 2; je ...` in the `shop` tail; bytes at file
    `0xD0853`: `83 be b0 c8 00 00 02 0f 84 3f f6 ff ff`.

## 5. Observable effects (what the code provably does)

Common: `rcx` = client/world pointer (`rsi`), `rdx` = argument blob, `r8` = argument count.

- `sword` (`0x1400D0C64`, `0x1400D0F12`/`0x1400D0F8D`): parses
  `[ice|fire|magic] [single|burst|rapid|explosive] [s1-5] [d1-5] [aoe] [metal]`
  (option parser `0x1410BDB20`), packs a bitfield at `[rsp+0xE8]`
  (`0x1400D14B2`), allocates and builds one item record, then calls the give routine
  `0x1400299C0` at `0x1400D1511` (bytes at file `0xD0911`: `e8 aa 84 f5 ff`).
- `gold` (`0x1400D0C13`): calls `0x14095F8C0` (loot roller) and then give `0x1400299C0`
  at `0x1400D0954` (file `0xCFD54`: `e8 67 90 f5 ff`).
- `chest` (`0x1400D090D`): calls `0x140960770` (loot roller that references the ore/material
  name table at `0x141FA5028`, e.g. `ironIrongoldGoldcopperCopper...`) and then give
  `0x1400299C0` at `0x1400D0928` (file `0xCFD28`: `e8 43 fe 88 00`).
- Give/feedback routine `0x1400299C0` lives next to the module string `src/shopview.rs` and
  prints `§7Gave §d` + placeholder (UTF-8 bytes at file `0x1F2F670`:
  `0b c2 a7 37 47 61 76 65 20 c2 a7 64 c0 00`). That it also inserts into the inventory is
  **inferred** from the routine's role, not proven here.
- `shop` (`0x1400D09C0` -> `jmp 0x1400D10AA`): reads the angle floats
  `[rsi+0xE64C]`/`[rsi+0xE650]`, computes a facing position relative to
  `[rsi+0xE628..0xE630]`, spawns an entity with `0x1408E8700` into `[rsi+0xDA90]`
  (`0x1400D1105`), calls `0x141275040` (`0x1400D114A`), consults `[rsi+0x7FE0]`
  (`0x1400D114F`), builds a six-entry vector in `[rsi+0xC938]` with qword ids
  `0x10150, 0x3011E, 0x20123, 0x101F4, 0x30140, 0x50250` and counts
  `0x1E, 0xC, 0x10, 0x2D, 0xE, 0xA` (`0x1400D12F5`-`0x1400D13DD`), calls `0x1400D4D00`
  (`0x1400D144E`), and if `[rsi+0xC8B0] != 2` writes
  `[rsi+0xC910] = 1.0f` (`0x3F800000`) and `[rsi+0xC92C] = 999.0f` (`0x4479C000`)
  (`0x1400D1460`, `0x1400D146A`; bytes at file `0xD0860`:
  `c7 86 10 c9 00 00 00 00 80 3f c7 86 2c c9 00 00 00 c0 79 44`).
- `goldchest` (`0x1400D0B49`): computes a facing direction, calls `0x1407D5C70` with
  `rcx = [r15+0x88F0]` (`0x1400D0D93`) and `0x14077D690` with `rcx = [rsi+0x9370]`
  (`0x1400D0DAA`), does further position math, and finally writes normalized angles back to
  `[rsi+0xE64C]`/`[rsi+0xE650]` (`0x1400D0EF4`, `0x1400D0F05`).
- No `/rareloot`-specific feedback message other than the two usage literals and the generic
  `§7Gave §d` was found in the image.

## 6. Unknowns (and what would resolve them)

- **Subcommand semantics of `gold`, `chest`, `shop`, `goldchest`** (which item/entity each
  produces): UNKNOWN. The concrete ids/records are listed in section 5; resolving needs
  decompilation of `0x14095F8C0`, `0x140960770`, `0x1407D5C70`, `0x14077D690`,
  `0x1400D4D00` and the item-id table in a BN session on the 1207 image.
- **Whether `/rare` alone is a legal alias:** UNKNOWN. The 4-byte `rare` compare exists and
  branches to the handler (`0x14006A81C`), but proving it needs the per-length bucket guard
  trace; the full `rareloot` compare at `0x14006AA24` is the canonical spelling.
- **Sword option semantics** (`ice|fire|magic`, `single|burst|rapid|explosive`, `s1-5`,
  `d1-5`, `aoe`, `metal` -> item properties/ids): UNKNOWN; needs analysis of the parser
  `0x1410BDB20` and the bit-packing at `0x1400D1029`-`0x1400D14AD`.
- **Identification of client fields** `0xE628`-`0xE668`, `0xE64C`/`0xE650`, `0xDA90`,
  `0x9370`, `0x88F0`, `0x7FE0`, `0xC8B0`, `0xC910`, `0xC92C`: UNKNOWN names; offsets and
  usage are proven, names would come from cross-referencing other commands/dumps.
- **Whether the spawn/give helpers impose hidden gamemode or world restrictions:**
  UNKNOWN; no check is visible in the handler, but the callees were not decompiled.
- **Module attribution to `src/rareloot.rs`:** inferred from the usage references and the
  module string; a symbol/`.pdata`-to-source mapping would make it exact.

## 7. Evidence index (file:line citations)

- `.opencode-findings/command-inventory-1207.md:159`:
  `| `/rareloot` | `§cUsage: /rareloot sword|gold|chest|shop|goldchest`; `/rareloot sword [ice|fire|magic] ...` | `0x1f38edf` / VA `0x141f3b2df` |`
- `docs/ITEMS.md:591`:
  `| 570 (0x23a) | `gold_chest` | Gold Chest | not established | `0x1410b6050` |`
- `_re/extracted/source_modules.txt:625`:
  `   1  src/rareloot.rs`
- `_re/extracted/panic_anchors.txt:721`:
  `0x0211d0bf  src/rareloot.rs`
- `_re/extracted/shader_01_0x219416f.wgsl:173`:
  `    // an enchanted thing held or lying about glimmers (rareloot::MESH_GLIMMER)`
- Binary windows (1207 image): `0x69C1C`, `0x69E24`, `0x6E4BC`, `0xCFBB0`, `0xCFCE1`,
  `0xCFDA8`, `0xCFE6C`, `0xCFE8A`, `0xCFD28`, `0xCFD54`, `0xD0064`, `0xD03DC`,
  `0xD0505`, `0xD084E`, `0xD0853`, `0xD0860`, `0xD0911`, `0x1F38ED5`, `0x1F38F0C`,
  `0x1F2F670`, `0x1422182F0`, `0x142218418` - all quoted verbatim in sections 1-5.

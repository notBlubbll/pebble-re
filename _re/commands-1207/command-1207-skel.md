# `/skel` in Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (its `Pebble.exe` is the older 2026121206 build).

Method: read-only static analysis of the 1207 image with a PE section parser plus Capstone disassembly
(capstone 5.0.7, installed locally). No Binary Ninja analysis was started, no client/server was attached or
restarted, no tracked file, binary, save or asset was modified. Addresses are `file offset / VA`; image base is
`0x140000000`, and for `.text` `file = VA - 0x140000c00`. Because the target is a binary, citations are byte
offsets with the exact instruction bytes or string bytes quoted instead of line numbers.

## Executive summary

`/skel` exists as a hidden, purely local developer command in 1207. The dispatcher compares the literal `skel`
at `0x14006a7a7` (`41 81 3e 73 6b 65 6c` = `cmp dword ptr [r14], 0x6c656b73`) and jumps to the handler at
`0x14006ee27`. The handler parses `/<sub> [left|right]`, finds the nearest qualifying entity within 32 blocks,
and mutates that entity's animation state; for the special sub-commands `die`/`kill`/`crumble`, `hurt`/`hit`,
and `dissolve`/`dust`/`sun` it also touches entity timers, calls an entity damage/effect helper, and (for death)
plays the `skel_death` sound. There is **no privilege, gamemode, realm or mirror gate** anywhere in the dispatch
path or handler; the only gates are "a target entity is nearby", "the sub-command is recognised", and the
optional side argument. No network send exists in the path, so the effect is client-local: `/skel` is not one of
the 23 multiplayer command names and changes are not transmitted. On success the command prints nothing.

## 1. Existence and dispatch

- Dispatcher compare `0x14006a7a7` / file `0x69ba7`:
  `41 81 3e 73 6b 65 6c` = `cmp dword ptr [r14], 0x6c656b73` (`skel` in memory order), immediately followed by
  `0f 84 73 46 00 00` = `je 0x14006ee27`.
- Handler entry `0x14006ee27` / file `0x6e227`:
  `48 83 7c 24 40 00` = `cmp qword ptr [rsp + 0x40], 0` and `0f 84 0e 0c 00 00` = `je 0x14006fa41`
  (argument count 0 jumps to the default-subcommand block).
- `/skel` is **not** in the built-in help table (78 entries at `0x1f370b0` / VA `0x141f394b0`) and **not** in
  either multiplayer `&str` array (`0x2215ef0` / VA `0x1422182f0`, `0x2216018` / VA `0x142218418`). It is a
  dev/hidden command discovered only through the dispatcher chain and its usage literal.
- The usage literal is at file `0x1f34e41` / VA `0x141f37241`, length `0x55` (85 bytes, including the UTF-8
  `C2 A7` "§" and the `c` colour code):
  `§cUsage: /skel <spin|fumble|shudder|sword|shield|bow|dissolve|hurt|die> [left|right]`.
  It is loaded at `0x14006fb7d`: `41 b8 55 00 00 00` (`mov r8d, 0x55`) + `48 8d 15 bd 76 ec 01`
  (`lea rdx, [rip + 0x1ec76bd]` -> `0x141f37241`).
- Correction to `.opencode-findings/command-inventory-1207.md:160`, which lists the literal at `0x1f34e4b` /
  VA `0x141f3724b`: that offset is the `/` inside `/skel`; the actual string begins 10 bytes earlier at
  `0x1f34e41` and is referenced as one 0x55-byte slice.

## 2. Syntax forms and argument parsing

Accepted forms:

- `/skel` (no arguments): the default sub-command is **`fumble`**. `0x14006fa41` calls `0x1400292b0`, which
  allocates and fills a 6-byte string: `mov dword ptr [rax], 0x626d7566` (`fumb`) and
  `mov word ptr [rax + 4], 0x656c` (`le`), returning len 6. Side defaults to `+1.0`.
- `/skel <sub>`: side defaults to `+1.0`.
- `/skel <sub> <left|right>`: only the **first byte** of the second argument is examined:
  - `0x14006ee78`: `cmp qword ptr [rsp + 0x40], 1` / `je 0x14006fa56` - exactly one argument -> default side.
  - `0x14006ee84`: `cmp qword ptr [rsi + 0x28], 0` / `je 0x14006fa56` - empty second argument -> default side.
  - `0x14006ee8f`: `mov rax, qword ptr [rsi + 0x20]`; `0x14006ee93`: `cmp byte ptr [rax], 0x6c` (`'l'`);
    `0x14006ee96`: `jne 0x14006fa56`.
  - `0x14006ee9c`: `movd xmm0, dword ptr [rip + 0x1eaca44]` -> constant at `0x141f1b8e8` = `-1.0f` (`left`).
  - Default constant at `0x14006ee70` -> `0x141f1b8b0` = `+1.0f` (`right`).
  So `left` is selected by the first letter `l` (any argument starting with `l`), and every other spelling -
  including `right`, garbage, or an empty string - gives `+1.0`. Extra arguments beyond the second are ignored
  (the code never checks argc > 2 after the side parse).
- The first argument is passed through `0x141e59b20` at `0x14006ee4b` before use. What that helper does
  (trim/case-fold/split) is **UNKNOWN**.

## 3. Sub-commands and their code paths

The action executor `0x140029310` is called from exactly one place, `0x14006fb6e` (the `/skel` handler); it
dispatches on the length of the sub-command (`lea r9, [r8 - 3]; cmp r9, 5; ja default` at `0x140029324`), then
falls through to the animation parser `0x140f1b570` for the default case
(`jmp 0x140f1b570` at `0x140029501`; `r8` still holds the length, `rdx` the string pointer, `rcx` the animation
struct, `xmm3` the side constant).

Executor special cases (length-switched):

| sub-command (len) | compare site | target | effect |
|---|---|---|---|
| `die` (3) | `0x14002937f` (`di`+`e`) | `0x1400293e1` | entity `+0x194 = 0`, `+0x20c = 0`; computes a point in front of the entity; `0x140f2c7f0(..., 0x3e8, &pos, 1.0)`; on success plays sound `skel_death` |
| `hit` (3) | `0x140029361` (`hi`+`t`) | `0x140029532` | entity `+0x194 = 0`; `0x140f2c7f0(..., 1, &pos, 1.0)` |
| `sun` (3) | `0x140029343` (`su`+`n`) | `0x140029506` | entity `+0x278 = 0x38d1b717` (1e-4 timer) |
| `dust` (4) | `0x1400293bd` | `0x140029506` | same as `sun` |
| `hurt` (4) | `0x1400293c9` | `0x140029532` | same as `hit` |
| `kill` (4) | `0x1400293d5` | `0x1400293e1` | same as `die` |
| `crumble` (7) | `0x14002939f` (`crum`+`mble`) | `0x1400293e1` | same as `die` |
| `dissolve` (8) | `0x1400294b5` (`movabs r9, 0x65766c6f73736964`) | `0x140029506` | same as `sun` |

Animation parser `0x140f1b570` (length switch `add r8, -3; cmp r8, 4; ja 0x140f1b5a3` at `0x140f1b570`-
`0x140f1b578`; unknown names return `al = 0` at `0x140f1b5a3`: `xor eax, eax; ret`):

| sub-command | compare site | target | fields written (anim struct at entity `+0x13c`) |
|---|---|---|---|
| `bow` | `0x140f1b58b` | `0x140f1b7d5` | `+0x8d = 2` |
| `spin`, `turn` | `0x140f1b70c`, `0x140f1b714` | `0x140f1b78d` | `+0x44 = 0`, `+0x3c = 1e-4`, `+0x40 = side`, `+8 = 0`, `+0x34 = 0`, `+0x30 = max(+0x30, 5.0)` |
| `prod`, `slip` | `0x140f1b71c`, `0x140f1b724` | `0x140f1b775` | `+0x3c = 0`, `+0x4 = 0`, `+0x44 = 1e-4`, `+0x48 = side` |
| `bang`, `drum` | `0x140f1b72c`, `0x140f1b738` | `0x140f1b7df` | `+0x8d = 1`, `+0x84 = 1e-4` |
| `limp`, `drag` | `0x140f1b744`, `0x140f1b750` | `0x140f1b819` | `+0x4c = side` |
| `walk`, `heal` | `0x140f1b75c`, `0x140f1b764` | `0x140f1b6f1` | `+0x4c = 0` |
| `catch` | `0x140f1b5df` | `0x140f1b775` | as `prod` |
| `shake` | `0x140f1b5f8` | `0x140f1b79f` | `+0x38 = 0.45`, `+8 = 0`, `+0x34 = 0`, `+0x30 = max(+0x30, 5.0)` |
| `taunt` | `0x140f1b611` | `0x140f1b7df` | as `bang` |
| `sword` | `0x140f1b62a` | `0x140f1b7fd` | `+0x8d = 0` |
| `jaunt` | `0x140f1b643` | `0x140f1b807` -> `0x140f1b809` | `+0x4c = 0`, `+0x8c = 1` |
| `creep` | `0x140f1b65c` | `0x140f1b672` | `+0x4c = 0`, `+0x8c = 2` |
| `fumble` | `0x140f1b684` | `0x140f1b775` | as `prod` |
| `shield` | `0x140f1b6a0` | `0x140f1b7f3` | `+0x8d = 1` |
| `archer` | `0x140f1b6bc` | `0x140f1b7d5` | `+0x8d = 2` |
| `nolimp` | `0x140f1b6d8` | `0x140f1b6f1` | `+0x4c = 0` |
| `shudder` | `0x140f1b5a6` | `0x140f1b79f` | as `shake` |
| `shamble` | `0x140f1b5c0` | `0x140f1b809` | `+0x4c = 0`, `+0x8c = 1` |

So the parser accepts far more names than the usage string advertises. Whether `sun`, `hit`, `dust`, `kill`,
`crumble` are intended aliases or leftovers is **UNKNOWN**.

## 4. Local vs multiplayer routing

- `/skel` is absent from both static multiplayer command arrays (23 names: `help, leaderboard, friends, home,
  list, realm, msg, r, tpa, tpaccept, mute, unmute, clearchat, visit, tp, gamemode, op, deop, kick, ban, unban,
  time, weather`).
- The whole `/skel` path only touches local state: the local entity vector at `client+0xd8c0`
  (`0x14006fa84`: `mov rax, qword ptr [rcx + 0xd8c0]`, count `[rcx+0xd8c8]`, stride `0x2b0`), the local chat
  printer `0x14021c670` (`0x14006fb96`), and the local sound/effect helpers. No network send call exists in the
  handler or executor.
- `docs/CHAT_RESEARCH.md:20` - "The tested client intercepted slash commands locally; server-side `/global`,
  `/world` and" - supports that slash commands are handled client-side.
- Therefore `/skel` routing is **local-only**: the mutation is applied to the local entity record and nothing is
  sent to the server. Whether the entity vector also contains server-shared mobs, and whether any of the mutated
  fields are replicated so other players see the animation, is **UNKNOWN** (no replication code was found).

## 5. Gates

No privilege, gamemode, realm, mirror or owner check exists between the dispatcher compare (`0x14006a7ae`,
`je 0x14006ee27`) and the handler, or anywhere in the handler/executor. The gates that do exist:

1. **Target gate** - `0x1400272b0` (called at `0x14006fad0`) walks the current world entity vector
   (stride `0x2b0`) and keeps entities satisfying:
   - `0x14002733b`: `cmp byte ptr [rdx + 0x2a9], 4` / `jne` (entity kind byte must be 4),
   - `0x140027344`: `[entity + 0x210] == 0.0`,
   - `0x140027353`: `[entity + 0x278] == 0.0`,
   - `0x140027395`-`0x1400273a4`: distance to the player `< 32.0` (constant at VA `0x141f195a8`, read as 32.0),
   then picks the nearest of those.
   If none is found (`test rdx, rdx; je 0x14006fb86` at `0x14006fad5`), the handler prints
   `§cNo skeleton nearby. Try /summon skeleton.` (file `0x1f34e15` / VA `0x141f37215`, len `0x2c`, loaded at
   `0x14006fb8c`: `41 b8 2c 00 00 00` + `48 8d 15 82 76 ec 01`).
   Whether kind byte 4 means specifically "skeleton" or a generic mob class is **UNKNOWN**; the finder does not
   compare any mob-type string.
2. **Sub-command gate** - if the executor/animation parser does not recognise the name (`al == 0`), the handler
   prints the usage literal: `0x14006fb73`: `test al, al` / `jne 0x14006fb9b`; else `0x14006fb77` loads the 0x55-byte
   usage string.
3. **Side argument** - only `'l'`-prefixed second argument selects left (`-1.0`), everything else is right
   (`+1.0`) (`0x14006ee70`-`0x14006eea4`).
4. **Rust bounds checks** - entity index vs count (`0x1400293e9`, `0x14002950e`, `0x14002953a`) jump to panic
   stubs (`0x1400296ea`, `0x1400296d6`, `0x1400296fe`, `call 0x141e69f6e`; `ud2`). These are not user-facing gates.

No check of `client+0x3790` (owner/test), `client+0x3bc0` (mirror) or a gamemode field was found in this path.

## 6. Observable effects

- On success there is **no chat feedback**; the handler only prints on failure.
- The nearest qualifying entity's animation struct (entity `+0x13c`) gets the fields listed in section 3
  (`+0x8c`, `+0x8d`, `+0x4c`, `+0x48`, `+0x44`, `+0x40`, `+0x3c`, `+0x38`, `+0x34`, `+0x30`, `+8`), i.e. a visible
  animation change on that entity.
- `left`/`right` changes the sign of the stored value for `spin`, `turn`, `limp`, `drag`, `prod`, `slip`,
  `catch`, `fumble`; all other sub-commands ignore it.
- `die`/`kill`/`crumble`: `entity+0x194 = 0`, `entity+0x20c = 0`, then `0x140f2c7f0(entity_vec, idx, 0x3e8,
  &pos, 1.0)` (lethal-looking amount 1000), and on success a sound is started at `0x1400296b1`
  (`0x1411c1e60`, name `skel_death`, len `0xa` at `0x1400296a4`: `lea rdx, [rip + 0x1f081e5]` + `mov r8d, 0xa`)
  with randomised pitch/volume.
- `hurt`/`hit`: `entity+0x194 = 0`, then `0x140f2c7f0(..., 1, &pos, 1.0)` (amount 1).
- `dissolve`/`dust`/`sun`: `entity+0x278 = 0x38d1b717` = 1e-4. Since the target finder excludes entities with
  `+0x278 != 0`, a dissolved entity becomes invisible to later `/skel` calls.
- `0x140f2c7f0` itself is an entity damage/effect helper (it validates `+0x2a9`, `+0x2a4`, `+0x20c`, `+0x210`,
  `+0x278`, `+0x2a2` and reads `+0x1d0`, `+0x208`, `+0x1d4`...); its exact name and whether it applies damage are
  **UNKNOWN**, but the amount argument (1 vs 1000) and the death sound strongly suggest damage.

## 7. Unknowns and what would resolve them

- Meaning of entity kind byte `+0x2a9 == 4` and of fields `+0x210`, `+0x278`, `+0x194`, `+0x20c`
  -> would need a runtime test (`/summon pig` then `/skel spin`) or the entity source symbols.
- Exact semantics of `0x140f2c7f0` (damage vs particles) and whether `die` actually removes the skeleton
  -> runtime observation or deeper decompilation.
- Whether the animation change replicates to other players in multiplayer
  -> two-client runtime test; no network send was found statically.
- What `0x141e59b20` does to the first argument (trim? lowercase?) -> decompile the helper.
- Whether hidden aliases (`sun`, `hit`, `dust`, `kill`, `crumble`, `turn`, `prod`, `shamble`, ...) are intentional
  -> not resolvable statically; they are simply accepted by the length switch.
- Visual meaning of `left`/`right` -> runtime.
- The `skel_death` sound asset and `0x1411c1e60` signature -> not needed for command semantics.

## 8. Quick reference

| item | file offset / VA |
|---|---|
| dispatcher `cmp ..., "skel"` / `je` | `0x69ba7` / `0x14006a7a7`, `0x14006a7ae` |
| handler entry | `0x6e227` / `0x14006ee27` |
| side parse | `0x6e670`-`0x6e6a4` / `0x14006ee70`-`0x14006eea4` |
| nearest-target finder | `0x266b0` / `0x1400272b0` (radius 32.0 at `0x1f171a8`) |
| default sub-command "fumble" builder | `0x286b0` / `0x1400292b0` |
| action executor | `0x28710` / `0x140029310` (sole caller `0x14006fb6e`) |
| animation parser | `0xf1a970` / `0x140f1b570` (callers `0x140029501`, `0x140067015`, `0x140067144`) |
| usage literal | `0x1f34e41` / `0x141f37241`, len `0x55`, loaded at `0x14006fb7d` |
| no-skeleton literal | `0x1f34e15` / `0x141f37215`, len `0x2c`, loaded at `0x14006fb8c` |
| death sound name `skel_death` | loaded at `0x1400296a4`, played at `0x1400296b1` |

Earlier inventory reference: `.opencode-findings/command-inventory-1207.md:160` -
`| `/skel` | `§cUsage: /skel <spin|fumble|shudder|sword|shield|bow|dissolve|hurt|die> [left|right]` | `0x1f34e4b` / VA `0x141f3724b` |`
(the literal actually starts at `0x1f34e41`; `0x1f34e4b` is the `/` inside the command name).

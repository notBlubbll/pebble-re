# `/create <wand|ring|trim|cape> [options]` - Pebble 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). The repo-root `Pebble.exe` is the older 2026121206 build; every
address below is the installed 1207 image.

Method: read-only static analysis (pefile + Capstone 5.0.7, existing dumps/docs, raw byte
inspection). No Binary Ninja analysis was started, no client was attached or restarted, no
binary/save/asset/tracked file was modified.

Address conventions: `.text` file offset = VA - `0x140000c00`; `.rdata` file offset =
VA - `0x140002400`. Section table checked directly (`ImageBase 0x140000000`).

## Executive summary

`/create` exists in 2026121207 and is a **local client-side chat command**, dispatched in
the big local command chain at `0x14006aaf0` (6-byte compare `"create"`) which calls the
handler `0x14010fce0`. The handler requires a 4-character kind (`wand`, `ring`, `trim`,
`cape`, case-insensitive) and routes each kind to a separate parser/generator. There is
**no privilege, gamemode, realm, mirror or operator gate** anywhere in the `/create` call
tree: none of the known gate fields (`0x3790`, `0x3791`, `0x3793`, `0x3bc0`, `0x3bc8`,
`0x5ec8`, `0xee11`, `0xee12`) is read, and the live-creative whitelist function
`0x1402f3010` is never called. The command is not in the multiplayer command arrays and its
call tree contains no network send. It builds item stack(s) and passes them to a local
give/spawn routine `0x140110360` (chat "Created" message + particle burst + a 0x70-byte
record appended to the vector at `client+0xc7f0`). Proven base item ids: wand = 310
(`0x136`), cape = 297 (`0x129`), trim = 598 (`0x256`, `world_trim`). Ring goes through the
generator `0x14013f2f0`; its exact item id(s) were not statically recovered.

## 1. Existence and dispatch

- Help table entry 9 (78-entry `(syntax, description)` table): syntax
  `/create <wand|ring|trim|cape> [options]`, description
  `create random or customized equipment`.
  - `.opencode-findings/command-inventory-1207.md:55`:
    ` 9 /create <wand|ring|trim|cape> [options]               - create random or customized equipment`
  - Syntax string: `.rdata` file `0x1f35f58` / VA `0x141f38358`, 39 bytes
    (descriptor at file `0x1f371d0`: ptr `0x141f38358`, len 39).
  - Description string: file `0x1f35f7f` / VA `0x141f3837f`, 37 bytes
    (descriptor at file `0x1f371e0`: ptr `0x141f3837f`, len 37).
- Local dispatcher compare, `.text` file `0x69ef0` / VA `0x14006aaf0`:

  ```
  0x14006aaf0  b8 63 72 65 61     mov eax, 0x61657263      ; "crea"
  0x14006aaf5  41 33 06           xor eax, dword ptr [r14]
  0x14006aaf8  41 0f b7 4e 04     movzx ecx, word ptr [r14 + 4]
  0x14006aafd  81 f1 74 65        xor ecx, 0x6574          ; "te"
  0x14006ab03  09 c1              or ecx, eax
  0x14006ab05  0f 84 ...          je 0x14006ba9b
  ```

- Dispatch target, `.text` file `0x6ae9b` / VA `0x14006ba9b`:

  ```
  0x14006ba9b  48 89 f1           mov rcx, rsi
  0x14006ba9e  e8 3d 42 0a 00     call 0x14010fce0       ; /create handler
  0x14006baa3  e9 ...             jmp 0x14006c761
  ```

- The command name also occurs in a `.rdata` command/entity token pool at file `0x221848f`
  (`program: ... crash-sent.txt/create/summon/spawn/loot/newpig...`), but that pool has no
  pointer to it and is not needed to establish dispatch.

## 2. Handler `0x14010fce0` (0x14010fce0-0x14011035b, bounds from `.pdata`)

Argument parsing (`rcx` = client state, `rdx` = `&str` argument array, `r8` = number of
tokens):

- `0x14010fd05 mov rsi, rcx` keeps the client state.
- `0x14010fd08 test r8, r8` / `je 0x14010fd2d`: no argument -> print the generic usage
  message (below) and return.
- The first token is lowercased into a heap buffer (SIMD `paddb 0x20` for `A`-`Z`), then:
  - `0x14010fec6 cmp r13, 4` / `jne 0x14010fef8`: kind must be exactly 4 characters.
  - `0x14010fecc 81 3f 77 61 6e 64` -> `wand`, `je 0x14010ff3a`
  - `0x14010fed4 81 3f 72 69 6e 67` -> `ring`, `je 0x14010ff79`
  - `0x14010fee0 81 3f 74 72 69 6d` -> `trim`, `je 0x14010ffae`
  - `0x14010feec 81 3f 63 61 70 65` -> `cape`, `je 0x1401101a7`
  - Anything else frees the buffer and prints the generic usage (`0x14010ff09`).

The usage strings are `(ptr,len)` slices into the packed UI-message blob:

| kind / fallback | file off | VA | len | exact bytes |
|---|---|---|---|---|
| generic invalid kind / no args | `0x1f3b88d` | `0x141f3dc8d` | `0x2f` | `\xc2\xa7cUse /create <wand\|ring\|trim\|cape> [options].` |
| cape error | `0x1f3b8bc` | `0x141f3dcbc` | `0x3f` | `\xc2\xa7cUse /create cape [colour, adjective, or @ore] [cape effect].` |
| trim error | `0x1f3b8fb` | `0x141f3dcfb` | `0x35` | `\xc2\xa7cUse /create trim [effect name or ID] [color=blue].` |
| ring usage (passed to generator) | `0x1f3b930` | `0x141f3dd30` | `0x18` | `/create ring [adjective]` |
| wand error | `0x1f3b948` | `0x141f3dd48` | `0x5e` | `\xc2\xa7cUse /create wand [magic\|fire\|ice] [single\|burst\|rapid\|explosion] [speed1-5] [dmg1-5] [aoe].` |

(`\xc2\xa7c` is the binary's `§c` colour marker.) The generic literal is loaded at
`0x14010fd48 4c 8d 25 3e df e2 01` (`lea r12,[rip+0x1e2df3e]` -> `0x141f3dc8d`) with
`0x14010fd42 mov r15d, 0x2f`; the per-kind literals are loaded the same way
(`0x140110131` wand, `0x1401101c6` cape, `0x14010fff4` trim).

## 3. Options per kind

### 3.1 Documented syntax (authoritative usage strings, section 2)

- `wand`: `[magic|fire|ice] [single|burst|rapid|explosion] [speed1-5] [dmg1-5] [aoe]`
- `ring`: `[adjective]`
- `trim`: `[effect name or ID] [color=blue]`
- `cape`: `[colour, adjective, or @ore] [cape effect]`

### 3.2 Wand

- Parser: `0x1410bdd20-0x1410be44c`. It iterates the tokens, normalises each with
  `0x141e59b20`, then dispatches by token **length 3..10** through the jump table at
  `0x1421c5f58` (`0x1410bddb6 lea rax,[r13-3]; cmp rax,7; ja invalid`).
- The property-name pool at `.rdata` file `0x223009d` is exactly
  `magicburstrapidexplosionaoenoaoespeed1speed2speed3speed4speed5dmg1dmg2dmg3dmg4dmg5`
  (preceded by `(ptr,len)` descriptors; confirms `magic`, `burst`, `rapid`, `explosion`,
  `aoe`, `noaoe`, `speed1-5`, `dmg1-5`).
- Additional option words accepted by the same parser (each proven by a `xor` compare, all
  case-folded):
  - len 3: `ice` (`0x1410bddcd`), `aoe` (`0x140...` compare at `0x1410bddde6`), `hex`
    (`0x1410bde03`).
  - len 4: `fire` (`0x1410be128`), `bolt` (`0x1410be135`), `fast` (`0x1410be142`),
    `boom` (`0x1410be14f`), `blow` (`0x1410be15c`), `mage` (`0x1410be165`),
    `ring` (`0x1410be16e`).
  - len 5: `magic` (`0x1410bdec9`), `flame` (`0x1410bdee2`), `frost` (`0x1410bdefb`),
    `shock` (`0x1410bdf14`), `storm` (`0x1410bdf2d`), `spark` (`0x1410bdf46`),
    `burst` (`0x1410bdf5f`), `rapid` (`0x1410bdf78`), `blast` (`0x1410bdf91`),
    `float` (`0x1410bdff8`), `hexes` (`0x1410be011`), `cyclone` (`0x1410be026`),
    `arcane` (`0x1410be059`), `single` (`0x1410be075`), `spread` (`0x1410be091`),
    `splash` (`0x1410be0ad`), `aoe=n` (`0x1410bdfdf`), `noaoe` (`0x1410bdfc3`).
  - len 7: `thunder` (`0x1410bde54`), `shotgun` (`0x1410bde70`), `aoe=yes`
    (`0x1410bde8c`), `confuse` (`0x1410bdea8`).
  - len 8: `lighting` (`0x1410be195`), `electric` (`0x1410be1a9`),
    `levitate` (`0x1410be1bd`).
  - len 9: `lightning` (`0x1410be1ef`), `explosion` (`0x1410be211`),
    `explosive` (`0x1410be233`), `confusion` (`0x1410be255`).
  - len 10: `levitating` (`0x1410be102`).
- Result: the handler builds one 0x20-byte stack at `[rsp+0x78]` and calls the give routine
  with `r8d = 1`. The stack carries item id `0x136` (310, `wand`) and count 1:

  ```
  0x140110116  48 c7 84 24 88 00 00 00 36 01 01 00   mov qword ptr [rsp + 0x88], 0x10136
  ```

  `docs/ITEMS.md:506`: `| 310 (0x136) | \`wand\` | Wand | not established | \`0x1410b0a7b\` |`
  The packed dword at stack `+8` is the wand data (speed/damage/aoe bits). Its exact bit
  fields were not fully proven - UNKNOWN.

### 3.3 Ring

- `0x14010ff79`: adjective token is looked up by `0x141317960`, a case-insensitive
  linear search over a runtime vector of 24-byte entries (count at `0x141e835d0`, ptr at
  `0x141e835c8`, cap at `0x141e835c0`). Returns `ax = 1` and index in `edx` when found.
- If no token, or one token, it calls the generator `0x14013f2f0-0x14013fd9e` with the
  literal `/create ring [adjective]` (`0x141f3dd30`) at `[rsp+0x30]` and count at
  `[rsp+0x28]`; a second token is parsed in the `0x1401101dd` arm against another table
  (`0x140423b50`, `0x140b4d620`, table `0x141f...`).
- The generator produces a vector of stacks, then `0x1401102c7` calls the give routine.
- The base ring item id is **not proven**: the generator contains no `0x255`/`0x10255`
  immediate. `docs/ITEMS.md:615` lists ring as id 597:
  `| 597 (0x255) | \`ring\` | Ring | ring slot family | \`0x1410b6b3e\` |`
- UNKNOWN: the adjective vocabulary and the exact item id(s) generated.

### 3.4 Trim

- Parser: `0x1413485f0-0x141348d3f`. It lowercases/copies tokens, parses an optional
  effect token (name or numeric ID) and an optional `color=<name>` token:
  - `0x141348872 mov ecx, 0x6f6c6f63` (`"colo"`) and `0x14134889d mov edx, 0x3d72756f`
    (`"our="`) implement the `color=` prefix check.
  - `0x1419639f0` handles the numeric-ID form; `0x1411dbe40` / `0x1411df0c0` resolve the
    effect; `0x141347e00` hashes/parses color or effect names.
- Base item is **598 `world_trim` (`0x256`)**, count 1. The constant is loaded from
  `.rdata` file `0x2225380` (`56 02 01 00` = `0x00010256`) at `0x141348a80` /
  `0x141348b67` and stored to the result stack at
  `0x141348c22 movd dword ptr [rsi + 0x10], xmm0`:
  `docs/ITEMS.md:616`: `| 598 (0x256) | \`world_trim\` | World Trim | not established | \`0x1410b6c28\` |`
- On an unknown effect/colour the parser writes `[rsi+0x18] = 0xff` (`0x141348c4c`,
  `0x141348cb6`); the handler then prints the trim usage literal.
- `docs/ITEMS.md:187`: `Usage: /trim <effect-id|world|bound|none> [hand|armor|shield|ring|cape|all]`
  (the separate `/trim` command; shows the trim/equipment vocabulary is shared).
- UNKNOWN: the full colour-name and effect-name vocabularies (runtime hash tables).

### 3.5 Cape

- Parser: `0x141348370-0x1413485ea`. Base item is **297 `cape` (`0x129`)**:
  - `0x141348434 c7 44 24 60 29 01 01 00  mov dword ptr [rsp + 0x60], 0x10129`
  - `0x14134850a 66 ba 29 01              mov dx, 0x129` (id passed to `0x140ea9cd0`)
  - `docs/ITEMS.md:494`: `| 297 (0x129) | \`cape\` | Cape | cape slot family | \`0x1410aff8d\` |`
- `@ore` handling: it walks the 54-entry material table at `0x141fa5360` (stride `0x48`,
  category byte `+0x40 == 4`) and matches a 4-character material name against
  `0x6e6f7269` (`"iron"`) at `0x141348408`. The material is then resolved into the stack
  by `0x1410a5ec0`. Whether other `@ore` names are handled by another arm is UNKNOWN.
- Cape-effect and colour tokens go through `0x141348d40` and `0x141347e00`; failure writes
  `[rsi+0x18] = 0xff` (`0x141348590`, `0x141348596`) and prints the cape usage literal.
- UNKNOWN: exact effect/colour vocabulary and the encoding of the cape-effect field.

## 4. Local vs multiplayer routing

- `/create` is handled by the local dispatcher function `0x1400685e0-0x140073d0d`
  (bounds from `.pdata`); the branch at `0x14006aaf0` calls `0x14010fce0` directly.
- It is **not** one of the multiplayer/chat command names. The two static `&str` arrays
  contain 23 names and no `create`
  (`.opencode-findings/command-inventory-1207.md:140-142`):
  `Union: \`help, leaderboard, friends, home, list, realm, msg, r, tpa, tpaccept,`
  `mute, unmute, clearchat, visit, tp, gamemode, op, deop, kick, ban, unban, time,`
  `weather\` (23).`
- The whole `/create` call tree (`0x14010fce0`, `0x140110360`, `0x1401cd440`,
  `0x14013f2f0`, the four parsers) contains no call that looks like a connection send; the
  give routine only posts a chat line locally via `0x14021c670`.
- `docs/CHAT_RESEARCH.md:20` observes the same client behaviour generally:
  `client intercepted slash commands locally; server-side \`/global\`, \`/world\` and`
- UNKNOWN: whether a server ever observes the created item through some later replication
  path; no send was found in this tree.

## 5. Gates

No privilege / gamemode / realm / mirror / operator gate was found in the `/create` path.

- Handler `0x14010fce0` branches only on argument count, kind length/name, and the
  per-kind parser error byte (`0x14011014b cmp byte ptr [rsp+0x90], 0xff`).
- A Capstone scan of the create call tree (`0x14010fce0`, `0x140110360`, `0x1401cd440`,
  `0x14013f2f0`, `0x1410bdd20`, `0x1413485f0`, `0x141348370`, `0x141317960`) for the known
  gate fields found **zero** references to `0x3790`, `0x3791`, `0x3793`, `0x3bc0`,
  `0x3bc8`, `0x5ec8`, `0x5ecb`, `0xee11`, `0xee12`, `0x39c8`, `0x3c80`, `0x3ca0`,
  `0x3cc0`, `0x3c7c`, `0x275b`. (These are the fields documented for the creative /
  owner / mirror / test-realm gates; e.g. `.opencode-findings/live-creative-1207.md:72`:
  `| 8 | [state+0x3791] == 0 |`.)
- The live-creative whitelist function `0x1402f3010` is not called anywhere in the tree
  (call-target scan of all listed functions). So `/create` does not go through the
  "live creative item" whitelist.
- The only client-state reads in the give/spawn helper `0x1401cd440` are
  `[rsi+0xe6dd]` (`0x1401cd5b3`, `0x1401cd78e`), `[rsi+0x87bc]` (`0x1401cd6e7`),
  `[rsi+0x88f0]` (`0x1401cd704`) and `[rsi+0x957f]` (`0x1401cd972`). For `/create`
  the caller passes `r8d = 0` (`0x1401103f5 xor r8d, r8d`), so the `test bl, bl` at
  `0x1401cd6e3` jumps to `0x1401cd765`, skipping the `0x87bc`/`0x88f0` block entirely.
  The meaning of `0xe6dd` and `0x957f` is not established.
- Consequence (static): in this build `/create` appears usable in survival, spectator,
  multiplayer realms and the private test realm alike. Runtime confirmation was not done
  (read-only static task); treat "usable in every mode" as **strongly indicated, not
  runtime-verified**.

## 6. Observable effects

1. Builds one or more 0x20-byte item stacks (id/count at `+0x10`/`+0x12`, data at `+8`).
2. `0x140110360` (give) loops over the stacks:
   - `0x14107b930(inventory_base = client+0x6d50, &stack, &slot)` normalises/allocates the
     stack.
   - `0x1401cd440(client, &stack, 0)`:
     - appends a 0x70-byte record to the vector at `[rsi+0xc7f0]` (capacity at
       `[rsi+0xc7f8]`, end at `[rsi+0xc800]`), writing element kind `2`, a copy of the
       stack, `dword 0x258` and a zero byte (`0x1401cd529-0x1401cd57e`);
     - computes a position around the player and calls `0x140f24370`;
     - adjusts the newest entity in the `0x2b0`-stride vector at `[rsi+0xd8c0]`, setting
       float `0x3fcccccd` at `+0x22c` and `bl` at `+0x2a8`
       (`0x1401cda3a-0x1401cda5c`).
3. Random particle effect: `0x1411c1e60` with a random float derived from the RNG state at
   `client+0x6c60` (`0x140110413-0x1401104f4`).
4. Chat feedback via `0x14021c670`, format segments at `0x141f3dda6` and `0x141f3ddbb`
   (packed blob, contains the literal `Created ` at file `0x1f3b9bd` and placeholders
   `\xc0`).

UNKNOWN: whether the appended record is a ground item, a particle or an inventory
entry - the vector at `client+0xc7f0` is not identified in the existing findings. The
visible effect is "item stack enters a local client list plus particles plus a Created
message".

## 7. Unknowns / what would resolve them

- Wand data bit layout (`+8` dword): decode the arms at `0x1410be2af` etc. and the
  `0x1410bda80` random generator, or test in-game.
- Ring adjective vocabulary and generated item id(s): dump the runtime vector at
  `0x141e835c0` from a running client, or fully reverse `0x14013f2f0`.
- Trim/cape colour and effect vocabularies: they are hash-table lookups
  (`0x141347e00`, `0x141348d40`); would need runtime table inspection.
- Whether the created stack reaches the inventory or the world: identify the
  `client+0xc7f0` container (or watch a live session).
- Whether `/create` is truly ungated at runtime: execute it in survival/spectator and in
  a multiplayer realm on a test save.
- Meaning of `client+0xe6dd`, `client+0x87bc`, `client+0x88f0`, `client+0x957f`.
- Whether the server ever sees the item: no send in the static call tree, but replication
  systems elsewhere could pick it up.

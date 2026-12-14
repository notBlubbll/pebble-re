# `/give` - Pebble 2026121207 (installed build)

Target (read-only): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610` - the same file/hash pair recorded at
`.opencode-findings/live-creative-1207.md:4-5`:
> Target: `%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe`, 40,893,440 bytes,
> SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610` (matches the requested `8ADE...`).

The hash was not recomputed in this session; every address below is a VA in that 1207 image (the repo-root
`Pebble.exe` is the older 2026121206 build and is not used).

Method: read-only static analysis only. Reused an **already-running** Binary Ninja 5.3 server session on the 1207
image (HLIL / disassembly / xrefs / function bounds), then continued with capstone 5.0.7 + pefile inspection of the
same file after the BN session went away. No fresh BN analysis was started, no binary/save/asset/tracked file was
modified, and no client, server or account was touched.

## Executive summary

- `/give` exists in 2026121207 in two documented help forms (`/give <item> [count]`,
  `/give @<material-id> [item] [count]`) plus undocumented `wand`, `ring`, `[adjective]`, `[metal]` and special-name
  forms. It is handled entirely client-side by one function `sub_14007b240` (`0x14007b240-0x14007d4fb`), reached
  from the local command dispatcher at `0x14006a6c0` (`cmp dword [r14], 'give'` -> `0x14006bdb4` -> `call 0x14007b240`).
- **The `/give` handler has no privilege, gamemode, realm-kind, mirror or live-world gate.** Its complete HLIL reads
  only the inventory vector (`client+0x6d50`), the RNG (`client+0x6c60`), the sound system (`client+0x6550`) and, for
  one item id, an open container (`client+0x9130` / `client+0x7fe0`). It resolves a name to a catalog id, clamps the
  count to the item's max stack, inserts the stack, drops/spawns the overflow, plays a sound and prints `§7Gave ...`.
- **The two messages in the task are not part of `/give`.** `This item can't be created in a live world.`
  (`0x141f4509d`) and `Live creative inventory is unavailable right now.` (`0x141f450c8`) are referenced only from
  the inventory creative-stack function `sub_1402f3010` (`0x1402f3010-0x1402f33ea`): the second is the 14-condition
  local state gate (creative mode `[state+0x5ec8] == 1`, operator-ish `[state+0x5ecb] != 0`, test bytes
  `0x3791/0x3793 == 0`, no open containers, ...), the first is the 206-entry item jump-table default (only 26 ids
  reach the give arm). `/give` consults neither the gamemode byte nor that whitelist.
- `/give` is **not** one of the 23 multiplayer server command names, so this client has no server-side `/give`; the
  handler sends nothing on the wire. Whether a server later accepts the locally changed inventory (progress sync) is
  outside this static analysis and marked UNKNOWN.

## 1. Existence and dispatch in 2026121207

Help table (the authoritative local command list), entries 21-22 - `.opencode-findings/command-inventory-1207.md:67-68`:
> 21 /give <item> [count]                                  - get items (e.g. /give torch 64)
> 22 /give @<material-id> [item] [count]                   - get a catalog material or item made of it

The same text in the binary's `.rdata` blob at `0x141f38595` (and its duplicate client flavour at `0x142157ac5`):
`'/give <item> [count]get items (e.g. /give torch 64)/give @<material-id> [item] [count]get a catalog material or item made of it/wear <item>put on armor, a ring '`

Dispatcher compare and branch, `Pebble.exe (1207) @ 0x14006a6c0`:
```
0x14006a6c0  cmp  dword ptr [r14], 0x65766967
0x14006a6c7  je  0x14006bdb4
```
`0x65766967` is `give` little-endian and `r14` points at the command token after the leading `/` (the same chain's
first compares are `help` = `0x706c6568`, `ctab` = `0x62617463`, `time` = `0x656d6974`). This chain is the
4-letter-command chain of `sub_1400685e0`; `/give` is exactly four letters.

Give arm, `Pebble.exe (1207) @ 0x14006bdb4` (BN disassembly and capstone agree):
```
0x14006bdb4  mov  rcx, rsi
0x14006bdb7  mov  r8, qword ptr [rsp + 0x40]
0x14006bdbc  call  0x14007b240
0x14006bdc1  jmp  0x14006c761
```
Handler bounds from `.pdata`: `0x14007b240-0x14007d4fb` (0x22bb bytes; BN reports 362 basic blocks). `bn.xrefs
0x14007b240` returns exactly one code reference, `0x14006bdbc`, so this is the only `/give` entry point.

The dispatcher is `sub_1400685e0` (`0x1400685e0-0x140073d0d`), the same "chat dispatcher function" as
`.opencode-findings/home-command-1207.md:33`:
> Chat dispatcher function, `Pebble.exe+0x1400685e0`. The `/home` arm (`0x140069d61`):

## 2. Exact syntax strings

Recovered verbatim from `.rdata` this session (`str` = bytes up to NUL; `0xC0`-style marker bytes are shown as `<arg>`):

| VA | text |
|---|---|
| `0x141f38595` | `/give <item> [count]` + `get items (e.g. /give torch 64)` + `/give @<material-id> [item] [count]` + `get a catalog material or item made of it` (help-table blob, followed by `/wear ...`) |
| `0x141f37ee0` | `§cUsage: /give [adjective] <item> [count] [metal]\x08§7Gave <arg>\x04 §f<arg>\x04§7.` |
| `0x141f37f28` | `§cUsage: /give wand [magic\|fire\|ice] [single\|burst\|rapid\|explosive] [speed1-5] [dmg1-5] [aoe] [count]` |
| `0x141f3e824` | `/give [adjective] ring` + `\x08§7Gave <arg>\x04 §d<arg>\x04§7.` |
| `0x141f37f12` | `\x08§7Gave <arg>\x04 §f<arg>\x04§7.` |
| `0x141f37e9d` | `\x08§7Gave <arg>\x01.` |
| `0x141f38018` | `\x08§7Gave <arg>\x12 §fBound Trim§7.` |
| `0x141f37fbf` | `§7Gave §fGold Supporter Pouch§7.` |
| `0x141f37fe2` | `§7Gave §fSnowfall Cape§7.` |
| `0x141f37eaa` | `§cUnknown item form.` |

The `\x08`/`\x04`/`\x01`/`\x12` bytes are serde-style length/marker prefixes for the following format argument,
consumed by the formatter `sub_141e5d5e0` (the same mechanism is visible in every message in the handler HLIL).

## 3. Forms and parsing inside `sub_14007b240`

The handler receives `(client_state, args: &[&str], nargs)` (`arg1`, `arg2`, `arg3` in HLIL). Recovered flow:

| form | evidence in the handler | result |
|---|---|---|
| `/give` (no args) | `if (arg3 == 0) rdx_1 = &data_141f37ee0; r8_2 = 0x32` | prints the 50-byte `§cUsage: /give [adjective] <item> [count] [metal]` message |
| `/give <item> [count]` | help entries 21; name -> id via `sub_1410b9680(*r14_1, rbx_2)`; count parse loop; clamp below | inserts `count` of the named catalog item (count defaults to 1) |
| `/give [adjective] <item> [count] [metal]` | usage string `0x141f37ee0`; adjective prefix `inverted` matched char-by-char at `0x14007b6d4` (`i n v e r t e d`, case-folded); metal table `sub_140b4d620("ironIrongoldGoldcopperCopper...", 4)` | adjective is consumed (`rbp_2 = arg3 - 1` when `arg3 >= 3`), metal adjusts the item variant |
| `/give @<material-id> [item] [count]` | help entry 22; `0x14007b6d4`: `if (r8 != 0x40)` ... else `var_110 = &rcx[1]; var_108_1 = rax_1 - 1; rax_4, rdx_6 = sub_140f9ae90(&rcx[1], rax_1 - 1, arg2)` | parses a numeric material id (offset by `0x2000`, ranges `0x1388..0x1fa3`, tables `0x1421bbef8/0x1421bbfb0/0x1421b8f48`) to an item id |
| `/give wand [...]` | `if (r15_2.d == 0x136)` arm: `sub_1403caa90(&var_130, r15_3, r12_6)`, options `magic/fire/ice`, `single/burst/rapid/explosive`, `speed1-5`, `dmg1-5`, `aoe`, `count` | builds a wand stack with option data (usage `0x141f37f28`) |
| `/give [adjective] ring` | `if (r15_2.d == 0x255)` arm: `sub_14013f2f0(&result_1, arg1, rsi_5.b, var_140_1.w, &r14_1[0x10], rbp_2 - 1, "/give [adjective] ring")` | builds a ring (usage string at `0x141f3e824`) |

Special names recognised before the catalog lookup (char-by-char, case-folded):

- `snowfall_cape` (`s n o w f a l l _ c a p e`) -> fixed stack image:
  `__builtin_memcpy(&var_1b0_1, "\x03\x00\x00\x00\x00\x00\x00\x00\x29\x01\x01\x00\x00\x00\x00\x00\x00", 0x11)`
  (contains `0x129` = 297 and count 1; exact field encoding UNKNOWN), message `§7Gave §fSnowfall Cape§7.`
- `gold_pouch` (`g o l d _ p o u c h`) -> `result = sub_140b46570(arg1 + 0x6d50)`; if `result.b == 0` it returns,
  otherwise `§7Gave §fGold Supporter Pouch§7.` (`sub_140b46570` semantics UNKNOWN - it reads the inventory).
- `inverted` (8 chars) -> consumed as an adjective flag (`rdi.b = arg3 >= 3 && is_inverted`; the next argument is
  skipped). What the flag changes is UNKNOWN.

Count handling and clamp (verbatim HLIL, the general item arm):
```
uint32_t rax_101 = zx.d(*(sub_1410ace70(var_188) + 0x2a))
uint32_t rax_102 = adc.d(rax_101, 0, rax_101.w u< 1)
if (rbx_1.w != 0)
if (rbx_1.w u< rax_102.w)
rax_102 = rbx_1
rsi = zx.q(rax_102)
var_186 = rsi.w
```
i.e. `count = min(requested, max_stack(item))`, with max stack at least 1 (`sub_1410ace70(id) + 0x2a`).

## 4. Observable effects

Insertion (verbatim HLIL; `arg1` is the client state):
```
sub_14107b930(&var_f8, arg1 + 0x6d50, &result_1)
int16_t var_e8
int16_t var_e6
if (var_e6 != 0 && var_e8 != 0)
sub_1401cd440(arg1, &var_f8, 0)
```
- `arg1+0x6d50` is the same inventory vector used by `/home`'s mirror count and by the creative-stack path.
- `sub_1401cd440` (disassembled) appends a `0x70`-byte record to the vector at `[rsi+0xc7f0]/[rsi+0xc800]` when the
  stack cannot be fully placed, writing `[rax+rcx+0x68] = 0x258` (600) and a zero byte at `+0x6c`; it computes
  float positions from `[rsi+0xe6xx]`. That is a ground-item spawn for the remainder (an overflow drop), not an
  inventory insert.
- Sound: `sub_1411c1e60(arg1 + 0x6550, "popmirror_notemirror_arrivemirror_whoosh", 3, ...)` (sound system at
  `client+0x6550`).
- Chat feedback: `sub_141e5d5e0(&result_4, &data_141f37e9d, &var_130)` followed by
  `sub_14021c670(arg1, rbx_7, var_158)` - the `§7Gave <item>.` line (variants in section 2).
- For item id `0x1f1` with an open container (`[arg1+0x7fe0] != -1`):
  `sub_140fd0ce0(&result_1, arg1 + 0x9130, arg1 + 0x7fe0, zx.d(var_186))` routes the stack to the container at
  `client+0x9130` instead of the inventory.

No network send appears anywhere in the handler HLIL (the send helper `0x1411a1a70` that the creative-stack path
uses is not called), and no `creative_stack`/`creative` string is referenced by it.

## 5. Local vs multiplayer routing

- The dispatcher is called from the main-loop command queue - `Pebble.exe (1207)` inside
  `0x141183060-0x14118814a`:
  ```
  0x141183c10  mov  rcx, r15
  0x141183c13  call  0x1400685e0
  ```
  with each 0x18-byte queue entry read as
  ```
  0x141183c1d  mov  rdx, qword ptr [rbx + 8]
  0x141183c21  mov  r8, qword ptr [rbx + 0x10]
  0x141183c25  add  rbx, 0x18
  ```
  (`[rbx+8]` = text pointer, `[rbx+0x10]` = length). Entries whose first byte is `@` are skipped
  (`0x141183c2e cmp byte ptr [rdx], 0x40; 0x141183c31 je ...`).
- The multiplayer/server command names are separate flat `&str` data: `.opencode-findings/command-inventory-1207.md:135-138`:
  > - Array A, file `0x2215ef0` / VA `0x1422182f0`:
  >   `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
  > - Array B, file `0x2216018` / VA `0x142218418`:
  >   `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`

  `give` is not among them. The UI command list builder `sub_14118cfc0` (`0x14118cfc0-0x14118d294`) pushes those
  substrings conditionally, e.g. at `0x14118d036`:
  ```
  0x14118d036  lea  rax, [rip + 0x108b3db]
  0x14118d03d  mov  qword ptr [rbx + 0xd0], rax
  0x14118d044  mov  qword ptr [rbx + 0xd8], 6
  ```
  (`0x14118d03d + 0x108b3db` = `0x142218418`, length 6 = `/visit`), with the flags `[rdi+0x3540]`,
  `[rdi+0x5848]`, `[rdi+0x584a]`, `[rdi+0x31f8]` deciding which names are offered.
- Consequence: `/give` is a purely local command in both single-player and multiplayer sessions; the server command
  set contains no `give`. The handler sends nothing. Whether a server later accepts the changed inventory through
  progress sync is **UNKNOWN** (server-side validation was not analysed).

## 6. Gates

### 6.1 `/give`: no gate of its own

- Full HLIL of `sub_14007b240` (section 3-4) contains no read of the gamemode/permission byte `0x5ec8`, the
  test/owner bytes `0x3790/0x3791/0x3793`, the mirror flag `0x3bc0` or mirror item `0x1f4`, the realm key
  `0x39d8/0x39e0`, the connection state `0x39c8`, or `0x3878`. It only reads `+0x6d50`, `+0x6c60`, `+0x6550`,
  `+0x7fe0`, `+0x9130`.
- The four main helpers show no reads of those fields in their first 250 instructions each (capstone scan for
  `0x5ec8 0x3790 0x3791 0x3bc0 0x39e0 0x3878`): `sub_14107b930` (inventory find/insert), `sub_1401cd440`
  (overflow drop), `sub_14013f2f0` (ring), `sub_1403caa90` (wand options). Partial coverage - not a proof for the
  rest of those functions, but no gate was found.

### 6.2 The two "live world" messages belong to `sub_1402f3010`, not `/give`

Xrefs this session (BN, `bn.xrefs` on the exact string VAs) - the only references in the whole image:
```
0x141f450c8 <- 0x1402f32cf  lea rdx, [rip + 0x1c51df2]
0x141f450c8 <- 0x1402f32f3  lea rdx, [rip + 0x1c51dce]
0x141f4509d <- 0x1402f330e  lea rdx, [rip + 0x1c51d88]
```
`0x14007b240` (the `/give` handler) has no reference to either string. The same three sites are recorded at
`.opencode-findings/live-creative-1207.md:38-40`:
> | `0x1402f32cf lea rdx, [rip + 0x1c51df2]` | `0x141f450c8` (Live creative inventory is unavailable right now.) |
> | `0x1402f32f3 lea rdx, [rip + 0x1c51dce]` | `0x141f450c8` (same string, second arm) |
> | `0x1402f330e lea rdx, [rip + 0x1c51d88]` | `0x141f4509d` (This item can't be created in a live world.) |

This closes the open note at `.opencode-findings/command-inventory-1207.md:247-249`:
> - `/give` in live worlds: `This item can't be created in a live world.`
>   (`0x1f42cb0`) and `Live creative inventory is unavailable right now.`
>   (`0x1f42cc8`) - the exact gate behind these messages is not established here.

The gate behind `Live creative inventory is unavailable right now.` is the 14-condition local state gate of
`sub_1402f3010` at its message block `0x1402f32a0` (`.opencode-findings/live-creative-1207.md:63-78`), led by:
> | # | check |
> |---|---|
> | 1 | `[state+0x5ec8] == 1` |
> | 2 | `[state+0xee11] != 0` |
> | 3 | `[state+0xee12] == 0` |

The gate behind `This item can't be created in a live world.` is the 206-entry item jump table `0x141f2f214`
consulted at `0x1402f312b-0x1402f3149`: only 26 ids reach the give arm, 180 ids and every id outside `1..206` print
the message (`.opencode-findings/live-creative-1207.md:104-106`):
> - **26 ids -> `0x1402f314b`** (the working arm that consumes/validates the creative-inventory entry and sends the message):
>   `[1,2,3,4,5,6,7,8,10,35,36,41,42,45,50,55,56,57,89,91,96,105,106,107,108,206]`
> - **180 ids -> `0x1402f330e`** (the message arm), i.e. every other id in `1..206`.

That whitelist is a one-site check: `.opencode-findings/creative-middle-click-server-options.md:13-16`:
> - **The live-creative item whitelist exists exactly once**: the 206-entry jump table `0x141f2f214` inside
>   `0x1402f3010` (26 item ids reach the give arm, 180 do not). The table has no reference outside that function,
>   and both client messages are referenced only there. Any route that asks for a live creative stack through
>   this code shares the same whitelist; there is no second copy to diverge.

And the gamemode byte itself is creative mode - `.opencode-findings/creative-middle-click-server-options.md:31-33`:
> - **Server-reachable switches** are the game-mode byte `0x5ec8` (must be 1 = creative), the operator flag
>   `0x5ecb` (set by the internal `PBOPER.6` marker), the realm/container state bytes, and the joined realm
>   identity. The server **cannot** change the 26-id table: no protocol field is read by the table lookup.

Summary: **`/give` does not check creative gamemode or realm kind.** The "live world" restriction belongs to the
creative inventory UI path only; `/give` can construct any catalog item, including ids the creative inventory
refuses, and it is not exempted or included by any realm-kind rule.

### 6.3 Other dispatcher gates that do not enclose `/give`

The multiplayer/operator block of `sub_1400685e0` (before the 4-letter chain at `0x14006a694`) has its own gates,
none of which is on the `/give` path:

| gate | address | instruction |
|---|---|---|
| `.creative-test:` realm bypass for operator checks | `0x140068ce8` / `0x140068d16` | `cmp qword ptr [rcx + 0x39e0], 0xf` ... `je 0x14006934a` |
| `/day`, `/night` need creative | `0x140068e7f` | `cmp byte ptr [rax + 0x5ec8], 1` |
| `/time`, `/weather` need mode byte non-zero | `0x140068eb2` | `cmp byte ptr [rax + 0x5ec8], 0` |
| extra permission byte | `0x140068ec0` | `cmp byte ptr [rax + 0x3878], 1` |
| connection state | `0x140068f34` | `cmp byte ptr [rax + 0xee10], 0` |

`/give` is dispatched later, in the flat compare chain, so these bytes are not consulted for it.

## 7. Unknowns

| Claim | Status | What would resolve it |
|---|---|---|
| `/give` is usable in a multiplayer session and its inventory change is accepted by the official server | UNKNOWN | live-session test with a disposable profile, or server-side progress validation analysis |
| Item id -> item name mapping for the catalog | UNKNOWN | decompile the name table / `sub_1410b9680` consumers (docs/ITEMS.md) |
| `@<material-id>` table semantics (`0x1388/0x1964/0x9c4` ranges) | partial | decompile `sub_140f9ae90` and the tables at `0x1421bbef8/0x1421bbfb0/0x1421b8f48` |
| Exact stack layout for the special items (`snowfall_cape`, `gold_pouch`) | UNKNOWN | decompile the stack constructors around `0x14007bace` |
| What `inverted` changes | UNKNOWN | trace `var_1b0.d` / `rdi_6` uses |
| `sub_140b46570` (gold pouch condition) | UNKNOWN | decompile it |
| Full semantics of `sub_14013f2f0` (ring) and `sub_1403caa90` (wand options) | partial | full decompiles |
| Whether `sub_14107b930` or `sub_1401cd440` notify the server | UNKNOWN | full decompiles; no send call seen in the `/give` HLIL |
| Meaning of each creative-gate field (`0x5ec8`, `0x5ecb`, `0xee11`, `0xee12`, `0x3cc0`, `0x3c80`, `0x3ca0`, `0x3791`, `0x3793`, `0x3bc8`, `0x3c7c`, `0x275b`) | UNKNOWN (only `0x5ec8 == 1` = creative is high confidence) | runtime tracing or decompiling the producers of each field |
| Whether the creative whitelist changed between builds | UNKNOWN | compare with the 2026121206 repo-root binary |

No credentials, player data or private captures were read or reproduced for this report.

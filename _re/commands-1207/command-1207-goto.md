# `/goto` in the 2026121207 build

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
size 40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(recomputed and matching the task). The repo-root `Pebble.exe` is the older 2026121206
build - every address below is from the 1207 image (image base `0x140000000`,
`.text` VA `0x140001000` / file `0x400`, `.rdata` VA `0x141f19000` / file `0x1f16c00`).
Read-only static analysis: no BN session existed (`tools.bn.status` -> `{"session":null,...}`),
so this used pefile + capstone 5.0.7 on the file, the existing findings, and no process access.

## Executive summary

`/goto <x> <y> <z>` exists in the 1207 build as help entry 32
(`send the nearest pig or skeleton walking there (it finds its own way)`). It is matched
by the local slash-command dispatcher at `0x14006a747` (`cmp dword ptr [r14], 0x6f746f67`)
and unconditionally jumps to `0x14006c157`, which calls the handler at `0x14007d500`.
The handler parses three coordinates with the shared coordinate parser `0x140077a40`
(absolute numbers, `~` relative-to-player, or `^ ^ ^` local/facing coordinates), adds 0.5
to each axis, then picks the nearest entity of kind 3 (`pig`) or 4 (`skeleton`) within
48 blocks of the player, skipping entities whose `+0x210` flag is non-zero. If one is found
it (for a pig) first runs the same `apply_one` helper `/pig` uses with action id 0
("wanders off"), then writes `+0x28 = 1`, destination x/y/z at `+0x2c/+0x30/+0x34`, and
`+0x220 = 30.0f` into the entity, and prints a `§7The <kind> sets off for ...` chat line.
No privilege, gamemode, realm, mirror or owner gate exists on the path; the only
user-visible failures are a coordinate parse error (`§cUsage: /goto <x> <y> <z>`) and
`§cNo pig or skeleton nearby.`. `/goto` is not in either multiplayer command-name array,
so it never reaches the server chat path.

## 1. Existence and help entry

The authoritative help table is the descriptor array at VA `0x141f394b0`
(file `0x1f370b0`), 156 `(ptr,len)` rows = 78 entries, entry index == row pair index:

> `.opencode-findings/command-inventory-1207.md:42-43`
> Descriptor table file `0x1f370b0` / VA `0x141f394b0`, 156 rows of `(ptr,len)` =
> 78 entries. Rows alternate syntax, description. Entry index == row pair index.

Entry 32 is rows 64 (syntax) and 65 (description), read directly from the table:

- row 64: ptr `0x141f38819` (file `0x1f36419`), len 17 -> `/goto <x> <y> <z>`
- row 65: ptr `0x141f3882a` (file `0x1f3642a`), len 69 ->
  `send the nearest pig or skeleton walking there (it finds its own way)`

Recorded in the inventory:

> `.opencode-findings/command-inventory-1207.md:78`
> 32 /goto <x> <y> <z>                                    - send the nearest pig or skeleton walking there (it finds its own way)

The command also has a dedicated usage string, `§cUsage: /goto <x> <y> <z>` (27 bytes =
2-byte `§` + `c` + 24 text), at VA `0x141f38036` (file `0x1f35c36`):

> Pebble.exe(1207) file 0x1f35c36: `c2 a7 63 55 73 61 67 65 3a 20 2f 67 6f 74 6f 20 3c 78 3e 20 3c 79 3e 20 3c 7a 3e 00`

The dispatcher literal is confirmed in the main chain:

> `.opencode-findings/command-inventory-1207.md:180`
> `help, ctab, time, give, loot, mats, wear, boat, trim, back, kill, echo, goto, hurt,`

## 2. Syntax and coordinate parsing

Syntax: `/goto <x> <y> <z>` - exactly three coordinate arguments.

Dispatcher -> handler:

> Pebble.exe(1207) VA 0x14006a747 (file 0x69b47): `41813e676f746f  cmp dword ptr [r14], 0x6f746f67`
> Pebble.exe(1207) VA 0x14006a75b: `0f84f6190000  je 0x14006c157`
> Pebble.exe(1207) VA 0x14006c15f: `e89c130100  call 0x14007d500`

`0x14007d500` is the complete handler (`0x14007d500..0x14007d9be` per `.pdata`).
It calls the shared 3-coordinate parser `0x140077a40` (`0x140077a40..0x140077e11`):

> Pebble.exe(1207) VA 0x14007d546: `e8f5a4ffff  call 0x140077a40`
> Pebble.exe(1207) VA 0x14007d54b: `837c246001  cmp dword ptr [rsp + 0x60], 1`
> Pebble.exe(1207) VA 0x14007d550: `0f85f4010000  jne 0x14007d74a`

Parser behaviour (`0x140077a40`, out = `{u32 ok; f32 x; f32 y; f32 z}`, args = slice of `&str`,
count in `r9`):

- Requires at least 3 arguments; extras are ignored:
  `0x140077a77: 4983f903  cmp r9, 3` / `0x140077a7b: 0f82fe020000  jb 0x140077d7f` (ok = 0).
- Numbers are parsed as f32 by `0x141e73530` (a `str::parse::<f32>` style routine that handles
  sign characters).
- Absolute form: `12.5` is used as-is.
- `~` form: the base is `floorf(player coordinate)` and an optional offset is added, e.g.
  `~5` = floor(player)+5, bare `~` = floor(player). Per-axis player sources are
  `client+0xe628` (x), `client+0xe62c` (y), `client+0xe630` (z); floorf is the IAT thunk
  `0x141e7ee30` -> `api-ms-win-crt-math-l1-1-0.dll!floorf`:
  `0x140077c49: 4180fe7e  cmp r14b, 0x7e` / `0x140077c8d: f30f58f0  addss xmm6, xmm0`.
- `^ ^ ^` form: taken only when all three arguments start with `^`
  (`0x140077a9b: 4180fe5e  cmp r14b, 0x5e`, plus the same check on args 2 and 3 at
  `0x140077ab6`/`0x140077ad2`; if any does not, the normal path is used). The three numbers
  after `^` are rotated by the angle at `client+0xe64c` (sincos helper `0x141e7eb80`,
  which writes sin and cos); `^y` is added to the player's y, while `^x`/`^z` rotate in the
  horizontal plane: x = px - ^x*cos - ^z*sin, z = pz + ^x*sin - ^z*cos (derived from
  `0x140077b80-0x140077c07`; which sign is "forward" depends on the engine's yaw convention,
  UNKNOWN).
- Results are stored at out+4/+8/+0xc and ok=1:
  `0x140077d6b: f30f117604  movss dword ptr [rsi + 4], xmm6`.
- On any parse failure ok=0 and the handler prints the usage string:
  `0x14007d74a: 488d15e5a8eb01  lea rdx, [rip + 0x1eba8e5]` -> `0x141f38036`,
  `0x14007d751: 41b81b000000  mov r8d, 0x1b`, tail `0x14007d78f: e9dcee1900  jmp 0x14021c670`.

After a successful parse the handler adds 0.5 to all three axes (block centre), using the
same 0.5f constant at `0x141f1bdb4`:

> Pebble.exe(1207) VA 0x14007d588: `f30f100524e8e901  movss xmm0, dword ptr [rip + 0x1e9e824]` (0.5f)
> Pebble.exe(1207) VA 0x14007d590: `0f58f8  addps xmm7, xmm0`
> Pebble.exe(1207) VA 0x14007d593: `f30f583519e8e901  addss xmm6, dword ptr [rip + 0x1e9e819]` (0.5f)

Displayed coordinates are floored (`floorf`, IAT thunk `0x141e7ee30`) after the +0.5, i.e.
they show the nearest integer block coordinate: `0x14007d882`, `0x14007d891`, `0x14007d89f`.

## 3. Local vs multiplayer routing

`/goto` is local-only.

- Chat text beginning with `/` (`0x14003b79a: cmp byte ptr [rbx], 0x2f`) is passed to the
  local dispatcher `0x1400685e0` at `0x14003b7ae`.
- The two static multiplayer command-name arrays do not contain `goto`:

> `.opencode-findings/command-inventory-1207.md:135-138`
> - Array A, file `0x2215ef0` / VA `0x1422182f0`:
>   `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
> - Array B, file `0x2216018` / VA `0x142218418`:
>   `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`

- Unmatched slash commands are not forwarded either; the fallback prints
  `§cUnknown command: /{}` + `. Try /help.` (`0x14006b039`, string target `0x141f3753d`).
- The handler performs no network send: its calls are the coordinate parser, `floorf`,
  the nearest-entity comparator, the pig `apply_one` helper, the local format helper
  `0x141e5d5e0`, the local chat print `0x14021c670`, and the allocator free `0x1413541b0`.
  Same local-helper pattern documented for `/pig`:

> `.opencode-findings/command-1207-pig.md:157`
> - All calls in the handler are local helpers: `0x141e59b20` (lowercase), `0x14126b2f0` (action parse),

- UNKNOWN: whether the resulting entity state is later replicated to other players by an
  entity-sync system (nothing in this path sends it).

## 4. Gates (privilege / gamemode / realm / mirror / owner)

NONE FOUND. The dispatcher branch to the handler is unconditional (`je 0x14006c157` right
after the name compare), and the handler `0x14007d500` reads no operator/owner/realm/mirror/
gamemode byte. Its only decision points are:

| gate | branch | result |
|---|---|---|
| coordinate parse failed | `0x14007d54b cmp dword ptr [rsp+0x60],1` / `0x14007d550 jne 0x14007d74a` | `§cUsage: /goto <x> <y> <z>` |
| zero entities in the vector | `0x14007d578 mov rdi,[rsi+0xd8c8]` / `0x14007d57f test rdi,rdi` / `0x14007d582 je 0x14007d794` | `§cNo pig or skeleton nearby.` |
| none of kind 3/4 within 48 blocks | `0x14007d5ed je 0x14007d794` (loop exhausted) | same message |
| internal bounds checks | `0x14007d94c`, `0x14007d960`, `0x14007d971`, `0x14007d985` | panic (`ud2`), not user gates |

Caveat (same as documented for `/pig`): a chat-level restriction applied before command
parsing - e.g. the spectator notice `You are spectating, unseen: /gamemode 0 to chat.` -
could block command input generally; that was not established here. UNKNOWN.

## 5. Observable effects

### 5.1 Nearest-target selection (`0x14007d5f3`-`0x14007d745`)

The entity vector is the client's local collection: header `client+0xd8a0`, data pointer
`client+0xd8c0`, count `client+0xd8c8`, stride `0x2b0` (same collection documented for `/pig`):

> `.opencode-findings/command-1207-pig.md:149-151`
> - The handler reads the local pig collection from the client object: `0x1400795f6: mov rax, qword ptr [rsi + 0xd8c8]`
>   (count) and `0x140079606: mov r10, qword ptr [rsi + 0xd8c0]` (data), and the player position from

Acceptance conditions per entity:
- kind byte `+0x2a9` must be 3 (pig) or 4 (skeleton):
  `0x14007d5fc: 430fb6943025feffff  movzx edx, byte ptr [r8 + r14 - 0x1db]` (= `+0x2a9`),
  then `add dl, 0xfd` / `cmp dl, 2` / `jae skip`.
- `+0x210` must be exactly 0.0f: `0x14007d60d: f3430f109c308cfdffff  movss xmm3, dword ptr [r8 + r14 - 0x274]`
  (= `+0x210`), `ucomiss xmm3, xmm2` (0), `jne`/`jp` skip. Same rule as `/pig`:

> `.opencode-findings/command-1207-pig.md:283-284`
> - Nearest-pig selection requires `[pig+0x2a9] == 3` and `[pig+0x210] == 0.0`; `[pig+0x1d4..0x1dc]` is the pig
>   position used for distance.

- 3-D distance from the player (position `+0x1d4` x/y via `movsd`, `+0x1dc` z) must be
  strictly less than 48.0f: constant at `0x141f1bdb8` (`00 00 40 42`), loaded at
  `0x14007d5c7`, compared at `0x14007d650: 440f2ec3  ucomiss xmm8, xmm3` /
  `0x14007d654: 768a  jbe 0x14007d5e0`.
- The first phase stops at the first accepted entity; the second phase scans the remaining
  indices and keeps the closest to the player via comparator `0x1411fb630`
  (`0x14007d73a: e8f1de1701  call 0x1411fb630` / `0x14007d741: 490f4fdf  cmovg rbx, r15`).
  Equal distances keep the earlier index.

### 5.2 State writes

If the chosen entity is a pig (kind 3), the handler calls `0x140f7c400` - the same
`apply_one` helper used by `/pig`, here with action id 0 ("wanders off"):

> Pebble.exe(1207) VA 0x14007d804: `4280bc30a902000003  cmp byte ptr [rax + r14 + 0x2a9], 3`
> Pebble.exe(1207) VA 0x14007d80d: `7512  jne 0x14007d821`
> Pebble.exe(1207) VA 0x14007d815: `e8e6ebef00  call 0x140f7c400`

Cross-reference from the `/pig` report:

> `.opencode-findings/command-1207-pig.md:298`
> - Why ids 0 ("wanders off") and 7 ("gives a ride") have messages but are unreachable from `/pig`; maybe used by
>   another caller of `apply_one` (`VA 0x140f7c400` also called from `VA 0x14007d815` and `VA 0x1408c05de`).

Action id 0 in `apply_one` is the helper at `0x140f7ca50` (jump-table entry 0;
`command-1207-pig.md:226` `| 0 | 0x140f7ca50 |`). It clears the pig's action state on the
copy that is written back:

> Pebble.exe(1207) VA 0x140f7ca50: `408876ef  mov byte ptr [rsi + 0xef], r8b`
> Pebble.exe(1207) VA 0x140f7ca57: `c746ac00000000  mov dword ptr [rsi + 0xac], 0`
> Pebble.exe(1207) VA 0x140f7ca68: `c7462800000000  mov dword ptr [rsi + 0x28], 0`

Then the handler writes the walking directive into the entity slot:

> Pebble.exe(1207) VA 0x14007d831: `42c744302801000000  mov dword ptr [rax + r14 + 0x28], 1`
> Pebble.exe(1207) VA 0x14007d83a: `420f137c302c  movlps qword ptr [rax + r14 + 0x2c], xmm7` (x,y)
> Pebble.exe(1207) VA 0x14007d840: `f3420f11743034  movss dword ptr [rax + r14 + 0x34], xmm6` (z)
> Pebble.exe(1207) VA 0x14007d847: `42c78430200200000000f041  mov dword ptr [rax + r14 + 0x220], 0x41f00000` (= 30.0f)

Interpretation: `+0x28 = 1` is a movement/AI state, `+0x2c/+0x30/+0x34` the destination and
`+0x220` a speed/range constant. Which system consumes these fields (pathfinding) was not
traced - UNKNOWN; the help text "it finds its own way" supports a walk-to directive.

### 5.3 Chat feedback

Kind names come from the same type table used by `/pig` (`0x141f49960` offsets,
`0x141f49980` lengths): index 3 = `pig`, index 4 = `skeleton`.

- Success: template `0x141f38088` (file `0x1f35c88`):
  `07 c2 a7 37 54 68 65 20 c0 0e 20 73 65 74 73 20 6f 66 66 20 66 6f 72 20 c1 ... c1 ... c1 ... 2e 00`
  - literal fragments `§7The `, ` sets off for ` and a trailing `.`, with placeholders for
    the kind name and the three floored coordinates; formatted at
    `0x14007d911: e8cafcdd01  call 0x141e5d5e0`, printed at
    `0x14007d926: e845ed1900  call 0x14021c670`.
    The exact separator encoding between the three numbers is not fully decoded, so the
    precise rendered spacing is UNKNOWN; the `/pig` report shows the same helper renders
    its template as prose ("The pig sits down.").
- No target: `§cNo pig or skeleton nearby.` (29 bytes) at `0x141f380b6` (file `0x1f35cb6`):
  `0x14007d794: 488d151ba9eb01  lea rdx, [rip + 0x1eba91b]` / `0x14007d79b: 41b81d000000  mov r8d, 0x1d` /
  `0x14007d7a4: e8c7ee1900  call 0x14021c670`.
- Bad coordinates: `§cUsage: /goto <x> <y> <z>` as in section 2.

## 6. Unknowns

- Meaning of entity fields `+0x28`, `+0x2c..0x34`, `+0x220`, `+0x210`, `+0x2a9` beyond the
  proven writes/reads. No struct layout or source exists in the repo; a BN type-recovery
  pass on the 1207 image (or the matching `src/pigs.rs`) would resolve them.
- Which AI/pathfinding code consumes the destination fields and how the 30.0f constant is
  used - would need xrefs to `+0x2c`/`+0x220` in the entity update code.
- Whether the entity state is replicated to other players - would need a network trace.
- Exact rendered spacing of the success message (template encoding not fully decoded).
- The `^` rotation sign convention (which direction is forward depends on the yaw field
  `client+0xe64c`; field name not recovered).
- Whether `/goto` can find entities in a multiplayer realm: the handler is local and reads
  the local entity vector, so it depends on how remote entities populate that vector - not
  traced.

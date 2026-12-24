# `/newdungeon` - Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe` (40,893,440 bytes,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`). Repo cwd:
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`. Method: read-only static analysis - small targeted
`objdump -d`/`-s` windows over the installed image plus existing findings/docs. No client attached or
restarted; no binary, save or tracked file modified. Addresses are VAs in the 1207 image.

## Executive summary

`/newdungeon` exists as a real top-level command (help entry 45) with its own exact-match arm in the
local dispatcher at `0x14006a32b`; on match it jumps to `0x14006c08a`, which sets `r9d = 5` (dungeon
type) and calls the same test-scenario handler `0x140076700` used by `/new dungeon`. It is a purely
local command: the name is absent from the two multiplayer command-name arrays, and the arm performs
no network send. The argument slice/count (`rdx`/`r8`) are still live at the arm and are forwarded, so
`/newdungeon [seed]` (and, inside the connected `.creative-test:` realm, `/newdungeon <type> [seed]`)
behaves like `/new dungeon ...` even though the help only documents the bare form. No privilege
(`0x3790`), mirror (`0x3bc0`) or gamemode gate exists in the handler or the generation entry
`0x1402084b0`; the gates are the connected-test-realm predicate `0x1411b0390` (realm name
`.creative-test:`) plus four client state fields, and, on the non-test-realm path, a simple numeric
seed parse. The generation itself replaces the currently loaded world record at `client+0x88f0`
(0xc98-byte copy) with a freshly generated one from `(seed, terrain, type=5)` after leaving the
current realm, and resets the player position/seed fields.

## 1. Existence and exact syntax

- Help entry 45:

  > `.opencode-findings/command-inventory-1207.md:91` - `45 /newdungeon                                          - replace Home with a fresh dungeon test world`

- The inventory groups it with the `/new` family but counts it separately:

  > `.opencode-findings/command-inventory-1207.md:279` - `1. `/new` family (world, dimension, dimension pack, dungeon, village, boss, loot) + `/newworld`, `/regen`, `/newdungeon`.`

- Exact command word: 10 bytes `newdungeon` after the slash. The dispatcher arm compares exactly
  10 bytes against the already-lowercased token (`r14`):

  > `Pebble.exe (1207) VA 0x14006a32b` - `movabs $0x65676e756477656e,%rax` (`"newdunge"`)
  > `Pebble.exe (1207) VA 0x14006a335` - `xor (%r14),%rax`
  > `Pebble.exe (1207) VA 0x14006a338` - `movzwl 0x8(%r14),%ecx` / `0x14006a33d xor $0x6e6f,%rcx` (`"on"`)
  > `Pebble.exe (1207) VA 0x14006a347` - `je 0x14006c08a`

  The token is lowercased before the compare (lowercase copy loop in the dispatcher prologue,
  `0x140068a06`-`0x140068a2e` region), so the spelling is case-insensitive. The length is fixed by
  the dispatcher's length jump table (only the 10-character block is entered), so the match is exact.
- Documented arguments: none - the help syntax is just `/newdungeon`. The handler nevertheless
  receives and forwards any argument slice (see section 2.2), so `/newdungeon <arg>` is accepted by
  the parser even though undocumented.
- No alias and no usage string of its own exists: the only `/newdungeon` literal is the help entry;
  the handler reuses the `/new dungeon`/`/new village` messages.

## 2. Dispatch and routing

### 2.1 Dispatcher arm

The arm sits in the 10-character compare block (worldrules -> newdungeon -> keepbricks ->
spawnpoint), next to `/worldrules`:

> `Pebble.exe (1207) VA 0x14006a309` - `movabs $0x6c7572646c726f77,%rax` (`"worldrul"`) ... `0x14006a325 je 0x14006b7b1`
> `Pebble.exe (1207) VA 0x14006a32b` - `movabs $0x65676e756477656e,%rax` (`"newdunge"`) ... `0x14006a347 je 0x14006c08a`

The existing worldrules report records the same neighbourhood:

> `.opencode-findings/command-1207-worldrules.md:78` - `file 0x6abb1 / VA 0x14006b7b1 (neighbouring arms are `/regen` just before and`
> `.opencode-findings/command-1207-worldrules.md:79` - `/newdungeon`, `/keepbricks`, `/spawnpoint` just after).`

Handler entry:

> `Pebble.exe (1207) VA 0x14006c08a` - `mov %rsi,%rcx`
> `Pebble.exe (1207) VA 0x14006c08d` - `mov $0x5,%r9d`
> `Pebble.exe (1207) VA 0x14006c093` - `call 0x140076700`
> `Pebble.exe (1207) VA 0x14006c098` - `jmp 0x14006c761` (common epilogue)

So `/newdungeon` is literally "call the test-scenario handler with dungeon type code 5" - the same
function `/new dungeon` reaches through `0x140078e98`.

### 2.2 Arguments are forwarded

At the dispatcher match point `rdx = &args[0]` and `r8 = argument count`, set just before the
length jump table:

> `Pebble.exe (1207) VA 0x140069ff8` - `lea -0x1(%rbp),%r8`
> `Pebble.exe (1207) VA 0x140069ffc` - `lea 0x10(%rdi),%rdx`

No instruction between `0x14006a309` and the arm writes `rdx` or `r8`, and the arm itself sets only
`rcx` and `r9d` before the call. Therefore the handler receives the same argument slice/count as
`/new dungeon` does. (The dispatcher also saves `r8` at `[rsp+0x40]` for arms that clobber it -
`0x14006a025 mov %r8,0x40(%rsp)` - but the `/newdungeon` arm does not reload it, because nothing
clobbers it on this path.)

### 2.3 Local, not multiplayer

The two static multiplayer/chat command-name arrays contain only:

> `Pebble.exe (1207) VA 0x1422182f0` - `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
> `Pebble.exe (1207) VA 0x142218418` - `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`

`newdungeon` is not in either array, matching the inventory:

> `.opencode-findings/command-inventory-1207.md:136` - `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`

Unlike `/new`, this arm does not call the test-realm routing predicate `0x1411e3780` (which is only
on the `/new` path at `0x1400693e6`); the realm check happens inside the handler instead.

## 3. Handler `0x140076700` and its gates

Prologue: `rdi = r9d` (type code), `r15 = r8` (arg count), `r14 = rdx` (args), `rsi = rcx` (client),
`rbx = client+0x680` (`0x140076725`-`0x140076738`).

| gate | branch address | test | consequence |
|---|---|---|---|
| connected test realm | `0x14007673b call 0x1411b0390` / `0x140076742 je 0x1400767b0` | `al==0` -> normal path | if true, enter the restricted test-realm path |
| state byte | `0x140076744 cmpb $0x1,0xee10(%rsi)` / `0x14007674b jne 0x140076859` | `client+0xee10 == 1` | silent return |
| test realm idle (again) | `0x140076751 call 0x1411b0390` / `0x14007675b je 0x140076859` | `al!=0` | silent return |
| dead flag | `0x140076761 cmpb $0x0,0xe6e2(%rsi)` / `0x140076768 jne 0x140076859` | not dead | silent return |
| scenario busy | `0x14007676e cmpl $0xffffffff,0x3768(%rsi)` / `0x140076775 jne 0x14007687d` | `client+0x3768 == -1` | prints `A test scenario is already generating.` |
| context | `0x14007677b mov 0x2780(%rsi),%rax` / `0x140076782 cmp $0x2,%eax` / `0x140076785 jne 0x14007687d` | `client+0x2780 == 2` | same message |
| arg count (test path) | `0x14007678b test %r15,%r15` / `0x14007678e je 0x140076d1e` | `r15 >= 1` | type-usage message |
| arg count (normal path) | `0x1400767b0 test %r15,%r15` / `0x1400767b3 je 0x14007681b`; `0x1400767b5 cmp $0x1,%r15` / `0x1400767b9 jne 0x1400767e3` | 0 or 1 arg | 0 -> random seed; 1 -> parse seed; else usage |
| seed validity | `0x1400767c4`-`0x1400767dd`, parse at `0x1400768b6`+ | optional `+`/`-` + digits | invalid -> `0x1400767e3` usage |
| world exists | `0x1402084d5 cmpq $0xffffffffffffffff,0x7fe0(%rcx)` / `0x1402084dd je 0x1402084f7` | current world present | if present, leaves the current realm first |

Gate semantics:

- `0x1411b0390` is the connected-test-realm predicate. It checks `0x3110==1`, `0x55d0==0`,
  `0x3640/0x3600/0x3620==-1`, `0x3111==0`, `0x3113==0` and finally the realm name against
  `.creative-test:`:

  > `Pebble.exe (1207) VA 0x1411b0399` - `cmpb $0x1,0x3110(%rcx)` ... `0x1411b03a0 jne 0x1411b04e7`
  > `Pebble.exe (1207) VA 0x1411b049d` - `movabs $0x766974616572632e,%rax` (`".creativ"`) / `xor (%rdi),%rax`
  > `Pebble.exe (1207) VA 0x1411b04aa` - `movabs $0x3a747365742d6576,%rcx` (`"e-test:"`) / `xor 0x7(%rdi),%rcx`

  Same predicate already documented for `/new dungeon`:

  > `.opencode-findings/command-1207-new.md:301` - `| test realm idle | `/new dungeon`, `/new village` | `0x14007673b` and `0x140076751` `call 0x1411b0390` (checks `0x3110==1`, `0x55d0==0`, `0x3640/0x3600/0x3620==-1`, `0x3111==0`, `0x3113==0`, realm string `.creative-test:` at `0x1411b049d`) | verified predicate, semantics inferred |`

- Privilege (`client+0x3790`), mirror (`client+0x3bc0`) and gamemode: **no check found** in
  `0x140076700` or in the whole `0x1402084b0`-`0x14020ec20` range (targeted grep of the disassembly
  for `0x3790(`, `0x3bc0(`, `0x3788`, `0x3768` returned only the `0x140273130` call).
- `client+0xe6e2` is the death flag (per `.opencode-findings/pvp-protocol-1207.md:118`, quoted in
  `command-1207-new.md:303`). The meanings of `0xee10`, `0x3768`, `0x2780` remain UNKNOWN.

### 3.1 Two behavioural branches

- **Not in the connected `.creative-test:` realm** (`0x1400767b0`): only a numeric seed is accepted.
  No argument -> a random seed derived from `client+0xea20` (`0x14007681b`-`0x140076843`, the
  `0x2d358dccaa6c78a5`/`0x8bb84b93962eacc9` multiply hash, stored back to `0xea20`). One numeric
  argument -> that seed. Then:

  > `Pebble.exe (1207) VA 0x140076846` - `movl $0x9,0x20(%rsp)`
  > `Pebble.exe (1207) VA 0x14007684e` - `mov %rsi,%rcx`
  > `Pebble.exe (1207) VA 0x140076851` - `mov %edi,%r8d`
  > `Pebble.exe (1207) VA 0x140076854` - `call 0x1402084b0`

- **In the connected `.creative-test:` realm**: a type token is parsed (`<type>` lowercased and
  compared at `0x140076b29`-`0x140076b35` via `0x1412720b0`), an optional second argument is the
  seed (`0x140076cf5`), a scenario record is built (`0x140140a97bc0` at `0x140076c55`) and installed
  at `client+0x3768/0x3770` (`0x140076cd5`/`0x140076cdc`), then `Generating a local test scenario…`
  is printed (`0x140076ce3`). An invalid/missing type prints the type usage message (`0x140076d1e`).

## 4. What it regenerates and where

`0x1402084b0` (called with seed, type 5, and 5th stack argument 9) operates on the client's currently
loaded world:

- `0x1402084d5`-`0x1402084f2`: if a world exists (`client+0x7fe0 != -1`), calls
  `0x140273130(client, 1, 0, 0)` - leaves/releases the current realm/world (semantics inferred).
- `0x14020850a`: `call 0x14020ec20(client, 1, 0)` - resets world state (inferred).
- `0x1402085e6`: `call 0x141288d40(&stack, seed, type, r9d)` - builds the new generator/world data
  from seed, terrain parameters copied from `client+0x7628`, and the dungeon type.
- `0x140208601`: `mov %rdi,0xe948(%rsi)` - stores the seed.
- `0x140208608`: `mov %r14d,0xead4(%rsi)` - stores 9 (the same 5th argument).
- `0x14020862f`: `call 0x141e7ed60` copies 0xc98 bytes into `client+0x88f0` - the new world record.
- `0x14020863c`/`0x14020864a`: resets player position fields `0xeadc`/`0xeae4`.

So the current world (Home, per the help text) is replaced in place, client-side, by a dungeon test
world generated from the given/random seed. Nothing is written to the server by this path; no save or
realm-key write was found in the range. The help text is the authoritative statement of location:

> `.opencode-findings/command-inventory-1207.md:91` - `45 /newdungeon                                          - replace Home with a fresh dungeon test world`

and for the sibling form:

> `.opencode-findings/command-1207-new.md:316` - `| `/new dungeon [seed]` | starts a dungeon test scenario at Home through `0x1402084b0` (type code 5) |`

## 5. Feedback messages

| text | VA (1207) | emitted at |
|---|---|---|
| `§cUse /new dungeon [numeric seed] or /new village [numeric seed].` | `0x141f37999` (len 0x42) | `0x1400767e3` (normal path, bad seed) |
| `A test scenario is already generating.` | `0x141f3f6b1` (len 0x26) | `0x14007687d` (test path, busy) |
| `Generating a local test scenario…` | `0x141f3f667` (len 0x23) | `0x140076ce3` (test path, success) |
| `\xc0\x17 <type> [seed]. Types: \xc0\x01.` + `keep\|tower\|hill\|cave\|small\|catacombs` or `plain\|frog\|snow\|ruin` | `0x141f3f68a`, `0x141f39f17`, `0x141f39f72` | `0x140076d1e` (test path, bad/missing type) |

The first two lines are verbatim from the bytes; the usage string is the one already recorded in
`command-1207-new.md:88`:

> `.opencode-findings/command-1207-new.md:88` - `| `§cUse /new dungeon [numeric seed] or /new village [numeric seed].` | `0x1f35599` | `0x141f37999` | `0x1400767e3` (len `0x42`) |`

The type-usage template was read directly: `0x141f3f68a` = `c0 17 20 3c 74 79 70 65 3e 20 5b 73 65 65 64
5d 2e 20 54 79 70 65 73 3a 20 c0 01 2e` (`" <type> [seed]. Types: "` between two colour markers), with
the label `dungeon` (`0x141f33f6c`) or `village` (`0x141f33dba`) and the matching type list.

Normal-path success is silent: after `call 0x1402084b0` the handler falls straight into the epilogue
at `0x140076859` (no chat message).

## 6. Difference from `/new dungeon`

- `/new dungeon` is parsed inside the `/new` handler `0x140078a80` (token matched in the main
  dispatcher at `0x14006a58e`), routed through the test-realm predicate `0x1411e3780` at
  `0x1400693e6`, and reaches `0x140076700` with `r9d = 5` at `0x140078e98`.
- `/newdungeon` is its own exact 10-character dispatcher arm (`0x14006a32b` -> `0x14006c08a`) that
  calls `0x140076700` directly with `r9d = 5`; it never goes through `0x140078a80` or `0x1411e3780`.
- Functionally they share the same handler and the same forwarded arguments, so the observable
  difference is only the routing predicate: `/new dungeon` is rejected with
  `§cThat command is unavailable in the connected test realm. /test returns you to your previous
  realm.` when the predicate classifies it false, while `/newdungeon` has no such predicate call.

## 7. UNKNOWNs

| claim | status | what would resolve it |
|---|---|---|
| Meaning of `client+0xee10`, `+0x3768`, `+0x2780` | UNKNOWN | decompile their writers or watch at runtime |
| Whether the regenerated world is temporary (restorable with `/test`) or persisted | UNKNOWN (help and `/test` findings imply a local test scenario; no save/swap call found in `0x1402084b0`) | runtime test: `/newdungeon` then `/test` |
| Semantics of type code 5 and the 5th argument 9 inside `0x141288d40` | UNKNOWN | decompile `0x141288d40` |
| What `0x140273130` does exactly (leave realm vs something else) | inferred "leave current world" | decompile `0x140273130` |
| Whether `/newdungeon` accepts a type in the connected test realm exactly like `/new dungeon` | verified by code path, not executed | runtime check in a `.creative-test:` realm |
| Whether any deeper callee performs a network send | UNKNOWN | audit `0x141288d40` and `0x140273130` |

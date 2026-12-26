# `/kill` in Pebble 2026121207 (help entry 26)

Target (read only): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`.
The task pins the image to SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`; the
inventory records the same value: `.opencode-findings/command-inventory-1207.md:4`
> `(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,`
> `hash re-checked in this session). The `Pebble.exe` in the repo root is the older`

Method: read-only static analysis only - help-descriptor table reads, raw string/byte inspection,
`llvm-objdump -d` windows over specific VA ranges, and the existing decompiled dump
`_re/decompiled/sub_1401fe480__1402007ca.c`. No Binary Ninja analysis was started, no client was attached
or restarted, nothing was written except this report. Addresses are given as `file offset / VA` for the
1207 image (`VA = file + 0x140000C00` in `.text`, `VA = file + 0x140002400` in `.rdata`).

## Executive summary

`/kill` exists as help entry 26 with the syntax `/kill` and the description "start over at your spawn"
(descriptor pair at file `0x1F373F0`: `0x141F386C1`/5 -> `"/kill"`, `0x141F386C6`/`0x18` -> `"start over at your spawn"`).
It is dispatched by the local command dispatcher (`0x14006A72D: cmpl $0x6c6c696b,(%r14); je 0x14006EAEB`) and is
**not** one of the multiplayer/chat command names. The handler `0x14006EAEB` has exactly one gate - a
"already dead" check on `client+0xE6E2` - then clears the 0.5 s hurt cooldown `client+0xE684`, saves/clears/restores
`client+0xEE11`, and calls the local damage/death function `sub_1401FE480` with **amount 1000**, cause byte
**0x29**, and the 9-byte source string `"fall_hurt"`. The one optional argument is special-cased: `/kill lurker`
(arg length 6, literal `lurker`) takes the branch at `0x14007074E`, which passes cause byte **0x19** instead of
`0x29`. The damage call runs the normal death path: it zeroes health, sets `client+0xE6E2 = 1` (dead), grants the
`first_death` achievement, builds the death-screen data, and records the death position + world key at
`client+0xE388..+0xE3A0`. `/back` reads that same `client+0xE398` record: if it is the `-2` sentinel it prints
"You haven't died yet."; if the recorded world differs from the current realm key it prints "You died in another
world: go back there first, then /back."; otherwise it teleports the player to the recorded death position.
So `/kill` is a real death, and `/back` can return to where `/kill` was used (same world only).
The actual respawn-at-spawn teleport was **not** traced: the help text is the only direct evidence for "at your
spawn"; that part is marked UNKNOWN below with what would resolve it.

## 1. Existence and help entry

The help UI is a static table of 78 `(syntax, description)` pairs at file `0x1F370B0` / VA `0x141F394B0`
(entry stride 32 bytes: syntax `(ptr,len)`, description `(ptr,len)`). Entry 26 was read directly:

- rows at file `0x1F373F0`: `row0 = 0x141F386C1`, `row1 = 0x5`, `row2 = 0x141F386C6`, `row3 = 0x18`
- string at VA `0x141F386C1` (file `0x1F362C1`): `/kill`
- string at VA `0x141F386C6` (file `0x1F362C6`): `start over at your spawn`

Verbatim string region (file `0x1F362C2` onward, non-printable bytes shown as `.`):
> `l/tp <x> <y> <z>teleport (~ means here)/killstart over at your spawn/backgo back to where you last died/cleare`

Same data already inventoried at `.opencode-findings/command-inventory-1207.md:72`:
> `26 /kill                                                - start over at your spawn`
> `27 /back                                                - go back to where you last died`

A byte-identical second copy of the help strings exists at file `0x21557F2` (`/killstart over at your spawn/back...`),
matching the inventory's note of a duplicated table for the second client flavour
(`.opencode-findings/command-inventory-1207.md:19`):
> `VA `0x141f380d3`. An identical copy of strings+table exists at file `0x2155203``

## 2. Syntax

- Help text: `/kill` with no arguments (`0x141F386C1`, len 5).
- Hidden optional argument: the handler accepts exactly one argument of length 6 and compares it to
  `lurker` (`0x14006EB2E`-`0x14006EB43`). Other arguments fall through to the plain death path; no usage
  message for bad arguments was found in the handler.

## 3. Dispatch and routing (local vs multiplayer)

Dispatcher compare (main chain at file `0x69A94` / VA `0x14006A694`):
```
14006a72d:     	cmpl	$0x6c6c696b, (%r14)     # imm = 0x6C6C696B
14006a734:     	je	0x14006eaeb <.text+0x6daeb>
```
(`0x6C6C696B` = `kill` little-endian.) The `/back` compare follows at `0x14006A720`.

The two static multiplayer command-name arrays are at file `0x2215EF0` / VA `0x1422182F0` and
`0x2216018` / VA `0x142218418`. Dumped read-only, array A contains:
> `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`

and array B starts `/visit/tp/gamemode/op/de...`. **Neither contains `/kill`**, so `/kill` is a purely
local/client command, not a multiplayer chat command. It also appears in the local help table only, and its
handler makes no network call of its own (the only call is the local damage function `0x1401FE480`).

In a multiplayer realm the death itself is still reported by the death flow through the client's
`died`/`respawned` messages, which the reference server handles at `_re/server.py:1147`
> `elif t == "died":`
> `    if state.get("joined") and not state.get("dead"):`
and `_re/server.py:1151`
> `elif t == "respawned":`
> `    state["dead"] = False`

Whether the dispatcher applies a session/permission gate before the `/kill` branch was **not** traced
(UNKNOWN); no such gate is visible inside the branch itself.

## 4. Gates (branch addresses)

Handler entry `0x14006EAEB` (file `0x6DEEB`):

| # | check | address | result |
|---|---|---|---|
| 1 | `client+0xE6E2 != 0` (dead flag) | `0x14006EAF0: cmpb $0x0, 0xe6e2(%rax)` / `0x14006EAF7: jne 0x14006D751` | silent skip; `0x14006D751` frees the argument temporaries and returns via the epilogue at `0x1400704D7` (`retq`) |
| 2 | hurt cooldown `client+0xE684` | `0x14006EB02: movl $0x0, 0xe684(%rax)` | **cleared** before the damage call, so `/kill` bypasses the 0.5 s cooldown |
| 3 | `client+0xEE11` | `0x14006EB0C: movzbl 0xee11(%rax), %ebx` / `0x14006EB13: movb $0x0, 0xee11(%rax)` / restore `0x14006EB85: movb %bl, 0xee11(%rax)` | saved, cleared for the call, restored afterwards; semantics UNKNOWN |

No privilege/operator check, no gamemode check, no realm-key check (`client+0x7FE0`), and no mirror check
(`client+0x3BC0`) appears anywhere in the `/kill` handler. The callee `sub_1401FE480` repeats the dead/cooldown
early-out (`_re/decompiled/sub_1401fe480__1402007ca.c:24`):
> `if (*(arg1 + 0xe6e2) != 0 || (*(r15_1 + 0xe684))[0] > 0f)`
> `    return `

and has no creative/spectator early-out (also verified in `.opencode-findings/pvp-protocol-1207.md:152`):
> `- The client does not validate PvP permission when applying local damage in`
> `  `sub_1401fe480`: there is no creative/spectator early-out there; the only guards are death state and the 0.5 s hurt cooldown.`

`client+0xEE11` is a mode/state byte whose exact meaning is unverified; the live-creative gate requires it
non-zero (`.opencode-findings/live-creative-1207.md:66`):
> `| 2 | `[state+0xee11] != 0` |`
and its semantics are explicitly open (`.opencode-findings/live-creative-1207.md:193`):
> `- `unverified:` exact semantics of the gate fields (`0x5ec8`, `0x5ecb`, `0xee11`, `0xee12`, `0x3cc0`, `0x3c80`,`)

## 5. Observable effects (death handling)

The damage call:
```
14006eb54:     	movb	$0x29, 0x28(%rsp)
14006eb59:     	movq	$0x9, 0x20(%rsp)
14006eb62:     	leaq	0x1ec6e5e(%rip), %r9    # 0x141f359c7
14006eb76:     	movl	$0x3e8, %edx            # imm = 0x3E8
14006eb7b:     	callq	0x1401fe480 <.text+0x1fd480>
```
- amount `edx = 0x3E8` = 1000 damage;
- `r9` = 9-byte string `"fall_hurt"` at VA `0x141F359C7` (file `0x1F335C7`, hex `66 61 6C 6C 5F 68 75 72 74`);
- cause byte `0x29` at `0x28(%rsp)`.

The `/kill lurker` branch:
```
14006eb2e:     	movq	(%r15), %rax
14006eb31:     	movl	$0x6b72756c, %ecx       # imm = 0x6B72756C
14006eb36:     	xorl	(%rax), %ecx
14006eb38:     	movzwl	0x4(%rax), %eax
14006eb3c:     	xorl	$0x7265, %eax           # imm = 0x7265
14006eb41:     	orl	%ecx, %eax
14006eb43:     	je	0x14007074e <.text+0x6f74e>
...
14007074e:     	movl	$0x0, 0x80(%rsp)
140070759:     	movb	$0x19, 0x28(%rsp)
140070780:     	callq	0x1401fe480 <.text+0x1fd480>
```
(`0x6B72756C` = `lurk`, `0x7265` = `er`; cause becomes `0x19`.) The meaning of the two cause codes and of the
`lurker` argument is UNKNOWN.

Death path in `sub_1401FE480` (the handler's callee):

- Health reaches 0 -> dead flag (`_re/decompiled/sub_1401fe480__1402007ca.c:1226`):
  > `*(r15_1 + 0xe6e2) = 1`
  (already summarized in `.opencode-findings/pvp-protocol-1207.md:125`:
  > `- on health <= 0 it clamps health to 0, sets `[this+0xe6e2] = 1` (dead) and`
  > `  builds the death screen data.`)
- First-death achievement is granted (`sub_1401fe480__1402007ca.c:1272`):
  > `sub_1402d6e50(r15_1, "first_deathEveryone Falls OnceDieui/ach_skullOrange in the RockFind copperfurnaceHot WorkMake a furnacecopper_toolCopper in HandMake a copper tooldungeonDown and BackClear a dungeonwizard_towerThe Wizard's DoorReach the wiz", 0xb)`
- The death site is recorded for `/back` (`sub_1401fe480__1402007ca.c:1414` and `:1419`/`:1423`):
  > `int64_t rdx_132 = *(r15_1 + 0xe398)`
  > `*(r15_1 + 0xe388) = var_248`
  > `*(r15_1 + 0xe398) = rsi_31`
- The death screen strings are in `.rdata` at file `0x1F32AF6`: `You died!Your things are where you fell.Respawning...Respawn`
  (item drop is implied by the message but was not traced).
- The cause byte `0x29` is special-cased for the death message (`sub_1401fe480__1402007ca.c:1243`):
  > `if (arg7 != 0x29 || *(r15_1 + 0x5ed0) == -1)`
  The template it can use is `"<color> was slain by <color>"` at `0x141F3C770`
  (`.opencode-findings/pvp-protocol-1207.md:114`):
  > `- Death message template `"<color> was slain by <color>"` at `0x141f3c770`.`
- Cause `0x19` additionally scans an entry list and removes an entry whose name starts with `echo`
  (`sub_1401fe480__1402007ca.c:1315`):
  > `if (arg7 == 0x19)`
  Exact meaning UNKNOWN.

Respawn at spawn: the help text is the only direct statement (`start over at your spawn`, VA `0x141F386C6`).
A respawn point exists and is settable - `/spawnpoint` help entry 61 is `respawn where you stand`
(`.opencode-findings/command-inventory-1207.md:107`):
> `61 /spawnpoint                                          - respawn where you stand`
and an item/gear description references it (file `0x1FEEA19`):
> `Adds the death site to the journal only when your respawn point remains in the destination world.`
The exact code that teleports the player to the spawn after `/kill` was **not** traced in this pass (UNKNOWN).

## 6. Relation to `/back`

What the code proves:
- `/back` is dispatched at `0x14006A720: cmpl $0x6b636162,(%r14); je 0x14006E7BA`.
- `/back` reads the same record `/kill`'s death writes:
```
14006e7ba:     	movq	0x38(%rsp), %rax
14006e7bf:     	movq	0xe398(%rax), %rax
14006e7c6:     	cmpq	$-0x2, %rax
14006e7ca:     	jne	0x14006edc7 <.text+0x6ddc7>
```
- `-2` sentinel (never died):
```
14006f5ae:     	leaq	0x1ec7eb2(%rip), %rdx   # 0x141f37467
14006f5b5:     	movl	$0x18, %r8d
14006fbb:     	movq	0x38(%rsp), %rcx
14006f5c0:     	callq	0x14021c670 <.text+0x21b670>
```
  prints `You haven't died yet.` (24 bytes incl. the `§7` colour prefix at file `0x1F35067`).
- Different world:
```
14006ff58:     	cmpq	%r8, 0x1e0(%rsp)
14006ff60:     	jne	0x14006ff9f <.text+0x6ef9f>
...
14006ffbd:     	leaq	0x1ec74e1(%rip), %rdx   # 0x141f374a5
14006ffc4:     	movl	$0x3e, %r8d
14006ffcf:     	callq	0x14021c670 <.text+0x21b670>
```
  prints 62 bytes at file `0x1F350A5`: `§cYou died in another world: go back there first, then /back.`
- Same world -> teleport to the recorded death position:
```
1400701f7:     	pxor	%xmm6, %xmm6
1400701fb:     	addss	0x1c8(%rsp), %xmm6
140070204:     	movsd	0x1c0(%rsp), %xmm7
140070214:     	movq	0x38(%rsp), %rax
140070219:     	movlps	%xmm7, 0xe628(%rax)
140070220:     	movss	%xmm6, 0xe630(%rax)
```
  followed by the message format at `0x141F3747F` (`14007036f: leaq ... # 0x141f3747f`), whose text is
  `Back to where you died: <x> <y> <z>.` (file `0x1F35083`).

So: `/kill` performs a genuine death and updates the last-death site; `/back` returns to that site, but only
inside the same world. Nothing in the code suggests `/back` undoes a `/kill` (it does not restore items or
health) - it only teleports to the death coordinates.

## 7. Unknowns

- `UNKNOWN`: exact meaning of cause codes `0x29` (plain `/kill`) and `0x19` (`/kill lurker`), and why `lurker`
  is the only accepted argument. Would resolve by dumping the message builder `sub_140CCA000` and the
  `echo`-entry remover `sub_140EFA6D0`, or by a live read-only test in a disposable world.
- `UNKNOWN`: the exact respawn-at-spawn teleport code. Would resolve by dumping the functions that reference
  the `Respawning...`/`Respawn` strings (file `0x1F32AF6`) and the client field written by `/spawnpoint`.
- `UNKNOWN`: whether a global pre-dispatch permission/session gate applies to `/kill` in multiplayer realms
  (none is visible in the branch). Would resolve by tracing the dispatcher entry above `0x14006A694`.
- `UNKNOWN`: semantics of `client+0xEE11`, which `/kill` clears during the damage call
  (`.opencode-findings/live-creative-1207.md:193`).
- `UNKNOWN`: whether `/kill`'s death sends the `died` message in multiplayer; the reference server handles
  `died`/`respawned` (`_re/server.py:1147`, `_re/server.py:1151`) but the send site was not traced.
- `UNKNOWN`: whether items are actually dropped at the death site (the UI says `Your things are where you fell.`).

## 8. Reused research

- `.opencode-findings/command-inventory-1207.md` - help table, dispatcher chain, multiplayer arrays.
- `.opencode-findings/pvp-protocol-1207.md` - `sub_1401FE480` damage/death analysis, death template.
- `.opencode-findings/live-creative-1207.md` - `0xEE11` as an unverified mode/state byte.
- `.opencode-findings/creative-middle-click-server-options.md` - spectator sets `0xEE11=1`.
- `_re/decompiled/sub_1401fe480__1402007ca.c` - the death function dump used above.

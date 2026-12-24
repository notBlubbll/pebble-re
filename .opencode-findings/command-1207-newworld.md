# `/newworld` (help entry 62) - installed build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`). The repo-root
`Pebble.exe` is the older 2026121206 build; every address below is the installed 1207 image
(image base `0x140000000`, `.text` VA `0x140001000` at file offset `0x400`, `.rdata` VA
`0x141f19000` at file offset `0x1f16c00`).

Method: read-only static analysis - targeted `objdump -d --start-address/--stop-address`
windows of the installed image, a read of the two help-table descriptor rows, and a small
targeted read of the usage string. No client was attached to or restarted; no binary, save,
asset or tracked file was modified. The `/new` family is already covered by
`.opencode-findings/command-1207-new.md` - this report only fills in the alias spelling.

## Executive summary

`/newworld` exists as help entry 62 (`/newworld` - `alias for /new world`). It is **not**
routed through the `/new` handler `0x140078a80`: the dispatcher has its own 8-byte arm at
`0x14006aa62` that compares the whole token `newworld`, requires **zero arguments**
(`0x14006aa75`), and on success calls the **same world-regeneration implementation**
`0x140213d20` that `/new world` calls (`0x1400707e6` vs `0x140078ace`). With arguments it only
prints `§cUse /new world to regenerate the current seed.` (`0x141f36b58`). `/regen` joins the
same gate at `0x14006aa75` (`0x14006a304`). The command is client-local (not in the 23-name
multiplayer arrays). The only realm gate on it is the shared deny-list `0x1411e3780`, which
explicitly classifies `/newworld` as unavailable (`0x1411e388e`-`0x1411e38a6`) - that
deny-list is only reached in the private test realm; in a connected realm the length table
path only accepts multiplayer commands and answers "That command is unavailable in this
session." No privilege (`client+0x3790`), mirror (`client+0x3bc0`), realm-key (`client+0x39c8`)
or test byte (`client+0xee10`) access occurs in the arm or in `0x140213d20`.

## 1. Existence and exact syntax

### 1.1 Help table (entry 62)

Descriptor table at file `0x1f370b0` / VA `0x141f394b0`, 156 rows of `(ptr,len)` = 78 entries;
entry 62 = rows 124 (syntax) and 125 (description), read directly from the 1207 image:

```
row 124 ptr=0x141F39197 len=9 text=/newworld
row 125 ptr=0x141F391A0 len=20 text=alias for /new world
```

- syntax string `/newworld`: VA `0x141F39197`, file offset `0x1f36d97` (9 bytes)
- description `alias for /new world`: VA `0x141F391A0`, file offset `0x1f36da0` (20 bytes)
- table rows: file `0x1f37870` (row 124) and `0x1f37880` (row 125)

Same entry in the inventory:

> `.opencode-findings/command-inventory-1207.md:108` - `62 /newworld                                            - alias for /new world`

### 1.2 Exact syntax

`/newworld` - no arguments. `/newworld <anything>` is rejected with the usage message
(§2.2). Entry 62's own text is just the alias line; the canonical syntax is `/new [world]`
(entry 1), whose help text says regenerate from the same seed with a fresh inventory:

> `.opencode-findings/command-inventory-1207.md:47` - ` 1 /new [world]                                          - regenerate the current world from the same seed and start with a fresh inventory`

`docs/WORLD.md` documents only the `/new` forms, and `/newworld` is still listed as pending
in the project command docs:

> `docs/COMMANDS.md:151` - ``/newworld`, `/regen`, `/fly`, `/book`, `/tossbook`, `/portals`, `/lostbooks`, `/locate`,``

## 2. Dispatch: own arm, shared implementation

### 2.1 Own dispatcher arm

The general local command chain compares 8-byte names; the `/newworld` arm (VA `0x14006aa62`,
immediate at VA `0x14006aa64` / file `0x69e64` - the literal the inventory lists):

> `Pebble.exe (1207) VA 0x14006aa62` - `14006aa62:	48 b8 6e 65 77 77 6f 	movabs $0x646c726f7777656e,%rax`
> `Pebble.exe (1207) VA 0x14006aa6c` - `14006aa6c:	49 39 06             	cmp    %rax,(%r14)`
> `Pebble.exe (1207) VA 0x14006aa6f` - `14006aa6f:	0f 85 c4 05 00 00    	jne    0x14006b039`

`0x646c726f7777656e` is little-endian `newworld`; the compare covers all 8 bytes against the
token at `(%r14)`, so only the exact 8-character command matches this arm (the chain entry is
length-keyed).

### 2.2 Argument gate and usage message

> `Pebble.exe (1207) VA 0x14006aa75` - `14006aa75:	48 83 7c 24 40 00    	cmpq   $0x0,0x40(%rsp)`
> `Pebble.exe (1207) VA 0x14006aa7b` - `14006aa7b:	0f 84 60 5d 00 00    	je     0x1400707e1`
> `Pebble.exe (1207) VA 0x14006aa81` - `14006aa81:	41 b8 31 00 00 00    	mov    $0x31,%r8d`
> `Pebble.exe (1207) VA 0x14006aa87` - `14006aa87:	48 8d 15 ca c0 ec 01 	lea    0x1ecc0ca(%rip),%rdx        # 0x141f36b58`
> `Pebble.exe (1207) VA 0x14006aa93` - `14006aa93:	e9 30 18 00 00       	jmp    0x14006c2c8`

`0x40(%rsp)` is the argument-container length saved from `r8` (loaded from the args at
`0x140069fce: 4c 8b 47 08          	mov    0x8(%rdi),%r8`), so the branch means "no arguments".
The string at `0x141f36b58` (49 bytes) reads:

> `§cUse /new world to regenerate the current seed.`

(hex head `c2 a7 63 55 73 65 20 2f 6e 65 77 ...`, i.e. `§c` + ASCII). The message path:

> `Pebble.exe (1207) VA 0x14006c2c8` - `14006c2c8:	48 89 f1             	mov    %rsi,%rcx`
> `Pebble.exe (1207) VA 0x14006c2cb` - `14006c2cb:	e8 a0 03 1b 00       	call   0x14021c670`
> `Pebble.exe (1207) VA 0x14006c2d0` - `14006c2d0:	e9 8c 04 00 00       	jmp    0x14006c761`

`0x14021c670` is the chat-message append routine used by every command; `0x14006c761` is the
common cleanup/return tail. With arguments the command prints the usage line and does nothing
else.

### 2.3 It routes to the `/new world` implementation, not the `/new` handler

Zero arguments jumps to:

> `Pebble.exe (1207) VA 0x1400707e1` - `1400707e1:	48 8b 4c 24 38       	mov    0x38(%rsp),%rcx`
> `Pebble.exe (1207) VA 0x1400707e6` - `1400707e6:	e8 35 35 1a 00       	call   0x140213d20`
> `Pebble.exe (1207) VA 0x1400707eb` - `1400707eb:	e9 71 bf ff ff       	jmp    0x14006c761`

`0x140213d20` is exactly the implementation the `/new` handler calls for the world form:

> `Pebble.exe (1207) VA 0x140078ac4` - `140078ac4:	48 c7 c7 ff ff ff ff 	mov    $0xffffffffffffffff,%rdi`
> `Pebble.exe (1207) VA 0x140078ace` - `140078ace:	e8 4d b2 19 00       	call   0x140213d20`

and for `/new world` (exactly one argument, `0x140078d20: 49 83 fc 01 cmp $0x1,%r12`):

> `Pebble.exe (1207) VA 0x140078d2c` - `140078d2c:	bf 05 00 00 00       	mov    $0x5,%edi`

So: same handler function, but the alias bypasses `/new`'s parsing (handler `0x140078a80`):
`/newworld` accepts no arguments while `/new world` accepts the literal `world` argument.
`0x140213d20` takes the client in `rcx` only - it sets `rsi = rcx` at entry
(`140213d2e: 48 89 ce mov %rcx,%rsi`) and overwrites `rdx` at `0x140213d3f`
(`lea 0x7fe0(%rsi),%rdx`) before any read, so the leftover `rdx` at the `/newworld` call site
cannot change behaviour.

### 2.4 `/regen` shares the same gate

> `Pebble.exe (1207) VA 0x14006a2e7` - `14006a2e7:	b8 72 65 67 65       	mov    $0x65676572,%eax`
> `Pebble.exe (1207) VA 0x14006a2fe` - `14006a2fe:	0f 85 35 0d 00 00    	jne    0x14006b039`
> `Pebble.exe (1207) VA 0x14006a304` - `14006a304:	e9 6c 07 00 00       	jmp    0x14006aa75`

`/regen` (help entry 63) jumps into the same `cmpq $0x0,0x40(%rsp)` gate, so both aliases
share the zero-argument check, the usage message and the `0x140213d20` call.

## 3. Local vs multiplayer routing

`/newworld` is client-local: it is absent from both static multiplayer `&str` arrays
(`0x1422182f0`, `0x142218418` - union of 23 names, see
`.opencode-findings/command-inventory-1207.md:135-142`), its arm calls the local world
implementation directly, and its feedback goes through the local chat printer `0x14021c670`.

Three dispatcher routing paths (shared with every local command; interpretation of
`client+0x39c8` as the realm-key Option follows
`.opencode-findings/command-1207-fill.md:227`):

> `.opencode-findings/command-1207-fill.md:227` - `> - **Routing:** the arm is client-local and is the *same* code in both routing paths. If the realm-key Option at `client+0x39c8` is None, the dispatcher jumps straight to the general chain (`0x140068811 -> 0x140069e7e`). If a realm key exists, it first passes the `client+0x5ec8` multiplayer interception, then gates on `client+0xee10 != 0` and `0x1411b0390(client+0x680)`, then a command deny-list `0x1411e3780``

1. **No realm key -> general chain.** Direct branch evidence:

   > `Pebble.exe (1207) VA 0x140068811` - `140068811:	0f 84 67 16 00 00    	je     0x140069e7e`

   The general chain (entry `0x140069e7e`) is where the `/newworld` arm lives, so this is the
   path on which the command executes.

2. **Connected realm, not in the private test world -> multiplayer length table.**

   > `Pebble.exe (1207) VA 0x140068f34` - `140068f34:	80 b8 10 ee 00 00 00 	cmpb   $0x0,0xee10(%rax)`
   > `Pebble.exe (1207) VA 0x140068f3b` - `140068f3b:	0f 84 f9 04 00 00    	je     0x14006943a`
   > `Pebble.exe (1207) VA 0x140068f49` - `140068f49:	e8 42 74 14 01       	call   0x1411b0390`
   > `Pebble.exe (1207) VA 0x140068f50` - `140068f50:	0f 84 e4 04 00 00    	je     0x14006943a`

   At `0x14006943a` the length table is entered:

   > `Pebble.exe (1207) VA 0x14006944d` - `14006944d:	48 8d 0d bc 25 eb 01 	lea    0x1eb25bc(%rip),%rcx        # 0x141f1ba10`
   > `Pebble.exe (1207) VA 0x140069454` - `140069454:	48 63 04 81          	movslq (%rcx,%rax,4),%rax`
   > `Pebble.exe (1207) VA 0x14006945b` - `14006945b:	ff e0                	jmp    *%rax`

   Length 9 (`/newworld` = 1 slash + 8 letters) is table index 7 -> `0x14006980d`. That arm
   handles only `/commands`, `/auctions` and `/tpaccept`:

   > `Pebble.exe (1207) VA 0x14006980d` - `14006980d:	48 b8 2f 63 6f 6d 6d 	movabs $0x646e616d6d6f632f,%rax`
   > `Pebble.exe (1207) VA 0x14006985d` - `14006985d:	0f 85 9e 01 00 00    	jne    0x140069a01`
   > `Pebble.exe (1207) VA 0x140069a01` - `140069a01:	48 8d 15 5a 9d ed 01 	lea    0x1ed9d5a(%rip),%rdx        # 0x141f43762`
   > `Pebble.exe (1207) VA 0x140069a08` - `140069a08:	41 b8 2c 00 00 00    	mov    $0x2c,%r8d`

   `0x141f43762` (44 bytes) is `That command is unavailable in this session.` - so in a
   connected non-test realm `/newworld` never reaches its arm (it would need a path into the
   general chain, which this branch does not take).

3. **Connected realm in the private test world -> deny-list.**

   > `Pebble.exe (1207) VA 0x1400693e6` - `1400693e6:	e8 95 a3 17 01       	call   0x1411e3780`
   > `Pebble.exe (1207) VA 0x1400693eb` - `1400693eb:	84 c0                	test   %al,%al`
   > `Pebble.exe (1207) VA 0x1400693f2` - `1400693f2:	0f 84 80 00 00 00    	je     0x140069478`
   > `Pebble.exe (1207) VA 0x140069478` - `140069478:	48 8d 15 64 a5 ed 01 	lea    0x1eda564(%rip),%rdx        # 0x141f439e3`
   > `Pebble.exe (1207) VA 0x14006947f` - `14006947f:	41 b8 62 00 00 00    	mov    $0x62,%r8d`
   > `Pebble.exe (1207) VA 0x140069488` - `140069488:	e8 e3 31 1b 00       	call   0x14021c670`

   `0x141f439e3` (98 bytes) is `§cThat command is unavailable in the connected test realm. /test returns you to your previous realm.`

## 4. Gates

| gate | applies to `/newworld`? | evidence | status |
|---|---|---|---|
| argument count (must be 0) | yes | `0x14006aa75 cmpq $0x0,0x40(%rsp)` / `0x14006aa7b je 0x1400707e1`; otherwise `0x141f36b58` | verified |
| test-realm deny-list `0x1411e3780` | yes - it explicitly **denies** `/newworld` | `0x1411e388e`-`0x1411e38a6` (below), call site `0x1400693e6` -> `0x140069478` | verified code path; only reached in the test-realm routing branch (`0x140068f34`/`0x140068f49`) |
| connected-realm length table | yes - length-9 arm only allows `/commands`, `/auctions`, `/tpaccept`, else "unavailable in this session" | `0x14006980d`, `0x14006985d jne 0x140069a01`, `0x141f43762` | verified |
| privilege/owner `client+0x3790` | no | the arm (`0x14006aa62`-`0x14006aa93`) touches only the stack and `0x38(%rsp)`; no `0x3790` access in `0x140213d20`-`0x140214500` | verified absent in those ranges |
| mirror `client+0x3bc0` | no | no `0x3bc0` access in the same ranges | verified absent |
| realm key `client+0x39c8` | only as routing (path 1 vs 2/3) | `0x140068811 je 0x140069e7e` | routing verified; Option interpretation from fill findings |
| test byte `client+0xee10` | only as routing | `0x140068f34 cmpb $0x0,0xee10(%rax)` | verified |
| gamemode | none found | no gamemode field is read in the arm or `0x140213d20` | UNKNOWN for deeper callees |

The deny-list arm for length 9 returns **false** for `/newworld`:

> `Pebble.exe (1207) VA 0x1411e388e` - `1411e388e:	48 b8 2f 6e 65 77 77 	movabs $0x6c726f7777656e2f,%rax`
> `Pebble.exe (1207) VA 0x1411e3898` - `1411e3898:	48 33 01             	xor    (%rcx),%rax`
> `Pebble.exe (1207) VA 0x1411e389f` - `1411e389f:	48 83 f2 64          	xor    $0x64,%rdx`
> `Pebble.exe (1207) VA 0x1411e38a6` - `1411e38a6:	0f 84 9e 03 00 00    	je     0x1411e3c4a`
> `Pebble.exe (1207) VA 0x1411e3c4a` - `1411e3c4a:	31 c0                	xor    %eax,%eax`

(`0x6c726f7777656e2f` = `/newworl`, plus the 9th byte `d` compared at `0x1411e389b`-`0x1411e38a3`;
`0x1411e3c4a` is `return false`.) The same predicate also denies `/regen`
(`0x1411e39b9`-`0x1411e39cf`) and bare `/new`-family forms that are not dungeon/village/loot
(see `.opencode-findings/command-1207-new.md:141-172`).

## 5. Observable effects and feedback messages

Because the arm calls `0x140213d20`, the effect is identical to `/new world`
(documented in `.opencode-findings/command-1207-new.md:189-207`; not repeated here):

- regenerates the current world in place from the same seed, resets player position/spawn
  fields and gives a fresh inventory, then prints
  `§7Regenerated {world} with a fresh inventory.` (`0x141f42278`, referenced from
  `0x140213eef`);
- if no world record exists (`[client+0x7fe0] == -1`, `0x140213d31`/`0x140213d39`) it instead
  requests generation through `0x1402084b0` (`0x140213f75`).

Feedback strings specific to the alias:

| text | VA / file offset | shown from |
|---|---|---|
| `§cUse /new world to regenerate the current seed.` (49 bytes) | `0x141f36b58` / `0x1f34758` | `0x14006aa81`-`0x14006aa93` -> `0x14006c2c8` |
| `§cThat command is unavailable in the connected test realm. /test returns you to your previous realm.` | `0x141f439e3` | `0x140069478` (test realm only) |
| `That command is unavailable in this session.` (44 bytes) | `0x141f43762` | `0x140069a01` (connected realm, length-9 arm miss) |

## 6. Unknowns

| claim | status | what would resolve it |
|---|---|---|
| That `client+0x39c8` is None in singleplayer/offline so path 1 runs there | INFERRED from `.opencode-findings/command-1207-fill.md:227` | runtime watch of the realm-key field, or trace of its writers |
| Case sensitivity: the general chain lowercases the token (`0x140069fdd call 0x141e59b20`, per `.opencode-findings/command-1207-clear.md:64-65`) before the arm, but the deny-list at `0x1411e3780` compares raw bytes - so `/NEWWORLD` may bypass the test-realm denial | UNKNOWN | runtime test in the test realm with uppercase spelling |
| Exact type of `0x40(%rsp)` (argument count vs arg-slice length) | INFERENCE - both mean "no arguments" | decompile the args container at `0x140069fce` |
| Whether `0x140213d20` (or its callees) sends anything over the network | UNKNOWN - no network call in the audited range, deeper callees not audited | decompile `0x1402084b0`, `0x14034c730`, `0x14020ec20` |
| Gamemode gate | none found in arm/implementation; the gamemode field is not established | decompile the deeper callees |
| Whether any other path (e.g. chat-command interception) can reach the arm in a connected realm | UNKNOWN | trace all callers of the general chain entry `0x140069e7e` |

## 7. Address index

| VA | role |
|---|---|
| `0x14006aa62` / `0x14006aa64` | `/newworld` arm: movabs compare / 8-byte literal (`newworld`) |
| `0x14006aa6c` / `0x14006aa6f` | `cmp %rax,(%r14)` / `jne 0x14006b039` (next arm) |
| `0x14006aa75` / `0x14006aa7b` | argument-count check / `je 0x1400707e1` |
| `0x14006aa81`-`0x14006aa93` | usage message setup (`0x141f36b58`, len `0x31`) / `jmp 0x14006c2c8` |
| `0x14006c2c8`-`0x14006c2d0` | chat append `0x14021c670` / `jmp 0x14006c761` |
| `0x1400707e1`-`0x1400707eb` | `mov 0x38(%rsp),%rcx` / `call 0x140213d20` / `jmp 0x14006c761` |
| `0x14006a2e7`-`0x14006a304` | `/regen` arm -> `jmp 0x14006aa75` |
| `0x140213d20` | world regeneration implementation (shared with `/new world`) |
| `0x140078a80` | `/new` handler (bypassed by the alias) |
| `0x140078ace` | `/new` world call to `0x140213d20` |
| `0x1411e3780` | realm/test-realm deny-list predicate |
| `0x1411e388e`-`0x1411e38a6` | `/newworld` deny arm (returns false) |
| `0x1400693e6`-`0x1400693f2` / `0x140069478` | deny-list call / false -> test-realm message |
| `0x140068811` / `0x140069e7e` | no-realm-key branch -> general chain |
| `0x140068f34`-`0x140068f50` / `0x14006943a` | `0xee10` + test-realm-idle gates -> length table |
| `0x141f1ba10` | length table (index 7 = length 9 -> `0x14006980d`) |
| `0x14006980d`-`0x140069a01` | length-9 multiplayer arm -> "unavailable in this session" |

Existing related research: `.opencode-findings/command-1207-new.md`,
`.opencode-findings/command-inventory-1207.md`, `.opencode-findings/command-1207-fill.md`,
`.opencode-findings/command-1207-rareloot.md`, `docs/WORLD.md:203-240`.

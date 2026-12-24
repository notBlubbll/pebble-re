# `/regen` - installed build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`;
the repo-root `Pebble.exe` is the older 2026121206 build). Image base `0x140000000`;
`.text` file offset = VA - `0x140000c00`, `.rdata` file offset = VA - `0x140002400`
(section headers read this session).

Method: read-only static analysis - targeted `objdump -d` ranges (mingw objdump), the
built-in help descriptor table, and small fixed-size file reads. No client was attached
to or restarted; no binary, save, asset or tracked file was modified.

## Executive summary

`/regen` exists in 2026121207 as help-table entry 63, exact spelling `/regen`, description
`alias for /new world` (the same description string that entry 62 `/newworld` points at).
It has **its own compare arm** in the local chat dispatcher - `VA 0x14006a2e7` compares the
5-byte token `rege`+`n` - but on a match it jumps to `0x14006aa75`, the continuation it
shares with the `/newworld` arm, and with zero extra arguments that calls
`0x140213d20`, the exact function the `/new world` path uses. So it truly reaches the
`/new world` implementation without going through the `/new` handler `0x140078a80`; it is
not a separate re-implementation. With extra arguments it only prints
`§cUse /new world to regenerate the current seed.`. No privilege, mirror or gamemode
check exists between the arm and that call. A separate routing predicate
`0x1411e3780` explicitly matches `"/regen"` in its length-6 case and returns false, and at
its dispatcher call site `0x1400693e6` a false result prints
`§cThat command is unavailable in the connected test realm. /test returns you to your
previous realm.` - but the same predicate classifies the documented, working
`/new world` as false too, so whether that path actually gates `/regen` is UNKNOWN.

## 1. Existence and exact syntax

Help descriptor table: file `0x1f370b0` / VA `0x141f394b0`, 156 `(ptr,len)` rows = 78
entries, rows alternating syntax/description (table layout established by
`.opencode-findings/command-inventory-1207.md:42-44`). Entry 63 = rows 126 (syntax) and
127 (description), read directly this session:

| row | entry | kind | string ptr | len |
|---|---|---|---|---|
| 124 | 62 | syntax | `0x141f39197` | 9 (`/newworld`) |
| 125 | 62 | desc | `0x141f391a0` | 20 |
| 126 | 63 | syntax | `0x141f391b4` | 6 (`/regen`) |
| 127 | 63 | desc | `0x141f391a0` | 20 |

- `/regen` string: file `0x1f36db4` / VA `0x141f391b4`, bytes `2f 72 65 67 65 6e`.
- description string: file `0x1f36da0` / VA `0x141f391a0`, bytes
  `61 6c 69 61 73 20 66 6f 72 20 2f 6e 65 77 20 77 6f 72 6c 64` = `alias for /new world`.
  Rows 125 and 127 carry the **same pointer and length**, so `/newworld` and `/regen`
  literally share one description literal.
- The duplicate help blob (second client flavour, file `0x2155203` per
  `.opencode-findings/command-inventory-1207.md:19-21`) repeats the same layout:
  `alias for /new world` at file `0x21562d0`, `/regen` at file `0x21562e4`.

The inventory entry matches:

> `.opencode-findings/command-inventory-1207.md:109` - `63 /regen                                               - alias for /new world`

The documented syntax is the bare token `/regen` - no arguments. The code accepts
exactly zero extra arguments (see §2); extra arguments produce a usage message.

## 2. Dispatch: own arm, shared implementation

The local chat-command dispatcher is function `0x1400685e0`-`0x140073d0d` (range per
`.opencode-findings/command-1207-new.md:99-100`, citing `command-1207-loot.md:283`).
The `/regen` compare arm in that dispatcher (objdump, this session):

```
14006a2e7: b8 72 65 67 65        mov    $0x65676572,%eax     ; "rege"
14006a2ec: 41 33 06              xor    (%r14),%eax
14006a2ef: 41 0f b6 4e 04        movzbl 0x4(%r14),%ecx
14006a2f4: 83 f1 6e              xor    $0x6e,%ecx           ; "n"
14006a2f7: 09 c1                 or     %eax,%ecx
14006a2f9: 48 8b 74 24 38        mov    0x38(%rsp),%rsi
14006a2fe: 0f 85 35 0d 00 00     jne    0x14006b039
14006a304: e9 6c 07 00 00        jmp    0x14006aa75
```

Notes:
- The compared bytes are `rege` + `n` = the 5-byte token **without** a leading slash
  (`r14` points at the token). Neighbouring arms in the same block compare other 5-byte
  tokens (`props`, `frogs`, `chime`, `skul`, `sneak`, `light`, `anims`, `throw`, `shops`,
  `shape`, `stuff`).
- The comparison is exact-byte and case-sensitive: there is no lowercase loop in this
  arm (contrast the `/new` handler, which lowercases its subcommand at
  `0x140078b6a`-`0x140078cca`, `.opencode-findings/command-1207-new.md:120-121`).
- On mismatch `0x14006b039` is the shared unknown-command tail; its literal at
  `0x141f3753d` reads `§cUnknown command: /... Try /help.`.

The jump target `0x14006aa75` is the **same continuation as `/newworld`**:

```
14006aa62: 48 b8 6e 65 77 77 6f 72 6c 64  movabs $0x646c726f7777656e,%rax   ; "newworld"
14006aa6c: 49 39 06                       cmp    %rax,(%r14)
14006aa6f: 0f 85 c4 05 00 00              jne    0x14006b039
14006aa75: 48 83 7c 24 40 00              cmpq   $0x0,0x40(%rsp)
14006aa7b: 0f 84 60 5d 00 00              je     0x1400707e1
14006aa81: 41 b8 31 00 00 00              mov    $0x31,%r8d
14006aa87: 48 8d 15 ca c0 ec 01           lea    0x1ecc0ca(%rip),%rdx       # 0x141f36b58
14006aa8e: 48 8b 74 24 38                 mov    0x38(%rsp),%rsi
14006aa93: e9 30 18 00 00                 jmp    0x14006c2c8
```

- `0x40(%rsp)` is the remaining-argument count kept across the dispatcher (it is loaded
  into `r8` before handler calls, e.g. `14006a0f9: 4c 8b 44 24 40  mov 0x40(%rsp),%r8`).
- Zero extra arguments -> `0x1400707e1`:

```
1400707e1: 48 8b 4c 24 38        mov    0x38(%rsp),%rcx          ; client
1400707e6: e8 35 35 1a 00        call   0x140213d20              ; same as /new world
```

- One or more extra arguments -> the usage string at `0x141f36b58` (file `0x1f34758`),
  length `0x31` = 49 bytes, appended to chat through `0x14021c670`
  (`0x14006c2c8: 48 89 f1  mov %rsi,%rcx` / `e8 a0 03 1b 00  call 0x14021c670`):
  `§cUse /new world to regenerate the current seed.` (bytes
  `c2 a7 63 55 73 65 20 2f 6e 65 77 ... 73 65 65 64 2e`).

This is **not** the `/new` handler path: `/new` is matched separately
(`0x14006a58e` `xor $0x656e` / `0x14006a598` `xor $0x77` / `0x14006a59e je 0x14006dbd2` ->
`0x14006dbd5 call 0x140078a80`, per `.opencode-findings/command-1207-new.md:102-106`), and
its `world` subcommand requires exactly one argument and calls the same
`0x140213d20` with `rdi = 5` (`command-1207-new.md:132`, `:191-193`).

Difference in the `rdi` argument: `/new world` passes `rdi = 5`, `/regen` passes
whatever `rdi` holds at `0x1400707e1`. In `0x140213d20` the incoming `rdi` is saved at
entry (`140213d25: 57  push %rdi`) and overwritten before any use on the rebuild path
(`140213d53: 48 8b bc 24 38 01 00 00  mov 0x138(%rsp),%rdi`), and the generation path
reads only client fields (`140213f44: 44 8b 8e ec e6 00 00  mov 0xe6ec(%rsi),%r9d`,
`140213f75: e8 36 45 ff ff  call 0x1402084b0`) - so no behavioural difference from the
`rdi` value was found in either branch.

## 3. Local vs multiplayer routing

The arm lives in the local chat-command dispatcher, and `/regen` is not among the
multiplayer command names (two static arrays, 23 names):

> `.opencode-findings/command-inventory-1207.md:22-23` - `- The multiplayer/chat layer has **23 command names** in two static `&str` arrays at`
> `.opencode-findings/command-inventory-1207.md:23` - `  file `0x2215ef0` / VA `0x1422182f0` and `0x2216018` / VA `0x142218418`.`

Local interception is consistent with the chat research:

> `docs/CHAT_RESEARCH.md:19-21` - `expose private intent and is not a privacy-preserving solution. The tested`
> `docs/CHAT_RESEARCH.md:20-21` - `client intercepted slash commands locally; server-side `/global`, `/world` and`
> `docs/CHAT_RESEARCH.md:21` - `/friends` are not established workarounds for that client.`

Whether the regeneration itself emits a server message is not established (deeper
callees of `0x140213d20` were not audited) - see UNKNOWN.

## 4. Gates

**In the `/regen` arm -> call path: none found.** Between the arm at `0x14006a2e7` and
`call 0x140213d20` at `0x1400707e6` the only conditional is the argument-count check
`14006aa75: 48 83 7c 24 40 00  cmpq $0x0,0x40(%rsp)`. There is no access to the
privilege byte `client+0x3790`, the mirror byte `client+0x3bc0` or a gamemode field on
this path.

Inside `0x140213d20` the first check is world-record existence:

> `.opencode-findings/command-1207-new.md:306` - `| current world exists `client+0x7fe0 != -1` | `/new world` local rebuild path | `0x140213d31` | verified; else generation request |`

matching `140213d31: 48 83 b9 e0 7f 00 00  cmpq $0xffffffffffffffff,0x7fe0(%rcx)`.

**Routing predicate `0x1411e3780`.** Its length-6 case is `0x1411e39b9`, which
explicitly matches `"/regen"` and returns false:

```
1411e39b9: ba 2f 72 65 67           mov    $0x6765722f,%edx       ; "/reg"
1411e39be: 33 11                    xor    (%rcx),%edx
1411e39c0: 44 0f b7 51 04           movzwl 0x4(%rcx),%r10d
1411e39c5: 41 81 f2 65 6e 00 00     xor    $0x6e65,%r10d          ; "en"
1411e39cc: 41 09 d2                 or     %edx,%r10d
1411e39cf: 0f 84 75 02 00 00        je     0x1411e3c4a
```

`0x1411e3c4a` is `31 c0  xor %eax,%eax` / `c3  ret` (false). At the dispatcher call
site `0x1400693e6` (`call 0x1411e3780` / `1400693eb: 84 c0  test %al,%al` /
`1400693f2: 0f 84 80 00 00  je 0x140069478`) a false result runs
`140069478: 48 8d 15 64 a5 ed 01  lea 0x1eda564(%rip),%rdx  # 0x141f439e3` and appends
`§cThat command is unavailable in the connected test realm. /test returns you to your previous realm.`
(len `0x62` = 98) before returning.

This cannot be read as "`/regen` is dead", because the same predicate returns false for
the documented, working `/new world` form:

> `.opencode-findings/command-1207-new.md:160` - `| `/new world`, `/new dim`, `/new dimension`, `/new boss`, any other | false | fall through to `0x1411e3c4a` |`
> `.opencode-findings/command-1207-new.md:137-139` - "`/new` with no argument never reaches the handler in the dispatcher path: the routing predicate below classifies it "false" ... In the handler the no-argument case would take `rdi = -1` -> `0x140078acb`."

So the call site appears context-specific (test-realm gating), and whether it applies to
`/regen` input is UNKNOWN. The predicate has other callers (`0x140d8d739` token scanner
per `.opencode-findings/command-1207-new.md:174-179`), so the `"/regen"` case may serve a
different caller.

Also note the token domains differ: the arm compares the 5-byte token `regen` (no slash),
the predicate compares the 6-byte string `/regen` (with slash).

## 5. Observable effects and feedback

| input | effect | evidence |
|---|---|---|
| `/regen` (no extra args) | rebuilds the current world in place from the same seed and starts with a fresh inventory, then prints `§7Regenerated {world} with a fresh inventory.`; if no world record exists, requests generation with the current world's parameters | `0x1400707e6 call 0x140213d20`; message VA `0x141f42278` per `.opencode-findings/command-1207-new.md:91`; generation branch `0x140213f75 call 0x1402084b0` per `.opencode-findings/command-1207-new.md:201-203` |
| `/regen <anything>` | no regeneration; prints `§cUse /new world to regenerate the current seed.` | `0x14006aa81`-`0x14006aa93` -> `0x14021c670` |
| on the predicate path (if reached) | prints `§cThat command is unavailable in the connected test realm. /test returns you to your previous realm.` | `0x140069478` -> VA `0x141f439e3` |

The help text states the same effect:

> `docs/WORLD.md:48` - `- `Use /new world to regenerate the current seed.` (`offset 0x1f1abdf`)`
> `docs/WORLD.md:49-50` - `- `/new [world] regenerate the current world from the same seed and start with a fresh`
> `docs/WORLD.md:50` - `  inventory` (`offset 0x1f1c196`)`

## 6. UNKNOWNs

| claim | status | what would resolve it |
|---|---|---|
| Whether typing `/regen` (with slash) reaches the arm `0x14006a2e7`, or is rejected at `0x1400693e6` by the predicate's `"/regen"` case | UNKNOWN - both facts verified, reachability not | runtime test in normal and test realms, or tracing the caller of `0x1400685e0` |
| Token domain: arm matches `regen` (5 bytes, no slash); predicate matches `/regen` (6 bytes) - which forms the client accepts | UNKNOWN | decompile the token splitter `0x140deefd0` / `0x140df5120` |
| Semantics of the predicate `0x1411e3780` true/false at `0x1400693e6` (test-realm gate vs other) | UNKNOWN - the message names the test realm, but `/new world` is also false there | trace realm state at the call site |
| Exact meaning of `0x40(%rsp)` (remaining-argument count) | PARTIAL - loaded into `r8` before handler calls (e.g. `0x14006a0f9`), zero-checked at `0x14006aa75` | decompile the dispatcher prologue |
| Case sensitivity of the alias beyond this arm (`/REGEN`) | the arm is exact-byte; any other path is UNKNOWN | runtime test |
| Deeper gates or network sends inside `0x140213d20`, `0x1402084b0` | UNKNOWN | decompile those functions (same gap as `.opencode-findings/command-1207-new.md:331`) |

## 7. Address index (1207 image)

| VA | role |
|---|---|
| `0x141f391b4` (file `0x1f36db4`) | `/regen` help syntax string |
| `0x141f391a0` (file `0x1f36da0`) | `alias for /new world` description (shared with entry 62) |
| `0x141f394b0` (file `0x1f370b0`) | help descriptor table (entry 63 = rows 126/127) |
| `0x14006a2e7`-`0x14006a304` | `/regen` compare arm (`rege`+`n`) |
| `0x14006aa62`-`0x14006aa75` | `/newworld` compare, falling into the shared continuation |
| `0x14006aa75` | shared alias continuation (argument-count check) |
| `0x1400707e1` | `call 0x140213d20` world regeneration |
| `0x140213d20` | regeneration implementation (same as `/new world`) |
| `0x141f36b58` (file `0x1f34758`) | `§cUse /new world to regenerate the current seed.` |
| `0x141f42278` | `§7Regenerated {world} with a fresh inventory.` |
| `0x1411e3780` | routing predicate |
| `0x1411e39b9` | predicate length-6 case, `"/regen"` -> false |
| `0x1400693e6` / `0x140069478` | predicate call site / test-realm message append |
| `0x141f439e3` | `§cThat command is unavailable in the connected test realm. ...` |

Related research: `.opencode-findings/command-inventory-1207.md`,
`.opencode-findings/command-1207-new.md`, `docs/WORLD.md:203-240`,
`docs/CHAT_RESEARCH.md:16-21`.

# /frog - Pebble 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` - the repo-root `Pebble.exe` is the OLDER
2026121206 build; every address below is for the installed 1207 image.

Method: read-only static analysis (pefile 2024.8.26 + capstone 5.0.7 targeted disassembly of the
installed image, plus existing findings/docs). No Binary Ninja session was started, no client was
attached or restarted, no binary/save/asset/tracked file was modified, no shell scan of the binary
was run. Section mapping for 1207: `.text` VA = file offset + `0x140000c00`; `.rdata` VA = file
offset + `0x140002400`.

## Executive summary

`/frog` exists in 2026121207 as help entry 52 (`/frog [sit|stand|walk|croak|catch|clear]`) and one
local handler at `0x14007ae80`. The dispatcher matches the exact 4-byte token `frog` in the
length-4 chain (`0x14006a788 cmp dword ptr [r14], 0x676f7266 / 0x14006a78f je 0x14006e78c`) and the
exact 5-byte token `frogs` in the length-5 chain (`0x14006a1f2`-`0x14006a204`, plural alias, hidden),
both to the same stub `0x14006e78c` -> `call 0x14007ae80`. With no argument it prints the number of
frog villagers. `clear` frees every frog villager record and prints `§7The frogs have gone home.`
Any other first argument is an action word matched by `0x1408e23f0` for each frog villager within
**40.0 blocks** of the player: documented `sit|stand|walk|croak|catch`, plus hidden `idle`
(same as stand), `wander` (same as walk) and `tongue` (same as catch); only words of length 3-6 are
accepted. `catch`/`tongue` additionally needs a firefly record within a squared-distance threshold
17.37 (effective reach ~4.17 blocks) of the frog's mouth. There is **no privilege, gamemode, realm,
mirror or owner gate** in the arm or the handler; the handler only reads the player position and
the frog/firefly NPC vectors, mutates local NPC records and prints local chat text. `/frog` is not
in the two static multiplayer command arrays. `/summon frog ...` is a different command (covered in
`command-1207-summon.md`) even though it fills the same frog-villager vector.

## 1. Existence and exact syntax

- Built-in help table entry 52 (inventory line): `.opencode-findings/command-inventory-1207.md:98`
  `52 /frog [sit|stand|walk|croak|catch|clear]              - frogs near you do that`
  The syntax string is the exact help-table string; the help table at VA `0x141f394b0` is the
  authoritative local command list (`command-inventory-1207.md:40-43`).
- Runtime usage literal (`§c` = the game's colour marker), printed when the action is unknown, when
  no frog is in range, or when a `catch` finds no firefly:
  `.rdata` VA `0x141f37e1a` (file `0x1f35a1a`), length `0x53` (83 bytes), referenced at
  `14007b10e: lea rdx,[rip+0x1ebcd05]` / `14007b115: mov r8d, 0x53` / `14007b11e: call 0x14021c670`:
  `§cUsage: /frog [sit|stand|walk|croak|catch|clear] (catch needs a firefly in reach)`.
  (83 bytes = the whole literal through the closing `)`: the parenthetical IS printed by this call.)
- No-argument form prints a count message (section 6).
- `clear` is the only argument handled directly by the `/frog` handler; every other first argument
  is passed to the per-frog action function.
- `.opencode-findings/command-dispatch-1207.md:86` lists `/frog` among the commands "Not yet
  launched (41)" - this report fills that gap. `docs/COMMANDS.md:149` also lists it as pending:
  `` `/dungeon`, `/fossil`, `/sea`, `/grow`, `/chests`, `/frog`, `/snowman`, `/trader`, ``.

## 2. Dispatch path and the hidden `/frogs` alias

The dispatcher is `0x1400685e0` (general path: strip `/`, tokenise, lowercase the first token,
select a chain by token length via jump table `0x141f1ba3c`). Two separate compares reach the same
stub:

Length-4 chain (`"frog"`), file `0x69b88`:

```
14006a788: cmp dword ptr [r14], 0x676f7266      ; "frog"
14006a78f: je 0x14006e78c
```

Length-5 chain (`"frogs"`), file `0x695f2`:

```
14006a1f2: mov eax, 0x676f7266                  ; "frog"
14006a1f7: xor eax, dword ptr [r14]
14006a1fa: movzx ecx, byte ptr [r14 + 4]
14006a1ff: xor ecx, 0x73                        ; 's'
14006a202: or ecx, eax
14006a204: je 0x14006e78c
```

The `frogs` compare is corroborated by the length-5 chain listing in
`.opencode-findings/command-1207-clear.md:82`:
`night`, `equip`, `spawn`, `smite`, `bonus`, `birds`, `music`, `props`, `frogs`, `chime`, ...`

Stub (`0x14006e78c`, file `0x6db8c`):

```
14006e78c: mov rcx, qword ptr [rsp + 0x38]      ; client
14006e791: mov rdx, r15                          ; remaining tokens
14006e794: mov r8, qword ptr [rsp + 0x40]        ; token count
14006e799: call 0x14007ae80                      ; /frog handler
14006e79e: jmp 0x14006c761
```

`/frogs` is not in the help table - it is a hidden plural alias of `/frog`.

## 3. Handler `0x14007ae80` (function range `0x14007ae80`-`0x14007b22f`)

Structure:

| address | code | meaning |
|---|---|---|
| `0x14007ae96` | `test r8, r8` / `0x14007ae99 je 0x14007afb2` | no arguments -> count message |
| `0x14007aea6` | `cmp r14, 5` / `jne 0x14007aec2` | first argument must be 5 bytes for `clear` |
| `0x14007aeac`-`0x14007aebc` | `mov eax, 0x61656c63` (\"clea\") / `xor [rbx]` / `movzx ecx,[rbx+4]` / `xor ecx,0x72` ('r') / `je 0x14007b138` | exact `clear` |
| `0x14007aed2`-`0x14007aee6` | reads `[client+0xe630]` and `[client+0xe628]` | player position |
| `0x14007aeee` | `lea r12, [rsi + 0xd9b0]` | frog-villager vector base |
| `0x14007aef5` | `mov rax, [rsi + 0xd9c0]` | frog count |
| `0x14007af29` | `call 0x1403ed770` | collect frog indices within 40 blocks |
| `0x14007af9f` | `call 0x1408e23f0` | apply the action to one frog |
| `0x14007afa8`-`0x14007afb0` | `inc r13d` | count successes |
| `0x14007b0af`-`0x14007b0d8` | success format + `call 0x14021c670` | feedback |
| `0x14007b10e`-`0x14007b11e` | usage literal + printer | no success |

The loop applies the action to **every** frog index returned by the range filter (not only the
nearest), and reports how many succeeded. Extra arguments after the first are ignored.

### `clear` path (`0x14007b138`-`0x14007b1e1`)

```
14007b138: mov rdi, qword ptr [rsi + 0xd9b8]     ; frog data ptr
14007b13f: mov rbx, qword ptr [rsi + 0xd9c0]     ; frog count
14007b146: mov qword ptr [rsi + 0xd9c0], 0       ; count = 0
```

For each record (stride `0x250`, `14007b180: add rdi, 0x250`) it frees the heap strings at record
`+0x00/+0x08`, `+0x80/+0x88` and `+0x18/+0x20` (`0x14007b18c`-`0x14007b1dc`), then prints
`§7The frogs have gone home.` (`0x141f37e81`, 28 bytes, `0x14007b156`-`0x14007b179`). The message is
printed whether or not any frog existed. The vector's data buffer itself is not freed here.

## 4. Radius and target selection (`0x1403ed770`)

The filter receives `{vec: client+0xd9b0, pos: &player_pos, start: 0, end: frog_count}`:

```
1403ed787: mov r15, qword ptr [rdx + 0x18]       ; end index
1403ed78b: mov rdi, qword ptr [rdx + 0x10]       ; start index
1403ed7b5: movss xmm6, dword ptr [rip + 0x1b5f35f]  ; -> 0x141f4cb1c = 0x42200000 (40.0)
1403ed7c9: mov r8, qword ptr [r12 + 8]           ; frog data
1403ed7ce: movss xmm0, dword ptr [r8 + rcx]      ; frog z (record +0x194)
...
1403ed7fd: sqrtss xmm0, xmm0
1403ed801: ucomiss xmm6, xmm0
1403ed804: ja 0x1403ed831                        ; include when 40.0 > distance
```

- Frog position fields: `+0x18c` x, `+0x190` y, `+0x194` z (record stride `0x250`).
- Player position: `[client+0xe628]` (x,y) and `[client+0xe630]` (z).
- **Radius = 40.0 blocks**, strict (`40.0 > distance`); constant `0x141f4cb1c` (file `0x1f4a71c`).
- The filter returns a `Vec<usize>` of qualifying indices in ascending index order (it is a
  threshold only, no distance sort).

## 5. Action vocabulary - `0x1408e23f0` (function range `0x1408e23f0`-`0x1408e29ae`)

Length gate:

```
1408e2407: add r9, -3
1408e240b: cmp r9, 3
1408e240f: ja 0x1408e28d1        ; only action words of length 3..6 are accepted
```

Jump table `0x141f80ae8` (4 dwords) indexed by `length-3`:

| len | table target | words matched (exact, lowercase) | result |
|---|---|---|---|
| 3 | `0x1408e2426` | `sit` (`0x1408e2426`-`0x1408e2445`) | pose 2 |
| 4 | `0x1408e2676` | `idle` (hidden) -> `0x1408e27be`; `walk` -> `0x1408e2690` | pose 0 / walk |
| 5 | `0x1408e244a` | `croak` -> `0x1408e2865`; `stand` -> `0x1408e27be`; `catch` -> `0x1408e24d4` | croak / pose 0 / catch |
| 6 | `0x1408e249a` | `wander` (hidden) -> `0x1408e2690`; `tongue` (hidden) -> `0x1408e24d4` | walk / catch |

Documented vocabulary: `sit`, `stand`, `walk`, `croak`, `catch`, `clear`.
Hidden vocabulary proven in code: **`idle`** (alias of stand), **`wander`** (alias of walk),
**`tongue`** (alias of catch).

Record writes per action (frog record stride `0x250`, e.g. `1408e24ed: imul rbx, rdx, 0x250`):

| action | branch | writes |
|---|---|---|
| `sit` | `0x1408e2442 mov r11b,2` -> `0x1408e27c1` | `[rec+0x246]=2`, `[rec+0x1c4]=0`, `[rec+0x1c8]=rand*6+8` |
| `stand` / `idle` | `0x1408e27be xor r11d,r11d` -> `0x1408e27c1` | `[rec+0x246]=0`, same timer writes |
| `walk` / `wander` | `0x1408e2690`-`0x1408e27b9` | random target 2..5 blocks away, `[rec+0x1d4]`=target x,y, `[rec+0x1dc]`=target z, `[rec+0x246]=1`, `[rec+0x1c4]=0.0`, `[rec+0x1c8]=6.0` |
| `croak` | `0x1408e2865`-`0x1408e2890` | `[rec+0x249]=3`, `[rec+0x1f8]=0` |
| `catch` / `tongue` | `0x1408e24d4`-`0x1408e2935` | if a firefly is found: `[rec+0x246]=3`, `[rec+0x1c4]=0`, `[rec+0x204]`=target x,y, `[rec+0x20c]`=target z, `[rec+0x241]=0`, `[rec+0x200]=0`, `[rec+0x247]`=previous pose (2 if sitting else 0), `[rec+0x1d0]=max([rec+0x1c8]-[rec+0x1c4],1.5)` |

The function returns `al=1` when the action was applied and `al=0` on an unknown word, a length
outside 3..6, or a failed `catch` (`0x1408e28d1 xor eax,eax`).

### `catch` firefly scan

The 5th argument is `client+0xd988` (`0x14007af68 lea rdi,[rsi+0xd988]` /
`0x14007af91 mov qword ptr [rsp+0x20], rdi`; the callee reads it at `0x1408e24e1 mov rdi,[rsp+0xb0]`).
Records are `0x48` bytes (`0x1408e25c9 lea rcx,[rdx+rdx*8]` / `0x1408e25cd lea r8,[rax+rcx*8]`):

- position f32 x,y,z at record `+0x00/+0x04/+0x08`;
- byte `+0x44` must be `0` (`0x1408e2608 cmp byte ptr [r9 - 1], 0`);
- byte `+0x45` must not be `1` (`0x1408e260f cmp byte ptr [r9], 1`);
- f32 `+0x40` must be `> 0.6` (`0x1408e2653`, constant `0x141f80ad8 = 0x3f19999a`);
- squared distance from the frog's mouth position must be `< 17.37`
  (`0x1408e2648 ucomiss xmm0, xmm3` / `jbe`, constant `0x141f80ad4 = 0x418af5c3`),
  i.e. effective reach ~`sqrt(17.37)` = 4.17 blocks. The nearest accepted record is kept
  (`0x1408e2658`-`0x1408e2671`).

The usage text itself says `(catch needs a firefly in reach)`, which identifies the vector's
contents as fireflies; the exact Rust type of the `client+0xd988` vector is UNKNOWN.

## 6. Feedback messages

All are local chat prints via `0x14021c670`; the leading non-ASCII marker is written `§x` below and
the raw bytes are quoted.

| when | VA (file) | bytes / text |
|---|---|---|
| no argument | `0x141f37dfd` (`0x1f359fd`) | `03 c2 a7 37 c0 16 20 66 72 6f 67 20 76 69 6c 6c 61 67 65 72 73 20 61 62 6f 75 74 2e` = `<0x03>§7<arg> frog villagers about.` (count of frog villagers, `[client+0xd9c0]`) |
| action applied to N frogs | `0x141f37e6d` (`0x1f35a6d`) | `03 c2 a7 37 c0 05 20 66 72 6f 67 c0 03 20 3a 20 c0 01 2e` = `<0x03>§7<arg> frog<arg> : <arg>.` (N, plural `s` when N != 1, action word) |
| `clear` (always) | `0x141f37e81` (`0x1f35a81`), len `0x1c` | `§7The frogs have gone home.` |
| no frog in range / unknown action / failed catch | `0x141f37e1a` (`0x1f35a1a`), len `0x53` | `§cUsage: /frog [sit|stand|walk|croak|catch|clear] (catch needs a firefly in reach)` |

`<0x03>` is a literal leading byte in the two format strings; its meaning is UNKNOWN (the clear and
usage strings do not have it). There is no success message for `clear` other than the one above, and
no per-frog message.

## 7. Gates (branch addresses)

| check | branch address | condition | effect |
|---|---|---|---|
| command name `frog` | `0x14006a78f` | 4-byte exact match | `je 0x14006e78c` - no gate |
| command alias `frogs` | `0x14006a204` | 5-byte exact match | `je 0x14006e78c` - no gate |
| argument count | `0x14007ae96`/`0x14007ae99` | `r8 == 0` | `je 0x14007afb2` - count message |
| `clear` word | `0x14007aea6`-`0x14007aebc` | len 5 and exact `clear` | `je 0x14007b138` |
| action length | `0x1408e240b`-`0x1408e240f` | `len-3 > 3` | `ja 0x1408e28d1` - fail/usage |
| `catch` firefly found | `0x1408e2895`-`0x1408e2899` | no accepted record | `je 0x1408e28d1` - returns 0 |
| slice bounds | `0x1408e24d8`, `0x1408e2697`, `0x1408e27c5`, `0x1408e2869`, `0x14007b...` | index >= len | Rust panic stubs (`call 0x141e69f6e; ud2`) - not gameplay gates |

No privilege/gamemode/realm/mirror/owner gate exists in this path: the handler and action function
read only `[client+0xe628]`, `[client+0xe630]` (player pos), `[client+0xd9b8]`/`[client+0xd9c0]`
(frog vector data/count), `[client+0xd988]` (firefly vector) and the frog records; there is no read
of the known gate fields `0xeca0`, `0x3790`, `0x3bc0`, `0x8cd8`, `0x5d78`, `0x60f1`, `0x36d8`,
`0x39c8`, `0x5ec8`, `0xee10`/`0xee11` anywhere in `0x14007ae80`-`0x14007b22f` or
`0x1408e23f0`-`0x1408e29ae`.

The arm is reached directly from the length jump table (`0x140069ff2 ja 0x14006b039` then the table
`0x141f1ba3c`), the same path documented gate-free for `/clear`
(`.opencode-findings/command-1207-clear.md:66-71`). Any outer session gate on the dispatcher itself
is not established here - UNKNOWN (same caveat as `/summon`, `command-1207-summon.md:103`).

## 8. Local vs multiplayer routing

- `/frog` is **not** in the two static multiplayer command-name arrays (23 names) documented at
  `command-inventory-1207.md:135-142` (array A `0x2215ef0`, array B `0x2216018`).
- The handler and action function make no network call: callees are the range filter
  `0x1403ed770`, the action function `0x1408e23f0`, the local format/print helpers `0x141e5d5e0` and
  `0x14021c670`, and deallocation `0x1413541b0`. The action function's callees are the RNG/sincos
  helpers `0x141e7eb80`, `0x141e7ee30`, allocator/reserve `0x1413541e0`, `0x1413541a0`,
  `0x1408b2ce0`, and panic `0x141e69f6e`.
- Conclusion: `/frog` is handled entirely client-side and never forwarded as a multiplayer
  command. Whether the local dispatcher runs at all while connected to a multiplayer server is not
  proven - UNKNOWN.

## 9. Different command: `/summon frog`

`/summon frog [x y z] [green|moss|pond]` is a separate command handled by the `/summon` handler
`0x1400651d0` (`command-1207-summon.md:159-168`); it spawns a frog villager into the same
`[client+0xd9b0]` vector (`0x1400673f2 lea rdi,[rsi+0xd9b0]`). `/frog` only acts on existing frog
villagers; it does not spawn any. The generic mob-type `frog` (T1 entry 6) in the mob vector
`[client+0x95a0]` is not touched by `/frog`.

## 10. UNKNOWNs

- Semantics of the frog record fields written here (`+0x246` pose/state, `+0x247`, `+0x249`,
  `+0x1c4`/`+0x1c8` timers, `+0x1d0`, `+0x1d4`, `+0x200`/`+0x204`/`+0x20c` tongue target,
  `+0x241`): only the writes are proven, not how the NPC update/render consumes them.
- Whether `croak` produces sound or animation elsewhere from `[rec+0x249]=3` (the action function
  itself calls no sound function).
- Exact type/owner of the `client+0xd988` vector (0x48-byte records); the usage text says firefly.
- Case sensitivity: all compares are exact lowercase bytes and no lowercasing call exists in the
  `/frog` handler or action function, so `SIT` would not match; whether any upstream layer
  lowercases non-first tokens is not proven (the dispatcher lowercases only the first token,
  `command-1207-clear.md:64-66`).
- The leading `0x03` byte in the two format literals.
- Whether the local dispatcher is invoked in multiplayer chat sessions (static analysis cannot
  decide it).
- Whether clearing frogs affects the persisted save field `frogs` (listed in the PlayerSave fields,
  `.opencode-findings/character-data.md:83`).
- No runtime execution was performed; all effects are inferred from writes.

## Sources

- `.opencode-findings/command-inventory-1207.md` - help entry 52, multiplayer arrays.
- `.opencode-findings/command-dispatch-1207.md` - `/frog` listed as not yet launched.
- `.opencode-findings/command-1207-summon.md` - `/summon frog` (separate command).
- `.opencode-findings/command-1207-clear.md` - dispatcher path, length-5 chain listing (`frogs`).
- `.opencode-findings/character-data.md` - `frogs` in PlayerSave.
- `docs/COMMANDS.md` - pending-command list.

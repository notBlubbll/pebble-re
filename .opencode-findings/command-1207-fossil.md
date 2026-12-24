# `/fossil` - command report, Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`, 40,893,440 bytes).
Read-only static analysis (disassembly of the installed image, existing docs and string
reads). `.text` VA = `0x140000000 + file + 0xC00`; `.rdata` VA = `0x140000000 + file + 0x2400`.
Function boundaries below come from the PE `.pdata` unwind table of the 1207 image.

## Executive summary

`/fossil` exists in 1207 as a purely client-local world-edit command: help entry 47
(`/fossil <spine|ribs|skull|bone> [big|tiny] [out|half|buried]`, "old bones a few blocks
ahead"), matched in the local command dispatcher at VA `0x14006ad46` and handled by
`0x140064430-0x140064efc`. It parses a fossil part (with aliases), an optional size and
an optional burial mode, plus a hidden `[seed]` argument that only the usage string
mentions. It searches a vertical column 9 blocks ahead (3 when `tiny`) along the dominant
look axis, from `floor(py)+4` down to `floor(py)-8`, and stages bone blocks through the
world-edit staging buffer `client+0x88f0` via the fossil generator `0x140db2a70`
(layout builder `0x140dad610`, stager `0x140da90f0`). It then prints
`§7A <size> <kind> (<mode>): <n> bones at <x> <y> <z>.` No privilege, operator,
gamemode, realm, mirror or owner check exists in the dispatch arm or the handler; the
command is not in either multiplayer command-name array, so it is never forwarded to a
server. The exact block materials placed and the internal shape algorithm are UNKNOWN.

## 1. Existence, dispatch and handler

Help entry 47 (built-in help table; string copy at file `0x1f36866` / VA `0x141f38c66`):

> `fossil <spine|ribs|skull|bone> [big|tiny] [out|half|buried]` … `old bones a few blocks ahead`

`docs/COMMANDS.md:149` also lists it among commands not yet individually investigated:

> `/dungeon`, `/fossil`, `/sea`, `/grow`, `/chests`, `/frog`, `/snowman`, `/trader`,

Dispatch compare (dispatcher function `0x1400685e0-0x140073d0d`; file `0x6a146`):

> `14006ad46: b8 66 6f 73 73        mov    $0x73736f66,%eax`
> `14006ad4b: 41 33 06              xor    (%r14),%eax`
> `14006ad4e: 41 0f b7 4e 04        movzwl 0x4(%r14),%ecx`
> `14006ad53: 81 f1 69 6c 00 00     xor    $0x6c69,%ecx`
> `14006ad5b: 0f 84 dd 67 00 00     je     0x14007153e`

i.e. a 6-byte token compare against `"foss"` + `"il"`. The matched arm forwards the client,
the argument vector and the argument count:

> `14007153e: 48 8b 4c 24 38        mov    0x38(%rsp),%rcx`
> `140071543: 4c 89 fa              mov    %r15,%rdx`
> `140071546: 4c 8b 44 24 40        mov    0x40(%rsp),%r8`
> `14007154b: e8 e0 2e ff ff        call   0x140064430`

Handler: `0x140064430-0x140064efc` (`.pdata` entry `('0x140064430','0x140064efc')`).
No other dispatch site for the command exists: the only other `"foss"` byte run in
`.text` is an item/material name matcher (§10).

## 2. Syntax and grammar

Usage string (file `0x1f33fb6` / VA `0x141f363b6`, length `0x4d` = 77, printed by the
handler's usage path):

> `§cUsage: /fossil <spine|ribs|skull|bone> [big|tiny] [out|half|buried] [seed]`

Note the trailing `[seed]`: it is **not** shown in the help entry, only here.

Effective grammar (positional, greedy):

```
/fossil <kind> [size] [mode] [seed]
```

- `<kind>` is required. Missing argument (`test %r8,%r8; je 0x1400644fd`) or an
  unrecognised kind prints the usage line.
- `[size]` and `[mode]` are optional and only recognised in that order. With exactly two
  args (`argc == 2`) the second token is parsed as size only
  (`1400644ee: 49 83 ff 03  cmp $0x3,%r15` … `jb 0x1400645dc` sets mode 0), so
  `/fossil spine buried` yields big/out, not buried.
- `[seed]` is read only from the 4th token (`140064649: 49 83 ff 03  cmp $0x3,%r15;
  je 0x140064678` skips seed parsing when `argc == 3`). Further arguments are not read.

## 3. Vocabulary

### 3.1 Kind - parser `0x140d96f50` (leaf, no `.pdata` entry)

Returns an index in `al` or `0xff` on failure (`140d96f60: b0 ff  mov $0xff,%al`).
Only lengths 4, 5 and 7 are accepted.

| input | result | compare site |
|---|---|---|
| `spine`, `snake`, `whale`, `beast` | 0 = spine | `140d96f6c: b8 73 70 69 6e  mov $0x6e697073,%eax` |
| `skull` | 2 = skull | `140d96fb4: b8 73 6b 75 6c  mov $0x6c756b73,%eax` … `140d96fc9: 0c 02  or $0x2,%al` |
| `serpent`, `ribcage` | 1 = ribs | `140d96fcc: b8 73 65 72 70  mov $0x70726573,%eax` / `140d96fd3: ba 70 65 6e 74  mov $0x746e6570,%edx` |
| `ribs`, `cage` | 1 = ribs | `140d96ffd: 81 39 72 69 62 73  cmpl $0x73626972,(%rcx)` |
| `bone`, `limb`, `claw` | 3 = bone | `140d9700f: 81 39 62 6f 6e 65  cmpl $0x656e6f62,(%rcx)` |

The handler stores the result at `rsp+0x3f` (`1400644a9: 88 44 24 3f  mov %al,0x3f(%rsp)`).

### 3.2 Size - handler `0x1400644b3-0x1400645d3`

| input | result | evidence |
|---|---|---|
| `big`, `large`, anything else of length 3/5 | 0 = big (default) | `14006456c: b9 6c 61 72 67  mov $0x6772616c,%ecx` ("larg") |
| `tiny` | 1 = tiny | `140064562: 81 38 74 69 6e 79  cmpl $0x796e6974,(%rax)` |
| `small` | 1 = tiny | `14006457e: b9 73 6d 61 6c  mov $0x6c616d73,%ecx` ("smal") |

The "big" test at length 3 is a dead compare (result overwritten by
`1400644e9: 31 ff  xor %edi,%edi`), so any 3-byte token means big. The flag is 0 when
the second argument is absent (`1400644a5: 49 83 ff 01  cmp $0x1,%r15; je 0x140064678`).

### 3.3 Mode - handler `0x140064598-0x140064649`, jump table `0x141f1b694`

Length-dispatched (`1400645ae: 48 8d 15 df 70 eb 01  lea ... # 0x141f1b694`,
`1400645bc: ff e1  jmp *%rcx`), 5 entries for token lengths 3..7.

| input | result | evidence |
|---|---|---|
| `out`, `surface` | 0 = out (default) | `1400645e3: b9 73 75 72 66  mov $0x66727573,%ecx` ("surf") |
| `half`, `partial`, `sunk`/`sunken` | 1 = half | `140064637: 81 38 68 61 6c 66  cmpl $0x666c6168,(%rax)` ("half"); `14006463f: 81 38 73 75 6e 6b  cmpl $0x6b6e7573,(%rax)` ("sunk") |
| `under`, `buried` | 2 = buried | `14006460d: b9 75 6e 64 65  mov $0x65646e75,%ecx` ("unde"); `14006461d: b9 62 75 72 69  mov $0x69727562,%ecx` ("buri") |

Unrecognised tokens silently fall back to mode 0 (`140064647: 31 db  xor %ebx,%ebx`).
"partial" is checked at `1400645fd: ba 74 69 61 6c  mov $0x6c616974,%edx` ("ial").
"sunken" matches on its first four bytes (`sunk`), so any 4-byte `sunk…` spelling works.

## 4. Defaults

- kind: none - required; invalid/missing prints usage.
- size: `big` (0).
- mode: `out` (0).
- seed: random (see §5).

The enum values are stored as `size` at `rsp+0xc0`, `mode` at `rsp+0x40`, `kind` at
`rsp+0x3f` and passed to the generator as `rdx=kind`, `r8d=size`, `r9d=mode`.

## 5. Seed

The seed argument is a decimal integer parsed at `0x140064e02-0x140064ecf`:

> `14006465c: 48 83 f9 01           cmp    $0x1,%rcx`
> `140064666: 41 0f b6 00           movzbl (%r8),%eax`
> `14006466a: 83 f8 2b              cmp    $0x2b,%eax`
> `14006466d: 74 09                 je     0x140064678`

A leading `+` is stripped (`140064e09: 3c 2b  cmp $0x2b,%al`). A non-digit, an empty
string, a lone `+`/`-`, or an overflow (`140064e83: 0f 80 ef f7 ff ff  jo 0x140064678`)
all silently fall back to a random seed - a `-` sign is **not** accepted.

Random seed derivation when no valid seed is given (`client` in `rsi`):

> `14006467c: 48 b9 a5 78 6c aa cc  movabs $0x2d358dccaa6c78a5,%rcx`
> `140064686: 48 03 8e 20 ea 00 00  add    0xea20(%rsi),%rcx`
> `14006468d: 48 b8 c9 ac 2e 96 93  movabs $0x8bb84b93962eacc9,%rax`
> `14006469a: 48 f7 e1              mul    %rcx`
> `14006469d: 48 89 8e 20 ea 00 00  mov    %rcx,0xea20(%rsi)`

i.e. it advances the client's PRNG state at `client+0xea20` and uses the mixed output.
The explicit seed is stored to `rsp+0xb8` (`140064e5e: 4c 89 8c 24 b8 00 00 00
mov %r9,0xb8(%rsp)`) and later passed as a stack argument to the generator.

## 6. Where the fossil is placed

Facing comes from the yaw at `client+0xe64c` (`1400646af: f3 0f 10 86 4c e6 00 00
movss 0xe64c(%rsi),%xmm0`, sin/cos via `0x141e7eb80`). The dominant axis is chosen by
comparing |sin| with |cos|:

> `140064773: 45 0f 2e e3           ucomiss %xmm11,%xmm12`
> `140064777: 76 1b                 jbe    0x140064794`
> `140064788: 44 8d 2c 55 ff ff ff  lea    -0x1(,%rdx,2),%r13d`
> `140064794: 41 0f 2e c2           ucomiss %xmm10,%xmm0`
> `1400647a7: 8d 14 55 ff ff ff ff  lea    -0x1(,%rdx,2),%edx`

The horizontal step is `9` blocks for big and `3` for tiny:

> `1400647ae: 40 84 ff              test   %dil,%dil`
> `1400647b1: 41 b8 03 00 00 00     mov    $0x3,%r8d`
> `1400647b7: 41 bc 09 00 00 00     mov    $0x9,%r12d`
> `1400647bd: 45 0f 45 e0           cmovne %r8d,%r12d`
> `1400647c1: 45 0f af ec           imul   %r12d,%r13d`
> `1400647c5: 41 01 c5              add    %eax,%r13d`

The vertical search runs from `floor(py)+4` down to `floor(py)-8`:

> `1400647cf: 8d 5d 04              lea    0x4(%rbp),%ebx`
> `1400647d2: 8d 45 f8              lea    -0x8(%rbp),%eax`

At each candidate y it reads the block through `client+0x88f0`
(`1400647f9: 4c 89 f9  mov %r15,%rcx` with `r15 = lea 0x88f0(%rsi)`, call `0x1402df2b0`)
and accepts the first air cell whose block below is solid
(`14006482d: 89 c1  mov %eax,%ecx; 14006482f: e8 6c 29 2e 00  call 0x1403471a0;
140064834: 80 78 36 00  cmpb $0x0,0x36(%rax); 140064838: 0f 85 80 03 00 00  jne 0x140064bbe`).
If nothing qualifies, it still proceeds with `y = floor(py)-8`
(`140064bba: 8b 5c 24 44  mov 0x44(%rsp),%ebx`), which is how a fossil can end up inside rock.

Resulting target triple is written at `rsp+0xcc/xd0/xd4`
(`140064bbe: 44 89 ac 24 cc 00 00 00  mov %r13d,0xcc(%rsp)`).

## 7. What is generated

Call site (`140064c3e`), target `0x140db2a70-0x140db329b` (`.pdata`):

> `140064c3e: e8 2d de d4 00        call   0x140db2a70`
> `140064c43: 48 89 84 24 e0 00 00  mov    %rax,0xe0(%rsp)`

Generator inputs: `rcx = client+0x88f0` (edit staging), `rdx = kind`, `r8d = size`,
`r9d = mode`, stack args `&target{x,y,z}`, a direction byte and the seed.

Inside the generator:

> `140db2a83: 44 88 4c 24 3f        mov    %r9b,0x3f(%rsp)`   (mode saved)
> `140db2a8b: 48 8b b4 24 50 01 00  mov    0x150(%rsp),%rsi`  (seed)
> `140db2a93: 48 8d 8c 24 b8 00 00  lea    0xb8(%rsp),%rcx`
> `140db2a9e: e8 6d ab ff ff        call   0x140dad610`        (layout builder: kind, size, seed)

The layout builder `0x140dad610` is procedural (SplitMix-style constants
`0x8bb84b93962eacc9`, `0x2d358dccaa6c78a5`, `0x5a6b1b9954d8f14a`, jump table at
`0x141fc4a90`); its exact geometry is UNKNOWN. The mode selects a generation strategy:

> `140db2ed1: 84 db                 test   %bl,%bl`
> `140db2ed3: 0f 84 a9 00 00 00     je     0x140db2f82`   (mode 0 = out)
> `140db2ed9: 83 fb 01              cmp    $0x1,%ebx`
> `140db2edc: 0f 85 a8 00 00 00     jne    0x140db2f8a`   (mode 2 = buried; mode 1 falls through)

The layout is then staged into the edit buffer:

> `140db3164: 4c 8d 84 24 b8 00 00  lea    0xb8(%rsp),%r8`
> `140db316b: 4c 8d 4c 24 48        lea    0x48(%rsp),%r9`
> `140db3171: 48 89 ea              mov    %rbp,%rdx`
> `140db3174: e8 77 5f ff ff        call   0x140da90f0`

The return value is the length of a vector of 12-byte position records
(`140db3179: 48 8b 44 24 70  mov 0x70(%rsp),%rax` = capacity,
`140db317e: 48 8b b4 24 80 00 00  mov 0x80(%rsp),%rsi` = length,
`140db3223: 48 89 f0  mov %rsi,%rax`, `140db3239: c3  ret`). The handler's message
calls that count "bones" (§8), so `n` = number of block positions staged, not a
verified count of distinct fossil bones.

The exact block states/materials written for the bones are UNKNOWN; they are staged
through `client+0x88f0`, the same edit-staging buffer the handler reads blocks from and
that `/fill` also touches (`command-1207-fill.md:221` lists `+0x88f0`). Whether the
staged edits are later uploaded to a server (`edit_blocks`) is UNKNOWN.

## 8. Observable effects and feedback

Only effect found: block edits staged at the computed position (§7) plus one chat line.
Success message template (file `0x1f33f8e` / VA `0x141f3638e`, 39 bytes):

> `\x05§7A \xc0\x01 \xc0\x02 (\xc0\x03): \xc0\n bones at \xc0\x01 \xc0\x01 \xc0\x01.`

(`\xc0` is the client's template argument marker, `§7` the grey colour code; the leading
`\x05` is the length of the first literal piece `"§7A "`, the same convention as e.g.
`\rmaterials of \xc0\x02:` in `command-1207-mats.md:264`.)

Formatting and printing:

> `140064d62: 48 8d 15 25 16 ed 01  lea    0x1ed1625(%rip),%rdx        # 0x141f3638e`
> `140064d76: e8 65 88 df 01        call   0x141e5d5e0`
> `140064d91: e8 da 78 1b 00        call   0x14021c670`

The argument list built at `140064cd2-140064d5a` is, in order: size string, kind string,
mode string, count, x, y, z (size/kind/mode names come from tables `0x141f4970c`,
`0x141f49720`, `0x141f496f8`, `0x141f49708`; e.g. `140064c91: 0f b6 04 08  movzbl
(%rax,%rcx,1),%eax`). The template placeholder bytes are opaque engine ids, so the exact
byte-to-argument mapping is UNKNOWN; the natural reading is:

> `§7A <size> <kind> (<mode>): <n> bones at <x> <y> <z>.`

Usage is the only other message: `§cUsage: /fossil ... [seed]` at `0x141f363b6`, printed
by tail call `14006455d: e9 0e 81 1b 00  jmp 0x14021c670`. No error message exists for a
bad size/mode (they silently default) and none for a bad seed (falls back to random).
The success line is printed unconditionally after the generator call
(no branch between `0x140064c43` and `0x140064d91`), so `0 bones` is printable.

## 9. Routing and gates

No `/fossil`-specific gate exists. The handler and generator touch no privilege,
gamemode, realm, mirror or owner field: the only client fields in the handler region are
`+0xea20` (PRNG), `+0xe64c` (yaw), `+0xe628/+0xe62c/+0xe630` (position) and `+0x88f0`
(staging); `+0x3790`, `+0x3bc0`, `+0x5ec8`, `+0x39c8`, `+0xee10`, `+0xe6e2`, `+0x3768`
have zero occurrences, and the handler contains no reference to the protocol-queue
helper `0x1411a1a70`.

Generic session routing (shared with every local command; reused from
`command-1207-fill.md:227`):

> - **Routing:** the arm is client-local and is the *same* code in both routing paths. If the realm-key Option at `client+0x39c8` is None, the dispatcher jumps straight to the general chain (`0x140068811 -> 0x140069e7e`). If a realm key exists, it first passes the `client+0x5ec8` multiplayer interception, then gates on `client+0xee10 != 0` and `0x1411b0390(client+0x680)`, then a command deny-list `0x1411e3780`

Direct branch evidence:

> `14006880a: 83 be c8 39 00 00 ff  cmpl   $0xffffffff,0x39c8(%rsi)`
> `140068811: 0f 84 67 16 00 00     je     0x140069e7e`

`/fossil` is not in either multiplayer command-name array
(`command-inventory-1207.md:135-138`: `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
and `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`), so it is never forwarded to a
server. The deny-list `0x1411e3780` cannot contain an exact `fossil` match - the only
`"foss"` immediates in the whole image are the dispatcher compare above and an item
matcher (§10) - and it returns allow by default
(`0x1411e3780 b001 mov al,1`, per `command-1207-fill.md:245`). The meanings of
`client+0x39c8`, `+0x5ec8`, `+0xee10` and `0x1411b0390` are documented as UNKNOWN in the
existing reports (`command-1207-fill.md:264`).

## 10. Related but distinct code

- **World-generation fossil placement** (`0x140db3400-0x140db664f`, `.pdata`) reads the
  debug environment variable `PEBBLE_FOSSILS` (string at file `0x1fc8bf0` /
  VA `0x141fcaff0`):

  > `140db3479: 48 8d 15 70 7b 21 01  lea    0x1217b70(%rip),%rdx        # 0x141fcaff0`
  > `140db3488: 41 b8 0e 00 00 00     mov    $0xe,%r8d`
  > `140db348e: e8 0d dc 06 01        call   0x141e210a0`

  When set, that function formats one of two debug lines from templates at
  `0x1fc8c05` (`\x07fossil … buried at … (… bones, deep)\n`) or `0x1fc8c45`
  (`\x07fossil … at … (… bones)\n`):
  `140db4dc2: 48 83 bc 24 50 02 00  cmpq $0xffffffffffffffff,0x250(%rsp)` /
  `140db4dcb: 0f 84 4c 01 00 00     je 0x140db4f1d`. This is world generation, not the
  `/fossil` command path; the command does not reference `PEBBLE_FOSSILS`.
- **Second `"foss"` compare**, VA `0x140f9a91c` in function `0x140f98040-0x140f9ac4d`:
  > `140f9a91b: b9 66 6f 73 73        mov    $0x73736f66,%ecx`
  > `140f9a922: 41 0f b7 4c 24 04     movzwl 0x4(%r12),%ecx`
  > `140f9a930: 0f 84 bc 00 00 00     je     0x140f9a9f2`
  This function matches many item/material words (`pearl`, `living`, `charged`, …);
  it is not the command dispatcher.
- `src/fossils.rs` exists in the module list (`_re/extracted/source_modules.txt:327`,
  `panic_anchors.txt:1540`), and the material catalogue contains a large "Fossil
  limestone"/"Fossil metals" block family (e.g. `_re/extracted/embedded_tables.jsonl`,
  rows `ore-fossilcopper` … `block-bone-clast`).

## 11. UNKNOWNs

- Exact block states / materials placed for each kind, and whether buried/half modes
  differ in material or only in geometry.
- The internal shape algorithm of `0x140dad610` (layout) and `0x140da90f0` (stager); the
  precise geometric meaning of kind, size and mode.
- Whether `n` counts placed blocks, attempted edits or distinct bones (it is the length
  of a 12-byte position-record vector from the stager).
- Whether the staged edits are applied locally and/or uploaded to a server.
- Exact semantics of the template placeholder bytes (`\xc0 NN`) and therefore the exact
  argument-to-placeholder mapping in the success message.
- Whether an empty seed token yields 0 or a random seed (the zero-seed path
  `0x140064ebf` was not proven reachable for a user-supplied argument; empty tokens take
  the random branch at `0x140064656`).
- Semantics of `client+0x39c8`, `+0x5ec8`, `+0xee10` and `0x1411b0390` (inherited from
  earlier reports).
- Whether a prefix-based deny rule in `0x1411e3780` could affect `/fossil` (no exact-name
  rule is possible).

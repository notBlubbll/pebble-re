# `/waterfx` deep dive - Pebble 2026121207

**Target:** `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo-root `Pebble.exe` is the older 2026121206 build; every address below is the 1207 image.

**Method:** read-only static analysis: `pefile` for section/`.pdata` mapping, `capstone` disassembly of
the specific handler/callee ranges only, plus targeted `.rdata` dumps. No Binary Ninja analysis was
started, no client or service was attached to or restarted, and nothing was modified.

**Citation convention:** a PE binary has no line numbers, so citations are exact addresses:
`Pebble.exe:<file offset>` for data bytes and `Pebble.exe:<VA> (VA)` for code, each followed by the
verbatim instruction/bytes. `.text` maps as `VA = 0x140000000 + file_offset + 0xC00`; `.rdata` as
`VA = 0x140000000 + file_offset + 0x2400`. Findings-file citations use `path:line` with a quoted line.

**Prior material:** `.opencode-findings/command-1207-fire-waterfx.md` (paired `/fire` + `/waterfx`
report) and `.opencode-findings/command-1207-fire.md` were read first; this report goes deeper on
`/waterfx` only and reuses their dispatch facts where re-verified.

## Executive summary

`/waterfx` is a hidden local-world command (usage literal `/waterfx <jump|leaves [x y z]>`) handled
entirely client-side by `0x1400629c0` (size `0x11e9`, from `.pdata`). It is reachable only through
the `client+0x39c8 == -1` branch of the big chat dispatcher (`0x14006880a`
`cmp dword ptr [rsi + 0x39c8], -1` / `0x140068811` `je 0x140069e7e`), matched in the length-7 chain
at `0x14006afc8`, and via the undocumented `/wfx` alias (length-3 chain, both jump to
`0x14006cde7` → `0x14006cdea` `call 0x1400629c0`). The handler dispatches purely on `args[0]`
length+bytes: documented `jump` (len 4) and `leaves` (len 6), plus the hidden `pour` (len 4),
`nudge` (len 5), `where` (len 5) and `bubble` (len 6); every other word prints the status line and
does nothing else. There is no persistent toggle: the effects are particle spawns, entity spawns,
block edits and sounds. Runtime state lives in the world (`client+0x88f0`), the particle system
(`client+0x7780`), the entity container (`client+0x70d0`), the audio system (`client+0x6550`) and
the player position (`client+0xe628`/`+0xe638`); the static water-fx definition lives in the global
registry at `0x141e81048`/`0x141e81060`. `/waterfx jump` with coordinates also spawns a `"fish"`
(or `"crab"`) entity through `0x140c28110`; `/waterfx pour` writes block `0xd40` (family `0x35`,
water) or `0xd80` (family `0x36`, lava) into the world and plays `splash_mid` or `lava_pop`.

## 1. Syntax and subcommand set

### 1.1 Usage literal

`Pebble.exe:0x1f33b01` (VA `0x141f35f01`): `/waterfx <jump|leaves [x y z]>` - embedded at the end of
`Pebble.exe:0x1f33ad0` (VA `0x141f35ed0`):
`b'\r\xc2\xa77Water fx: \xc0\x0e shore edges, \xc0/ falls near you. /waterfx <jump|leaves [x y z]>'`.
The code points at the byte before the visible text (`lea rdx, [rip + 0x1ed3306]` at
`Pebble.exe:0x140062bc3 (VA)` resolves to `0x141f35ed0`).

### 1.2 Handler and argument dispatch

Handler entry `Pebble.exe:0x1400629c0 (VA)`: `push r15` ... `mov rsi, rcx` (client),
`Pebble.exe:0x1400629f8 (VA)`: `test r8, r8`; `Pebble.exe:0x1400629fb (VA)`: `je 0x140062b1d`;
`Pebble.exe:0x140062a01 (VA)`: `mov rax, qword ptr [rdx]` (args[0].ptr);
`Pebble.exe:0x140062a04 (VA)`: `mov rcx, qword ptr [rdx + 8]` (args[0].len).

Dispatch is by exact length then exact bytes (no prefix matching):

| args[0] | length check | byte match | branch |
|---|---|---|---|
| `jump` | `0x140062a08` `cmp rcx, 4` / `0x140062a0c` `je 0x140062b05` | `0x140062b05` `cmp dword ptr [rax], 0x706d756a` / `0x140062b0b` `je 0x140062c85` | fish jump |
| `pour` | same len-4 chain | `0x140062b11` `cmp dword ptr [rax], 0x72756f70` / `0x140062b17` `je 0x140062da9` | place water/lava |
| `nudge` | `0x140062a12` `cmp rcx, 5` / `0x140062a16` `je 0x140062aa4` | `0x140062aa4` `mov ecx, 0x6764756e` / `xor ecx, dword ptr [rax]`; `0x140062ab7` `je 0x140062c0a` | move player vector |
| `where` | same len-5 chain | `0x140062abd` `mov ecx, 0x72656877`; `0x140062acd` `jne 0x140062b1d` | spawn static fx |
| `bubble` | `0x140062a1c` `cmp rcx, 6` / `0x140062a20` `jne 0x140062b1d` | `0x140062a26` `mov ecx, 0x62627562` + `0x140062a32` `xor r9d, 0x656c` / `0x140062a3c` `je 0x140062d38` | bubble particles |
| `leaves` | same len-6 chain | `0x140062a42` `mov ecx, 0x7661656c` + `0x140062a4d` `xor eax, 0x7365` / `0x140062a54` `jne 0x140062b1d` | leaf/drip particles |
| anything else | - | - | `0x140062b1d` status print, no error |

So the full subcommand set is `jump`, `leaves`, `pour`, `nudge`, `where`, `bubble`; only `jump` and
`leaves` are documented in the usage literal.

### 1.3 Argument requirements (from the shared parser `0x1403e9930`)

Every coordinate-taking branch builds a slice `args[1..]`, calls `0x1403e9930(out, slice)`, then
checks the parsed float count at `[rsp+0x38]`:

| subcommand | minimum parsed numbers | evidence |
|---|---|---|
| `leaves` | 3 to use given coords, else camera fallback | `0x140062a83` `cmp qword ptr [rsp + 0x38], 2` / `0x140062a89` `jbe 0x140062f33` |
| `jump` | 3 to use given coords, else player position | `0x140062cce` `cmp qword ptr [rsp + 0x38], 2` / `0x140062cd4` `jbe 0x140062ec4` |
| `bubble` | 3 | `0x140062d66` `cmp rax, 2` / `0x140062d6a` `jbe 0x14006373b` (silent exit) |
| `pour` | 3 | `0x140062ddb` `cmp qword ptr [rsp + 0x38], 2` / `0x140062de1` `jbe 0x14006373b` |
| `nudge` | 2 | `0x140062c33` `cmp qword ptr [rsp + 0x38], 1` / `0x140062c39` `jbe 0x14006373b` |
| `where` | none parsed | `0x140062acf` reads only the player position |

Extra numbers beyond those consumed are ignored.

## 2. Dispatch and gate (re-verified)

- Length-7 chain: `Pebble.exe:0x14006afc8 (VA)`: `mov eax, 0x65746177` (`"wate"`);
  `0x14006afcd`: `xor eax, dword ptr [r14]`; `0x14006afd0`: `mov ecx, 0x78667265` (`"erfx"`);
  `0x14006afd5`: `xor ecx, dword ptr [r14 + 3]`; `0x14006afd9`: `or ecx, eax`;
  `0x14006afe8`: `je 0x14006cde7`.
- Target: `Pebble.exe:0x14006cde7 (VA)`: `mov rcx, rsi`; `0x14006cdea`: `call 0x1400629c0`.
- `/wfx` alias (length-3 chain): `.opencode-findings/command-1207-fire-waterfx.md:150`:
  "`0x14006a56a (VA)`: `0f8477280000 je 0x14006cde7`" - the same call site.
- Single caller: `.opencode-findings/command-1207-fire-waterfx.md:157`:
  "`0x1400629c0` has exactly this one caller and no 8-byte pointer in the image."
- The only gate: `Pebble.exe:0x14006880a (VA)`: `cmp dword ptr [rsi + 0x39c8], -1`;
  `Pebble.exe:0x140068811 (VA)`: `je 0x140069e7e`. The `je` branch (handle `== -1`, local world)
  contains the chain above; the fall-through branch handles only the multiplayer command set, so in
  a connected session `/waterfx` ends at `That command is unavailable in this session.`
  (VA `0x141f43762`).
- Inside `0x1400629c0` there is no privilege, mirror, gamemode or realm read: the handler only
  touches the client fields listed in section 5 and the global block/particle registries.

## 3. Subcommand semantics (exact branches)

### 3.1 Status (no args, unknown word)

`0x140062b1d` checks the global registry mutex `0x141e81048`, takes its entry count from
`0x141e81060` (`Pebble.exe:0x140062b2c (VA)`: `mov ebx, dword ptr [rip + 0x1e1e52e]` →
`0x141e81060`), resolves the last entry via `0x1413541f4` and formats the status string at
`0x141f35ed0` (`Pebble.exe:0x140062bc3 (VA)`: `lea rdx, [rip + 0x1ed3306]`) through
`0x141e5d5e0`, then prints it with `Pebble.exe:0x140062be9 (VA)`: `call 0x14021c670` (chat queue).
The two `\xc0` fields in `Water fx: <n> shore edges, <n> falls near you.` are filled from that
registry entry; their exact meaning is UNKNOWN (the same registry backs `where`, section 3.6).

### 3.2 `jump` - fish jump

`0x140062c85`: if `r8 != 1` and `args[1].len == 4` (`0x140062c8b` `cmp qword ptr [rdx + 0x18], 4`)
and `args[1] == "lava"` (`0x140062c96` `cmp dword ptr [rax], 0x6176616c` / `0x140062c9c`
`je 0x140063635`) → lava form (3.2.2). Otherwise parse `args[1..]`:

- With >= 3 numbers: `Pebble.exe:0x140062d08 (VA)`: `movss dword ptr [rsp + 0x48], xmm0` (z) and
  `0x140062d0e`: `movsd qword ptr [rsp + 0x40], xmm1` (x,y); then
  `Pebble.exe:0x140062d19 (VA)`: `lea r8, [rip + 0x1ed3200]` → `0x141f35f20` = `'fish'`;
  `0x140062d20`: `mov r9d, 4`; `0x140062d26`: `call 0x140c28110`; `0x140062d2b`: `movss xmm3, dword ptr [rip + 0x1eb88fd]`
  → `0x141f1b630` = `6.0f`; `0x140062d33`: `jmp 0x140062ee8`.
- Without coordinates: `0x140062ec4` copies the player position `[rsi+0xe628]`/`[rsi+0xe630]` and
  `Pebble.exe:0x140062ee0 (VA)`: `movss xmm3, dword ptr [rip + 0x1eb8744]` → `0x141f1b62c` = `40.0f`.
- Common tail: `Pebble.exe:0x140062ee8 (VA)`: `lea rcx, [rsi + 0x70d0]` (entity container),
  `0x140062eef`: `lea rdx, [rsi + 0x88f0]` (world), `0x140062ef6`: `lea r8, [rsp + 0xa8]` (pos),
  `Pebble.exe:0x140062efe (VA)`: `call 0x140c29010` (spatial scan; returns `al`).
- Message: `Pebble.exe:0x140062f03 (VA)`: `lea rcx, [rip + 0x1ed3036]` → `0x141f35f40`
  `'§7A fish jumps.'` (len `0x10`); `0x140062f0a`: `lea rdx, [rip + 0x1ed3013]` → `0x141f35f24`
  `'§cNo fish near the surface.'` (len `0x1c`); `0x140062f11`: `test al, al`;
  `0x140062f13`: `cmovne rdx, rcx`; `0x140062f22`: `cmovne r8, rax`; `0x140062f29`: `call 0x14021c670`.

`0x140c29010` (`0x140c29010`-`0x140c29174`) is a range query: `rcx` = entity container,
`rdx` = world, `r8` = position pointer, `xmm3` = radius. It iterates candidates from
`0x14039cd50` and calls `0x140c1d9f0(container, world, candidate)` for each
(`Pebble.exe:0x140c290a0 (VA)`: `mov r8, qword ptr [rsi + r12]` ... `0x140c290aa`: `call 0x140c1d9f0`),
returning the OR of the per-candidate results. `0x140c1d9f0` filters 0x68-byte entity records
(`0x140c1da35`: `imul rax, r8, 0x68`; `0x140c1da3b`: `cmp byte ptr [r14 + rax + 4], 2`) and checks the
block under the entity (`0x140c1dad7`: `call 0x140ce60b0`): it accepts block id `0x343f`
(`0x140c1dadf`: `cmp eax, 0x343f`) or block families `0xc2`-`0xc6`
(`0x140c1dae9`: `lea ecx, [rax - 0xc2]` / `0x140c1daef`: `cmp ecx, 5`), then performs 8 more block
lookups around the position and calls `0x1407d2170`/`0x1407fd0a0`
(`Pebble.exe:0x140c1ddb4 (VA)`: `call 0x1407d2170`; `0x140c1ddc0`: `call 0x1407fd0a0`). The exact
world mutation of those two calls is UNKNOWN.

`0x140c28110` (`0x140c28110`-`0x140c287f8`) dispatches on the name string: `r9` (length) must be
4..9 (`0x140c28143`: `add r9, -4`; `0x140c28147`: `cmp r9, 5`; `0x140c2814b`: `ja 0x140c287ae`), then
`0x140c2816f`: `cmp dword ptr [r8], 0x68736966` (`"fish"`) / `0x140c2817e`: `cmp dword ptr [r8], 0x62617263`
(`"crab"`). For `"fish"` it jumps to `0x140c28678`; it scans block positions around the given point
and spawns the named entity. So `/waterfx jump x y z` spawns a `fish` first, then runs the jump scan;
only `fish` and `crab` are valid names.

#### 3.2.1 Lava form `jump lava`

`0x140063635` parses `args[2..]` (`0x140063646`: `mov qword ptr [rsp + 0x50], 2`):
- with >= 3 numbers: position from args and `Pebble.exe:0x140063693 (VA)`:
  `movss xmm3, dword ptr [rip + 0x1eb7f8d]` → `0x141f1b628` = `8.0f`;
- without: `0x14006378f` player position and `Pebble.exe:0x1400637ab (VA)`:
  `movss xmm3, dword ptr [rip + 0x1eb7e71]` → `0x141f1b624` = `32.0f`.
Then `Pebble.exe:0x1400637b3 (VA)`: `lea rcx, [rsi + 0x70d0]`, `0x1400637ba`:
`lea rdx, [rsi + 0x88f0]`, `Pebble.exe:0x1400637c9 (VA)`: `call 0x140c1d430`.
`0x140c1d430` builds a region iterator (`0x140c1d554`: `call 0x140399f30`) around the point with
radius `xmm3` and scans for lava. Result `al == 0` → `0x140063891` prints `0x141f35f50`
`'§cNo open lava near.'`; else it formats `0x141f35f65`
`'(§7A bone fish leaps out of the lava at §1 '` (`0x140063849`: `lea rdx, [rip + 0x1ed2715]`) via
`0x141e5d5e0` and prints it (`0x140063874`: `call 0x14021c670`).

### 3.3 `leaves` - leaf/water-drip particles

`0x140062a5a` parses `args[1..]`. With >= 3 numbers the position is the given xyz
(`0x140062a94`: `movsd xmm8, qword ptr [rax]`; `0x140062a99`: `movss xmm9, dword ptr [rax + 8]`);
otherwise `0x140062f33`: `lea rdx, [rsi + 0xe620]` (camera) → `0x140062f3f`: `call 0x1402dfdb0`
(reads camera fields `+0x38,+0x3c,+0x44,+0x48,+0xbd`), then `sin`/`cos` via `0x141e7eb80`
(`0x140062f61`, `0x140062f89`) with constants `-0.5`, `0.6`, `2.5`, `2.5`, `2.5` and `3.0`
(`0x141f1b5f0`-`0x141f1b608`) to place the point in front of the camera. Both paths meet at
`0x140062fe2`, call the RNG `0x1418f1840` three times, then run 8 iterations of:
block-coordinate hash into the global map (`0x140063040`: `mov r14, qword ptr [rip + 0x1e20cf4]` →
`0x141e83d30`; lookup `0x1410f7b10`), and if a block exists spawn a drip via
`Pebble.exe:0x1400630b4 (VA)`: `call 0x140923fb0` with `rcx = client`, `rdx = &pos`,
`r8 = random bit` (`0x1400630a2`: `shr r9, 0x3f`). `0x140923fb0` itself checks
`0x141e81270`/`0x141e811a0` before spawning (`0x140924008`: `mov eax, dword ptr [rip + 0x155d262]`;
`0x140924016`: `cmp word ptr [rip + 0x155d182], 0`).

### 3.4 `bubble` - bubble particles

`0x140062d38` parses `args[1..]`; requires 3 numbers (`0x140062d6a`: `jbe 0x14006373b`).
`Pebble.exe:0x140062d8a (VA)`: `movss xmm3, dword ptr [rip + 0x1eb887e]` → `0x141f1b610` = `1.4f`;
if exactly 3 numbers `Pebble.exe:0x140062d9c (VA)`: `movss xmm2, dword ptr [rip + 0x1eb8870]` →
`0x141f1b614` = `0.4f`, else `0x1400635b0` reads a 4th number into `xmm2`
(`0x1400635b0`: `movss xmm2, dword ptr [rcx + 0xc]`) and, if >= 5 numbers, a 5th into `xmm3`
(`0x1400635bb`: `movss xmm3, dword ptr [rcx + 0x10]`). Then `0x1400635c0` checks the global block
registry (`0x141e81270`, `0x141e811a0`, `0x141e83138`, `0x141e82eb0`, `0x141e82eb8`), takes the
`word [rax + 0x26]` of block index 54 (`0x1400635f8`: `cmp rcx, 0x36` / `0x1400635fe`:
`add rax, 0xd80`), ORs it with `0x80000000` (`0x14006361a`: `or eax, 0x80000000`) and calls
`Pebble.exe:0x14006362b (VA)`: `call 0x14091fd20` with `rcx = client + 0x7780` (particle system),
`rdx = &pos`. `0x14091fd20` is the particle emitter: it advances an RNG seeded at `[rcx+0x78]`
(`0x14091fd43`: `mov r8, qword ptr [rcx + 0x78]`), reads the particle-limit setting `0x141e81444`
(`0x14091fd97`: `movzx eax, byte ptr [rip + 0x15616a6]`) and allocates entries of `0x640`/`0xaf0`/
`0xfa0` bytes (`0x14091fde0`-`0x14091fdf1`). So `bubble` takes `x y z [s1 s2]`, and the block-state
argument is hard-wired from block 54.

### 3.5 `pour` - place water/lava block + particles + sound

`0x140062da9` parses `args[1..]` (requires 3 numbers), floors the coordinates with `0x141e7ee30`
(`0x140062dfa`, `0x140062e06`, `0x140062e11`) and saturates to `0x7fffffff`
(`0x140062e27`: `mov eax, 0x7fffffff`), storing ints at `[rsp+0x8c..0x94]`
(`0x140062e5e`: `mov dword ptr [rsp + 0x8c], ebp`; `0x140062e65`: `mov dword ptr [rsp + 0x90], r12d`;
`0x140062e6d`: `mov dword ptr [rsp + 0x94], r15d`). Block id:
`Pebble.exe:0x140062e75 (VA)`: `mov r8w, 0xd40`; if a 5th arg exists with length 4 and equals
`"lava"` (`0x140062e97`: `cmp eax, 0x6c617661`), `0x140062eb8`: `add r8d, 0xd40` after
`0x140062eb4`: `shl r8d, 6`, i.e. `0xd40` when the 5th arg is `"lava"` and `0xd80` when it is any
other 4-byte word (the default, no 5th arg, is `0xd40`). Then:
- `Pebble.exe:0x1400636bc (VA)`: `call 0x1407d5c70` with `rcx = client+0x88f0` (world),
  `rdx = &int pos`, `r8w` = block id, `r9b = 1`, stack byte `0` - the block write;
- `0x1400636cc`: `call 0x140d0c310` (world, &pos) - returns `al`; if `al == 2`
  (`0x1400636d9`: `cmp al, 2`) a `0.875f` height offset is added (`0x1400636dd`:
  `movss xmm0, dword ptr [rip + 0x1eb7f37]` → `0x141f1b61c`);
- `Pebble.exe:0x140063726 (VA)`: `call 0x1408d9100` with `rcx = client+0x7780` (particles),
  `rdx = &float pos`, `xmm2`, `xmm3 = 0.5f`, `r9d` = is-lava flag - the splash particles;
- `Pebble.exe:0x140063736 (VA)`: `call 0x140063bb0` (client, &pos) - the sound:
  `0x140063bc2`: `add rcx, 0x88f0` then `0x140063bc9`: `call 0x1402df2b0` (block at pos);
  `0x140063bd1`: `shr ebx, 6` (block family). Family `0x36` → `0x140063c57`:
  `lea rdx, [rip + 0x1ed2354]` → `0x141f35fb2` `'lava_pop'`, `r8d = 8`, played through
  `0x1411c8aa0` (audio at `client+0x6550`, `0x140063c11`: `add rsi, 0x6550`); any other family
  (e.g. `0x35` water) → `0x140063c8f`: `lea rdx, [rip + 0x1ed2225]` → `0x141f35fa8` `'splash_mid'`,
  `r8d = 0xa`.

Note the inversion: block `0xd80` has family `0x36` and gets the `lava_pop` sound, so `0xd80` is
lava and `0xd40` (family `0x35`) is water; yet the `"lava"` keyword selects `0xd40`. Whether this
is a bug or intentional is UNKNOWN.

### 3.6 `where` - spawn the static water fx at the player

`0x140062acf` copies the player position (`0x140062acf`: `mov eax, dword ptr [rsi + 0xe630]`;
`0x140062ad9`: `mov rax, qword ptr [rsi + 0xe628]`), then
`Pebble.exe:0x140062aec (VA)`: `lea rcx, [rip + 0x1ed33d5]` → `0x141f35ec8` (the static descriptor),
`0x140062af3`: `lea rdx, [rsp + 0x40]` (pos), `0x140062af8`: `mov r8, rsi` where
`0x140062ae5`: `add rsi, 0x88f0` (world), and `Pebble.exe:0x140062afb (VA)`: `call 0x140ecc3f0`.
The descriptor at `Pebble.exe:0x1f33ae8` (VA `0x141f35ec8`) is one qword: `0x140353210`
(`Pebble.exe:0x141f35ec8`: `10 32 35 40 01 00 00 00`), a lazily-initialized registry accessor
(`0x140353219`: `cmp qword ptr [rip + 0x1b2de27], 0` → `0x141e81048`; `0x140353236`:
`call 0x1413541f4`; `0x140353271`: `jmp 0x1410f8510`). `0x140ecc3f0` calls it
(`0x140ecc40e`: `call qword ptr [rax]`), then iterates a 16-byte-entry table
(`0x140ecc435`: `mov rdx, qword ptr [rax + 0x10]`; `0x140ecc441`: `mov rcx, qword ptr [rax + 0x18]`;
`0x140ecc445`: `shl rcx, 4`) filtered by `0x14041cda0`, and spawns the entries at the position in
the world. This is the generic particle-fx spawner; `where` prints no chat text.

### 3.7 `nudge` - move the player vector

`0x140062c0a` parses `args[1..]` (needs 2 numbers) and applies the parsed pair to the player:
`Pebble.exe:0x140062c48 (VA)`: `movups xmm1, xmmword ptr [rsi + 0xe628]`;
`0x140062c44`: `movsd xmm0, qword ptr [rax]` (x,y);
`0x140062c55`: `movlhps xmm3, xmm0`; `0x140062c58`: `shufps xmm3, xmm0, 0x12`;
`0x140062c5c`: `addps xmm3, xmm1`; `Pebble.exe:0x140062c64 (VA)`:
`movups xmmword ptr [rsi + 0xe628], xmm3`. With `xmm3 = [x, 0, y, x]` this adds `x` to components
0 and 3 of `client+0xe628` and `y` to component 2. Then `0x140062c5f`:
`movss xmm0, dword ptr [rax + 4]`; `0x140062c6b`: `movsd xmm1, qword ptr [rsi + 0xe638]`;
`0x140062c73`: `unpcklps xmm2, xmm0`; `0x140062c76`: `addps xmm2, xmm1`;
`Pebble.exe:0x140062c79 (VA)`: `movlps qword ptr [rsi + 0xe638], xmm2` - adds `y` to the second
float at `client+0xe638`. The intended component mapping (why `y` lands on component 2) is
UNVERIFIED.

## 4. Which water effect is triggered

There is no `/waterfx on|off` toggle and no stored "water fx" flag: every invocation directly
performs an effect. The effects by subcommand:

| subcommand | effect evidence |
|---|---|
| `jump` | scans entity records and water blocks, spawns fish/crab (`0x140c28110`, `0x140c29010`, `0x140c1d9f0`), prints `§7A fish jumps.` / `§cNo fish near the surface.` |
| `jump lava` | scans lava with `0x140c1d430`, prints `§cNo open lava near.` or the bone-fish line |
| `leaves` | up to 8 drip particles `0x140923fb0` at random offsets around the point |
| `bubble` | bubble particles `0x14091fd20` with radii `1.4`/`0.4` (overridable) |
| `pour` | block write `0x1407d5c70`, splash particles `0x1408d9100`, `splash_mid`/`lava_pop` sound `0x1411c8aa0` |
| `where` | spawns the static fx definition `0x141f35ec8` via `0x140ecc3f0` |
| `nudge` | moves the player position vector |

The static "water fx" definition lives in the global registry `0x141e81048`/`0x141e81060`
(reached by `0x140353210`), the same registry the status line reads.

## 5. Where the state lives

Client-struct offsets touched by the `/waterfx` path (`rsi` = client in `0x1400629c0`):

| offset | use | evidence |
|---|---|---|
| `+0x39c8` | realm/connection gate (dword; `-1` = local) | `0x14006880a`: `cmp dword ptr [rsi + 0x39c8], -1` |
| `+0x6550` | audio system (sound names) | `0x140063c11`: `add rsi, 0x6550` |
| `+0x70d0` | entity container (0x68-byte records at `+0x20`, len `+0x28`) | `0x140062ee8`: `lea rcx, [rsi + 0x70d0]`; `0x140c1da1f`: `mov rdx, qword ptr [rcx + 0x28]` |
| `+0x7780` | particle system (RNG seed at `+0x78`) | `0x14006362b` with `rcx = client+0x7780`; `0x14091fd43`: `mov r8, qword ptr [rcx + 0x78]` |
| `+0x88f0` | world/level (chunk dims `+0xc74`, `+0xc8f`) | `0x140062eef`: `lea rdx, [rsi + 0x88f0]`; `0x1402df2b7`: `cmp byte ptr [rcx + 0xc8f], 0` |
| `+0xe620` | camera/view struct (fields `+0x38..+0x48`, `+0xbd`) | `0x140062f33`: `lea rdx, [rsi + 0xe620]`; `0x1402dfdb0`: `movss xmm0, dword ptr [rdx + 0x48]` |
| `+0xe628` | player position (4 floats; read and written) | `0x140062c48`/`0x140062c64` |
| `+0xe638` | 2 floats (velocity-like; read and written) | `0x140062c6b`/`0x140062c79` |
| `+0xe64c`, `+0xe650` | view angles used by the leaves fallback | `0x140062f44`: `movss xmm0, dword ptr [rsi + 0xe64c]`; `0x140062f4c`: `movss xmm6, dword ptr [rsi + 0xe650]` |

Global state:

| address | use | evidence |
|---|---|---|
| `0x141e81048`/`0x141e81060` | fx-definition registry mutex/count | `0x140062b1d`: `cmp qword ptr [rip + 0x1e1e523], 0`; `0x140062b2c`: `mov ebx, dword ptr [rip + 0x1e1e52e]` |
| `0x141e811a0`, `0x141e81270` | pre-spawn globals checked by particle code | `0x1400635ce`: `cmp word ptr [rip + 0x1e1dbca], 0`; `0x1400635c0`: `mov eax, dword ptr [rip + 0x1e1dcaa]` |
| `0x141e81444` | particle-limit setting | `0x14091fd97`: `movzx eax, byte ptr [rip + 0x15616a6]` |
| `0x141e82eb0`/`0x141e82eb8` | block registry base/count | `0x1400635ea`: `mov rax, qword ptr [rip + 0x1e1f8bf]`; `0x1400635f1`: `mov rcx, qword ptr [rip + 0x1e1f8c0]` |
| `0x141e83138` | block-registry init flag (nonzero → panic path) | `0x1400635dc`: `mov eax, dword ptr [rip + 0x1e1fb56]`; `0x140063aa8`: `lea rcx, [rip + 0x21a29a9]` → `'block registry not initialised'` |
| `0x141e83d30` | map/mutex used by the leaves block lookup | `0x140063040`: `mov r14, qword ptr [rip + 0x1e20cf4]` |

## 6. Hidden arguments and forms

- `/waterfx bubble` (len 6) - not in the usage literal; takes `x y z [s1 s2]`.
- `/waterfx pour` (len 4) - not in the usage literal; takes `x y z [lava]`.
- `/waterfx nudge` (len 5) - not in the usage literal; takes at least 2 numbers.
- `/waterfx where` (len 5) - not in the usage literal; ignores arguments.
- `/waterfx jump lava` - second word `lava` switches to the lava scan.
- `/waterfx jump x y z` also spawns a `fish` entity before scanning; the spawner also accepts
  `crab` (`0x140c2817e`: `cmp dword ptr [r8], 0x62617263`), but no command path in this handler
  passes `crab` (UNKNOWN whether another caller does).
- `/wfx` - undocumented 3-letter alias for the same handler.

## 7. UNKNOWNs and what would resolve them

- **Meaning of `client+0x39c8`**: inferred to be a realm/server connection handle from the `-1`
  compare and the multiplayer-only content of the other dispatcher branch. Resolve by tracing writes
  in the login/join code or by a live test with/without a server.
- **Exact world mutation of `0x1407d2170`/`0x1407fd0a0` in the fish-jump path**: not decompiled.
  Resolve by decompiling them or observing a fish jump.
- **Why `pour ... lava` selects `0xd40` (water family `0x35`) while `0xd80` (family `0x36`) plays
  `lava_pop`**: looks inverted; a bug or an intentional naming quirk. Resolve with a live test.
- **Meaning of the two numbers in the status line** (`Water fx: <n> shore edges, <n> falls near
  you.`): they come from the fx-definition registry entry; not resolved.
- **Exact particle visuals** of `leaves`/`bubble`/`where`: the particle emitters
  (`0x140923fb0`, `0x14091fd20`, `0x140ecc3f0`) were only characterized structurally.
- **Nudge component mapping**: the code adds `x` to components 0 and 3 and `y` to component 2 of
  `client+0xe628`; the intended semantic (why not a plain `(x,y,z)` add) is UNVERIFIED.
- **Case sensitivity**: command words are compared as lowercase bytes; whether the chat layer
  lowercases input first was not proven.

# /particle (`/fx`) - Pebble 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Addresses are `file offset / VA` for the installed 1207 image (repo-root Pebble.exe is the older 2026121206 build).
Method: targeted `rg -a` string search, ranged `llvm-objdump -d` disassembly, small file reads. No Binary Ninja run,
no client attach, no writes outside this file.

## Executive summary

`/particle` exists (help entry 40) and is handled entirely locally by one handler `0x140074420`
(VA `0x140074420`) reached from the dispatcher compare at VA `0x14006a97b`. `/fx` is a proven
2-character alias dispatching to the same handler (VA `0x14006aabd` -> `0x14006c10c`). The real
usage string is wider than the help text: 10 names are accepted, not 6 - the help lists
`poof|dust|hearts|stars|sparks|smoke`, while the binary also accepts `splash`, `lavasplash`,
`bubble`, `drip`, plus hidden singulers/aliases `heart`, `star` and `pop`. An optional `[x y z]`
float triplet is accepted; without exactly three coordinates the effect is placed in front of the
player and probed downward onto the ground. There is no privilege, gamemode, realm or mirror gate
in the dispatcher stub or the handler; the only gates are runtime particle-system globals inside the
emitter functions (and a `bubble`-specific global table access). No network send exists in the
handler - the command is local-only. Each name maps to a distinct local emitter call (table below);
the internal effect enum ids are not resolvable from this level and are marked UNKNOWN.

## 1. Existence and dispatch path

- Help entry 40 (inventory `command-inventory-1207.md:86`):
  `40 /particle <poof|dust|hearts|stars|sparks|smoke>       - show a particle effect in front of you`
  The help-table syntax string `/particle <poof|dust|hearts|stars|sparks|smoke>` is at file
  `0x1F36667` / VA `0x141F38A67` (second copy of the help block is at VA `0x1421589F0` region per the inventory).
- Dispatcher compare, VA `0x14006a97b` (file `0x69D7B`):
  ```
  14006a97b: 48 b8 70 61 72 74 69 63 6c 65       	movabsq	$0x656c636974726170, %rax
  14006a985: 49 39 06                    	cmpq	%rax, (%r14)
  14006a988: 0f 84 7e 17 00 00           	je	0x14006c10c
  ```
- `/fx` alias, VA `0x14006aabd`:
  ```
  14006aabd: 66 41 81 3e 66 78           	cmpw	$0x7866, (%r14)         # imm = 0x7866
  14006aac3: 0f 84 43 16 00 00           	je	0x14006c10c
  ```
- Stub VA `0x14006c10c`: `movq %rsi, %rcx` / `callq 0x140074420` / `jmp 0x14006c761`
  (common dispatcher tail). The handler is `0x140074420`-`0x140074b6f` (ends `retq` at `0x140074b6f`).

## 2. Syntax and argument parsing

Usage literal printed by the handler: VA `0x141f376e1`, length `0x5f` (95) bytes:
`§cUsage: /particle <poof|dust|hearts|stars|sparks|smoke|splash|lavasplash|bubble|drip> [x y z]`
(the two bytes before `c` are the UTF-8 color marker `C2 A7`; hexdump at file `0x1F352D8`:
`C2 A7 63 55 73 61 67 65 3A 20 2F 70 61 72 74 69 63 6C 65 ...`).
Full grammar: `/particle <name> [x y z]` (also `/fx <name> [x y z]`).

Argument handling in `0x140074420`:

- First token = name: `0x1400748c4: 48 8b 4f 08  movq 0x8(%rdi), %rcx` (token length),
  `0x1400748d6: 48 8b 07  movq (%rdi), %rax` (token bytes).
- Optional coordinates: the remaining slice is parsed by `0x1403e9930` (`0x140074532`); the
  coordinate form is used only when exactly 3 values parsed:
  `0x140074537: 48 83 7c 24 78 03  cmpq $0x3, 0x78(%rsp)` / `0x14007453d: 75 19  jne 0x140074558`.
  When taken, `[rsp+0x70]` holds the vector and x/y/z are read at `0x14007453f`-`0x14007454e`
  into `xmm7` (x), `xmm8` (y), `xmm6` (z). With any other count (0, 1, 2, >3) the handler silently
  falls back to the player-relative position - no error message.

## 3. Accepted names (help + hidden)

Length switch: `0x1400748c8: 48 83 c1 fd  addq $-0x3, %rcx` / `0x1400748cc: 48 83 f9 07  cmpq $0x7, %rcx`
/ `0x1400748d0: 0f 87 ff 01 00 00  ja 0x140074ad5`, jump table at VA `0x141f1bb68`
(`0x1400748e0: 48 63 0c 8a  movslq (%rdx,%rcx,4), %rcx` / `0x1400748e7: ff e1  jmpq *%rcx`).
Lengths 7, 8 and 9 all map to the default (usage) arm; only 3, 4, 5, 6 and 10 have names.
All compares are exact bytes, case sensitive, no uppercase handling.

| name | len | compare site | arm | notes |
|---|---|---|---|---|
| `pop` | 3 | `0x1400748e9` (`movzwl (%rax); xorl $0x6f70` + byte2 `xorl $0x70`) | `0x140074902` | hidden; shares sparks arm |
| `drip` | 4 | `0x1400749db` (`cmpl $0x70697264`) | `0x140074bb6` | hidden |
| `poof` | 4 | `0x1400749e7` (`cmpl $0x666f6f70`) | `0x140074c80` | help |
| `dust` | 4 | `0x1400749f3` (`cmpl $0x74737564`) | `0x140074cfd` | help |
| `star` | 4 | `0x1400749ff` (`cmpl $0x72617473`) | `0x140074a0b` | hidden singular |
| `heart` | 5 | `0x140074937` (`movl $0x72616568` + byte4 `xorl $0x74`) | `0x140074b70` | hidden singular |
| `stars` | 5 | `0x14007494d` (`movl $0x72617473` + byte4 `xorl $0x73`) | `0x140074a0b` | help |
| `smoke` | 5 | `0x140074963` (`movl $0x6b6f6d73` + byte4 `xorl $0x65`) | `0x140074979` | help |
| `splash` | 6 | `0x140074a51` (`movl $0x616c7073` + word4 `xorl $0x6873`) | `0x140074bf6` | hidden |
| `bubble` | 6 | `0x140074a6a` (`movl $0x62627562` + word4 `xorl $0x656c`) | `0x140074cb7` | hidden |
| `hearts` | 6 | `0x140074a83` (`movl $0x72616568` + word4 `xorl $0x7374`) | `0x140074b70` | help |
| `sparks` | 6 | `0x140074a9c` (`movl $0x72617073` + word4 `xorl $0x736b`) | `0x140074902` | help |
| `lavasplash` | 10 | `0x140074ab5` (`movabsq $0x616c70736176616c` + word8 `xorq $0x6873`) | `0x140074c3b` | hidden |

Unknown/other name -> default arm `0x140074ad5`, which prints the 95-byte usage above
(`leaq 0x1ec2c05(%rip), %rdx # 0x141f376e1`, `movl $0x5f, %r8d`, `callq 0x14021c670`).

## 4. Name -> effect mapping and spawn site

Each arm calls a distinct local emitter (all calls are into the world/particle code, none into a
network layer). `r8d` is passed as a particle count: the emitters begin with
`testl %r8d,%r8d; je <skip>` (e.g. `0x140927e7f: 45 85 c0  testl %r8d,%r8d` /
`0x140927e82: 0f 84 b8 03 00 00  je 0x140928240`) - 0 means nothing is spawned.

| name | arm | emitter call | parameters set by the arm |
|---|---|---|---|
| `pop`, `sparks` | `0x140074902` | `0x14091cba0` | none explicit (`rcx=client+0x7780`, `rdx=&pos`) |
| `star`, `stars` | `0x140074a0b` | `0x140927e20` | `movl $0x6, %r8d` (`0x140074a41`) |
| `heart`, `hearts` | `0x140074b70` | `0x140929700` | `movl $0x3, %r8d` (`0x140074ba6`) |
| `smoke` | `0x140074979` | `0x140927700` | writes 8-byte literal `fx/smoke` (VA `0x141f35eac`) to `client+0x6cf0` via `0x140e8a9a0`, then `movl $0x8, %r8d`, `movl %eax, %r9d` |
| `poof` | `0x140074c80` | `0x1409243a0` | `xmm2=xmm3=0.9` (float `0x141f1bb40`) |
| `dust` | `0x140074cfd` | `0x140922350` | `movl $0xc, %r8d`, `xmm3=0.4` (`0x141f1bb38`) |
| `drip` | `0x140074bb6` | `0x140921f60` | `y += 1.5` (`0x141f1bb44`) |
| `splash` | `0x140074bf6` | `0x14092a220` | `xmm2=xmm3=1.0` (`0x141f1bb10`), stack flag `[rsp+0x20]=0` (`0x140074c19: c6 44 24 20 00`) |
| `lavasplash` | `0x140074c3b` | `0x14092a220` | `xmm2=xmm3=1.0`, stack flag `[rsp+0x20]=1` (`0x140074c5e: c6 44 24 20 01`) |
| `bubble` | `0x140074cb7` | `0x14091fd20` | passes block-state `movzwl 0x26(%rax); orl $0x80000000` |

`bubble` is special: `0x140074cb7` first tests global `[0x141e81270]` (must be 0),
`[0x141e811a0]` (must be non-zero), then `[0x141e83138]`; it indexes the global table at
`[0x141e82eb0]`/`[0x141e82eb8]` with stride `0xd80` and a `0x36`-entry bound, and panics
(`ud2` at `0x140074d9c`) if the slice is empty. Exact meaning of these globals is UNKNOWN
(they are the same "particles enabled/initialised" statics checked by the other emitters,
plus a bubble-specific table).

## 5. Where the effect is spawned (position)

- Player-relative branch (`0x140074558`-`0x140074681`) reads client fields
  `client+0xe628`, `+0xe62c`, `+0xe630`, `+0xe634`, `+0xe638`, `+0xe63c`, `+0xe64c`, `+0xe650`,
  `+0xe658`, `+0xe65c`, `+0xe664`, `+0xe668` and byte `client+0xe6dd` (a flag that shifts y by
  `1.8 - ...`, constants `0x141f1bb18` = 1.8), computes sin/cos via `0x141e7edf0`/`0x141e7eb80`
  and combines them with constants `2.5` (`0x141f1bb14`) and `-0.8` (`0x141f1bb1c`).
  The exact formula is not fully resolved (UNKNOWN).
- Ground probe (`0x14007468a`-`0x1400748a9`): converts x/y/z to ints, then repeatedly calls the
  world block lookup `0x140d0c310` with y offsets `-1`..`-5` (constants `0x141f1bb24`..`0x141f1bb34`),
  continuing while the returned low byte is `2`:
  `0x140074714: 3c 02  cmpb $0x2, %al` / `0x140074716: 0f 85 8d 01 00 00  jne 0x1400748a9`.
  The final float position is stored at `[rsp+0x30]` (x), `[rsp+0x34]` (y), `[rsp+0x38]` (z)
  (`0x1400748a9: f3 0f 11 7c 24 5c  movss %xmm7, 0x5c(%rsp)` ...). Block-id `2` meaning and the
  exact chosen y are UNKNOWN.
- The coordinate form skips the look-direction math but still goes through the same ground probe.

## 6. Gates

- **Privilege / owner / mirror / realm / gamemode: none found.** The dispatcher compare is a flat
  unconditional chain entry, and the handler/stub read no owner byte `client+0x3790` and no mirror
  byte `client+0x3bc0` (existing gate research: `command-inventory-1207.md:224-236`, e.g.
  `- /tpa` queue helper requires `client+0x3bc0` or inventory `0x1f4`). The handler's only
  client-relative reads are `0xe628`-`0xe668`, `0xe6dd`, `0x6cf0` and `0x7780`.
- **Chat-level context gate (general, not /particle-specific):** a spectator cannot chat
  (`You are spectating, unseen: /gamemode 0 to chat.`, inventory `command-inventory-1207.md:245-246`);
  whether that blocks `/particle` is UNVERIFIED.
- **Runtime particle gates (inside the emitters):** global `[0x141e81270]` must be 0 and
  `[0x141e811a0]` must be non-zero, e.g. stars `0x140927e79`-`0x140927e98`, heart
  `0x14092975f`-`0x14092977b`. If particles are disabled the call is a silent no-op.
- **Count gate:** `testl %r8d,%r8d; je skip` in the emitters (count 0 -> no particles).

## 7. Local vs multiplayer routing

Local only. `/particle` is not in either multiplayer command array (23 names listed at
`command-inventory-1207.md:135-142`), and the handler contains no send/replication call - its
callees are `0x1403e9930` (arg parser), `0x140d0c310` (world block lookup), `0x14021c670` (chat
print), `0x140e8a9a0` (string copy), `0x1413541b0` (dealloc), math helpers
`0x141e7edf0`/`0x141e7eb80`/`0x141e7ee30`, and the emitters `0x14091cba0`, `0x140927e20`,
`0x140929700`, `0x140927700`, `0x1409243a0`, `0x140922350`, `0x140921f60`, `0x14092a220`,
`0x14091fd20`. Whether the spawned particles are replicated to other players is UNKNOWN
(no evidence either way at this level).

## 8. Feedback and observables

- Success: no chat message, no sound - only the particle burst at the computed position.
- Failure (unknown name, or a name of length 7-9): the 95-byte usage message is printed in chat.
- Observable differences: hearts = 3 particles, stars = 6, dust = 12, smoke = 8 with texture
  `fx/smoke`; splash vs lavasplash is the same emitter with a boolean (water vs lava) flag;
  poof uses 0.9 scale, splash 1.0, dust 0.4; drip is raised 1.5 blocks.
- Note: the string `That position is outside the world.` sits right after the particle usage in
  `.rdata` (file `0x1F35363` / VA `0x141f37763`) but is NOT referenced anywhere in the
  `/particle` handler - its owning command is UNKNOWN (likely `/setblock` or another
  coordinate-taking command; not proven).

## 9. UNKNOWNs

- Internal effect enum/id behind each emitter (the mapping proven here is name -> emitter function).
- Exact position formula and the meaning of block id `2` in the ground probe.
- Semantics of the `bubble` globals `0x141e81270`, `0x141e811a0`, `0x141e83138`, `0x141e82eb0/8`.
- Whether particles are replicated to other players / whether spectator chat gating blocks the command.
- Exact parser behavior of `0x1403e9930` for malformed `[x y z]` (only "exactly 3 -> use, else fallback" is proven).
- `r8d` count semantics for the `pop`/`sparks` arm (the arm does not set `r8d` explicitly).

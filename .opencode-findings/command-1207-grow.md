# `/grow [stages]` - Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Read-only static analysis: PE section mapping, targeted capstone disassembly of the
dispatch chain and the `/grow` arm, string/table reads. No Binary Ninja analysis was
started, no client was attached to or restarted, and no binary, save, asset or tracked
file was modified. Addresses are image-base VAs (`0x140000000` base);
`.text` file offset = VA - `0x140000c00`, `.rdata` file offset = VA - `0x140002400`.
The repo-root `Pebble.exe` is the older 2026121206 build and was not used.

## Executive summary

`/grow` is a real, purely client-side command in the 1207 build (help entry 49). Its
only argument is a `stages` byte (default **7** = ripe when absent or unparseable).
The handler scans a **49 x 17 x 49 block box** centred on the player's floored block
position (x and z +/-24, y -8..+8 = 40,817 block queries), and for every block found:
id `0x27` ("crop") is advanced by up to `stages` steps through the world block API
(low 6 bits of the block state = stage, capped at 7), while ids `0x50` and `0x53`
("sapling"-class, per the feedback text) are passed to the larger block-growth routine
`0x1402deb60`. No privilege, gamemode, realm, mirror or owner check exists in the arm;
the command is not in either multiplayer command array and the handler performs no
network call. It always prints one feedback line: `§a<N> crops and saplings grew.`
where `N` counts every matching block, whether or not it changed. `/grow 0` is an odd
edge case: crops are counted but **not** advanced, saplings are still processed.
Exact block names for ids `0x27/0x50/0x53` and the net world effect of the sapling
routine are UNKNOWN.

## 1. Existence and registration

- Help table entry 49. Descriptor rows at file `0x1f376d0` (VA `0x141f39ad0`):
  syntax row `(ptr=0x141f38d16, len=14)` = `/grow [stages]`; description row at
  `0x1f376e0` `(ptr=0x141f38d24, len=37)` = `crops nearby grow (ripe if no number)`.
  Neighbouring entries decode as entry 48 `/sea <crab|jelly|school|fish>` and entry 50
  `/chests [2x1|3x1|2x2|3x2 on|off]`, confirming the `entry*32` row indexing.
- Cross-check from the inventory: `.opencode-findings/command-inventory-1207.md:95` -
  `49 /grow [stages]` ... `crops nearby grow (ripe if no number)`.
- It was still listed as pending at `docs/COMMANDS.md:149`:
  `` `/dungeon`, `/fossil`, `/sea`, `/grow`, `/chests`, `/frog`, `/snowman`, `/trader`, ``
- Command-name match in the local dispatcher, `Pebble.exe(1207) @ 0x14006a843`
  (file offset `0x69c43`):
  `14006a843: 41813e67726f77  cmp dword ptr [r14], 0x776f7267` ("grow")
  `14006a84a: 0f84787a0000    je 0x1400722c8`
  This is the only `grow` command compare in `.text` (whole-file byte scan found the
  single `.text` occurrence at file `0x69c46`), i.e. no alias and no second arm.

## 2. Syntax and argument parsing

- The arm starts at `0x1400722c8`. `[rsp+0x40]` is the number of arguments after the
  command word; extra tokens beyond the first are ignored.
- No argument:
  `1400722c8: 48837c244000  cmp qword ptr [rsp + 0x40], 0`
  `1400722ce: 0f84c3050000  je 0x140072897`
  `140072897: b007          mov al, 7`
  `140072899: 89442448      mov dword ptr [rsp + 0x48], eax`
- With an argument, `tokens[1]` (ptr/len at `[rax+0x10]`/`[rax+0x18]`) is parsed by
  `0x140028540`, a u8 decimal parser with overflow checks and an optional sign that is
  rejected (returns the default on `+`/`-`, on non-digits and on >255):
  `1400722e1: e85a62fbff    call 0x140028540`
  `1400722eb: b807000000    mov eax, 7`
  `1400722f0: 0f45c1        cmovne eax, ecx`   (Some -> low byte of parsed value)
- Parse failure is silent: the value falls back to 7. There is **no usage message** -
  no `Usage: /grow` literal exists in `.rdata` (the only `/grow` strings are the two
  help-table strings).
- The input line is ASCII-lowercased before dispatch (shared parser, documented in
  `.opencode-findings/command-1207-crystal.md`); digits are unaffected.

## 3. Search volume and scan

- Origin: player position floats at `client+0xe628/e62c/e630`, floored to ints:
  `1400728a2: f30f108628e60000  movss xmm0, dword ptr [rsi + 0xe628]`
  `1400728d6: f3450f2cf0        cvttss2si r14d, xmm8`          (x -> r14d)
  `14007290a: 48898c2480020000  mov qword ptr [rsp + 0x280], rcx`  (y)
  `140072922: 898c2490010000    mov dword ptr [rsp + 0x190], ecx`  (z)
- y offsets -8..+8 (17 layers):
  `14007293b: b8f8ffffff      mov eax, 0xfffffff8`
  `14007295b: 83f809          cmp eax, 9`
  `14007295e: 0f8460010000    je 0x140072ac4`
- x and z offsets -24..+24 (49 each):
  `1400729a9: 41bde8ffffff    mov r13d, 0xffffffe8`
  `1400729d0: 4183fd19        cmp r13d, 0x19`
  (`[rsp+0x58]` is the z counter, `r13d` the x counter in the stages!=0 branch;
  `esi`/`r12d` in the stages==0 branch, same ranges.)
- Per position, a world block query and id extraction:
  `1400729f7: e8b4c82600      call 0x1402df2b0`
  `1400729ff: c1e906          shr ecx, 6`      (block id = state >> 6)
- Total: 17 x 49 x 49 = **40,817** positions per invocation, scanned synchronously in
  the command handler. No early exit, no distance/line-of-sight test beyond the box.

## 4. What is applied to each matching block

Three ids are tested: `0x27`, `0x50`, `0x53` (8-bit compares against the 16-bit id).

### 4.1 Crop id `0x27` (stages != 0)
`140072a0d: 83f927          cmp ecx, 0x27`
`140072a10: 75bb            jne 0x1400729cd`
Loop (`stages` iterations, re-querying the state each time):
`140072a12: 8b442448        mov eax, dword ptr [rsp + 0x48]`
`140072a1e: e88dc82600      call 0x1402df2b0`
`140072a2e: e83de21f00      call 0x140270c70`
`140072a33: 40fece          dec sil`
`140072a36: 75e0            jne 0x140072a18`
The helper `0x140270c70` grows exactly one stage:
`140270c86: 4189c4 ... and r13b, 0x3f`   (stage = low 6 bits)
`140270c8a: 4180fd06        cmp r13b, 6` / `140270c8e: 77... ja` (stage 7 = no-op)
`140270d85: 81e7c0ffffff    and edi, 0xffffffc0`  (clear stage bits)
`140270d88: 41fec5          inc r13b`
`140270da0: e8cbcffdff      call 0x1407d5c70`  (world set-block)
It also queries the block below (`140270cab: ffce dec r14d`, `140270cc4: call 0x1402df2b0`)
and does registry lookups (`0x14015dea0`, `0x140fe1ae0`); no conditional branch on
those results was observed, so their purpose is not established.
Net effect: stage increases by 1 per call up to 7, so `/grow N` advances a crop by
`min(N, 7 - stage)`.

### 4.2 Sapling-class ids `0x50` and `0x53`
`140072a08: 83f950          cmp ecx, 0x50` / `140072a0b: 74a4 je 0x1400729b1`
`140072a02: 6683f953        cmp cx, 0x53` / `140072a06: 74a9 je 0x1400729b1`
`1400729b1: ...`
`140072a6c: 41b101          mov r9b, 1`
`140072a6f: e8ecc02600      call 0x1402deb60`  (client, pos, state, 1)
Inside `0x1402deb60` these two ids are special-cased again:
`1402dedbd: 6683f850        cmp ax, 0x50` / `1402dedc1: 74... je`
`1402dedc3: 83f853          cmp eax, 0x53` / `1402dedc6: 75... jne`
then a table at `1402dee05: 488d05c4581c0a lea rax, [rip + 0x1c658c4]`, calls to
`0x14094b720`, `0x140948c60`, `0x14094e0e0`, and a possible set-block at
`1402ded42: e8296f4f00      call 0x1407d5c70`.
The exact blocks/tree produced are **UNKNOWN**.

### 4.3 `/grow 0` (stages == 0) - edge case
`140072975: 807c244800      cmp byte ptr [rsp + 0x48], 0`
`14007297a: 0f84ba000000    je 0x140072a3a`
In this branch crop `0x27` is only **counted**, not advanced:
`140072ab2: 6683f927        cmp cx, 0x27` / `140072ab6: 74bc je 0x140072a74` (inc ebp)
while `0x50`/`0x53` still go through `0x1402deb60`. The message still claims growth.
Whether this asymmetry is intentional is UNKNOWN.

## 5. Local vs multiplayer routing

- `grow` is **not** in either static multiplayer command array (Array A
  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`,
  Array B `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`; see
  `.opencode-findings/command-inventory-1207.md:135-142`).
- After the leading `/` is removed, the client dispatches on command length through the
  static jump table at `0x141f1ba3c`; entry for length 4 is at `0x141f1ba48`
  (delta `0xfe14ec58`) and targets `0x14006a694`, the local 4-char chain that contains
  the `grow` compare.
- Calls reachable from the grow arm are all local: `0x140028540` (u8 parser),
  `0x141e7ee30` (float floor), `0x1402df2b0` (world block query), `0x140270c70`
  (crop stage helper), `0x1402deb60` (sapling routine), `0x1407d5c70` (world set-block),
  `0x141e5d5e0` (format), `0x14021c670` (local chat printer). No network send.
- Whether the resulting block edits are replicated to a realm server by the world-edit
  layer is **UNKNOWN**; `docs/ITEMS.md:331` notes only that
  `` The `edit_blocks` client message carries `edits` (`PROTOCOL.md:95`) ``.

## 6. Gates

- Inside the arm: **none**. It reads only the player position (`client+0xe628..e630`);
  there is no gamemode read (`client+0xe510`), no realm/mirror/owner check
  (`0x3bc0`, `0x3790`, realm key), no privilege check. The only branches are the
  stages==0 split and the block-id tests.
- Shared dispatcher gates on the way in are the same as for every local command
  (documented for `/heal` at `docs/COMMANDS.md:50`: outer session gates
  `0x140068f34/0x140068f41`, deny-list `0x1411e3780`, allowed by default):
  `140068f34: 8038...         cmp byte ptr [rax + 0xee10], 0`
  `140068f3b: 0f84...         je 0x14006943a`
  `140068f41: ...             mov rcx, qword ptr [rsp + 0x1a0]`
  `140068f49: e8...           call 0x1411b0390`
  `140068f4e: 84c0            test al, al`
  `140068f50: 0f84...         je 0x14006943a`
  These select the realm/server command branch versus the shared local dispatch; no
  `/grow`-specific gate is attached to them (not independently re-derived here).

## 7. Observable effects

- World block writes through `0x1407d5c70` for crops (one write per advanced stage) and
  for the sapling routine (direct write at `0x1402ded42`, plus structure calls).
- One chat line per invocation (see section 8), even when nothing matched
  (`§a0 crops and saplings grew.`).
- A synchronous 40,817-position world scan per invocation. Any frame hitch is
  **UNKNOWN** (not measured).

## 8. Feedback message

Template at VA `0x141f36c0b` (file `0x1f3480b`):
`140072ae3: 488d152141ec01  lea rdx, [rip + 0x1ec4121]`
bytes: `03 C2 A7 61 C0 19 20 63 72 6F 70 73 20 61 6E 64 20 73 61 70 6C 69 6E 67 73 ...`
= marker+`§a`, placeholder marker `C0 19`, then ` crops and saplings grew.`
Rendered: `§a<N> crops and saplings grew.` with N = count (`[rsp+0x290]`, incremented at
`1400729c4`/`140072a74`). Formatted at `140072afa: e8e1aade01 call 0x141e5d5e0` and
printed at `140072b1f: e84c9b1a00 call 0x14021c670`. The exact placeholder encoding
(`C0 19`) is UNKNOWN; the surrounding literal text and the green color are exact.

## 9. UNKNOWNs

- Block names/registry entries for ids `0x27`, `0x50`, `0x53` (the message groups them
  as "crops and saplings"; the id->name mapping was not established).
- Net world effect of the sapling routine `0x1402deb60` (tree/structure or single block).
- Intended semantics of `/grow 0` (crops counted but not grown).
- Purpose of the helper's block-below query and registry lookups.
- Whether block edits are replicated in multiplayer, and any frame-time impact.
- Exact placeholder encoding in the feedback template.

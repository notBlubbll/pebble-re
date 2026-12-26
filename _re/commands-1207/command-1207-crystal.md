# `/crystal <heart|mana> [x y z]` - Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Read-only static analysis: PE section mapping, string/offset inspection, targeted
`objdump -d` around addresses found by RIP-relative xref scanning. No Binary Ninja
analysis was started, nothing was attached to or restarted, and no binary, save, asset
or tracked file was modified. Addresses are image-base VAs (`0x140000000` base);
`.text` file offset = VA - `0x140000c00`, `.rdata` file offset = VA - `0x140002400`.

## Executive summary

`/crystal` is a real, purely client-side command in the 1207 build: help entry 34,
matched as the 7-character token `crystal` in the giant chat-command dispatcher
(`0x14006ae0f`-`0x14006ae22`, handler at `0x14006c5ed`). Its only argument is a kind
(`heart`, `hearts`, `mana`, or the undocumented alias `star`), followed by optional
`x y z`; coordinates are only honoured when **exactly three** tokens follow the kind,
and `~`/`^` are accepted by the shared coordinate parser. The handler then scans
downward from the requested (or player) position for the first air cell with a
placeable support and writes a crystal block (`0x1300 | variant<<2 | random_bit`,
variant table `heart=6`, `mana=7`) into the local world through the generic block
placement routine `0x1407d5c70`. No privilege, gamemode, realm, mirror or owner check
exists in the arm - the only failure feedback is the usage line for a bad kind. The
exact block-registry identity of index 76 and whether a live realm server accepts the
edit are UNKNOWN.

## 1. Existence and registration

- Help table entry 34: descriptor row 68 of the static help table is at file
  `0x1f374f0` and is `(ptr=0x141f3887f, len=29)` followed by the description row
  `(ptr=0x141f3889c, len=68)`. The string at `0x141f3887f` is verbatim
  `/crystal <heart|mana> [x y z]` and the description is
  `grow a heart or mana crystal on the floor in front of you (or there)`.
  Cross-check from the inventory: `.opencode-findings/command-inventory-1207.md:80`
  `34 /crystal <heart|mana> [x y z] - grow a heart or mana crystal on the floor in front of you (or there)`.
- Usage literal: `Pebble.exe(1207) @ 0x141f37421` (file `0x1f35021`) starts the
  `&str` `§cUsage: /crystal <heart|mana> [x y z]` (39 = `0x27` bytes, loaded as the
  length in `r15d`):
  `14006c5f2: mov $0x27,%r15d`
  `14006c5f8: lea 0x1ecae22(%rip),%r12 # 0x141f37421`
- Command-name match (7-char chain, overlapping 4-byte compares):
  `14006ae0f: mov $0x73797263,%eax` ("crys")
  `14006ae14: xor (%r14),%eax`
  `14006ae17: mov $0x6c617473,%ecx` ("stal")
  `14006ae1c: xor 0x3(%r14),%ecx`
  `14006ae22: je 0x14006c5ed`
  (`0x73797263` = `c r y s`, `0x6c617473` = `s t a l`; the compare at +3 overlaps,
  so the token must be exactly `crystal`.)

## 2. Syntax and argument parsing

Dispatch prologue (all in the arm starting `0x14006c5ed`):

- No argument at all -> usage. `rbp` is the token count from the chat parser
  (including the command itself):
  `14006c5ff: lea -0x1(%rbp),%rax`
  `14006c603: test %rax,%rax`
  `14006c60b: je 0x14006d741`   (usage)
- First argument is `tokens[1]` at `rdi+0x10` (ptr) / `rdi+0x18` (len):
  `14006c611: mov 0x10(%rdi),%rax`
  `14006c615: mov 0x18(%rdi),%rcx`
  `14006c619: cmp $0x4,%rcx`  -> `0x14006d72c`
  `14006c623: cmp $0x6,%rcx`  -> `0x14006d714`
  `14006c62d: cmp $0x5,%rcx`  -> compare `heart`, else usage
  `14006c631: jne 0x14006d741`
  `14006c637: mov $0x72616568,%ecx` ("hear")
  `14006c642: xor $0x74,%eax`       ('t')
- Accepted kind spellings:
  - `heart` (len 5, `0x14006c637`-`0x14006c645`) -> kind `esi=0`
  - `hearts` (len 6): `14006d71b: movzwl 0x4(%rax),%eax` / `14006d71f: xor $0x7374,%eax` ("ts")
    -> `14006d728: xor %esi,%esi`
  - `mana` (len 4): `14006d72c: mov $0x1,%esi` / `14006d731: cmpl $0x616e616d,(%rax)`
    -> `0x14006d794`
  - `star` (len 4, undocumented alias for mana): `14006d739: cmpl $0x72617473,(%rax)`
    -> `0x14006d794`
  - Anything else -> usage: `14006d741` calls `0x14021c670` (chat print) with the
    usage `&str`, then returns to the common epilogue.
- Optional coordinates (only exactly three extra tokens are honoured):
  `14006d794: lea -0x1(%rbp),%rax`
  `14006d798: cmp $0x3,%rax`
  `14006d79c: jbe 0x14006d7ea`
  With 1-3 arguments total after `crystal` (i.e. `nargs-1 <= 3`) the command silently
  uses the player's own position; with 4 or more it parses `tokens[2..]`:
  `14006d7a7: add $0x20,%r8` (tokens[2])
  `14006d7b8: mov %rbp,%r9`
  `14006d7bb: call 0x140077a40`
  `14006d7c8: jne 0x14006d7ea`   (parse failure -> silently player position)
  The parser (`0x140077a40`) requires at least 3 tokens
  (`140077a77: cmp $0x3,%r9` / `140077a7b: jb 0x140077d7f`), accepts `~`
  (relative to the player, `0x140077c49`) and `^` (relative to a local frame,
  `0x140077a9b`-`0x140077ad6`), and ignores tokens beyond the third.
- Player-position fallback: `14006d7ef: lea 0xe620(%rax),%rdx` then
  `14006d7fe: call 0x140028d40` (reads the player position from `client+0xe620`).
- The whole input line is ASCII-lowercased before dispatch (SIMD lowercase loop at
  `0x140068940`-`0x140068999`, `paddb` with a `0x20` bias), so `/CRYSTAL HEART`
  matches too. The leading `/` is stripped before the local chain
  (`140069e83: cmpb $0x2f,(%rax)` and `140069f46: lea 0x1(%rcx),%rdx`).

## 3. Local vs multiplayer routing

- The command is **not** in either static multiplayer/server command array:
  - Array A at file `0x2215ef0`: `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
  - Array B at file `0x2216018`: `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`
  Neither contains `crystal`.
- The match at `0x14006ae22` jumps into the client-local handler, which performs no
  network call. Calls in the reachable arm are only: `0x140077a40` (coordinate
  parser), `0x140028d40` (player position), `0x141e7ee30` (float floor),
  `0x1402df2b0` (world block query), `0x1410da0b0` (placement-validity check),
  `0x1407d5c70` (world block placement), `0x140003650` (client RNG) and
  `0x14021c670` (chat print for the usage line).
- The unknown-command fallback in this chain prints
  `§cUnknown command: /<cmd>. Try /help.` (string at `0x141f3753d`, branch
  `0x14006b039`), i.e. unrecognised commands are answered locally, not forwarded.
- Existing doc evidence: `docs/CHAT_RESEARCH.md:16-21` - "The same executable and
  protocol version connected to the local server but sent untagged `chat` instead.
  ... The tested client intercepted slash commands locally; server-side `/global`,
  `/world` and `/friends` are not established workarounds for that client."

## 4. Gates

No gate was found for `/crystal`. The reachable arm
(`0x14006c5ed`-`0x14006dbae`, plus the shared usage/cleanup blocks
`0x14006d741`-`0x14006d78f` and `0x14006c761`) accesses only three client fields:

- `client+0xe620` player position: `14006d7ef: lea 0xe620(%rax),%rdx`
- `client+0x88f0` world: `14006d89a: lea 0x88f0(%rax),%rdi`
- `client+0xea20` RNG state: `14006db63: add $0xea20,%rcx`

For comparison, the same dispatcher function contains commands that do check the
known capability bytes - `client+0x3bc0` (mirror) at `14006a08c: cmpb $0x0,0x3bc0(%rsi)`
and `1400698e5: cmpb $0x0,0x3bc0(%rcx)`, and `client+0x3790` (owner/test) at
`140069999: cmpb $0x0,0x3790(%rcx)` - but none of those addresses are reachable from
the crystal arm, and the arm touches neither offset.

- Privilege/operator: none (no op/owner byte read).
- Gamemode/creative: none (no gamemode field read; help text does not mention creative).
- Realm: none in the handler.
- Mirror: none.
- Other: the only validation is argument validation (bad kind -> usage) and the
  world-level placement constraints inside `0x1407d5c70` (bounds and block properties).
  Out-of-bounds or unplaceable targets fail silently - the placement return value is
  ignored (`14006dba4: call 0x1407d5c70` is followed directly by
  `14006dba9: jmp 0x14006c761`).

## 5. Observable effects

After flooring the coordinates (`0x14006d83a`-`0x14006d87b`: `cvttss2si` with
saturation to `0x7fffffff` and NaN -> 0), the handler searches downward for a spot:

- It queries `(x, y, z)` first: `14006d8ac: call 0x1402df2b0`
  `14006d8b5: test %ax,%ax` / `14006d8b8: jne 0x14006d8f2` (occupied -> try y-1).
- For an air cell it checks the block below via the placement-validity helper and
  places on success: `14006d8e5: call 0x1410da0b0` / `14006d8ec: jne 0x14006db5e`.
- The same check repeats for `y-1` ... `y-7`; after `y-8` the code stores the last
  candidate and falls through to placement unconditionally:
  `14006db57: mov %ebx,0x278(%rsp)`.
- Placement call and block id:
  `14006db6f: call 0x140003650`  (xorshift-style RNG on `client+0xea20`)
  `14006db74: and $0x1,%al`
  `14006db7d: movzbl (%rsi,%rcx,1),%ecx`  (kind table at `0x141faafd6`: bytes `06 07 ...`)
  `14006db81: shl $0x2,%cl`
  `14006db84: or %al,%cl`
  `14006db8a: or $0x1300,%r8d`
  `14006dba4: call 0x1407d5c70`
  So the written block id is `0x1300 | (table[kind] << 2) | random_bit`:
  heart -> `0x1318`/`0x1319`, mana -> `0x131c`/`0x131d` (block-registry index
  `id >> 6` = 76, low 6 bits = appearance/growth variant; the random bit is drawn
  from the client RNG).
- No success message is printed. The only chat feedback is the usage line on an
  invalid kind (`§cUsage: /crystal <heart|mana> [x y z]`).

## 6. Unknowns

- **Block identity**: what block-registry index 76 (variants 0x18/0x1c) is called and
  whether the low bit really is growth orientation. Resolve by dumping the block
  registry table in the 1207 image (name list at the registry's index order).
- **Live-realm behaviour**: whether a server-backed realm accepts/echoes the local
  block edit, or whether the client edit is purely local (desync). The handler has no
  realm gate and no network call; what happens on the wire is not established.
  Resolve with a controlled two-client test on a disposable realm.
- **Exact helper semantics**: `0x1402df2b0` (world block query) and `0x1410da0b0`
  (placement validity) were classified from their arguments and branches, not from
  symbol names. Resolve with a fuller decompilation of those two functions.
- **`^` frame meaning** in `0x140077a40` (local vs camera frame) - shared parser, not
  specific to `/crystal`.

## 7. Method notes

- Function bounds from `.pdata`: the dispatcher containing the arm is
  RVA `0x685e0`-`0x73d0d` (VA `0x1400685e0`-`0x140073d0d`).
- Arm address found by scanning `.text` for RIP-relative `disp32` values resolving
  to the usage-string VA `0x141f37421` (hit at file `0x6b9fb`, next instruction
  `0x14006c5ff`), then disassembling around it with `objdump`.

# /trader - Pebble 2026121207 (help entry 54)

Target (read only): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`. Method: targeted capstone
disassembly and PE section reads of the installed 1207 image, cross-checked against
`_re/commands-1207/*.md` and `docs/`. No Binary Ninja analysis was started; nothing was
run or attached to.

## 1. Executive summary

`/trader` exists in 2026121207 as help entry 54 and as a local dispatcher branch at
`0x14006cbc5`, reached from **two** command-name matches: `/trader` (length 6,
`0x14006abb7`) and an undocumented plural alias `/traders` (length 7, `0x14006ae57`).
The only accepted subcommands are `clear`, `visit` and `find`; no-argument input **and any
unrecognised argument** print the goblin-trader count instead of a usage error.
`clear` despawns every goblin trader NPC in the local vector; `visit` spawns one near the
player on safe ground (fails if a live one already exists or no ground is found); `find`
selects the nearest trader by distance, teleports the player ~2.6 blocks from it and prints
its coordinates. The branch reads **no** privilege/gamemode/realm/mirror/owner field and
contains **no** network send: all effects are local client state plus local chat.

## 2. Existence and help entry

- `_re/commands-1207/command-inventory-1207.md:100`:
  `54 /trader [clear | visit | find]                        - goblin traders: how many, send them off, have a traveller come by, or go to the nearest`
- The help string itself is at `Pebble.exe@0x141f38e63` (duplicated in the second string
  blob at `0x142158392`):
  `.../snowmen near you do that/trader [clear | visit | find]goblin traders: how many, send them off, have a traveller come by, or go to the nearest/fireflies...`
- This is the only `/trader` help entry: a whole-image search for `/trader` finds only
  `0x141f38e62` (this entry), `0x141f3ba1b` (a feedback string, see section 7) and the
  duplicate blob `0x142158392`.

## 3. Syntax and subcommands

| form | dispatch evidence | effect |
|---|---|---|
| `/trader` (0 args) | `0x14006cbc5 cmp qword ptr [rsp + 0x40], 0` + `0x14006cbcb je 0x14006e417` | prints trader count |
| `/trader clear` | len 5; `0x14006cbf0 mov ecx, 0x61656c63` / `0x14006cbfb xor edx, 0x72` / `0x14006cc00 je 0x14006eb90` | despawns all traders + message |
| `/trader visit` | len 5; `0x14006cc06 mov ecx, 0x69736976` / `0x14006cc11 xor eax, 0x74` / `0x14006cc19 jne 0x14006e417` (falls through on match) | spawns one trader near player + message |
| `/trader find` | len 4; `0x14006e40b cmp dword ptr [rax], 0x646e6966` / `0x14006e411 je 0x14006ebb1` | teleports to nearest trader + message |
| `/trader <anything else>` | `0x14006cbe7 jne 0x14006e417` (any other length) / fallthrough at `0x14006e417` | prints trader count (no usage text) |
| `/traders ...` (hidden alias) | `0x14006ae57 mov eax, 0x64617274` / `0x14006ae5f mov ecx, 0x73726564` / `0x14006ae6a je 0x14006cbc5` | same handler as `/trader` |

- The branch is entered with the command word already consumed: `rdi` is the argument
  slice, `[rdi + 0x10]` its first-token pointer and `[rdi + 0x18]` its length
  (`0x14006cbd1 mov rax, qword ptr [rdi + 0x10]` / `0x14006cbd5 mov rcx, qword ptr [rdi + 0x18]`).
- Only the first token is examined. After the zero-argument test the branch never checks
  the argument count again, so extra tokens after `clear`/`visit`/`find` are ignored
  (the length/bytes of the first token are the only tests at `0x14006cbd9`-`0x14006cc14`).
- Matching is against lowercase bytes (`0x61656c63` = "clea", `0x69736976` = "visi",
  `0x646e6966` = "find"). Whether the tokenizer lowercases the command before this point
  was not located - case-insensitivity is UNKNOWN.
- Hidden forms: the plural `/traders` alias (same branch) is the only extra spelling.
  There are no other subcommands: any first token that is not exactly `clear`, `visit`
  or `find` (or a non-4/5-length token) lands on `0x14006e417`.

## 4. Dispatch and local-vs-multiplayer routing

Name matches in the dispatcher function that starts at `0x140067970`:

```
14006abb7  mov eax, 0x64617274      ; "trad"
14006abbc  xor eax, dword ptr [r14]
14006abbf  movzx ecx, word ptr [r14 + 4]
14006abc4  xor ecx, 0x7265          ; "er"
14006abca  or ecx, eax
14006abcc  je 0x14006cbc5
```

```
14006ae57  mov eax, 0x64617274      ; "trad"
14006ae5c  xor eax, dword ptr [r14]
14006ae5f  mov ecx, 0x73726564      ; "ders"
14006ae64  xor ecx, dword ptr [r14 + 3]
14006ae6a  je 0x14006cbc5
```

- The jump `0x14006abcc je 0x14006cbc5` (and `0x14006ae6a je 0x14006cbc5`) is direct: no
  privilege/state check sits between the name match and the handler branch.
- `/trader` is not in the two static multiplayer/chat command arrays. Their union is
  documented at `_re/commands-1207/command-inventory-1207.md:140-142`:
  `Union: help, leaderboard, friends, home, list, realm, msg, r, tpa, tpaccept, mute, unmute, clearchat, visit, tp, gamemode, op, deop, kick, ban, unban, time, weather (23).`
  A direct read of array A's name blob at `Pebble.exe@0x1422182f0` gives
  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat` and
  does not contain `trader`.
- The branch only calls local NPC/chat code (`0x1408e8680`, `0x1408e8a60`, `0x140d67a20`,
  `0x14021c670`, `0x141e5d5e0`) and never references a server connection or message
  serialisation. Conclusion: `/trader` is handled entirely client-side; whether the
  dispatcher is invoked at all while connected to a multiplayer server is UNKNOWN (same
  caveat as `_re/commands-1207/command-1207-summon.md:103`:
  `Conclusion: `/summon` is handled entirely client-side by the local dispatcher.`).

## 5. Forms and observable effects

### 5.1 `/trader` with no argument (and unknown arguments)

- `0x14006e41a mov rax, qword ptr [rsi + 0xdaa0]` reads the trader-vector length
  (`[client+0xdaa0]`; the vector data pointer is `[client+0xda98]`, used at
  `0x14006ebe0 mov rcx, qword ptr [r15 + 0xda98]`).
- `0x14006e448 lea rdx, [rip + 0x1ec8e47]` -> `0x141f37296`, bytes
  `b'\x03\xc2\xa77\xc0\x16 goblin traders about.'` (readable: `§7{count} goblin traders about.`).
- Printed via `0x14006e45f call 0x141e5d5e0` (format) and `0x14006e482 call 0x14021c670`
  (local chat).

### 5.2 `/trader clear`

- `0x14006eb90 lea rcx, [rdi + 0xda90]` / `0x14006eb97 call 0x1408e8680` - passes the
  trader vector to the clear helper.
- The helper walks the vector and despawns every entry:
  `1408e8686  mov rsi, qword ptr [rcx + 8]` / `1408e868a  mov rdi, qword ptr [rcx + 0x10]` /
  `1408e86ce  call 0x1413541b0` (stride `0xc0`: `1408e86b0 add rsi, 0xc0`).
- Feedback: `0x14006eba2 lea rdx, [rip + 0x1ec87da]` -> `0x141f37383`, bytes
  `b'\xc2\xa77The traders have packed up and gone.'`. There is no count check - the message
  is printed even when the vector was empty.

### 5.3 `/trader visit`

- Arguments passed to the spawn helper:
  `0x14006cc1f lea rdx, [rsi + 0xda90]` (trader vector),
  `0x14006cc26 lea r8, [rsi + 0x88f0]`,
  `0x14006cc2d lea rax, [rsi + 0x7fe0]` / `0x14006cc37 cmp qword ptr [rsi + 0x7fe0], -1`
  (optional pointer passed only when `[client+0x7fe0] != -1`),
  player position `0x14006cc43 mov eax, dword ptr [rsi + 0xe630]` /
  `0x14006cc50 mov rax, qword ptr [rsi + 0xe628]`,
  then `0x14006cc6c call 0x1408e8a60`.
- Success is decided by the returned status:
  `0x14006cc71 cmp dword ptr [rsp + 0x290], 1` / `0x14006cc79 jne 0x14006f660`.
  Only status 1 prints success; the position returned at `[rsp+0x294]`/`[rsp+0x29c]` is
  formatted into the message.
- Success message: `0x14006ccdd lea rdx, [rip + 0x1eca661]` -> `0x141f37345`, bytes
  `b"'\xc2\xa77A travelling trader has come by, at \xc1 ..."` (readable:
  `§7A travelling trader has come by, at X Y Z.`).
- Failure message: `0x14006f660 lea rdx, [rip + 0x1ec7c92]` -> `0x141f372f9`, length
  `0x14006f667 mov r8d, 0x4c` (0x4c = 76), bytes
  `b'\xc2\xa7cNo trader came: one is here already, or there is no safe ground near you.'`.
- Why it fails, inside `0x1408e8a60`: it first scans the trader vector for a live trader
  (`1408e8afc movss xmm1, dword ptr [r10 + r8 + 0xac]` health > 0 and
  `1408e8b0b test byte ptr [r10 + r8 + 0xb8], 1` flag clear) and returns a non-1 status
  if one exists (`1408e8b16 jmp 0x1408e948a` with `1408e9480 xor eax, eax` /
  `1408e948a mov dword ptr [rcx], eax`). Otherwise it tries up to 0x28 (40) random
  positions near the player for safe ground (`1408e8bc0 cmp ecx, 0x28` /
  `1408e8bdc je 0x1408e9480`). Exact status values other than "1 = success" are not
  audited (UNKNOWN).

### 5.4 `/trader find`

- `0x14006ebd0 mov rax, qword ptr [rsi + 0xdaa0]` / `0x14006ebd7 test rax, rax` /
  `0x14006ebda je 0x14006f530`: empty vector prints `0x141f372b3`
  `b'\xc2\xa77No trader about.'` (`0x14006f537 mov r8d, 0x13`, `0x14006f540 call 0x14021c670`).
- Otherwise it searches the vector for the nearest entry:
  `0x14006ec2f call 0x140d67a20`. That callee iterates `(end-start)/0xc0` records and
  keeps the minimum distance (`140d67ac6 subps xmm2, xmm0` / `140d67af2 sqrtps xmm2, xmm3` /
  `140d67b0b pcmpgtd xmm3, xmm2`), returning the winner's position.
- It then teleports the player: `0x14006f6ab movlps qword ptr [r15 + 0xe628], xmm2` and
  `0x14006f6b3 movss dword ptr [r15 + 0xe630], xmm3` write x/y and z, followed by
  orientation fields (`0x14006f6bc mov qword ptr [r15 + 0xe634], rcx`,
  `0x14006f6d0 mov qword ptr [r15 + 0xe640], 0`,
  `0x14006f6f4 mov dword ptr [r15 + 0xe650], 0xbe800000`). The placement is a short step
  beside the trader: direction from trader to the old player position normalised with the
  1.0 constant at `0x141f1b8b0` (`14006ec83 movss xmm0, dword ptr [rip + 0x1eacc25]`) and
  scaled by the 2.6 constant at `0x141f1b914`
  (`14006f67e movss xmm5, dword ptr [rip + 0x1eac28e]`, float 2.6).
- Feedback after the teleport: `0x14006f73b lea rdx, [rip + 0x1ec7b84]` -> `0x141f372c6`,
  bytes `b'\x1c\xc2\xa77The nearest trader is at \xc1 ...'` (readable:
  `§7The nearest trader is at X Y Z.`), printed at `0x14006f775 call 0x14021c670`.

## 6. Gates

| check | branch address | result |
|---|---|---|
| privilege (client+0xeca0) | none | not read |
| gamemode (client+0x3790) | none | not read |
| realm (client+0x3bc0) | none | not read |
| mirror (client+0x8cd8) | none | not read |
| owner (client+0x5d78 / 0x60f1) | none | not read |
| other state (0x36d8/0x36d9/0x36db, 0x3b10) | none | not read |

Method: a capstone detailed-operand scan for these displacements over
`0x14006cbc5-0x14006cd21`, `0x14006eb90-0x14006ec4a`, `0x14006f530-0x14006f780`,
`0x1408e8680-0x1408e86dc`, `0x1408e8a60-0x1408e9500` and `0x1408e9480-0x1408e99a0`
returned zero matching memory operands. The only client fields touched by the branch are
the trader vector and player transform, e.g.
`0x14006cbc5 cmp qword ptr [rsp + 0x40], 0` (argc),
`0x14006cc43 mov eax, dword ptr [rsi + 0xe630]` (player z),
`0x14006cc37 cmp qword ptr [rsi + 0x7fe0], -1` (optional world pointer).

State preconditions, not privilege gates: `visit` refuses when a live trader already
exists or no safe ground is found (section 5.3); `find` needs a non-empty vector
(section 5.4). `clear` has no precondition. There is no mirror/realm/dimension check in
the branch at all.

## 7. Feedback messages

| form | VA | exact bytes | readable |
|---|---|---|---|
| count (no args / unknown arg) | `0x141f37296` | `b'\x03\xc2\xa77\xc0\x16 goblin traders about.'` | `§7{count} goblin traders about.` |
| find, empty | `0x141f372b3` | `b'\xc2\xa77No trader about.'` | `§7No trader about.` |
| find, success | `0x141f372c6` | `b'\x1c\xc2\xa77The nearest trader is at \xc1 ...'` | `§7The nearest trader is at X Y Z.` |
| visit, failure | `0x141f372f9` | `b'\xc2\xa7cNo trader came: one is here already, or there is no safe ground near you.'` | `§cNo trader came: one is here already, or there is no safe ground near you.` |
| visit, success | `0x141f37345` | `b"'\xc2\xa77A travelling trader has come by, at \xc1 ...'"` | `§7A travelling trader has come by, at X Y Z.` |
| clear | `0x141f37383` | `b'\xc2\xa77The traders have packed up and gone.'` | `§7The traders have packed up and gone.` |

`§7` is the project's gray and `§c` red; `\xc0\x16` / `\xc1` are the game's format
placeholders (int and float-vector argument markers). Outside the command handler, the
shop-trader interaction points users at this command:
`_re/commands-1207/command-1207-shop.md:355`:
`` `trader` (`0x1400d3a7f`) prints `§7No trader here (/trader visit brings one).` ``,
matching the string at `Pebble.exe@0x141f3ba1b`
`b'\xc2\xa77No trader here (/trader visit brings one).'`.

## 8. UNKNOWNs

- Exact status codes written by the spawn helper `0x1408e8a60` other than the caller's
  "1 = success" test; the success status assignment was not located.
- Exact geometry of the `find` placement: the 2.6-block step and the centering constant
  at `0x141f1b920` are read, but the full vector math and the orientation fields
  (`+0xe634`..`+0xe650`) were not decoded to final angles.
- Case sensitivity of the command name: compares are lowercase-only; the lowercasing
  site was not found.
- Whether the dispatcher processes `/trader` while connected to a multiplayer server
  (the command is never forwarded, but dispatcher invocation in that state is unproven).
- Whether `clear` removes only goblin traders: the vector at `[client+0xda90]` is the one
  the count message calls "goblin traders" and the one `/summon trader` populates, and
  the helper despawns every live entry in it; no other NPC type was observed in it.
- No runtime testing was performed (read-only static analysis only).

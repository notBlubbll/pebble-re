# /pig - Pebble slash command, build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (its `Pebble.exe` is the OLDER 1206 build; every
address below is the installed 1207 image).

Method: read-only static analysis - byte/string inspection of the installed image plus capstone linear
disassembly of the relevant regions. No Binary Ninja analysis was started, no bn server was running, and no
client, binary, save, asset or tracked file was touched. Addresses are given as `file <hex>` (file offset) and
`VA <hex>` (image-base virtual address, image base `0x140000000`). Section mapping used:
`.text` file `0x400` -> RVA `0x1000` (VA = file + `0x140000C00`), `.rdata` file `0x1f16c00` -> RVA `0x1f19000`
(VA = file + `0x140002400`). Color-code bytes are written `§` (UTF-8 `c2 a7` + letter, as stored).

## Executive summary

- `/pig` exists in the 1207 build: it is help-table entry 31 and it has a real dispatcher arm. The command
  word is matched client-side at `VA 0x14006a4ee`-`0x14006a502` (`"pi"` + `'g'` compares) and jumps to
  `VA 0x14006c09d`, which calls the handler `VA 0x140079280`.
- Help syntax is `/pig <sit|lie|sleep|sniff|play|ride|wiggle> [all]`, but the in-binary usage literal and the
  parser are wider: usage says `<sit|lie|flop|sploot|sleep|sniff|play|ride|wiggle>` and the parser additionally
  accepts `rest`, `tag`, `hop`, `windup` (13 accepted spellings total, case-insensitive).
- The command is handled entirely locally. It is absent from the two static multiplayer command-name arrays,
  the handler only reads/writes local client state (`client+0xd8a0` pig collection, `client+0xe628` player
  position) and prints local chat; there is no network send in the handler.
- No privilege, gamemode, realm or mirror gate was found anywhere on the `/pig` path (unlike `/home`, `/test`,
  `/tpa`, `/visit`). The only gates are: at least one pig of kind `3` with field `+0x210 == 0.0` within 32 blocks
  of the player, and, for `sniff`/`play`/`tag`/`ride`, another such pig within 1.8 blocks (|dy| < 1.5).
- Effects are chat feedback plus writes to pig-struct fields (`+0xed` sploot/flop, `+0xee` sleep, plus
  `+0xa8/+0xef/+0xec/+0xb0/+0xb4/+0x28/+0xf0` animation state). The exact meaning of those fields is UNKNOWN.

## 1. Existence and syntax

### 1.1 Help table entry 31

The built-in help table lives at `file 0x1f370b0` / `VA 0x141f394b0`; entry 31 is row pair 62/63 (16-byte
`(ptr,len)` rows). Row 62 bytes at `file 0x1f37490`:

```
be 87 f3 41 01 00 00 00 31 00 00 00 00 00 00 00 ef 87 f3 41 01 00 00 00 2a 00 00 00 00 00 00 00
```

i.e. syntax ptr `0x141f387be`, len `0x31` (49); description ptr `0x141f387ef`, len `0x2a` (42). The strings at
`file 0x1f363be`:

```
/pig <sit|lie|sleep|sniff|play|ride|wiggle> [all]make the nearest pig (or all) do something
```

A byte-identical second copy of the help strings exists at `file 0x21558ee` (`/pig <sit|lie|sleep|sniff|play|ride|wiggle> [all]`),
consistent with the duplicated help-string block recorded in `command-inventory-1207.md`.

### 1.2 In-binary usage literal (wider than the help entry)

`file 0x1f358d3` / `VA 0x141f37cd3`, length 71 (`0x47`):

```
§cUsage: /pig <sit|lie|flop|sploot|sleep|sniff|play|ride|wiggle> [all]
```

Referenced from the handler's error path at `VA 0x140079341` (`file 0x78741`):

```
0x140079341: lea rdx, [rip + 0x1ebe98b]
0x140079348: mov r8d, 0x47
```
(target `0x140079348 + 0x1ebe98b = 0x141f37cd3`.)

So the help entry omits `flop` and `sploot`, which both the usage literal and the parser accept.

### 1.4 Dispatcher match (command word)

The chat dispatcher checks the leading `'/'`, splits words, lowercases the command word and jumps through a
12-entry length table at `VA 0x141f1ba3c` (`file 0x1f1963c`; length 3 -> `VA 0x14006a4d4`). At `VA 0x14006a4ee`
(`file 0x698ee`):

```
0x14006a4ee: movzx eax, word ptr [r14]
0x14006a4f2: xor eax, 0x6970
0x14006a4f7: movzx ecx, byte ptr [r14 + 2]
0x14006a4fc: xor ecx, 0x67
0x14006a4ff: or cx, ax
0x14006a502: je 0x14006c09d
```

Raw bytes: `41 0f b7 06 35 70 69 00 00 41 0f b6 4e 02 83 f1 67 66 09 c1 0f 84`.
This exact compare sequence occurs **once** in the image (byte-pattern search: single hit at `file 0x698ee`), so
there is no second/alternate `/pig` dispatcher. The target arm at `VA 0x14006c09d` (`file 0x6b49d`):

```
0x14006c09d: mov rcx, rsi
0x14006c0a0: call 0x140079280
0x14006c0a5: jmp 0x14006c761
```

## 2. Valid actions

The action parser is `VA 0x14126b2f0` (`file 0x126a6f0`). It dispatches on the action-word length
(`rdx = len - 3`, `cmp rdx, 3; ja default`) and returns `0xff` for unknown/other lengths
(`0x14126b2f0: mov al, 0xff` ... `0x14126b420: ret`). Accepted spellings (all matched byte-wise on the
already-lowercased word; the handler lowercases at `VA 0x1400792c5` via `call 0x141e59b20`):

| spelling | length | compare site | returned id | verb (id) |
|---|---|---|---|---|
| sit | 3 | `0x14126b313: xor edx, 0x6973` … `0x14126b326: je 0x14126b427` | 2 | sits down |
| lie | 3 | `0x14126b32f: xor edx, 0x696c` … `0x14126b342: je 0x14126b424` | 3 | flops down for a rest |
| tag | 3 | `0x14126b34b: xor edx, 0x6174` … `0x14126b35e: je 0x14126b42a` | 5 | wants to play tag |
| hop | 3 | `0x14126b367: xor edx, 0x6f68` … `0x14126b377: jne 0x14126b420` (falls to `mov dl, 8`) | 8 | wiggles its butt |
| rest | 4 | `0x14126b400: cmp dword ptr [rcx], 0x74736572` … `je 0x14126b421` | 3 | flops down for a rest |
| flop | 4 | `0x14126b408: cmp dword ptr [rcx], 0x706f6c66` … `je 0x14126b421` | 3 | flops down for a rest |
| play | 4 | `0x14126b410: cmp dword ptr [rcx], 0x79616c70` … `je 0x14126b42a` | 5 | wants to play tag |
| ride | 4 | `0x14126b418: cmp dword ptr [rcx], 0x65646972` … `je 0x14126b42d` | 6 | wants a ride |
| sleep | 5 | `0x14126b382: mov edx, 0x65656c73` … `0x14126b395: je 0x14126b424` | 3 | flops down for a rest |
| sniff | 5 | `0x14126b39b: mov edx, 0x66696e73` … `0x14126b3ab: jne 0x14126b420` (`mov al, 4`) | 4 | goes for a sniff |
| sploot | 6 | `0x14126b3b0: mov edx, 0x6f6c7073` … `0x14126b3c6: je 0x14126b424` | 3 | flops down for a rest |
| wiggle | 6 | `0x14126b3c8: mov r8d, 0x67676977` … `0x14126b3e2: je 0x14126b421` | 8 | wiggles its butt |
| windup | 6 | `0x14126b3e4: mov r8d, 0x646e6977` … `0x14126b3fc: jmp 0x14126b421` | 8 | wiggles its butt |

The enum-name blob at `file 0x222a3d8` / `VA 0x14222c7d8` corroborates the vocabulary:
`sitlierestsleepflopsplootsniffplaytagridewigglewinduphop...`
(`file 0x222a3d8: 73 69 74 6c 69 65 72 65 73 74 73 6c 65 65 70 ...`).

### 2.1 Action id -> verb table

Pointers at `file 0x1f474b8` / `VA 0x141f498b8` (9 x 8-byte `&str` data pointers), lengths at
`file 0x1f47500` / `VA 0x141f49900` (9 bytes `0b 10 09 15 10 11 0c 0c 10`):

| id | verb | len |
|---|---|---|
| 0 | wanders off | 11 |
| 1 | gets the zoomies | 16 |
| 2 | sits down | 9 |
| 3 | flops down for a rest | 21 |
| 4 | goes for a sniff | 16 |
| 5 | wants to play tag | 17 |
| 6 | wants a ride | 12 |
| 7 | gives a ride | 12 |
| 8 | wiggles its butt | 16 |

Ids 0 and 7 are never returned by the parser, so `/pig` cannot print "wanders off" or "gives a ride" in this
build.

## 3. Local vs multiplayer routing

**Local client-side execution.** Evidence:

- The dispatcher match at `VA 0x14006a502` jumps straight to `VA 0x14006c09d`; the arm only does
  `mov rcx, rsi` / `call 0x140079280` - no server-send call and no realm check.
- The handler reads the local pig collection from the client object: `0x1400795f6: mov rax, qword ptr [rsi + 0xd8c8]`
  (count) and `0x140079606: mov r10, qword ptr [rsi + 0xd8c0]` (data), and the player position from
  `0x140079431: mov eax, dword ptr [rsi + 0xe630]` / `0x14007943b: mov rax, qword ptr [rsi + 0xe628]`.
- It writes the pig structs directly (`0x14007983b: mov byte ptr [rcx + rdx + 0xed], al`,
  `0x140079867: mov byte ptr [rax + rcx + 0xee], 1`) and prints through the local chat function
  `0x14021c670` (`0x1400795e7: call 0x14021c670`, `0x1400798d3: call 0x14021c670`).
- All calls in the handler are local helpers: `0x141e59b20` (lowercase), `0x14126b2f0` (action parse),
  `0x1403ed4a0` (pig iterator), `0x1408c0570` (apply to all), `0x141e5d5e0` (format), `0x14021c670` (chat),
  `0x1413541b0` (free), `0x140f7c400` (apply to one). No socket/send function is called.
- `/pig` is not in the two static multiplayer command-name arrays: `file 0x2215ef0`
  (`/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`) and `file 0x2216018`
  (`/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`).
- Unmatched slash commands do not go to the server either: the fallback at `VA 0x14006b039` formats
  `§cUnknown command: /{}` + `. Try /help.` (`file 0x1f3513d`, len prefix byte `0x15`, format target
  `0x141f3753d`).

**UNKNOWN:** whether the resulting pig pose is replicated to other players. No network send exists in the
handler itself, but a later entity-sync system could replicate the struct fields; that was not traced.

## 4. Gates and branch addresses

### 4.1 Privilege / gamemode / realm / mirror gates: NONE FOUND

- No check between the command match (`VA 0x14006a502`) and the handler call (`VA 0x14006c0a0`).
- The handler `VA 0x140079280` reads no operator/owner/realm/mirror/gamemode flag; its only early exits are the
  usage and pig-availability gates below. Compare with the gated commands documented in
  `command-inventory-1207.md` section 5 (`/home` magic mirror, `/test` owner byte `client+0x3790`, `/tpa`
  mirror, `/visit` mirror capability).
- **Caveat:** a chat-level restriction applied before command parsing (e.g. the spectator notice
  `You are spectating, unseen: /gamemode 0 to chat.`) could affect any command input; that was not
  established here. UNKNOWN.

### 4.2 Pig-specific gates (handler `VA 0x140079280`)

| gate | branch | address (VA / file) | result |
|---|---|---|---|
| no arguments | `0x1400792a7: je 0x140079341` | VA 0x1400792a7 / file 0x786a7 | usage message |
| unknown action (`parse == 0xff`) | `0x1400792fa: je 0x140079341` | VA 0x1400792fa / file 0x786fa | usage message |
| zero pigs in world | `0x140079600: je 0x1400797a4` | VA 0x140079600 / file 0x78a00 | `§cNo pig nearby. Try /summon pig.` |
| no pig within 32 blocks | `0x140079653: je 0x1400797a4` | VA 0x140079653 / file 0x78a53 | same message |
| apply-one returned false | `0x14007980e: je 0x1400798f9` | VA 0x14007980e / file 0x78c0e | `§cThat needs another pig close by.` |
| pig index bounds (internal) | `0x140079827` / `0x140079853` -> `0x14007990b` / `0x14007991c` | VA 0x140079827/0x140079853 | panic (`ud2`), not a user gate |

Message evidence: `0x1400797a4: lea rdx, [rip + 0x1ebe4d3]` (target `0x141f37c7e`,
`§cNo pig nearby. Try /summon pig.`, len `0x22`), and `0x1400798f9: lea rdx, [rip + 0x1ebe3a0]`
(target `0x141f37ca0`, `§cThat needs another pig close by.`, len `0x23`).

Selection details:

- Nearest-pig loop `VA 0x1400795f6`-`0x140079653` scans the pig vector (stride `0x2b0`), accepting only
  `0x140079663: cmp byte ptr [r9 + 0x2a9], 3` and `0x14007967d`/`0x14007967b`: `[r9+0x210] == 0.0`
  (exact zero), then compares 3-D distance to the player against `xmm2`.
- Distance threshold is 32.0: `0x140079636: movss xmm2, dword ptr [rip + 0x1ea26ee]` -> `file 0x1f1992c`
  bytes `00 00 00 42` (= 32.0f).
- The `all` variant is taken only when a second word exists and is exactly `all` (ASCII case-insensitive,
  length 3): `0x14007946e: cmp rbx, 1` / `je 0x1400795f6`; `0x140079478: cmp qword ptr [rdi + 0x18], 3` /
  `jne 0x1400795f6`; inline folding compares at `0x140079487`-`0x1400794ce` (`cmp dl, 0x61` 'a',
  `cmp dl, 0x6c` 'l', `cmp dl, 0x6c` 'l'); `0x1400794d1: jne 0x1400795f6`.
- The `all` path builds an iterator with `0x140079513: call 0x1403ed4a0` and applies to each with
  `0x140079557: call 0x1408c0570`. The iterator (`VA 0x1403ed4a0`) also filters kind `3`
  (`0x1403ed531: cmp byte ptr [r9 + r8 + 0xd5], 3` where `r8 = index*0x2b0 + 0x1d4`, i.e. `[pig+0x2a9]`),
  `[pig+0x210] == 0.0` (`0x1403ed543`), and distance < 32.0
  (`0x1403ed4fb: movss xmm6, dword ptr [rip + 0x1b5f615]` -> `file 0x1f4a718` bytes `00 00 00 42` = 32.0f;
  `0x1403ed57d: ucomiss xmm6, xmm1 / jbe skip`). It returns the number of successfully applied pigs
  (`0x1408c05c0: add r12, 8` ... `0x1408c05c4: movzx eax, al / add rdi, rax`).
- `all` ignores per-pig failures: `0x1408c05e5: je 0x1408c05c0` skips when `apply_one` returns false.

### 4.3 "Another pig close by" requirement (apply_one `VA 0x140f7c400`)

`apply_one` copies the target pig to a temp struct (`0x140f7c43e: call 0x141e7ed60`), runs the per-action
logic `VA 0x140f7c770` (jump table at `file 0x21969c0` / `VA 0x142198dc0`, indices 0-8), copies the temp back
(`0x140f7c6ea: call 0x141e7ed60`) and returns the action helper's bool.

Jump-table mapping (`file 0x21969c0`, entries are i32 relative to `VA 0x142198dc0`):

| id | target |
|---|---|
| 0 | 0x140f7ca50 |
| 1 | 0x140f7c7ee |
| 2 | 0x140f7c8c6 |
| 3 | 0x140f7c825 |
| 4 | 0x140f7c939 |
| 5 | 0x140f7c990 |
| 6 | 0x140f7c8e3 |
| 7 | 0x140f7ca50 |
| 8 | 0x140f7ca3b |

Ids 4 (sniff), 5 (play/tag) and 6 (ride) call the other-pig finder `VA 0x140f791b0` and return false when it
finds none:

- id 4: `0x140f7c945: call 0x140f791b0` (r8b=1) / `0x140f7c94a: test al, 1` / `je 0x140f7ca7e` (`xor eax,eax`)
- id 5: `0x140f7c99c: call 0x140f791b0` (r8d=0) / `0x140f7c9a6: test cl, 1` / `je 0x140f7ca71`
- id 6: `0x140f7c8ef: call 0x140f791b0` (r8d=0) / `0x140f7c8f9: test cl, 1` / `je 0x140f7ca71`

Other-pig finder gates (`VA 0x140f791b0`): kind `3` (`0x140f792a9: cmp byte ptr [rax + 0x2a9], 3`),
`[0x1d0] != 0` and different from the requester's id (`0x140f792b8`/`0x140f792bc`), `[0x210] <= 0`
(`0x140f792c1`), `[0x224] <= 0` (`0x140f792d0`), `[0xb0] == 0` (`0x140f792e7`), distance < 1.8
(`0x140f793f9: ucomiss xmm4, xmm9` with `xmm4` = `file 0x2196a90` bytes `66 66 e6 3f` = 1.8f) and
`|dy| < 1.5` (`0x140f79403: ucomiss xmm6, xmm8` with `xmm6` = `file 0x21966b0` bytes `00 00 c0 3f` = 1.5f).

## 5. Observable effects

Chat feedback (single target, format `§7The pig {}.` at `file 0x1f358c3`:
`0b c2 a7 37 54 68 65 20 70 69 67 20 c0 01 2e 00`; format call `0x1400798be: call 0x141e5d5e0`,
print `0x1400798d3: call 0x14021c670`):

- sit -> "The pig sits down."
- lie / rest / sleep / flop / sploot -> "The pig flops down for a rest." (sleep/flop/sploot additionally force
  the fields below)
- sniff -> "The pig goes for a sniff."
- play / tag -> "The pig wants to play tag."
- ride -> "The pig wants a ride."
- wiggle / hop / windup -> "The pig wiggles its butt."

`all` variant (format at `file 0x1f3586c`: `03 c2 a7 37 c0 08 20 70 69 67 28 73 29 20 c0 01 2e 00`, i.e.
`§7{} pig(s) {}` + `.`; format call `0x1400795d2: call 0x141e5d5e0`, print `0x1400795e7: call 0x14021c670`)
prints e.g. "§73 pig(s) wiggles its butt." with the count of successful applications from `0x1408c0570`.

Failure feedback:

- `§cNo pig nearby. Try /summon pig.` (zero pigs or none within 32 blocks)
- `§cThat needs another pig close by.` (sniff/play/tag/ride with no second pig in range)
- `§cUsage: /pig <sit|lie|flop|sploot|sleep|sniff|play|ride|wiggle> [all]` (no args / unknown action)

State writes (observable in the world simulation; exact rendering effect UNKNOWN):

- Forced mode byte `+0xed` (only for `flop`=1 / `sploot`=0, skipped for other actions):
  `0x140079819: cmp al, 2` / `0x14007981b: je 0x140079842`; `0x14007983b: mov byte ptr [rcx + rdx + 0xed], al`.
- Forced sleep byte `+0xee` = 1 for `sleep`: `0x140079867: mov byte ptr [rax + rcx + 0xee], 1`.
- `apply_one` writes animation fields on the pig copy: timer `+0xa8`, action id `+0xef` (tail
  `0x140f7ca50: mov byte ptr [rsi + 0xef], r8b`), `+0xec`, `+0xb0` (target id), `+0xb4`, `+0x28`, `+0xf0`;
  id 3 randomly sets `+0xed`/`+0xee` (`0x140f7c86e: seta byte ptr [rsi + 0xed]`,
  `0x140f7c8a9: seta byte ptr [rsi + 0xee]`); id 5 also writes the other pig's `+0xef`, `+0xb0`, `+0xec`,
  `+0xa8`, `+0xac`, `+0x28` (`0x140f7c9f9`-`0x140f7ca36`).
- Nearest-pig selection requires `[pig+0x2a9] == 3` and `[pig+0x210] == 0.0`; `[pig+0x1d4..0x1dc]` is the pig
  position used for distance.

## 6. Unknowns

- Meaning of the pig-struct fields `+0x2a9` (kind discriminant; value 3 for pigs here, other code compares it
  to 0/1/4), `+0x210`, `+0x224`, `+0xb0`, `+0x1d0`, `+0xed`, `+0xee`, `+0xef`. No struct layout/source is
  available in this repo; a Binary Ninja type-recovery pass on the 1207 image (or the matching `src/pigs.rs`
  source) would resolve it.
- Whether the pose is replicated to other players in multiplayer (no send in the handler, but an entity-sync
  system may read the fields later). Would need a network-layer trace (`docs/LOCAL_API.md`,
  `docs/BACKENDS.md`).
- Whether `rest`, `tag`, `hop`, `windup` are intended public aliases (accepted by the parser, absent from both
  help and usage). They are proven accepted by code, but the intent is unproven.
- Why ids 0 ("wanders off") and 7 ("gives a ride") have messages but are unreachable from `/pig`; maybe used by
  another caller of `apply_one` (`VA 0x140f7c400` also called from `VA 0x14007d815` and `VA 0x1408c05de`).
- Animation/pose rendering of `+0xed`/`+0xee`/`+0xef` - not traced into the renderer.

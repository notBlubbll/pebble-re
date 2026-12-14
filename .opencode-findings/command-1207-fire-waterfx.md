# `/fire` and `/waterfx` — Pebble 2026121207

**Target:** `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build; every address below is the 1207 image.

**Method:** read-only static analysis. PE section/address mapping with `pefile`, targeted
disassembly with `capstone`, and string/offset inspection of the installed binary. No Binary
Ninja analysis was started (no bn server was running on 127.0.0.1:8099), no client or service was
attached to or restarted, and nothing was modified.

**Citation convention:** a PE binary has no line numbers, so exact-address citations are used
instead: `Pebble.exe:<file offset>` for data bytes and `Pebble.exe:<VA> (VA)` for code, each
followed by a verbatim byte/instruction quote. `.rdata` maps as `VA = 0x140000000 + file_offset +
0x2400`; `.text` maps as `VA = 0x140000000 + file_offset + 0xC00`.

## Executive summary

Both commands exist in the 1207 client and are handled entirely client-side by one huge chat
command dispatcher (`0x1400685e0`–`0x140073d0d`). `/fire <on|off|out>` dispatches at
`0x14006a7c1` to handler `0x1401349e0`; `/waterfx <jump|leaves [x y z]>` dispatches at
`0x14006afc8` (and via the undocumented alias `/wfx` at `0x14006a556`) to handler `0x1400629c0`.
The dispatcher first branches on the per-client handle at `client+0x39c8`
(`cmp dword ptr [rsi + 0x39c8], -1` at `0x14006880a`): the branch taken when it is `-1` contains
the local-world command chains that include both commands; the other branch handles only the
multiplayer command set (the 23 names in the two static arrays) and never matches `/fire` or
`/waterfx`, so in that branch they fall through to
`That command is unavailable in this session.`. No privilege/owner, mirror, or gamemode check
guards either command; the only gate found is that connection/realm branch. The two handlers
also accept undocumented subcommands (`/fire mon [n]`, `/fire burn [n]`,
`/waterfx bubble`, `/waterfx pour`, `/waterfx nudge x y z`, `/waterfx where`,
`/waterfx jump lava`).

## 1. Existence and syntax

### 1.1 Usage literals (the authoritative syntax evidence)

- `/fire` usage, `Pebble.exe:0x1f3c164`:
  `b'/fire <on|off|out>'` (VA `0x141f3e564`).
- `/waterfx` usage, `Pebble.exe:0x1f33b01`:
  `b'/waterfx <jump|leaves [x y z]>'` (VA `0x141f35f01`).

Both literals are embedded in longer format blobs:

- `Pebble.exe:0x1f3c12f`:
  `b'\xc2\xa77Fire spreads: \xc0\x02. \xc0\x10 fires burning (\xc0\x1e for ever). /fire <on|off|out>'`
  (`\xc2\xa7` is the UTF-8 `§`; `\xc0` is the client's argument/format marker byte).
- `Pebble.exe:0x1f33ad1`:
  `b'\xc2\xa77Water fx: \xc0\x0e shore edges, \xc0/ falls near you. /waterfx <jump|leaves [x y z]>'`.

The code references the byte *before* the visible text (a leading marker byte), e.g.
`Pebble.exe:0x1f3c12e` = `b'\x11' + "§7Fire spreads: …"` for `/fire` and
`Pebble.exe:0x1f33ad0` = `b'\r' + "§7Water fx: …"` for `/waterfx`; the
`lea` instructions at `0x140134c46` and `0x140062bc3` target exactly those addresses.

### 1.2 Not in the built-in help list

The help UI is driven by a 78-entry `(syntax, description)` table (`Pebble.exe:0x1f370b0`).
Neither command appears in it: the neighbouring `/fireflies` entry is at
`Pebble.exe:0x1f36ad7`, quoted
`b'…/fireflies [n|on|off|clear] [x y z]fireflies about you; on: by day too…'`.
So `/fire` and `/waterfx` are hidden commands in this build (the inventory in
`.opencode-findings/command-inventory-1207.md` §3 already listed them as "outside the help table").

### 1.3 Not in the multiplayer command arrays

The two static `&str` name arrays contain 23 names and neither command:
`Pebble.exe:0x2215ef0` =
`b'/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat'`, and
`Pebble.exe:0x2216018` =
`b'/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather'`.

## 2. Dispatch, aliases, and local-vs-multiplayer routing

### 2.1 The dispatcher and its connection branch

Both commands are dispatched inside one function, `0x1400685e0`–`0x140073d0d` (from `.pdata`).
After a special case for `/clearchat`, it branches on a per-client handle:

- `Pebble.exe:0x14006880a (VA)`: `83bec8390000ff  cmp dword ptr [rsi + 0x39c8], -1`
- `Pebble.exe:0x140068811 (VA)`: `0f8467160000    je 0x140069e7e`

The `je` branch (handle `== -1`) is the branch that contains the local command chains analysed
below. The fall-through branch (`!= -1`) contains the multiplayer session commands: its code
references `/realm`, `/tpa`, `/msg`, `/home`, `/visit`, `/test`, `/gamemode`, `/tp`, `/kick`,
`/time`, `/weather`, and prints e.g.
`Pebble.exe:0x1f41362` = `b'That command is unavailable in this session.\x07Muted: …'`
(VA `0x141f43762`), and
`Pebble.exe:0x1f439e3`-region = `b'That command is unavailable in the connected test realm. /test returns…'`.
The exact type of `client+0x39c8` is not named in the binary; throughout the client it is read
as a qword/dword and compared with `-1` (e.g. `0x140038e17`, `0x14005ada7`), which is consistent
with an optional realm/server connection handle. Its precise meaning is an inference (see §6).

### 2.2 Length-indexed command-name dispatch

The command word (without the leading `/`) is matched by exact length through a relative jump
table:

- `Pebble.exe:0x140069fea (VA)`: `498d45ff   lea rax, [r13 - 1]`
- `Pebble.exe:0x140069fee (VA)`: `4883f80b   cmp rax, 0xb`
- `Pebble.exe:0x140069ff2 (VA)`: `0f8741100000  ja 0x14006b039` (unknown-command fallback)
- `Pebble.exe:0x14006a00f (VA)`: `48630481   movsxd rax, dword ptr [rcx + rax*4]`
- `Pebble.exe:0x14006a013 (VA)`: `4801c8     add rax, rcx`
- `Pebble.exe:0x14006a016 (VA)`: `ffe0       jmp rax`

Table at `Pebble.exe:0x141f1ba3c` (12 relative `i32` entries, raw bytes
`dce514fe69f014fe98ea14fe58ec14fecce614feb4f014fe80f314fe…`):

| length | entry | target |
|---|---|---|
| 3 | 2 (`98ea14fe`) | `0x14006a4d4` (contains the `/wfx` alias) |
| 4 | 3 (`58ec14fe`) | `0x14006a694` (contains `/fire`) |
| 7 | 6 (`80f314fe`) | `0x14006adbc` (contains `/waterfx`) |

Any other length for these names cannot reach their chains.

### 2.3 `/fire` dispatch

In the length-4 chain:

- `Pebble.exe:0x14006a7c1 (VA)`: `41813e66697265  cmp dword ptr [r14], 0x65726966` (`"fire"`)
- `Pebble.exe:0x14006a7c8 (VA)`: `0f844c690000    je 0x14007111a`

At the target:

- `Pebble.exe:0x14007111a (VA)`: `488b4c2438  mov rcx, qword ptr [rsp + 0x38]` (client)
- `Pebble.exe:0x14007111f (VA)`: `4c89fa      mov rdx, r15` (args pointer)
- `Pebble.exe:0x140071122 (VA)`: `4c8b442440  mov r8, qword ptr [rsp + 0x40]` (arg count)
- `Pebble.exe:0x140071127 (VA)`: `e8b4380c00  call 0x1401349e0` (the handler)

`0x1401349e0` is called from exactly one site (`0x140071127`) and no 8-byte pointer to it exists
in the image, so there is no indirect dispatch.

### 2.4 `/waterfx` dispatch and the `/wfx` alias

In the length-7 chain (`0x14006adbc`):

- `Pebble.exe:0x14006afc8 (VA)`: `b877617465  mov eax, 0x65746177` (`"wate"`)
- `Pebble.exe:0x14006afcd (VA)`: `413306      xor eax, dword ptr [r14]`
- `Pebble.exe:0x14006afd0 (VA)`: `b965726678  mov ecx, 0x78667265` (`"erfx"`, compared at `[r14+3]`)
- `Pebble.exe:0x14006afd5 (VA)`: `41334e03    xor ecx, dword ptr [r14 + 3]`
- `Pebble.exe:0x14006afe8 (VA)`: `0f84f91d0000  je 0x14006cde7`

In the length-3 chain (`0x14006a4d4`) the same handler is reachable as `/wfx`:

- `Pebble.exe:0x14006a556 (VA)`: `410fb706    movzx eax, word ptr [r14]`
- `Pebble.exe:0x14006a55a (VA)`: `3577660000  xor eax, 0x6677` (`"wf"`)
- `Pebble.exe:0x14006a55f (VA)`: `410fb64e02  movzx ecx, byte ptr [r14 + 2]`
- `Pebble.exe:0x14006a564 (VA)`: `83f178      xor ecx, 0x78` (`"x"`)
- `Pebble.exe:0x14006a56a (VA)`: `0f8477280000  je 0x14006cde7`

Then:

- `Pebble.exe:0x14006cde7 (VA)`: `4889f1      mov rcx, rsi`
- `Pebble.exe:0x14006cdea (VA)`: `e8d15bffff  call 0x1400629c0` (the handler)

`0x1400629c0` has exactly this one caller and no 8-byte pointer in the image.

### 2.5 Local vs multiplayer

- Both chains are reached only through the `client+0x39c8 == -1` branch (§2.1).
- The other branch matches only the multiplayer command names and never reaches either chain;
  unmatched names go to `That command is unavailable in this session.` (`0x141f43762`).
- The handlers perform no network send: their feedback goes through `0x14021c670`, which walks
  the text splitting on `0x0a` and appends lines to the client chat queue at `client+0xddd0`
  (`Pebble.exe:0x14021c68c (VA)`: `488d81d0dd0000  lea rax, [rcx + 0xddd0]`;
  `Pebble.exe:0x14021c6d0 (VA)`: `41807c15000a    cmp byte ptr [r13 + rdx], 0xa`).
- Conclusion: in the 1207 client, `/fire` and `/waterfx` are local-world commands. Whether an
  official or local server implements its own `/fire`/`/waterfx` is outside this client analysis
  and is UNKNOWN.

## 3. Gates

| gate | result | evidence |
|---|---|---|
| realm/connection | **YES** — commands only exist in the `client+0x39c8 == -1` branch | `0x14006880a` `cmp dword ptr [rsi + 0x39c8], -1`; `0x140068811` `je 0x140069e7e` |
| privilege / owner (`client+0x3790`) | none found on either path or handler | no reference in the dispatch blocks (`0x14007111a`–`0x14007112c`, `0x14006cde7`–`0x14006cdef`) or in `0x1401349e0`/`0x1400629c0` |
| mirror (`client+0x3bc0`) | none for these commands | the mirror check in the same dispatcher belongs to `/visit`: `Pebble.exe:0x14006a08c (VA)` `80bec03b000000  cmp byte ptr [rsi + 0x3bc0], 0` |
| gamemode / spectator | none found | neither handler nor dispatch block reads a gamemode field |
| syntax | exact-length match only (§2.2) | jump table `0x141f1ba3c` |

`/fire` and `/waterfx` therefore need no operator/mirror privilege; the only routing gate is the
realm/connection state. (Whether the fire simulation itself is suppressed in survival is a
separate world-update question and is UNKNOWN here.)

## 4. `/fire` handler `0x1401349e0`

Signature from the prologue: `rcx` = client, `rdx` = args slice pointer (`&str` = ptr,len pairs,
16 bytes each), `r8` = arg count. Evidence:
`Pebble.exe:0x1401349f6 (VA)`: `4d85c0  test r8, r8`;
`Pebble.exe:0x1401349ff (VA)`: `488b02  mov rax, qword ptr [rdx]`;
`Pebble.exe:0x140134a02 (VA)`: `488b4a08  mov rcx, qword ptr [rdx + 8]`.

### 4.1 Argument parsing

| args[0] | branch | effect |
|---|---|---|
| none (`r8 == 0`) | `0x1401349f9` `je 0x140134b55` | print status (§4.2) |
| len 2, `"on"` (`0x140134a20` `cmp word ptr [rax], 0x6e6f`) | `0x140134a2b` `mov byte ptr [rsi + 0xe796], 1` | enable fire spreading |
| len 3, `"off"` (`0x140134a37`, xor `0x666f`/`0x66`) | `0x140134b46` `mov byte ptr [rsi + 0xe796], 0`, then `0x140134b4d` `mov rcx, rsi` / `0x140134b50` `call 0x1401337e0` | disable spreading **and** extinguish |
| len 3, `"out"` (xor `0x756f`/`0x74`) | `0x140134b4d` `call 0x1401337e0` | extinguish only |
| len 3, `"mon"` (xor `0x6f6d`/`0x6e`) | `0x140134a88` `mov edi, 0x40a00000` (5.0), optional f32 at `0x141e73530`, nearest-fire loop `0x140134af0`–`0x140134f0a` | `0x140134f0a` `mov dword ptr [r8 + 0x284], edi` on the nearest fire |
| len 4, `"burn"` (`0x140134b14` `cmp dword ptr [rax], 0x6e727562`) | `0x140134b3e` `mov dword ptr [rsi + 0xe750], edi` | set a float burn parameter |

`mon` and `burn` are **not** in the documented syntax; they are hidden subcommands.

### 4.2 Status output (no args)

`Pebble.exe:0x140134b55` iterates the client's fire set (`[rsi+0xe708]`, `[rsi+0xe720]`) and
counts entries, then:

- `Pebble.exe:0x140134bce (VA)`: `0fb69696e70000  movzx edx, byte ptr [rsi + 0xe796]`
- `Pebble.exe:0x140134bd5 (VA)`: `4c8d05370ae001  lea r8, [rip + 0x1e00a37]` → `0x141f35613` = `b'on…'`
- `Pebble.exe:0x140134bdc (VA)`: `4c8d0d5e08e001  lea r9, [rip + 0x1e0085e]` → `0x141f35441` = `b'off…'`
- `Pebble.exe:0x140134bf2 (VA)`: `4883f203      xor rdx, 3` (selects length 2 for "on", 3 for "off")
- `Pebble.exe:0x140134c46 (VA)`: `488d15e198e001  lea rdx, [rip + 0x1e098e1]` → `0x141f3e52e`
  `b'\x11§7Fire spreads: … fires burning (… for ever). /fire <on|off|out>'`

Then it searches for the nearest fire and, if one exists, formats
`Pebble.exe:0x1f3c177` = `b'\x1a\xc2\xa77the nearest fire is at \xc0\x01 \xc0\x01 \xc0'`
(`lea` at `0x140134dca`) and displays both lines through `0x14021c670`.

### 4.3 Effects

- `client+0xe796` is the "fire spreads" boolean: written by `/fire on|off`, read by the status
  line, and read by world-update code at
  `Pebble.exe:0x14018642d (VA)`: `80be96e7000001  cmp byte ptr [rsi + 0xe796], 1`
  (followed by `0f85d5050000  jne 0x140186a0e`).
- `client+0xe750` is a float consumed by fire-tick math, e.g.
  `Pebble.exe:0x140034ba6 (VA)`: `f30f109f50e70000  movss xmm3, dword ptr [rdi + 0xe750]`
  followed by `divss`. Written only by `/fire burn` in the code scanned
  (`0x140134b3e`) plus fire-tick code (`0x1401895c8`).
- `/fire out` / `/fire off` call `0x1401337e0`, which iterates the fire set and clears entries
  through `0x1407d5c70` when the block at the fire position matches block family `0x3f80`
  (`Pebble.exe:0x1401338f5 (VA)`: `3d803f0000  cmp eax, 0x3f80`).
- `/fire mon` writes `5.0` (or a parsed value) into the nearest fire object's field `+0x284`
  (`0x2e0`-byte fire records). The meaning of that field is UNKNOWN.

## 5. `/waterfx` handler `0x1400629c0`

Same calling convention: `rcx` = client, `rdx` = args, `r8` = count
(`Pebble.exe:0x1400629f8 (VA)`: `4d85c0  test r8, r8`;
`Pebble.exe:0x140062a01 (VA)`: `488b02  mov rax, qword ptr [rdx]`;
`Pebble.exe:0x140062a04 (VA)`: `488b4a08  mov rcx, qword ptr [rdx + 8]`).

### 5.1 Argument parsing

| args[0] | branch | effect |
|---|---|---|
| none | `0x1400629fb` `je 0x140062b1d` | status line (§5.2) |
| len 4, `"jump"` (`0x140062b05` `cmp dword ptr [rax], 0x706d756a`) | `0x140062c85` | fish jump fx; with a second word `"lava"` (`0x140062c96` `cmp dword ptr [rax], 0x6176616c`) → `0x140063635` |
| len 4, `"pour"` (`0x140062b11` `cmp dword ptr [rax], 0x72756f70`) | `0x140062da9` | water-pour fx (parses up to 3 coords, calls `0x140c29010`) |
| len 5, `"nudge"` (`0x140062aa4`, xor `0x6764756e`/`0x65`) | `0x140062c0a` | adds the given vector to `client+0xe628` (position) and `client+0xe638` |
| len 5, `"where"` (`0x140062abd`, xor `0x72656877`/`0x65`) | `0x140062acf` | calls `0x140ecc3f0` with a static fx descriptor `0x141f35ec8`, the player position and the world |
| len 6, `"bubble"` (`0x140062a26`, xor `0x62627562`/`0x656c`) | `0x140062d38` | bubble fx at up to 3 coords |
| len 6, `"leaves"` (`0x140062a42`, xor `0x7661656c`/`0x7365`) | `0x140062a5a` | leaves fx at `[x y z]` |

For `leaves`, if fewer than 3 coordinates are given,
`Pebble.exe:0x140062a83 (VA)`: `48837c243802  cmp qword ptr [rsp + 0x38], 2` /
`0f86a4040000  jbe 0x140062f33` falls back to a position computed from the player position and
view angles (`0x140062f33`–`0x14006302f`, sin/cos via `0x141e7eb80`).

### 5.2 Status output (no args)

- `Pebble.exe:0x140062bc3 (VA)`: `488d150633ed01  lea rdx, [rip + 0x1ed3306]` → `0x141f35ed0`
  `b'\r§7Water fx: … shore edges, … falls near you. /waterfx <jump|leaves [x y z]>'`
- Displayed via `Pebble.exe:0x140062be9 (VA)`: `e8829a1b00  call 0x14021c670`.

### 5.3 Effects

- `jump`: with no coordinates uses the player position (`0x140062ec4`) and calls `0x140c29010`;
  prints either `Pebble.exe:0x1f33b40` = `b'\xc2\xa77A fish jumps.'` or
  `Pebble.exe:0x1f33b24` = `b'\xc2\xa7cNo fish near the surface.'` (selection at
  `0x140062f03`/`0x140062f0a`, display at `0x140062f29`).
  The `lava` form prints `Pebble.exe:0x1f33b50` = `b'\xc2\xa7cNo open lava near.'` or
  `Pebble.exe:0x1f33b65` = `b'(\xc2\xa77A bone fish leaps out of the lava at \xc1 '`.
- `leaves`/`bubble`/`pour` spawn the corresponding water FX through world/particle calls; the
  exact particle names are not resolvable statically here (UNKNOWN detail).
- `nudge` mutates the player's position/velocity fields (`0x140062c64`:
  `0f119e28e60000  movups xmmword ptr [rsi + 0xe628], xmm3`;
  `0x140062c79`: `0f139638e60000  movlps qword ptr [rsi + 0xe638], xmm2`) — a dev-style
  teleport/impulse. Component mapping is UNVERIFIED.
- `where` does not print chat; it calls `0x140ecc3f0`, a vtable-style fx spawner
  (`Pebble.exe:0x140ecc40e (VA)`: `ff10  call qword ptr [rax]`, `rax = 0x141f35ec8` whose first
  qword is a code pointer). Its exact visual effect is UNKNOWN.

## 6. Unknowns and what would resolve them

- **Meaning of `client+0x39c8`.** Inferred to be a realm/server connection handle from its `-1`
  comparisons and from the multiplayer-only content of the other branch. Resolve by tracing
  writes to the field (e.g. in the login/join code) or a live test: run the command with and
  without a server connection.
- **Whether a server implements `/fire` or `/waterfx`.** Not examined (client-only analysis).
  Resolve with the server binary or a live session.
- **Semantics of `client+0xe750`, fire field `+0x284`, and the `mon`/`burn` subcommands.**
  Resolve by tracing the fire-tick consumers or a live test.
- **Exact visual effects of `jump`/`leaves`/`bubble`/`pour`/`where`.** The underlying particle
  calls (`0x140c28110`, `0x140c29010`, `0x140ecc3f0`) were not decompiled. Resolve by
  decompiling those functions or observing the client.
- **Whether the fire simulation is gamemode-limited.** No gamemode gate exists on the command
  path, but the world update may behave differently per gamemode; UNKNOWN.
- **Case sensitivity.** Command names are compared as lowercase literals; whether the chat
  layer lowercases input before this dispatcher was not proven in this pass (a case-folding
  loop exists in a sibling chat handler at `0x140067986`). Resolve by testing `/FIRE on`.

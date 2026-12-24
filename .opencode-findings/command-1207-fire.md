# `/fire` deep dive - Pebble 2026121207

**Target:** `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo-root `Pebble.exe` is the older 2026121206 build; all addresses below are the 1207 image.

**Method:** read-only static analysis: small targeted byte reads of the installed binary and
`capstone` disassembly of the specific ranges, plus exact-byte pattern searches for the state
fields. No Binary Ninja analysis, no client/service attach, nothing modified.

**Citation convention:** binaries have no line numbers, so `Pebble.exe:<VA>` is used with the
verbatim instruction bytes/text as the quote. `.text` maps as `VA = 0x140000000 + file_offset +
0xC00`; `.rdata` as `VA = 0x140000000 + file_offset + 0x2400`. Dispatch/handler facts not
re-proven here are covered in `command-1207-fire-waterfx.md` (combined report).

## Executive summary

`/fire` is a hidden local-world command (`/fire <on|off|out>` usage literal) handled by one
client-side function, `0x1401349e0`, called from a single dispatch site `0x140071127` inside the
big chat-command dispatcher. Its only gate is the realm/connection branch at
`0x14006880a`/`0x140068811` (`client+0x39c8 == -1`); the connected-session branch never matches
it. The handler parses exactly one argument: `on` sets the "fire spreads" byte
`client+0xe796 = 1`, `off` clears it and calls the extinguish routine `0x1401337e0`, `out` only
calls `0x1401337e0`, and the undocumented `mon [n]` / `burn [n]` write a float to the nearest
eligible fire record (`+0x284`) or to `client+0xe750`. Every branch (including no argument and
unknown subcommands) falls through to the same status print: the `§7Fire spreads: <on|off>. N
fires burning (M for ever). /fire <on|off|out>` line plus, if the fire map is non-empty,
`§7the nearest fire is at x y z`. No sound, particle or network call exists in the handler.

## 1. Syntax and subcommand set

Usage literal `Pebble.exe:0x141f3e564 (VA)` (file `0x1f3c164`): `/fire <on|off|out>`.

The handler is `Pebble.exe:0x1401349e0 (VA)`; the argument is `args[0]` (a `&str` = ptr/len
pair), `r8` = argument count:

- `Pebble.exe:0x1401349f6 (VA)`: `4d85c0  test r8, r8`
- `Pebble.exe:0x1401349f9 (VA)`: `0f8456010000  je 0x140134b55` (no args -> status)
- `Pebble.exe:0x140134a06 (VA)`: `4883f904  cmp rcx, 4` -> `0f8404010000  je 0x140134b14`
- `Pebble.exe:0x140134a10 (VA)`: `4883f903  cmp rcx, 3` -> `7421  je 0x140134a37`
- `Pebble.exe:0x140134a16 (VA)`: `4883f902  cmp rcx, 2` -> `0f8535010000  jne 0x140134b55`

| args[0] | match | branch | action |
|---|---|---|---|
| none | `r8 == 0` | `0x1401349f9` | status only |
| `on` (len 2) | `0x140134a20` `6681386f6e  cmp word ptr [rax], 0x6e6f` | `0x140134a2b` | `c68696e7000001  mov byte ptr [rsi + 0xe796], 1` then status |
| `off` (len 3) | `0x140134a3a` `81f16f660000  xor ecx, 0x666f` (+ `xor r9d, 0x66`) | `0x140134a4d` `je 0x140134b46` | `c68696e7000000  mov byte ptr [rsi + 0xe796], 0`, then falls into `0x140134b4d` |
| `out` (len 3) | `0x140134a56` `81f16f750000  xor ecx, 0x756f` (+ `xor r9d, 0x74`) | `0x140134a69` `je 0x140134b4d` | `4889f1  mov rcx, rsi` / `e88becffff  call 0x1401337e0` |
| `mon` (len 3, hidden) | `0x140134a72` `81f16d6f0000  xor ecx, 0x6f6d` (+ `xor eax, 0x6e`) | `0x140134a82` `jne 0x140134b55` | nearest-fire write (see below) then status |
| `burn` (len 4, hidden) | `0x140134b14` `81386275726e  cmp dword ptr [rax], 0x6e727562` | `0x140134b1a` `jne 0x140134b55` | `89be50e70000  mov dword ptr [rsi + 0xe750], edi` then status |
| anything else | - | jumps to `0x140134b55` | status only, no error message |

Notes: the length-4 check runs before the length-3 checks, so only `burn` is a len-4
subcommand; extra arguments after the first are ignored for `on`/`off`/`out`.

`mon` details:
- `Pebble.exe:0x140134a88 (VA)`: `bf0000a040  mov edi, 0x40a00000` (default 5.0f).
- If more than one arg: `Pebble.exe:0x140134a9b (VA)`: `e890ead301  call 0x141e73530` parses
  `args[1]` as f32; `a801  test al, 1` / `7506  jne` keeps 5.0 on failure, else
  `48c1e820  shr rax, 0x20` / `89c7  mov edi, eax`.
- Iterates the record array `[client+0x95a0]` (len `[client+0x95a8]`, 0x2e0-byte stride):
  `Pebble.exe:0x140134aaa (VA)`: `488b86a8950000  mov rax, qword ptr [rsi + 0x95a8]`.
- Candidate filter: `Pebble.exe:0x140134af0 (VA)`: `0f2e91b4feffff  ucomiss xmm2, dword ptr [rcx - 0x14c]`
  (rcx = record+0x2e0, so the field is `record+0x194`) / `0f834e030000  jae 0x140134e4b` -
  only records with `record+0x194 <= 0.0` are considered (field semantics UNKNOWN).
- Picks the record nearest the player position `[client+0xe628..0xe630]` and writes
  `Pebble.exe:0x140134f0a (VA)`: `4189b884020000  mov dword ptr [r8 + 0x284], edi`.

`burn` details: same optional f32 parse (default 5.0, `0x140134b21`-`0x140134b3c`), then
`0x140134b3e` writes it to `client+0xe750`.

## 2. Dispatch and gate

Dispatch (inside the length-4 chain `0x14006a694` of the command dispatcher `0x1400685e0`):

- `Pebble.exe:0x14006a7c1 (VA)`: `41813e66697265  cmp dword ptr [r14], 0x65726966` (`"fire"`)
- `Pebble.exe:0x14006a7c8 (VA)`: `0f844c690000  je 0x14007111a`
- `Pebble.exe:0x140071127 (VA)`: `e8b4380c00  call 0x1401349e0` with `rcx` = client
  (`488b4c2438  mov rcx, qword ptr [rsp + 0x38]`), `rdx` = args (`4c89fa  mov rdx, r15`),
  `r8` = count (`4c8b442440  mov r8, qword ptr [rsp + 0x40]`).

Gate (the only one):

- `Pebble.exe:0x14006880a (VA)`: `83bec8390000ff  cmp dword ptr [rsi + 0x39c8], -1`
- `Pebble.exe:0x140068811 (VA)`: `0f8467160000  je 0x140069e7e`

The `/fire` chain is only reachable in the `je` branch (local world, `client+0x39c8 == -1`).
In the fall-through (connected-session) branch `/fire` never matches and ends at
`That command is unavailable in this session.` (VA `0x141f43762`). No privilege, mirror,
gamemode or owner check exists on this path or inside `0x1401349e0` (the handler reads no such
field before acting). `/fire` is absent from the 78-entry help table and from the two static
multiplayer command arrays (`.opencode-findings/command-inventory-1207.md` sections 1-3).

## 3. State toggled and where it lives

**`client+0xe796` - bool "fire spreads"**
- Written only by `/fire`: `Pebble.exe:0x140134a2b (VA)` `c68696e7000001  mov byte ptr [rsi + 0xe796], 1`
  and `Pebble.exe:0x140134b46 (VA)` `c68696e7000000  mov byte ptr [rsi + 0xe796], 0`
  (exact-byte search for `c68696e70000` in the image finds only these two sites).
- Read by the status line: `Pebble.exe:0x140134bce (VA)` `0fb69696e70000  movzx edx, byte ptr [rsi + 0xe796]`.
- Read by the world update: `Pebble.exe:0x14018642c (VA)` `80be96e7000001  cmp byte ptr [rsi + 0xe796], 1`
  / `0f85d5050000  jne 0x140186a0e` - when off, the spread computation is skipped, but the fire
  update continues at `0x140186a0e` (`488d8608e70000  lea rax, [rsi + 0xe708]`), so existing
  fires keep ticking.

**`client+0xe750` - f32 burn parameter**
- Written only by `/fire burn`: `Pebble.exe:0x140134b3e (VA)` `89be50e70000  mov dword ptr [rsi + 0xe750], edi`.
- Consumed in fire-tick code: `Pebble.exe:0x140034ba6 (VA)` `f30f109f50e70000  movss xmm3, dword ptr [rdi + 0xe750]`
  followed by `f30f5e1d9650ee01  divss xmm3, dword ptr [rip + 0x1ee5096]` and `minss` clamps - a
  rate/duration scale. Exact meaning UNKNOWN.

**Fire map (used by status + extinguish), on the client struct:**
- `Pebble.exe:0x140134b55 (VA)`: `488b9608e70000  mov rdx, qword ptr [rsi + 0xe708]` (bucket/table ptr)
- `Pebble.exe:0x140134b5c (VA)`: `488b8620e70000  mov rax, qword ptr [rsi + 0xe720]` (len)
- `Pebble.exe:0x1401338c1 (VA)`: `488d8f28e70000  lea rcx, [rdi + 0xe728]` (hasher state)
- It is a hash table of 44-byte entries (`0x2c` stride, groups of `0x2c0` = 16 x 0x2c), key =
  12-byte position printed as three f32 (`0x140134d9d` `488d4504  lea rax, [rbp + 4]`,
  `0x140134da6` `4883c508  add rbp, 8`), value = 32 bytes. One value byte is summed as the
  "for ever" count in the status line (`0x140134b93`
  `460fb65412fc  movzx r10d, byte ptr [rdx + r10 - 4]` / `4c01d1  add rcx, r10`).

**Fire record array (used by `mon`):** `[client+0x95a0]` data, `[client+0x95a8]` len,
0x2e0-byte records with position f32 x/y/z at `+0x160`, a float at `+0x194`, and the `mon`
target field at `+0x284`. Relationship between this array and the `+0xe708` map: UNKNOWN.

**Extinguish routine `0x1401337e0`** (called by `off` and `out`, `rcx` = client):
- `Pebble.exe:0x1401337f6 (VA)`: `488b8108e70000  mov rax, qword ptr [rcx + 0xe708]`
- collects the map's position keys (12-byte stride, `4983c70c  add r15, 0xc`), then for each:
  `Pebble.exe:0x1401338f5 (VA)`: `3d803f0000  cmp eax, 0x3f80` (block-family mask `and eax, 0xffc0`)
  and, on a match, `Pebble.exe:0x140133916 (VA)`: `e855236a00  call 0x1407d5c70` with
  `r9d = byte ptr [rdi + 0x9581] xor 1` (`440fb68f81950000  movzx r9d, byte ptr [rdi + 0x9581]` /
  `4180f101  xor r9b, 1`), i.e. it removes the fire blocks it finds.

## 4. Observable effects

- Every invocation prints the status line (all branches jump to `0x140134b55`):
  `Pebble.exe:0x140134c46 (VA)`: `488d15e198e001  lea rdx, [rip + 0x1e098e1]` -> VA
  `0x141f3e52e` = `\x11§7Fire spreads: \xc0\x02. \xc0\x10 fires burning (\xc0\x1e for ever). /fire <on|off|out>`;
  formatted at `0x140134c57` (`e88489d201  call 0x141e5d5e0`) and printed via
  `Pebble.exe:0x140134c6c (VA)`: `e8ff790e00  call 0x14021c670` (client chat queue).
- The on/off word comes from `0x140134be6` `4d0f45c8  cmovne r9, r8` with `r8` = `"on"` string
  (VA `0x141f35613`) and `r9` = `"off"` (VA `0x141f35441`), length `4883f203  xor rdx, 3`.
- If the fire map is non-empty, a second line is printed:
  `Pebble.exe:0x140134dca (VA)`: `488d15a697e001  lea rdx, [rip + 0x1e097a6]` -> VA
  `0x141f3e577` = `\x1a§7the nearest fire is at \xc0\x01 \xc0\x01 \xc0` (three f32), printed at
  `0x140134e17` (`e854780e00  call 0x14021c670`).
- `on`/`off` also change the spread simulation (section 3). `off` and `out` remove fire blocks;
  the difference is that `off` also disables future spreading while `out` leaves the flag
  unchanged.
- `mon`/`burn` produce no dedicated feedback - only the same status line.
- No sound/particle/network call exists in `0x1401349e0` (calls: `0x141e5d5e0` format,
  `0x14021c670` chat, `0x141e73530` parse, `0x14088fcc0` comparator, `0x141e1bd40` format,
  `0x1413541b0` dealloc). The literal `sizzle` sits just before the status format at file
  `0x1f3c128` (VA `0x141f3e528`) but no pointer/reference to it was found, so a link to
  `/fire` is UNPROVEN.

## 5. Hidden arguments

- `/fire mon [f32]` - writes the value (default 5.0) to `+0x284` of the nearest record with
  `+0x194 <= 0.0`.
- `/fire burn [f32]` - writes the value (default 5.0) to `client+0xe750`.
- Invalid numeric input silently falls back to 5.0; extra arguments are ignored.
- Unknown subcommands print the status and do nothing else.

## 6. UNKNOWNs

- Meaning of `client+0x39c8` (inferred realm/connection handle from the `-1` compare and the
  multiplayer-only content of the other branch).
- Semantics of `record+0x194` (candidate filter), `record+0x284` (`mon` target),
  `client+0xe750` (burn scale), and the "for ever" value byte.
- Relationship between the `+0xe708` fire map and the `+0x95a0` record array.
- Case sensitivity: the dispatch compares lowercase bytes; whether the chat layer lowercases
  input first is not proven.
- Whether `sizzle` is a fire sound name: no reference found.

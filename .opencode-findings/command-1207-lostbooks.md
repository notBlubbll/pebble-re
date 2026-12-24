# /lostbooks (help entry 69) — Pebble 2026121207

Target (read-only): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Method: static only — PE section parsing, capstone disassembly of targeted ranges, `.pdata`
function boundaries, RIP-relative reference scans, raw string search. No client was attached or
restarted; nothing was written except this file. Addresses are VAs (`0x140...`) unless marked
file offset; quoted instruction text is the exact capstone output.

## Executive summary

`/lostbooks` is a real, purely local client command that inspects the client's lost-book state
and the nearest lost-book shelf entity. The help table advertises it as `/lostbooks`
(`command-inventory-1207.md:115` → `69 /lostbooks  - inspect the lost-book pool`), but the
command dispatcher never compares that spelling: both match chains compare the literal
`"lossbooks"` (double s), built as `"tossbook" - 8` (`0x14006a9d4` / `0x14006b1ab`). The
handler is the `src/lostbooks.rs` function `0x140149250-0x14014ac6b` (`.pdata`), called from
`0x14006dbb6`. It takes optional sub-arguments `shelf`, `chest`, `clear`, `lose`: with no
argument it prints the lost-book count and entries; `shelf` searches the entity storage around
the player's block position for a lost-book shelf and either prints
`§7No shelf near, or no lost book waiting.` or stores the waiting book on the shelf and prints
`§7The shelf at … holds ….` plus `§9§7Lost: …`; `clear` resets the client lost-book state;
`lose` joins the remaining arguments, splits them on `|` and builds a chat message. No privilege,
gamemode or mirror check was found inside the handler; the command sends nothing to a server and
is absent from the 23-name multiplayer command arrays.

## 1. Existence and spelling

- Help table entry 69, `.opencode-findings/command-inventory-1207.md:115`:
  `69 /lostbooks    - inspect the lost-book pool`
- Raw help string in the binary, file offset `0x1f36eb5`:
  `/portalsinspect portals/lostbooksinspect the los` (i.e. the literal `/lostbooks`).
- The dispatcher matches `"lossbooks"`, not `"lostbooks"`. In the 8-byte chain
  (`0x14006a9d4`):
  - `0x14006a9d4  movabs rax, 0x6b6f6f6273736f74` → memory bytes `t o s s b o o k`
  - `0x14006a9e7  add rax, 0xfffff8` → `0x6b6f6f6273736f6c` → `l o s s b o o k`
  - `0x14006a9ed  cmp qword ptr [r14], rax` ; `0x14006a9f8  je 0x14006dbae`
  In the 9-byte chain (`0x14006b1ab`):
  - `0x14006b1ab  movabs rax, 0x6b6f6f6273736f74` ; `0x14006b1b5  add rax, 0xfffff8`
  - `0x14006b1bb  xor rax, qword ptr [r14]` ; `0x14006b1be  movzx ecx, byte ptr [r14 + 8]`
  - `0x14006b1c3  xor rcx, 0x73` ('s') ; `0x14006b1ca  je 0x14006dbae`
  So the recognised token is exactly `lossbooks` (and the 8-char prefix `lossbook` in the
  first chain). `r14` is the slash-stripped command word: the neighbouring arm compares
  `0x14006a9fe  movabs rax, 0x73656968706f7274` (`trophies`) against `[r14]`, matching the
  documented `/trophies` spelling.
- No `"lost"` command compare exists in `.text`. The only `cmp dword ptr [rdx], 0x74736f6c`
  (`lost`) in code is at `0x1412267ad`, inside an unrelated name→code mapper
  (`0x141226789  cmp dword ptr [rdx], 0x7473696c` / `list`, `0x141226795  cmp dword ptr [rdx], 0x656d6163` /
  `came`, `0x1412267a1  cmp dword ptr [rdx], 0x73646562` / `beds`).
- Consequence (static, not runtime-tested): `/lostbooks` as advertised has no dispatch arm;
  `/lossbooks` does. This is a help/dispatcher spelling mismatch in this build.

## 2. Syntax

Advertised: `/lostbooks` with no arguments (help text only says "inspect the lost-book pool").
Handler-side argument parsing (`0x140149250` prologue, `rdx` = `&str` slice, `r8` = count):

- `0x14014928f  cmp rcx, 5` ; `0x140149293  je 0x1401492ea` → 5-letter first argument:
  - `0x1401492ea  mov ecx, 0x6c656873` + `xor r9d, 0x66` → `shelf` → `0x140149613`
  - `0x140149303  mov ecx, 0x73656863` + `xor edx, 0x74` → `chest` → `0x1401497ca`
  - `0x140149319  mov ecx, 0x61656c63` + `xor eax, 0x72` → `clear` → `0x140149cc0`
- `0x140149295  cmp rcx, 4` ; `0x14014929f  cmp dword ptr [rax], 0x65736f6c` (`lose`) →
  `0x1401492ab  dec r8` / `add rdx, 0x10` / `call 0x140df5120` (joins the remaining arguments)
- Anything else (including no argument) falls to `0x14014932f` (pool listing).

Effective grammar: `/lossbooks [shelf|chest|clear|lose <text…>]`.

## 3. Dispatch and routing

- Dispatcher function: `.pdata` `0x685e0-0x73d0d` (VA `0x1400685e0-0x140073d0d`); both match
  chains and the call site are inside it.
- Call block `0x14006dbae`:
  - `0x14006dbae  mov rcx, rsi`
  - `0x14006dbb1  mov r8, qword ptr [rsp + 0x40]`
  - `0x14006dbb6  call 0x140149250`
- Only two branches reach `0x14006dbae` (rel32 branch scan): `0x14006a9f8` and `0x14006b1ca`,
  both the `lossbooks` compares above.
- Local, not multiplayer: the handler reads client state (`client+0x73a0`, `client+0xe628`,
  entity hash at `client+0x8870`) and writes chat through `0x14021c670`; it builds no server
  packet. `/lostbooks` is not in the 23-name multiplayer arrays listed in
  `.opencode-findings/command-inventory-1207.md:136` (`/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`)
  and `:138` (`/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`).
- The two chains look length-partitioned (chain 1 compares 8-byte words such as `tossbook`,
  `gamemode`, `commands`; chain 2 compares 9-byte words with a `[r14+8]` check such as
  `structure`, `worldkind`, `fireflies`), so `lossbooks` (9) hits chain 2 and `lossbook` (8)
  hits chain 1. Exact dispatch key = UNKNOWN.

## 4. Handler and branches

Handler = `.pdata` function `0x149250-0x14ac6b` (VA `0x140149250-0x14014ac6b`); it belongs to
`src/lostbooks.rs`: the panic location referenced at `0x14014a9dd  lea r8, [rip + 0x1df4ba4]`
(= `0x141f3f588`) points at the Location record at `0x141f3f590` =
`4b f5 f3 41 01 00 00 00 | 10 00 00 00 00 00 00 00 | 11 02 00 00 | 24 00 00 00`
(ptr `0x141f3f54b` = `src/lostbooks.rs`, len 16, line `0x211` = 529, col `0x24` = 36).

- Default (`0x14014932f`): `mov rdx, qword ptr [r13 + 0x73a0]` and
  `0x140149336  imul r8, qword ptr [r13 + 0x73a8], 0xe8` (Vec base/len, element size 232), then
  `0x14014934c  call 0x1403a2010`, format at
  `0x14014937a  lea rdx, [rip + 0x1df61b6]` (= `0x141f3f537`) and send at
  `0x1401493b4  call 0x14021c670`. The result is iterated (24-byte elements) and each element
  is formatted and sent as its own chat line (`0x140149494  call 0x141e1bc30`,
  `0x1401494ac  call 0x14021c670`).
- `shelf` (`0x140149613`): reads the player position floats
  `0x140149621  mov rax, qword ptr [r13 + 0xe628]` and `0x140149613  mov eax, dword ptr [r13 + 0xe630]`,
  searches the entity hash (`0x140149640  mov r10, qword ptr [r13 + 0x88a0]`,
  `0x140149630  mov rax, qword ptr [r13 + 0x88b8]`, stride `0x14a0`), calls
  `0x140149b38  call 0x140734da0`, and on `0x140149b49  cmp rdi, -1` / `je 0x140149ca6`
  prints the "no shelf" message. When an entity at the player's block position matches
  (`0x140149c32  cmp r8d, dword ptr [rcx + rbx - 0xc0]` … `0x140149c4f  je 0x14014a3af`), the
  16-byte record at `[rsp+0x1c0]` is appended to the shelf's book Vec
  (`0x14014a3af  mov rax, qword ptr [rbx - 0xa0]` … `0x14014a3e5  movups xmmword ptr [rax + rcx], xmm0`),
  then the "shelf at … holds …" text is laid out at `0x14014a433`
  (`lea rcx, [rip + 0x1df5166]` = `0x141f3f5a0`) and the `Lost:` line at
  `0x14014a6dd  lea rdx, [rip + 0x1df4efe]` (= `0x141f3f5e2`), sent via
  `0x14014a717  call 0x14021c670`.
- `chest` (`0x1401497ca`): computes a position in front of the player from
  `0x1401497ca  movss xmm0, dword ptr [r13 + 0xe64c]` (yaw) and `[r13+0xe628]/[r13+0xe630]`,
  then `0x1401498ba  call 0x1407d5c70` and a similar entity-hash lookup; the printed text and
  exact target semantics are UNKNOWN (no distinct message reference found in this branch).
- `clear` (`0x140149cc0`): builds `[rsp+0x1c0..]` (`0x140149cc0  mov qword ptr [rsp + 0x1c0], 0`,
  `0x140149cd8  mov qword ptr [rsp + 0x1d0], 0`), takes the global at
  `0x140149ce4  mov rbx, qword ptr [rip + 0x1dce40d]` (VA `0x140f160f8`), then resets the client
  lost-book structure: `0x140149dfc  mov qword ptr [r13 + 0x73b0], 0`,
  `0x140149e07  mov qword ptr [r13 + 0x73b8], 1`, `0x140149e12  mov qword ptr [r13 + 0x73c0], 0`,
  zeroed xmm stores to `+0x73c8`…`+0x7408`, `0x140149e6c  mov dword ptr [r13 + 0x7428], 0`,
  `0x140149e77  mov qword ptr [r13 + 0x742c], 0`.
- `lose` (`0x1401492ab`): `0x1401492ab  dec r8` / `0x1401492ae  add rdx, 0x10` /
  `0x1401492c7  call 0x140df5120` (join remaining args), then splits on `|` at
  `0x1401495b0  cmp byte ptr [rax + rdx], 0x7c` and parses each part
  (`0x1401495ee  call 0x140deefd0`), finally building the chat message at
  `0x14014a57c  call 0x140214ce0` and `0x14014a5db  call 0x140ce3b60`. Its effect on the
  book registry is UNKNOWN.

## 5. Gates

- No privilege/gamemode/realm/mirror check in the handler prologue
  (`0x140149250`–`0x14014932f` only saves registers, parses arguments and dispatches).
- The shelf/chest branches assume a live world (player position at `client+0xe628` and entity
  storage at `client+0x8870`); there is no explicit "in world" branch observed before those
  reads.
- Whether the dispatcher (or the caller of `0x1400685e0`) gates the command by session/realm is
  UNKNOWN; no such gate is visible between the `lossbooks` compare and `call 0x140149250`.
- No mirror inventory check (item id `0x1f4`) appears in the handler.

## 6. Lost-book pool / state

- Client lost-book registry: Vec base `[client+0x73a0]`, len `[client+0x73a8]`, element size
  `0xe8` (`0x140149336  imul r8, qword ptr [r13 + 0x73a8], 0xe8`). The surrounding structure
  starts at `client+0x7398` (also passed to `0x140734fd0` at `0x14014a667`) and is reset by
  `clear` at `+0x73b0`…`+0x742c`.
- Second global referenced by `clear`: `[rip+0x1dce40d]` → `0x140f160f8` (a once-initialised
  Arc/Mutex-like pointer: `0x140149ceb  cmp qword ptr [rbx], 0` /
  `0x140149cf1  call 0x141e23fb0` / `0x140149d51  call 0x141e23fb0` /
  `0x140149d85  lea rcx, [rsi + 1]` / `0x140149d89  mov qword ptr [rax], rcx`).
- Shelf entity book list: `[rbx-0xa8]` (ptr) / `[rbx-0xa0]` (len), 32-byte records
  (`0x14014a3cc  shl rcx, 5`).
- Related string identifier (semantics UNKNOWN): `lostbook_destinations` at file `0x2226453`.

## 7. Feedback messages (verbatim bytes)

| VA | bytes (hex) | text |
|---|---|---|
| `0x141f3f537` | `03 c2 a7 37 c0 0d 20 6c 6f 73 74 20 62 6f 6f 6b 28 73 29` | `\x03§7\xc0\x0d lost book(s)` (format used at `0x14014937a`) |
| `0x141f3f55c` | `c2 a7 37 4e 6f 20 73 68 65 6c 66 20 6e 65 61 72 2c …` | `§7No shelf near, or no lost book waiting.` (at `0x140149ca6`) |
| `0x141f3f5a0` | `13 6c 6f 73 74 20 62 6f 6f 6b 20 73 68 65 6c 66 20 61 74 20 c0 01 20 c0 01 20 c0 01` | `\x13lost book shelf at \xc0\x01 \xc0\x01 \xc0\x01` (at `0x14014a433`) |
| `0x141f3f5be` | `c2 a7 37 54 68 65 20 73 68 65 6c 66 20 61 74 20 c0 01 20 c0 01 20 c0 01 20 68 6f 6c 64 73 20 c0 01 2e` | `§7The shelf at \xc0\x01 \xc0\x01 \xc0\x01 holds \xc0\x01.` (at `0x14014a48e`) |
| `0x141f3f5e2` | `09 c2 a7 37 4c 6f 73 74 3a 20 c0 00` | `\x09§7Lost: \xc0\x00` (at `0x14014a6dd`) |

`0xc2 0xa7 0x37` is the project's `§7` colour marker (UTF-8 `§` + `7`); `0xc0 0x01` / `0xc0 0x00`
are placeholder bytes (argument index) whose exact formatter semantics are UNKNOWN. The
adjacent literal `src/lostbooks.rs` is at `0x141f3f54b`.

## 8. Observable effects

- `/lossbooks` (no arg): chat lines — a count line ending in ` lost book(s)` plus one formatted
  line per registry entry.
- `/lossbooks shelf`: either `§7No shelf near, or no lost book waiting.` or the waiting lost
  book is appended to the nearest shelf entity's book list and chat shows the shelf position,
  how many it holds, and the `Lost:` list.
- `/lossbooks clear`: resets the client lost-book registry (`client+0x73b0`…`+0x7428`) to empty.
- `/lossbooks lose <text>`: joins the remaining arguments, splits on `|`, and posts a formatted
  chat message; whether it also inserts a book into the registry is UNKNOWN.
- `/lossbooks chest`: position-based entity lookup in front of the player; output UNKNOWN.

## 9. UNKNOWNs

- Runtime behaviour of the advertised `/lostbooks` spelling (not dispatched according to
  static evidence; not tested live).
- Exact `chest` target and its messages.
- Exact `lose` semantics (fields of the `|`-separated record; registry mutation).
- Meaning of the two dispatcher match chains (length partition is inferred, not proven).
- Whether any outer gate (realm, session, gamemode) exists in the caller of `0x1400685e0`.
- Formatter meaning of `0xc0 <n>` placeholders and `\x03`/`\x09`/`\x13` control bytes.
- Identity of globals `0x140f160f8` and `[rip+0x1dcd7a8]` (`0x140f181ff`) used by `clear`.

## 10. Evidence index

- `.opencode-findings/command-inventory-1207.md:115` → `69 /lostbooks    - inspect the lost-book pool`
- `.opencode-findings/command-inventory-1207.md:136` → `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
- `.opencode-findings/command-inventory-1207.md:138` → `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`
- Pebble.exe `0x14006a9d4` `movabs rax, 0x6b6f6f6273736f74` ; `0x14006a9e7  add rax, 0xfffff8` ;
  `0x14006a9f8  je 0x14006dbae`
- Pebble.exe `0x14006b1ab` `movabs rax, 0x6b6f6f6273736f74` ; `0x14006b1b5  add rax, 0xfffff8` ;
  `0x14006b1be  movzx ecx, byte ptr [r14 + 8]` ; `0x14006b1ca  je 0x14006dbae`
- Pebble.exe `0x14006dbae` `mov rcx, rsi` ; `0x14006dbb6  call 0x140149250`
- Pebble.exe `0x140149250` handler start ; `.pdata` `0x149250-0x14ac6b`
- Pebble.exe `0x1401492ea` shelf compare ; `0x140149303` chest ; `0x140149319` clear ;
  `0x14014929f  cmp dword ptr [rax], 0x65736f6c` lose
- Pebble.exe `0x140149336  imul r8, qword ptr [r13 + 0x73a8], 0xe8` ; `0x14014937a  lea rdx, [rip + 0x1df61b6]`
- Pebble.exe `0x140149b49  cmp rdi, -1` ; `0x140149ca6  lea rdx, [rip + 0x1df58af]`
- Pebble.exe `0x14014a433  lea rcx, [rip + 0x1df5166]` ; `0x14014a48e  lea rdx, [rip + 0x1df5129]` ;
  `0x14014a6dd  lea rdx, [rip + 0x1df4efe]`
- Pebble.exe `0x140149ce4  mov rbx, qword ptr [rip + 0x1dce40d]` ; `0x140149dfc  mov qword ptr [r13 + 0x73b0], 0`
- Pebble.exe file `0x1f36eb5` `/portalsinspect portals/lostbooksinspect the los` ; file `0x1f3d137`
  `03 c2 a7 37 c0 0d 20 6c 6f 73 74 20 62 6f 6f 6b 28 73 29`

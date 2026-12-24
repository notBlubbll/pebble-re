# `/portals` - Pebble slash command, build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build; every address below is the installed
1207 image (`file offset / VA`, image base `0x140000000`; `.text` maps `VA = file + 0x140000C00`,
`.rdata` maps `VA = file + 0x140002400`).

Method: read-only static analysis. Targeted `objdump -d -M intel` ranges on the 1207 image,
small VA reads through `_re/peoff.py`, and the existing help-table inventory. No Binary Ninja
analysis was started, no client/server was attached to or restarted, and no binary, save, asset
or tracked file was modified.

## Executive summary

`/portals` is a real top-level **local** client slash command in 1207: help-table entry 68 is
exactly `/portals` / "inspect portals" (table rows at VA `0x141f39d30`/`0x141f39d40`, strings at
`0x141f3929d`/`0x141f392a5`). The slash-command dispatcher `sub_1400685e0` matches the 7-byte
token at VA `0x14006af64`-`0x14006af77` (`"port"` xor dword[0], `"tals"` xor dword[3]) and jumps
to the inline arm at `0x14007062c` (no separate handler function). The arm walks the client's
portal `Vec` at `client+0x7188`/`client+0x7190` (element size `0xe8`), builds one display string
per portal via `0x14040a310` using the template `portal {0} name {1} far {2} dest {3} making {4}`
(`0x141fc8582`), and prints each string plus a newline to chat through the custom formatter
`0x141e1bc30` and the chat printer `0x14021c670`. It has **no** per-command privilege
(`+0x3790`), Magic-Mirror (`+0x3bc0`), realm-key (`+0x3bc8`), gamemode (`+0xe67c`), mirror or
owner gate, sends no protocol message, and changes no world state. Two outer conditions exist:
the dispatcher is only called when `[rsp+0x80]==0` and `client+0xee16==0`
(`0x14003b6f9`-`0x14003b713`), and a dispatcher-wide `cmp dword [client+0x39c8],-1`
(`0x14006880a`) short-circuits to a printed `<Player> ` template and return (`0x140069e7e`).
The exact Display rendering of each template argument, the mapping of the five printed fields
to `Portal` fields, and the meaning of `client+0x39c8` are UNKNOWN.

## 1. Existence and dispatch

- Built-in help table entry 68 (0-based rows 136/137, 16 bytes per row at VA `0x141f39d30` and
  `0x141f39d40`): row 136 = (`0x141f3929d`, `0x8`) -> `/portals`, row 137 = (`0x141f392a5`,
  `0xf`) -> `inspect portals`. Inventory agrees:
  `.opencode-findings/command-inventory-1207.md:114`:
  `68 /portals                                             - inspect portals`
- Top-level token compare in the dispatcher `sub_1400685e0` (`.pdata` range
  `0x1400685e0`-`0x140073d0d`), VA `0x14006af64`-`0x14006af77`:
  `b8 70 6f 72 74` `mov eax,0x74726f70` ("port"), `41 33 06` `xor eax,[r14]`,
  `b9 74 61 6c 73` `mov ecx,0x736c6174` ("tals"), `41 33 4e 03` `xor ecx,[r14+3]`,
  `09 c1` `or ecx,eax`, `0f 84 af 56 00 00` `je 0x14007062c`.
  `r14` is `args[0].ptr`, so the compare is over bytes 0-6 of the first token.
- The match target `0x14007062c` is an inline arm (no `call` to a dedicated handler); it ends at
  `0x1400707dc` (`e9 80 bf ff ff` `jmp 0x14006c761`) plus the shared loop-exit block
  `0x1400710c9`-`0x1400710e1` (`e9 7b b6 ff ff` `jmp 0x14006c761`).
- `/portals` is **not** in the two static multiplayer command-name arrays
  (`.opencode-findings/command-inventory-1207.md:135-138`:
  `- Array A, file 0x2215ef0 / VA 0x1422182f0:` /
  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat` /
  `- Array B, file 0x2216018 / VA 0x142218418:` /
  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`).
- The command was already listed as pending in `docs/COMMANDS.md:151`:
  `` `/newworld`, `/regen`, `/fly`, `/book`, `/tossbook`, `/portals`, `/lostbooks`, `/locate`, ``
- The source module exists: `_re/extracted/source_modules.txt:590`:
  `   1  src/portal_inspect.rs` (and `docs/WORLD.md:335`:
  ``Modules: `src/portals.rs`, `src/portal_inspect.rs`,``).

## 2. Syntax

- Exact documented syntax is the bare token `/portals` (help row 136, 8 chars); the description
  is `inspect portals` (row 137, 15 chars). No `Usage:` literal for `/portals` was found in
  `.rdata`; unlike `/props` or `/rareloot` there is no error/usage string to quote.
- The arm never reads the argument count or argument array (`[rsp+0x40]` and the arg slice are
  not referenced anywhere in `0x14007062c`-`0x1400707dc` or `0x1400710c9`-`0x1400710e1`), so any
  tokens after `/portals` are ignored by the arm.
- Caveat: the token compare only tests bytes 0-6. A longer first token such as `portalsx`
  satisfies both dword compares; whether an earlier length filter in the dispatcher rejects it
  was not traced -> UNKNOWN.

## 3. Local-vs-multiplayer routing

- The dispatcher `sub_1400685e0` is the local slash-command path. Its only real call site is
  VA `0x14003b7ae` (`e8 2d ce 02 00`) inside the UI function `sub_140035c30`, reached only
  after `cmp BYTE PTR [rbx],0x2f` (`0x14003b79a`: `80 3b 2f`).
- The call is guarded at `0x14003b6f9`:
  `80 bc 24 80 00 00 00 00` `cmp BYTE PTR [rsp+0x80],0x0`;
  `0f 85 82 00 00 00` `jne 0x14003b789`;
  `80 b8 16 ee 00 00 00` `cmp BYTE PTR [rax+0xee16],0x0`;
  `75 74` `jne 0x14003b789`. Only when both are 0 is the dispatcher called.
- The `/portals` arm itself is purely local: its only calls are `0x14040a310` (build display
  strings), `0x141e1bc30` (format one line), `0x14021c670` (chat print), `0x1413541b0` (free)
  and `0x140975ba0` (drop temporary Vec). It stages no protocol entry and writes no client
  field, so in multiplayer it produces local chat output only; whether the server has any
  opinion at all is UNKNOWN (nothing is sent).
- The dispatcher lowercases a copy of the command before comparing (SIMD ASCII-lowercase loop,
  e.g. `0x1400689da`: `66 0f fc e0` `paddb xmm4,xmm0`), so the token compare is
  case-insensitive by construction.

## 4. Gates

Arm ranges scanned for field displacements: `0x14007062c`-`0x14007074a` and
`0x1400710c9`-`0x1400710e1`.

| gate | field | in `/portals` arm | evidence |
|---|---|---|---|
| privilege / owner / test | `client+0x3790` | **absent** | no `90 37 00 00` in the arm ranges |
| Magic Mirror | `client+0x3bc0` | **absent** | no `c0 3b 00 00` |
| realm key | `client+0x3bc8` | **absent** | no `c8 3b 00 00` |
| gamemode | `client+0xe67c` | **absent** | no `7c e6 00 00` |
| UI-state byte | `client+0xee16` | **absent** (outer only) | outer gate `0x14003b70c` |
| dispatcher-wide dword | `client+0x39c8` | **outer only** | `0x14006880a`/`0x140068811` |

- Dispatcher-wide short-circuit at `0x14006880a`: `83 be c8 39 00 00 ff`
  `cmp DWORD PTR [rsi+0x39c8],0xffffffff`; `0x140068811`: `0f 84 67 16 00 00` `je 0x140069e7e`.
  On that path the code checks the input starts with `/` (`0x140069e83`: `80 38 2f`
  `cmp BYTE PTR [rax],0x2f`), formats the template at `0x141f36ac6` (bytes
  `09 3c 50 6c 61 79 65 72 3e 20 00` = literal `<Player> `) and prints it via `0x14021c670`
  (`0x140069f1c`), then returns (`0x140069f2c` `je 0x1400704d7`). Meaning of `client+0x39c8`
  and of the `<Player> ` message: UNKNOWN.
- No permission call exists in the arm; the only branches inside it are loop control:
  `0x140070693` `je 0x1400710d4` (empty portal Vec -> nothing printed),
  `0x1400706d0` `je 0x1400710c9` (iteration end),
  `0x1400706de` `je 0x1400710cc` (record with first qword == -1 ends early),
  `0x140070734` `je 0x1400706c5` (empty formatted string).

## 5. What it inspects and prints

- Inspected data: `client+0x7188` (Vec pointer) and `client+0x7190` (length) with
  `imul r8,QWORD PTR [rax+0x7190],0xe8` (`0x140070638`), i.e. a Vec of 232-byte `Portal`
  records (the `Portal` type is documented at `docs/WORLD.md:332-333`:
  `` `Portal` itself has 13 fields including `stands colour dest book bare closing shut` (`offset 0x1f37292`). ``).
  The arm passes the whole slice (start/end) to `0x14040a310`; there is no filter by realm,
  mirror or owner.
- `0x14040a310` iterates every portal and formats a string with template `0x141fc8582`
  (`0x14040a454`: `48 8d 15 27 e1 bb 01` `lea rdx,[rip+0x1bbe127] # 0x141fc8582`). Raw bytes:
  `07 "portal " c0 06 " name " c0 05 " far " c0 06 " dest " c0 08 " making " c5 <6 bytes> 00`.
  In this custom format language a positive byte is a literal length, `0xc0` is an argument
  placeholder, and `0x00` ends the template (decoder at `0x141e695ab`-`0x141e696e2`), so the
  decoded line is: `portal {0} name {1} far {2} dest {3} making {4}` plus a trailing style
  directive.
- The argument formatters (16-byte `Argument` entries built at `0x14040a3fc`-`0x14040a449`) are
  `0x141e78480`, `0x140deb170`, `0x140deb1d0`, `0x140deb170`, `0x141e77640`; which `Portal`
  fields they read is UNKNOWN.
- Printing loop: each 24-byte record from `0x14040a310` is copied to `[rsp+0x1c0]` and printed
  with template `0x141f36f83` (`0x1400706b7`: `48 8d 3d c5 68 ec 01`
  `lea rdi,[rip+0x1ec68c5] # 0x141f36f83`). Raw bytes there: `c0 01 0a 00` = placeholder,
  literal `"\n"`, end - i.e. each line is `Display(record)` + newline.
- The record layout is (capacity, pointer, length): the formatter stores three qwords
  (`0x141e5d70a`: `mov QWORD PTR [rsi+0x10],rax; movups XMMWORD PTR [rsi],xmm0`), and the
  Display function `0x140352370` reads `mov rax,[rcx+8]; mov rdx,[rcx+0x10]` and tail-calls
  `0x141e7c390` (write-str). The loop's `cmp rax,-1` at `0x1400706da` checks the first qword;
  with capacity first this is a niche-style end marker -> exact record type UNKNOWN.
- Chat output goes through `0x14021c670` (client, text ptr, len), the same chat printer used by
  `/props` and `/gamemode` feedback
  (`.opencode-findings/command-1207-props.md:67-68`:
  `` `41 b8 42 00 00 00` = `mov r8d,0x42`, then `e9 82 85 f3 ff` = `jmp 0x14021c670`, the chat `` /
  `` message printer used by e.g. `/gamemode` feedback). ``).

## 6. Observable effects and feedback messages

- Chat output only: one line per portal of the form `portal ... name ... far ... dest ...
  making ...` followed by a newline. No usage line, no error line, no success line is printed
  by this arm.
- With an empty portal list nothing is printed (`0x140070693` `test rcx,rcx` /
  `je 0x1400710d4`).
- No world state is written: the arm never stores into `client+...`; the temporary Vec is freed
  at loop end (`0x1400710dc` `call 0x140975ba0`; drop code `0x140975ba0` walks 24-byte elements
  with `movabs rdx,0xaaaaaaaaaaaaaaab` and `add rbx,0x18`, then frees the buffer).
- No protocol message is staged (no calls to the `client+0x88a0`/`client+0x88f0` insert helpers
  used by `/props`).
- Related fragments exist in the same string pool but are **not** part of this template (the
  `/portals` template ends at the NUL after `"\n"`): `blocks from under you up: `,
  `; world `, ` wide, shift `, `things waiting beyond: `, `portals close here: ` at
  `0x141f36f87`-`0x141f36fd7`. Their consumers are UNKNOWN (possibly HUD text, not proven).

## 7. Unknowns

| unknown | would resolve it |
|---|---|
| Display rendering/type of each of the five template arguments | decompile the four formatters (`0x141e78480`, `0x140deb170`, `0x140deb1d0`, `0x141e77640`) |
| Which `Portal` fields map to `name`/`far`/`dest`/`making` | field-offset mapping of the `0xe8` Portal record |
| Meaning of `client+0x39c8 == -1` and the `<Player> ` message | trace writers of `+0x39c8`, or runtime test |
| Whether a longer token (`portalsx`) also matches | earlier dispatcher length filter trace |
| Record type of the 24-byte `(qword, &str)` entries | HLIL of `0x14040a310` and `0x140352370` |
| Server-side role (if any) | none observable: the command sends nothing |

## 8. Address index (1207)

| VA | what |
|---|---|
| `0x141f39d30` / `0x141f39d40` | help table rows 136/137 (`/portals`, `inspect portals`) |
| `0x141f3929d` / `0x141f392a5` | help strings `/portals` (8) / `inspect portals` (15) |
| `0x14006af64`-`0x14006af77` | token compare `"port"` + `"tals"` -> `je 0x14007062c` |
| `0x14007062c` | `/portals` arm start |
| `0x140070638` | `imul r8,[client+0x7190],0xe8` |
| `0x14007064e` | `call 0x14040a310` (build per-portal strings) |
| `0x14007070a` | `call 0x141e1bc30` (format line with template `0x141f36f83`) |
| `0x140070724` | `call 0x14021c670` (chat print) |
| `0x1400707dc` / `0x1400710dc` | arm exit jumps to `0x14006c761` |
| `0x141fc8582` | per-portal template `portal {0} name {1} far {2} dest {3} making {4}` |
| `0x141f36f83` | line template `{0}\n` |
| `0x14040a310` | builds 24-byte display records from the Portal slice |
| `0x140352370` | Display fn for a record (reads +8 ptr, +0x10 len) |
| `0x14006880a` / `0x140068811` | `cmp dword [client+0x39c8],-1` / `je 0x140069e7e` |
| `0x14003b6f9`-`0x14003b713` | outer call gate (`[rsp+0x80]==0`, `client+0xee16==0`) |
| `0x14003b7ae` | call of the dispatcher |

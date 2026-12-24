# `/bugs` in Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session and matching). Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`
(its `Pebble.exe` is the older 2026121206 build).

Method: read-only static analysis of the 1207 image with a PE section parser plus Capstone
disassembly (capstone 5.0.7, pefile, both installed locally). No Binary Ninja analysis was started,
no client/server was attached or restarted, no tracked file, binary, save or asset was modified, no
git operation was run. Because the target is a binary, citations are byte offsets
(`file offset / VA`, image base `0x140000000`) with the exact instruction bytes or string bytes
quoted instead of line numbers.

## Executive summary

`/bugs` exists in 1207 as help-table entry 56 ("`/bugs [n | dragon n | on | off | clear]` -
butterflies (or dragonflies) about you; on: whatever the weather") and as a real command in the
local dispatcher chain: `cmp dword ptr [r14], 0x73677562` (`bugs`) at `0x14006a795`
(file `0x69b95`) jumps to the arm at `0x14006d5c1`, which tail-calls the shared FX handler
`0x140051950` and then rejoins the common dispatch epilogue.

The handler is shared with `/fishfx`, `/glassfx` and `/chime` (same function, four-entry
name-length jump table at VA `0x141f1ab58`). For `/bugs` the first argument is classified as
follows: no argument prints the current bug count; a number sets the spawn count (clamped to
**40**); any first argument whose first byte is `d` selects **dragonflies** and takes the count
from the **second** argument (same clamp); the exact strings `on`, `off`, `clear` set the
weather-override byte `client+0x7914` to 1/0 or empty the bug list. There is **no privilege,
gamemode, realm, mirror or owner gate** anywhere in the dispatch path or handler; the only
conditional gates are the argument matching itself and, inside the per-frame update, a
weather/daylight-ish float test that is skipped when the mode byte is 1 ("on").

## 1. Existence and dispatch

- Help entry 56 (78-entry table at file `0x1f370b0` / VA `0x141f394b0`, see
  `.opencode-findings/command-inventory-1207.md:102`). Syntax literal at file `0x1f36b1d`, 38
  bytes, immediately followed by the description:
  `"/bugs [n | dragon n | on | off | clear]butterflies (or dragonflies) about you; on: whatever the wea"`
  (the description continues `...ther`). A byte-identical copy of the strings exists at file
  `0x215604d` (second help-table flavour, table copy at `0x21565f0`).
- Dispatcher compare, file `0x69b95` / VA `0x14006a795`:
  `41 81 3e 62 75 67 73` = `cmp dword ptr [r14], 0x73677562` (`"bugs"` in memory order),
  followed at `0x14006a7a1` / file `0x69ba1` by `0f 84 1a 2e 00 00` = `je 0x14006d5c1`.
- Arm at `0x14006d5c1` / file `0x6c9c1`:
  `48 8b 44 24 40` (`mov rax, [rsp+0x40]`),
  `48 89 44 24 20` (`mov [rsp+0x20], rax`),
  `48 89 f1` (`mov rcx, rsi`), `4c 89 f2` (`mov rdx, r14`), `4d 89 e8` (`mov r8, r13`),
  `4d 89 f9` (`mov r9, r15`), then at `0x14006d5d7` / file `0x6c9d7`
  `e8 74 43 fe ff` = `call 0x140051950`, and at `0x14006d5dc` / file `0x6c9dc`
  `e9 80 f1 ff ff` = `jmp 0x14006c761` (common dispatch epilogue). There is no gate between the
  compare and this call.
- Shared handler entry `0x140051950` / file `0x50d50` (prologue `41 57 41 56 56 57 53`,
  `48 81 ec a0 02 00 00`). It caches the player position from `client+0xe628`/`+0xe630`
  (`0x1400519b5`: `8b 81 30 e6 00 00` = `mov eax, [rcx+0xe630]`;
  `0x1400519c2`: `48 8b 81 28 e6 00 00` = `mov rax, [rcx+0xe628]`) and never touches
  `client+0x3790` (owner), `client+0x3bc0` (mirror) or a gamemode field.
- Command-name dispatch inside the handler: `r8 = name length - 4`, `cmp r8, 3`, jump table at
  VA `0x141f1ab58` (file `0x1f19358`): length 4 -> `0x140051a0e` (`bugs`), length 5 ->
  `0x140051b24` (`chime`), length 6 -> `0x140051a44` (`fish`+`fx`), length 7 -> `0x140051aa3`
  (`glass`+`ssfx`).
- `bugs` compare at `0x140051a0e`: `81 3a 62 75 67 73` = `cmp dword ptr [rdx], 0x73677562`;
  `0x140051a14`: `0f 85 20 01 00 00` = `jne 0x140051b3a`.

## 2. Syntax and all argument forms

The first argument is dispatched by its length: `0x140051a23` `48 83 ff 05` (`cmp rdi, 5`),
`0x140051a27` `0f 87 8f 0b 00 00` (`ja 0x1400525bc`), then a 6-entry jump table at
VA `0x141f1ab68` (file `0x1f19368`): len 0 -> `0x140051a3d`, len 1 -> `0x1400525bc`,
len 2 -> `0x140052556`, len 3 -> `0x140052527`, len 4 -> `0x1400525bc`, len 5 -> `0x1400525a4`.

| form | proof | behaviour |
|---|---|---|
| `/bugs` (no arg) | `0x140051a1a` `4d 85 db` (`test r11, r11`), `0x140051a1d` `0f 84 04 08 00 00` (`je 0x140052227`) | prints the current count: `0x140052227` `48 8b 81 00 79 00 00` (`mov rax, [rcx+0x7900]`, the bug-list length), formats with the literal at VA `0x141f355e9` and prints at `0x14005227e` `e8 ed a3 1c 00` (`call 0x14021c670`). Message text: `§7{} butterflies and dragonflies about.` |
| `/bugs <n>` | len-1/2/3/4/5/default paths all fall to `0x1400525bc` when the keyword does not match; `0x1400525bc` `41 80 3b 64` (`cmp byte ptr [r11], 0x64`) is false for a digit | parses argument 0 as a decimal and spawns that many butterflies |
| `/bugs dragon <n>` | `0x1400525bc` sets `al = (first byte == 'd')`, `0x1400525c0` `0f 94 c0` (`sete al`), `0x1400525c3` `0f b6 d8` (`movzx ebx, al`); `0x1400525cb` `49 39 da` (`cmp r10, rbx`), `0x1400525ce` `76 2f` (`jbe 0x1400525ff`) | dragonfly flag = 1 and the count is taken from argument index 1 |
| `/bugs on` | `0x140052556` `66 41 81 3b 6f 6e` (`cmp word ptr [r11], 0x6e6f`), `0x14005255e` `c6 81 14 79 00 00 01` (`mov byte ptr [rcx+0x7914], 1`) | weather override on; prints the "whatever the weather" message |
| `/bugs off` | `0x140052527`/`0x140052530`/`0x140052535` compare `of`+`f` (`35 6f 66 00 00`, `83 f2 66`), `0x14005253b` `75 7f` (`jne 0x1400525bc`), `0x14005253d` `c6 81 14 79 00 00 00` (`mov byte ptr [rcx+0x7914], 0`) | weather override off; prints the "keep to fine days" message |
| `/bugs clear` | `0x1400525a4` `b8 63 6c 65 61` (`mov eax, 0x61656c63` = `clea`), `0x1400525a9` `41 33 03` (`xor eax, [r11]`), `0x1400525ac` `0f b6 53 04` (`movzx edx, byte [r11+4]`), `0x1400525b1` `83 f2 72` (`xor edx, 0x72` = `r`), `0x1400525b6` `0f 84 4b 02 00 00` (`je 0x140052807`), `0x140052807` `48 c7 81 00 79 00 00 00 00 00 00` (`mov qword ptr [rcx+0x7900], 0`) | empties the bug list (length = 0); prints `§7The bugs are gone.` |

Extensions and edge cases proven by the code (not advertised in the help line):

- **`dragon` is only a first-byte test.** Any first argument starting with `d` (`d`, `dragon`,
  `dragonfly`, `dog`, even `d1`) sets the dragonfly flag, because `0x1400525bc` only compares
  `byte ptr [r11]` with `0x64`. `/bugs d` (argc = 1) then skips the count parse
  (`cmp r10, rbx` with r10 = 1, rbx = 1) and uses the default count 4.
- **Extra arguments are ignored** in every branch (the count parse uses exactly index `rbx`, the
  keyword branches jump straight to the message).
- **Unrecognised non-numeric argument** (e.g. `/bugs abc`) falls through to the numeric parse,
  which fails, leaving the default count 4 (`0x1400525c6` `be 04 00 00 00` = `mov esi, 4`), so it
  spawns 4 butterflies.
- `/bugs on 5`, `/bugs off 5`, `/bugs clear 5` ignore the trailing number.
- An **empty first argument** (`/bugs ` with trailing space) takes the len-0 table slot
  `0x140051a3d` (`31 c0` = `xor eax, eax`, `e9 7f 0b 00 00` = `jmp 0x1400525c3`): dragon = 0,
  numeric parse of an empty string fails -> 4 butterflies.

## 3. Count clamping and numeric parsing

- Count parse: `0x1400525e4` `e8 07 5b fd ff` = `call 0x1400280f0` (shared decimal parser,
  returns `rax = success flag`, `rdx = value`), then `0x1400525ec` `48 83 f8 01` (`cmp rax, 1`),
  `0x1400525f0` `75 0d` (`jne 0x1400525ff`), `0x1400525f2` `48 83 fa 28` (`cmp rdx, 0x28`),
  `0x1400525f6` `be 28 00 00 00` (`mov esi, 0x28`), `0x1400525fb` `48 0f 42 f2`
  (`cmovb rsi, rdx`): **count = min(value, 40)**, and **40 is the default on parse failure only
  when no number was given at all** (`esi` was preset to 4 at `0x1400525c6`).
- `0x1400280f0` accepts a decimal string with an optional leading `+` (consumed for any length),
  rejects `-` for multi-character inputs (only a lone `+`/`-` returns the failure tag), rejects
  non-digits, and switches to an overflow-checked multiply loop for 17+ digit inputs
  (`0x14002812f` `49 83 f9 11` = `cmp r9, 0x11`; `0x14002818a` `49 f7 e1` `mul r9`;
  `0x14002818d` `70 33` `jo 0x1400281c2`). Overflow or any invalid character -> failure ->
  count 4.
- `0` is accepted (`/bugs 0` -> count 0; the spawner returns immediately at `0x1408c74fa`
  `4d 85 c9` `test r9, r9`, `0x1408c74fd` `0f 84 f1 06 00 00` `je 0x1408c7bf4`) and the message
  still prints with count 0.

## 4. Local vs multiplayer routing

- `/bugs` is **not** in the 23-name multiplayer command arrays (VA `0x1422182f0` / `0x142218418`,
  listed in `.opencode-findings/command-inventory-1207.md:135-142`), and it is not one of the
  server-side chat words in `docs/CHAT_RESEARCH.md:20`.
- The whole path is local: it reads the local player position (`client+0xe628`/`+0xe630`), the
  local bug list (`client+0x78f0`), writes the local mode byte, calls the local spawner
  `0x1408c7490`, formats with `0x141e5d5e0` and prints through the local chat printer
  `0x14021c670` (`0x1400526b0` `e8 bb 9f 1c 00`). No network-send call exists in the handler or
  in the spawner/update it calls.
- Therefore the effect is client-local. Whether the server or other players see anything is
  **UNKNOWN** (no send was found, so presumably nothing is transmitted).

## 5. Gates

No privilege, gamemode, realm, mirror or owner check exists between the dispatcher compare and
the handler, or inside the handler. The only gates are:

1. **Argument gate** (section 2): exact `on`/`off`/`clear` by length, first-byte `d` for dragon,
   decimal parse for the count.
2. **Weather/daylight gate inside the per-frame update** `0x1408c4610`, called with
   `&client+0x78f0` from `0x140090a92` (`48 8d 8f f0 78 00 00` = `lea rcx, [rdi+0x78f0]`):
   - `0x1408c524f` `80 79 24 00` = `cmp byte ptr [rcx + 0x24], 0` (this is the `on`/`off`
     mode byte at `client+0x7914`), `0x1408c525d` `74 17` = `je 0x1408c5276`.
   - mode != 0 ("on"): `0x1408c525f` `f3 0f 10 46 20` (`movss xmm0, [rsi+0x20]`, the f32
     timer at `client+0x7910`), `0x1408c526e` `b0 01` (`mov al, 1`) -> always eligible, then
     `jmp 0x1408c52af`.
   - mode == 0 ("off"): `0x1408c5276` `0f 2e 1d 63 8d 6b 01` (`ucomiss xmm3, [0x141f7dfe0]`),
     `0x1408c527d` `0f 86 c6 02 00 00` (`jbe 0x1408c5549`), `0x1408c5283`
     `f3 0f 10 05 59 8d 6b 01` (`movss xmm0, [0x141f7dfe4]`), `0x1408c528b`
     `0f 2e 84 24 50 02 00 00` (`ucomiss xmm0, [rsp+0x250]`), `0x1408c5293` `0f 97 c0`
     (`seta al`). The two constants are f32 `0.45` at VA `0x141f7dfe0` and f32 `0.25` at
     VA `0x141f7dfe4`. So with mode 0 the spawn/keep decision depends on `xmm3 > 0.45` and
     `0.25 > [rsp+0x250]`; what those two floats are (weather intensity? daylight? rain?) is
     **UNKNOWN** - they are incoming arguments of the update call.
3. **Rust bounds checks** in the spawner (list capacity growth) - not user-facing gates.

No check of `client+0x3790`, `client+0x3bc0`, gamemode or realm directory exists in this path.

## 6. Observable effects

- The bug system state lives at `client+0x78f0` (a field-reordered `Vec`-like container plus
  flags). Layout proven by the spawner and the reset code:
  - `+0x00` capacity (`0x1408c763d` reads `[rdi+0x18]` as RNG state; `0x1408c7589`
    `48 6b ce 54` = `imul rcx, rsi, 0x54` element size),
  - `+0x08` data pointer (`0x1408c7585` `48 8b 47 08` = `mov rax, [rdi+8]`),
  - `+0x10` length (`0x1408c760d` `48 89 77 10` = `mov [rdi+0x10], rsi`),
  - `+0x18` RNG state, `+0x20` f32 timer, `+0x24` mode byte (0x7914), `+0x28` next FX struct
    (0x7918).
  The reset/drop code at `0x140228e73`-`0x140228ea5` sets capacity 0, dangling pointer 4
  (`48 c7 83 f8 78 00 00 04 00 00 00`), length 0, timer 0, mode 0
  (`c6 83 14 79 00 00 00`).
- `/bugs <n>` pushes `n` particle records of `0x54` bytes into that list via `0x1408c7490`
  (call at `0x140052627` `e8 64 4e 87 00`; arguments `rcx = &client+0x78f0`
  (`0x140052604` `48 8d 81 f0 78 00 00`), `rdx = client+0x88f0` (`0x14005260b`
  `48 8d 91 f0 88 00 00`), `r8 = &player position`, `r9 = count`, stack byte = dragon flag
  (`0x140052612` `88 5c 24 20` = `mov [rsp+0x20], bl`)). Per element the spawner writes two
  vec3-like pairs at `+0x00`/`+0x0c`, zeros at `+0x18`/`+0x20`, more vec3 pairs at
  `+0x24`/`+0x30`, a 16-byte block at `+0x3c`, a random float at `+0x4c`, the **dragonfly
  flag at `+0x50`** (`0x1408c75fa` `88 54 08 50` = `mov byte ptr [rax+rcx+0x50], dl`) and a
  random byte at `+0x51` (`0x1408c75fe` `44 88 74 08 51`).
- `/bugs on|off` only changes the mode byte and prints a message; it neither spawns nor clears.
- `/bugs clear` sets the length to 0 (`0x140052807`) but leaves the allocation, the mode byte
  and the timer untouched.
- The per-frame update (`0x1408c4610`) ages the timer (`0x1408c5264` `f3 41 0f 5c c5`
  `subss xmm0, xmm13`), applies the weather gate above, and iterates the list from
  `0x1408c52bb` (`488d 4e 18` = `lea rcx, [rsi+0x18]`) for random per-element motion.

## 7. Feedback messages

All are the ASCII text after the colour marker (`C2 A7 37` = `§7`):

| situation | address (file / VA) | length | text |
|---|---|---|---|
| no argument | `0x1f331e9` / `0x141f355e9` | - | `§7{} butterflies and dragonflies about.` |
| spawn success | `0x1f3322b` / `0x141f3562b` | - | `§7{} {} about you.` with `{}` = count, `{}` = `butterflies` (`0x1f33215` / `0x141f35615`) or `dragonflies` (`0x1f33220` / `0x141f35620`), selected at `0x14005263d` `48 0f 45 c8` (`cmovne rcx, rax`) |
| clear | `0x1f33240` / `0x141f35640` | `0x15` (21) | `§7The bugs are gone.` (loaded at `0x140052812`, `41 b8 15 00 00 00` at `0x140052819`) |
| off | `0x1f33255` / `0x141f35655` | `0x31` (49) | `§7Butterflies and dragonflies keep to fine days.` (loaded at `0x140052544`, `41 b8 31 00 00 00` at `0x14005254b`) |
| on | `0x1f33286` / `0x141f35686` | `0x3d` (61) | `§7Butterflies and dragonflies come out whatever the weather.` (loaded at `0x140052565`, `41 b8 3d 00 00 00` at `0x14005256c`) |

The spawn message is built at `0x140052646` (`48 c7 44 24 60 0b 00 00 00`, length 11 for the
noun), formatted at `0x14005269b` (`e8 40 af e0 01` = `call 0x141e5d5e0`) and printed at
`0x1400526b0`. The placeholder encoding in the binary is a marker byte `C0` followed by a tag
byte (`C0 01`, `C0 0B`, `C0 23`), not literal `{}`; the decoded wording above is from the
surrounding plain text.

## 8. Shared code with other FX commands

`0x140051950` is one shared handler for `/bugs`, `/chime`, `/fishfx` and `/glassfx` (name-length
jump table at VA `0x141f1ab58`, section 1). It is **not** the `/fireflies` handler: the name
`fireflies` is 9 bytes, which is outside the 4..7 table and falls to `0x140051b3a`. That tail
counts entries over `client+0x7968`/`0x7980` (`0x140051b3d` `48 8b 91 68 79 00 00`,
`0x140051b41` `48 8b 81 80 79 00 00`) - i.e. the neighbouring FX system at `0x7960` (the
glassfx state, per `0x140051b01` `c6 81 64 79 00 00 02` = `mov byte ptr [rcx+0x7964], 2` in the
glassfx `auto` branch). The bug system (`0x78f0`) and the other FX systems live in one client
struct region; no code sharing with `/fireflies` was proven here.

## 9. Unknowns

- Meaning of the two floats `xmm3` and `[rsp+0x250]` in the weather gate (section 5), and
  therefore what exactly "fine days" tests (rain? snow? daylight?). Would need tracing the
  caller `0x140090a30`-region arguments.
- Whether the bug particles are replicated to other players - no network send was found, but a
  replication path outside this handler is not excluded.
- Exact meaning of the element fields (`+0x3c` block, `+0x4c` random float, `+0x51` random
  byte) - they are particle state, not command semantics.
- Why the mode byte is only ever read through the interior pointer `[rcx+0x24]` inside
  `0x1408c4610`; no other consumer was found by a displacement scan of `.text` (only the three
  writes: `0x14005253f`, `0x140052560`, `0x140228ea7`). Whether a second consumer exists
  elsewhere is UNKNOWN.
- Whether the duplicate help strings at `0x215604d` belong to a second client flavour.

## 10. Quick reference

| item | file offset / VA |
|---|---|
| dispatcher `cmp ..., "bugs"` | `0x69b95` / `0x14006a795` (`41 81 3e 62 75 67 73`) |
| dispatcher `je` to arm | `0x69ba1` / `0x14006a7a1` -> `0x14006d5c1` |
| arm -> shared handler call | `0x6c9d7` / `0x14006d5d7` (`e8 74 43 fe ff`) -> `0x140051950` |
| shared handler entry | `0x50d50` / `0x140051950` |
| name-length jump table | VA `0x141f1ab58` (file `0x1f19358`) |
| bugs name compare | `0x50e0e` / `0x140051a0e` |
| arg-length jump table | VA `0x141f1ab68` (file `0x1f19368`) |
| no-arg count message | `0x140052227`-`0x140052283` |
| `off` branch | `0x140052527`-`0x14005254b` |
| `on` branch | `0x140052556`-`0x14005256c` |
| `clear` branch | `0x1400525a4`-`0x140052819` |
| dragon first-byte test | `0x1400525bc` / `0x1400525c0` |
| count parse + clamp 40 | `0x1400525e4`-`0x1400525fb` |
| decimal parser | `0x1400280f0` |
| spawner | `0x1408c7490` |
| per-frame update / mode read | `0x1408c4610`, mode at `0x1408c524f`, weather constants `0x141f7dfe0` (0.45), `0x141f7dfe4` (0.25) |
| bug state struct | `client+0x78f0` (mode byte `client+0x7914`) |
| help syntax / description | `0x1f36b1d` / `0x141f3801d` (copy `0x215604d`) |

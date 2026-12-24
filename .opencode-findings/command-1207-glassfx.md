# `/glassfx` — Pebble 2026121207

**Target:** `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build; every address below is the 1207 image.

**Method:** read-only static analysis. `pefile` for section mapping, targeted `capstone`
disassembly, and exact string/immediate searches of the installed binary. No Binary Ninja analysis
was started, no client or service was attached to or restarted, and nothing was modified.

**Citation convention:** a PE binary has no line numbers, so exact-address citations are used:
`Pebble.exe:<file offset>` for data bytes and `Pebble.exe:<VA> (VA)` for code, each followed by a
verbatim byte/instruction quote. `.text` is RVA `0x1000` / file `0x400`; `.rdata` is RVA `0x1f19000`
/ file `0x1f16c00`.

## Executive summary

`/glassfx` exists in the 1207 client (help entry 57) and is handled entirely client-side by the big
chat-command dispatcher (`0x1400685e0`–`0x140073d0d` region). Its command word is matched in the
length-7 chain at `0x14006ae8c` (`"glas"`/`"ssfx"` xor compare) and jumps to `0x14006d5c1`, which
calls the handler `0x140051950`. That handler is shared with `/chime` (help entry 58) and with the
undocumented names `bush` and `fishfx`, dispatched by command-word length 4–7.

Accepted forms are `rain`, `snow`, `off`, `auto`, `run [secs]`, `clear`, plus no-argument status.
The command writes a small state struct at `client+0x7960`: `+0x0` f32 level, `+0x4` u8 mode
(0 = rain/off, 1 = snow, 2 = auto), `+0x8` window-face hash container, `+0x48` f32 timer
accumulator. `clear` empties the window-face container. `run [secs]` (default 60 s, clamped to
3600 s) steps the window-weather simulation forward in one go. The only gate found is the
connection/realm branch (`client+0x39c8 == -1`), i.e. local-world only; there is no
privilege/owner, mirror or gamemode check.

## 1. Existence and syntax

### 1.1 Help-table entry 57

The help UI entry is in `.rdata` at `Pebble.exe:0x1f36b85` (VA `0x141f38f85`), inside the
78-entry `(syntax, description)` text run:

- `b'/glassfx [rain|snow|off|auto|run secs|clear]weather on the windows near you, whatever the sky; run: it goes on that long at once/chime [wind w]'`

A second, identical copy of that help text exists at `Pebble.exe:0x21560b5` (VA `0x1421584b5`,
`.rdata`). Its consumer is not identified (UNKNOWN; likely a second command list/autocomplete
table).

### 1.2 Usage text

`Pebble.exe:0x1f3315a` (VA `0x141f3555a`):

- `b'...\xc2\xa7cUsage: /glassfx <rain|snow|off|auto|run secs|clear>\x00'`

The usage text is the tail of the status format string (§5.3), not a separately referenced
literal — no `lea` in `.text` targets it directly.

### 1.3 Subcommand word list

`Pebble.exe:0x1f33039` (VA `0x141f35439`): `b'rainsnowoffclear'` — the accepted words concatenated,
followed by the feedback strings. Its consumer is not identified (UNKNOWN).

## 2. Dispatch and routing

### 2.1 Dispatcher and connection branch

- `Pebble.exe:0x14006880a (VA)`: `83bec8390000ff  cmp dword ptr [rsi + 0x39c8], -1`
- `Pebble.exe:0x140068811 (VA)`: `0f8467160000  je 0x140069e7e`

The `je` branch (handle `== -1`) is the local-world branch; the fall-through branch handles the
multiplayer command set only (the 23 names in the two static arrays, per
`.opencode-findings/command-dispatch-1207.md` and `command-1207-fire-waterfx.md`). The `/glassfx`
chain at `0x14006adbc`–`0x14006b039` lies inside the local branch (address > `0x140069e7e`).

### 2.2 Command-name match (length-7 chain)

- `Pebble.exe:0x14006ae8c (VA)`: `b8676c6173   mov eax, 0x73616c67` (`"glas"`)
- `Pebble.exe:0x14006ae91 (VA)`: `413306       xor eax, dword ptr [r14]`
- `Pebble.exe:0x14006ae94 (VA)`: `b973736678   mov ecx, 0x78667373` (`"ssfx"`)
- `Pebble.exe:0x14006ae99 (VA)`: `41334e03     xor ecx, dword ptr [r14 + 3]`
- `Pebble.exe:0x14006ae9d (VA)`: `09c8         or eax, ecx`
- `Pebble.exe:0x14006ae9f (VA)`: `0f841c270000 je 0x14006d5c1`

### 2.3 Call site

- `Pebble.exe:0x14006d5c1 (VA)`: `488b442440   mov rax, qword ptr [rsp + 0x40]`
- `Pebble.exe:0x14006d5cb (VA)`: `4889f1       mov rcx, rsi` (client)
- `Pebble.exe:0x14006d5ce (VA)`: `4c89f2       mov rdx, r14` (command word)
- `Pebble.exe:0x14006d5d1 (VA)`: `4c89e8       mov r8, r13` (command-word length)
- `Pebble.exe:0x14006d5d4 (VA)`: `4c89f9       mov r9, r15` (args slice)
- `Pebble.exe:0x14006d5d7 (VA)`: `e874430000   call 0x140051950`

### 2.4 Handler and shared name dispatch

Handler `0x140051950`–`0x140051d71` (single `ret` at `0x140051d71`). It dispatches on command-word
length:

- `Pebble.exe:0x1400519dd (VA)`: `4983e804     sub r8, 4`
- `Pebble.exe:0x1400519e1 (VA)`: `4983f803     cmp r8, 3`
- `Pebble.exe:0x1400519e5 (VA)`: `0f8612000000 jbe 0x1400519fd`
- `Pebble.exe:0x1400519fd (VA)`: `488d051491ec01 lea rax, [rip + 0x1ec9154]` (jump table at `0x141f1ab58`)
- `Pebble.exe:0x140051a0b (VA)`: `ffe0         jmp r8`

The same handler matches, against `[rdx]` (command word):

| length | name | match address | evidence |
|---|---|---|---|
| 4 | `bush` | `0x140051a0e` | `813e62757368  cmp dword ptr [rdx], 0x73677562` (`"bush"`) |
| 6 | `fishfx` | `0x140051a44` | `b8 66697368  mov eax, 0x68736966` then `xor edx, 0x7866` (`"fx"`) |
| 7 | `glassfx` | `0x140051aa3` | `b8 676c6173  mov eax, 0x73616c67`, `xor r8d, 0x78667373`, `or r8d, eax` |
| 5 | `chime` | `0x140051b24` | `b8 6368696d  mov eax, 0x6d696863`, `xor edx, 0x65` (`"e"`) |

`bush` and `fishfx` are not in the help table; whether they are real commands in this build is
UNKNOWN (the handler accepts them, but their dispatcher chains were not traced).

For `glassfx`, the argument-count/length dispatch is:

- `Pebble.exe:0x140051ac4 (VA)`: `4883ff03     cmp rdi, 3` → `je 0x140052309`
- `Pebble.exe:0x140051ace (VA)`: `4883ff05     cmp rdi, 5` → `je 0x140052288`
- `Pebble.exe:0x140051ad8 (VA)`: `4883ff04     cmp rdi, 4` → `jne 0x140051b3a` (status)

(`rdi` = length of args[0], set at `0x1400519d9`: `488b4a08 mov rcx, qword ptr [rdx + 8]`.)

### 2.5 Local vs multiplayer

`/glassfx` is reachable only through the `client+0x39c8 == -1` branch (§2.1). The other branch
matches only the multiplayer command names; unmatched names there print
`That command is unavailable in this session.` (`0x141f43762`, per
`command-1207-fire-waterfx.md` §2.1). The handler performs no network send: all feedback goes
through chat queue append `0x14021c670`. Whether a server implements its own `/glassfx` is outside
this client analysis (UNKNOWN).

## 3. Gates

| gate | result | evidence |
|---|---|---|
| realm/connection (`client+0x39c8`) | **YES** — local branch only | `0x14006880a` `cmp dword ptr [rsi + 0x39c8], -1`; `0x140068811` `je 0x140069e7e` |
| privilege / owner (`client+0x3790`) | none found | the path blocks (`0x14006ae8c`–`0x14006ae9f`, `0x14006d5c1`–`0x14006d5dc`) and the handler `0x140051950`–`0x140051d71` contain no read of `+0x3790` |
| mirror (`client+0x3bc0`) | none found | no read of `+0x3bc0` on this path |
| gamemode / spectator | none found | no gamemode field read on this path |
| other | `client+0x7fe0 == -1` read in the `run` path | `0x14005238c` `4883bfe07f0000ff cmp qword ptr [rbx + 0x7fe0], -1`; `0x140052394` `0f94c1 sete r9b`; meaning of `+0x7fe0` is UNKNOWN |

No syntax gate beyond exact argument-length matching.

## 4. Argument forms, state writes and messages

All writes are into the struct at `client+0x7960` (`rcx` = client at handler entry).

| form | branch / match | state writes | message |
|---|---|---|---|
| none | `0x140051a1d` `je 0x140052227` for `bush`… for glassfx `0x140051ac2` `jne 0x140051b3a` | none (read-only status) | status line (§5.3) |
| `rain` | `0x140051ade` `813e7261696e cmp dword ptr [r11], 0x6e696172`; `0x140051ae5` `je 0x1400526d1` | `0x1400526d1` `c7816079 000000000 0000803f mov dword ptr [rcx + 0x7960], 0x3f800000` (1.0f); `0x1400526db` `c6876479 000000 mov byte ptr [rcx + 0x7964], 0`; `0x1400526e2` `c781a879 000000000000 mov dword ptr [rcx + 0x79a8], 0` | `0x141f354c6` `b'\xc2\xa77Rain on every window near you.'` (len `0x21`) |
| `snow` | `0x140051aeb` `813e736e6f77 cmp dword ptr [r11], 0x776f6e73`; `0x140051af2` `je 0x1400527b8` | `0x1400527b8` `mov dword ptr [rcx + 0x7960], 0x3f800000`; `0x1400527c2` `mov byte ptr [rcx + 0x7964], 1`; `0x1400527c9` `mov dword ptr [rcx + 0x79a8], 0` | `0x141f354a5` `b'\xc2\xa77Snow on every window near you.'` (len `0x21`) |
| `auto` | `0x140051af8` `813e6175746f cmp dword ptr [r11], 0x6f747561`; `0x140051aff` `jne 0x140051b3a` | `0x140051b01` `c6876479 000002 mov byte ptr [rcx + 0x7964], 2`; `0x140051b08` `mov dword ptr [rcx + 0x79a8], 0` | `0x141f35449` `b'\xc2\xa77The windows get the real weather again.'` (len `0x2a`) |
| `off` | `0x140052309` `0fb6 07` + `0f66`/`66` xor compare; `0x14005231d` `je 0x140052577` | `0x140052577` `mov dword ptr [rcx + 0x7960], 0`; `0x140052581` `mov byte ptr [rcx + 0x7964], 0`; `0x140052588` `mov dword ptr [rcx + 0x79a8], 0` | `0x141f35473` `b'\xc2\xa77No weather on the windows (it dries and melts).'` (len `0x32`) |
| `run [secs]` | `0x140052323` `0fb6 07` + `0f72`/`6e` xor compare; `0x140052337` `jne 0x140051b3a` | simulates forward (§4.1); no direct field store in the command path | none |
| `clear` | `0x140052288` `b8636c6561 mov eax, 0x61656c63` + `xor edx, 0x72`; `0x14005229a` `jne 0x140051b3a` | `0x1400522a0` `4881c16879 0000 add rcx, 0x7968`; `0x140052304` `e917180200 jmp 0x140a41b20` (container clear) | none |

Any other argument (including a wrong length) silently prints the status line at `0x140051b3a`.

### 4.1 `run [secs]`

- `Pebble.exe:0x14005233d (VA)`: `4889cb       mov rbx, rcx`
- `Pebble.exe:0x140052340 (VA)`: `488d8e200e0000 lea rsi, [rcx + 0xe620]`
- `Pebble.exe:0x140052347 (VA)`: `f30f1035fd87ec01 movss xmm6, dword ptr [rip + 0x1ec87fd]` → `0x141f1ab4c` = **60.0f** default
- `Pebble.exe:0x14005234f (VA)`: `4983fa02     cmp r10, 2`
- `Pebble.exe:0x14005235d (VA)`: `e8ce010000   call 0x141e73530` (parse args[1] as f32)
- `Pebble.exe:0x14005236e (VA)`: `f30f35da87ec01 minss xmm6, dword ptr [rip + 0x1ec87da]` → `0x141f1ab50` = **3600.0f** max
- `Pebble.exe:0x14005238c (VA)`: `4883bfe07f0000ff cmp qword ptr [rbx + 0x7fe0], -1`
- `Pebble.exe:0x140052398 (VA)`: `488db360790000 lea rsi, [rbx + 0x7960]`
- `Pebble.exe:0x1400523c1 (VA)`: `e8ea260700   call 0x1407c4ab0`
- `Pebble.exe:0x1400523cc (VA)`: `e8af660700   call 0x1407c8a80`

`0x1407c8a80` runs the window-weather step in a loop until the requested seconds elapse:

- `Pebble.exe:0x1407c8aa1 (VA)`: `0f2ec1       ucomiss xmm1, xmm8` / `jbe 0x1407c8afb`
- `Pebble.exe:0x1407c8aeb (VA)`: `e820ddffff   call 0x1407c6810`
- `Pebble.exe:0x1407c8af0 (VA)`: `f344 0f58c7  addss xmm8, xmm7`
- `Pebble.exe:0x1407c8af5 (VA)`: `410f2ef0     ucomiss xmm6, xmm8` / `0f87… ja 0x1407c8ad0`

This matches the help text “run: it goes on that long at once”. `xmm7` is a fixed step constant
(read at `0x1407c8ac2` from `[rip + 0x17a8716]`); its value was not resolved (UNKNOWN).

## 5. State, observable effects, feedback

### 5.1 State fields (struct base `client+0x7960`)

| offset | type | written by | read by |
|---|---|---|---|
| `+0x00` (`0x7960`) | f32 level | rain/snow = `1.0f`, off = `0.0f` | status `0x140051bd1` `488d9160790000 lea rdx, [rcx + 0x7960]`; update `0x140228ce6` `lea rcx, [rsi + 0x7960]`; render `0x140090a51` `lea rcx, [rdi + 0x7960]` |
| `+0x04` (`0x7964`) | u8 mode | rain/off = 0, snow = 1, auto = 2 | only writers proven; readers go through the struct pointer (UNKNOWN) |
| `+0x08` (`0x7968`) | window-face hash container (192-byte elements) | `clear` → `0x140a41b20` | status `0x140051b3a` `488b9168790000 mov rdx, qword ptr [rcx + 0x7968]`; copy `0x140ae781e` `4881c16879 0000 add rcx, 0x7968` |
| `+0x20` (`0x7980`) | usize element count | container | status `0x140051b44` `488b8180790000 mov rax, qword ptr [rcx + 0x7980]` |
| `+0x48` (`0x79a8`) | f32 timer accumulator | rain/snow/off/auto = 0 | update `0x140228caa` `f30f1086a8790000 movss xmm0, dword ptr [rsi + 0x79a8]`; `0x140228cc3` store back; `0x140228cd0` `mov dword ptr [rsi + 0x79a8], 0x3f000000` (reset to 0.5f) |

### 5.2 Observable effects

- `rain`/`snow` set the level to 1.0 and the mode byte, `off` zeroes all three scalars, `auto`
  restores real weather (mode 2), `clear` empties the window-face container.
- The window-face update `0x140228caa`–`0x140228d30` accumulates `+0x48`, resets it to 0.5 s, and
  calls `0x1407c4ab0` with `&client+0x7960`; `0x140228d3c` `lea rcx, [rsi + 0x7960]` then calls
  `0x1407c6810` (the same step function `run` uses).
- The renderer path `0x140090a8d` `call 0x1407c3500` receives `&client+0x7960` at `0x140090a51`.
- The handler also reads the window grid extents at entry:
  `0x1400519b5` `8b81 30e60000 mov eax, dword ptr [rcx + 0xe630]` and
  `0x1400519c2` `488b81 28e60000 mov rax, qword ptr [rcx + 0xe628]` (two floats; exact meaning
  UNKNOWN).

### 5.3 Status output (no args / unknown arg)

`0x140051b3a` iterates the container using control bytes at `[client+0x7968]`, element stride
`0xc0` (`0x140051b7f` `lea r11, [rdi + rdi*2]`; `0x140051b83` `48c1e306 shl r11, 6`), counting
elements with a positive float at bucket offset `+0xb0`
(`0x140051b87` `f30f108c1a10ffffff movss xmm1, dword ptr [rdx + r11 - 0x10]`), and formats:

- `Pebble.exe:0x140051cd5 (VA)`: `488d15 1238e201 lea rdx, [rip + 0x1ee3812]` → `0x141f354e7`, the
  format string
  `b'\x03\xc2\xa77\xc0\x18 window faces near you, \xc0\x11 in the weather (\xc0\x08 drops, \xc0\x0f flakes, frost \xc5 …, pile \xc5 …;px). \xc2\xa7cUsage: /glassfx <rain|snow|off|auto|run secs|clear>'`

`\xc0` bytes are argument markers and `\xc5` marks f32 arguments (frost, pile). The four float
counts come from `0x1407c8720` (`0x140051bf3` `e828cb2700 call 0x1407c8720`). The exact
derivation of drops/flakes/frost/pile is UNKNOWN.

### 5.4 Feedback messages (all through `0x14021c670`)

| form | VA | text |
|---|---|---|
| rain | `0x141f354c6` | `§7Rain on every window near you.` |
| snow | `0x141f354a5` | `§7Snow on every window near you.` |
| auto | `0x141f35449` | `§7The windows get the real weather again.` |
| off | `0x141f35473` | `§7No weather on the windows (it dries and melts).` |
| clear, run | — | no chat message |

## 6. UNKNOWNs

- Exact mode-byte semantics (`0x7964`: 0 rain/off, 1 snow, 2 auto is inferred from the writes; the
  real-weather branch for `auto` was not traced).
- Meaning of the `+0x48` timer (`0x79a8`) and the 0.5 s reset constant.
- Meaning of `client+0x7fe0` (compared with `-1` in `run` and in the update loop).
- Whether `bush` and `fishfx` are real commands in this build.
- Consumer of the duplicate help text at `0x1421584b5` and of the word list `rainsnowoffclear`.
- The fixed step constant in `0x1407c8a80` and the precise shader/particle rendering of window
  weather.
- Whether `run` can change the mode byte indirectly through `0x1407c4ab0` (not proven either way).
- Whether any server implements its own `/glassfx`.

# `/time` in Pebble build 2026121207 - local form, hidden aliases, realm/operator form

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-checked in this session with `Get-FileHash`). The `Pebble.exe` in the repo root is the
older 2026121206 build; every address below is for the installed 1207 image.

Method: read-only static analysis with `objdump` (mingw binutils) over the installed
binary, PE section/import parsing and byte scans with Python (read-only), plus the
existing inventory and findings files. No Binary Ninja analysis was started, no
client/server was attached or restarted, and nothing was written to the binary,
saves, assets or tracked files. Only temp disassembly listings under
`C:\Users\User\AppData\Local\Temp\opencode` were produced.

**Citation convention.** `Pebble.exe(1207):0xVA` = full image-base virtual address
(image base `0x140000000`) in the installed binary; file offset = VA - `0x140000c00`
for `.text`, VA - `0x140002400` for `.rdata`. Quoted instructions are verbatim
`objdump` lines; quoted string bytes are verbatim from the file. `§x` is the project
convention for a color code (the binary stores `c2 a7` + letter); `\xc0\xNN` inside a
string is a format-placeholder marker (encoding not decoded).

## Executive summary

- `/time` exists in 2026121207 in **two routing layers** inside the chat dispatcher
  `0x1400685e0-0x140073d0d`: a generic/local chain (`/time` at `0x14006a6ae` ->
  `0x14006ba8e` -> handler `0x14007eca0`) and an operator/realm block (`/time` at
  `0x140068e8a` -> ... -> handler `0x1400ddfb0`).
- **Local handler `0x14007eca0`** has **no privilege/gamemode/realm/mirror gate** in the
  traced code. It parses the argument, then writes the client world clock directly:
  `movsd %xmm2,0xe950(%rsi)` (`0x14007ee15`). It also prints `§7Time set to <n>.`,
  `§7Added <n> to the time.` or `§7Day <d>, time <t>.`.
- Accepted argument words (parser `0x140029780`, help only documents
  `day|noon|night|midnight|n`): `day`/`morning` = 1000, `noon` = 6000,
  `sunset`/`evening` = 12000, `night` = 13000, `midnight` = 18000,
  `dawn`/`sunrise` = 23000, and any Rust `f64` literal. `query` (or no argument) prints
  the current day/time; a single bare value is treated as `set`.
- **`/day` and `/night` are hidden aliases** of `/time set day` / `/time set night` in
  both chains: each synthesises the 2-element argument slice `["set","day"]`
  (`0x141f37588`) or `["set","night"]` (`0x141f37568`) and calls the same `/time`
  handler. The dispatcher literals `0x68259` (`/day`) and `0x68266` (`/night`) are
  confirmed in the realm block; the local chain compares the unslashed words
  `day`/`night` instead.
- **Realm/operator form**: `/time` is in the static command pool (array B) and the
  operator help line (`Operator: /time set <day|noon|night|number> · /weather ... (for
  everyone in your realm)`). The realm route pre-gates on the game-mode byte
  `client+0x5ec8` (`==1` for `/day`/`/night`, `!=0` for `/time`/`/weather`),
  `client+0x3878 == 1`, and a realm-id/`0x1411a8390` check; handler `0x1400ddfb0` then
  runs its own gate chain (realm key equality, a string check at `0x7fe0` vs
  `0x7860/0x7868`, `0x8028`, and a double from `0x14018be40`). On success it prints
  `§7Time set to <n> for everyone here.` / `§7Added <n> to the time for everyone here.`
  and sends a typed client command with variant tag `0x5c` through
  `client+0x680`.
- No Magic Mirror (`client+0x3bc0`) check appears anywhere in the `/time` code.

## 1. Existence and exact syntax strings in 1207

### 1.1 Help-table entries 19 and 20 (local help list)

The help table is 78 `(ptr,len)` `&str` pairs at `0x141f394b0` (entry N = rows 2N,
2N+1). Parsed directly from 1207:

- entry 19 syntax `0x141f3853f`, 37 bytes:
  `/time set <day|noon|night|midnight|n>`
- entry 19 description `0x141f38564`, 19 bytes: `set the time of day`
- entry 20 syntax `0x141f38577`, 13 bytes: `/time add <n>`
- entry 20 description `0x141f38584`, 17 bytes: `move time forward`

This matches the inventory:

> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\command-inventory-1207.md:65`
> `19 /time set <day|noon|night|midnight|n>                 - set the time of day`
> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\command-inventory-1207.md:66`
> `20 /time add <n>                                        - move time forward`

The second help-table copy (`0x1421589f0`) holds the same two entries at
`0x142157a6f` (37 bytes) and `0x142157aa7` (13 bytes).

`/day` and `/night` are **not** help entries - they are hidden aliases (section 2.4).

### 1.2 Usage and feedback literals

| literal | VA / length | exact bytes (verbatim) |
|---|---|---|
| local usage set | `0x141f3a099`, `0x34` | `§cUsage: /time set <day\|noon\|night\|midnight\|number>` |
| local usage add | `0x141f3a03a`, `0x1c` | `§cUsage: /time add <number>` |
| local set feedback | `0x141f3a070` | `\x0f§7Time set to {\x01}.` |
| local add feedback | `0x141f3a020` | `\t§7Added {\x0d} to the time.` |
| local query feedback | `0x141f3a084` | `\x07§7Day {\x07}, time {\x01}.` |
| realm set feedback | `0x141f3c2c2` | `\x0f§7Time set to {\x13} for everyone here.` |
| realm add feedback | `0x141f3c296` | `\t§7Added {\x1f} to the time for everyone here.` |
| realm refused (hours) | `0x141f3c2e8`, `0x22` | `§cThis world keeps its own hours.` |
| realm refused (time) | `0x141f3c30a`, `0x22` | `§cThe time can't be changed here.` |
| weather refused | `0x141f3c37d`, `0x25` | `§cThe weather can't be changed here.` |

Note the help table says `<...|n>` while the usage toast says `<...|number>`; both mean
one numeric value (the parser accepts full `f64`).

### 1.3 Operator help line

`0x141f45005`, 113 bytes (`0x71`), printed by `sub_1402f2f00`:

> `Operator: /time set <day|noon|night|number> · /weather <clear|rain|storm|snow|auto> (for everyone in your realm)`

This is the line cited by the inventory:

> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\command-inventory-1207.md:216`
> `- `Operator: /time set <day|noon|night|number> · /weather <clear|rain|storm|snow|auto> (for everyone in your realm)``

### 1.4 Static command pool and session command list

`/time` is in the second static name pool (array B) at `0x142218418`:

> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\command-inventory-1207.md:138`
> `  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather``

The `/time` `&str` itself is `0x142218441`, length 5 (`/weather` at `0x142218446`,
length 8). The session command list builder `0x14118cfc0` appends them only when
`client+0x5848 != 0` and `client+0x31f8 == 1`:

`Pebble.exe(1207):0x14118d163`
```
14118d163:	80 bf f8 31 00 00 01 	cmpb   $0x1,0x31f8(%rdi)
14118d16a:	75 50                	jne    0x14118d1bc
```
`Pebble.exe(1207):0x14118d18a`
```
14118d18a:	4c 8d 05 b0 b2 08 01 	lea    0x108b2b0(%rip),%r8        # 0x142218441
14118d195:	48 c7 44 08 08 05 00 	movq   $0x5,0x8(%rax,%rcx,1)
```
(`0x31f8` is a permission-like byte whose exact meaning is UNKNOWN; the same finding
was made for `/gamemode`'s neighbours.)

## 2. Dispatch and routing

The chat-send path intercepts text starting with `/` and calls the dispatcher
`0x1400685e0` (cited from prior research; the dispatcher bounds
`0x1400685e0-0x140073d0d` come from `.pdata`):

> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\command-1207-gamemode.md:141`
> `> `0x14003b7ae e82dce0200 call 0x1400685e0``

### 2.1 Generic/local chain: `/time` -> `0x14006ba8e` -> `0x14007eca0`

Inside the dispatcher, the generic first-token chain matches the **unslashed** word
`time` (r14 points at the token without `/`):

`Pebble.exe(1207):0x14006a6ae`
```
14006a6ae:	41 81 3e 74 69 6d 65 	cmpl   $0x656d6974,(%r14)
14006a6b5:	0f 84 d3 13 00 00    	je     0x14006ba8e
```
(the 4-byte immediate `74 69 6d 65` is the `time` literal at file `0x69ab0`, the
inventory's "Main chain" entry.)

`Pebble.exe(1207):0x14006ba8e`
```
14006ba8e:	48 89 f1             	mov    %rsi,%rcx
14006ba91:	e8 0a 32 01 00       	call   0x14007eca0
```
`rsi` is the client state; `rdx` (argument slice) and `r8` (argument count) are
already in the dispatcher's registers when the call is made.

### 2.2 Realm/operator block: length switch -> `/time` -> handler `0x1400ddfb0`

Later in the same dispatcher, after the realm/operator command block, a command
string is dispatched by length (4..8) through a relative jump table at
`0x141f1b9fc`:

`Pebble.exe(1207):0x140068e31`
```
140068e31:	48 8d 43 fc          	lea    -0x4(%rbx),%rax
140068e35:	48 83 f8 04          	cmp    $0x4,%rax
140068e39:	0f 87 b0 00 00 00    	ja     0x140068eef
140068e47:	48 8d 0d ae 2b eb 01 	lea    0x1eb2bae(%rip),%rcx        # 0x141f1b9fc
140068e4e:	48 63 04 81          	movslq (%rcx,%rax,4),%rax
140068e52:	48 01 c8             	add    %rcx,%rax
140068e55:	ff e0                	jmp    *%rax
```
Decoded entries: index 0 (len 4) -> `0x140068e57` (`/day`), index 1 (len 5) ->
`0x140068e8a` (`/time`), index 2 (len 6) -> `0x140068e65` (`/night`), index 3
(len 7) -> `0x140068eef` (default), index 4 (len 8) -> `0x140068e9e` (`/weather`).

`/time` comparison (immediate `2f 74 69 6d` + `65`):

`Pebble.exe(1207):0x140068e8a`
```
140068e8a:	b8 2f 74 69 6d       	mov    $0x6d69742f,%eax
140068e8f:	33 07                	xor    (%rdi),%eax
140068e91:	0f b6 4f 04          	movzbl 0x4(%rdi),%ecx
140068e95:	83 f1 65             	xor    $0x65,%ecx
140068e98:	09 c1                	or     %eax,%ecx
140068e9a:	74 11                	je     0x140068ead
```
On match, after the gates (section 4.1) the length re-check block calls the handler:

`Pebble.exe(1207):0x140069bec`
```
140069bec:	48 8b 94 24 88 01 00 	mov    0x188(%rsp),%rdx
140069bf4:	e8 b7 43 07 00       	call   0x1400ddfb0
```
(A `call 0x1400ddfb0` also exists at `0x140069bf4`; for `/day` and `/night` the
argument slice is preloaded before the same call.)

### 2.3 `/weather` shares this block (out of scope)

`/weather` (len 8, compare `movabs $0x726568746165772f` at `0x140068e9e`) reaches the
same gates and then calls `0x1400de740`:

`Pebble.exe(1207):0x140069059`
```
140069059:	e8 e2 56 07 00       	call   0x1400de740
```
`0x1400de740` is therefore the `/weather` handler, not a `/time` handler. It prints
`§cThe weather can't be changed here.` (`0x1400de980` -> `0x141f3c37d`, `0x25`).

### 2.4 `/day` and `/night` aliases (confirmed)

**Realm block** - the literals named in the inventory are exactly these compares:

`Pebble.exe(1207):0x140068e57` (file `0x68259`)
```
140068e57:	81 3f 2f 64 61 79    	cmpl   $0x7961642f,(%rdi)
140068e5d:	0f 85 8c 00 00 00    	jne    0x140068eef
```
`Pebble.exe(1207):0x140068e65` (file `0x68266`)
```
140068e65:	b8 2f 6e 69 67       	mov    $0x67696e2f,%eax
140068e6a:	33 07                	xor    (%rdi),%eax
140068e6c:	0f b7 4f 04          	movzwl 0x4(%rdi),%ecx
140068e70:	81 f1 68 74 00 00    	xor    $0x7468,%ecx
140068e76:	09 c1                	or     %eax,%ecx
140068e78:	75 75                	jne    0x140068eef
```
Both then run the gates and, in the length block, build the argument slice:

`Pebble.exe(1207):0x140069bcf` (`/night`)
```
140069bc9:	41 b8 02 00 00 00    	mov    $0x2,%r8d
140069bcf:	48 8d 15 92 d9 ec 01 	lea    0x1ecd992(%rip),%rdx        # 0x141f37568
140069bd6:	eb 1c                	jmp    0x140069bf4
```
`Pebble.exe(1207):0x14006bdcc` (`/day`)
```
14006bdc6:	41 b8 02 00 00 00    	mov    $0x2,%r8d
14006bdcc:	48 8d 15 b5 b7 ec 01 	lea    0x1ecb7b5(%rip),%rdx        # 0x141f37588
14006bdd3:	e9 1c de ff ff       	jmp    0x140069bf4
```
`0x141f37568` = `[{0x141f37562,"set"},{0x141f3195a,5}]` and `0x141f37588` =
`[{0x141f37562,"set"},{0x141f31950,3}]`; `0x141f31950` begins the run
`daymorningnightall`, so the two slices are `["set","night"]` and `["set","day"]`.

**Local chain** - the same aliases use the unslashed words:

`Pebble.exe(1207):0x14006a4d4` (`day`)
```
14006a4d4:	41 0f b7 06          	movzwl (%r14),%eax
14006a4d8:	35 64 61 00 00       	xor    $0x6164,%eax
14006a4e2:	83 f1 79             	xor    $0x79,%ecx
14006a4e8:	0f 84 93 15 00 00    	je     0x14006ba81
...
14006ba81:	41 b8 02 00 00 00    	mov    $0x2,%r8d
14006ba87:	48 8d 15 fa ba ec 01 	lea    0x1ecbafa(%rip),%rdx        # 0x141f37588
```
`Pebble.exe(1207):0x14006a108` (`night`)
```
14006a108:	b8 6e 69 67 68       	mov    $0x6867696e,%eax
14006a10d:	41 33 06             	xor    (%r14),%eax
14006a110:	41 0f b6 4e 04       	movzbl 0x4(%r14),%ecx
14006a115:	83 f1 74             	xor    $0x74,%ecx
14006a118:	09 c1                	or     %eax,%ecx
14006a11a:	0f 84 7f 16 00 00    	je     0x14006b79f
...
14006b79f:	41 b8 02 00 00 00    	mov    $0x2,%r8d
14006b7a5:	48 8d 15 bc bd ec 01 	lea    0x1ecbdbc(%rip),%rdx        # 0x141f37568
14006b7ac:	e9 dd 02 00 00       	jmp    0x14006ba8e
```
So the inventory's `/day` and `/night` dispatch literals are real aliases, in both
routing layers.

## 3. Local handler `0x14007eca0`

Signature observed: `rcx` = client state, `rdx` = argument-slice pointer,
`r8` = argument count. No client-state gate is read before the action - only the
world clock (`client+0xe950`).

### 3.1 Setup / query

`Pebble.exe(1207):0x14007ecd3`
```
14007ecd3:	f2 44 0f 10 89 50 e9 	movsd  0xe950(%rcx),%xmm9
14007ecdc:	f2 0f 10 35 3c d1 e9 	movsd  0x1e9d13c(%rip),%xmm6        # 0x141f1be20
14007ece9:	f2 44 0f 5e c6       	divsd  %xmm6,%xmm8
14007ecf3:	e8 30 01 e0 01       	call   0x141e7ee28
```
`0x141f1be20` = 24000.0 and `0x141e7ee28` is the IAT thunk for CRT `floor`
(resolved from the import table: `api-ms-win-crt-math-l1-1-0.dll floor`). So the day
number is `floor(time/24000)`.

- `r8 == 0` -> `0x14007eeb1` prints `\x07§7Day <d>, time <t>.` (`0x141f3a084`,
  `0x14007ef4b`).
- `r8 == 1` and the token is `query` -> same print:
  `Pebble.exe(1207):0x14007ee84`
  ```
  14007ee84:	b8 71 75 65 72       	mov    $0x72657571,%eax
  14007ee89:	33 03                	xor    (%rbx),%eax
  14007ee8b:	0f b6 4b 04          	movzbl 0x4(%rbx),%ecx
  14007ee8f:	83 f1 79             	xor    $0x79,%ecx
  14007ee92:	09 c1                	or     %eax,%ecx
  14007ee94:	0f 85 3b 01 00 00    	jne    0x14007efd5
  ```
  The intra-day value is `fmod(time,24000)` made positive (the IAT thunk
  `0x141e7ee48` resolves to CRT `fmod`).

### 3.2 `add` path

`Pebble.exe(1207):0x14007ed59` parses the second argument with `0x141e75900`
(`str::parse::<f64>`); a `Result` error tag prints the usage:
```
14007ed59:	48 8b 57 10          	mov    0x10(%rdi),%rdx
14007ed5d:	4c 8b 47 18          	mov    0x18(%rdi),%r8
14007ed66:	e8 95 6b df 01       	call   0x141e75900
14007ed6b:	80 7c 24 60 01       	cmpb   $0x1,0x60(%rsp)
14007ed70:	0f 85 9d 02 00 00    	jne    0x14007f013
14007ed76:	48 8d 15 bd b2 eb 01 	lea    0x1ebb2bd(%rip),%rdx        # 0x141f3a03a
14007ed7d:	41 b8 1c 00 00 00    	mov    $0x1c,%r8d
```
On success (`0x14007f013`) the delta is clamped to >= 0 and added:
```
14007f03e:	f2 0f 5f c1          	maxsd  %xmm1,%xmm0
14007f042:	f2 0f 58 86 50 e9 00 	addsd  0xe950(%rsi),%xmm0
14007f04a:	f2 0f 11 86 50 e9 00 	movsd  %xmm0,0xe950(%rsi)
```
then `\t§7Added <n> to the time.` is printed (`0x14007f071` -> `0x141f3a020`).
Negative deltas are clamped to 0; there is no upper clamp in this path.

### 3.3 `set` path (also the 1-argument bare-value form)

`Pebble.exe(1207):0x14007efb8` parses the value with the word/number parser
`0x140029780`; failure -> usage set:

`Pebble.exe(1207):0x14007efd5`
```
14007efd5:	48 8d 15 bd b0 eb 01 	lea    0x1ebb0bd(%rip),%rdx        # 0x141f3a099
14007efdc:	41 b8 34 00 00 00    	mov    $0x34,%r8d
```
On success (`0x14007edac`) the new time is `floor(time/24000)*24000 +
positive_fmod(value,24000)` (keeps the current day, wraps the value into one day) and
is written to the clock:

`Pebble.exe(1207):0x14007ee0a`
```
14007ee0a:	f2 0f 58 d7          	addsd  %xmm7,%xmm2
14007ee15:	f2 0f 11 96 50 e9 00 	movsd  %xmm2,0xe950(%rsi)
```
then `\x0f§7Time set to <n>.` is printed (`0x14007ee3c` -> `0x141f3a070`).

### 3.4 Word/number parser `0x140029780` (values proven from the constants)

`Pebble.exe(1207):0x14002978a`
```
14002978a:	49 8d 40 fd          	lea    -0x3(%r8),%rax
14002978e:	48 83 f8 05          	cmp    $0x5,%rax
140029792:	0f 87 fa 00 00 00    	ja     0x140029892
140029798:	48 8d 0d 59 ff ee 01 	lea    0x1eeff59(%rip),%rcx        # 0x141f196f8
```
Length-based jump table `0x141f196f8` (len 3..8); the numeric fallback at
`0x140029892` is `call 0x141e75900` (`str::parse::<f64>`). Mapped values (doubles at
`0x141f196c8..0x141f196f0`):

| word | value |
|---|---|
| `day` / `morning` | 1000.0 |
| `noon` | 6000.0 |
| `sunset` / `evening` | 12000.0 |
| `night` | 13000.0 |
| `midnight` | 18000.0 |
| `dawn` / `sunrise` | 23000.0 |

The realm handler uses a second monomorphised copy `0x140029bf0` with the same values
at `0x141f19710..0x141f19738` (18000, 13000, 12000, 6000, 23000, 1000).

## 4. Gates and branch addresses

### 4.1 Realm-block gates before the handler

All four names (`/day`,`/time`,`/night`,`/weather`) pass through this shared block.

Game-mode byte `client+0x5ec8`:

`Pebble.exe(1207):0x140068e7f` (`/day`, `/night` - must be exactly 1)
```
140068e7f:	80 b8 c8 5e 00 00 01 	cmpb   $0x1,0x5ec8(%rax)
140068e86:	74 33                	je     0x140068ebb
```
`Pebble.exe(1207):0x140068eb2` (`/time`, `/weather` - only must be non-zero)
```
140068eb2:	80 b8 c8 5e 00 00 00 	cmpb   $0x0,0x5ec8(%rax)
140068eb9:	74 34                	je     0x140068eef
```
This is the same field documented as the creative/game-mode byte:

> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\creative-middle-click-server-options.md:134`
> `| `0x5ec8` | `== 1` | `0x1402aa59a mov byte [rcx+0x5ec8], al`; cleared `0x14032772d` | game mode byte (1 = creative). ... Also used by chat commands: `/day`,`/night` require 1; `/time`,`/weather` require !=0 (`0x140068e7f`, `0x140068eb2`). **Server-reachable (game_mode).** |`

Permission-like byte `client+0x3878` (must be 1):

`Pebble.exe(1207):0x140068ec0`
```
140068ec0:	80 b8 78 38 00 00 01 	cmpb   $0x1,0x3878(%rax)
140068ec7:	75 26                	jne    0x140068eef
```
Realm identity / connection check:

`Pebble.exe(1207):0x140068ec9`
```
140068ec9:	48 8b 84 24 50 03 00 	mov    0x350(%rsp),%rax
140068ed1:	83 38 ff             	cmpl   $0xffffffff,(%rax)
140068ed4:	0f 84 3e 01 00 00    	je     0x140069018
140068ee2:	e8 a9 f4 13 01       	call   0x1411a8390
140068ee7:	84 c0                	test   %al,%al
140068ee9:	0f 84 29 01 00 00    	je     0x140069018
```
i.e. if the realm id is `-1`, or `0x1411a8390` returns false, the command continues to
the handler block; otherwise it falls to `0x140068eef` (the not-handled-here path).
The meaning of the id and of `0x1411a8390` is UNKNOWN (it returns a bool).

The operator command block that contains this switch is entered from the
`0x5ec8`/`0x5eca` comparison documented earlier:

> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\command-1207-gamemode.md:215`
> `With `[+0x5ec8]==1` and `[+0x5eca]!=0`, the operator command switch runs (lengths 3..9 via`
> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\command-1207-gamemode.md:216`
> `jump table `0x141f1b9e0`, `0x140068baf-0x140068bcb`). Otherwise, if `[+0x5ec8] != 0`,`

### 4.2 Handler `0x1400ddfb0` gate chain

Entry: `rsi` = client, `rdx` = argument slice, `r8` = argument count. With no
arguments, or one argument equal to `query`, it prints the current day/time and
returns (`0x1400de187` prints `0x141f3a084` at `0x1400de242`). Otherwise:

| address | condition (instruction quote) | on failure |
|---|---|---|
| `0x1400de014` | `mov 0x3800(%rsi),%rcx` / `cmp $0xffffffffffffffff,%rcx` / `je 0x1400de357` | `§cThe time can't be changed here.` |
| `0x1400de025` | `cmpb $0x0,0x3878(%rsi)` / `je 0x1400de357` | same |
| `0x1400de032` | `mov 0x39c8(%rsi),%rax` / `cmp $0xffffffff,%eax` / `je 0x1400de357` | same |
| `0x1400de042` | `cmpb $0x0,0xee10(%rsi)` / `je 0x1400de357` | same |
| `0x1400de04f` | `mov 0x3cc0(%rsi),%rax` / `cmp $0xffffffff,%eax` / `jne 0x1400de357` | same |
| `0x1400de05f` | `mov 0x3c80(%rsi),%rax` / `cmp $0xffffffff,%eax` / `jne 0x1400de357` | same |
| `0x1400de06f` | `mov 0x3ca0(%rsi),%rax` / `cmp $0xffffffff,%eax` / `jne 0x1400de357` | same |
| `0x1400de07f` | `cmpq $0x0,0x3788(%rsi)` / `jne 0x1400de357` | same |
| `0x1400de08d` | if `ecx==2` and `0x3818 >= 0xf`, compare 15 bytes at `0x3810` with `.creative-test:` (`0x142218e08`); `je 0x1400de357` when equal | same (private test realm is refused) |
| `0x1400de0cd` | `mov 0x3bc8(%rsi),%r9` / `cmp $-1` / `je 0x1400de357`; `cmp %ecx,%r9d` / `jne`; then for `ecx>1`: `cmp %rax,0x3be0(%rsi)` / `jne`; `memcmp(0x3810,0x3bd8,len)` (`call 0x141e7ed58`) / `jne 0x1400de357` | same |
| `0x1400de12b` | compare string at `0x7fe0` (via `0x141e5de00`) with `0x7860`/`0x7868` (`cmp 0x7868(%rsi),%r8`; `call 0x141e7ed58`; `sete %dil`); if `0x7fe0 == -1` build a string from `0xe948` with format `0x141f3354d` instead | `test %dil,%dil` / `je 0x1400de357` -> same |
| `0x1400de326` | `cmpq $-1,0x7fe0(%rsi)`; if present and `0x8028 != -1` -> fail; else `call 0x14018be40` and `ucomisd` with 0.0: `jne 0x1400de39c` (proceed), `jp` also proceeds | `§cThis world keeps its own hours.` |

Verbatim excerpts:

`Pebble.exe(1207):0x1400de04f`
```
1400de04f:	48 8b 86 c0 3c 00 00 	mov    0x3cc0(%rsi),%rax
1400de056:	83 f8 ff             	cmp    $0xffffffff,%eax
1400de059:	0f 85 f8 02 00 00    	jne    0x1400de357
```
`Pebble.exe(1207):0x1400de0cd`
```
1400de0cd:	4c 8b 8e c8 3b 00 00 	mov    0x3bc8(%rsi),%r9
1400de0d4:	49 83 f9 ff          	cmp    $0xffffffffffffffff,%r9
1400de0d8:	0f 84 79 02 00 00    	je     0x1400de357
```
`Pebble.exe(1207):0x1400de321`
```
1400de321:	40 84 ff             	test   %dil,%dil
1400de324:	74 31                	je     0x1400de357
1400de326:	48 83 be e0 7f 00 00 	cmpq   $0xffffffffffffffff,0x7fe0(%rsi)
1400de32e:	74 0a                	je     0x1400de33a
1400de330:	48 83 be 28 80 00 00 	cmpq   $0xffffffffffffffff,0x8028(%rsi)
1400de338:	75 14                	jne    0x1400de34e
1400de33d:	e8 fe da 0a 00       	call   0x14018be40
1400de346:	66 0f 2e c1          	ucomisd %xmm1,%xmm0
1400de34a:	75 50                	jne    0x1400de39c
```
`Pebble.exe(1207):0x1400de357`
```
1400de357:	48 8d 15 ac df e5 01 	lea    0x1e5dfac(%rip),%rdx        # 0x141f3c30a
1400de35e:	41 b8 22 00 00 00    	mov    $0x22,%r8d
1400de397:	e9 d4 e2 13 00       	jmp    0x14021c670
```

Known field identifications: `0x3bc8` is the current `Option<RealmKey>` (discriminant
1 = Home, 2 = keyed dimension/test realm):

> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\home-command-1207.md:54`
> `### 1.1 What `0x3bc8` is`
> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\home-command-1207.md:58`
> `uint64_t result = *(arg1 + 0x3bc8)`
> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\home-command-1207.md:59`
> `if (result != -1 && result.d == 2 && *(arg1 + 0x3be0) u> 0xe)`

`0x39c8` is described as a realm/session id (`-1` = none) in prior findings:

> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\command-1207-friends.md:254`
> `app+0x39c8` is a `u32` realm/world identity with `-1` as "none" (it is compared

The exact meanings of `0x3800/0x3810/0x3818`, `0x3878`, `0x7fe0`, `0x8028`,
`0x7860/0x7868`, `0xee10`, `0x3cc0/0x3c80/0x3ca0`, `0x3788` and of the double returned
by `0x14018be40` are **UNKNOWN** (see section 7).

### 4.3 Help-display gate for the operator `/time` line

`sub_1402f2f00` prints the operator lines only when `client+0x5ec8 != 0` and the
`/time`/`/weather` line only when `client+0x3878 != 0`:

`Pebble.exe(1207):0x1402f2f05`
```
1402f2f05:	80 b9 c8 5e 00 00 00 	cmpb   $0x0,0x5ec8(%rcx)
1402f2f0c:	0f 84 ee 00 00 00    	je     0x1402f3000
```
`Pebble.exe(1207):0x1402f2fc0`
```
1402f2fc0:	80 be 78 38 00 00 00 	cmpb   $0x0,0x3878(%rsi)
1402f2fc7:	74 37                	je     0x1402f3000
1402f2fc9:	48 8d 15 35 20 c5 01 	lea    0x1c52035(%rip),%rdx        # 0x141f45005
1402f2fd0:	41 b8 71 00 00 00    	mov    $0x71,%r8d
```
This matches prior research:

> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\command-1207-gamemode.md:255`
> `` `[+0x3878]` gates the `/time`/`/weather` line (`0x1402f2fc0`). ``

### 4.4 No mirror gate

`client+0x3bc0` (the Magic Mirror capability flag) is **not** read by any `/time` code
traced here. The mirror flag is a separate byte:

> `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\mirror-bypass-1207.md:212`
> `| `+0x3bc0` is the `/tpa` & `/visit` mirror-capability flag | verified from HLIL and branches |`

## 5. Observable effects

- **Local form** (`0x14007eca0`): mutates the in-process world clock at `client+0xe950`
  (set: `movsd %xmm2,0xe950(%rsi)` at `0x14007ee15`; add: `movsd %xmm0,0xe950(%rsi)` at
  `0x14007f04a`) and prints one of the chat lines in section 1.2. Nothing is sent to a
  server by this handler.
- **Realm/operator form** (`0x1400ddfb0`): prints `§7Time set to <n> for everyone
  here.` or `§7Added <n> to the time for everyone here.`, then sends a typed client
  command with variant tag `0x5c` through the connection object:

`Pebble.exe(1207):0x1400de5c5`
```
1400de5c5:	48 c7 84 24 80 00 00 	movq   $0x5c,0x80(%rsp)
1400de5cc:	00 5c 00 00 00 
1400de5d1:	48 81 c6 80 06 00 00 	add    $0x680,%rsi
1400de5e3:	e8 88 34 0c 01       	call   0x1411a1a70
```
  The payload is the 64 bytes copied from stack `0x40..0x7f`; the absolute new time
  (`f64`) is stored at payload offset `0x28` (stack `0x68`):
  `1400de50b: movsd %xmm6,0x68(%rsp)` (set) / `1400de67d: movsd %xmm8,0x68(%rsp)` (add).
  It does **not** write `client+0xe950` itself.
- **`/day` / `/night`**: no separate effect - they re-enter the same `/time` handler
  with `["set","day"]` / `["set","night"]`.
- **`add` clamping differs**: local add clamps only the low side (`maxsd` with 0);
  realm add clamps to `[0, 24000000]` (`0x141f1f3c8` = 24000000.0).

## 6. What is served where (realm chain conditions)

Summary of the verified branch conditions for the realm block:

1. `/day`,`/night`: `client+0x5ec8 == 1` (creative).
2. `/time`,`/weather`: `client+0x5ec8 != 0`.
3. all four: `client+0x3878 == 1`.
4. all four: realm id `!= -1` implies `0x1411a8390` returned false to continue.
5. `/time`: handler `0x1400ddfb0` gates (section 4.2).
6. `/day`,`/night`: same handler with a prebuilt argument slice.
7. `/weather`: handler `0x1400de740`.

The operator-help line is shown under `0x5ec8 != 0` and `0x3878 != 0`.

## 7. Unknowns

- **UNKNOWN: meaning of `client+0x5ec8`, `0x5eca`, `0x3878`, `0x3800/0x3810/0x3818`,
  `0x7fe0`, `0x8028`, `0x7860/0x7868`, `0xee10`, `0x3cc0/0x3c80/0x3ca0`, `0x3788`,
  `0x31f8`, and of the double returned by `0x14018be40`.** Only `0x3bc8` (RealmKey) and
  `0x39c8` (realm/session id, inferred) have prior identifications. Would resolve with
  writer/type recovery per field or runtime watchpoints.
- **UNKNOWN: JSON/wire name of client command variant `0x5c`.** `PROTOCOL.md` has no
  time client message; the variant index is exact but not mapped. Would resolve by
  tracing the serializer of variant `0x5c` or a live capture of `/time`.
- **UNKNOWN: whether the local handler `0x14007eca0` is reachable while connected to an
  online realm.** The realm block handles `/time` under the gates above; when it does
  not, control goes to `0x140068eef`, and whether that path eventually reaches the
  generic chain (`0x14006a694` -> local handler) was not fully traced. Would resolve
  with a full CFG of `0x1400685e0-0x140073d0d`.
- **UNKNOWN: whether the server overwrites a local clock write** (`client+0xe950`)
  in a connected session, i.e. whether the local form is authoritative there.
- **UNKNOWN: exact semantics of `0x14018be40`'s double** ("keeps its own hours" when
  it is 0.0, proceeds otherwise).
- **UNKNOWN: whether `0x3878` is an operator/privilege flag.** It gates the operator
  help line and must be 1 for `/time`; no writer was traced here.
- **UNKNOWN: the placeholder encoding `\xc0\xNN`** in the feedback strings (the
  displayed text is reconstructed as `{}`).

## 8. Reused sources

- `.opencode-findings/command-inventory-1207.md` (help entries 19-20, array B,
  operator lines, dispatcher literals)
- `.opencode-findings/command-1207-gamemode.md` (dispatcher bounds, `0x5ec8`/`0x5eca`
  block, operator help gating)
- `.opencode-findings/creative-middle-click-server-options.md` (`0x5ec8` game-mode byte)
- `.opencode-findings/home-command-1207.md` (`0x3bc8` RealmKey)
- `.opencode-findings/mirror-bypass-1207.md` (`0x3bc0` mirror flag)
- `.opencode-findings/command-1207-friends.md` (`0x39c8` realm/session id)
- `docs/CHAT_RESEARCH.md`

No player data, credentials or private captures were read or reproduced.

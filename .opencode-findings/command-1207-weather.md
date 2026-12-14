# `/weather` in Pebble 2026121207 - local and realm-wide forms

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build and was not used for evidence here.

Method: read-only static analysis of the installed 1207 image - pefile section mapping plus
capstone recursive/linear disassembly, string/table inspection and `.pdata` function bounds.
No Binary Ninja server was running and none was started; no client or service was attached,
restarted or read; no binary, save, asset or tracked file was modified. Temporary analysis
scripts were written only under `C:\Users\User\AppData\Local\Temp\opencode`.
Addresses are VAs in the 1207 image (image base `0x140000000`) with file offsets where useful
(`.text`: file = VA - `0x140000c00`; `.rdata`: file = VA - `0x140002400`).

Status labels: **PROVEN** = read directly from 1207 bytes/instructions; **INFERRED** = follows
from proven pieces but one edge is not traced; **UNKNOWN** = not established.

## Executive summary

`/weather` exists in 2026121207 in two documented forms and two code implementations. The
local help entry (index 65) is exactly `/weather [clear|rain|storm|snow|poison|fire|auto] [now]`
- `inspect or override local weather`; the operator help line is exactly
`Operator: /time set <day|noon|night|number> · /weather <clear|rain|storm|snow|auto> (for everyone in your realm)`.
The shared argument parser (`0x14095b3a0`) accepts far more words than either help text -
`clear/rain/storm/snow/poison/fire/auto` plus `sun/none/sunny/rainy/thunder/lightning/rainstorm/acid/healing/regeneration/swiftness/leaping/nightvision/strength/mana/fireresistance/confusion/levitation/firerain/free/natural` -
encoding a `(kind, subkind)` pair. Two handlers exist: a local apply/inspect handler
`0x140181f20-0x140182812` that writes client weather state (`client+0x78e4` = kind,
`client+0x78e5` = subkind, and with `now` the blend fields `0x78bc/0x78c0/0x78c4/0x78d8/0x78e6/0x78ea/0x7850`),
and a realm/operator handler `0x1400de740-0x1400dec3b` that runs after the dispatcher's
operator gates and sends a client message (first payload qword tag `0x5c`) instead of applying
weather locally. The `/weather` token is matched twice in the dispatcher: the gated
`/weather` match at `0x140068e9e` reaches the realm handler at `0x140069059`; the later
`weather` word match at `0x14006aeaa-0x14006aebd` reaches the local handler at `0x14006e840`.
No Magic Mirror gate (`client+0x3bc0` or inventory id `0x1f4`) was found in either weather
handler. The exact meanings of the many gate fields and of the `0x5c` wire tag remain UNKNOWN.

## 1. Existence and exact syntax strings (PROVEN)

### 1.1 Help-table entry 65 - local form

The local help table is the 78-entry `(syntax, description)` `&str` array at file
`0x1f370b0` / VA `0x141f394b0` (entry 65 = descriptor rows 130 and 131, file `0x1f378d0`).
Reading entry 65 with the PE section map gives:

- syntax  VA `0x141f391d6` (file `0x1f36dd6`), length 55:
  `/weather [clear|rain|storm|snow|poison|fire|auto] [now]`
- description  VA `0x141f3920d` (file `0x1f36e0d`), length 33:
  `inspect or override local weather`

The duplicated help data (second table at file `0x21565f0` / VA `0x1421589f0`) has the same
entry 65: syntax VA `0x142158706` length 55, description VA `0x14215873d` length 33, same bytes.

The inventory records the same entry:

> `.opencode-findings/command-inventory-1207.md:111`
> `65 /weather [clear|rain|storm|snow|poison|fire|auto] [now] - inspect or override local weather`

### 1.2 Operator help line - realm-wide form

The line is part of the operator toast blob at VA `0x141f45005` (file `0x1f42c05`),
length `0x71` (113), printed by `0x1402f2fc9` (`lea rdx, [rip + 0x1c52035]`) with
`0x1402f2fd0` (`mov r8d, 0x71`) and `0x1402f2fd9` (`call 0x14021c670`). Exact bytes:

> `Operator: /time set <day|noon|night|number> · /weather <clear|rain|storm|snow|auto> (for everyone in your realm)`

The line is only printed when both gates pass (§4.1): `0x1402f2f05`
`cmp byte ptr [rcx + 0x5ec8], 0` / `je 0x1402f3000`, and `0x1402f2fc0`
`cmp byte ptr [rsi + 0x3878], 0` / `je 0x1402f3000`.

The inventory records it verbatim:

> `.opencode-findings/command-inventory-1207.md:216`
> `- `Operator: /time set <day|noon|night|number> · /weather <clear|rain|storm|snow|auto> (for everyone in your realm)``

### 1.3 Multiplayer command-name pool (array B)

The packed name pool starts at VA `0x142218418` (file `0x2216018`):

> `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`

`/weather` is at VA `0x142218446`, length 8 (offset 46 in the pool). The session command
list builder adds it only when `client+0x31f8 == 1`: `0x14118d163`
`cmp byte ptr [rdi + 0x31f8], 1` / `0x14118d16a jne 0x14118d1bc`, then
`0x14118d19e lea r8, [rip + 0x108b2a1]` -> `0x142218446` with length 8
(`0x14118d1aa mov qword ptr [rax + rcx + 0x18], 8`). `/time` is added in the same block at
`0x14118d18a` -> `0x142218441`.

Existing research states the same gate:

> `.opencode-findings/command-1207-gamemode.md:200`
> ``[client+0x31f8] == 1` adds `/time`, `/weather`. So in that list `/gamemode` is grouped with`

The inventory records the pool:

> `.opencode-findings/command-inventory-1207.md:138`
> ``/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather``

### 1.4 Local usage and feedback literals

At VA `0x141f4067e` (file `0x1f3e27e`), NUL-terminated, prefixed by the `§c` colour code:

> `Usage: /weather <clear|rain|storm|snow|poison|fire|healing|auto> [now]`

Note this advertises `healing`, which the help entry omits. Adjacent literals in the same
pool, referenced by the local handler:

- VA `0x141f406c8` (file `0x1f3e2c8`), 36 bytes, printed by `0x1401823ae`
  (`mov r8d, 0x24`) after the copy at `0x140182388-0x1401823a2`:
  `§7The weather runs by itself again.`
- the `Weather:` format at VA `0x141f4066a`, used at `0x140182700`
  (`lea rdx, [rip + 0x1dbdf63]`) and `0x140182711` (`call 0x141e5d5e0`); it formats as
  `§7Weather: §<name>`.

Weather display names used by the local handler (each is a `lea` to the pointer in the
1207 string pool):

| name | VA | length | site |
|---|---|---|---|
| `clear` | `0x141f35444` | 5 | `0x1401820d2` |
| `rain` | `0x141f35439` | 4 | `0x14018221d` |
| `snow` | `0x141f3543d` | 4 | `0x1401821a5` |
| `thunder` | `0x141f4071c` | 7 | `0x140182197` |
| `storm` | `0x141f48fc3` | 5 | `0x1400dea51` (realm handler) |
| `fire` | `0x141f36b09` | 4 | local/realm switches |
| `poison` | `0x141f36031` | 6 | `0x1400dea91` (realm handler) |

Potion-rain names come from pointer table `0x141f4a388` with byte-length table
`0x141f4a3d8`: index 0 `Healing rain` (12), 1 `Regeneration rain` (17), 2 `Swiftness rain`
(14), 3 `Leaping rain` (12), 4 `Night vision rain` (17), 5 `Strength rain` (13),
6 `Mana rain` (9), 7 `Fire resistance rain` (20), 8 `Confusion rain` (14),
9 `Levitation rain` (15). The realm handler uses pointer table `0x141f49c50` with lengths
`0x141f49c40` for the same indices without the ` rain` suffix (`healing` 7, `regeneration`
12, `swiftness` 9, `leaping` 7, `nightvision` 11, `strength` 8, `mana` 4,
`fireresistance` 14, `confusion` 9, `levitation` 10).

### 1.5 Realm-handler feedback literals

- VA `0x141f3c32c`, length 40 (`0x28`), printed at `0x1400deb7c`:
  `§7The weather runs by itself again here`
- VA `0x141f3c355`, length 40 (`0x28`):
  `§7The weather is set for everyone here.`
- VA `0x141f3c37d`, length `0x25` (37), printed at `0x1400de990` on every gate failure:
  `§cThe weather can't be changed here.`

## 2. The shared argument parser `0x14095b3a0` (PROVEN)

`0x14095b3a0` is a leaf function (no `.pdata` entry) that takes `(rcx = bytes, rdx = len)`
and returns `eax` = kind byte, `edx` = subkind byte; `0xfe` means invalid/empty.

- length dispatch: `0x14095b3a2 add rdx, -3` / `0x14095b3a6 cmp rdx, 0xb` /
  `0x14095b3aa ja 0x14095b6a5` / `0x14095b3b0 lea r8, [rip + 0x162ccf9]` ->
  table `0x141f880b0` / `0x14095b3be jmp rdx`. Accepted lengths are therefore 3..14.
- The table `0x141f880b0` was decoded with the correct section map; each entry lands in
  `0x14095b3c0-0x14095b6ed`.

Decoded vocabulary (every word was byte-compared in the case blocks):

| word(s) | kind | subkind | return block |
|---|---|---|---|
| `sun`, `none`, `clear`, `sunny` | 0 | 10 | `0x14095b5d1` |
| `rain`, `free`, `rainy` | 1 | 10 | `0x14095b680` / `0x14095b6ca` |
| `storm`, `thunder`, `rainstorm`, `lightning` | 2 | 10 | `0x14095b680` / `0x14095b6ac` |
| `snow` | 3 | 10 | `0x14095b6d1` |
| `acid`, `poison` | 1 | 11 | `0x14095b6de` |
| `fire`, `firerain` | 1 | 12 | `0x14095b6a6` |
| `mana` | 1 | 6 | `0x14095b6e4` |
| `strength` | 1 | 5 | (length-8 block `0x14095b5d8`) |
| `auto`, `natural` | 255 | 10 | `0x14095b6ea` |
| `healing` | 1 | 0 | `0x14095b6be` |
| `regeneration` | 1 | 1 | (length-12 block `0x14095b480`) |
| `swiftness` | 1 | 2 | `0x14095b6d8` |
| `leaping` | 1 | 3 | `0x14095b6c4` |
| `nightvision` | 1 | 4 | `0x14095b6b5` |
| `confusion` | 1 | 8 | (length-9 block `0x14095b607`) |
| `levitation` | 1 | 9 | (length-10 block `0x14095b53e`) |
| `fireresistance` | 1 | 7 | (length-14 block `0x14095b3e0`) |

Example verbatim case: `0x14095b568 mov dl, 0xa` / `0x14095b56a cmp dword ptr [rcx], 0x656e6f6e`
(`"none"`) / `0x14095b570 je 0x14095b5d1`; and `0x14095b572 mov r8b, 1` /
`0x14095b575 cmp dword ptr [rcx], 0x6e696172` (`"rain"`) / `0x14095b57b je 0x14095b680`.

The parser is shared: scanning `E8 rel32` in `.text` finds six call sites -
`0x1400de77c`, `0x1400de7ad` (realm handler), `0x140181f62`, `0x14018204f` (local handler),
`0x14017741d` (function `0x140176fc0-0x140177d8e`) and `0x1402224e7` (inside
`0x14021f4d0-0x1402504a6`). Four of the six are the two weather handlers, so the decoded
vocabulary is the weather vocabulary but the parser itself is not exclusive to `/weather`.

## 3. Local form `/weather [kind] [now]` (PROVEN)

### 3.1 Dispatch

The local path is reached from a later command-name chain in the same dispatcher
(`0x1400685e0-0x140073d0d`):

- `0x14006aeaa mov eax, 0x74616577` (`"weat"`)
- `0x14006aeaf xor eax, dword ptr [r14]`
- `0x14006aeb2 mov ecx, 0x72656874` (`"ther"`)
- `0x14006aeb7 xor ecx, dword ptr [r14 + 3]`
- `0x14006aebb or ecx, eax`
- `0x14006aebd je 0x14006e833`
- `0x14006e833 mov rcx, qword ptr [rsp + 0x38]` / `0x14006e838 mov rdx, r15` /
  `0x14006e83b mov r8, qword ptr [rsp + 0x40]` /
  `0x14006e840 call 0x140181f20`

So this chain compares the command word `weather` (after the slash) and calls the local
handler with `(client, args, arg_count)`.

### 3.2 Handler `0x140181f20-0x140182812`

Argument parse (`0x140181f41-0x140181f67`): `0x141e59b20` splits the argument text, then
`0x140181f62 call 0x14095b3a0`. With no arguments the handler calls the parser with
`rcx=1, rdx=0` (`0x140182045 mov esi, 1` / `0x14018204a xor edx, edx` /
`0x14018204f call 0x14095b3a0`), which returns `0xfe`.

State writes (the core observable effect):

- `0x140182060 mov byte ptr [rdi + 0x78e4], al` - weather kind
- `0x140182066 mov byte ptr [rdi + 0x78e5], dl` - weather subkind
- `0x14018206c cmp al, 0xff` / `0x140182071 mov rax, [rdi + 0x7fe0]` /
  `0x140182078 cmp rax, -1` / `0x14018207f test cl, dl` / `0x140182081 je 0x14018208a` /
  `0x140182083 mov byte ptr [rdi + 0x78e9], bpl` - only when kind != `0xff` and
  `client+0x7fe0 == -1`.

`now` is parsed separately from the weather word: `0x14018208a cmp r15, 1` /
`0x14018208e jbe 0x1401820b4` / `0x140182090 cmp qword ptr [r14 + 0x18], 3` /
`0x140182097 mov rcx, qword ptr [r14 + 0x10]` / `0x14018209b movzx edx, word ptr [rcx]` /
`0x14018209e xor edx, 0x6f6e` (`"no"`) / `0x1401820a4 movzx ecx, byte ptr [rcx + 2]` /
`0x1401820a8 xor ecx, 0x77` (`"w"`) / `0x1401820ab or cx, dx` / `0x1401820ae je 0x14018223c`.
So `[now]` is only recognised as the second argument and only in the local handler; the
realm handler never compares it (PROVEN by absence in its recursive disassembly).

`auto` (`kind == 0xff`) takes `0x1401820b4 cmp bpl, 0xff` / `0x1401820b8 je 0x140182366`
and prints the 36-byte `§7The weather runs by itself again.` via `0x1401823ba call 0x14021c670`.

The `now` apply path is `0x14018223c-0x140182361`: after dimension checks it writes
`0x1401822df movd dword ptr [rdi + 0x78bc], xmm2`,
`0x1401822f1 movd dword ptr [rdi + 0x78c0], xmm1`,
`0x1401822f9 movd dword ptr [rdi + 0x78c4], xmm0`,
`0x14018233b mov dword ptr [rdi + 0x78d8], 0`,
`0x140182345 mov byte ptr [rdi + 0x78ea], bl`,
`0x14018234f sete byte ptr [rdi + 0x78e6]` (set when kind == 3) and
`0x140182356 mov qword ptr [rdi + 0x7850], 0`. The `0x141f23910` / `0x141f23918` tables
supply the float values; their units are UNKNOWN.

Local handler dimension checks: `0x140181f6f cmp qword ptr [rdi + 0x7fe0], -1` /
`0x140181f77 je 0x1401820e3`; `0x140181f93 cmp qword ptr [rdi + 0x8028], -1`;
`0x140181fa1 movzx r14d, byte ptr [rdi + 0x8135]`; `0x140181fc9 cmp byte ptr [rdi + 0x80e0], 0xff`;
`0x140182004 cmp byte ptr [rdi + 0x8136], 7`; `0x140182157 movzx eax, byte ptr [rdi + 0x813c]`.
No reads of `0x3bc0`, `0x3878`, `0x5ec8` or item `0x1f4` occur in this function.

## 4. Realm-wide / operator form `/weather <...>` (PROVEN)

### 4.1 Dispatcher gates

The full-token compare and gate chain in `0x1400685e0-0x140073d0d`:

- `0x140068e9e movabs rax, 0x726568746165772f` (`"/weather"`)
- `0x140068ea8 cmp qword ptr [rdi], rax` / `0x140068eab jne 0x140068eef`
- `0x140068eb2 cmp byte ptr [rax + 0x5ec8], 0` / `0x140068eb9 je 0x140068eef`
- `0x140068ec0 cmp byte ptr [rax + 0x3878], 1` / `0x140068ec7 jne 0x140068eef`
- `0x140068ec9 mov rax, qword ptr [rsp + 0x350]` / `0x140068ed1 cmp dword ptr [rax], -1` /
  `0x140068ed4 je 0x140069018`
- `0x140068ee2 call 0x1411a8390` / `0x140068ee7 test al, al` / `0x140068ee9 je 0x140069018`
  (if the helper returns true, control falls through instead of entering the handler)
- re-check in the handler block: `0x14006903e movabs rax, 0x726568746165772f` /
  `0x140069048 cmp qword ptr [rdi], rax` / `0x14006904b jne 0x140069bec` /
  `0x140069051 mov rdx, qword ptr [rsp + 0x188]` / `0x140069059 call 0x1400de740`

The permission helper `0x1411a8390` (leaf, no `.pdata`) returns true only for operator
level 2 in a `.creative-test:` realm:

```
0x1411a8390  xor eax, eax
0x1411a8392  cmp dword ptr [rcx], 2
0x1411a8395  jne 0x1411a83c3
0x1411a8397  cmp qword ptr [rcx + 0x18], 0xf
0x1411a839c  jb 0x1411a83c3
0x1411a839e  mov rax, qword ptr [rcx + 0x10]
0x1411a83a2  movabs rcx, 0x766974616572632e      ; ".creativ"
0x1411a83ac  xor rcx, qword ptr [rax]
0x1411a83af  movabs rdx, 0x3a747365742d6576      ; "e-test:"
0x1411a83b9  xor rdx, qword ptr [rax + 7]
0x1411a83bd  or rdx, rcx
0x1411a83c0  sete al
0x1411a83c3  ret
```

The 16-byte constant is `.creative-test:` (VA `0x142218e08`, 15 bytes) - `0x142218e08`
reads `.creative-test:`. This is the same private-test-realm bypass described for other
operator commands:

> `.opencode-findings/command-1207-gamemode.md:240-244`
> `Only when the operator level is `2` **and** the realm key starts with `.creative-test:` does`
> `control enter the special branch at `0x14006934a`. There, `/gamemode` (len 9, compared at`
> `0x14006935e`) and `/gm`/`/tp` (len 3, `0x140069d12`) are routed to the generic path`

### 4.2 Handler `0x1400de740-0x1400dec3b` gates

The gate block is `0x1400de7b8-0x1400de97e`; every failure jumps to the rejection at
`0x1400de980` (`lea rdx, [rip + 0x1e5d9f6]` -> `0x141f3c37d`, `mov r8d, 0x25`, then
`0x1400de990 call 0x14021c670`). Conditions in order:

| # | address | instruction(s) | required |
|---|---|---|---|
| 1 | `0x1400de7b8` | `mov rax, qword ptr [rdi + 0x3800]` / `0x1400de7bf cmp rax, -1` / `0x1400de7c3 je 0x1400de980` | `client+0x3800 != -1` |
| 2 | `0x1400de7c9` | `cmp byte ptr [rdi + 0x3878], 0` / `0x1400de7d0 je 0x1400de980` | `client+0x3878 != 0` |
| 3 | `0x1400de7d6` | `mov rcx, qword ptr [rdi + 0x39c8]` / `0x1400de7dd cmp ecx, -1` / `0x1400de7e0 je 0x1400de980` | `client+0x39c8 != -1` |
| 4 | `0x1400de7e6` | `cmp byte ptr [rdi + 0xee10], 0` / `0x1400de7ed je 0x1400de980` | `client+0xee10 != 0` |
| 5 | `0x1400de7f3` | `mov rcx, qword ptr [rdi + 0x3cc0]` / `0x1400de7fa cmp ecx, -1` / `0x1400de7fd jne 0x1400de980` | `client+0x3cc0 == -1` |
| 6 | `0x1400de803` | `mov rcx, qword ptr [rdi + 0x3c80]` / `0x1400de80a cmp ecx, -1` / `0x1400de80d jne 0x1400de980` | `client+0x3c80 == -1` |
| 7 | `0x1400de813` | `mov rcx, qword ptr [rdi + 0x3ca0]` / `0x1400de81a cmp ecx, -1` / `0x1400de81d jne 0x1400de980` | `client+0x3ca0 == -1` |
| 8 | `0x1400de823` | `cmp qword ptr [rdi + 0x3788], 0` / `0x1400de82b jne 0x1400de980` | `client+0x3788 == 0` |
| 9 | `0x1400de833` | `cmp eax, 2` / `0x1400de836 setne cl` / `0x1400de839 mov r8, [rdi + 0x3818]` / `0x1400de840 cmp r8, 0xf` / `0x1400de844 setb dl` / `0x1400de847 or dl, cl` / `0x1400de849 jne 0x1400de870` | only when kind == 2 and realm-name length >= 15: compare 15 bytes at `[rdi+0x3810]` with `.creative-test:` (`0x1400de852`/`0x1400de85c`); equality rejects (`0x1400de86a je 0x1400de980`) |
| 10 | `0x1400de870` | `mov rcx, qword ptr [rdi + 0x3bc8]` / `0x1400de877 cmp rcx, -1` / `0x1400de87b je 0x1400de980` / `0x1400de881 cmp ecx, eax` / `0x1400de883 jne 0x1400de980` | `client+0x3bc8 != -1` and low dword equals parsed kind |
| 11 | `0x1400de893` | `cmp qword ptr [rdi + 0x3be0], r8` / `0x1400de89a jne 0x1400de980` / `0x1400de8ae call 0x141e7ed58` / `0x1400de8b5 jne 0x1400de980` | `[0x3be0] == realm-name length` and bytes at `[0x3bd8]` equal `[0x3810]` |
| 12 | `0x1400de8bb` | `lea r15, [rdi + 0x7fe0]` / `0x1400de8c2 cmp qword ptr [rdi + 0x7fe0], -1` / `0x1400de8ca je 0x1400de8de` | formats a realm key from `0x7fe0` or from `.home-` (`0x1400de8f6 lea rdx, [rip + 0x1e54c50]` -> `0x141f3354d`) |
| 13 | `0x1400de90f` | `mov r8, qword ptr [rsp + 0x98]` / `0x1400de917 cmp r8, qword ptr [rdi + 0x7868]` / `0x1400de91e jne 0x1400de93c` / `0x1400de92f call 0x141e7ed58` / `0x1400de936 sete r14b` / `0x1400de962 je 0x1400de980` | formatted key equals the 32-byte `client+0x7860` key |
| 14 | `0x1400de964` | `cmp qword ptr [r15], -1` / `0x1400de968 je 0x1400de9c2` / `0x1400de96d call 0x14126afb0` / `0x1400de972 cmp byte ptr [rdi + 0x8135], 3` / `0x1400de979 sete cl` / `0x1400de97c or al, cl` / `0x1400de97e je 0x1400de9c2` | final dimension/test check before proceeding |

Existing research identifies several of these fields (semantics beyond that remain UNKNOWN):

> `.opencode-findings/command-1207-home.md:78`
> `0x140069d61  83bec83b000001          cmp dword ptr [rsi + 0x3bc8], 1`

> `.opencode-findings/command-1207-home.md:91`
> `- `+0x3bc8` is the current `Option<RealmKey>` discriminant, not a server boolean: the shared join routine reads`

> `.opencode-findings/creative-middle-click-server-options.md:134`
> `game mode byte (1 = creative).` ... `Also used by chat commands: `/day`,`/night` require 1; `/time`,`/weather` require !=0 (`0x140068e7f`, `0x140068eb2`).`

(The `0x140068e7f`/`0x140068eb2` split covers `/time` and `/weather`; the `/weather` compare is
exactly at `0x140068eb2`.)

### 4.3 Handler effects

After the gates pass, the handler parses one argument (`0x1400de77c call 0x14095b3a0`),
switches on kind (`0x1400de9e3 lea rax, [rip + 0x1e409e6]` -> table `0x141f1f3d0` /
`0x1400de9f1 jmp rcx`), builds a display name, and then:

- prints `§7The weather runs by itself again here` when the parsed kind is `0xff`
  (`0x1400deb5c cmp bl, 0xff` / `0x1400deb5f sete r8b` / `0x1400deb71 cmove rdx, rax`),
  otherwise `§7The weather is set for everyone here.` (`0x1400deb7c call 0x14021c670`);
- fills a payload with `0x1400de9ca call 0x1400ddd30` (reads `client+0x78b8`, `0x78d4`,
  `0x78e4`, `0x78e5`, `0x78e7`, `0x78e9` and the current realm key), copies it to
  `[rsp + 0x90]`, sets the first qword to `0x5c` (`0x1400debb5 mov qword ptr [rsp + 0x88], 0x5c`)
  and calls `0x1400debd3 call 0x1411a1a70`.

No write to `client+0x78e4`/`0x78e5` occurs in this handler: it sends a request, it does not
apply the weather locally. The payload's tag `0x5c` (92) has no documented name - no weather
message appears in `PROTOCOL.md` or in the local emulator (`_re/server.py`, `_re/proxy.py`).

Missing/invalid first argument falls back to local inspect: `0x1400de781 cmp al, 0xfe` /
`0x1400de783 jne 0x1400de7b6` / `0x1400de785 mov edx, 8` / `0x1400de78a mov rcx, rdi` /
`0x1400de78d xor r8d, r8d` / `0x1400de790 call 0x140181f20`.

## 5. Local vs multiplayer routing

Two name matches and two handler calls are PROVEN:

| route | name match | handler call | handler |
|---|---|---|---|
| realm/operator | `0x140068e9e` `movabs rax, 0x726568746165772f` (`"/weather"`) + `0x140068ea8 cmp qword ptr [rdi], rax` | `0x140069059 call 0x1400de740` | `0x1400de740-0x1400dec3b` (sends tag `0x5c`) |
| local | `0x14006aeaa mov eax, 0x74616577` (`"weat"`) + `0x14006aeb2 mov ecx, 0x72656874` (`"ther"`) + `0x14006aebd je 0x14006e833` | `0x14006e840 call 0x140181f20` | `0x140181f20-0x140182812` (writes `0x78e4` etc.) |

The operator match comes first and is gated; on gate failure it jumps to `0x140068eef`
(cleanup/fall-through). The local `weather` compare is later in the same dispatcher. The
exact fall-through edge from `0x140068eef` to `0x14006aeaa` was not followed to completion
(recursive descent from the dispatcher entry reaches `0x140068eef` but not
`0x14006aeaa` because of indirect-jump gaps), so the selection is INFERRED from gate
outcomes plus the earlier-first layout, not fully PROVEN. A complete Binary Ninja CFG of
`0x1400685e0-0x140073d0d` would resolve it.

The routing conditions that are PROVEN:

- realm handler is entered when `client+0x5ec8 != 0`, `client+0x3878 == 1`, and NOT
  (`[rsp+0x350]` permission record is operator level 2 in `.creative-test:`);
- the permission helper returning true (or the record level being `-1`) sends control past
  the handler (fall-through), not into it;
- the realm handler itself falls back to local inspect for no/invalid argument.

## 6. Gates by category

| category | field / address | condition | evidence |
|---|---|---|---|
| privilege-like | `client+0x3878` at `0x140068ec0`; `0x1400de7c9`; `0x1402f2fc0` | `== 1` / `!= 0` | gates `/weather` operator arm, the realm handler and the operator help line. Exact meaning UNKNOWN (operator flag is plausible; `0x3878` is only described as gating the `/time`/`/weather` line in existing research: `.opencode-findings/command-1207-gamemode.md:255` ``[+0x3878]` gates the `/time`/`/weather` line (`0x1402f2fc0`).``) |
| privilege-like | permission record `[rsp+0x350]` + helper `0x1411a8390` at `0x140068ed1-0x140068ee9` | level != 2 or realm != `.creative-test:` -> handler; level 2 + `.creative-test:` -> fall through | helper disassembly §4.1 |
| gamemode-like | `client+0x5ec8` at `0x140068eb2`; help at `0x1402f2f05` | `!= 0` | `0x140068eb2 cmp byte ptr [rax + 0x5ec8], 0` / `0x140068eb9 je 0x140068eef`. Existing research identifies it as the game-mode byte (1 = creative) and an operator-block precondition; both readings exist and the exact semantics are UNKNOWN (`creative-middle-click-server-options.md:134`, `live-creative-1207.md:80-83`). |
| realm | `client+0x3bc8` at `0x1400de870-0x1400de883` | `!= -1` and low dword == parsed kind | `0x1400de881 cmp ecx, eax` / `0x1400de883 jne 0x1400de980`; existing research calls `0x3bc8` the `Option<RealmKey>` discriminant (`command-1207-home.md:91`). The equality with the weather kind is semantically unexplained (UNKNOWN). |
| realm | realm name `0x3810`/`0x3818`, realm key `0x3bd8`/`0x3be0`, current key `0x7860`/`0x7868`, `0x7fe0` | see gates 9-13 | §4.2 |
| realm | dispatcher `[rsp+0x350]` permission record | level `-1` bypasses helper | `0x140068ed1 cmp dword ptr [rax], -1` / `0x140068ed4 je 0x140069018` |
| mirror | `client+0x3bc0` / inventory `0x1f4` | no check found | neither weather handler reads `0x3bc0` or `0x1f4` in the decoded instruction streams (the realm-family fields read are `0x3bc8`, `0x3bd8`, `0x3be0`) |
| other | `0x3800`, `0x39c8`, `0xee10`, `0x3cc0`, `0x3c80`, `0x3ca0`, `0x3788` | gates 1-8 | §4.2 |
| other | local dimension state `0x7fe0`, `0x8028`, `0x8135`, `0x8136`, `0x80e0`, `0x813c` | branch checks | §3.2 |

## 7. Observable effects

**Local handler (client-side):**
- sets the weather kind/subkind bytes `client+0x78e4`/`0x78e5` (`0x140182060`, `0x140182066`);
- may set `client+0x78e9` (`0x140182083`);
- with `now`: resets/sets `0x78bc`, `0x78c0`, `0x78c4`, `0x78d8`, `0x78e6`, `0x78ea`,
  `0x7850` (`0x1401822df-0x140182356`);
- prints `§7Weather: §<name>` or `§7The weather runs by itself again.` in chat
  (`0x1401823ba`, `0x14018272b` calls to `0x14021c670`);
- does not send anything to a server (no `0x1411a1a70` call in the function).

**Realm handler (server-directed):**
- prints `§7The weather is set for everyone here.` or `§7The weather runs by itself again here`
  (`0x1400deb7c`);
- sends a client message whose first qword is `0x5c` via `0x1400debd3 call 0x1411a1a70`;
- prints `§cThe weather can't be changed here.` on any gate failure (`0x1400de990`);
- does not modify local weather state.

The UI text promises realm-wide effect ("for everyone in your realm"); the server side is
not observable in this read-only analysis and is UNKNOWN.

## 8. Persistence/type context (PROVEN strings, field attribution partly UNKNOWN)

A saved dimension record has a `weather` field: the `Dim` serde field-name run contains
`...bedshazeweatherflavoursetshauntedrecipecustomterrain_version` at VA `0x142226264`.
Type metadata also contains `struct Weather with 2 elements` (VA `0x141f51a4f`) and
`struct WeatherStep with 2 elements` (VA `0x141f51c77`) with field names `phase`
and `offset_ticks` (VA `0x142227428`, `0x142227e00`). Which two fields belong to `Weather`
is UNKNOWN, and none of this proves the command's semantics.

## 9. Unknowns

- **UNKNOWN: exact meaning of `client+0x5ec8`.** Existing research calls it both a game-mode
  byte (1 = creative) and an operator-block precondition. Resolve by tracing the server
  record that writes it (`0x1402aa59a mov byte ptr [rcx + 0x5ec8], al`) and the teardown
  (`0x14032772d`).
- **UNKNOWN: exact meaning of `client+0x3878`.** It gates the `/weather` operator arm, the
  realm handler and the operator help line. A runtime watchpoint in an operator session
  would identify its producer.
- **UNKNOWN: `client+0x3bc8` vs weather kind.** The code requires equality
  (`0x1400de881`), but `0x3bc8` is elsewhere the `Option<RealmKey>` discriminant
  (0 Home / 1 Hall / 2 Dimension per existing research). The reason a weather kind must
  equal a realm discriminant is not established.
- **UNKNOWN: `[rsp+0x350]` permission record layout** beyond level at `+0`, name pointer at
  `+0x10`, length at `+0x18`.
- **UNKNOWN: wire tag `0x5c`.** Its message name and schema are undocumented; the payload is
  built by `0x1400ddd30` from current weather state. Resolve by tracing the serializer or a
  sanctioned capture.
- **UNKNOWN: whether the server applies the requested weather realm-wide, and how `auto`
  or potion rains are interpreted server-side.**
- **UNKNOWN: whether `now` is sent or ignored on the realm path.** The realm handler never
  compares `now`; whether the extra token is rejected or silently ignored is not traced.
- **UNKNOWN: units/meaning of `0x78b8`, `0x78bc`, `0x78c0`, `0x78c4`, `0x78d4`, `0x78d8`,
  `0x78e6`, `0x78e7`, `0x78e9`, `0x78ea`, `0x7850`.**
- **UNKNOWN: exact fall-through edge from the gated operator match (`0x140068eef`) to the
  local `weather` match (`0x14006aeaa`).** A complete CFG of the dispatcher would resolve it.
- **UNKNOWN: whether `healing` and the potion-rain words are intended only for local play or
  also for the realm command.** The parser accepts them and the realm handler has name cases
  for them, but the operator help line lists only five values.

## 10. Reused sources

- `.opencode-findings/command-inventory-1207.md` (entry 65, array B, operator line)
- `.opencode-findings/command-1207-gamemode.md` (operator block, `0x5ec8`, `0x3878`,
  `.creative-test:` bypass, `0x31f8` command-list gate)
- `.opencode-findings/creative-middle-click-server-options.md` and
  `.opencode-findings/live-creative-1207.md` (`0x5ec8` as game-mode byte / gate)
- `.opencode-findings/command-1207-home.md` (`0x3bc8` RealmKey discriminant)
- `.opencode-findings/owner-identity-gates.md` (`0x3790` owner byte, mirror item `0x1f4`)
- `docs/CHAT_RESEARCH.md:16-21` for the client-side interception context:
  > `The tested
  > client intercepted slash commands locally; server-side `/global`, `/world` and
  > `/friends` are not established workarounds for that client.`
- `PROTOCOL.md` (no weather message documented), `_re/server.py` and `_re/proxy.py`
  (no weather handling found).

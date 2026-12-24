# /birds - command report, Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`. The repo-root `Pebble.exe` is the
OLDER 2026121206 build and was not used.

Method: read-only static analysis with capstone/pefile over the installed 1207 image
(`_re/peoff.py`), plus the existing inventory report. No Binary Ninja session was started,
no client/server was attached or restarted, and nothing was written except this file.
VAs are image-base VAs (`0x140000000`); for `.text`, file offset = VA - `0x140001000`.
Strings are given as file offset / VA. The binary's color marker is UTF-8 `C2 A7`; it is
written `§` below.

## Executive summary

`/birds` exists in 1207 as a purely local client command (help-table entry 60). The chat
dispatcher matches the exact 5-byte lowercase literal `birds` and calls one handler,
`0x140081420`, which implements six subcommands - `flock`, `blue`, `pecker`, `scare`,
`calm`, `clear` - plus a no-argument form that prints how many birds are around. There is
no hidden subcommand: those six comparisons are the only ones in the handler, and there is
exactly one call site for the handler in the whole image. No privilege, gamemode, realm,
mirror or multiplayer check exists in the handler or at the dispatch site; it only mutates
the local `Birds` system at `client+0xd918` and prints local chat messages. `flock`/`blue`
spawn up to 24 birds around a point (default: 7 blocks in front of the player), `pecker`
spawns one pecker, `scare` runs the flee reaction over every bird, `calm` toggles a
"birds don't mind you" flag, and `clear` empties both bird lists.

## 1. Existence and dispatch

Help-table entry 60 is authoritative (inventory `command-inventory-1207.md:106`):

```
60 /birds [flock|blue|pecker|scare|calm|clear] [x y z]   - a flock (or a lone pecker) by you; scare them all off; calm: they let you close
```

The syntax/description strings live at file `0x1f36cf3` / VA `0x141f390f3` (a byte-identical
second copy of the help strings exists at `0x2156223` / VA `0x142158623`).

Dispatch is a literal compare in the main client command chain, then a direct call:

```
0x14006a198  mov eax, 0x64726962          ; "bird"
0x14006a19d  xor eax, dword ptr [r14]
0x14006a1a0  movzx ecx, byte ptr [r14 + 4]
0x14006a1a5  xor ecx, 0x73                ; "s"
0x14006a1a8  or ecx, eax
0x14006a1aa  je 0x14006d363
...
0x14006d363  mov rcx, rsi
0x14006d366  call 0x140081420
0x14006d36b  jmp 0x14006c761
```

A scan of `.text` for `E8 rel32` calls to `0x140081420` returns exactly one hit
(`0x14006d366`), so no alias or second spelling reaches this handler. The comparison is
lowercase-only as compiled; whether the dispatcher lowercases the input line first was not
re-traced here (UNKNOWN, though other command research in this repo found a lowercase pass).

## 2. Syntax and all forms (no hidden ones found)

Handler `0x140081420`-`0x140081921` (then a tail at `0x140081922`). Entry state:
`rsi` = client pointer, `rbx` = token array (tokens after `birds`, 16 bytes each: ptr,len),
`r14` = number of tokens after `birds`.

| form | branch address | effect |
|---|---|---|
| `/birds` (no args) | `0x1400814eb` `test r14,r14` / `je 0x14008160b` | prints the bird count from `[client+0xd928]` |
| `/birds flock [n] [x y z]` | `0x140081558` compare `flock` / `je 0x14008165d` | spawns a flock (default 6) |
| `/birds blue [n] [x y z]` | `0x1400815bb` compare `blue` / `je 0x14008165d` | same spawn path with blue variant |
| `/birds pecker [x y z]` | `0x140081515` compare `pecker` / `je 0x14008152e` | spawns one pecker |
| `/birds scare` | `0x14008156e` compare `scare` / `je 0x1400816a6` | scares all birds |
| `/birds calm` | `0x1400815c7` compare `calm` / `je 0x1400816ee` | toggles the calm flag |
| `/birds clear` | `0x140081584` compare `clear` / `je 0x140081596` | empties both bird lists |
| anything else | `0x1400815d3` | prints the usage line |

Literal comparisons (verbatim disassembly):

```
0x140081558  mov eax, 0x636f6c66        ; "floc"
0x14008155f  movzx ecx, byte ptr [rdi + 4]
0x140081563  xor ecx, 0x6b              ; "k"
0x140081515  mov eax, 0x6b636570        ; "peck"
0x14008151c  movzx ecx, word ptr [rdi + 4]
0x140081520  xor ecx, 0x7265            ; "er"
0x14008156e  mov eax, 0x72616373        ; "scar"
0x140081575  movzx ecx, byte ptr [rdi + 4]
0x140081579  xor ecx, 0x65              ; "e"
0x140081584  mov eax, 0x61656c63        ; "clea"
0x14008158b  movzx ecx, byte ptr [rdi + 4]
0x14008158f  xor ecx, 0x72              ; "r"
0x1400815bb  cmp dword ptr [rdi], 0x65756c62   ; "blue"
0x1400815c7  cmp dword ptr [rdi], 0x6d6c6163   ; "calm"
```

Length-based gates precede the compares (`r12` = length of token 0): 5-byte tokens use the
`flock/scare/clear` group (`0x140081505` `cmp r12,5`), 6-byte tokens `pecker`
(`0x14008150b` `cmp r12,6`), 4-byte tokens `blue/calm` (`0x1400814fb` `cmp r12,4`).

## 3. Argument parsing details

**Position.** Default position is 7 blocks in front of the player, at the player's y
(`0x14008144c`-`0x1400814a2`: yaw from `[rcx+0xe64c]`, sin/cos via `0x141e7eb80`, distance
constant `7.0` at `0x141F1BEA0`, base position `[rsi+0xe628]`/`[rsi+0xe630]`). If at least
3 numeric tokens follow (`0x1400814a8 cmp r14,4` / `jb 0x1400814eb`), the LAST three tokens
are parsed as floats by `0x140077a40(client, &token[r14-3], 3)` (`0x1400814cb`) and replace
the default (`0x1400814d0`-`0x1400814e9`). A parse failure keeps the default. This applies
to every subcommand that uses `[rsp+0x40]` - i.e. `flock`, `blue` and `pecker`. `scare`
ignores the tokens and always uses the player position (`0x1400816a6 lea rax, [rsi + 0xe628]`),
`calm` and `clear` ignore them too.

**Flock count.** Only read for exactly 2 or 5 tokens after `birds`
(`0x140081663 cmp r14,2` / `je`; `0x140081669 cmp r14,5` / `jne 0x14008178e`), from token 1
(`[rbx+0x10]` ptr, `[rbx+0x18]` len):

```
0x140081663  cmp r14, 2
0x140081667  je 0x140081673
0x140081669  cmp r14, 5
0x14008166d  jne 0x14008178e
```

So `/birds flock 8` and `/birds flock 8 x y z` set the count; `/birds flock x y z` does
NOT (default 6 is used because token 1 `x` is only parsed in the 2/5-token forms). A single
`+`/`-` is ignored (`0x140081692`/`0x14008169b`), non-digits fall back to 6, and the value
is clamped to 1..24 (`0x140081775 cmp rax,0x18` ... `mov r15d,0x18` ... `cmovb`; zero becomes 1
at `0x140081788`). Default `r15d = 6` at `0x14008165d`.

**Ground search (flock/blue only).** After rounding x/z to integers
(`0x141e7ee30` = roundf; `cvttss2si` at `0x1400817b4`, `0x1400817db`), y is searched from
127 down to 0 (`edi = 0x81`; `r15d = edi - 2`; `dec edi` / `cmp edi,1` / `jbe`):

```
0x14008182f  call 0x1407d2170          ; world lookup at (x, y, z), rcx = [rsi+0x88f0]
0x140081839  mov ecx, eax
0x14008183b  call 0x1407fd0a0          ; id -> definition pointer
0x140081840  cmp byte ptr [rax + 0x36], 1
0x140081844  jne 0x140081810
```

The first y whose definition byte `+0x36` equals 1 is used; if none, y = -1
(`0x140081848 mov r15d, 0xffffffff`). The spawn point is that block's centre plus one in y:

```
0x14008185c  cvtdq2ps xmm0, xmm1       ; [y, z]
0x14008185f  addps xmm0, xmmword ptr [rip + 0x1e9a66a]   ; (1.0, 0.5) at 0x141F1BED0
0x1400817f5  addss xmm6, dword ptr [rip + 0x1e9a6c7]     ; x + 0.5 (0.5 at 0x141F1BEC4)
```

i.e. `(x+0.5, y+1.0, z+0.5)`. Whether `[def+0x36] == 1` means "solid" is INFERRED from the
+1.0 y offset, not proven.

## 4. What each form does

`client+0xd918` is the start of a `Birds` system struct. Fields proven by use:

- `+0x08` vec A pointer, `+0x10` vec A length (elements 0x98 bytes) - the birds counted by
  the no-arg form and emptied by `clear`;
- `+0x20` vec B pointer, `+0x28` vec B length (elements 0x18 bytes) - also emptied by `clear`,
  also walked by `scare`;
- `+0x58`/`+0x60` RNG state/counter (used by the spawn helpers);
- `+0x68` calm flag (byte; `client+0xd980`).

Field names/layout are INFERRED from access patterns; `src/birds.rs` is present in the
binary's source-module strings (`_re/extracted/source_modules.txt:103`).

**flock / blue** (`0x140081871`-`0x1400818e1`):

```
0x140081871  lea rcx, [rsi + 0xd918]   ; Birds*
0x140081893  mov r9, qword ptr [rsp + 0x68]   ; count
0x140081898  lea r8, [rsp + 0x58]              ; position
0x14008189d  call 0x1408e4650
```

`edx` is the blue flag (`0x14008187e`-`0x14008188c`: `cmp dword ptr [rax], 0x65756c62` /
`sete dl`). `0x1408e4650` takes `rcx = Birds*`, `dl = blue`, `r8 = position`, `r9 = count`,
generates random offsets around the point and pushes birds into vec A
(`0x1408e48c4 mov rbx, qword ptr [rdi + 0x10]`). It calls `0x1408e4960` with
`r8 = blue flag`, `r9d = 1` (`0x1408e48b3 movzx r8d, byte ptr [rsp + 0x33]` / `0x1408e48b9 mov r9d, 1`).

**pecker** (`0x14008152e`-`0x140081546`): `0x1408e44b0(Birds*, world=[rsi+0x88f0], pos)`,
which offsets the point by half a block (`0x1408e44c6 addss xmm0, dword ptr [r8 + 8]`;
`0x1408e44d1 addps xmm1, xmmword ptr [rip + 0x169c768]`) and calls `0x1408e4960` with
`r8b = 2`, `r9d = 0` (`0x1408e44f5 mov r8b, 2` / `0x1408e44f8 xor r9d, r9d`), then
`0x1408e3790`. The variant argument is thus 0 = normal bird, 1 = blue, 2 = pecker (INFERRED
mapping of the `r8` argument; the entity kind ids are not proven here).

**scare** (`0x1400816a6`-`0x1400816e9`): copies the player position and calls
`0x1408e5eb0(Birds*, world, &pos)`. That function walks vec B (`[rcx+0x20]`/`[rcx+0x28]`,
stride 0x18) and vec A (`[rbx+8]`/`[rbx+0x10]`, stride 0x98), skipping entries with
`[rax+rbp] != 0` or `[rax+rbp+0x90] == 4` (`0x1408e6052 cmp byte ptr [rax + rbp + 0x90], 4`),
and calls `0x1408e4f40` per bird with the position and a flag.

**calm** (`0x1400816ee`-`0x140081715`): toggles the byte at `client+0xd980` and prints one of
two messages depending on the previous value:

```
0x1400816ee  movzx eax, byte ptr [rsi + 0xd980]
0x1400816f7  xor cl, 1
0x1400816fa  mov byte ptr [rsi + 0xd980], cl
0x140081700  test al, al
0x140081702  je 0x140081922
```

Downstream users of the flag (byte pattern `80 d9 00 00` scans): reader
`movzx r8d, byte ptr [rax+0xd980]` at `0x140f368de`, reader
`test byte ptr [rax+0xd980], 0x40` at `0x14144fe7f`, writer
`mov byte ptr [r14+0xd980], 0` at `0x14023763f`. Their meaning (flee radius, etc.) is UNKNOWN.

**clear** (`0x140081596`-`0x1400815b9`):

```
0x140081596  mov qword ptr [rsi + 0xd928], 0   ; vec A length
0x1400815a1  mov qword ptr [rsi + 0xd940], 0   ; vec B length
```

The backing allocations are not freed; only the lengths are zeroed.

## 5. Feedback messages (exact strings)

| message | file offset | VA | length passed |
|---|---|---|---|
| `§7⟨n⟩ birds about.` (no-arg; one leading 0x03 byte at the pointer) | `0x1f37f26` | `0x141f3a326` | format via `0x141e5d5e0` |
| `§cUsage: /birds [flock|blue|pecker|scare|calm|clear] [x y z]` | `0x1f37f39` | `0x141f3a339` | `0x3d` (61) |
| `§7The birds are gone.` | `0x1f37f76` | `0x141f3a376` | `0x16` (22) |
| `§7The birds are shy again.` | `0x1f37f8c` | `0x141f3a38c` | `0x1b` (27) |
| `§7The birds don't mind you now.` | `0x1f37fa7` | `0x141f3a3a7` | `0x20` (32) |
| `§7Off they go.` | `0x1f37fc7` | `0x141f3a3c7` | `0xf` (15) |
| `§7A lone bird turned up.` | `0x1f37fd6` | `0x141f3a3d6` | `0x19` (25) |
| `§7A flock of ⟨n⟩ came down.` (one leading 0x0e byte at the pointer) | `0x1f37ff0` | `0x141f3a3f0` | format via `0x141e5d5e0` |

The `⟨n⟩` placeholders are stored as `C0` + an index byte (e.g. `C0 0D` in "birds about.",
`C0 0B` in "A flock of ... came down."), consumed by the formatter `0x141e05920`. The leading
`0x03`/`0x0e` bytes before `§7` in the two formatted messages are part of the referenced
string in the binary; their meaning is UNKNOWN.

## 6. Gates and routing

- **Privilege / gamemode / realm / mirror:** none. The handler contains no branch on
  gamemode, operator/owner bytes, realm, or the magic-mirror item id `0x1f4`; the dispatch
  site (`0x14006d363`-`0x14006d36b`) is an unconditional call after the name match.
- **Local vs multiplayer:** local. `birds` is not in either static multiplayer command array
  (array A `0x1422182f0`, array B `0x142218418`, inventory section 2), and the handler only
  touches local client state (`client+0xd918`) and local chat printing - no network send or
  server request appears in it. Whether the local `Birds` system is active in a multiplayer
  realm is UNKNOWN (not tested, no realm check exists in this path).

## 7. UNKNOWNs

- Exact entity kinds spawned for normal/blue/pecker birds (variant argument 0/1/2; the
  entity table in `monsters-entities-1207.md:148` lists `2 bird | 3 bird_blue | 4 bird_pecker`,
  but the mapping from `r8` to those ids is INFERRED, not traced).
- Meaning of the vec B records (0x18-byte stride) and of `[def+0x36] == 1` in the ground search.
- What the calm flag (`client+0xd980`) changes in bird AI (readers at `0x140f368de`,
  `0x14144fe7f`; writer at `0x14023763f`).
- Exact per-bird effect of `0x1408e4f40` during `scare` (flee reaction assumed from usage).
- Multiplayer availability and server reconciliation (none expected: the command is local).
- Uppercase `/BIRDS` acceptance (dispatcher lowercasing not re-traced here).

## 8. Key addresses (1207 image)

- Help syntax/description strings: `0x1f36cf3` / `0x141f390f3` (copy at `0x2156223`).
- Dispatcher literal: `0x14006a198`-`0x14006a1aa`; call `0x14006d366`.
- Handler: `0x140081420` (ret `0x140081921`, tail `0x140081922`).
- Position parse: `0x1400814a8`-`0x1400814e9` (helper `0x140077a40`).
- Count parse/clamp: `0x140081663`-`0x14008178e` (`0x140081775` clamp).
- Ground search: `0x1400817fd`-`0x140081848` (`0x1407d2170`, `0x1407fd0a0`).
- Spawn flock: `0x14008189d call 0x1408e4650`; pecker `0x140081541 call 0x1408e44b0`;
  scare `0x1400816cf call 0x1408e5eb0`; variant helper `0x1408e4960`.
- Calm toggle: `0x1400816ee`-`0x140081715`; clear: `0x140081596`-`0x1400815b9`;
  count display: `0x14008160b`.
- Message strings: see section 5.

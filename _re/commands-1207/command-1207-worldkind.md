# `/worldkind` (and `/worldtype`) - Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build; all addresses below are for 1207.

Method: read-only static analysis with `pefile` + `capstone` (system Python), plus raw byte/string
inspection. No Binary Ninja session existed (`bn.status` returned `{"session":null,"ready":false}`), so
no fresh BN analysis was started; the existing `_re/decompiled` dumps were grepped first and none
mention `worldkind`. No binary, save, asset or tracked file was modified; no client was attached or
restarted. Addresses are VAs (`0x140xxxxxx`); for `.rdata` strings the file offset is also given.
Quoted instruction text is verbatim capstone output; quoted strings are verbatim bytes from the image.

## Executive summary

- `/worldkind` is a real dispatched command in this build, reachable only from the local command
  chain (not from the multiplayer command path). `/worldtype` is an undocumented alias that jumps to
  the same handler (`0x14006b186` and `0x14006b1a5` both `je 0x14006cd21`).
- Syntax: one argument. Documented as `normal|villages|dungeons`; the shared parser also accepts
  `home`, `default` (-> normal), `village`, `village_test` (-> villages), `dungeon`, `dungeon_test`
  (-> dungeons).
- It stores the parsed kind into a client-side byte at VA `0x141E834D8` (file `0x1E81CD8`) and prints
  `§7The next new world will be: <kind>`.
- The next world layout consumes that byte and immediately resets it to 0 (normal): the layout entry
  `0x14128DDE0` maps the kind to a layout mode (`4` = villages, `5` = dungeons, normal = `3` only when
  `PEBBLE_LAYOUT=streamed`, else the caller-supplied mode) and calls the layout builder `0x141288D40`.
- No privilege, gamemode, realm, mirror or other gate exists on this path. The only conditions are
  (a) the dispatcher's local-session branch and (b) argument presence/validity.

## 1. Existence and syntax

The command is not in the 78-entry built-in `/help` table - it is one of the "real commands proven
outside the main help table" listed in the inventory (`.opencode-findings/command-inventory-1207.md:24-26`:
"Outside the help table there is a further set of real commands proven by usage strings: ... `/worldkind`, `/test`, `/testsave`").

Usage string, file `0x1f34bfb` / VA `0x141f36ffb` (the inventory cites the offset of the `/` at
`0x1f34c02`; the string starts at the `U`):

```
Usage: /worldkind normal|villages|dungeons
```

The command name appears exactly once as ASCII in the whole image (only inside this usage string), so
the dispatcher matches it by immediates, not by a string pointer.

## 2. Dispatch and local-vs-multiplayer routing

Dispatcher function: `0x1400685E0-0x140073D0D` (`.pdata` range RVA `0x685e0`).

Session branch at `0x14006880A` (client pointer in `rsi`):

```
14006880a:	cmp	dword ptr [rsi + 0x39c8], -1
140068811:	je	0x140069e7e
140068817:	lea	r12, [rsi + 0x39c8]
```

- `client+0x39C8 == -1` -> local command chain at `0x140069E7E` (prefix check
  `140069e83: cmp byte ptr [rax], 0x2f`, i.e. the input must start with `/`).
- Otherwise the multiplayer command path at `0x140068817` runs (it lowercases the input and handles
  `/gm`, `/tp`, `/realm`, `/leaderboard`, ...).

The `/worldkind` matcher lives in the local chain:

```
14006b16d:	movabs	rax, 0x6e696b646c726f77      ; "worldkin"
14006b177:	xor	rax, qword ptr [r14]
14006b17a:	movzx	ecx, byte ptr [r14 + 8]
14006b17f:	xor	rcx, 0x64                    ; 'd'
14006b186:	je	0x14006cd21
14006b18c:	movabs	rax, 0x707974646c726f77      ; "worldtyp"
14006b1a5:	je	0x14006cd21
```

Because this is the only `worldkin` immediate in the image, the multiplayer path cannot match
`/worldkind`; in a multiplayer session the command is never handled by this code. What happens to it
there is **UNKNOWN**: the multiplayer path's fallback prints
`That command is unavailable in this session.` (VA `0x141f43762`, printed at `0x140069A01`:
`14006a01: lea rdx, [rip + 0x1ed9d5a]` / `mov r8d, 0x2c`), but whether any unmatched slash command is
forwarded verbatim to the server was not proven. `docs/CHAT_RESEARCH.md:20` notes the tested client
"intercepted slash commands locally; server-side `/global`, `/world` and `/friends` are not
established workarounds for that client". A runtime test in a multiplayer session (or a full CFG trace
of the multiplayer fallthrough) would resolve it.

## 3. Gates

No gate of any of the asked kinds exists on the `/worldkind` path:

| gate | result |
|---|---|
| privilege / operator | none - no owner/op check, no `client+0x3790` test-realm check |
| gamemode | none - no creative/spectator check |
| realm | only the dispatcher branch `client+0x39C8 == -1` (`0x14006880A`/`0x140068811`), which selects local vs multiplayer handling |
| mirror | none - no `client+0x3bc0` / item `0x1f4` check |
| other | argument presence and validity (below) |

Handler `0x14006CD21`:

```
14006cd21:	cmp	qword ptr [rsp + 0x40], 0
14006cd27:	je	0x14006d530                    ; no argument -> usage
14006cd35:	call	0x14126ee90                    ; parse first argument
14006cd3a:	cmp	al, 0xff
14006cd3c:	je	0x14006d530                    ; invalid -> usage
```

The usage path (`0x14006D530`) calls the kind accessor `0x141316ED0`, formats
`08 §7Now: <placeholder>. Usage: /worldkind normal|villages|dungeons` (template VA `0x141f36fee`,
file `0x1f34bee`; one formatting argument, the current kind name) and prints it via `0x14021C670`.
The exact rendering of the `0xC0` placeholder bytes was not decoded; only the visible literal text is
proven.

## 4. Argument parser

`0x14126EE90` (function `0x14126EE90-0x14126F007`) is a jump-table string matcher:

```
14126eeb4:	add	rax, -4
14126eeb8:	cmp	rax, 8
14126eebc:	ja	0x14126ef9e                    ; length outside 4..12 -> 0xff
14126eec9:	movsxd	rax, dword ptr [rdx + rax*4]
14126eed0:	jmp	rax
```

Accepted strings and return codes (from the compare immediates):

| input | branch | code |
|---|---|---|
| `home` (`0x14126eed2: cmp dword ptr [rcx], 0x656d6f68`) | -> `0x14126ef7c` | 0 |
| `default` (`0x14126eee3: mov eax, 0x61666564` / `xor edx, 0x746c7561`) | -> `0x14126ef7c` | 0 |
| `normal` (`0x14126ef67: mov eax, 0x6d726f6e` / `xor edx, 0x6c61`) | -> `0x14126ef7c` | 0 |
| `village` (`0x14126efa3: movabs rdx, 0x746567616c6c6976`) | -> `0x14126efe7` | 1 |
| `villages` (`0x14126ef80: movabs rax, 0x736567616c6c6976`) | -> `0x14126efe7` | 1 |
| `village_test` (`0x14126ef29: movabs rax, 0x5f6567616c6c6976`) | -> `0x14126efe7` | 1 |
| `dungeon` (`0x14126ef11: mov eax, 0x676e7564` / `xor edx, 0x6e6f6567`) | -> `0x14126efe2` | 2 |
| `dungeons` (`0x14126ef8f: movabs rax, 0x736e6f65676e7564`) | -> `0x14126efe2` | 2 |
| `dungeon_test` (`0x14126ef49: movabs rax, 0x5f6e6f65676e7564`) | -> `0x14126efe2` | 2 |
| anything else (`14126ef9e: mov sil, 0xff`) | | 0xff |

Result codes: `14126ef7c: xor esi, esi` (0), `14126efe7: mov sil, 1`, `14126efe2: mov sil, 2`.
The `home`/`default`/`*_test` aliases are undocumented in the usage text - the parser is shared with
another caller (section 6), which likely explains them.

## 5. State: the pending world kind

Handler storage at `0x14006CD55`:

```
14006cd55:	mov	byte ptr [rip + 0x1e1677d], dl   ; -> 0x141E834D8
```

- VA `0x141E834D8` (file `0x1E81CD8`, `.data`), initial value `0xff` ("unset"), inside a 16-byte slot
  at `0x141E834D0` whose first qword is `3`.
- Immediately after, the handler renders the kind name from a table: lengths at `0x141F49830`
  (`06 08 08`), pointers at `0x141F49838` -> `0x141f3bd5b` = `normal`, `0x141f36c63` = `villages`,
  `0x141f36b0d` = `dungeons`. The feedback template is at `0x141F37026` (file `0x1f34c26`):
  `1f §7The next new world will be: ` + one placeholder.

## 6. Observable effects (what the world kind changes)

The only reader of the byte is the accessor `0x141316ED0`:

```
141316ed7:	movzx	eax, byte ptr [rip + 0xb6c5fa]   ; -> 0x141E834D8
141316ede:	cmp	al, 0xff
```

- If set: `al % 3` (magic division `imul ecx, ecx, 0xab; shr ecx, 9`) indexes the identity table at
  `0x142230244` (`00 01 02`) and the value is returned (`0x141316f01: jmp 0x141316f9b`).
- If unset: it reads the environment variable `PEBBLE_WORLD` (12 bytes at `0x142230238`,
  `141316f06: lea rdx, [rip + 0xf1932b]`, via `0x141E26620`), parses it with the same parser, and
  stores the result back into the global (`141316f95: mov byte ptr [rip + 0xb6c53d], cl`). Invalid or
  missing -> 0 (normal).

Call sites of the accessor: `0x14006D530` (the usage message) and `0x14128DDF2`. The second is the
world-layout entry `0x14128DDE0`:

```
14128ddf2:	call	0x141316ed0
14128ddf7:	mov	byte ptr [rip + 0xbf56da], 0      ; clears 0x141E834D8 back to normal
14128de00:	je	0x14128de1f
14128de05:	mov	r8d, 4
14128de0b:	cmp	eax, 1
14128de0e:	je	0x14128deab
14128de14:	mov	r8d, 5
```

So the kind selects a layout mode: villages -> `4`, dungeons -> `5`; normal -> the caller-supplied
mode (`bl`), except that when `PEBBLE_LAYOUT` (13 bytes at `0x14222DED2`) equals `streamed`
(`14128de51: movabs rax, 0x64656d6165727473`) it becomes `3` (`14128de75: mov r8d, 3`). The mode is
passed to the layout builder `0x141288D40` at `0x14128DEBE` (`call 0x141288d40`), a 0x3AEE-byte
function that jump-dispatches on `r8d` (`141288d90: lea rcx, [rip + 0xf9890d]` / `jmp rax`).
Callers of `0x14128DDE0`: `0x14020AF2F` and `0x1409DB3CE`.

Net effect: `/worldkind` primes the layout mode used the next time a world layout is built, and the
setting is one-shot (cleared to normal on use). The exact visible content differences (e.g. whether
villages/dungeons modes force village or dungeon generation) are **UNKNOWN**; the strings
`Building villages...` / `Raising roofs...` (file `0x1f79179`) are consistent with village generation
but were not linked to this mode.

## 7. Other writer

A second writer of the same byte exists at `0x141178650`, inside function
`0x1411771F0-0x14117E267`, after parsing a string with the same parser at `0x141178610`:

```
141178610:	call	0x14126ee90
14117862d:	cmp	bpl, 0xff
141178631:	je	0x14117ace0
141178650:	mov	byte ptr [rip + 0xd0ae82], al   ; -> 0x141E834D8
```

The source of that string is **UNKNOWN** (the containing function has no `.rdata` string references in
a bounded scan); it is plausibly a save/config restore path. Resolving it needs a trace of that
function's arguments.

## 8. Unknowns

1. Multiplayer behaviour of `/worldkind` (forwarded to server vs rejected). The client has no
   worldkind matcher in the multiplayer path; the fallback message suggests rejection. Resolve with a
   runtime test in a multiplayer session or a CFG trace of the multiplayer fallthrough.
2. Exact visual effects of layout modes 3/4/5. Resolve by tracing `0x141288D40`'s jump-table targets
   or by generating worlds with each mode.
3. Source of the string parsed by the second writer `0x141178650`. Resolve by argument tracing.
4. Case sensitivity of the local command name match (the chain compares lowercase literals; the
   multiplayer path demonstrably lowercases, the local path's folding was not established).
5. Exact rendering of the `0xC0 xx` placeholder bytes in the message templates.

## 9. Evidence index

- `0x14006b16d` `movabs rax, 0x6e696b646c726f77` ("worldkin"); `0x14006b186 je 0x14006cd21`
- `0x14006b18c` `movabs rax, 0x707974646c726f77` ("worldtyp"); `0x14006b1a5 je 0x14006cd21`
- `0x14006880a` `cmp dword ptr [rsi + 0x39c8], -1`; `0x140068811 je 0x140069e7e`
- `0x140069e83` `cmp byte ptr [rax], 0x2f`
- `0x14006cd21` `cmp qword ptr [rsp + 0x40], 0`; `0x14006cd27 je 0x14006d530`
- `0x14006cd35` `call 0x14126ee90`; `0x14006cd3a cmp al, 0xff`; `0x14006cd3c je 0x14006d530`
- `0x14006cd55` `mov byte ptr [rip + 0x1e1677d], dl` -> `0x141E834D8`
- `0x14006d530` `call 0x141316ed0`
- `0x14126eeb4` `add rax, -4`; `0x14126eeb8 cmp rax, 8`; `0x14126eebc ja 0x14126ef9e`
- `0x14126ef7c` `xor esi, esi`; `0x14126efe7 mov sil, 1`; `0x14126efe2 mov sil, 2`; `0x14126ef9e mov sil, 0xff`
- `0x141316ed7` `movzx eax, byte ptr [rip + 0xb6c5fa]` -> `0x141E834D8`
- `0x141316f06` `lea rdx, [rip + 0xf1932b]` -> `PEBBLE_WORLD`
- `0x141316f95` `mov byte ptr [rip + 0xb6c53d], cl` -> `0x141E834D8`
- `0x14128ddf2` `call 0x141316ed0`; `0x14128ddf7 mov byte ptr [rip + 0xbf56da], 0` -> `0x141E834D8`
- `0x14128de1f` `lea rdx, [rip + 0xfa00ac]` -> `PEBBLE_LAYOUT`; `0x14128de51 movabs rax, 0x64656d6165727473` ("streamed")
- `0x14128debe` `call 0x141288d40`
- `0x141178650` `mov byte ptr [rip + 0xd0ae82], al` -> `0x141E834D8`
- `0x141f36ffb` (file `0x1f34bfb`) `Usage: /worldkind normal|villages|dungeons`
- `0x141f36fee` (file `0x1f34bee`) bytes `08 c2 a7 37 Now: 20 c0 2c 2e 20 Usage: /worldkind normal|villages|dungeons`
- `0x141f37026` (file `0x1f34c26`) bytes `1f c2 a7 37 The next new world will be: 20`
- `0x141f49830` lengths `06 08 08`; `0x141f49838` pointers -> `normal`, `villages`, `dungeons`
- `0x142230244` table `00 01 02`
- `0x141f43762` `That command is unavailable in this session.` (referenced at `0x140069a01`)

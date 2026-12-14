# `/list` in Pebble 2026121207 (multiplayer array A)

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-computed in this session with `Get-FileHash`). The repo-root `Pebble.exe` is the older
2026121206 build and was not used. Image base `0x140000000`; every VA below is for the
installed 1207 image.

Method: read-only static analysis - PE section mapping (repo `_re/peoff.py` logic re-implemented
in a throw-away temp script), capstone linear disassembly, RIP-relative xref scans over `.text`,
and raw string/offset inspection. No Binary Ninja session was started (no bn server was used),
no client or service was attached to or restarted, and no binary, save, asset or tracked file was
modified. Places marked UNKNOWN are unproven; what would resolve them is named.

Prior research reused: `.opencode-findings/command-inventory-1207.md`,
`.opencode-findings/command-1207-tpa.md`, `.opencode-findings/command-1207-leaderboard.md`,
`.opencode-findings/friend-system-1207.md`, `docs/CHAT_RESEARCH.md`.

## Executive summary

`/list` is a real client command in 1207 and one of the 13 unconditional names in multiplayer
command array A. The chat dispatcher (`0x1400685e0`-`0x140073d0d`) matches the exact 5-char token
`/list` (`0x1400694e9`-`0x1400694f9`) and executes it entirely client-side at
`0x14006bdf2`-`0x14006bf62`: it reads the local online-player roster
(`client+0x55a8` pointer / `client+0x55b0` count, 0x50-byte records), extracts each record's name
field (record `+0x40`/`+0x48`), joins the names with `", "`, and prints one chat line built from
the template at `0x141f43867` = `Online (` {count} `): ` {names}. There is no privilege,
gamemode, mirror, owner or realm-key check in the arm; `/list` is in the available-command set
unconditionally, and the test-realm classifier `0x1411e3780` has no `/list` case (default allow).
No network send occurs in the arm.

## 1. Existence and syntax

- Multiplayer command array A: string blob at VA `0x1422182f0`, `(ptr,len)` descriptor table at
  VA `0x142218348` (file `0x2215f48`), 13 entries of 16 bytes. `/list` is index 4:
  `{ ptr 0x14221830e, len 5 }` at `0x142218388`. Raw bytes at file `0x2215f0e`:
  `2f 6c 69 73 74 2f 72 65 61 6c 6d ...` = `/list/realm/...`.
  Cross-check: `friend-system-1207.md:67`
  > `| 4 | `0x142218388` | `0x14221830e` | 5 | `/list` |`

  and `command-inventory-1207.md:135-136`
  > - Array A, file `0x2215ef0` / VA `0x1422182f0`:
  >   `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`

- `/list` is **not** in the 78-entry built-in help table (no `/list` appears in
  `command-inventory-1207.md` section 1). It is advertised by the `/commands` block instead:
  `0x141f438b2`, 45 bytes, printed at `0x140069870`:
  `2f 6c 65 61 64 65 72 62 6f 61 72 64 20 c2 b7 20 ... 2f 6c 69 73 74` = `/leaderboard · /auction · /friends · /list`.
  Cross-check: `command-1207-leaderboard.md:163`
  > `   140069877:	mov    $0x2d,%r8d                    ; 45 bytes: "/leaderboard · /auction · /friends · /list"`

- Syntax: `/list` exactly, no arguments. The help block shows no parameter form for it, and the
  handler never parses arguments (the args pointer/length in `rax`/`r9` are unused in
  `0x14006bdf2`-`0x14006bf62`). Command matching is case-insensitive: the dispatcher lowercases
  the command token before dispatch (SIMD ASCII fold at `0x14006891d`-`0x140068979`, and the
  scalar fold trick `lea r8d,[rcx-0x41]; cmp r8b,0x1a; setb; shl 5; or` at `0x14006867b`-`0x1400686f8`
  used for the `/clearchat` fast path).

- `/realm` is a **separate** command, not a subcommand of `/list`: the len-6 arm at
  `0x140069e3d` compares `/rea` + `lm` and jumps to `0x14006a041`:
  `140069e3d  b8 2f 72 65 61     mov      eax, 0x6165722f        ; "/rea"`
  `140069e44  0f b6 4f 04       movzx    ecx, byte ptr [rdi + 4]`
  `140069e48  66 81 f1 6d 6c    xor      ecx, 0x6d6c            ; "lm"` The second `/commands` line `0x141f438df`, 43 bytes,
  `2f 72 65 61 6c 6d 20 5b 6e 61 6d 65 5d 20 c2 b7 ...` = `/realm [name] · /tpa <player> · /tpaccept`,
  printed at `0x1400698ac` (`lea rdx,[rip+0x1eda02c]; mov r8d,0x2b; call 0x14021c670`), confirms
  `/list/realm [name]` in the string blob is two commands glued together.
  Cross-check: `command-1207-leaderboard.md:167`
  > `   1400698b3:	mov    $0x2b,%r8d                    ; 43 bytes: " /realm [name] · /tpa <player> · /tpaccept"`

## 2. Dispatch addresses

Dispatcher function bounds from `.pdata`: `0x1400685e0`-`0x140073d0d`. The command token is split
from the line at `0x140068878` (`lea rcx,[rsp+0x1c0]; call 0x140025e50`), so `rbx` is the token
length and `rax`/`r9` hold the first argument (proved by the `/dungeon new` check:
`1400693b9 test rax,rax` / `1400693be cmp r9,3` / `1400693c4 movzx ecx,word [rax]` /
`1400693c7 xor ecx,0x656e`).

`/list` match path (verbatim disassembly, capstone):

```
140069401  cmp      byte ptr [rdi], 0x2f
140069404  jne      0x14006943a
140069406  cmp      rbx, 6
14006940a  je       0x140069e3d
140069410  cmp      rbx, 5
140069419  jne      0x140069e5b
14006941f  mov      eax, 0x73696c2f
140069424  xor      eax, dword ptr [rdi]
140069426  movzx    ecx, byte ptr [rdi + 4]
14006942a  xor      ecx, 0x74
14006942d  or       ecx, eax
14006942f  jne      0x140069e5b
140069435  jmp      0x1400694bd
```

and the decisive second compare:

```
1400694e9  mov      eax, 0x73696c2f
1400694ee  xor      eax, dword ptr [rdi]
1400694f0  movzx    ecx, byte ptr [rdi + 4]
1400694f4  xor      ecx, 0x74
1400694f7  or       ecx, eax
1400694f9  je       0x14006bdf2
```

`0x73696c2f` is `/lis` little-endian and `0x74` is `t`; the 5-byte token must equal `/list`.
Raw bytes at `0x1400694e9`: `b8 2f 6c 69 73 33 07 0f b6 4f 04 83 f1 74 09 c1 0f 84 f3 28 00 00`.

Handler bounds: `0x14006bdf2`-`0x14006bf62` (ends by jumping to the shared dealloc/epilogue at
`0x14006c6d6`/`0x14006c6db`).

## 3. Local-vs-multiplayer routing

- **Executed locally, not forwarded as chat text.** The arm reads local client state only:

```
14006bdf2  mov      rdx, qword ptr [rsi + 0x55a8]
14006bdf9  mov      rax, qword ptr [rsi + 0x55b0]
14006be00  lea      r8, [rax + rax*4]
14006be04  shl      r8, 4
14006be08  add      r8, rdx
14006be0b  lea      rcx, [rsp + 0x290]
14006be13  call     0x140418cb0
```

  Raw bytes: `48 8b 96 a8 55 00 00 48 8b 86 b0 55 00 00 4c 8d 04 80 49 c1 e0 04 49 01 d0`.

- The whole arm contains exactly these calls: `0x140418cb0` (map roster records -> name slices),
  `0x140df5120` (join with separator), `0x1413541b0` (dealloc, 3x), `0x141e5d5e0` (template
  format), `0x14021c670` (chat-notice print). There is **no** call to the connection send helper
  `0x1411a1a70` - the send used by `/tpa`:
  `command-1207-tpa.md:180`
  > 0x1400dffa0  e8cb1a0c01            call 0x1411a1a70

- `client+0x55a8` / `+0x55b0` is the online player roster also used for `/tpa` target lookup:
  `command-1207-tpa.md:119`
  > The online roster searched first is at `client+0x55a8/+0x55b0`; name comparison is

- `/list` is part of array A, the multiplayer command-name source (not the dispatcher itself).
  The builder `0x14118cfc0` is called from `0x14018c5b4` and `0x14018caf8` and copies all 13
  array-A names unconditionally:
  `command-1207-tpa.md:63`
  > - **Array A is a command-name source, not a dispatcher.** The builder `sub_14118cfc0` (called from

  and `command-1207-tpa.md:70`
  > `/tpa` itself is in the unconditional 13.

  (Only `/list`'s sibling names are appended conditionally: `/visit` if `client+0x3540 != 0`,
  `/tp /gamemode /op /deop` if `client+0x5848 != 0`, `/kick /ban /unban` if additionally
  `+0x5848 == 1` and `+0x584a == 1`, `/time /weather` if `+0x31f8 == 1`.)

## 4. Gates (branch addresses)

### 4.1 No per-command gate in the `/list` arm

The only client offsets touched by `0x14006bdf2`-`0x14006bf62` are `+0x55a8`, `+0x55b0`,
`+0xddd8`, `+0xdde0` (chat entry vector):

```
14006bdf2  mov      rdx, qword ptr [rsi + 0x55a8]
14006bdf9  mov      rax, qword ptr [rsi + 0x55b0]
```

```
14006bf11  mov      rax, qword ptr [rsi + 0xdde0]
14006bf18  test     rax, rax
14006bf1b  je       0x14006bf33
14006bf1d  mov      rcx, qword ptr [rsi + 0xddd8]
```

No read of `+0x3bc0` (mirror capability), `+0x3790` (owner/test), `+0x3bc8` (realm key), a gamemode
field or `+0x680` (connection) occurs in the arm. For contrast, the mirror/owner gate meanings are
documented in `command-1207-tpa.md:23-25`
  > `client+0x3bc0 != 0` (server-granted mirror capability) **or** inventory item id `0x1f4` (inferred
  > `magic_mirror`). The only writer of `+0x3bc0` in the whole 1207 `.text` is `0x1402acc66`, inside the
  > server-message arm for the 6-byte tag `0x5042465254560004` (`PBFRTV` v4); `welcome.mirror` does not feed it.

### 4.2 Command-availability set (no privilege requirement for `/list`)

`/list` is in the always-copied 13 of `0x14118cfc0`; the conditional appends are for operator
commands and `/visit` only:
`command-1207-leaderboard.md:146`
  > - `/leaderboard` needs **no** flag: it is in the always-copied 13.

(The same applies to `/list` - it is in the same unconditional base array.)

### 4.3 Test-realm classifier `0x1411e3780` (called at `0x1400693e6`)

The classifier returns "allow" by default and has **no** `/list` case. Entry:

```
1411e3780  mov      al, 1
1411e3782  add      rdx, -2
1411e3786  cmp      rdx, 9
1411e378a  ja       0x1411e3ae3
```

`0x1411e3ae3` is `c3` (`ret`). A byte search for `list`/`/lis` over
`0x1411e3700`-`0x1411e3e00` (covering all jump-table arms) returns 0 hits. The classifier does
match other 4-char commands, e.g.:
`1411e37d9 cmp dword ptr [rcx], 0x6170742f` ("/tpa") / `1411e37df je 0x1411e3c4a` and
`0x1411e3c4a xor eax, eax`. So `/list`, unlike `/dim /tpa /msg /new`, is not classified as a
restricted command in this filter.

### 4.4 Chat-input availability lookup `0x14018c420`

This function (callers `0x140038928` and `0x140043749`) compares candidate command names against
the set produced by `0x14118cfc0` (`call 0x14118cfc0` at `0x14018c5b4`). `/list` is always in
that set, so it can never fail this membership test. The callers' wider semantics (suggestion
rendering vs. chat input layout) were not fully traced - see Unknowns.

## 5. Observable effects - the chat line

Template pointer: `14006bed2  lea rdx, [rip + 0x1ed798e]` -> `0x141f43867` (the only xref to that
address in the whole `.text`). Raw 16 bytes there:

```
08 4f 6e 6c 69 6e 65 20 28 c0 03 29 3a 20 c0 00
   'O' 'n' 'l' 'i' 'n' 'e' ' ' '('      ') '':' ' ' '
```

i.e. `[0x08]"Online (" [0xc0] [0x03] "): " [0xc0] [0x00]`.

Template engine `0x141e69580` (called at `0x14006bee9`, signature `(out, template, args)`): ASCII
bytes are length-prefixed literals - `[len][len bytes]` - and `0xc0` is a placeholder that consumes
the arguments **in order**:

```
141e695df  lea      r14, [r15 + 1]
141e695e3  movzx    r12d, al
141e695eb  mov      rcx, rdi
141e695ee  mov      rdx, r14
141e695f1  mov      r8, r12
141e695f4  call     r13              ; write [r15+1 .. +len]
```

```
141e69614  cmp      r12d, 0xc0
141e6961b  jne      0x141e69657
141e6961d  mov      rax, rbx
141e69620  shl      rax, 4
...
141e696d2  mov      rcx, qword ptr [rsi + rax]
141e696d6  lea      rdx, [rbp - 0x18]
141e696da  call     qword ptr [rsi + rax + 8]
141e696e2  inc      rbx
```

After a `0xc0` placeholder the next byte is read as the next literal's length (`0x03` = `"), "`,
`0x00` = empty terminator). So the template renders as `Online (` + arg0 + `): ` + arg1.

The two arguments supplied by the `/list` arm:

```
14006be88  mov      rax, qword ptr [rsi + 0x55b0]      ; roster count
14006be8f  mov      qword ptr [rsp + 0x358], rax
14006be97  lea      rax, [rsp + 0x358]
14006be9f  mov      qword ptr [rsp + 0x80], rax          ; arg0.value = &count
14006bea7  lea      rax, [rip + 0x1e0fa72]              ; -> 0x141e7b920 (Display fmt)
14006beae  mov      qword ptr [rsp + 0x88], rax          ; arg0.formatter
14006beb6  lea      rax, [rsp + 0x60]
14006bebb  mov      qword ptr [rsp + 0x90], rax          ; arg1.value = &joined String
14006bec3  lea      rax, [rip + 0x2e64a6]              ; -> 0x140352370 (Display fmt)
14006beca  mov      qword ptr [rsp + 0x98], rax          ; arg1.formatter
```

The names string is produced first:

- `0x140418cb0` maps the roster slice to 16-byte slices: element stride 0x50 (magic division by
  0x50: `mul 0xcccccccccccccccd; shr rdx,6`), copying the record field at `+0x40`:
  `140418d76  movups xmm0, xmmword ptr [rbx + rdx + 0x40]` / `140418d7f movups xmmword ptr [rax + rcx], xmm0`.
- `0x140df5120` concatenates the slices with the separator `", "`: separator pointer
  `14006be31  lea r9, [rip + 0x1ec5935]` -> `0x141f3176d` (bytes `2c 20`), separator length is the
  stack argument `14006be28  mov qword ptr [rsp + 0x20], 2`.
- The same `+0x40`/`+0x48` name field is what `/tpa` compares for name lookup:
  `1400df88e  cmp qword ptr [r14 + 0x48], rdi` / `1400df894 mov rcx, qword ptr [r14 + 0x40]` /
  `1400df880  add r14, 0x50`.

Finally the line is pushed into chat:

```
14006bf06  mov      rcx, rsi
14006bf09  mov      rdx, r14
14006bf0c  call     0x14021c670
```

`0x14021c670` is the same chat-notice helper the `/commands` help block uses
(`command-1207-leaderboard.md:164`: `   140069880:	call   0x14021c670`). Afterwards the newest
chat entry gets float `0x41a00000` (20.0), identical to other command notices:

```
14006bf24  imul     rax, rax, 0xb8
14006bf2b  mov      dword ptr [rcx + rax - 8], 0x41a00000
```

Cross-check for that field: `command-1207-tpa.md:186`
  > - Every printed chat line (success and error) sets a float field `0x41a00000` (20.0) on the newest chat entry

So the visible effect is one local chat line: **`Online (<N>): <name1>, <name2>, ...`** where `N`
is the roster length (`client+0x55b0`) and the names come from the roster records' `+0x40` field.
With an empty roster the join returns an empty string and the line would read `Online (0): `
(inferred from the code path; not runtime-tested).

## 6. Pitfall - a different `list` compare

The 4-byte `list` immediate at `0x14006c0c1` is **not** `/list`; it is the subcommand argument of
`/ctab`:

```
14006a694  cmp      dword ptr [r14], 0x706c6568   ; "help"
14006a6a1  cmp      dword ptr [r14], 0x62617463   ; "ctab"
14006a6a8  je       0x14006c0aa
```

```
14006c0bb  cmp      rdx, 4
14006c0bf  jne      0x14006c0cd
14006c0c1  cmp      dword ptr [rcx], 0x7473696c   ; "list"
14006c0c7  je       0x14006d202
```

`0x14006d202` is therefore the `/ctab list` handler, not the `/list` handler. (Other `list` dword
immediates in `.text` at `0x1400d3918`, `0x1400ef9c1`, `0x14013e95c`, `0x1402e2c08`,
`0x140464bcf` and duplicates, `0x141065018`, `0x1411327e6`, `0x14122678b` are other parsers -
`/auction` `sell|list`, debug `list|dump`, etc. - none is the top-level `/list` command.)

## 7. Unknowns

| Claim | Status | What would resolve it |
|---|---|---|
| Exact roster contents (`client+0x55a8/+0x55b0`): does it include self, only the current realm, only online players? | **UNKNOWN**; `/tpa` research calls it the online roster, and the local emulator currently sends a roster with only the current player (`.opencode-findings/home-command-1207.md:216`) | runtime test in a realm with 2+ players, or tracing the writers of `client+0x55a8/+0x55b0` |
| Behaviour in single-player / private test realm (empty roster?) | **UNKNOWN**; the arm has no session gate, but roster population there is unproven | dynamic test |
| Whether the raw `/list` text is also sent to the server anywhere (server-side `/list`) | **UNKNOWN**; the dispatcher arm performs no send, but the input path was not fully traced | full trace of the chat-submit caller `0x14003b7ae`, or packet capture |
| Exact semantics of the availability lookup `0x14018c420` at its call sites (`0x140038928`, `0x140043749`) | **UNKNOWN**; it filters command entries against array A, but whether it drives suggestions or send suppression was not traced | decompile `0x140035c30`-`0x14004674e` |
| Meaning of the float `0x41a00000` written to the newest chat entry | **UNKNOWN** (same gap as `/tpa`) | decompile the chat UI consumer |
| Whether the placeholder byte encoding (`0xc0`, plus `0x80` long-literal marker) has more forms | Partially known: `[len][literal]`, `0xc0` sequential argument, `0x80` two-byte length | not needed for `/list`; full decode of `0x141e69580` |

No credentials, tokens, account files or private player data were read or reproduced for this report.

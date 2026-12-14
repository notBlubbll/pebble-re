# `/say <message>` in Pebble build 2026121207

Target: installed client `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build and was NOT used for addresses here.

Method: read-only static analysis of the 1207 image with PE header/section parsing, `.pdata`
function boundaries, capstone 5.0.7 disassembly and raw byte inspection. No Binary Ninja
analysis was started (the `_re/decompiled` dumps are from the 1206 repo-root binary and were
used only as structural reference, never as address evidence). No client was attached or
restarted; no binary, save, asset or tracked file was modified.

## Executive summary

- `/say <message>` exists in the 1207 client both as help-table entry 72 ("show a message in
  chat") and as a real dispatcher arm at `0x14006a5be`-`0x14006a68f` inside the giant chat/command
  dispatcher function `0x1400685e0`-`0x140073d0d`.
- It is **local-only rendering**: the arm joins the argument words with a single space, runs a
  format step, and calls the local chat-log printer `0x14021c670`. It never calls the chat send
  event dispatcher (`0x1411a1a70`) or any chat serializer; no `chat`/`channel_chat` packet is
  produced by this path.
- **No gates**: the arm reads no privilege, gamemode, realm or mirror state. Its only condition
  is the 3-character command match `s`,`a`,`y` (lowercase, no case folding).
- `/echo` is **not** related: it is dispatched from the 4-character arm and its handler requires
  the literal argument `slain` and calls an entity lookup, not the chat printer.

## 1. Existence and spelling

Help table entry 72 (1207):

> `.opencode-findings/command-inventory-1207.md:118` - `72 /say <message>                                       - show a message in chat`

The 1207 help strings are at `0x141f39343` (`/say <message>show a message in chat...`) with a
byte-identical duplicate at `0x142158873` (second UI flavour). Raw scan of the 1207 image found
exactly these two occurrences of `/say` and no others.

## 2. Dispatch path and branch addresses

The chat dispatcher function is `0x1400685e0`-`0x140073d0d` (from the 1207 `.pdata` entries).
After the slash prefix is validated and the input is split on whitespace
(`0x140069f46`-`0x140069fb2`), the command word is dispatched by a length table:

- length table at `0x141f1ba3c` (`.rdata`, file `0x1f1963c`), indexed by `len-1`, bound
  `cmp rax, 0xb` at `0x140069fee`; `movsxd rax, dword ptr [rcx + rax*4]` / `add rax, rcx` /
  `jmp rax` at `0x14006a00f`-`0x14006a016`.
- entry `len 3` (raw `-0x1eb1568`) -> **`0x14006a4d4`**, the 3-character compare chain.
- entry `len 4` (raw `-0x1eb13a8`) -> `0x14006a694`, the 4-character compare chain.

Inside the 3-character chain the `/say` match is:

```
0x14006a5be: 410fb706       movzx eax, word ptr [r14]      ; command token, slash already stripped
0x14006a5c2: 3573610000     xor eax, 0x6173                ; "sa"
0x14006a5c7: 410fb64e02     movzx ecx, byte ptr [r14 + 2]
0x14006a5cc: 83f179         xor ecx, 0x79                  ; "y"
0x14006a5cf: 6609c1         or cx, ax
0x14006a5d2: 0f85610a0000   jne 0x14006b039                ; no match -> next compare / unknown-command default
```

So the accept path is exactly `0x14006a5d8`. The compare performs no case folding (contrast the
`/clearchat` pre-check at `0x14006867b`-`0x1400687ba`, which folds `A-Z` to lowercase with
`lea r8d, [rcx - 0x41] ... shl r8b, 5 ... or r8b, cl`). **Inference: only lowercase `say`
matches**; `/SAY` would fall through to the unknown-command default `0x14006b039`
(not runtime-tested).

## 3. Local vs multiplayer routing: local render only

The whole accept arm (`0x14006a5d8`-`0x14006a68f`) contains exactly four calls:

```
0x14006a5d8: 48c744242001000000 mov qword ptr [rsp + 0x20], 1      ; separator length = 1
0x14006a5e1: 4c8d0dd890ec01     lea r9, [rip + 0x1ec90d8]          ; -> 0x141f336c0 (first byte 0x20 = ' ')
0x14006a5e8: 488d8c2480000000   lea rcx, [rsp + 0x80]
0x14006a5f0: e82babd800         call 0x140df5120                  ; join(args, " ")
...
0x14006a636: 488d15d8c4ec01     lea rdx, [rip + 0x1ecc4d8]
0x14006a63d: 488d8c2480000000   lea rcx, [rsp + 0x80]
0x14006a645: 4c8d842490020000   lea r8, [rsp + 0x290]
0x14006a64d: e88e2fdf01         call 0x141e5d5e0                  ; format step (envelope unresolved)
...
0x14006a662: 4c8b842490000000   mov r8, qword ptr [rsp + 0x90]     ; message length
0x14006a66a: 4889f1             mov rcx, rsi                      ; client
0x14006a66d: 4c89f2             mov rdx, r14                      ; message pointer
0x14006a670: e8fb1f1b00         call 0x14021c670                  ; local chat-log append
0x14006a675: 4885db             test rbx, rbx
0x14006a678: 0f841d550000       je 0x14006fb9b
0x14006a67e: 41b801000000       mov r8d, 1
0x14006a684: 4c89f1             mov rcx, r14
0x14006a687: 4889da             mov rdx, rbx
0x14006a68a: e8219b2e01         call 0x1413541b0                  ; dealloc
0x14006a68f: e907550000         jmp 0x14006fb9b
```

`0x140df5120` is a slice-join: it takes the `&str` array in `rdx`, the count in `r8`, the
separator pointer in `r9` and the separator length as the stack argument (`[rsp+0xc0]` in the
callee = `[rsp+0x20]` at the call site, value 1); `0x141f336c0` points at a single `0x20` byte.
**Inference (high): the message is the remaining words joined by one space.**

`0x14021c670` is the local chat-log printer: it appends to the client chat structure at
`client+0xddd0` and splits the text on `\n` (`cmp byte ptr [r13 + rdx], 0xa` at `0x14021c6d0`).
Its callees are `0x141e6b940`, `0x1413541e0`, `0x1413541a0`, `0x141e7ed60`, `0x140907e90`,
`0x141e5d3ef`, `0x140dea180`, `0x140012b70`, `0x141e7e7d0` - none is the chat send path
`0x1411a1a70` or the `channel_chat` serializer region around `0x141127e1e`. The same printer is
used for pure-feedback text such as the `/home` mirror error
(`sub_14021c670(result_14, &data_141f43877, 0x3b)`, `.opencode-findings/home-command-1207.md:40`)
and for the unknown-command default (`0x14006b08a`), which the server never receives.

This matches the documented interception model:

> `docs/CHAT_RESEARCH.md:20` - "client intercepted slash commands locally; server-side `/global`, `/world` and /friends` are not established workarounds for that client."

**Conclusion: `/say` renders in the sender's own chat window and sends nothing.** No packet,
no server echo, no other-player visibility. This is proven by the call graph of the arm, not by
a runtime capture.

## 4. Gates

- None in the `/say` arm: `0x14006a5d8`-`0x14006a68f` reads no client state before printing
  (no `client+0x3790` owner byte, no `client+0x3bc0`/`0x3bc8` realm/mirror keys, no gamemode byte).
  Contrast `/home` at `0x140069d61` (`cmp dword ptr [rsi + 0x3bc8], 1` / `mov dx, 0x1f4` /
  `call 0x14107cd10`) and `/echo` at `0x14006eea9` (argument check below).
- The length-3 table entry is reached from the generic slash-command parser
  (`0x140069e83: cmp byte ptr [rax], 0x2f` / `jne 0x140069ecb` sends non-slash text as chat), with
  no realm/mode branch in between. **UNKNOWN:** whether some outer session state (e.g. spectator
  mode) blocks chat input before this dispatcher runs; that is outside the arm and was not traced.

## 5. Observable effects

- The joined message text is appended to the player's own chat log (possibly wrapped by the
  unresolved format step). Nothing else is observed: no inventory, world, entity or network
  side effects, no persistence.

## 6. Relation to `/echo` (dispatcher literal 0x69b3a in the 1206 dump / `0x14006a73a` in 1207)

The dispatch chain **proves they are unrelated**:

- `/say` is 3 characters -> length-table entry `len 3` -> `0x14006a4d4`.
- `/echo` is 4 characters -> length-table entry `len 4` -> `0x14006a694`; the compare is
  `0x14006a73a: 41813e6563686f cmp dword ptr [r14], 0x6f686365` ("echo") with
  `0x14006a741: 0f8462470000 je 0x14006eea9`.
- The `/echo` handler at `0x14006eea9` is not a chat echo: it requires exactly one 5-byte
  argument (`0x14006eebf: 4883781805 cmp qword ptr [rax + 0x18], 5`), matches the literal
  `slain` (`0x14006eecd: b9736c6169 mov ecx, 0x69616c73` + `0x14006eed8: 83f06e xor eax, 0x6e`),
  and calls `0x1401c6190`, which scans 0x3b0-stride records for a name `echo`
  (`0x1401c6211: 4181386563686f cmp dword ptr [r8], 0x6f686365`).

No shared code path, no aliasing.

## 7. Unknowns

| Claim | Status |
|---|---|
| `/say` prints locally and sends no chat packet | verified from call graph of the arm |
| Message = args joined with one space | inferred (high) from `0x140df5120` + separator `0x20` length 1 |
| Exact format envelope produced by `0x141e5d5e0` | **UNKNOWN** - the pieces data at the RIP target (`0x141f36b15`) does not parse as a `&str` pieces array; resolving needs a proper decompile of `0x141e5d5e0` or a runtime test |
| `/say` with no message | **UNKNOWN** - the arm has no argument-count check (unlike `/echo`); likely prints an empty line, not runtime-tested |
| Case sensitivity (`/SAY` rejected) | inferred from absence of folding in the arm; not runtime-tested |
| Reachability in every session state (spectator, menus) | **UNKNOWN** - outside the arm |
| Server-side `/say` handling | not analyzed (client-side interception consumes the command) |

Resolving the remaining gaps would need a runtime observation of `/say` in the 1207 client (or a
Binary Ninja decompile of `0x141e5d5e0`), which this read-only static pass did not perform.

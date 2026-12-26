# `/help` and `/commands` — Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes; SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). The repo-root `Pebble.exe` is the older 2026121206 build and was
not used for any address here. All offsets are `file offset / VA` in the 1207 image
(PE sections: `.text` VA 0x1000 @ file 0x400 → file = RVA−0xC00; `.rdata` VA 0x1f19000 @
file 0x1f16c00 → file = RVA−0x2400).

Method: read-only static analysis (pefile + capstone on the installed image, plus the
existing 1207 findings and string tables). No Binary Ninja analysis was started, no client
or server was attached, and no binary, save or tracked file was modified.

## Executive summary

`/help` exists in 2026121207 and is the first entry (index 0) of the built-in 78-entry help
table (`/help [page|command]`, "browse commands. /commands also opens this list"). Both
`/help` and `/commands` are matched by the single chat-command dispatcher
(`0x1400685E0..0x140073D0D`) and converge on the same handler `0x14007D9C0`
(`0x14006AA98 → 0x14006AA9B call 0x14007D9C0`); the handler renders the help list into local
chat. A second, length-indexed matcher taken when `[client+0x39C8] == -1` reaches the exact
same `/help` and `/commands` compare blocks through a jump table, so `/help` is dispatched in
both session states. No privilege, gamemode, realm or magic-mirror gate exists on `/help`:
the only conditional is an "extra entries" gate (`0x1411B0390(client+0x680)`) that appends
`/test`, `/painting`, `/new dungeon <type> [seed]` and `/new village <type> [seed]` to the
list. Slash commands are intercepted locally before any server chat send, and `/help` never
performs a network action; `/help` is also present in the server-command autocomplete array.
Open items are the per-page print bound (the static loop runs to the end of the entry vector)
and the exact rendering of the binary's custom `0xC0` markup placeholders.

## 1. Existence in 2026121207 and exact syntax

The help table is at VA `0x141F394B0` (file `0x1F370B0`); each entry is two `(ptr,len)` rows
(syntax, description). Entry 0 read from the 1207 image:

```
u64 @ file 0x1F370B0:  [0] 0x141f380d3  [1] 0x14  [2] 0x141f380e7  [3] 0x2f
```

`0x14` = 20 and `0x2F` = 47, and the packed strings at file `0x1F35CD3` (VA `0x141F380D3`) are:

```
/help [page|command]browse commands. /commands also opens this list/new [world]regenerate the cu
```

So the exact documented syntax is `/help [page|command]` with description
"browse commands. /commands also opens this list" (entry 0, file `0x1F370B0`).

The same `/help` literal also lives in the server-command autocomplete array A at file
`0x2215EF0` / VA `0x1422182F0`:

```
/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat
```

(`/commands` itself is not in that array; the only `/commands` literals outside the help
table are source-path metadata such as `src/commands.rs`, file `0x1F86D30`:
`...src/commands.rs.\x00`.)

## 2. Dispatch: how `/help` and `/commands` reach the handler

All slash-command routing goes through one dispatcher function
`0x1400685E0..0x140073D0D` (`.pdata` entry, index 647). It takes the client pointer in
`rcx`, the typed text in `rdx`/`r8`.

### 2.1 Main matcher (taken when `[client+0x39C8] != -1`)

`/help` is the very first compare of the main if-chain:

```
0x14006a694: cmp dword ptr [r14], 0x706c6568      ; "help"
0x14006a69b: je 0x14006aa98
```

`/commands` is matched later as an 8-byte immediate:

```
0x14006a92f: movabs rax, 0x73646e616d6d6f63      ; "commands"
0x14006a939: cmp qword ptr [r14], rax
0x14006a93c: je 0x14006aa98
```

Raw bytes at file `0x69D30` (VA `0x14006A930`):

```
00069d30  b8 63 6f 6d 6d 61 6e 64 73 49 39 06 0f 84 56 01  .commandsI9...V.
```

Both jump to the same arm, which calls the shared help handler:

```
0x14006aa98: mov rcx, rsi
0x14006aa9b: call 0x14007d9c0
0x14006aaa0: jmp 0x14006c761
```

The dispatcher has no other call to `0x14007D9C0` (full `.text` call scan: only
`VA 0x14006aa9b`).

### 2.2 Length-indexed matcher (taken when `[client+0x39C8] == -1`)

At the top of the dispatcher, after the early `/clearchat` special case:

```
0x14006880a: cmp dword ptr [rsi + 0x39c8], -1
0x140068811: je 0x140069e7e
```

The `0x140069E7E` path is a second command matcher indexed by the first token's length:

```
0x140069fea: lea rax, [r13 - 1]
0x140069fee: cmp rax, 0xb
0x140069ff2: ja 0x14006b039
0x14006a008: lea rcx, [rip + 0x1eb1a2d]      ; jump table VA 0x141F1BA3C (file 0x1F1963C)
0x14006a00f: movsxd rax, dword ptr [rcx + rax*4]
0x14006a013: add rax, rcx
0x14006a016: jmp rax
```

The 12 relative jump-table targets decode to:

```
[0] -> 0x14006a018   [1] -> 0x14006aaa5   [2] -> 0x14006a4d4   [3] -> 0x14006a694
[4] -> 0x14006a108   [5] -> 0x14006aaf0   [6] -> 0x14006adbc   [7] -> 0x14006a92f
[8] -> 0x14006b0ae   [9] -> 0x14006a309   [10] -> 0x14006b010  [11] -> 0x14006a0d0
```

Indices 3 and 7 are exactly the `/help` and `/commands` compare blocks quoted above
(token length 4 and 8). The one-character arm also routes `?` to the help handler:

```
0x14006a018: movzx eax, byte ptr [r14]
0x14006a01c: cmp eax, 0x3f
0x14006a01f: je 0x14006aa98
```

So `/help` and `/commands` are handled identically in both session states; `/`+`?`
opens help on this path as well.

## 3. The help handler `0x14007D9C0` (function range `0x14007D9C0..0x14007EC99`, `.pdata` index 666)

### 3.1 Entry list

The handler references the help table directly (only `lea` reference to the table VA in
`.text`, found by a full rip-relative scan):

```
0x14007da00: lea rax, [rip + 0x1ebbaa9]     ; -> 0x141F394B0 (help table)
```

It then builds a vector of `(syntax, description)` pairs and, only when a state gate is
true, appends four extra entries (see §5). Verified extra-entry strings:

- `/test` + `save the private test realm and return to your previous realm`
  (file `0x1F37A70`: `/testsave the private test realm and return to your previous realm`,
  stored as len 5 + len 0x3D)
- `/painting` + `get a random signed painting to hang`
- `/new dungeon <type> [seed]` + `keep|tower|hill|cave|small|catacombs`
- `/new village <type> [seed]` + `plain|frog|snow|ruin`
  (file `0x1F37AF0`: `...nting to hang/new dungeon <type> [seed]keep|tower|hill|cave|small|catacombs.../new village <type> [seed]plain|frog|snow|ruin#§cUse /help with a page from 1 to ...`)

### 3.2 Paging

Page count is computed from the vector length with a divide-by-10 magic:

```
0x14007dc40: movabs rcx, 0xcccccccccccccccd
0x14007dc4a: mov rax, r14
0x14007dc4d: mul rcx
0x14007dc50: shr rdx, 3
...
0x14007dc6c: mov qword ptr [rsp + 0xe0], rcx
```

i.e. `pages = ceil(entries / 10)` (10 entries per page; 78 table entries → 8 pages,
82 with all extras → 9 pages).

With no argument the handler selects page 1:

```
0x14007dd31: mov qword ptr [rsp + 0xc8], 1
0x14007dd42: mov rbp, 0xffffffffffffffff
0x14007dd49: cmp rax, rcx
0x14007dd4c: jbe 0x14007df68
```

A numeric argument is parsed (`0x14007E5B8..0x14007E5EF`) and validated 1..=pages:

```
0x14007df4e: test rax, rax
0x14007df51: je 0x14007dd52
0x14007df57: mov rcx, qword ptr [rsp + 0xe0]
0x14007df5f: cmp rax, rcx
0x14007df62: ja 0x14007dd52
```

Out-of-range/zero prints the error at `0x14007DD52` (format string file `0x1F37B86`):

```
0x14007dd6b: lea rdx, [rip + 0x1ebc214]     ; -> 0x141F39F86
```
```
...cUse /help with a page from 1 to .   (…c0 01 2e)  ->  "§cUse /help with a page from 1 to {N}."
```

A valid page prints the header (format file `0x1F37BAE`, VA `0x141F39FAE`, referenced at
`0x14007DF93`):

```
0x14007df93: lea rdx, [rip + 0x1ebc014]     ; -> 0x141f39fae
```
```
a7 65 43 6f 6d 6d 61 6e 64 73 20 c0 01 2f c0 1e 20 c2 a7 37 c2 b7 20 2f 68 65 6c 70 20 3c 70 61
   §e  C o m m a n d s    {0}  /   {1}      §7  ·    / h e l p   < p a
```
→ `§eCommands {page}/{pages} §7· /help <page or command>`

The first entry shown is `10*(page-1)`:

```
0x14007dfe3: lea rsi, [rax + rax*4]
0x14007dfe7: add rsi, rsi
0x14007dffa: add rsi, -0xa
0x14007dffe: jne 0x14007eaab
```

Each entry is printed with the format at file `0x1F37BDF` (referenced from
`0x14007E04F` … `0x14007E85C`, ten call sites), readable text `§e<syntax>§7 - <description>`:

```
0x14007e04f: lea rdx, [rip + 0x1ebbf89]     ; -> 0x141f39fdf
```

**Page print bound (open):** the print loop advances the pointer to the end of the whole
entry vector rather than to `start+10`:

```
0x14007dfea: mov rbx, qword ptr [rsp + 0x98]   ; entry vector data
0x14007dff2: mov rdi, qword ptr [rsp + 0xa0]   ; entry vector len
0x14007e081: shl rdi, 5
0x14007e085: add rbx, rdi                      ; rbx = data + len*32 = end
0x14007e0a2: cmp rdi, rbx
0x14007e0a5: je 0x14007eabc
```

As written, `/help <page>` renders every entry from `10*(page-1)` to the end of the list; no
10-entry truncation exists inside this function. Whether a runtime page really shows more
than 10 entries is not established (see §7).

### 3.3 Command lookup (`/help <command>`)

If the argument does not parse as a number, it is treated as a command name. Two names are
normalised to `help` first:

```
0x14007e5fa: cmp rbp, 8
0x14007e5fe: jne 0x14007e651
0x14007e600: mov r14d, 8
0x14007e606: movabs rax, 0x73646e616d6d6f63     ; "commands"
0x14007e610: cmp qword ptr [r13], rax
0x14007e614: je 0x14007e642
...
0x14007e642: mov r14d, 4
0x14007e648: lea r15, [rip + 0x1eb84a1]         ; -> 0x141F36AF0 "help..."
```
```
0x14007e636: mov r14d, 1
0x14007e63c: cmp r8d, 0x3f                      ; "?"
0x14007e640: jne 0x14007e616
```

So `/help commands` and `/help ?` both search for `help`. The search is an exact match of
the first word of each syntax string (length compare then memcmp):

```
0x14007e746: dec r13
0x14007e749: cmp r13, r14
0x14007e74c: jne 0x14007e690
0x14007e752: inc r12
0x14007e755: mov rcx, r12
0x14007e758: mov rdx, r15
0x14007e75b: mov r8, r14
0x14007e75e: call 0x141e7ed58
```

Matching entries are printed like a page; no match produces the message in the string blob
next to the entry format (`§cNo help entry for /… . Try /help for the list.`, file region
`0x1F37BEE`, visible in the dump above at `0x1F37BF0` as
`cNo help entry for /... Try /help for the list.`).

### 3.4 Markup note

The binary stores chat markup in a custom encoding: a marker byte followed by colour
letters (`0x15`+`§c`, `0x0C`+`§e`, `0x0C`+`§7`) and `0xC0 xx` argument placeholders
(e.g. `c0 01` = page, `c0 1e` = pages, `c0 0c` = command text in the unknown-command line).
The exact placeholder-to-argument mapping is UNKNOWN; the readable text around it is exact.

## 4. Local-vs-multiplayer routing

- Chat submission intercepts slash commands locally: in function
  `0x140035C30..0x14004674E` any submitted text whose first byte is `/` is passed to the
  dispatcher, otherwise it goes elsewhere:

```
0x14003b79a: cmp byte ptr [rbx], 0x2f
0x14003b79d: jne 0x14003e16f
0x14003b7a3: mov rcx, qword ptr [rsp + 0x68]
0x14003b7a8: mov rdx, rbx
0x14003b7ab: mov r8, rdi
0x14003b7ae: call 0x1400685e0
```

- Dispatcher callers (full `.text` call scan): `VA 0x14003B7AE` (above),
  `VA 0x141183C13`, `VA 0x141185352`, `VA 0x141185811` (last three inside function
  `0x141183060..0x14118814A`, which iterates queued length-prefixed chat strings and skips
  entries beginning with `@` before calling the dispatcher).
- The `/help` handler is purely local: its output goes through `0x14021C670`
  (`0x14007DFC0`, `0x14007E07C`, …), which splits the formatted text on newline
  (`0x14021c6d0: cmp byte ptr [r13 + rdx], 0xa`) and stores it in client state anchored at
  `client+0xDDD0` (`0x14021c68c: lea rax, [rcx + 0xddd0]`); no network-send call appears in
  the handler.
- `/help` is nevertheless listed in the server-command autocomplete array A
  (§1). That list is built in function `0x141183060..0x14118814A` by copying the 13
  descriptors and conditionally appending the server entries:

```
0x14118cffb: lea rdx, [rip + 0x108b346]     ; -> 0x142218348 (array A descriptors)
0x14118d002: mov r8d, 0xd0                  ; 13 * 16 bytes
0x14118d00b: call 0x141e7ed60               ; memcpy
0x14118d01e: cmp byte ptr [rdi + 0x3540], 0 ; gate for "/visit"
0x14118d05d: cmp byte ptr [rdi + 0x5848], 0 ; gate for "/tp /gamemode /op /deop"
0x14118d0df: cmp byte ptr [rdi + 0x5848], 1
0x14118d0ec: cmp byte ptr [rdi + 0x584a], 1 ; gate for "/kick /ban /unban"
0x14118d163: cmp byte ptr [rdi + 0x31f8], 1 ; gate for "/time /weather"
```

Conclusion: `/help` is always executed by the local dispatcher, in any session; the
multiplayer layer only affects autocomplete visibility of server commands. No code path was
found that forwards `/help` to the server as chat.

## 5. Gates (privilege / gamemode / realm / mirror / other)

- **Privilege, gamemode, magic mirror:** none. A byte scan of the `/help` arm and of the
  whole handler for displacements `0x3bc0` (mirror), `0x39c8` (realm) and `0x3790`
  (owner/test flag) returns no hits; the handler only calls the state gate below.
- **Realm/session branch (routing only, not a deny gate):** `0x14006880A`
  `cmp dword ptr [rsi + 0x39c8], -1` / `0x140068811 je 0x140069e7e`. Same field is checked
  as `0xFFFFFFFF` in `/home` code (`.opencode-findings/home-realm-calculation.md:95`:
  `if (*(arg1 + 0x39c8) == 0xffffffff)`). Both sides of the branch still dispatch
  `/help`/`/commands` to the same blocks (§2), so this does not gate `/help`.
- **Extra-entries gate (the only conditional in the handler):**

```
0x14007d9f0: add rcx, 0x680
0x14007d9f7: call 0x1411b0390
0x14007d9fc: mov byte ptr [rsp + 0x37], al
...
0x14007da3c: cmp byte ptr [rsp + 0x37], 0
0x14007da41: je 0x14007dc40
```

`0x1411B0390..0x1411B04F3` is a strict state check (flags at `client+0x3110`, `+0x55d0`,
`+0x3640`, `+0x3600`, `+0x3620`, `+0x3111`, `+0x3113`, `+0x3548`, `+0x35fc`, `+0x20db`,
`+0x3348`, `+0x3358/0x3558`, `+0x3360/0x3560`, `+0x3370/0x3378`). Its key test is the
current dimension key against the literal prefix `.creative-test:`:

```
0x1411b0399: cmp byte ptr [rcx + 0x3110], 1
0x1411b03a0: jne 0x1411b04e7
...
0x1411b049d: movabs rax, 0x766974616572632e     ; ".creative"
0x1411b04a7: xor rax, qword ptr [rdi]
0x1411b04aa: movabs rcx, 0x3a747365742d6576     ; "ve-test:"
0x1411b04b4: xor rcx, qword ptr [rdi + 7]
0x1411b04b8: or rcx, rax
0x1411b04bb: jne 0x1411b04e7
...
0x1411b04e2: sete al
```

When true, the four extra help entries listed in §3.1 are appended; when false, the list is
the 78 table entries only (`0x14007DC40` merge point).

## 6. Observable effects

- `/help` or `/commands` (no argument): prints
  `§eCommands 1/{pages} §7· /help <page or command>` followed by the entry lines
  `§e<syntax>§7 - <description>` (10 per page by the paging arithmetic).
- `/help <n>`: same for page n; invalid n prints `§cUse /help with a page from 1 to {pages}.`
- `/help <command>`: prints all entries whose first word equals `<command>`;
  `/help commands` and `/help ?` behave as `/help help`.
- No match: `§cNo help entry for /<command>. Try /help for the list.`
- Unknown command in the dispatcher (any unmatched command): `§cUnknown command: /<cmd>. Try /help.`
  (format file `0x1F3513D`, referenced at `0x14006B050`:
  `0x14006b050: lea rdx, [rip + 0x1ecc4e6]`; bytes
  `15 c2 a7 63 55 6e 6b 6e 6f 77 6e 20 63 6f 6d 6d 61 6e 64 3a 20 2f c0 0c 2e 20 54 72 79 20 2f 68 65 6c 70 2e 00`).
- The paintings UI advertises help at file `0x1FA9018`: `Type /help` + `in chat for` +
  `the commands.` (surrounding blob: `The newest paintings signed by players. Lost? Type /help in chat for the commands.`).

## 7. Unknowns / what would resolve them

- **Per-page print bound.** Static code prints from `10*(page-1)` to the vector end
  (`0x14007E081-0x14007E0A5`). Whether the shipped UI really shows >10 entries on page >1
  needs a runtime test (`/help 2` in a local client) or a fuller HLIL of the loop; no 10-item
  cap was found statically.
- **Meaning of `client+0x39C8`.** It selects between the main matcher and the
  length-indexed matcher, but its semantic name is not established (it is a dword compared
  to -1 in dozens of places, and to `0xFFFFFFFF` in `/home`). Resolving it requires tracing
  its writers or a runtime watch.
- **Exact `0xC0` markup placeholder mapping** (which byte selects which argument/style).
  Would need the markup renderer function (`0x14021C670`'s consumer) decompiled.
- **Whether `/?` works on the main matcher.** The `?` compare is proven only on the
  length-indexed path (`0x14006A01C`); no byte-`?` compare was found in the main chain.
- **`/help` on other command surfaces** (e.g. whether a UI button opens the same handler):
  only the single call site `0x14006AA9B` exists, so any UI entry would have to synthesise
  the `/help` text; not investigated.

## 8. Reference index (1207)

| item | offset |
|---|---|
| help table (78 entries) | file `0x1F370B0` / VA `0x141F394B0` |
| table entry 0 syntax / description | VA `0x141F380D3` len 0x14 / VA `0x141F380E7` len 0x2F |
| second table copy (unused by handler) | VA `0x1421589F0` (per inventory) |
| `/help` compare | VA `0x14006A694` (`je 0x14006AA98` at `0x14006A69B`) |
| `/commands` compare | VA `0x14006A92F` (`je 0x14006AA98` at `0x14006A93C`) |
| handler call | VA `0x14006AA9B` |
| dispatcher function | `0x1400685E0..0x140073D0D` |
| session-state branch | VA `0x14006880A` / `0x140068811` |
| length jump table | VA `0x141F1BA3C` (12 entries) |
| help handler function | `0x14007D9C0..0x14007EC99` |
| table reference in handler | VA `0x14007DA00` |
| extra-entries gate | VA `0x14007DA3C` (call `0x1411B0390` at `0x14007D9F7`) |
| page count | VA `0x14007DC40-0x14007DC6C` |
| invalid-page message | string `0x141F39F86`, referenced `0x14007DD6B` |
| page header | string `0x141F39FAE`, referenced `0x14007DF93` |
| entry line format | string `0x141F39FDF`, referenced from `0x14007E04F`…`0x14007E85C` |
| `/commands`→`help`, `?`→`help` | VA `0x14007E5F4-0x14007E654` |
| local chat sink | `0x14021C670` (client `+0xDDD0`), calls at `0x14007DFC0`, `0x14007E07C` |
| server autocomplete array A | file `0x2215EF0` / VA `0x1422182F0`, descriptors VA `0x142218348`, used at VA `0x14118CFFB` |
| unknown-command message | string `0x141F3753D`, referenced `0x14006B050` |

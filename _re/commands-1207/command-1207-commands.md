# `/commands` - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes; SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
recomputed in this pass). The repo-root `Pebble.exe` is the older 2026121206 build; every
address below is the installed 1207 image. PE mapping used: `.text` VA 0x1000 at file 0x400
(file = RVA - 0xC00), `.rdata` VA 0x1F19000 at file 0x1F16C00 (file = RVA - 0x2400) -
same mapping as `command-1207-help.md:7-8`.

Method: read-only static analysis - PE section and `.pdata` parsing, Capstone 5.0.7
disassembly of targeted VA ranges, RIP-relative string reads, and whole-`.text` byte scans for
`call rel32` xrefs and jump targets. No Binary Ninja analysis was started, no client or
server was attached to or restarted, and no binary, save, asset or tracked file was modified.

## Executive summary

`/commands` exists in 2026121207 as a client-side chat command and is an exact alias of
`/help`: every comparison for it in the command dispatcher jumps to the same target as the
corresponding `/help` comparison. In dispatcher `0x1400685E0..0x140073D0D` there are two
separate matches. (1) An 8-byte bare-token compare `movabs rax, 0x73646E616D6D6F63`
("commands") at `0x14006A92F`; its `je` at `0x14006A93C` targets `0x14006AA98`, exactly where
the `/help` compare `cmp dword ptr [r14], 0x706C6568` (`0x14006A694`, `je` at `0x14006A69B`)
goes. That arm calls the single help-list handler `0x14007D9C0` (`0x14006AA9B`), which renders
the 78-entry command table into local chat, 10 entries per page, after filtering entries with
a connection-state predicate. (2) A 9-byte slash compare `movabs rax, 0x646E616D6D6F632F`
("/command") + `xor rcx, 0x73` ('s') at `0x14006980D`; its `je` at `0x140069825` targets
`0x140069870`, which prints a multiplayer command list (leaderboard/auction/friends/list/
realm/tpa/tpaccept/visit/msg/r/clearchat, Magic Mirror: /home, Owner: /test, then operator
lines) into chat. `/help` and `/?` share that target. Chat text starting with `/` is
intercepted locally in the chat-submit path (`0x14003B79A cmp byte ptr [rbx], 0x2F` ...
`0x14003B7AE call 0x1400685E0`), and `/commands` is not in the two static server-command
arrays. The dispatcher also contains a generic packet-send path (`0x140069803 call
0x1411A1A70`) for unmatched commands; which of the three `/commands` outcomes runs depends on
session state bytes `client+0x39C8` and `client+0xEE10` plus the connection predicate
`0x1411B0390(client+0x680)`. The semantic names of those states are UNKNOWN (section 6).

## 1. Existence and syntax

### 1.1 Documented alias in the built-in help table

The help table at VA `0x141F394B0` (file `0x1F370B0`) has entry 0 (syntax, description):

- syntax `0x141F380D3` len 20: `/help [page|command]`
- description `0x141F380E7` len 47: `browse commands. /commands also opens this list`

The task's `0x1f35cf8` is the `"/commands"` substring inside that description
(`0x141F380E7 + 0x11 = 0x141F380F8`, file `0x1F35CF8`). This matches
`command-inventory-1207.md:153`:

> | `/commands` | alias: "browse commands. /commands also opens this list" | `0x1f35cf8`; dispatcher `0x69d31` / VA `0x14006a931` |

Correction/extension: `0x69D31` / `0x14006A931` is the 8-byte immediate inside the `movabs`
(the instruction starts at `0x14006A92F`), not the compare itself; the compare is
`0x14006A939` and the branch `0x14006A93C`.

### 1.2 Module path metadata

The dispatcher's Rust module path `src/commands.rs` occurs twice as panic-location metadata in
`.rdata`: file `0x1F2F425` / VA `0x141F31825` and file `0x1F86D63` / VA `0x141F89163`. Bytes
at the first:

> `... 3a 20 2f 64 69 6d 20 c0 00 73 72 63 2f 63 6f 6d 6d 61 6e 64 73 2e 72 73`
> ["...: /dim <0x00>src/commands.rs"]

### 1.3 Syntax

No usage string specific to `/commands` exists (the inventory's section 3 lists it as proven
only by the alias text and the dispatcher immediate). The dispatcher matches:

- bare token, exactly 8 bytes compared: `0x14006A92F movabs rax, 0x73646E616D6D6F63` /
  `0x14006A939 cmp qword ptr [r14], rax`
- slash form, 9 bytes compared: qword `0x646E616D6D6F632F` ("/command") plus byte `'s'`
  (`0x14006981E xor rcx, 0x73`)

Because the bare arm compares one qword and has no visible length equality test in that
sequence, a longer token with the prefix `commands` would also take it in that chain. Whether
the tokenizer can produce such a token and whether exact length is enforced elsewhere is
UNKNOWN (would need a runtime test).

Arguments: the `/commands` branch sets only `rcx` (`0x14006AA98 mov rcx, rsi`) and calls the
handler; `rdx`/`r8` are whatever the parsed argument values are at that point, identical to
`/help`. The handler then treats argument text like `/help`: numeric = page (validated
1..=pages), otherwise a command name to look up (`command-1207-help.md:163-290` decodes this
for the shared handler; e.g. `/help commands` is normalised to search for `help` at
`0x14007E5FA..0x14007E648`). So `/commands [page|command]` is the effective syntax even
though only `/help [page|command]` is documented.

## 2. Dispatch: the two `/commands` arms

Dispatcher function bounds from `.pdata`: `0x1400685E0..0x140073D0D` (also used by
`command-1207-help.md:429`). It receives the client pointer in `rcx` and the typed text in
`rdx`/`r8` (`command-1207-help.md:63-64`).

### 2.1 Bare-token arm (shared with `/help`)

Disassembly of the 1207 image:

```
0x14006a694  cmp dword ptr [r14], 0x706c6568
0x14006a69b  je 0x14006aa98
...
0x14006a92f  movabs rax, 0x73646e616d6d6f63
0x14006a939  cmp qword ptr [r14], rax
0x14006a93c  je 0x14006aa98
0x14006aa98  mov rcx, rsi
0x14006aa9b  call 0x14007d9c0
0x14006aaa0  jmp 0x14006c761
```

`0x706C6568` is `help`, `0x73646E616D6D6F63` is `commands` (little-endian), and both branches
land on the same arm. A full `.text` call scan finds exactly one call to the handler:
`0x14006AA9B` (same result as `command-1207-help.md:97-98`).

### 2.2 Slash arm (shared with `/help` and `/?`)

```
0x14006945d  cmp word ptr [rdi], 0x3f2f
0x140069462  je 0x140069870
0x1400694bd  mov eax, 0x6c65682f
0x1400694c2  xor eax, dword ptr [rdi]
0x1400694c4  movzx ecx, byte ptr [rdi + 4]
0x1400694c8  xor ecx, 0x70
0x1400694cb  or ecx, eax
0x1400694cd  je 0x140069870
0x14006980d  movabs rax, 0x646e616d6d6f632f
0x140069817  xor rax, qword ptr [rdi]
0x14006981e  xor rcx, 0x73
0x140069822  or rcx, rax
0x140069825  je 0x140069870
```

`0x3F2F` is `/?`, `0x6C65682F`+`'p'` is `/help`, and `0x646E616D6D6F632F`+`'s'` is `/commands`.
This is reached through a length-indexed jump table at `0x141F1BA10` (11 entries, length
2..12): index for length 9 is `0x14006980D`; the block is also matched for `/auctions` and
`/tpaccept` and otherwise falls to `0x140069A01`.

## 3. Routing: local vs multiplayer

### 3.1 Slash text is intercepted locally

In the chat-submit function `0x140035C30..0x14004674E`:

```
0x14003b791  test rdi, rdi
0x14003b794  je 0x14003e75f
0x14003b79a  cmp byte ptr [rbx], 0x2f
0x14003b79d  jne 0x14003e16f
0x14003b7a3  mov rcx, qword ptr [rsp + 0x68]
0x14003b7a8  mov rdx, rbx
0x14003b7ab  mov r8, rdi
0x14003b7ae  call 0x1400685e0
0x14003b7b3  jmp 0x14003e75f
```

An input whose first byte is `/` goes to the dispatcher and then jumps away; no chat send is
executed on that path. This agrees with `docs/CHAT_RESEARCH.md:19-21`:

> client intercepted slash commands locally; server-side `/global`, `/world` and
> `/friends` are not established workarounds for that client.

and `docs/DISCORD.md:9`:

> but the tested unmodified client intercepted slash commands before sending them;

### 3.2 `/commands` is not a server command name

The two static multiplayer command arrays (`command-inventory-1207.md:135-142`) are:

- A `0x1422182F0`: `/help /leaderboard /friends /home /list /realm /msg /r /tpa /tpaccept /mute /unmute /clearchat`
- B `0x142218418`: `/visit /tp /gamemode /op /deop /kick /ban /unban /time /weather`

`/commands` is in neither. `/help` is in array A, but the `/commands` spelling is only in the
help description and in `src/commands.rs` metadata (section 1).

### 3.3 Generic forward-to-server path exists in the dispatcher

Before the generic fallback:

```
0x140068f2f  mov rax, qword ptr [rsp + 0x38]
0x140068f34  cmp byte ptr [rax + 0xee10], 0
0x140068f3b  je 0x14006943a
0x140068f41  mov rcx, qword ptr [rsp + 0x1a0]
0x140068f49  call 0x1411b0390
0x140068f4e  test al, al
0x140068f50  je 0x14006943a
0x140068f56  ... build payload ...
0x140069803  call 0x1411a1a70
```

`0x1411B0390` is the connection/join state predicate on `client+0x680` (the same predicate
used by live-creative and `/tpa`; see `creative-middle-click-server-options.md:28-30` and
`mirror-bypass-1207.md:59-61`). If both checks pass, the command text is packaged and sent
through `0x1411A1A70`; otherwise control goes to `0x14006943A`, the length table that contains
the `/commands` -> `0x140069870` multiplayer-list arm. Six send calls exist in the dispatcher
(`0x140069803`, `0x140069BAA`, `0x140069C4D`, `0x140069D08`, `0x14006B526`, `0x140070498`).

### 3.4 State-dependent selection - mechanical facts, semantic names UNKNOWN

- `0x14006880A cmp dword ptr [rsi + 0x39c8], -1` / `0x140068811 je 0x140069E7E` selects a
  second, length-indexed matcher. Its jump table `0x141F1BA3C` (12 entries, token length
  1..12) maps length 4 -> `0x14006A694` (`/help`) and length 8 -> `0x14006A92F`
  (`/commands`), per `command-1207-help.md:105-127`. In that state `/commands` reaches the
  local help handler regardless of connection.
- On the other state, the raw text goes through the main chain, which contains the
  `0x140068F34`/`0x140068F49` checks. When they fail, `/commands` (length 9) reaches
  `0x14006980D` and prints the multiplayer list; when they pass, the generic send path runs.
- What `client+0x39C8` and `client+0xEE10` mean, and which session type (singleplayer,
  joined realm, connected test realm) sets which value, is UNKNOWN. `command-1207-help.md:407-410`
  also marks the meaning of `+0x39C8` unknown; `command-1207-test.md:160-167` treats `+0xEE10`
  as an enter-test-realm precondition without naming it.

Consequence: the statement "`/commands` always opens the local list" is NOT proven. What is
proven is that every `/commands` comparison is an exact alias of a `/help` comparison and
that the local list handler is reached from the bare-token arm.

## 4. Gates and branch addresses

| # | address | check | effect |
|---|---|---|---|
| 1 | `0x14003B79A` `cmp byte ptr [rbx], 0x2f` / `0x14003B79D jne 0x14003E16F` | text starts with `/` | slash text goes to dispatcher `0x14003B7AE`; else other chat path |
| 2 | `0x14006880A`/`0x140068811` | `[client+0x39C8] == -1` | selects length-indexed matcher `0x140069E7E` |
| 3 | `0x140068F34`/`0x140068F3B` | `[client+0xEE10] == 0` | jump to length table `0x14006943A` |
| 4 | `0x140068F49`/`0x140068F50` | `0x1411B0390(client+0x680)` false | jump to length table `0x14006943A` |
| 5 | `0x14006A92F..0x14006A93C` | token == `commands` | jump `0x14006AA98` -> handler |
| 6 | `0x14006980D..0x140069825` | text == `/commands` | jump `0x140069870` -> multiplayer list |
| 7 | `0x14007D9F0`/`0x14007D9F7` | `0x1411B0390(client+0x680)` | filter flag for the list |
| 8 | `0x14007DA3C`/`0x14007DA41` | flag == 0 | `je 0x14007DC40` (skip filtering, go to paging) |
| 9 | `0x14007DF5F..0x14007DF62` | page number > page count | `ja 0x14007DD52` -> page error |
| 10 | `0x14007DFEA`/`0x14007DFFE` | entry index / page start | print loop |

Handler gate in detail:

```
0x14007d9f0  add rcx, 0x680
0x14007d9f7  call 0x1411b0390
0x14007d9fc  mov byte ptr [rsp + 0x37], al
0x14007da00  lea rax, [rip + 0x1ebbaa9]        ; 0x141f394b0 help table
0x14007da2f  call 0x1403d7db0
0x14007da3c  cmp byte ptr [rsp + 0x37], 0
0x14007da41  je 0x14007dc40
```

The flag byte is passed into the filter closure. `0x1403D7DB0..0x1403D805F` iterates the
table entries (32-byte elements), and the predicate `0x1411F7C00..0x1411F7D03` starts:

```
0x1411f7c07  mov rax, qword ptr [rcx]
0x1411f7c0a  mov rax, qword ptr [rax]
0x1411f7c0d  cmp byte ptr [rax], 1
0x1411f7c10  jne 0x1411f7c8a
```

When the flag is 1 it classifies the entry's first token through `0x1411E3780` (the permission
lookup also used for connected-test-realm restrictions, `command-1207-test.md:234`). The full
allow/deny semantics of that classifier are UNKNOWN.

## 5. Observable effects

All output is local chat text through the chat printer `0x14021C670` (established as chat
output in sibling findings, e.g. `command-1207-mirror.md:188` - "`0x14021c670` (chat print)");
no network action occurs in the handler.

### 5.1 Local list (`/help` or `/commands`, bare-token arm)

- Page size 10, from the divide-by-10 magic at `0x14007DC40`: `movabs rcx,
  0xcccccccccccccccd` / `mul rcx` / `shr rdx, 3`. 78 table entries -> 8 pages; the
  connection-gated extras (`/test`, `/painting`, `/new dungeon ...`, `/new village ...`) can
  raise it (`command-1207-help.md:176-177`).
- Header string `0x141F39FAE` (referenced at `0x14007DF93`, printed at `0x14007DFC0`):
  `§eCommands {page}/{pages} §7· /help <page or command>`.
- Entry line format `0x141F39FDF` (ten print sites `0x14007E04F`..`0x14007E85C`):
  `§e<syntax>§7 - <description>`.
- Invalid page: `0x14007DD6B lea rdx, [0x141F39F86]`, printed at `0x14007DD98` -
  `§cUse /help with a page from 1 to {pages}.`
- Unknown entry name: string `0x141F39FED`, referenced `0x14007E8F9`, printed `0x14007E926` -
  `§cNo help entry for /{command}. Try /help for the list.`
- `/commands` as an argument is normalised to `help` inside the handler
  (`command-1207-help.md:251-273`).

### 5.2 Multiplayer list (slash arm, `/commands`, `/help`, `/?`)

At `0x140069870` the code prints, in order (all through `0x14021C670`):

1. `0x141F438B2`: `/leaderboard · /auction · /friends · /list/realm [name] · /tpa <player> · /tpaccept`
   (continuation `/visit <friend> opens their Home even when they're offline.`
2. `0x141F438DF`: `/realm [name] · /tpa <player> · /tpaccept`
3. `0x141F4390A` only if `client+0x3BC0 != 0` (magic-mirror capability):
   `/visit <friend> opens their Home even when they're offline.`
4. `0x141F43945`: `/msg <player> <message> · /r <message> · /clearchat`
5. `0x141F4397A`: `Magic Mirror: /home` (always printed on this page)
6. `0x141F4398D` only if `client+0x3790 != 0` (owner/test byte): `Owner: /test switches ...`
7. `0x1400699DB call 0x1402F2F00`, which prints the operator lines when permitted:

```
0x1402f2f05  cmp byte ptr [rcx + 0x5ec8], 0
0x1402f2f15  lea rdx, [rip + 0x1c52019]     ; 0x141f44f35 "Operator: /tp <player|home> ..."
0x1402f2f80  cmp byte ptr [rsi + 0x5eca], 0
0x1402f2f89  lea rdx, [rip + 0x1c5202f]     ; 0x141f44fbf "Operator: /kick ..."
0x1402f2fc0  cmp byte ptr [rsi + 0x3878], 0
0x1402f2fc9  lea rdx, [rip + 0x1c52035]     ; 0x141f45005 "Operator: /time set ..."
```

Note the mirror gate on line 3 is the same `client+0x3BC0` byte documented in
`mirror-bypass-1207.md:38-45` (`cmp byte ptr [rcx + 0x3bc0], 0`).

### 5.3 Unknown-command fallback

If no arm matches, `0x14006B039` formats `0x141F3753D` (`#§cUnknown command: /{cmd}. Try
/help.`) and prints it (`0x14006B08A call 0x14021C670`). The `#` is the first stored byte of
the literal, exactly as in the page-error string.

## 6. Unknowns and what would resolve them

1. **Which arm runs per session.** The state fields `client+0x39C8` and `client+0xEE10` and
   the connection predicate decide between the local list, the multiplayer list and the
   generic server forward. Their semantic names are not established.
   Resolve by tracing the writers of `+0x39C8`/`+0xEE10`, or by a runtime test typing
   `/commands`, `/help` and `/?` in (a) a local singleplayer world, (b) a joined server
   realm, (c) a connected test realm, and observing both the chat output and whether a chat
   packet is sent.
2. **Exact-token matching for the bare arm.** The 8-byte qword compare has no visible length
   equality in that sequence. Resolve with `/commandsXYZ` in a disposable local session.
3. **Filter predicate semantics.** `0x1411E3780` returns a permission-like classification
   (mask `0x38` at the connected-test-realm site, `command-1207-test.md:234`); which entries it
   hides from the help list when the flag is 1 is UNKNOWN. Resolve by decompiling
   `0x1403D7DB0`/`0x1411F7C00` fully and dumping `0x1411E3780`'s match arms.
4. **`0x1411B0390`'s exact return meaning.** It is proven to be a strict joined/connection
   state check on `client+0x680` (ranges `0x1411B0390..0x1411B04F3`, checks listed in
   `command-1207-help.md:363-380`), but whether `true` means "joined realm" or "connection
   usable for send" is not separately established.
5. **Whether the server is ever sent `/commands`.** The generic send path exists
   (`0x140069803 call 0x1411A1A70`) but it is unproven which commands reach it. A packet
   capture of one connected session while typing `/commands` would settle it.

## 7. Prior research status

| prior claim | status |
|---|---|
| `/commands` proven outside the help table; alias text at `0x1f35cf8`; dispatcher `0x69d31` (`command-inventory-1207.md:153`) | **confirmed**, with the note that `0x69D31` is the `movabs` immediate (section 1.1) |
| `/commands` is handled by the same handler as `/help` (`command-1207-help.md:18-21`) | **confirmed**: both `je` targets are `0x14006AA98` -> `0x14006AA9B call 0x14007D9C0` |
| `/help` never performs a network action (`command-1207-help.md:338-340`) | **confirmed for the handler**; the dispatcher's generic send path (section 3.3) is a separate question that remains open |
| `/commands` not in server autocomplete array A (`command-1207-help.md:56-58`) | **confirmed** (arrays A/B checked) |

No player data, credentials or private captures were read for this report.

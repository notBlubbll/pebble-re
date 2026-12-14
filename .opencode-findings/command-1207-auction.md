# `/auction` - Pebble slash command documentation (build 2026121207)

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes; SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). The repo-root `Pebble.exe` is the older 2026121206 build and was
not used for any address below.

Method: read-only static analysis only - byte/string search with `rg`, PE section mapping
from `pefile`, and Capstone 5.0.7 disassembly of the 1207 image (VA = file offset +
`0x140000C00` in `.text`, VA = file offset + `0x140002400` in `.rdata`). No Binary Ninja
server was running (`bn.status` returned `{"session":null,"license":null,"ready":false}`),
so no analysis was started. Prior findings and decompiled dumps were reused. Nothing was
attached to, restarted or modified.

## Executive summary

`/auction` exists in 2026121207 as a built-in help entry (entry 75) and as a dispatched
command. The chat-input dispatcher (one huge function at VA `0x1400685E0`-`0x140073D0D`,
`.pdata` RVA `0x685E0`-`0x73D0D`) matches `/auction` with an 8-byte prefix compare at
`0x1400695F2` and `/auctions` with a 9-byte compare at `0x140069827`; both jump to the same
handler `0x140069A6E`, which opens menu id `0x11` (the Auction House) via
`0x1401C2440`. A second match chain in the same function dispatches the bare token
`auctions` (and the alias `ah`) to the argument parser `0x14013E7F0`; that parser is the
only place where the documented `[browse|sell]` argument is honoured (`sell`/`list` sets
byte `client+0x508`). There is no 7-byte `auction` token in that chain - the dispatcher
literal at file `0x69E39` is the complete 8-byte token `auctions`, not a fragment of a
longer name, so `/auctions` is a real accepted spelling (also an alias of `/ah`).
No privilege, gamemode, magic-mirror or realm check sits on the command-dispatch arm
itself; connection/realm/account gates appear later in the Auction House UI code
(`0x14033953C`-`0x1403395A2` and `0x140340C32`-`0x140340CB4`). The auction itself is a
server-owned feature, so in a local/offline session the menu can open but there is no
auction inventory to trade with (the local emulator answers `get_auction` with an empty
board).

## 1. Existence

### 1.1 Built-in help entry 75

Direct read of the 1207 help descriptor table (156 rows of `(ptr,len)` at file
`0x1F370B0` / VA `0x141F394B0`), rows 150/151:

```
75 150 0x141f393e0 22 b'/auction [browse|sell]'
75 151 0x141f393f6 58 b"the auction house: buy what's listed, list your own things"
```

The raw strings are also visible at file `0x1F36FE0`:

```
0x1F36FE0: /auction [browse|sell]the auction house: buy what's listed, list your own things/shop [sell]...
```

They match the inventory entry `.opencode-findings/command-inventory-1207.md:121`:

```
75 /auction [browse|sell]                               - the auction house: buy what's listed, list your own things
```

An identical copy of the help strings exists at file `0x215651A` (second client flavour),
same text.

### 1.2 Dispatcher literals

Two independent match chains in the 1207 image contain auction literals (details in §3):

- full-message chain: `/auction` at file `0x689F5`, `/auctions` at `0x68C29`;
- token chain: `auctions` at file `0x69E39` (the literal recorded as `/auctions` in the
  inventory, `command-inventory-1207.md:202`: "`/auctions` (`0x69e39`)").

## 2. Syntax

- Documented form (help entry 75): `/auction [browse|sell]`.
- Implemented argument handling (only found on the token chain, §3.3): the Auction path
  of `0x14013E7F0` accepts exactly `sell` or `list` as a 4-byte argument and sets
  `client+0x508 = 1`; every other argument (including `browse`) sets `client+0x508 = 0`.
  There is no `browse` token anywhere in the binary - the auction UI strings list
  `Browse` only as a tab label (`0x1F4615B`: `BrowseMy listings`), so "browse" is the
  default page, not a parsed word.
- Recognised spellings: `/auction`, `/auctions`, `/ah` (the `/ah` alias is matched in
  both chains, §3).

## 3. Dispatch and routing

### 3.1 Full-message chain (chat input)

Call sites of the dispatcher (`0x1400685E0`) found by scanning for `E8 rel32`: file
`0x3ABAE`, `0x1183013`, `0x1184752`, `0x1184C11`. The first is the chat-input path; it
checks the first byte for `/` before calling:

```
14003B79A: 803b2f             cmp byte ptr [rbx], 0x2f
14003B79D: 0f85cc290000       jne 0x14003e16f
14003B7A3: 488b4c2468         mov rcx, qword ptr [rsp + 0x68]
14003B7A8: 4889da             mov rdx, rbx
14003B7AB: 4989f8             mov r8, rdi
14003B7AE: e82dce0200         call 0x1400685e0
```

Inside it, the `ah` / `auction` / `auctions` arms:

```
1400695D5: 0fb707             movzx eax, word ptr [rdi]
1400695D8: 352f610000         xor eax, 0x612f            ; "/a"
1400695DD: 0fb64f02           movzx ecx, byte ptr [rdi + 2]
1400695E1: 83f168             xor ecx, 0x68              ; "h"
1400695E4: 6609c1             or cx, ax
1400695E7: 0f8514040000       jne 0x140069a01
1400695ED: e97c040000         jmp 0x140069a6e           ; /ah -> handler
1400695F2: 48b82f61756374696f6e  movabs rax, 0x6e6f69746375612f   ; "/auction"
1400695FC: 483907             cmp qword ptr [rdi], rax
1400695FF: 0f8469040000       je 0x140069a6e           ; /auction* -> handler
```

```
140069827: 48b82f61756374696f6e  movabs rax, 0x6e6f69746375612f   ; "/auction"
140069831: 483307             xor rax, qword ptr [rdi]
140069834: 0fb64f08           movzx ecx, byte ptr [rdi + 8]
140069838: 4883f173           xor rcx, 0x73              ; "s"
14006983C: 4809c1             or rcx, rax
14006983F: 0f8429020000       je 0x140069a6e           ; exactly /auctions -> handler
```

Note the first compare is a raw 8-byte prefix compare: any message whose first 8 bytes
are `/auction` (including `/auctions`) matches it. The second compare is the exact
9-byte `/auctions` test. Both jump to the same handler.

### 3.2 The handler: open Auction House menu

```
140069A6E: c684248400000001      mov byte ptr [rsp + 0x84], 1
140069A76: c784248000000011000000 mov dword ptr [rsp + 0x80], 0x11
140069A81: 488d942480000000      lea rdx, [rsp + 0x80]
140069A89: 4889f1                mov rcx, rsi
140069A8C: 41b001                mov r8b, 1
140069A8F: e8ac891500            call 0x1401c2440
```

`0x1401C2440` is a menu-set routine keyed by menu id; it compares the requested id with
the current menu id at `client+0xEA90`:

```
1401C2452: 8b8190ea0000      mov eax, dword ptr [rcx + 0xea90]   ; current menu
1401C2469: 8b0a              mov ecx, dword ptr [rdx]            ; requested menu
1401C2474: 4139f8            cmp r8d, edi
1401C2477: 0f8592000000      jne 0x1401c250f
...
1401C2571: 83f811            cmp eax, 0x11
1401C2574: 7517              jne 0x1401c258d
1401C2576: 80be94ea000001    cmp byte ptr [rsi + 0xea94], 1
1401C257D: 750e              jne 0x1401c258d
1401C257F: c6862804000000    mov byte ptr [rsi + 0x428], 0
1401C2586: c68648040000...   mov byte ptr [rsi + 0x448], 0
```

Menu id `0x11` = Auction House is corroborated by the sibling arms: `/leaderboard`
(`/leaderbo`+`ard` compare at `0x1400699F0`) and `/friends` go to `0x140069A4B` (id
`0x14`) and `0x140069A99` (id `0x16`):

```
140069A4B: c784248000000014000000 mov dword ptr [rsp + 0x80], 0x14   ; /leaderboard
140069A99: c784248000000016000000 mov dword ptr [rsp + 0x80], 0x16   ; /friends
```

### 3.3 Token chain and the argument parser

The same function also contains a chain comparing a bare token at `[r14]` (no leading
slash). The auction arm:

```
14006AA37: 48b861756374696f6e73  movabs rax, 0x736e6f6974637561   ; "auctions"
14006AA41: 493906              cmp qword ptr [r14], rax
14006AA44: 0f840a4c0000        je 0x14006f654
...
14006F654: b201                mov dl, 1
14006F656: 488b742438          mov rsi, qword ptr [rsp + 0x38]
14006F65B: e978cfffff          jmp 0x14006c5d8
14006C5D8: 4889f1              mov rcx, rsi
14006C5DB: 4d89f8              mov r8, r15
14006C5DE: 4c8b4c2440          mov r9, qword ptr [rsp + 0x40]
14006C5E3: e808220d00          call 0x14013e7f0
```

The `ah` alias shares this arm; `/lb` shares mode 0:

```
14006AACE: 6641813e6c62        cmp word ptr [r14], 0x626c        ; "lb"
14006AAD4: 0f84f91a0000        je 0x14006c5d3
14006AADA: 6641813e6168        cmp word ptr [r14], 0x6861        ; "ah"
14006AAE0: 0f8553050000        jne 0x14006b039
14006AAE9: b201                mov dl, 1
14006AAEB: e9e81a0000          jmp 0x14006c5d8
14006C5D3: 4989d7              mov r15, rdx
14006C5D6: 31d2                xor edx, edx                       ; /lb -> mode 0
```

There is **no** 7-byte `auction` compare in this chain: `rg -aob "auctio"` over the whole
image returns only the two `/auction` sites (`0x689F5`, `0x68C28`), the `auctions`
immediate (`0x69E37`), and the `auction_` wire-tag blob (`0x112F7CE`) plus `.rdata`
strings - no split `auctio`+`n` compare exists.

The argument parser `0x14013E7F0` (function range `0x13E7F0`-`0x13F203` from `.pdata`)
selects the Auction path at `0x14013E93E` via the mode jump table at `0x141F21B8C`
(entries: mode 0 -> `0x14013E866`, mode 1 -> `0x14013E93E`):

```
14013E93E: 4883bc248000000004  cmp qword ptr [rsp + 0x80], 4     ; arg length
14013E947: 751d              jne 0x14013e966
14013E949: 488b442478        mov rax, qword ptr [rsp + 0x78]
14013E94E: 813873656c6c      cmp dword ptr [rax], 0x6c6c6573    ; "sell"
14013E954: 0f84d6000000      je 0x14013ea30
14013E95A: 81386c697374      cmp dword ptr [rax], 0x7473696c    ; "list"
14013E960: 0f84ca000000      je 0x14013ea30
14013E966: 31c0              xor eax, eax
14013E968: 888608050000      mov byte ptr [rsi + 0x508], al
14013E96E: e9eb050000        jmp 0x14013ef5e
14013EA30: b001              mov al, 1
14013EA32: 888608050000      mov byte ptr [rsi + 0x508], al
14013EA38: e921050000        jmp 0x14013ef5e
```

Comparison is case-sensitive (`SELL` would not match), and other arguments are silently
ignored (no usage/error string exists for `/auction`; `rg` finds no `Usage: /auction`).

### 3.4 Local vs multiplayer routing

- Command interception is client-side in all sessions; the chat path above is the same
  code that handles `/home`, `/friends`, `/msg`, etc. `docs/CHAT_RESEARCH.md:20-21`:
  "The tested client intercepted slash commands locally; server-side `/global`, `/world`
  and `/friends` are not established workarounds for that client."
- The Auction House itself is server-owned. `docs/ENGINE.md:85-86`: "identity, friends,
  realms, auctions, chests, furnaces, signs, mobs, ground items and vehicles are all
  server-owned message families (`PROTOCOL.md:88-141`)."
- The same dispatcher is called from three more sites in another large function
  (`0x141183C13`, `0x141185352`, `0x141185811`), so the command string can also arrive
  from a non-keyboard path; what those callers feed it is UNKNOWN (see §7).
- Local server: `_re/server.py:1110-1111` answers `get_auction`:
  `elif t == "get_auction": send(c, {"type": "auction_board", "now": int(time.time()), "lots": [], "receipts": []})`
  - i.e. an empty board. `PROTOCOL.md:157-158`: "Shop transactions and auction
  transactions are not yet implemented; the local leaderboard stores each client's
  reported `worth` and `worlds`, without inventing players or independently verifying
  their score."

So `/auction` opens the client UI in both local and multiplayer sessions; only a real
server has listings, and buy/sell/cancel orders are server messages.

## 4. Gates

### 4.1 At the command-dispatch arm: none

At `0x1400695F2` (and the `/auctions`, `/ah` compares) the code jumps straight to the
handler: no read of `client+0x3BC0` (magic-mirror capability), `client+0x3BC8` (realm
key), `client+0x3790` (owner/test byte), gamemode fields, or operator state occurs
between the compare and `0x140069A6E`. The command is in the public help table and is
**not** in the operator-only help block (`command-inventory-1207.md:214-216`):

```
Operator: /tp <player|home> · /gamemode <0|1|2> (2: spectator, unseen) · /op · /deop
Operator: /kick <player> [seconds] · /ban <player> · /unban <player>
Operator: /time set <day|noon|night|number> · /weather <clear|rain|storm|snow|auto> (for everyone in your realm)
```

Static conclusion: no client-side privilege, gamemode or magic-mirror gate on dispatch.
Server-side permission checks are out of reach statically and are UNKNOWN.

### 4.2 Auction House UI gate (connection / realm / account)

The "Auction House is unavailable." text (file `0x1F4613E` = VA `0x141F4853E`, 29 bytes)
is referenced from code at `0x1403395D3` (lea) and drawn at `0x1403395E7`. The branches
that reach that block:

```
14033953C: 83bec8390000ff    cmp dword ptr [rsi + 0x39c8], -1
140339543: 0f84a8000000      je 0x1403395f1
140339549: 80beb05a000001    cmp byte ptr [rsi + 0x5ab0], 1
140339550: 7556              jne 0x1403395a8
140339552: 80be5b27000000    cmp byte ptr [rsi + 0x275b], 0
140339559: 744d              je 0x1403395a8
14033955B: 488b86c83b0000    mov rax, qword ptr [rsi + 0x3bc8]
140339562: 4883f8ff          cmp rax, -1
140339566: 0f8449010000      je 0x1403396b5
14033956C: 83f802            cmp eax, 2
14033956F: 0f8540010000      jne 0x1403396b5
140339575: 4883bee03b00000f  cmp qword ptr [rsi + 0x3be0], 0xf
14033957D: 0f8232010000      jb 0x1403396b5
140339583: 488b86d83b0000    mov rax, qword ptr [rsi + 0x3bd8]
14033958A: 488b0d77f8ed01    mov rcx, qword ptr [rip + 0x1edf877]
140339591: 483308            xor rcx, qword ptr [rax]
140339594: 488b1574f8ed01    mov rdx, qword ptr [rip + 0x1edf874]
14033959B: 48335007          xor rdx, qword ptr [rax + 7]
14033959F: 4809ca            or rdx, rcx
1403395A2: 0f850d010000      jne 0x1403396b5
...
1403395D3: 488d1564efc001    lea rdx, [rip + 0x1c0ef64]   ; -> 0x141F4853E
1403395DA: 41b81d000000      mov r8d, 0x1d                 ; len 29
1403395E0: 4c89e1            mov rcx, r12
1403395E7: e82419d600        call 0x14109af10
```

Field meanings from prior verified work: `0x39C8` is the connection state
(`command-1207-give.md:191`: "`0x39d8/0x39e0`, the connection state `0x39c8`, or `0x3878`."),
`0x3BC8` is the current `Option<RealmKey>` discriminant (`home-command-1207.md:91`:
"`+0x3bc8` is the current `Option<RealmKey>` discriminant, not a server boolean"),
`0x3BD8`/`0x3BE0` are the realm-key bytes/length (`home-realm-calculation.md:89`:
"`0x3bc8` is the current RealmKey discriminant, `0x3bd8` its key bytes, `0x3be0` the key length.")
and `0x275B` is a world-ready-like flag (`creative-middle-click-server-options.md:147`:
"`0x275b` | `!= 0` | `0x14032885c mov byte [rdi+0x275b], 1` | world-ready-like flag; `unverified`.").
`0x5AB0` is not identified in any prior finding.

The block ordering is counter-intuitive (the "unavailable" text is drawn on the path where
the checks all pass), so the exact user-visible logic is **UNKNOWN** - what is proven is
the set of fields tested and the branch addresses. A decompilation of the function
containing `0x14033953C` would resolve it.

The account gate message "The auction house is waiting for your account."
(file `0x1F3A103` = VA `0x141F3C503`, 46 bytes) is referenced at `0x140340C3B` in a
second UI function:

```
140340C32: 83b8c8390000ff    cmp dword ptr [rax + 0x39c8], -1
140340C39: 7439              je 0x140340c74
140340C3B: 4c8d3dc1b8bf01    lea r15, [rip + 0x1bfb8c1]    ; -> 0x141F3C503
140340C42: 80b8b05a000001    cmp byte ptr [rax + 0x5ab0], 1
140340C49: 7563              jne 0x140340cae
140340C4B: 80b85b27000000    cmp byte ptr [rax + 0x275b], 0
140340C52: 745a              je 0x140340cae
140340C54: 83b8c83b0000ff    cmp dword ptr [rax + 0x3bc8], -1
140340C5B: 0f84a5000000      je 0x140340d06
140340C61: 488d88c83b0000    lea rcx, [rax + 0x3bc8]
140340C68: e82377e600        call 0x1411a8390
140340C6D: 3401              xor al, 1
...
140340CAE: 41b82e000000      mov r8d, 0x2e                 ; len 46
140340CB4: 488b4c2468        mov rcx, qword ptr [rsp + 0x68]
140340CB9: 4c89fa            mov rdx, r15
140340CBC: e84fe5dfff        call 0x14013f210
```

Same field family (`0x39C8` connection, `0x5AB0`, `0x275B`, `0x3BC8` realm key), plus the
two Option checks at `0x140340D17`/`0x140340D21` (`cmp qword [rax+0x58d8], -2` /
`cmp qword [rax+0x5a48], -2`). The precise predicate is UNKNOWN.

## 5. Observable effects

1. Opening the menu: `mov dword [rsp+0x80], 0x11` + `byte [rsp+0x84] = 1` ->
   `0x1401C2440` (Auction House menu id `0x11`). When the current menu id is `0x11`
   and `client+0xEA94 == 1`, bytes `client+0x428` and `client+0x448` are cleared
   (quoted in §3.2).
2. `sell` / `list` argument (token chain only): `client+0x508 = 1`; otherwise `0`.
   This is most plausibly the Sell-page selector (the UI strings are "Choose an item to
   sell", "Click: sell a stack   Shift-click: sell all   Esc to close") but the consumer
   of `0x508` was not traced - inference, UNVERIFIED.
3. Auction UI content (strings in `.rdata`): tabs `Browse` / `My listings`
   (`0x1F4615B`), `Choose an item to sell` (`0x1F46128`),
   `Auction House is unavailable.` (`0x1F4613E`), `No matching listings.` (`0x1F46199`),
   `Click a board   Esc to close` (`0x1F3C320`), `Click to buy   Esc to close`
   (`0x1F39353`), `Click: sell a stack   Shift-click: sell all   Esc to close`
   (`0x1F3C373`).
4. Listing limits/fees shown by the UI: `You can have ... listings up at once.`
   (`0x1F46081`), `Listing costs ... coins. You have ....` (`0x1F46051`),
   `Soulbound supporter gear cannot be auctioned` (`0x1F460D3`),
   `Coins can't be auctioned.` (`0x1F4600C`),
   `This item cannot be put up for auction.` (`0x1F3A1F9`),
   `You need more coins for this listing.` (`0x1F3A1AC`),
   `That listing is unavailable.` (`0x1F3A190`),
   `This listing cannot be accepted.` (`0x1F3A131`).
5. Wire effects (from `.opencode-findings/auction-leaderboard-schema.md`, produced on an
   OLDER build - re-verified only as tag literals in 1207):
   - client tags `get_auction`, `auction_order`, `auction_claimed` (1207 file
     `0x220D335`/`0x220D340`/`0x220D352`), server tags `auction_board`,
     `auction_declined` (`0x220EB09`, `0x2208230`);
   - `AuctionAction` = `list` (3 fields), `buy` (2), `cancel` (1);
   - `auction_board` = `{now, lots[], receipts[]}`, lot fields
     `id, seller, item, price, ends, mine`;
   - `AuctionSave` (client save) fields `request collect deferred pending seen`;
     the progress save key is `auction` (`docs/SAVES.md:379`:
     "`auction`, `kofi_reward_received`, `kofi_trophy_received`, `shop_received`,").
6. No local chat feedback: no usage/error/confirmation string is emitted for the command
   itself; it just opens the menu (or sets the tab flag).

## 6. Is `/auctions` a real spelling or a dispatch fragment?

**Real accepted spelling, not a fragment.** The literal at file `0x69E39` is the full
8-byte token `auctions` (`movabs rax, 0x736e6f6974637561`), compared with
`cmp qword ptr [r14], rax` in the token chain; it routes to the same handler as the `/ah`
alias (`0x14006F654` -> `dl=1` -> `0x14013E7F0`). The full-message chain additionally has
the exact 9-byte `/auctions` compare at `0x140069827` (xor + byte-8 == 's'), and the
8-byte `/auction` prefix compare at `0x1400695F2` also matches `/auctions`. So both
`/auction` and `/auctions` open the same menu; the help table only advertises
`/auction`.

Caveat: in the token chain only the 8-byte `auctions` form exists - a bare `auction`
token (7 bytes) does not match there. Whether the token chain is even reached for
ordinary chat input is UNKNOWN (§7).

## 7. Unknowns

| Question | Status | What would resolve it |
|---|---|---|
| What input source feeds the token chain (`r14`) vs the full-message chain (`rdi`)? | UNKNOWN - no direct branch into `0x14006A694`; block is reached indirectly (jump table/indirect jump) | BN/HLIL decompile of the dispatcher `0x1400685E0`; or runtime breakpoint on both chains |
| Exact predicate and meaning of `0x14033953C`-`0x1403395A2` (why "Auction House is unavailable." is drawn when the checks pass) | UNKNOWN - fields identified, logic not | decompile the function containing `0x14033953C` |
| Meaning of `client+0x5AB0` | UNKNOWN | find writers/readers of `+0x5AB0` |
| Meaning of the 15-byte constant compared at `0x14033958A` (stored as code bytes at `0x140367E08`) | UNKNOWN | decompile `0x14033953C` region; identify the compared struct |
| Exact account-gate predicate at `0x140340C32`-`0x140340CB4` | UNKNOWN - same field family as above | decompile the containing function |
| Does the menu send `get_auction` on open, and when? | UNKNOWN - the tag has no direct code xref (serde table indirection) | decompile menu init / trace socket |
| Semantics of `client+0x508` consumer | INFERRED sell page, not verified | xrefs to `+0x508` in auction.rs code |
| Server-side permission/account checks for listing/buying | UNKNOWN (server not analysed) | server-side analysis |
| `auction_declined` field names; `AuctionReceipt`'s 2 unnamed fields; `AuctionOrder` second field | UNKNOWN (see `auction-leaderboard-schema.md:143-147`, older build) | resumed BN decompile of serde visitors |
| Whether `/auction` alone (7-byte token) is handled anywhere in the token path | NO - no 7-byte compare found; only the slash-prefix chain handles it | nothing to resolve unless a new literal is found |

## 8. Verified vs unverified

Verified in this session against 1207:
- target hash/size; help entry 75 syntax/description (table read);
- the two `/auction` compares, the exact `/auctions` compare and their shared target
  `0x140069A6E`; the `auctions` token compare and its route to `0x14013E7F0`;
- menu id `0x11` dispatch and the `client+0xEA90` comparison;
- the `sell`/`list` argument handling and `client+0x508` write;
- absence of a 7-byte `auction` literal in `.text`;
- the gate field reads at `0x14033953C` and `0x140340C32`.

Unverified / inferred: everything marked UNKNOWN or INFERRED above, plus any wire-shape
detail sourced from `auction-leaderboard-schema.md` (older build hash
`7749e10c25cd3f271e0388af6e32d9b91c95db97cbbcf4f077e4b72f370a7dca`, not this 1207
image; only the tag literals were re-found in 1207).

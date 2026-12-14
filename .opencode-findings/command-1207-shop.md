# `/shop [sell]` — Pebble 2026121207 (static)

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). The repo-root `Pebble.exe` is the older 1206 build and was not used.
Method: read-only static analysis of the 1207 image (PE section map, string/offset
inspection, `objdump -d`, and a capstone RIP-relative/call-site scan). No Binary Ninja
analysis was started, no client or server was attached, and no tracked file or save was
modified. Code addresses are image-base VAs (`0x140...`); data are file offsets.

## Executive summary

`/shop` exists in 2026121207 as help-table entry 76 (`/shop [sell]`) and as a
client-side dispatcher arm that matches the 4-byte prefix `shop` and calls the handler
at `0x1400d34a0`. The full usage string is much richer than the help line:
`§cUsage: /shop [sell] (the server shop), /shop [find|go|open|look] [store|stall|<n>] [now], /shop list, /shop restock`.
The command is handled locally (never turned into a chat message by this path).
`/shop`, `/shop sell`, `/shop buy` and `/shop server` open the server-shop UI
(page selector 2, with a "sell" flag); `find|go|open|look` and `list|restock` operate
on the world's shop entities (`Vec` at client `+0xc940/+0xc948`, stride `0x90`), which
are realm save data (`shops.json`). The server-shop UI is gated on
`byte [client+0x6208] == 1`; when it is not, the client prints
`The shop isn't on this server yet.`, and when the shop view is pending it prints
`Opening the shop...`. No privilege, gamemode or magic-mirror check was found in the
inspected handler/UI ranges; server-side enforcement is UNKNOWN. `/shops` is not a
separate command: the dispatcher only matches `shop`, the remainder `s` fails the
subcommand table and prints the usage line.

## 1. Existence in 2026121207

### 1.1 Help table entry 76

The built-in help strings are in the 1207 image at file `0x1f37030`:

```
 your own things/shop [sell]the server shop: buy by category, or sell it what you carry/friend [add|remove|accept|list] [name]your friends list
```

`Pebble.exe@0x1f37030` (verbatim run; the entry is `/shop [sell]` followed by
`the server shop: buy by category, or sell it what you carry`). The help descriptor
table itself is at file `0x1f370b0` (78 `(ptr,len)` pairs, per
`.opencode-findings/command-inventory-1207.md:122`):

```
76 /shop [sell]                                         - the server shop: buy by category, or sell it what you carry
```

A second, byte-identical copy of the help strings exists at `Pebble.exe@0x215656a`
(second client flavour):

```
l]the auction house: buy what's listed, list your own things/shop [sell]the server shop: buy by category, or sell it what you carry/friend [add|remove|accept|list] [name]your friend
```

### 1.2 Dispatcher arm

The dispatcher compares the first 4 bytes of the command word and jumps into the shop
handler:

```
14006a80f:	41 81 3e 73 68 6f 70 	cmp    DWORD PTR [r14],0x706f6873
14006a816:	0f 84 1e 5d 00 00    	je     0x14007053a
```

`Pebble.exe:0x14006a80f` (the immediate bytes `73 68 6f 70` = `shop` sit at file
`0x69c11`). The same literal appears in the main-chain list of
`command-inventory-1207.md:181`:

```
heal, mana, frog, bugs, skel, bomb, fire, burn, look, book, anim(s), fill, shop,
```

The arm then calls the handler:

```
14007053a:	48 8b 4c 24 38       	mov    rcx,QWORD PTR [rsp+0x38]
14007053f:	4c 89 fa             	mov    rdx,r15
140070542:	4c 8b 44 24 40       	mov    r8,QWORD PTR [rsp+0x40]
140070547:	e8 54 2f 06 00       	call   0x1400d34a0
14007054c:	e9 10 c2 ff ff       	jmp    0x14006c761
```

`Pebble.exe:0x14007053a`. A direct call-site scan finds exactly one caller of
`0x1400d34a0`:

```
call site file 0x6f947 va 0x140070547 -> 0x1400d34a0 (shop command handler)
```

### 1.3 `/shops` is a prefix artifact, not a command

The dispatcher only compares the 4 bytes `shop`; the handler receives the remaining
argument (rdx/r8). For `/shops` the remainder is `s` (length 1), and the handler's
length jump table maps length 1 to the usage branch (see §2.1). So `shops` is listed
as a dispatcher fragment in `command-inventory-1207.md:204`:

```
smite, light, throw, shape, stuff, equip, spawn, skull, shops, keepbricks
```

but it produces the usage message, not a shop action.

## 2. Syntax and handler structure

### 2.1 Full usage string

`Pebble.exe@0x1f3949e` (starts with the UTF-8 `§` bytes `c2 a7`, then `c`):

```
§cUsage: /shop [sell] (the server shop), /shop [find|go|open|look] [store|stall|<n>] [now], /shop list, /shop restock
```

The handler prints exactly this slice on an unknown subcommand:

```
1400d3991:	41 b8 76 00 00 00    	mov    r8d,0x76
1400d3997:	48 8d 15 00 7f e6 01 	lea    rdx,[rip+0x1e67f00]        # 0x141f3b89e
1400d399e:	4c 89 f1             	mov    rcx,r14
1400d39a1:	e8 ca 8c 14 00       	call   0x14021c670
```

`Pebble.exe:0x1400d3991` (`r8d = 0x76` = 118 bytes, matching the string length;
`0x141f3b89e` is the VA of file `0x1f3949e`).

### 2.2 Handler entry and subcommand dispatch

Handler prologue `Pebble.exe:0x1400d34a0`; the three arguments are client (rcx),
argument pointer (rdx), argument length (r8):

```
1400d34e8:	4d 89 c5             	mov    r13,r8
1400d34eb:	48 89 d3             	mov    rbx,rdx
1400d34ee:	49 89 ce             	mov    r14,rcx
```

The argument length selects a jump-table entry (0..8 inclusive):

```
1400d359c:	48 83 ff 08          	cmp    rdi,0x8
1400d35a0:	0f 87 eb 03 00 00    	ja     0x1400d3991
1400d35b8:	48 8d 05 7d b9 e4 01 	lea    rax,[rip+0x1e4b97d]        # 0x141f1ef3c
1400d35bf:	48 63 0c b8          	movsxd rcx,DWORD PTR [rax+rdi*4]
1400d35c3:	48 01 c1             	add    rcx,rax
1400d35c6:	ff e1                	jmp    rcx
```

`Pebble.exe:0x1400d359c`. Reading the table addressed by that `lea` (VA
`0x141f1ef3c`) gives the length → branch map:

| remainder length | branch |
|---|---|
| 0 | `0x1400d3965` (open shop UI, page 2) |
| 1 | `0x1400d3991` (usage) |
| 2 | `0x1400d35c8` (`go`) |
| 3 | `0x1400d38fa` (`buy`) |
| 4 | `0x1400d3914` (`list`/`book`/`sell`/`find`/`open`/`look`) |
| 5 | `0x1400d3977` (`visit`) |
| 6 | `0x1400d37cd` (`trader`/`server`) |
| 7 | `0x1400d380c` (`restock`) |
| 8 | `0x1400d38e1` (`givebook`) |

The length-4 chain is:

```
1400d3914:	41 81 3c 24 6c 69 73 	cmp    DWORD PTR [r12],0x7473696c
1400d391c:	0f 84 92 01 00 00    	je     0x1400d3ab4
1400d3922:	41 81 3c 24 62 6f 6f 	cmp    DWORD PTR [r12],0x6b6f6f62
1400d392a:	0f 84 0f 01 00 00    	je     0x1400d3a3f
1400d3930:	41 81 3c 24 73 65 6c 	cmp    DWORD PTR [r12],0x6c6c6573
1400d3938:	74 2b                	je     0x1400d3965
1400d393a:	41 81 3c 24 66 69 6e 	cmp    DWORD PTR [r12],0x646e6966
1400d3942:	0f 84 8d fc ff ff    	je     0x1400d35d5
1400d3948:	41 81 3c 24 6f 70 65 	cmp    DWORD PTR [r12],0x6e65706f
1400d3950:	0f 84 7f fc ff ff    	je     0x1400d35d5
1400d3956:	41 81 3c 24 6c 6f 6f 	cmp    DWORD PTR [r12],0x6b6f6f6c
1400d395e:	75 31                	jne    0x1400d3991
1400d3960:	e9 70 fc ff ff       	jmp    0x1400d35d5
```

`Pebble.exe:0x1400d3914` (little-endian immediates `list`, `book`, `sell`, `find`,
`open`, `look`).

Length 5 (`visit`) compares the first argument to `super`:

```
1400d3ca2:	48 83 7c 24 48 05    	cmp    QWORD PTR [rsp+0x48],0x5
1400d3ca8:	0f 85 8c 01 00 00    	jne    0x1400d3e3a
1400d3cae:	b8 73 75 70 65       	mov    eax,0x65707573
1400d3cb3:	41 33 07             	xor    eax,DWORD PTR [r15]
1400d3cb6:	41 0f b6 4f 04       	movzx  ecx,BYTE PTR [r15+0x4]
1400d3cbb:	83 f1 72             	xor    ecx,0x72
```

`Pebble.exe:0x1400d3ca2` (`supe` + `r`). The meaning of `visit super` is UNKNOWN.

## 3. Local vs multiplayer routing

### 3.1 The command is intercepted client-side

`/shop` is not one of the 23 multiplayer command names in the two static arrays.
`command-inventory-1207.md:136`:

```
/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat
```

`command-inventory-1207.md:138`:

```
/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather
```

Instead the dispatcher arm at `Pebble.exe:0x14006a80f` calls the local handler
`0x1400d34a0` directly with the client object (`rcx=[rsp+0x38]`), the argument pointer
(`rdx=r15`) and length (`r8=[rsp+0x40]`) — see the call site in §1.2. No chat-message
send appears in the handler paths inspected; the effects are client state writes and
chat feedback through `0x14021c670`.

### 3.2 "Server shop" path (`/shop`, `sell`, `buy`, `server`)

Length 0 goes straight to `0x1400d3965`; `sell`/`buy`/`server` reach it too:

```
1400d3965:	4c 89 f1             	mov    rcx,r14
1400d3968:	b2 02                	mov    dl,0x2
1400d396a:	49 89 d8             	mov    r8,rbx
1400d396d:	4d 89 e9             	mov    r9,r13
1400d3970:	e8 7b ae 06 00       	call   0x14013e7f0
```

`Pebble.exe:0x1400d3965`. `0x14013e7f0` is a shared shop/auction screen-state setter;
it is also called from the dispatcher:

```
call site file 0x6b9e3 va 0x14006c5e3 -> 0x14013e7f0 (shop/auction UI state setter)
```

For page `2` it writes the client "sell" flag:

```
14013e8a2:	48 83 bc 24 80 00 00 	cmp    QWORD PTR [rsp+0x80],0x4
14013e8ab:	0f 85 c2 00 00 00    	jne    0x14013e973
14013e8b1:	48 8b 44 24 78       	mov    rax,QWORD PTR [rsp+0x78]
14013e8b6:	81 38 73 65 6c 6c    	cmp    DWORD PTR [rax],0x6c6c6573
14013e8bc:	0f 94 c0             	sete   al
14013e8bf:	88 86 07 05 00 00    	mov    BYTE PTR [rsi+0x507],al
```

`Pebble.exe:0x14013e8a2` (`client+0x507 = (arg == "sell")`; `0x14013e973` clears it
when the argument is not 4 bytes). Page 1 likewise writes `client+0x508`:

```
14013e949:	48 8b 44 24 78       	mov    rax,QWORD PTR [rsp+0x78]
14013e94e:	81 38 73 65 6c 6c    	cmp    DWORD PTR [rax],0x6c6c6573
14013e954:	0f 84 d6 00 00 00    	je     0x14013ea30
14013e95a:	81 38 6c 69 73 74    	cmp    DWORD PTR [rax],0x7473696c
14013e960:	0f 84 ca 00 00 00    	je     0x14013ea30
14013e966:	31 c0                	xor    eax,eax
14013e968:	88 86 08 05 00 00    	mov    BYTE PTR [rsi+0x508],al
```

`Pebble.exe:0x14013e949`. The UI's data comes from the server messages
`shop_state`/`shop_grants` (see §5), i.e. the UI is the multiplayer-facing part.

### 3.3 World-shop path (`find|go|open|look`, `list`, `restock`)

`find/go/open/look` share `0x1400d35d5`, which reads the realm's shop entity vector:

```
1400d35d5:	49 8b 86 40 c9 00 00 	mov    rax,QWORD PTR [r14+0xc940]
1400d35e1:	49 8b 86 48 c9 00 00 	mov    rax,QWORD PTR [r14+0xc948]
```

`Pebble.exe:0x1400d35d5` (pointer at `client+0xc940`, length at `client+0xc948`).
Each element is `0x90` bytes (`len*16*9`):

```
1400d3651:	4c 89 c8             	mov    rax,r9
1400d3654:	48 c1 e0 04          	shl    rax,0x4
1400d3658:	48 8d 2c c0          	lea    rbp,[rax+rax*8]
```

`Pebble.exe:0x1400d3651`. Matching uses the shop name (`+0x8` ptr, `+0x10` len) and
skips entries whose byte `+0x8d` is `5`:

```
1400d372c:	49 39 74 24 10       	cmp    QWORD PTR [r12+0x10],rsi
1400d3749:	41 80 bc 24 8d 00 00 	cmp    BYTE PTR [r12+0x8d],0x5
1400d3752:	74 ac                	je     0x1400d3700
```

`Pebble.exe:0x1400d372c`. If the vector is empty or nothing matches, it prints
`§7No shop in this world.`:

```
1400d36c6:	4d 85 c9             	test   r9,r9
1400d36c9:	0f 84 82 03 00 00    	je     0x1400d3a51
...
1400d3a65:	48 8d 15 3c 7f e6 01 	lea    rdx,[rip+0x1e67f3c]        # 0x141f3b9a8
1400d3a6c:	41 b8 19 00 00 00    	mov    r8d,0x19
1400d3a75:	e8 f6 8b 14 00       	call   0x14021c670
```

`Pebble.exe:0x1400d36c6` and `Pebble.exe:0x1400d3a65`; `Pebble.exe@0x1f395a8` =
`§7No shop in this world.` (25 bytes).

`list` (`0x1400d3ab4`) iterates the same vector and prints
`§7No shops in this world.` when it is empty:

```
1400d3b0e:	48 85 f6             	test   rsi,rsi
1400d3b11:	75 15                	jne    0x1400d3b28
1400d3b13:	48 8d 15 37 7f e6 01 	lea    rdx,[rip+0x1e67f37]        # 0x141f3ba51
1400d3b1a:	41 b8 1a 00 00 00    	mov    r8d,0x1a
1400d3b23:	e8 48 8b 14 00       	call   0x14021c670
```

`Pebble.exe:0x1400d3b13`; `Pebble.exe@0x1f39651` = `§7No shops in this world.`
(26 bytes).

`restock` (`0x1400d380c`) consults a map at `client+0x8888`; when it is empty it
falls into the shop-vector path and, with zero shops, prints
`§7Every shop has new stock.`:

```
1400d3827:	49 83 be 88 88 00 00 	cmp    QWORD PTR [r14+0x8888],0x0
1400d382f:	0f 84 f9 05 00 00    	je     0x1400d3e2e
...
1400d3e2e:	49 8d 8e 50 e9 00 00 	lea    rcx,[r14+0xe950]
1400d3e35:	e9 64 03 00 00       	jmp    0x1400d419e
...
1400d419e:	49 8b 86 48 c9 00 00 	mov    rax,QWORD PTR [r14+0xc948]
1400d41a5:	41 b8 1c 00 00 00    	mov    r8d,0x1c
1400d41ab:	48 8d 15 83 78 e6 01 	lea    rdx,[rip+0x1e67883]        # 0x141f3ba35
1400d41b2:	48 85 c0             	test   rax,rax
1400d41b5:	0f 84 e3 f7 ff ff    	je     0x1400d399e
```

`Pebble.exe:0x1400d3827`, `Pebble.exe:0x1400d3e2e`, `Pebble.exe:0x1400d419e`;
`Pebble.exe@0x1f39635` = `§7Every shop has new stock.` (28 bytes). With shops
present the same path runs restock math over the vector; the exact stock/refresh
semantics are UNKNOWN.

`book`/`givebook` print the retirement notice (`§7The old book is retired.`):

```
1400d3a3f:	41 b8 1b 00 00 00    	mov    r8d,0x1b
1400d3a45:	48 8d 15 75 7f e6 01 	lea    rdx,[rip+0x1e67f75]        # 0x141f3b9c1
1400d3a4c:	e9 4d ff ff ff       	jmp    0x1400d399e
```

`Pebble.exe:0x1400d3a3f`; `Pebble.exe@0x1f395c1` = `§7The old book is retired.`
(27 bytes).

`trader` (`0x1400d3a7f`) prints `§7No trader here (/trader visit brings one).`
(`Pebble.exe@0x1f39608`, 45 bytes) when no trader exists:

```
1400d3a86:	41 b8 2d 00 00 00    	mov    r8d,0x2d
1400d3a8c:	48 8d 15 75 7f e6 01 	lea    rdx,[rip+0x1e67f75]        # 0x141f3ba08
1400d3a93:	4d 85 c9             	test   r9,r9
1400d3a96:	0f 84 02 ff ff ff    	je     0x1400d399e
```

`Pebble.exe:0x1400d3a86`.

## 4. Gates

### 4.1 Server-shop availability (`other` gate)

The shop UI state lives in the client at `+0x6208` (availability byte), `+0x6209`
(a second flag), `+0x5e60` (pending `Option<ShopView>`, `-1` = None) and
`+0x5e90` (numeric field used by the renderer). Three renderer paths branch on the
availability byte, e.g.:

```
140331b68:	41 80 bc 24 08 62 00 	cmp    BYTE PTR [r12+0x6208],0x1
140331b71:	0f 85 49 01 00 00    	jne    0x140331cc0
140331b77:	48 83 3a ff          	cmp    QWORD PTR [rdx],0xffffffffffffffff
140331b7b:	0f 84 4e 01 00 00    	je     0x140331ccf
```

`Pebble.exe:0x140331b68` (same check at `Pebble.exe:0x140331be0` and
`Pebble.exe:0x140331c4f`). The two failure branches print:

```
140331cc0:	41 b8 22 00 00 00    	mov    r8d,0x22
140331cc6:	48 8d 15 84 3e c1 01 	lea    rdx,[rip+0x1c13e84]        # 0x141f45b51
140331ccd:	eb 0d                	jmp    0x140331cdc
140331ccf:	41 b8 13 00 00 00    	mov    r8d,0x13
140331cd5:	48 8d 15 97 3e c1 01 	lea    rdx,[rip+0x1c13e97]        # 0x141f45b73
```

`Pebble.exe:0x140331cc0`: `Pebble.exe@0x1f43751` = `The shop isn't on this server yet.`
(34 bytes) and `Pebble.exe@0x1f43773` = `Opening the shop...` (19 bytes). So
`[client+0x6208] != 1` → "not on this server"; `[client+0x6208] == 1` but
`[rdx] == -1` (no view yet) → "Opening the shop...".

The availability byte is written to 1 during shop-view initialization:

```
140330117:	49 8d 84 24 48 5e 00 	lea    rax,[r12+0x5e48]
14033011f:	41 c6 84 24 08 62 00 	mov    BYTE PTR [r12+0x6208],0x1
14033013f:	49 c7 84 24 60 5e 00 	mov    QWORD PTR [r12+0x5e60],0xffffffffffffffff
```

`Pebble.exe:0x14033011f` (also resets `+0x5e60` to `-1`, `+0x5e78` to 0 and
`+0x5e90` to `0x4d8`). A second writer exists at `Pebble.exe:0x1402accc6`
(`mov BYTE PTR [rcx+0x6208],0x1`). What event sets it is UNKNOWN; the surrounding
code at `0x1403300ad` calls `0x141c47270` with a key at `Pebble.exe@0x1f45c80`
(length 8), whose bytes are:

```
b'}\n   ],\n   "new": true\n  }\n ]\n}\nproductsSupporter: $9.99 a monthKo-fiPut your na'
```

(`Pebble.exe@0x1f45c80`, in the tail of the embedded shop catalogue; the key slice
starts inside that JSON tail, so its exact text is UNKNOWN.)

A later renderer path reads the same byte and, when set, tests `[rax+0x680]` and
sets `+0x6209`:

```
140335d40:	80 b8 08 62 00 00 01 	cmp    BYTE PTR [rax+0x6208],0x1
140335d47:	75 4d                	jne    0x140335d96
140335d8f:	c6 80 09 62 00 00 01 	mov    BYTE PTR [rax+0x6209],0x1
```

`Pebble.exe:0x140335d40`.

### 4.2 World-shop opening hours (time gate)

The shop entity/UI tick computes a time-of-day value and selects one of two closed
messages:

```
1400d5d6c:	0f 2e fe             	ucomiss xmm7,xmm6
1400d5d6f:	48 8d 05 77 5d e6 01 	lea    rax,[rip+0x1e65d77]        # 0x141f3baed
1400d5d76:	48 8d 15 3f 5d e6 01 	lea    rdx,[rip+0x1e65d3f]        # 0x141f3babc
1400d5d7d:	48 0f 47 d0          	cmova  rdx,rax
```

`Pebble.exe:0x1400d5d6c`: `Pebble.exe@0x1f396bc` = `The shop is closed. The keeper
will be back soon.` and `Pebble.exe@0x1f396ed` = `The shop is closed for the night.`
The selected slice is stored into the client text buffer:

```
1400d5db0:	48 89 be a0 84 00 00 	mov    QWORD PTR [rsi+0x84a0],rdi
1400d5db7:	48 89 9e a8 84 00 00 	mov    QWORD PTR [rsi+0x84a8],rbx
```

`Pebble.exe:0x1400d5db0`. This is a time-of-day gate, not a privilege gate.

### 4.3 Privilege / gamemode / realm / mirror

No privilege, gamemode, magic-mirror or realm check was found in the inspected
ranges: the `/shop` handler body (`0x1400d34a0`–`0x1400d4646`) and the shop UI
renderer (`0x140330000`–`0x140338780`). A search of those disassemblies for the
mirror item id `0x1f4`, the mirror capability offset `0x3bc0`, and
`gamemode`/`creative`/`spectator` literals returned no relevant reference (the only
`3bc0` hit was the unrelated instruction address `0x140333bc0`).

| gate | address evidence | status |
|---|---|---|
| server-shop availability (`client+0x6208`) | `cmp ...`, `jne` at `0x140331b68`, `0x140331be0`, `0x140331c4f`; message branches `0x140331cc0`/`0x140331cd5` | **verified branch**; source of the flag UNKNOWN |
| world shop opening hours | `ucomiss`/`cmova` at `0x1400d5d6c`–`0x1400d5d7d` | **verified branch**; exact clock thresholds UNKNOWN |
| operator/privilege | none in `0x1400d34a0`–`0x1400d4646` or `0x140330000`–`0x140338780` | no client check found; server-side rule UNKNOWN |
| gamemode (creative/spectator) | none found in the same ranges | no client check found; server-side rule UNKNOWN |
| realm | no explicit check; world shops are realm save data (`shops.json`) | implicit realm scoping only |
| magic mirror | none found (no `0x3bc0`/`0x1f4` references) | no client check found |

Realm scoping is documented in the project's save docs:
`docs/SAVES.md:292`:

```
| `shops.json` | JSON | shop state |
```

and `docs/WORLD.md:99`:

```
load: player, mobs dims.json shops.json menus.json
```

## 5. Observable effects and protocol

- Chat feedback: usage line, `§7No shop in this world.`,
  `§7No shops in this world.`, `§7Every shop has new stock.`,
  `§7The old book is retired.`, `§7No trader here (/trader visit brings one).`,
  `The shop is closed. The keeper will be back soon.`,
  `The shop is closed for the night.`, `The shop isn't on this server yet.`,
  `Opening the shop...`.
- Sell/valuation feedback at `Pebble.exe@0x1f45ee8` onward:
  `You carry nothing the shop buys.It buys food, tools, blocks, ore and finds.Not worth a coin yet. Bring more of it.`
  then `Sold ` / ` for ` / ` coins.`, `Your coins are full. Spend some first.`,
  `Bought ` / ` from ` / ` for ` / ` coins.`, `That's yours. Take it down on the Sell page.`,
  `Coins can't be auctioned.`, `Listed ` / ` for ` / ` coins`.
- The client embeds the whole product catalogue as JSON at
  `Pebble.exe@0x1f43786`–`0x1f45c7f` (9465 bytes). It starts
  `{\n "about": "The Pebble shop. ` and ends `}\n ]\n}`. Product grants use the
  namespaced ids documented in `docs/ITEMS.md:272`:
  `Shop grants are namespaced strings. The 16 distinct "item" values in the string dump`
  (`docs/ITEMS.md:291`):

```
So there are three grant namespaces - `item:` (ordinary items), `cosmetic:`
(cosmetic overlays) and `cape:` (capes). The plain ids used by the name table
```
- The multiplayer wire messages are `shop_ask` (client) and
  `shop_state`/`shop_grants` (server), from `PROTOCOL.md:470`:
  `msg shop_ask act bound_return block_damage at amount block_motion pebble_shower`
  and `PROTOCOL.md:489`:
  `supporter_direct_chat supporter_reward shop_grants shop_state tier_cape`.
  `.opencode-findings/shop-protocol-static.md:9`:

```
- **Verified from the binary's serde metadata**: client `shop_ask` carries a field
  `act`; server `shop_grants` carries `grants`; server `shop_state` carries `view`.
```
- The repo's local emulator implements only the `Look` action; anything else gets an
  error (`_re/server.py:1156-1163`):

```
            elif t == "shop_ask":
                if msg.get("act") != "Look":
                    log(f"  unsupported shop action: {msg.get('act')!r}")
                    send(c, {"type": "error", "message": "Shop transactions are not implemented locally yet."})
                send(c, {"type": "shop_state", "view": {
                    "pebbles": 0, "daily": {"streak": 0, "next": 1, "day": 1,
                                             "ready": False, "reward": 10},
                    "products": SHOP_PRODUCTS, "said": None, "claimed": None}})
```

## 6. Unknowns

- `UNKNOWN`: what sets `client+0x6208` (server capability vs shop-state-loaded flag)
  and the meaning of `client+0x6209`. Resolve by decompiling the enclosing functions of
  the writers `0x14033011f` / `0x1402accc6` and tracing their callers.
- `UNKNOWN`: the exact `ShopAct` variants the UI sends (`Look`, `Buy`, `Daily`,
  `Sell`?) and the send site of `shop_ask`. Resolve by xref-scanning the `shop_ask`
  serde tag and decompiling the shop UI event handler.
- `UNKNOWN`: server-side privilege/gamemode/realm rules for buying, selling and
  restocking. No client check was found, but the official server may enforce its own.
- `UNKNOWN`: sell price computation and the meaning of `client+0x507`/`+0x508`
  beyond "sell/list page flags".
- `UNKNOWN`: `/shop visit super` semantics and the shop-type byte `+0x8d`
  (value 5 is skipped by the matcher).
- `UNKNOWN`: restock timing/limits; the `§7Every shop has new stock.` branch is only
  proven for the zero-shop case.

## Files touched

- Created: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\command-1207-shop.md`
  (this report).
- Scratch scripts were written only under
  `C:\Users\User\AppData\Local\Temp\opencode\shopscan\` (`shop_xref_scan.py`,
  `scan_6208.py`, `scan_calls.py`, `dump_strings.py`); no repo, binary, save or asset
  was modified.

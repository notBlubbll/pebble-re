# `/visit` in Pebble 2026121207 (multiplayer array B) - verification

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes; SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-computed in this session). The repo-root `Pebble.exe` is the older 2026121206 build and
was not used. Every VA below is for the installed 1207 image (image base `0x140000000`);
`.text` VA `0x140001000` = file `0x400`, `.rdata` VA `0x141f19000` = file `0x1f16c00`.

Method: read-only static analysis - pefile section mapping, capstone linear disassembly at
exact VA boundaries, a numpy displacement scan over the whole 32 MB `.text` for RIP-relative
xrefs, raw disp32 scans, and the repo's existing findings/`PROTOCOL.md`/`_re/server.py` for
wire context. No Binary Ninja session was started, no client or service was attached to or
restarted, and no binary, save, asset or tracked file was modified.

Prior research reused: `.opencode-findings/mirror-bypass-1207.md`,
`.opencode-findings/home-command-1207.md`, `.opencode-findings/command-inventory-1207.md`,
`.opencode-findings/command-1207-tpa.md`, `.opencode-findings/friend-system-1207.md`.

## Executive summary

- `/visit` is a real client command in 1207 (`/visible` spelling `/visit`), matched in the chat
  dispatcher at `0x14006a073`-`0x14006a086` and handled by `sub_1400dfc80` (the only caller is
  `0x14006c14d`). Syntax per help text: `/visit <friend>`.
- It is **multiplayer-only**: the dispatcher requires `client+0x3bc0 != 0` at `0x14006a08c` -
  `0x14006a093 0f8468f9ffff je 0x140069a01` - and `0x140069a01` prints
  `That command is unavailable in this session.` (`0x141f43762`, 44 bytes). With the byte zero
  the command is never parsed further, so `/visit` is rejected in any session that has not
  received the `PBFRTV.4` server message.
- The handler `sub_1400dfc80` searches the **friends list** Vec at `client+0x55c0/+0x55c8`
  (not the online roster) case-insensitively; on a miss it prints
  `Use /visit with a name from your friends list.` (`0x141f3c4a6`, 46 bytes).
- After a friend match it checks "already in that Home" (`0x141f3c460`), the busy/action state
  fields, then calls `sub_1400e00b0`. That join function requires `client+0x3bc0 == 1`
  (`0x1400e00bd`) and, on success, builds a realm key from the friend record and calls the
  realm-join routine `sub_14029be80` (`0x1400e017e`). On failure the handler prints
  `Finish the current action before visiting.` (`0x141f3c47c`, 42 bytes).
- The message at file `0x1f3a002` (VA `0x141f3c402`) is printed by the **`/tpa`** handler, not
  by `/visit`; `/visit` has its own two messages above. The `/visit` help line
  (`0x141f4390a`) is shown only when `client+0x3bc0 != 0`.
- The local emulator advertises `welcome.mirror` = `SERVER_MIRROR` (default true,
  `_re/server.py:66`, sent at `_re/server.py:1006`), but that Welcome bool is not wired to
  `client+0x3bc0` (existing mirror-bypass result, re-confirmed as the premise here); so a
  vanilla local session still gets "That command is unavailable in this session." for `/visit`
  unless the server also emits the `PBFRTV.4` packet.

## 1. Existence and syntax

- Command name in multiplayer array B: `/visit` is the first name of the concatenated blob at
  VA `0x142218418` (file `0x2216018`), length 6. Existing inventory:
  `command-inventory-1207.md:138` - "`/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`".
- The completion-list builder copies that exact slice:
  `0x14118d036 488d05dbb30801 lea rax, [rip + 0x108b3db] -> 0x142218418` /
  `0x14118d044 48c783d800000006000000 mov qword [rbx+0xd8], 6`, guarded by
  `0x14118d01e 80bf4035000000 cmp byte [rdi+0x3540], 0`. Existing note:
  `command-1207-tpa.md:66` - "`/visit` only if `[client+0x3540] != 0` (`0x14118d01e 80bf4035000000 cmp byte ptr [rdi + 0x3540], 0`);".
- Dispatcher match (the only `b"/vis"` byte sequence in `.text`):
  `0x14006a073 b82f766973 mov eax, 0x7369762f` ("/vis") /
  `0x14006a078 3307 xor eax, dword [rdi]` /
  `0x14006a07a 0fb74f04 movzx ecx, word [rdi+4]` /
  `0x14006a07e 81f169740000 xor ecx, 0x7469` ("it") /
  `0x14006a084 09c1 or ecx, eax` /
  `0x14006a086 0f8575f9ffff jne 0x140069a01`.
- Syntax text: `/visit <friend> opens their Home even when they're offline.` at
  `0x141f4390a` (file `0x1f4150a`), printed with length `0x3b` at `0x1400698ee`, inside the
  multiplayer help blob that also holds `/tpa <player>` and `Magic Mirror: /home`. Existing:
  `mirror-bypass-1207.md:184` - "`/visit <friend> opens their Home even when they're offline.`".
- No other `/visit` code path exists: the only `"/vis"` immediate is `0x14006a074` and the only
  caller of the handler is `0x14006c14d` (verified by a full `E8 rel32` scan + pdata alignment).

## 2. Local-vs-multiplayer routing

- The client intercepts `/visit` as a chat command; it is never forwarded as chat text. The
  dispatcher arm parses the argument and calls the local handler:

```
0x14006a08c  80bec03b000000  cmp byte ptr [rsi + 0x3bc0], 0
0x14006a093  0f8468f9ffff    je 0x140069a01
0x14006a099  488d8c24c0010000 lea rcx, [rsp + 0x1c0]
0x14006a0a1  e8aabdfbff      call 0x140025e50
0x14006a0a6  4885c0          test rax, rax
0x14006a0a9  0f8496200000    je 0x14006c145
0x14006a0af  4889c3          mov rbx, rax
0x14006a0b2  4889d7          mov rdi, rdx
0x14006a0b5  488d8c24c0010000 lea rcx, [rsp + 0x1c0]
0x14006a0bd  e88ebdffff      call 0x140025e50
0x14006a0c2  31d2            xor edx, edx
0x14006a0c4  4885c0          test rax, rax
0x14006a0c7  480f44d3        cmove rdx, rbx
0x14006a0cb  e977200000      jmp 0x14006c147
...
0x14006c145  31d2            xor edx, edx
0x14006c147  4889f1          mov rcx, rsi
0x14006c14a  4989f8          mov r8, rdi
0x14006c14d  e82e3b0700      call 0x1400dfc80
```

- Gate-failure target (shared "not available" branch):
  `0x140069a01 488d155a9ded01 lea rdx, [rip + 0x1ed9d5a] -> 0x141f43762` /
  `0x140069a08 41b82c000000 mov r8d, 0x2c` /
  `0x140069a11 e85a2c1b00 call 0x14021c670` -> prints
  `That command is unavailable in this session.` (44 bytes).
- Consequences:
  - Singleplayer / any session without `PBFRTV.4`: `client+0x3bc0 == 0` -> the message above.
    No separate local `/visit` implementation exists.
  - Multiplayer with the capability byte: the argument is parsed and `sub_1400dfc80` runs.
- `client+0x3540` (completion-list gate) has only two raw disp32 references in `.text`:
  `0x14118d020` (`cmp byte [rdi+0x3540], 0`, read) and `0x140293d07`
  (`mov rax, qword [r13+0x3540]`, read). No direct writer was found, so its meaning is
  **UNKNOWN** (it is not proven to be a "connected" flag).

## 3. Gates (branch addresses)

### 3.1 Dispatcher gate (mirror capability byte)

```
0x14006a08c  80bec03b000000  cmp byte ptr [rsi + 0x3bc0], 0
0x14006a093  0f8468f9ffff    je 0x140069a01
```

`+0x3bc0` is the server-granted mirror capability byte; its only writer in `.text` is
`0x1402acc66 mov byte [rax+0x3bc0], 1` in the `PBFRTV.4` arm (`0x5042465254560004`), reached
from `0x1402a8dae je 0x1402acc61`. This re-confirms `mirror-bypass-1207.md:126` -
"| `0x14006a08c` | `cmp byte [rsi+0x3bc0], 0` | read (`/visit` command) |" - and extends it
with the exact branch bytes.

### 3.2 Friends-list gate in the handler `sub_1400dfc80`

```
0x1400dfc8e  4885d2          test rdx, rdx
0x1400dfc91  0f847c010000    je 0x1400dfe13
0x1400dfc97  488b86c8550000  mov rax, qword ptr [rsi + 0x55c8]
0x1400dfc9e  4885c0          test rax, rax
0x1400dfca1  0f846c010000    je 0x1400dfe13
```

- `rdx` = typed name pointer, `r8` = name length (stored: `0x1400dfca7 4c89c3 mov rbx, r8` /
  `0x1400dfcaa 4989d6 mov r14, rdx`).
- `client+0x55c0` = friends Vec data pointer, `client+0x55c8` = its length (0x50-byte entries).
  The loop compares `entry+0x48` (name len) with `rbx` and `entry+0x40` (name ptr) with the
  typed name case-insensitively (`0x1400dfcf1 e82a34f2ff call 0x140003120`).
- Miss (empty list, no name, or no argument) -> `0x1400dfe13`:
  `0x1400dfe13 488d158cc6e501 lea rdx, [rip + 0x1e5c68c] -> 0x141f3c4a6` /
  `0x1400dfe1a 41b82e000000 mov r8d, 0x2e` / `0x1400dfe23 e848c81300 call 0x14021c670`.
- The friends Vec is written inside the server-message megafunction:
  `0x1402a58a9 4889b0c8550000 mov qword [rax+0x55c8], rsi` (after filling an entry),
  initialised empty by `0x1411a2ea8 48c786c055000001000000 mov qword [rsi+0x55c0], 1` /
  `0x1411a2eb3 48c786c855000000000000 mov qword [rsi+0x55c8], 0`. Which exact message arm
  fills it was not re-traced; `friend-system-1207.md` ties the list to `friends` /
  `friends_page` (`friend-system-1207.md:287` - "| `friends {players}` | runtime-corroborated, FIELDS not recovered |").

### 3.3 "Already in that Home" check

```
0x1400dfd86  4883bec83b000000 cmp qword ptr [rsi + 0x3bc8], 0
0x1400dfd8e  7523             jne 0x1400dfdb3
0x1400dfd90  4c39b6e03b0000   cmp qword ptr [rsi + 0x3be0], r14
0x1400dfd97  751a             jne 0x1400dfdb3
0x1400dfd99  488b8ed83b0000   mov rcx, qword ptr [rsi + 0x3bd8]
0x1400dfda0  4889da           mov rdx, rbx
0x1400dfda3  4d89f0           mov r8, r14
0x1400dfda6  e8adefd901       call 0x141e7ed58
0x1400dfdab  85c0             test eax, eax
0x1400dfdad  0f84a3000000     je 0x1400dfe56
```

`0x3bc8/0x3be0/0x3bd8` is the current realm-key Option (discriminant / key length / key
pointer). On an exact match with the friend record's identity string it prints
`You're already in that Home.` (`0x141f3c460`, 28 bytes, at `0x1400dfe56`).

### 3.4 Busy/action-state gate and join gate

```
0x1400dfdb3  83bea03c0000ff   cmp dword ptr [rsi + 0x3ca0], -1
0x1400dfdba  7540             jne 0x1400dfdfc
0x1400dfdbc  488b86803c0000   mov rax, qword ptr [rsi + 0x3c80]
0x1400dfdc3  83f8ff           cmp eax, -1
0x1400dfdc6  7534             jne 0x1400dfdfc
0x1400dfdc8  488b86c03c0000   mov rax, qword ptr [rsi + 0x3cc0]
0x1400dfdcf  83f8ff           cmp eax, -1
0x1400dfdd2  7528             jne 0x1400dfdfc
0x1400dfdd4  83bec84c0000ff   cmp dword ptr [rsi + 0x4cc8], -1
0x1400dfddb  751f             jne 0x1400dfdfc
0x1400dfddd  80bee2e6000000   cmp byte ptr [rsi + 0xe6e2], 0
0x1400dfde4  7516             jne 0x1400dfdfc
0x1400dfde6  4889f1           mov rcx, rsi
0x1400dfde9  4889da           mov rdx, rbx
0x1400dfdec  4d89f0           mov r8, r14
0x1400dfdef  e8bc020000       call 0x1400e00b0
0x1400dfdf4  84c0             test al, al
0x1400dfdf6  0f8591000000     jne 0x1400dfe8d
0x1400dfdfc  488d1579c6e501   lea rdx, [rip + 0x1e5c679] -> 0x141f3c47c
0x1400dfe03  41b82a000000     mov r8d, 0x2a
0x1400dfe0c  e85fc81300       call 0x14021c670
```

Join function `sub_1400e00b0` (the second mirror-capability gate):

```
0x1400e00bd  80b9c03b000001  cmp byte ptr [rcx + 0x3bc0], 1
0x1400e00c4  7522            jne 0x1400e00e8
...
0x1400e017e  e8fdbc1b00      call 0x14029be80
```

`0x1400e00e8 31c0 xor eax,eax ... ret` returns false for any value other than 1. In practice
`PBFRTV.4` writes 1, so dispatcher (`!= 0`) and join (`== 1`) agree.

Summary of the gate chain: dispatcher `0x3bc0 != 0` -> friends-list membership -> not already in
that Home -> action state clear -> join `0x3bc0 == 1`.

## 4. Messages (VA / file offset / length / branch)

| text | VA | file off | len | printed at |
|---|---|---|---|---|
| `That command is unavailable in this session.` | `0x141f43762` | `0x1f40762` | `0x2c` (44) | `0x140069a11` |
| `Use /visit with a name from your friends list.` | `0x141f3c4a6` | `0x1f3a0a6` | `0x2e` (46) | `0x1400dfe23` |
| `You're already in that Home.` | `0x141f3c460` | `0x1f3a060` | `0x1c` (28) | `0x1400dfe66` |
| `Finish the current action before visiting.` | `0x141f3c47c` | `0x1f3a07c` | `0x2a` (42) | `0x1400dfe0c` |
| `That friend is offline. Use /visit <friend> to enter their Home.` | `0x141f3c402` | `0x1f3a002` | `0x40` (64) | `0x1400dfbab` (**`/tpa`** handler) |
| `/visit <friend> opens their Home even when they're offline.` | `0x141f4390a` | `0x1f4150a` | `0x3b` (59) | `0x1400698ee` (help, only if `0x3bc0 != 0`) |

The task's `0x1f3a002` / `0x1f3a0a6` are **file offsets**, not VAs; the VAs are
`0x141f3c402` / `0x141f3c4a6`. Existing convention:
`command-inventory-1207.md:13` - "Addresses are `file offset / VA` for the 1207 image."
The `.rdata` skew is explained in `command-1207-tpa.md:11` -
"In this build `.rdata`'s raw file offset is `0x2400` below its RVA, so \"file 0x1f39fa2\" and \"VA 0x141f3c3a2\" are the same byte."

Verbatim region (file `0x1f3a390`): `...Teleport requests need a Magic Mirror on this server.Use /tpa with the name of an online player.That friend is offline. Use /visit <friend> to enter their Home.\x19Teleport request sent to \xc0\x01.\x00You're already in that Home.Finish the current action before visiting.Use /visit with a name fro...`

## 5. Observable effects

- With `0x3bc0 == 0`: only the chat line `That command is unavailable in this session.`; no
  argument parsing, no network traffic.
- With `0x3bc0 != 0` and no friend match: only
  `Use /visit with a name from your friends list.`
- With a friend match and a clear action state: `sub_1400e00b0` builds a realm key
  (`[rsp+0x20] = 0` tag, then a cloned string from the friend record, via `0x141e5de00`) and
  calls `sub_14029be80` (`0x1400e017e`), the realm-join routine also used by `/home`
  (`home-command-1207.md:48` - "`sub_1402c1c80` itself reads the current/home realm key and calls `sub_14029be80` (join realm);").
  On success the client updates the realm-key Option at `client+0x3b88` and prints nothing;
  on rejection it prints `Finish the current action before visiting.`
- `sub_14029be80` itself checks `client+0x3791`, `+0x3793`, the current realm key
  (`0x3bc8/0x3bd8/0x3be0`), `0x3cc0`, `0x3c80`, `0x16a8 == 2` and `0x3ca0` before proceeding
  (e.g. `0x14029be8a 80b99137000000 cmp byte [rcx+0x3791], 0` /
  `0x14029be91 0f85ab000000 jne 0x14029bf42`).

## 6. Confirmations / corrections / extensions vs existing research

- **Confirmed:** `/visit` is in array B (`command-inventory-1207.md:138`); the help line at
  `0x141f4390a` is mirror-gated (`mirror-bypass-1207.md:184`); `/visit` reads `+0x3bc0`
  (`mirror-bypass-1207.md:126`); the join path `sub_1400e00b0` requires `+0x3bc0 == 1`
  (`mirror-bypass-1207.md:176-178` - "**`/visit` join** `sub_1400e00b0`:"); `/visit` is only
  added to the completion list when `client+0x3540 != 0` (`command-1207-tpa.md:66`).
- **Correction (address notation):** `0x1f3a002` and `0x1f3a0a6` quoted for the two messages
  are file offsets; the VAs are `0x141f3c402` and `0x141f3c4a6` (same convention as
  `command-inventory-1207.md:13`).
- **Correction (attribution):** the 64-byte `That friend is offline. Use /visit <friend> to
  enter their Home.` is emitted by the `/tpa` handler at `0x1400dfbab` (the only xref to
  `0x141f3c402` in `.text`), not by `/visit`. `/visit`'s own miss message is
  `Use /visit with a name from your friends list.` at `0x1400dfe13`. This refines
  `home-command-1207.md:210` (which lists the offline text under `/tpa`) and
  `friend-system-1207.md:137` (whose "blob 0x141f3c2e8 at +0x100" arithmetic does not land on
  the exact start `0x141f3c402`; the string start is exact from the xref and length 0x40).
- **Extended:** dispatcher match and exact branch bytes; the "unavailable in this session"
  routing; the friends-list search and its entry layout (name at `+0x40/+0x48`); the
  "already in that Home" and busy-state checks; the join routine call; the fact that the
  local server's `welcome.mirror` advertisement (`_re/server.py:66`
  `SERVER_MIRROR = os.environ.get("PEBBLE_SERVER_MIRROR", "1") == "1"`, sent at
  `_re/server.py:1006` `"home_terrain": 8, "mirror": SERVER_MIRROR})`) does not make `/visit`
  available.

## 7. Remaining unknowns

| Claim | Status | What would resolve it |
|---|---|---|
| JSON/protocol name of `PBFRTV.4` (the message that sets `+0x3bc0`) | **UNKNOWN**; tag `0x5042465254560004` and arm `0x1402acc66` are exact | map the mnemonic tag table to message names, or capture server traffic |
| `welcome.mirror` causes `PBFRTV.4` | no dataflow found; static negative only | dynamic test with `mirror:true` vs `false` |
| Meaning of `client+0x3540` (completion-list gate for `/visit`) | **UNKNOWN**; only reads found (`0x14118d020`, `0x140293d07`) | trace its bulk initialisation, or dynamic inspection |
| Friends-list entry layout beyond name `+0x40/+0x48` and identity string `+0x20` | inferred from code, not schema-verified | recover the `friends`/`friends_page` deserializer fields |
| Multi-token parsing of `/visit a b` (`sub_140025e50` called twice, `cmove rdx, rbx`) | **UNKNOWN** | decompile `sub_140025e50` or test `/visit name extra` |
| RealmKey variant built by `sub_1400e00b0` (tag 0 + friend identity string) | tag/string verified; enum name mapping (`0` vs `1` = Home) not formally proven | recover the RealmKey enum metadata or capture the join packet |
| Server accepts an offline friend's Home join (the help text promises it) | **UNKNOWN**; client-side path only was traced | real-server test/capture |
| `/visit` availability in the private test realm or other session types | **UNKNOWN**; depends on whether `PBFRTV.4` was received | dynamic test |

No credentials, tokens, account files or private player progress were read or reproduced for this report.

# `/tpa` in Pebble 2026121207 (multiplayer array A) - verification

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes; SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`, re-computed in this session).
The repo-root `Pebble.exe` is the older 2026121206 build and was only used for a string-offset cross-check.
Every VA below is for the installed 1207 image (image base `0x140000000`).

Method: read-only static analysis - pefile section mapping, capstone disassembly, raw string/offset scans of
the installed image, plus the repo's `PROTOCOL.md` and `_re/server.py` for wire context. No Binary Ninja session
was started, no client/service was attached to or restarted, and no binary, save, asset or tracked file was
modified. In this build `.rdata`'s raw file offset is `0x2400` below its RVA, so "file 0x1f39fa2" and
"VA 0x141f3c3a2" are the same byte.

Prior research reused: `.opencode-findings/mirror-bypass-1207.md`, `.opencode-findings/home-command-1207.md`,
`.opencode-findings/command-inventory-1207.md`.

## Executive summary

`/tpa` is a real client command in 1207 and it is handled entirely client-side: the chat dispatcher matches
`"/tpa"` and calls the handler `sub_1400df810`, which resolves the target name against the online roster (and,
only with the mirror capability byte set, the friends list), then `sub_1400dfee0` serialises a
`teleport_request` and sends it over the server connection. The handler is gated twice by the same condition:
`client+0x3bc0 != 0` (server-granted mirror capability) **or** inventory item id `0x1f4` (inferred
`magic_mirror`). The only writer of `+0x3bc0` in the whole 1207 `.text` is `0x1402acc66`, inside the
server-message arm for the 6-byte tag `0x5042465254560004` (`PBFRTV` v4); `welcome.mirror` does not feed it.
The mirror-error string the task quoted at `0x1f39fa2` is at file offset `0x1f39fa2` = VA `0x141f3c3a2` - the
existing mirror-bypass report's VA is correct, and the two notations differ only by the `.rdata` raw-offset skew.
`/tpa` is in multiplayer command array A; the command-list builder appends it unconditionally, while `/visit`
is appended only when `client+0x3540 != 0`.

## 1. Existence and syntax

- Dispatcher match and call (only direct caller of the handler found by an `E8 rel32` scan):

```
0x140069527  813f2f747061          cmp dword ptr [rdi], 0x6170742f      ; "/tpa"
0x14006952d  0f85ce040000          jne 0x140069a01
0x140069533  488d8c24c0010000      lea rcx, [rsp + 0x1c0]
0x14006953b  e810c9fbff            call 0x140025e50
0x140069540  4989d0                mov r8, rdx
0x140069543  4889f1                mov rcx, rsi
0x140069546  4889c2                mov rdx, rax
0x140069549  e8c2620700            call 0x1400df810
```

- Syntax string `/tpa <player>` at VA `0x141f438f0` (file `0x1f414f0`), inside the multiplayer help blob:
  `| /auction || /friends || /list/realm [name] || /tpa <player> || /tpaccept`.
- Multiplayer command array A: names concatenated at VA `0x1422182f0` (`/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`),
  `(ptr,len)` descriptor table at VA `0x142218348` (file `0x2215f48`), 13 entries of 16 bytes. `/tpa` is index 8:
  entry at VA `0x1422183c8` = `{ ptr 0x14221831f, len 4 }` (`/tpa`).
- Achievement catalogue label `Sent a /tpa` (id `tpa_sent`) at VA `0x142217088`:
  `{ id: 'tpa_sent', group: 'later', label: 'Sent a /tpa' }`.
- Companion command `/tpaccept` is also in array A; its dispatcher arm is `0x140069845` ->
  `call 0x1402c96b0` at `0x140069866`.

## 2. Local-vs-multiplayer routing

- **The client intercepts `/tpa`; it is not forwarded as chat text.** The dispatcher calls the local handler
  (above) and the arm ends at the dispatch epilogue (`jmp 0x14006c6db` at `0x14006954e`).
- The handler only produces a protocol message: `sub_1400dfee0` sends through `client+0x680` (the connection
  object) at `0x1400dffa0` `call 0x1411a1a70`; if the send returns false the request is not queued and no
  "sent" feedback is printed (`0x1400dfa5a 84c0 test al, al` / `0x1400dfa5c 0f8481000000 je 0x1400dfae3`).
- **Array A is a command-name source, not a dispatcher.** The builder `sub_14118cfc0` (called from
  `0x14018c5b4` and `0x14018caf8`, chat-command completion code) copies all 13 array-A names unconditionally,
  then appends more names by capability:
  - `/visit` only if `[client+0x3540] != 0` (`0x14118d01e 80bf4035000000 cmp byte ptr [rdi + 0x3540], 0`);
  - `/tp`, `/gamemode`, `/op`, `/deop` if `[client+0x5848] != 0` (`0x14118d05d 80bf4858000000 cmp byte ptr [rdi + 0x5848], 0`);
  - `/kick`, `/ban`, `/unban` additionally if `[client+0x5848] == 1` and `[client+0x584a] == 1`;
  - more names if `[client+0x31f8] == 1`.
  `/tpa` itself is in the unconditional 13.
- **Routing nuance (not fully resolved):** the classifier `sub_1411e3780` (called from the dispatcher at
  `0x1400693e6`) is a leaf matcher over the command token. For `"/tpa"` (len 4) its jump table selects the arm
  `0x1411e37d9 81392f747061 cmp dword ptr [rcx], 0x6170742f` / `0x1411e37df 0f8465040000 je 0x1411e3c4a`,
  and `0x1411e3c4a 31c0 xor eax, eax` returns 0. In the dispatcher, `0x1400693f2 0f8480000000 je 0x140069478`
  sends that 0 result to a block that prints the 98-byte string at `0x141f439e3`:
  `That command is unavailable in the connected test realm. /test returns you to your previous realm.`
  The exact session-state condition under which this block runs (and thus whether it only affects the private
  test realm) was **not** fully traced - see section 7.

## 3. Gates (branch addresses)

### 3.1 `/tpa` handler `sub_1400df810` - mirror gate

```
0x1400df829  80b9c03b000000  cmp byte ptr [rcx + 0x3bc0], 0
0x1400df830  7518            jne 0x1400df84a
0x1400df832  488d8e506d0000  lea rcx, [rsi + 0x6d50]
0x1400df839  66baf401        mov dx, 0x1f4
0x1400df83d  e8ced4f900      call 0x14107cd10
0x1400df842  85c0            test eax, eax
0x1400df844  0f8476010000    je 0x1400df9c0
```

`0x14107cd10(client+0x6d50, 0x1f4)` counts inventory stacks of item `0x1f4`. Failure jumps to the mirror
message at `0x1400df9c0`.

### 3.2 Queue helper `sub_1400dfee0` - same gate

```
0x1400dff0b  80b9c03b000000  cmp byte ptr [rcx + 0x3bc0], 0
0x1400dff12  7518            jne 0x1400dff2c
0x1400dff14  488d8f506d0000  lea rcx, [rdi + 0x6d50]
0x1400dff1b  66baf401        mov dx, 0x1f4
0x1400dff1f  e8eccdf900      call 0x14107cd10
0x1400dff24  85c0            test eax, eax
0x1400dff26  0f84e7000000    je 0x1400e0013
```

`0x1400e0013 31c0 xor eax, eax` returns failure.

### 3.3 Friends-list gate in the handler

```
0x1400df952  80bec03b000000  cmp byte ptr [rsi + 0x3bc0], 0
0x1400df959  0f845b020000    je 0x1400dfbba
```

`0x3bc0 == 0` skips the friends collection at `client+0x55c0/+0x55c8` and prints the "online player"
message. The online roster searched first is at `client+0x55a8/+0x55b0`; name comparison is
case-insensitive (`0x1400df8a1 call 0x140003120`).

### 3.4 What `+0x3bc0` is and its only writer

`0x5042465254560004` is the 6-byte mnemonic `PBFRTV` plus u16 version 4:

```
0x1402a8d8e  48b90300565452464250  movabs rcx, 0x5042465254560003
0x1402a8d98  4839c8                cmp rax, rcx
0x1402a8d9b  0f8e11170000          jle 0x1402aa4b2
0x1402a8da1  48b90400565452464250  movabs rcx, 0x5042465254560004
0x1402a8dab  4839c8                cmp rax, rcx
0x1402a8dae  0f84ad3e0000          je 0x1402acc61
...
0x1402acc61  488b442470            mov rax, qword ptr [rsp + 0x70]
0x1402acc66  c680c03b000001        mov byte ptr [rax + 0x3bc0], 1
0x1402acc6d  e94ca3ffff            jmp 0x1402a6fbe
```

An exhaustive `.text` scan for the displacement bytes `c0 3b 00 00` returns 14 hits; the only write is
`0x1402acc66`. Reads are `0x1400698e5` (help), `0x14006a08c` (`/visit`), `0x1400df82b`, `0x1400df954`,
`0x1400dff0d`, `0x1400e00bf` (`/visit` join, `cmp ...,1`), `0x1402c5460`, `0x1402c83ea`, `0x141cfac72`;
stack-slot false positives are `0x14029082b` and `0x14029126e`. No instruction writes `+0x3bc0` from the
Welcome payload, confirming `welcome.mirror` is not the `/tpa` bypass flag.

Polarity: `+0x3bc0 == 0` -> item `0x1f4` required; `+0x3bc0 != 0` -> item check bypassed and friends list
searched. `PBFRTV` writes `1`.

## 4. Messages (VA / file offset / length / branch)

| text | VA | file off | len | printed at |
|---|---|---|---|---|
| `Teleport requests need a Magic Mirror on this server.` | `0x141f3c3a2` | `0x1f39fa2` | `0x35` (53) | `0x1400df9c0` |
| `Use /tpa with the name of an online player.` | `0x141f3c3d7` | `0x1f39fd7` | `0x2b` (43) | `0x1400dfbba` |
| `That friend is offline. Use /visit <friend> to enter their Home.` | `0x141f3c402` | `0x1f3a002` | `0x40` (64) | `0x1400dfbab` |
| `Teleport request sent to ` + name | `0x141f3c442` | `0x1f3a042` | formatted | `0x1400dfa7b` |
| `That command is unavailable in the connected test realm. /test returns you to your previous realm.` | `0x141f439e3` | `0x1f415e3` | `0x62` (98) | `0x140069478` |

Disassembly proof for the lengths:

```
0x1400df9c0  488d15dbc9e501  lea rdx, [rip + 0x1e5c9db]   ; 0x141f3c3a2
0x1400df9c7  41b835000000    mov r8d, 0x35
0x1400dfbba  488d1516c8e501  lea rdx, [rip + 0x1e5c816]   ; 0x141f3c3d7
0x1400dfbc1  41b82b000000    mov r8d, 0x2b
0x1400dfbab  488d1550c8e501  lea rdx, [rip + 0x1e5c850]   ; 0x141f3c402
0x1400dfbb2  41b840000000    mov r8d, 0x40
```

## 5. Observable effects

- On a match in the online roster, `sub_1400dfee0` serialises a 62-byte (`0x3e`) message containing the target
  name and sends it on the connection:

```
0x1400dff80  4889742438          mov qword ptr [rsp + 0x38], rsi
0x1400dff85  4c897c2440          mov qword ptr [rsp + 0x40], r15
0x1400dff8a  4889742448          mov qword ptr [rsp + 0x48], rsi
0x1400dff8f  48c74424303e000000  mov qword ptr [rsp + 0x30], 0x3e
0x1400dff9d  4c89f1              mov rcx, r14
0x1400dffa0  e8cb1a0c01          call 0x1411a1a70
```

- On success it also pushes a pending-request record onto the `Vec` at `client+0x3ba8` with the timestamp
  `[client+0xec54]` (`0x1400dffcb call 0x140363f50`), and the handler prints
  `Teleport request sent to <name>.` (`0x1400dfa7b`-`0x1400dfaa6`).
- Every printed chat line (success and error) sets a float field `0x41a00000` (20.0) on the newest chat entry
  (`0x1400dfaab`-`0x1400dfac5`); the exact meaning of that field was not established.
- Wire type is `teleport_request`, a client->server message. `PROTOCOL.md:459`:
  `leaving why friend_invite friend_accept friend_remove teleport_request`
  `teleport_accept pose pose_motion motion outfit watch_realms realms voice_listen`
  The local emulator consumes it at `_re/server.py:1242`:
  `elif t == "teleport_request":`
  `    request_teleport(c, state, msg.get("player"))`
  and forwards it to the target at `_re/server.py:926`:
  `send(CLIENTS[target_id], {"type": "teleport_request", "from": player_info(state)})`
  The accept side is `_re/server.py:931` `def accept_teleport(c, state, requester_id):` (wire
  `teleport_accept`, `PROTOCOL.md:460`).
- Achievement `tpa_sent` ("Sent a /tpa", VA `0x142217088`) is the client-side achievement label tied to this
  action.

## 6. Confirmations / corrections against existing research

- **Confirmed:** handler and queue-helper branch bytes at `0x1400df829`, `0x1400df844`, `0x1400df952`,
  `0x1400dff0b`, `0x1400dff26`; sole `+0x3bc0` writer at `0x1402acc66` in the `PBFRTV` arm; mirror message
  text and 53-byte length; `welcome.mirror` not wired to `+0x3bc0`.
- **Address notation correction:** the task quoted `0x1f39fa2` for the mirror message. That is the **file
  offset**; the VA is `0x141f3c3a2` (RVA `0x1f3c3a2`). Both refer to the same byte. The mirror-bypass report's
  `0x141f3c3a2` is correct.
- **Precision:** the friend-offline message is at `0x141f3c402` (length 64), not at `0x141f3c443`
  (that region holds `You're already in that Home`).
- **Extended:** array-A descriptor table location and the fact that `/tpa` is appended unconditionally while
  `/visit` is gated by `client+0x3540`; the achievement label; the 62-byte send and the pending `Vec` at
  `client+0x3ba8`; the `/tpa` arm of classifier `0x1411e3780` returning 0.

## 7. Remaining unknowns

| Claim | Status | What would resolve it |
|---|---|---|
| JSON/protocol name of the `PBFRTV` message that sets `+0x3bc0` | **UNKNOWN**; tag constant `0x5042465254560004` and arm are exact | map the mnemonic tag table to message names, or capture server traffic |
| `0x1f4` is `magic_mirror` | inferred (high); the binary contains `magic_mirror`/`Magic Mirror` at `0x142204be3`/`0x142204bef` and `Magic Mirror: /home` at `0x141f4397a`, but the id registry order was not recovered | recover the item registry array or observe the count with a known item |
| Exact dispatcher path for `/tpa` in a normal session vs the test-realm notice block | **partially UNKNOWN**; classifier returns 0 for `/tpa` and that branch reaches `0x140069478`, but the state guard was not fully traced | dynamic test or full decompilation of `0x1400685e0` |
| Server-side handling of `teleport_request` / `teleport_accept` on the real server | **UNKNOWN** for the official server; the local emulator's behaviour is in `_re/server.py:910-949` | packet capture or official server documentation |
| Meaning of the 20.0 float written to the chat entry | **UNKNOWN** | decompile the chat UI consumer of that field |
| Behaviour when not connected (singleplayer) | inferred: send fails, helper returns 0, no "sent" message; not runtime-tested | dynamic test |

No credentials, tokens, account files or private player progress were read or reproduced for this report.

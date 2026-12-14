# `/tpaccept` - Pebble build 2026121207 (multiplayer array A)

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The `Pebble.exe` in the repo root is the older 2026121206 build; every address below is for the
installed 1207 image.

Method: read-only static analysis with my own tools - PE section parsing (`pefile`), raw byte
search, and capstone linear disassembly against the exact 1207 file. No Binary Ninja analysis was
started, no client/server was attached to or restarted, and no binary, save, account or tracked
file was modified. Binary evidence is cited as `VA` plus the verbatim instruction bytes; the
surrounding text (`; ...`) is my annotation.

## Executive summary

- `/tpaccept` exists in 1207 as one of the 23 names in multiplayer command array A
  (`0x1422183d8 -> (0x142218323, 9)`), but it is **not** in the 78-entry built-in help table.
  Its only user-facing text is the merged multiplayer help blurb `... /tpa <player> · /tpaccept`
  followed immediately by the `/visit` line; no argument syntax is documented.
- It is handled **locally** by the client's chat-command dispatcher `sub_1400685e0`: the exact
  9-byte token `/tpaccept` is compared at `0x140069845` and dispatched to `sub_1402c96b0` at
  `0x140069866`. The handler then constructs and sends one outgoing multiplayer message.
- The handler's only command-specific gate is a **pending-request field**: it returns
  immediately when `dword [client+0x3b38] == -1`. There is **no mirror gate, no operator/owner
  gate (`+0x3790`), no gamemode check and no realm-key check inside `/tpaccept`**. The generic
  network send routine it calls has session-state checks (see §3).
- On success it sends a message with internal discriminant `0x3f` carrying one string field,
  resets `[client+0x3b38]` to `-1`, and appends a chat notice built around the rodata fragment
  `accepted`. The **wire tag of the outgoing message is UNKNOWN statically**; the local
  emulator expects `teleport_accept` (`_re/server.py:1244-1245`), which is supporting runtime
  evidence only.
- The Magic Mirror messages (`Teleport requests need a Magic Mirror on this server.`,
  `Use /tpa with the name of an online player.`, `That friend is offline. Use /visit <friend> to
  enter their Home.`) belong to the **`/tpa` handler `sub_1400df810`**, not to `/tpaccept`.
  I cannot attribute any mirror-gate message to `/tpaccept`.

## 1. Existence and syntax

Array A name blob (file `0x2215ef0` / VA `0x1422182f0`), verbatim ASCII run at file `0x2215f24`
(VA `0x142218324`):

> `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`

That run is also listed in `.opencode-findings/command-inventory-1207.md:136`
(`  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat``).
The `&str` descriptor table for array A begins at VA `0x142218388`; the `/tpaccept` entry is at
VA `0x1422183d8`:

> `entry 0x1422183d8: ptr=0x142218323 len=9 b'/tpaccept'`

Array B's table starts right after it at `0x142218418` (`/visit/tp/gamemode/...`).

- `/tpaccept` is **absent from the 78-entry help descriptor table** documented in
  `.opencode-findings/command-inventory-1207.md:40-124` (the table entry list contains no
  `/tpaccept`; its multiplayer commands are only `/friend`, `/auction`, `/shop`, `/leaderboard`,
  `/say`, `/clearchat`). So it is a multiplayer-layer command without a local help-table entry.
- The only UI text is the merged help blob at `0x141f43902` (file `0x1f41502`):
  > `tpaccept/visit <friend> opens their Home even when they're offline.`

  i.e. the preceding line ends in `... · /tpaccept` and the next help line starts `/visit ...`.
  No arguments are shown for `/tpaccept`.
- Dispatch is keyed on the **exact 9-byte token**. The length jump table at `0x141f1ba10`
  (loaded at `0x14006944d`: `488d0dbc25eb01  lea rcx, [rip + 0x1eb25bc]`) has entry 7
  (`len 9`) resolving to `0x14006980d`, the block containing the `/tpaccept` comparison.
  Therefore `/tpaccept <something>` has a different length and is routed elsewhere
  (`idx 11` for length 13 -> `0x140069a0d` block). **UNKNOWN:** what the longer forms do; they
  were not analysed here.

## 2. Dispatch and local-vs-multiplayer routing

`sub_1400685e0` (`0x1400685e0`-`0x140073d0d`) is the chat dispatcher; it is the same function
identified as the chat-command dispatcher in `.opencode-findings/home-command-1207.md:33`
(`Chat dispatcher function, Pebble.exe+0x1400685e0.`). `docs/CHAT_RESEARCH.md:20-21` notes
(`The tested client intercepted slash commands locally; server-side /global, /world and`)
(`/friends are not established workarounds for that client.`).

The `/tpaccept` arm, verbatim (VA `0x140069845`, file `0x68c45`):

```
0x140069845  48b82f74706163636570     movabs rax, 0x706563636170742f   ; '/tpaccep'
0x14006984f  483307                 xor rax, qword ptr [rdi]
0x140069852  0fb64f08               movzx ecx, byte ptr [rdi + 8]
0x140069856  4883f174               xor rcx, 0x74                    ; 't'
0x14006985a  4809c1                 or rcx, rax
0x14006985d  0f859e010000           jne 0x140069a01                  ; fallback: 'unavailable' text
0x140069863  4889f1                 mov rcx, rsi                    ; client state
0x140069866  e845fe2500             call 0x1402c96b0                 ; /tpaccept handler
0x14006986b  e96b2e0000             jmp 0x14006c6db                  ; dispatcher end
```

So the command is parsed by the client, and the multiplayer interaction (building the outgoing
message) happens **inside the local handler**. It does not go through `/tpa`'s roster/queue path
(`sub_1400df810` / `sub_1400dfee0`).

A second block of the same dispatcher consults a command classifier `sub_1411e3780`
(`0x1400693e6`):

```
0x1400693e6  e895a31701             call 0x1411e3780
0x1400693eb  84c0                   test al, al
0x1400693f2  0f8480000000           je 0x140069478
```

The classifier contains a `/tpaccept` case (VA `0x1411e38ac`):

```
0x1411e38ac  48b82f74706163636570   movabs rax, 0x706563636170742f
0x1411e38b6  483301                 xor rax, qword ptr [rcx]
0x1411e38b9  0fb64908               movzx ecx, byte ptr [rcx + 8]
0x1411e38bd  4883f174               xor rcx, 0x74
0x1411e38c1  4809c1                 or rcx, rax
0x1411e38c4  0f95c0                 setne al                       ; 0 for exact '/tpaccept'
0x1411e38c7  c3                     ret
```

Result `0` routes to `0x140069478`, which prints the 98-byte message at `0x141f439e3`:

```
0x140069478  488d1564a5ed01         lea rdx, [rip + 0x1eda564]      ; -> 0x141f439e3
0x14006947f  41b862000000           mov r8d, 0x62                   ; 98 bytes
0x140069488  e8e3311b00             call 0x14021c670               ; append chat text
```

> `That command is unavailable in the connected test realm. /test returns you to your previous realm.`

**Reachability caveat (UNKNOWN):** the exact `/tpaccept` token is already routed by the length-9
jump table to `0x14006980d` (§1), so this classifier block may never receive it. I could not
prove statically which entry path feeds `0x1400693dd`. What is proven is the code facts: if the
classifier is called with `/tpaccept`, it returns 0, and result 0 prints the test-realm message.
The message names the test realm; the dispatcher contains no `+0x3790` check on this path (its
only `+0x3790` read is the `/help` owner-line display at `0x140069999`), so the session condition
under which the block runs is not established here.

## 3. Handler gates and branch addresses

Handler `sub_1402c96b0` (`0x1402c96b0`-`0x1402c997c`), first gate:

```
0x1402c96be  83b9383b0000ff         cmp dword ptr [rcx + 0x3b38], -1
0x1402c96c5  0f843f020000           je 0x1402c990a                  ; nothing pending -> return
```

- `client+0x3b38` is a dword discriminant (`-1` = none, `0`, `1`, ...). This is the only
  command-specific gate. There is no read of `+0x3790` (owner/test), `+0x3bc0` (mirror
  capability), `+0x3bc8` (current realm key) or a gamemode field anywhere in the handler.
  Corroboration for `+0x3bc0`: the exhaustive aligned-access list in
  `.opencode-findings/mirror-bypass-1207.md:125-138` contains no address in
  `0x1402c96b0`-`0x1402c997c` (e.g. `| `0x1400df82b` | `cmp byte [rcx+0x3bc0], 0` | read (`/tpa`) |`).
- After the gate it clones three string fields from the pending record
  (`0x3b40`, `0x3b58`, `0x3b70`; each is a 24-byte Rust `String`) at `0x1402c96e0`
  (`call 0x141e5de00`) and `0x1402c96f4`.
- It then calls the generic send routine `0x1411a1a70` at `0x1402c97ec` (see §4). That routine's
  own session gates are at `0x1411a1a79` onward:

```
0x1411a1a79  83b9c0330000ff         cmp dword ptr [rcx + 0x33c0], -1
0x1411a1a80  7509                   jne 0x1411a1a8b                  ; cleanup + return false
0x1411a1a82  80b9965b000000         cmp byte ptr [rcx + 0x5b96], 0
0x1411a1a89  7414                   je 0x1411a1a9f                   ; continue
0x1411a1a8b  4889d1                 mov rcx, rdx
0x1411a1a8e  e8cd65f7ff             call 0x141118060                  ; variant cleanup (dealloc)
0x1411a1a93  31c0                   xor eax, eax
...
0x1411a1a9f  4883b90831000000       cmp qword ptr [rcx + 0x3108], 0
0x1411a1ac5  83b94833000002         cmp dword ptr [rcx + 0x3348], 2
0x1411a1ad8  80b94958000000         cmp byte ptr [rcx + 0x5849], 0
```

  These are connection/session-state checks (`0x33c0`, `0x5b96`, `0x3108`, `0x3348`, `0x3360`,
  `0x5849`); their exact meanings are not established. They are not privilege or mirror gates.
- The handler has other callers besides the dispatcher: `0x14004296f` and `0x1402c5bfe`
  (E8-target scan). What invokes it there was not traced.

## 4. Observable effects

1. **Outgoing message.** The message is built on the stack and sent:

```
0x1402c97d8  48c78424d00000003f000000  mov qword ptr [rsp + 0xd0], 0x3f    ; internal discriminant
0x1402c97e4  488d9424d0000000          lea rdx, [rsp + 0xd0]
0x1402c97ec  e87f82ed00                call 0x1411a1a70                   ; send(client+0x680, msg)
```

   The payload is one string: the field cloned from `client+0x3b70` (copied to `[rsp+0xd8]` at
   `0x1402c97cb-0x1402c97d0`). The same internal discriminant `0x3f` is set for the accept message;
   the `/tpa` queue helper uses `0x3e` at `0x1400dff8f`
   (`48c74424303e000000  mov qword ptr [rsp + 0x30], 0x3e`), so `0x3e`/`0x3f` are a request/accept
   pair in an internal outgoing enum.
2. **On send success only** (`test al, al; je 0x1402c98a9`), the pending record is cleared:

```
0x1402c985e  48c786383b0000ffffffff  mov qword ptr [rsi + 0x3b38], 0xffffffffffffffff
```

3. **Chat notice.** It appends a formatted notice with the rodata fragment `accepted`
   (`0x141f435df`, inside the merged pool `FromTo...acceptedServer restarting...`):

```
0x1402c9887  4c8d05519dc701          lea r8, [rip + 0x1c79d51]           ; -> 0x141f435df 'accepted'
0x1402c98a1  41b001                  mov r8b, 1
0x1402c98a4  e887360400              call 0x14030cf30                   ; append formatted notice
```

   The rendered wording is **UNKNOWN**: the call passes the `client+0x3b58` string and a length-8
   literal into a formatter; the neighbouring fragments (`From`, `To`, `[`, `]`, `accepted`) do not
   prove the final sentence. What is proven is that the literal `accepted` is used and the notice
   is emitted only after the send succeeds.

4. **Wire tag - UNKNOWN statically.** The accept payload's tag is not recoverable from the
   internal discriminant: the 132-entry *incoming* tag table has `tag[0x3e] = supporter_chat`
   (`0x142211199`) and `tag[0x3f] = styled_chat` (`0x1422111a7`), so the outgoing enum's
   discriminants must not be conflated with that table. `.opencode-findings/friend-system-1207.md:147`
   reports (`- `teleport_accept` at `0x14220fa6c`: **no** qword pointer anywhere. Unreferenced.`).
   The local emulator expects the client's accept as
   `_re/server.py:1244-1245` (`elif t == "teleport_accept":` / `accept_teleport(c, state, msg.get("player"))`),
   and sends requests as `_re/server.py:926`
   (`send(CLIENTS[target_id], {"type": "teleport_request", "from": player_info(state)})`).
   This corroborates `teleport_accept {player}` at runtime but is not static proof for the 1207
   client's tag.

## 5. Pending-request state (`client+0x3b38`) and its writer

The only writer of the pending field I found is `sub_1402c0f90` at the end of a large record-building
function (`0x1402c0f90`-`0x1402c1b63`):

```
0x1402c0fa2  83b9c8390000ff         cmp dword ptr [rcx + 0x39c8], -1    ; realm key present?
0x1402c0fb2  e889aef200             call 0x1411ebe40
0x1402c0fbf  4883bec855000000       cmp qword ptr [rsi + 0x55c8], 0
0x1402c0fcd  4883beb055000000       cmp qword ptr [rsi + 0x55b0], 0
...
0x1402c1849  48c786383b000001000000 mov qword ptr [rsi + 0x3b38], 1
0x1402c1874  0f2986403b0000         movaps xmmword ptr [rsi + 0x3b40], xmm0
0x1402c187b  0f298e503b0000         movaps xmmword ptr [rsi + 0x3b50], xmm1
0x1402c1890  48c786703b000004000000 mov qword ptr [rsi + 0x3b70], 4
```

So the record holds discriminant `1` plus three strings (`0x3b40`, `0x3b58`, `0x3b70`); the accept
handler sends the `0x3b70` string and formats the notice from `0x3b58`. The writer is gated on a
present realm key (`0x39c8 != -1`), the result of `0x1411ebe40` being 0, and empty collections at
`0x55c8`/`0x55b0` (the same roster/friend collections used by `/tpa` target lookup). Callers of
the writer: `0x14003898f` and `0x1402c2f74`. **UNKNOWN:** which server message or UI action reaches
it; I did not trace those callers. Consequently whether `0x3b38` is teleport-specific or shared
with another request kind (e.g. friend requests) is not established.

The field is also read/reset in `sub_1402cbfb0` (`0x1402cbfb0`-`0x1402cc80f`), a name lookup over
the `0x55a8/0x55b0` and `0x55c0/0x55c8` collections:

```
0x1402cc509  mov ebx, dword ptr [rsi + 0x3b38]
0x1402cc6aa  mov dword ptr [rsi + 0x3b38], 0xffffffff
```

This is consistent with clearing a pending request when a matching player/name disappears, but
the exact condition was not traced.

## 6. Mirror-gate messages - attribution

I can **not** attribute any mirror message to `/tpaccept`:

- `Teleport requests need a Magic Mirror on this server.` (`0x141f3c3a2`) is printed by
  `sub_1400df810` (the `/tpa` handler) on its mirror-failure branch; the branch and message are
  documented verbatim in `.opencode-findings/mirror-bypass-1207.md:77-79`
  (`The failure path prints the 53-byte string at `0x141f3c3a2`:` / `> `Teleport requests need a Magic Mirror on this server.``)
  with the check at `.opencode-findings/mirror-bypass-1207.md:68-74`
  (`0x1400df829  80 b9 c0 3b 00 00 00   cmp byte ptr [rcx + 0x3bc0], 0`).
- `Use /tpa with the name of an online player.` (`0x141f3c3d7`) and
  `That friend is offline. Use /visit <friend> to enter their Home.` (`0x141f3c402`) are also
  `/tpa`-handler strings (`.opencode-findings/mirror-bypass-1207.md:89-92`:
  ``0x3bc0 == 0` → skip the friends list and print the 43-byte string at `0x141f3c3d7`: `Use /tpa with the name of an online player.``).
- The `/tpaccept` handler has no `+0x3bc0` access (§3), and the dispatcher's only `+0x3bc0`
  reads are the `/help` mirror line (`0x1400698e5`) and `/visit` (`0x14006a08c`).

The related fragment I *can* attribute is `accepted` at `0x141f435df`, used by the accept notice
call at `0x1402c98a4` (§4).

## 7. Unknowns and what would resolve them

| Unknown | Status / how to resolve |
|---|---|
| Wire tag/fields of the accept message (disc `0x3f`) | **UNKNOWN**. Would need a dynamic capture of `/tpaccept` against a server, or finding the JSON writer for the outgoing enum. Local emulator expects `teleport_accept {player}` (`_re/server.py:1244-1245`), not static proof. |
| What creates the pending record at `0x3b38` (message/UI) | **UNKNOWN**. Trace callers `0x14003898f` and `0x1402c2f74`, or watch `0x3b38` at runtime. |
| Whether `0x3b38` is teleport-only | **UNKNOWN**. The record's three strings and shared friend-list lookups leave it open. |
| Behaviour of `/tpaccept <arg>` | **UNKNOWN**. Length-based dispatch sends it to another block (`0x140069a0d` for len 13); not analysed. |
| Exact rendered notice text | **UNKNOWN**. The `accepted` fragment is proven used; the formatter input is not fully decoded. |
| Whether the classifier/test-realm block ever receives `/tpaccept` | **UNKNOWN**. The exact token is routed to `0x14006980d` by the length-9 table; reachability of `0x1400693dd` is unresolved. |
| Privilege/gamemode/realm gating for `/tpaccept` | **None found in the handler**. The send routine's session fields are not privilege checks, but their exact meaning is unverified. |

## 8. Confidence table

| Claim | Status |
|---|---|
| `/tpaccept` is in array A, descriptor `(0x142218323, 9)` | verified (raw string + table) |
| `/tpaccept` is not in the 78-entry help table | verified (help entry list) |
| Exact 9-byte match at `0x140069845`, handler call at `0x140069866` | verified (instruction bytes) |
| Handler `sub_1402c96b0` gates on `[client+0x3b38] != -1` only | verified (full function disassembly) |
| No mirror/`0x3790`/gamemode/realm check in `/tpaccept` | verified by displacement scan + disassembly |
| Sends internal disc `0x3f` with one string, then clears pending and emits `accepted` notice | verified |
| Wire tag is `teleport_accept` | unverified (local emulator only) |
| Pending record writer/trigger | partially: writer and gates located; trigger unknown |

No credentials, tokens, account files, saves or private player data were read or reproduced for this report.

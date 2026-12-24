# Chat channels follow-up: UI state, wire fields, incoming parser, PBCHST v4 route (build 2026121207)

Target: unmodified installed client
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, sha256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
PE image base `0x140000000`). Static only: headless Binary Ninja 5.3 over that exe, PE `.pdata`
function boundaries, full linear capstone scan of `.text`, and read-only byte scans. Nothing was
patched, no client/server/proxy/captures were modified, no process was run. Capture metadata was
aggregated without reproducing any player name, id, token or message text.

This file records NEW evidence beyond `chat-channel-selection.md`, `chat-channels-deep-dive.md`
and `chat-capability-producer-1207.md`; prior facts are only restated where the new evidence
touches them.

## Executive summary

1. **Selector writes (complete `.text` scan):** the only instructions in `.text` that write the
   selector bytes are still the two stores in the chat-header click handler
   (`0x140042c46`, `0x140042c4c`). All other accesses are reads: the send branch, two display
   paths, and - new - the join/leave notice path at `0x1402a7de9`/`0x1402a7df5`.
2. **New selector read:** the join/leave notice builder computes the same
   `global = chat_everyone & !chat_friends` flag and suppresses the notice when it is true
   (`0x140b735e3 test r9b` / `0x140b735e6 jne 0x140b736c6`, which writes `None`).
3. **`channel_chat` wire fields re-verified at instruction level:** `text` (always), `global`
   (always), `look` (only when `Some`), `friends` (only when true). From the selector,
   `friends` implies `global:false` by construction.
4. **Incoming `ServerMessage` parser located:** the `type`-string matcher is
   `0x14112f6e0`-`0x141130d47`. It maps `chat -> 0x3d`, `styled_chat -> 0x3f`,
   `join_leave -> 0x41`.
5. **PBCHST v4 producer still not found, now with stronger negative evidence:** full scan of all
   202 call sites of the event enqueue function finds no construction of `PBCHST` v4; the only
   materialization of `0x5042434853540004` in the whole image is the consumer comparison at
   `0x1402a8ced`. `[app+0x6215]` remains write-once/monotonic.
6. **New capture metadata** (`session-20261213-105245.log`): the first `channel_chat` precedes
   the first `styled_chat` in that connection, and the hello carried a reconnect field. This is
   consistent with a latch set before the connection, but it is NOT proof: the proxy was
   non-transparent and injected operator/game-mode/supporter messages before the first chat.

## 1. Selector state and the events that change it

State: `A = [app+0xd7f8]` = setting `chat_everyone`, `B = [app+0xd7f9]` = setting
`chat_friends`, fields `+0xc0`/`+0xc1` of the settings struct at `[app+0xd738]` (settings
serializer `0x140cd2db0`; name/field pairs `0x140cd3332`-`0x140cd3375`).

Click handler (only writer), `0x140042c23`-`0x140042c53`:
```
0x140042c23  movzx   eax, byte ptr [rdi + 0xd7f8]
0x140042c2a  movzx   edx, byte ptr [rdi + 0xd7f9]
0x140042c31  xor     al, 1
0x140042c39  test    dl, dl
0x140042c3b  cmove   r8d, eax
0x140042c46  mov     byte ptr [rdi + 0xd7f8], dl
0x140042c4c  mov     byte ptr [rdi + 0xd7f9], r8b
0x140042c53  call    0x140cd2db0
```
The handler is gated by hit-testing and a UI byte:
```
0x140042c06  cmp     sil, 0x1
0x140042c0a  jne     0x140042c91
0x140042c15  cmp     byte ptr [rax + 0x3ea], 0x0
0x140042c1c  je      0x140042c91
```
Cycle `(A,B)`: `(0,0) -> (0,1) -> (1,0) -> (0,0)` = World -> Friends -> Global -> World.

Display index (two read sites):
```
0x140044150  movzx   eax, byte ptr [rcx + 0xd7f8]
0x140044157  cmp     byte ptr [rcx + 0xd7f9], 0x0
0x14004415e  mov     ecx, 0x2
0x140044163  cmovne  eax, ecx
```
and the same computation inline after the toggle at `0x140042cab`-`0x140042cc4`
(`cmp byte ptr [rax+0xd7f9], 0` / `mov eax, dword ptr [rax+0xd7f8]`). The index selects the
header icon asset at `0x140db9c00`:
```
0x140db9c00  movzx   eax, byte ptr [rdi + 0x3a]
0x140db9c13  lea     r8, [rel 0x141fc96c0]   ; "ui/chat_world"  (len 0xd)
0x140db9c24  lea     r8, [rel 0x141fc96cd]   ; "ui/chat_global" (len 0xe)
0x140db9c40  lea     r8, [rel 0x141fc96db]   ; "ui/chat_friends" (len 0xf)
```
Complete `.text` operand scan for displacements `0xd7f8`/`0xd7f9`: writes only
`0x140042c46`/`0x140042c4c`; reads `0x14003fd88`, `0x14003fdb4`, `0x140042c23`,
`0x140042c2a`, `0x140042cab`, `0x140042cbe`, `0x140044150`, `0x140044157`, `0x1402a7de9`,
`0x1402a7df5`. So within executable code, only a click changes the selector; the values are
additionally initialized from the settings file at startup (settings deserializer not located;
`unverified` address). No keyboard or server-message write exists.

## 2. `channel_chat` outgoing fields and global/friends exclusion

Send branch, `0x14003fd6a`-`0x14003fdda`:
```
0x14003fd6f  cmp     byte ptr [rsi + 0x6215], 0
0x14003fd76  je      0x140041902
0x14003fd88  movzx   ecx, byte ptr [rsi + 0xd7f9]   ; B
0x14003fdb1  xor     dl, 1
0x14003fdb4  and     dl, byte ptr [rsi + 0xd7f8]   ; global = A & !B
0x14003fdba  mov     byte ptr [rsp + 0x1b8], dl
0x14003fdc1  mov     dword ptr [rsp + 0x1b0], 1     ; look = Some
0x14003fdcc  mov     dword ptr [rsp + 0x1b4], eax
0x14003fdd3  mov     byte ptr [rsp + 0x1b9], cl      ; friends = B
0x14003fdda  mov     qword ptr [rsp + 0x190], 0x30   ; ChannelChat tag
```
Serializer `0x141127dde` (`ClientMessage` tag `0x30` = `channel_chat`):
```
0x141127e42  lea     rdx, [rel 0x14220f976]   ; "text"    <- [rsi+8]      (always)
0x141127e66  lea     rdx, [rel 0x14220f997]   ; "global"  <- [rsi+0x28]   (always)
0x141127e86  test    ebp, ebp                 ; look Option tag
0x141127e8e  lea     rdx, [rel 0x14220f552]   ; "look"    <- [rsi+0x20]
0x141127eae  test    bl, bl                   ; friends
0x141127eb6  lea     rdx, [rel 0x14220f288]   ; "friends" <- [rsi+0x29]
```
**Exclusion (static proof):** `friends = B` and `global = A & !B`. If `B = 1` then
`global = 0`; therefore a frame built from the selector can never carry
`global:true, friends:true`. If both settings are somehow 1, the frame is
`global:false, friends:true` (friends wins). `global` is always present; `friends` is omitted
when false; `look` is always `Some` on this path. What the server does with a manually crafted
frame carrying both flags is a server-side question, not proven here (`unverified`).

The other arm, `[0x6215] == 0`, builds plain `chat` (tag `0x2e`, `0x140041922`), which carries
only `text` and never the selector value.

## 3. Incoming chat parser / render channels

`ServerMessage` `type`-string matcher: function `0x14112f6e0`-`0x141130d47` (`.pdata`), called
from `0x14044f1e5`. Matches are inline immediate comparisons; examples:
```
0x14112f706  cmp     dword ptr [rdx], 0x74616863      ; "chat"
0x1411309d0  mov     byte ptr [rax + 0x1], 0x3d       ; variant 0x3d
0x14112ffc2  mov     r9, 0x635f64656c797473          ; "styled_c"
0x14112ffcf  mov     rcx, 0x746168635f64656c          ; "led_chat"
0x141130c46  mov     byte ptr [rax + 0x1], 0x3f       ; variant 0x3f
0x14112fe4d  mov     rcx, 0x61656c5f6e696f6a          ; "join_lea"
0x141130b0b  mov     byte ptr [rax + 0x1], 0x41       ; variant 0x41
```
So `chat`, `styled_chat` and `join_leave` are distinguished before any field parsing; the
variant index is what later routing uses.

**Join/leave notice channel selection (new).** The event arm entered at `0x1402a7dbf` computes
the local channel flag and calls the notice formatter `0x140b73590`:
```
0x1402a7de9  movzx   r9d, byte ptr [rdx + 0xd7f9]
0x1402a7df1  xor     r9b, 1
0x1402a7df5  and     r9b, byte ptr [rdx + 0xd7f8]
0x1402a7e13  call    0x140b73590
```
`0x140b73590` picks the words `joined`/`left` (`0x141fab21c`/`0x141fab218`, selected with
`cmovne` on `dl`) and, when the global flag is set, suppresses the notice:
```
0x140b735e3  test    r9b, r9b
0x140b735e6  jne     0x140b736c6
0x140b736c6  mov     qword ptr [rcx], 0xffffffffffffffff   ; Option::None
```
i.e. join/leave notices are not emitted while the local channel is Global (`A=1,B=0`); they are
emitted for World and Friends. The surrounding strings (`your world`, `the Hall`, `this world`,
`the connection stopped`) identify the notice family.

**Per-event chat UI flags.** The chat UI handler `0x140315b60`-`0x14031aae0` (called from
`0x1402ab022` and `0x14032816d`) matches chat event ids and sets state bytes, e.g.:
```
0x140316397  mov     rcx, 0x5042434845530004    ; PBCHES v4
0x140316ffa  mov     byte ptr [rsi + 0x52c4], 1
0x1403163bd  mov     byte ptr [rsi + 0x52c5], 1  ; PBCHHM v4 arm
0x140316f9c  mov     byte ptr [rsi + 0x52c6], 1  ; PBCHBA v4 arm
0x140316fa8  mov     byte ptr [rsi + 0x52ca], 1  ; PBCHLV v4 arm
0x14031702d  mov     byte ptr [rsi + 0x52cc], 1  ; PBCHLV v6 arm
```
The exact consumers of `0x52c4`-`0x52cc` (per-channel unread/visibility state) and the final
`styled_chat` text renderer were not traced: `unverified`.

## 4. PBCHST v4 latch route

Known consumer (re-verified):
```
0x1402a8ced  mov     rcx, 0x5042434853540004
0x1402a8cf7  cmp     rax, rcx
0x1402a8cfa  je      0x1402acb6c
0x1402acb6c  mov     rax, qword [rsp + 0x70]
0x1402acb71  mov     byte ptr [rax + 0x6215], 1
```
`0x5042434853540004` occurs exactly once in the whole image (`0x1402a8cef`), and the 6-byte
ASCII `PBCHST` occurs nowhere else. `[app+0x6215]` is read only at `0x14003fd6f` and written
only at `0x1402acb71` (full `.text` scan) - monotonic, never cleared.

Producer search (new, negative):
- All 202 call sites of the enqueue function `0x1411a1a70` were disassembled in 24-instruction
  windows. Only the baseline capability batch `0x1402c24e0`-`0x1402c2ef2` (and
  `0x1402b10b1`/`0x1402b10e3` for `PBBERD`/`PBDIS`) contain `PB*` constants. The baseline
  builds `PBCHST` v3, not v4:
  `0x1402c267c mov r14, 0x5042434842410003` / `0x1402c28ba add r14, 0x11130000` /
  `0x1402c28d7 call 0x1411a1a70`.
- No immediate `0x11130001`, `0x03120001`, `0x060c0001` or `0x0a150001` exists in `.text`, so no
  single-add upgrade of a `PB*` base to a v4 chat id.
- No `PB*` constant exists in `.rdata`/`.data`; there is no static id table.

Interpretation status: `unverified` producer. The static evidence rules out a simple
constant/arithmetic construction inside code, but a runtime-computed id (table, server-supplied
value, or larger multi-step arithmetic) cannot be excluded.

### Capture evidence (metadata only)

`_re/captures/session-20261213-105245.log` (proxy `transparent=False`, per its own first line;
injects operator/game-mode and local supporter appearance):
- `10:53:15.065 C>S hello` build 2026121207, version 4, **reconnect field present** (session resumed).
- `10:53:15.444 S>C welcome`.
- Injections at `10:53:15.445` (operator + game_mode), `10:53:15.446` (supporter appearance),
  `10:53:22.044` (operator + game_mode).
- First `C>S channel_chat` at `10:53:59.995` (`global:true`, `look` present, no `friends`).
- First `S>C styled_chat` at `10:54:00.270`.
- No `C>S chat` in the session; 14 `channel_chat`, 53 `styled_chat`.

What this proves: the first `channel_chat` in this connection did not require a preceding
`styled_chat` in the same connection. What it does not prove: because `hello` resumed a session
and the latch is monotonic, a latch set in an earlier connection of the same process is
consistent with the data; but the non-transparent proxy also injected messages before the first
chat, so an in-connection trigger from injected state cannot be excluded. Process history is
`unverified`.

### Actionable verification route (no client modification)

Dynamic: attach a debugger to the running client, set a write breakpoint on `0x1402acb71`
(and a read breakpoint on `0x14003fd6f`). When the write fires, the record being consumed is at
`[rsp+0x70]`-relative dispatch state; the event id is in the dispatch register `rax` compared at
`0x1402a8cf7`, and the producer can be identified from the call stack / the enqueue caller
(`0x1411a1a70`). This directly answers which path enqueues `PBCHST` v4 without patching the
client. Static search has already ruled out every immediate-constant route listed above, so a
dynamic trace is the shortest remaining path.

## Reproducibility

- `.pdata`: function boundaries for `0x14112f6e0`, `0x140315b60`, `0x140035c30`,
  `0x14029cba0`, `0x1402c24e0`, `0x140db9110` were taken from PE data directory 3.
- Selector/wire sites: `0x140042c23`, `0x140044150`, `0x14003fd6f`, `0x14003fd88`,
  `0x141127dde`.
- Parser: `0x14112ffc2` (styled_chat), `0x14112fe4d` (join_leave), `0x14112f706` (chat),
  assignments `0x141130c46`, `0x141130b0b`, `0x1411309d0`.
- PBCHST: `0x1402a8ced`, `0x1402acb6c`, baseline `0x1402c267c`-`0x1402c28d7`; full-image
  immediate scans as described above.
- Capture metadata was parsed with a filter that prints only type, direction, timestamp and
  boolean-presence fields; no text/name/id/token was emitted.

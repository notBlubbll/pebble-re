# Chat channel selection: `chat` vs `channel_chat` (build 2026121207)

Target: unmodified installed client `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes). Static analysis with capstone/PE parsing; Binary Ninja session was unavailable for the
final pass because a fresh full analysis of the installed binary had not completed. Addresses below are
image-base VAs (base 0x140000000) and were verified by reading the bytes.

## Executive summary

- The client has a **client-side 3-way chat channel selector** (World / Global / Friends) stored in chat-UI
  state at `[state+0xd7f8]` (A) and `[state+0xd7f9]` (B). Display index: `B != 0 ? 2 : A`, i.e.
  (A,B)=(0,0) World, (1,0) Global, (0,1) Friends. Clicking cycles World -> Friends -> Global -> World.
  - index selection: `0x140044150` `movzx eax, byte ptr [rcx + 0xd7f8]` / `cmp byte ptr [rcx + 0xd7f9], 0` /
    `mov ecx, 2` / `cmovne eax, ecx`.
  - toggle write sites (the only writes to these bytes found by dword scan): `0x140042c46`
    `mov byte ptr [rdi + 0xd7f8], dl` and `0x140042c4c` `mov byte ptr [rdi + 0xd7f9], r8b`.
- Submitting text builds one event at `0x14003fd88`-`0x14003fde6` carrying text, `look`, `global` and
  `friends`, where **global = A & !B** and **friends = B**:
  - `0x14003fdb1` `xor dl, 1`
  - `0x14003fdb4` `and dl, byte ptr [rsi + 0xd7f8]` (global)
  - `0x14003fdd3` `mov byte ptr [rsp + 0x1b9], cl` (friends = B)
- The `channel_chat` serializer (tag `channel_chat` at `0x14220f98b`) is at `0x141127e1e` and writes
  `text` (`0x141127e42`), `global` (`0x141127e66`), optional `look` (`0x141127e8e`, only if a flag is set)
  and optional `friends` (`0x141127eb6`, only if a flag is set). A separate `chat` serializer arm exists
  (tag `chat` referenced at `0x141125324`).
- **No server-only switch was verified.** The only writes to the selector bytes are the local click
  handler; no server message handler writes them. The selector is UI state, not a server capability.
- **Not verified:** the exact branch instruction that picks the `chat` serializer vs the `channel_chat`
  serializer (both are arms of large serde-generated code and were not traced to the dispatch).

## Evidence

### Channel selector is local UI state

UI descriptor strings and their static pointer groups:
- World: title at `0x141fcb350` "World chat", hint "Only this world reads it", click hint
  "Click for friends only".
- Global: `0x141fcb3b8` "Global chat", "Everyone online reads it", "Click for this world only".
- Friends: `0x141fcb428` "Friends chat", "Only your friends read it", "Click for everyone online".
- Pointer array (World, Global, Friends): `0x141f49588` = `[0x141fcb388, 0x141fcb3f8, 0x141fcb468]`.

The hints match the verified toggle cycle implemented at `0x140042c23`-`0x140042c4c`:
`(0,0)->(0,1)->(1,0)->(0,0)` = World -> Friends -> Global -> World.

Display selection at `0x140044150`:
```
0x140044150  movzx eax, byte ptr [rcx + 0xd7f8]
0x140044157  cmp byte ptr [rcx + 0xd7f9], 0
0x140044163  cmovne eax, ecx
```

### Submit event flags

At `0x14003fd88`-`0x14003fde6` the client packs a 0x30-byte submit event:
```
0x14003fdb1  xor dl, 1
0x14003fdb4  and dl, byte ptr [rsi + 0xd7f8]     ; global = A & !B
0x14003fdd3  mov byte ptr [rsp + 0x1b9], cl      ; friends = B
```
`look` comes from `call 0x1400d92d0` (appearance packing) and is stored at `[rsp+0x1b4]`
(`0x14003fdcc`). The event is dispatched with `call 0x1411a1a70` (`0x14003fdf1`), which handles slash
commands and chat. `0x141118060` is the event's Drop impl, not a sender.

### ChannelChat wire fields

`0x141127e1e` `lea r9, [rip + 0x10e7b66]` -> `0x14220f98b` = `channel_chat`. Fields serialized:
- `0x141127e42` -> `0x14220f976` "text", from `[rsi + 8]`
- `0x141127e66` -> `0x14220f997` "global", from `[rsi + 0x28]`
- `0x141127e8e` -> `0x14220f552` "look", from `[rsi + 0x20]`, only if `ebp != 0`
- `0x141127eb6` -> `0x14220f288` "friends", from `[rsi + 0x29]`, only if `bl != 0`

This matches the official capture `{"type":"channel_chat","text":...,"global":true,"look":...}` and the
reported friends variant. Plain `chat` has its own serializer arm (tag reference at `0x141125324`).

### Local server behavior (why the user is blocked)

`_re/server.py:573` relays `channel_chat`, but `_re/server.py:606`-`609` rejects untagged `chat`:
```
if text.strip():
    send(c, {"type": "error", "message": "Chat channel is unavailable locally; message not sent."})
```
`_re/server.py:348`-`352` also rejects friends-only `channel_chat`. So locally only the Global channel
(`channel_chat`, `global:true`, not friends) is relayed.

Private capture evidence (no content reproduced): local server log
`_re/local-profile/secure-signin-20261213-120753-258/server-captures/server-20261213-120755-060954.log`
lines 279/580/628/682 show the client sending `{"type":"chat","text":...}` only. `_re/proxy.log:1435`
shows one official-server `channel_chat` frame with `global:true` and `look`.

## Practical conclusion

- To unblock locally without editing code: use the in-game chat channel selector to select **Global
  chat** (header text "Global chat"), which makes the client send `channel_chat` with `global:true`.
  Friends is rejected locally, and World sends `chat`, which the local server rejects.
- There is no verified server-side message or capability flag that enables `channel_chat`; the choice is
  driven by the client's own selector state.
- unverified: exact serializer-selection branch; whether a click can fail to register under specific UI
  focus conditions (the toggle at `0x140042c23` is gated by float hit-testing and `[rax+0x3ea] != 0`).

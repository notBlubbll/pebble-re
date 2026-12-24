# Chat channels deep dive: `chat` vs `channel_chat` vs `direct_chat` (build 2026121207)

Target: unmodified installed client
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, sha256 `8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610`,
PE image base `0x140000000`). Analysis was static only: Binary Ninja 5.3 headless over the
installed exe, PE `.pdata` for function boundaries, and read-only byte scans. Nothing was
patched, no client/server state was changed, and no capture content is reproduced here.

This supersedes the "unverified" item in `.opencode-findings/chat-channel-selection.md` (the
serializer-selection branch) and corrects one earlier interpretation (the "selector" bytes are
actually the persisted settings `chat_everyone` / `chat_friends`).

## Executive summary

1. **The wire variants are separate and explicit.** `ClientMessage` tags (serde jump table
   `0x142209e18`, serializer function `0x141124890`-`0x141129542`):
   `0x2e` = `chat { text }`, `0x2f` = `direct_chat { player, text }`,
   `0x30` = `channel_chat { text, global, look?, friends? }`.
2. **The branch that chooses `chat` vs `channel_chat` is `0x14003fd6f`**, gated by a byte at
   `[app+0x6215]`, **not** by the World/Global/Friends selector:
   ```
   0x14003fd6f  cmp byte ptr [rsi + 0x6215], 0
   0x14003fd76  je      0x140041902          ; -> builds ClientMessage::Chat (tag 0x2e)
   ```
   When the byte is non-zero the client builds `channel_chat` and only there reads the
   selector: `global = A & !B`, `friends = B` (`0x14003fdb1`-`0x14003fdd3`).
3. **Therefore untagged `chat` is NOT always World.** Untagged `chat` can only be produced on
   the `[0x6215]==0` path, which never reads the selector; the selector may be World, Global or
   Friends at that moment. This is a proof from control flow, not an inference.
4. **The selector bytes are settings fields**: `A = [app+0xd7f8]` is `chat_everyone` and
   `B = [app+0xd7f9]` is `chat_friends`. The settings struct lives at `[app+0xd738]`
   (`0xd738 + 0xc0 = 0xd7f8`, `0xd738 + 0xc1 = 0xd7f9`), proven by the settings serializer
   `0x140cd2db0` being called with `rcx = [rdi+0xd738]` right after the selector toggle
   (`0x140042c53`) and by that serializer reading `+0xc0` for the literal `chat_everyone` and
   `+0xc1` for `chat_friends`.
5. **Global and Friends both work on the official server** (when `[0x6215]!=0`): captured
   session `_re/captures/session-20261213-110424.log` shows the client sending
   `channel_chat global:true`, then `global:false`, then `global:false,friends:true`, and the
   official server echoing each as `styled_chat` with the same `global`/`friends` fields.
6. **There is no server-only way to change the client's channel.** A full `.text` scan found no
   constant-offset write to `[app+0xd7f8]`/`[app+0xd7f9]` outside the local UI toggle, and the
   only write to `[app+0x6215]` is local code at `0x1402acb71`. The server's only lever is
   routing policy for frames the client actually sends.
7. **Incoming rendering**: the `ServerMessage` schema contains both `chat` and `styled_chat`,
   plus `join_leave` (`0x1422111a3`). All official captures observed only `styled_chat` and
   `join_leave` coming back for chat (0 `S>C` `chat`); the local server also replies with
   `styled_chat`. The exact deserialize/render function was not located (limitation).

## Wire shapes (proven from the client serializer)

`ClientMessage::Serialize` is one 19 KB function, `0x141124890`-`0x141129542` (PE `.pdata`).
Dispatch:
```
0x14112489f  mov     rax, qword ptr [rcx]
0x1411248a2  sub     rax, 0x3
0x1411248a6  mov     ecx, 0x1a
0x1411248ab  cmovae  rcx, rax
0x1411248b2  lea     rax, [rel 0x142209e18]
0x1411248b9  movsxd  rcx, dword ptr [rax + rcx*4]
0x1411248bd  add     rcx, rax
0x1411248c0  jmp     rcx
```
Index `tag-3` into the table at `0x142209e18`. Dumping the table gives (relevant rows):
- index `0x2b`, tag `0x2e` -> `0x1411252f2` (`chat`)
- index `0x2c`, tag `0x2f` -> `0x1411261b0` (`direct_chat`)
- index `0x2d`, tag `0x30` -> `0x141127dde` (`channel_chat`)

### `chat` (tag 0x2e): only `text`
```
0x141125321  lea     r9, [rel 0x14220f972]   ; "chat"
0x141125345  lea     rdx, [rel 0x14220f976]   ; "text"
0x141125357  mov     r9, rsi                  ; r9 = msg+8 (String)
```
No channel, look, global, friends or recipient field is serialized.

### `direct_chat` (tag 0x2f): `player` + `text`
```
0x1411261df  lea     r9, [rel 0x14220f97a]    ; "direct_chat"
0x1411261ff  lea     r9, [rsi + 0x8]          ; "player" String
0x141126223  add     rsi, 0x20
0x141126227  lea     rdx, [rel 0x14220f976]   ; "text"
```
This is the client's private-message variant: it carries the recipient. It was never observed
on the wire in any capture (see limitations).

### `channel_chat` (tag 0x30): `text`, mandatory `global`, optional `look`, optional `friends`
```
0x141127dde  mov     ebp, dword ptr [rsi + 0x20]   ; Option<u32> look tag/value
0x141127de1  movzx   ebx, byte ptr [rsi + 0x29]    ; friends flag
0x141127e1e  lea     r9, [rel 0x14220f98b]         ; "channel_chat"
0x141127e42  lea     rdx, [rel 0x14220f976]        ; "text"   <- [rsi+8]
0x141127e66  lea     rdx, [rel 0x14220f997]        ; "global" <- [rsi+0x28] (always)
0x141127e86  test    ebp, ebp
0x141127e88  je      0x141127eae
0x141127e8e  lea     rdx, [rel 0x14220f552]        ; "look"   <- [rsi+0x20]
0x141127eae  test    bl, bl
0x141127eb0  je      0x141127ed9
0x141127eb6  lea     rdx, [rel 0x14220f288]        ; "friends" <- [rsi+0x29]
```
So `global` is always on the wire for `channel_chat`; `look` is present only when the
`Option` tag is `Some`; `friends` only when true.

Frames are written by `0x141120940`-`0x141120b5a` (4-byte big-endian length prefix, call to the
serializer at `0x141120997`, `bswap` of the length, and the `frame is too large` error string).

## The send branch (exact)

Chat submit code is inside the 42 KB UI function `0x140035c30`-`0x14004674e` (`.pdata`).

```
0x14003fd6a  mov     rsi, qword ptr [rsp + 0x68]
0x14003fd6f  cmp     byte ptr [rsi + 0x6215], 0
0x14003fd76  je      0x140041902
0x14003fd7c  lea     rcx, [rsi + 0xd7eb]
0x14003fd83  call    0x1400d92d0           ; pack appearance -> look (u32)
0x14003fd88  movzx   ecx, byte ptr [rsi + 0xd7f9]   ; B = chat_friends
0x14003fdaf  mov     edx, ecx
0x14003fdb1  xor     dl, 1
0x14003fdb4  and     dl, byte ptr [rsi + 0xd7f8]   ; global = A & !B
0x14003fdba  mov     byte ptr [rsp + 0x1b8], dl
0x14003fdc1  mov     dword ptr [rsp + 0x1b0], 1     ; look = Some
0x14003fdcc  mov     dword ptr [rsp + 0x1b4], eax
0x14003fdd3  mov     byte ptr [rsp + 0x1b9], cl      ; friends = B
0x14003fdda  mov     qword ptr [rsp + 0x190], 0x30   ; ChannelChat tag
0x14003fdf1  call    0x1411a1a70
```
The other arm:
```
0x140041902  mov     rax, qword ptr [rsp + 0x5a0]
0x14004190a  mov     qword ptr [rsp + 0x1a8], rax
0x140041912  movups  xmm0, xmmword ptr [rsp + 0x590]
0x14004191a  movups  xmmword ptr [rsp + 0x198], xmm0
0x140041922  mov     qword ptr [rsp + 0x190], 0x2e   ; Chat tag
0x140041939  call    0x1411a1a70
```
`0x1411a1a70`-`0x1411a1be5` is a filtered event queue (it drops many event variants when the
connection state at `[app+0x33c0]`/`[app+0x5b96]` says unavailable, via `0x141118060`, the
event's Drop impl). It does not inspect channels.

Entry to the branch is also gated by a creative-test-realm check at `0x14003e36e`
(`je 0x14003fd6a`), where `0x1411a5d10` compares the server address with the 16-byte constant
that decodes to `.creative-test:`; this only affects the test world.

## Selector = persisted settings `chat_everyone` / `chat_friends`

Toggle (click handler), `0x140042c23`-`0x140042c4c`:
```
0x140042c23  movzx   eax, byte ptr [rdi + 0xd7f8]   ; A
0x140042c2a  movzx   edx, byte ptr [rdi + 0xd7f9]   ; B
0x140042c31  xor     al, 1
0x140042c39  test    dl, dl
0x140042c3b  cmove   r8d, eax
0x140042c46  mov     byte ptr [rdi + 0xd7f8], dl    ; A' = B
0x140042c4c  mov     byte ptr [rdi + 0xd7f9], r8b   ; B' = B ? 0 : !A
0x140042c53  call    0x140cd2db0
```
`0x140042c3f` sets `rcx = [rdi+0xd738]` before the call. `0x140cd2db0` serializes settings and
maps names to fields:
```
0x140cd3263  lea     r9, [rbx + 0xc7]
0x140cd326a  lea     rdx, [rel 0x141fb42cf]   ; "chat_filters"
0x140cd3332  lea     r9, [rbx + 0xc0]
0x140cd3339  lea     rdx, [rel 0x141fb431a]   ; "chat_everyone"
0x140cd335c  lea     r9, [rbx + 0xc1]
0x140cd3363  lea     rdx, [rel 0x141fb4327]   ; "chat_friends"
```
Hence `[app+0xd7f8]` = `chat_everyone`, `[app+0xd7f9]` = `chat_friends`.
Cycle: `(0,0) -> (0,1) -> (1,0) -> (0,0)` = World -> Friends -> Global -> World.

Display index, `0x140044150`:
```
0x140044150  movzx   eax, byte ptr [rcx + 0xd7f8]
0x140044157  cmp     byte ptr [rcx + 0xd7f9], 0
0x140044163  cmovne  eax, ecx                  ; ecx = 2
0x140044166  lea     rcx, [rel 0x141f49588]    ; [World, Global, Friends] assets
```
Labels/hints: `0x141fcb350` "World chat"/"Only this world reads it"/"Click for friends only";
`0x141fcb3b8` "Global chat"/"Everyone online reads it"/"Click for this world only";
`0x141fcb428` "Friends chat"/"Only your friends read it"/"Click for everyone online".

## What reaches the server per channel

| Selector (A,B) | `[0x6215]!=0` | `[0x6215]==0` |
|---|---|---|
| World (0,0) | `channel_chat {text, global:false, look?}` | `chat {text}` |
| Global (1,0) | `channel_chat {text, global:true, look?}` | `chat {text}` |
| Friends (0,1) | `channel_chat {text, global:false, friends:true, look?}` | `chat {text}` |

`look` is the packed appearance u32; the server stores/echoes it. Private messages use
`direct_chat {player, text}` from the command handler (`0x1400685e0`-`0x140073d0d`; tag write at
`0x1400697e7`, second at `0x14006b50f`, both queued through `0x1411a1a70`).

## Capture evidence (metadata only; no text, names or tokens reproduced)

Aggregated over every `*.log`/`*.jsonl` under `_re/` (direction, type, key set, boolean fields):

- `C>S`: 66 x `chat {text}`; 30 x `channel_chat {text, global:true, look}`;
  1 x `channel_chat {text, global:false, look}`; 1 x `channel_chat {text, global:false, friends:true, look}`.
- `S>C`: 0 x `chat`; `styled_chat` with `global:true` (~1159 with/without `style`/`look`),
  2 x `styled_chat {global:false}`, 3 x `styled_chat {global:false, friends:true}`;
  `join_leave {name, joined}` with optional `realm`, `style`, `first`.
- 0 x `direct_chat` in either direction.

Controlled selector sequence in `_re/captures/session-20261213-110424.log`:
`12:13:38 C>S channel_chat global:true` -> `12:13:45 C>S channel_chat global:false`
-> `S>C styled_chat global:false` -> `12:13:52 C>S channel_chat global:false,friends:true`
-> `S>C styled_chat global:false,friends:true`. This proves the selector changes the frame and
that the official server routes and echoes the channel fields.

Untagged `chat` appears in local-server captures and once in an official session
(`_re/captures/session-20261213-024435.log`) whose whole session contains no `channel_chat`.
No single session contained both `chat` and `channel_chat` from the client, consistent with a
per-session `[0x6215]` latch rather than per-message channel choice.

## Incoming `styled_chat` / `chat` / `join_leave`

`ServerMessage` variant-name blob at `0x1422111a3` begins verbatim:
`chatstyled_chatname_stylesjoin_leavesupporter_direct_chatsupporter_rewardshop_grants...`
(`name_styles` at `0x1422111b2`, `join_leave` at `0x1422111bd`). Official captures show the
server uses `styled_chat` (with `from`, `text`, `global`, optional `style`/`look`/`friends`) and
`join_leave` (with `name`, `joined`, optional `realm`/`style`/`first`) for chat-related UI; plain
`chat` from server to client was never captured. Source-file markers `chat_style.rs` and
`chat_edit.rs` exist in `.rdata` (`0x141fb71dc`, `0x141f407fc`, ...).

## `_re/server.py` behavior (file was being edited concurrently during this analysis)

Observed at read time (line numbers may have shifted; the file's mtime changed from ~13:39 to
~13:51 while I worked):
```
488: def channel_chat(c, state, msg):
...
498:     if friends:
499:         # Until friendship routing is implemented, fail closed. Never leak a
500:         # friends-only message into the realm or global chat.
501:         send(c, {"type": "error", "message": "Friends-only chat is not implemented locally yet."})
...
507:     reply = {"type": "styled_chat", "from": player_info(state), "text": text,
508:              "global": globally}
...
512:     with lock:
513:         for ident, peer in list(SESSIONS.items()):
514:             if peer.get("joined") and (globally or peer.get("realm") == state.get("realm")):
```
```
781:             elif t == "channel_chat":
782:                 channel_chat(c, state, msg)
783:             elif t == "chat":
...
788:                     if cmd in ("global", "world") and len(parts) > 1:
789:                         # Explicit commands are unambiguous even for clients
790:                         # that send untagged chat. Do not infer a channel from
791:                         # ordinary text, since it may have been friends-only.
```
```
823:                 if text.strip():
824:                     if UNTAGGED_CHAT_GLOBAL:
825:                         # Explicit local opt-in only: the selector is not present
826:                         # on the wire, so even private intent may be broadcast.
827:                         channel_chat(c, state, {"text": text, "global": True})
828:                     else:
829:                         send(c, {"type": "error", "message": "Chat channel is unavailable locally; message not sent."})
```
`UNTAGGED_CHAT_GLOBAL` is `os.environ.get("PEBBLE_UNTAGGED_CHAT") == "global"` (line 33).
`direct_chat` has no handler in the current file.

## Recommendation: routing untagged chat without leaks

The wire cannot distinguish "World", "Global", "Friends" or "some other selector state" for an
untagged `chat`. The only safe policies are:

1. Default: reject untagged `chat` (current behavior). Never route it to a private recipient.
2. If an opt-in is kept, route untagged `chat` to the **same realm only (World)** - the least
   privilege - and never to global or friends. The current `PEBBLE_UNTAGGED_CHAT=global` maps
   it to the *broadest* audience (`global:true`), which is the maximum-leak choice for a
   friends-intent message; prefer realm-scoped or reject.
3. Accept only explicit, user-typed `/global` / `/world` commands as channel intent (already
   done), and strip the command from the relayed text.
4. `channel_chat`: `friends:true` -> friends-only delivery or fail closed; `global:true` ->
   all joined players; `global:false` -> same realm. Echo `styled_chat` preserving
   `global`/`friends` so the client renders the message in the right channel.
5. `direct_chat`: deliver only to the named player id; fail closed when the player is unknown
   or the feature is unimplemented. Never broadcast or echo it into realm/global chat.
6. Do not infer a channel from message text (already documented in `server.py:789-791`).

## Reproducibility

- Function boundaries: parse the PE data directory 3 (`.pdata`) `RUNTIME_FUNCTION` triples
  (`BeginAddress, EndAddress, UnwindInfoAddress`) and map `VA - 0x140000000`.
- Serializer dispatch: read `0x142209e18 + (tag-3)*4` as int32, add to `0x142209e18`.
- Branch: disassemble at `0x14003fd6a`; tag writes verified by the byte sequences
  `48 c7 84 24 90 01 00 00 2e 00 00 00` (`0x140041922`) and
  `48 c7 84 24 90 01 00 00 30 00 00 00` (`0x14003fdda`).
- Selector/settings mapping: `0x140042c23` toggle, `0x140042c53` call with `[rdi+0xd738]`,
  `0x140cd3332`-`0x140cd3375` name/field pairs.
- Flag `0x6215`: full `.text` capstone scan for memory operands with displacement `0x6215`
  yields exactly two instructions: read `0x14003fd6f`, write `0x1402acb71`.

## Limitations / unverified

- **Exact meaning of `[app+0x6215]` is unverified.** It is a one-byte latch: only write
  `0x1402acb71` (`mov byte ptr [rax+0x6215], 1`) inside the huge function
  `0x14029cba0`-`0x1402c0f82`, only read `0x14003fd6f`. I could not map that write to a named
  setting/command; it is not a field of the settings struct at `0xd738` (that struct is 0xc8
  bytes, ending at `0xd800`). Its default value and what sets it in a real session are unknown.
- The exact `ServerMessage` deserializer/render function was not located: Binary Ninja has no
  code xrefs to the schema strings, and a linear capstone scan can desync on embedded data, so
  "no reference found" is not proof of absence. Rendering behavior is inferred from schema
  strings and captures only.
- `direct_chat` was never captured, and the local server has no handler for it; its routing is
  inferred from the serializer shape.
- No dynamic execution, no client/server/player-state changes, no capture modification.
- `_re/server.py` was concurrently modified by another process during this analysis; quoted
  line numbers are a snapshot and may not match the current file.

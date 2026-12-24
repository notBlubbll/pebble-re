# Chat portrait / chat icon renderer trace (build 2026121207)

Target: unmodified installed client
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(image base `0x140000000`). Method: headless Binary Ninja on an isolated
`_re/bn_server.py` instance (port 8141, stopped at the end of this task) plus
read-only PE/byte scans (`peoff.py`, `llvm-objdump`). The shared BN session was
not stopped or reconfigured. Nothing was patched, no client or server process was
run, no capture or profile was modified. No player names, ids, messages or
credentials are reproduced. Values from the user's private transparent capture
are not quoted here; only the user-reported fact that its `channel_chat.look`,
`publish_head_look.look` and own `outfit.look` agree is referenced.

Inputs re-read: `.opencode-findings/chat-portrait-trigger-1207.md`,
`chat-capability-producer-1207.md`, `character-data.md`. The earlier claim that
official `styled_chat` generally lacks `look` is treated as retracted.

## Executive summary

1. **The image before a chat line is chosen by one renderer, `0x140db9110`.**
   It consumes an array of `0xd0`-byte render records and has three distinct image
   sources: a **direct head**, a **channel icon**, and a **cached/badge** path.
2. **Direct head:** only when render-record `+0x30 == 1` (Some); the look is
   `+0x34`, passed straight into the player/head renderer `0x140cfc960`
   (`zmm13 = sub_140cfc960(arg2, *(rdi + 0x34), ...)`).
3. **Channel icon:** when `+0x30 != 1`, it selects `ui/chat_world`,
   `ui/chat_global` or `ui/chat_friends` from record `+0x3a` (0/1/2).
4. **Cached head / badge:** another branch uses record `+0xac` as the look when
   `+0xa8 != 0` and `+0xb4 == 0`, or resolves the string at `+0xb8/+0xc0`
   (achievement-style asset ids such as `ui/ach_*`).
5. **Render records are built from `0xb8`-byte chat entries** by
   `0x14018d0d0`; it copies entry `+0x30..+0x3a` into record `+0x30..+0x3a`.
6. **`styled_chat` schema is `from,text,global,look,style,friends` and `look` is
   optional (`Option<u32>`).** The field visitor compares the exact bytes
   `look` and assigns it field index 3.
7. **A separate appearance/head-look cache exists** (`0x14030a090`): keyed by a
   string id, it stores `Option<look>` at node `+0x30/+0x34` from a payload
   look at `+0x8`, rejecting values above `0xdfffffff`.
8. **Direct vs cache is not fully proven for a normal styled-chat line.** The
   chat-entry push helpers initialize entry `+0x18` to `-1`; the renderer gates
   the direct-head block on `+0x18 != -1`. That means ordinary chat entries do
   not take the direct `styled_chat.look` path as pushed. How the cached
   `+0xac` look is filled for a chat entry could not be located in the time
   available: `unverified: producer of chat-entry +0xac`.
9. **Local server difference (verified server code):** it relays
   `channel_chat.look` (or the connection's own cached look) in `styled_chat`,
   but sends `style: "pebble"` for self and `"gold"` for others, omits `look`
   from join/leave/entry notices, caches only the connection's own reported
   look, and excludes the receiver from its `outfits` snapshot. Those are the
   concrete ways local traffic differs from a transparent official session.

## 1. The renderer `0x140db9110` (function `0x140db9110-0x140dbad17`)

It iterates `0xd0`-byte records. Entry stride proof (HLIL, `arg4` index,
`arg5` count):

```
void* var_268_2 = arg4 * 0xd0 + rdi
...
rdi += rax_6 * 0xd0
```

### 1.1 Direct head path

`Pebble.exe:0x140db9af3` (HLIL line 258 and 321):

```
if (*(rdi + 0x30) != 1)
  ... channel icon selection ...
zmm13 = sub_140cfc960(arg2, *(rdi + 0x34), 0x40800000, zmm0_22, var_348_1.b)
```

So `+0x30` is an `Option` discriminant (exactly `1` = Some) and `+0x34` is the
packed look handed to `0x140cfc960` (the player/head model renderer already
documented around `player_local` / `src/character.rs`).

### 1.2 Channel icon path

`Pebble.exe:0x140db9c00`-`0x140db9c40` (HLIL lines 259-273):

```
uint32_t rax_14 = zx.d(*(rdi + 0x3a))
if (rax_14 s<= 1)
  r9_2 = 0xd
  r8_7 = "ui/chat_worldui/chat_globalui/chat_friendssrc/assets.rs"
  if (rax_14 != 0)
    r9_2 = 0xe
    r8_7 = "ui/chat_globalui/chat_friendssrc/assets.rs"
...
if (rax_14 == 2)
  r9_2 = 0xf
  r8_7 = "ui/chat_friendssrc/assets.rs"
```

Record `+0x3a` is therefore the channel: `0` world, `1` global, `2` friends.
These are the literal image names before the chat text.

### 1.3 Cached head and badge path

`Pebble.exe:0x140dba003`-`0x140dba018` and `0x140db9f65`-`0x140db9f89`
(HLIL lines 367-422):

```
int32_t* rcx_20 = *(rdi + 0xb8)
...
if (*(rdi + 0xb4) == 0)
  ...
  if (*(rdi + 0xa8) != 0)
    float rsi_8 = *(rdi + 0xac)
    ...
    zmm13 = sub_140cfc960(arg2, rsi_8, 0x40800000, zmm0_35, var_348_1.b)
```

and for the badge string (`Pebble.exe:0x140dba70b` region, HLIL line 710):

```
void* rax_13 = sub_140739d70(rcx_20, *(rdi + 0xc0))
```

`0x140739d70` resolves achievement ids (`goblin`, `first_craft`,
`night_survived`, `wizard_tower`, `dimension`, ...) to `ui/ach_*` asset
structures, so `+0xb8/+0xc0` is an achievement/badge id, not a player id.
The `+0xac` value is a separate cached head look.

## 2. Chat entry (`0xb8`) -> render record (`0xd0`)

Builder `0x14018d0d0` reads the `0xb8` vector at context `+0xddd8/+0xdde0`:

```
void* rbp_1 = *(r15 + 0xdde0) * 0xb8 + rax
```

and copies the head-look fields (HLIL lines 589-606):

```
if (*(var_308_1 - 0x88) == 1)
  r15 = zx.q(*(var_308_1 - 0x84))
  rsi_14 = 1
...
*(rbp_4 + 0x30) = rsi_14
*(rbp_4 + 0x34) = r15.d
*(rbp_4 + 0x38) = r14_3
*(rbp_4 + 0x39) = rbx_5
*(rbp_4 + 0x3a) = rdi_2
```

`var_308_1 = entry + 0xb8`, so the source is entry `+0x30` (Option), `+0x34`
(look), `+0x38`, `+0x39`, `+0x3a` (channel).

## 3. `styled_chat` schema and optional `look`

Field-name table at `0x142212450` (six `(ptr,len)` entries, read verbatim):

```
0x142212450 "from"
0x142212460 "text"
0x142212470 "global"
0x142212480 "look"
0x142212490 "style"
0x1422124a0 "friends"
```

Field visitor `0x14113a4a0` compares the bytes (disassembly):

```
14113a4c6: cmpl $0x6d6f7266, (%rdx)     # "from"
14113a4ce: cmpl $0x74786574, (%rdx)     # "text"
14113a4d6: cmpl $0x6b6f6f6c, (%rdx)     # "look"
14113a4de: movb $0x3, 0x1(%rax)
```

`look` is field index 3 and is parsed as an optional value; a `styled_chat`
without it is valid (the deserializer's field-state machine accepts the field
being absent). `style` maps to index 4 and `friends` to index 5.

## 4. Appearance / head-look cache `0x14030a090`

For a message carrying a look at payload `+0x8`, a bool at `+0x4`, and a
string id at `+0x18/+0x20` (`Pebble.exe:0x14030a11c`-`0x14030a16d`):

```
14030a126: movl 0x8(%rbx), %eax
14030a129: movl %eax, 0x40(%rsp)
14030a12d: cmpl $0xdfffffff, %eax
14030a132: ja 0x14030b5d1
...
14030a169: movq 0x18(%rbx), %r15
14030a16d: movq 0x20(%rbx), %rbp
```

It searches the tree keyed by that id and updates a node
(`Pebble.exe:0x14030aa22`-`0x14030aa59`):

```
14030aa34: callq 0x141e7ed58          # memcmp(id)
14030aa41: cmpl $0x1, 0x30(%rsi)
14030aa45: je 0x14030a860
14030aa4b: movl $0x1, 0x30(%rsi)
14030aa52: movl 0x40(%rsp), %eax
14030aa56: movl %eax, 0x34(%rsi)
```

A second site (`Pebble.exe:0x14030b316`-`0x14030b33b`) does the same from
`[r14+0x3c]` when `[r14+0x38] != 0`.

This proves the cache stores `Option<look>` per string id, with a `0xdfffffff`
upper bound, but **which wire message this arm handles is not proven**. It is a
head-look/appearance cache, not the chat entry itself.

## 5. Chat entry push helpers leave the direct-look fields to other code

`0x14030cc20` (styled/player chat push, `0xb8` copy at `Pebble.exe:0x14030cdfb`):

```
14030cc7c: cmpq $-0x1, 0x68(%rdi,%rsi)
14030cc84: cmpb $0x1, 0x99(%rdi,%rsi)
14030cc8e: cmpb %bl, 0x98(%rdi,%rsi)
...
14030cdb8: movq $-0x1, 0x98(%rsp)     # entry +0x18 = -1
14030cdc4: movq $0x0, 0x120(%rsp)     # entry +0xa0
14030cdd0: movq $-0x1, 0xc0(%rsp)     # entry +0x40
```

`0x14021c670` and `0x1402eccc0` initialize the same sentinels (`+0x18 = -1`,
`+0x40 = -1`, `+0x68 = -1`) and do not write `+0x30/+0x34`. The renderer's
direct-head block is gated on record `+0x18 != -1`; chat entries pushed by
these helpers carry `+0x18 = -1`, so they do not enter that block. This is the
strongest static evidence that a normal `styled_chat.look` is not consumed as a
direct per-message head in the chat list.

The remaining `+0xac` cached-look producer for chat entries was not located:
`unverified: producer of chat-entry +0xac; whether styled_chat.look feeds the
cache or is only used for other UI`.

## 6. Local server behavior (verified) and why it differs

All from `_re/server.py`.

### 6.1 It sends `look` for channel chat

`_re/server.py:628-647`:

```python
def channel_chat(c, state, msg, discord_explicit=False):
    text, globally, look = msg.get("text"), msg.get("global"), msg.get("look")
    ...
    if look is not None:
        remember_look(state, look)
    else:
        look = state.get("look")
    reply = {"type": "styled_chat", "from": player_info(state), "text": text,
             "global": globally}
    ...
    if look is not None:
        reply["look"] = look
```

`remember_look` is documented as caching only the connection's own reported
appearance (`_re/server.py:147-148`):

```python
def remember_look(state, value):
    """Cache only the connection's own reported appearance."""
```

### 6.2 Style is forced per recipient

`_re/server.py:660`:

```python
send(CLIENTS[ident], dict(reply, style="pebble" if ident == state["id"] else "gold"))
```

The official server's style distribution was not established here; the client
does parse a `style` enum (its serializer maps variants to `plain`, `gold`,
`pebble`, and longer names at `0x14112cd70`).

### 6.3 Notices omit `look`

`_re/server.py:466-472` and `497-501` build join/leave/entry notices with
`"style": "plain"` and no `look`, so they can only use the channel/badge path,
not a head look.

### 6.4 The `outfits` snapshot excludes the receiver

`_re/server.py:419-434`:

```python
def send_outfit_snapshot(c, state):
    with lock:
        players = [{"id": ident, "outfit": peer["outfit"]}
                   for ident, peer in SESSIONS.items()
                   if ident != state["id"] and "outfit" in peer]
```

So a client joining a local server never receives its own outfit via
`outfits`; it must rely on local settings. Other players are only included if
they have already sent `outfit`.

### 6.5 Head-look storage is per identity but not broadcast

`_re/server.py:171-183` stores `publish_head_look`; `_re/server.py:1121-1134`
answers `get_player_head_look` from the live peer or disk, with `look = None`
when nothing was published. There is no push of a changed head look to other
clients.

### 6.6 Consequence (inference, not proof)

In a transparent official session the user reports `channel_chat.look`,
`publish_head_look.look` and own `outfit.look` agree. Locally, the client can
send the same values, but:
- the local server does not seed the receiver's own `outfits` cache;
- it does not push head-look changes;
- it forces `style` and omits `look` on notices;
- it only remembers a connection's own reported look.

If the chat image comes from the cached appearance path, these gaps explain a
different or missing portrait even when `channel_chat.look` is correct. This is
consistent with the static evidence but **not dynamically confirmed**.

## 7. Safe local server changes (no fabricated appearance)

1. **Keep relaying `channel_chat.look` exactly as the client sent it**; never
   invent one. Continue `publish_head_look` storage and answer
   `player_head_look` with the stored value or `null`.
2. **Include the receiver in `outfits` snapshots only with its real, last
   received outfit** (do not synthesize items or a look). This closes the
   self-cache gap without fabricating appearance.
3. **Push `player_head_look` updates only to clients that requested them**, and
   only with the stored real value; if official behavior is unknown, test it.
4. **Do not add fields to `styled_chat` speculatively.** The enum is internally
   tagged; add one optional field at a time and capture whether the client
   changes behavior. Unknown fields can fail the whole frame.
5. **Keep the existing fail-closed routing** (friends-only, realm/global,
   direct chat) and never infer a channel from text.
6. **Leave notices as notices.** If a join notice should show a head, send a
   real `outfits` entry for that player instead of putting a look on a notice
   whose schema may not use it.
7. **For style parity, make `style` configurable/observed rather than forced**
   (`pebble`/`gold` currently), but only after capturing official values.

## 8. Unknowns

- `unverified`: the exact wire message that fills chat-entry `+0xac` (cached
  head look) and whether `styled_chat.look` feeds it.
- `unverified`: which message the `0x14030a090` cache arm handles
  (`player_head_look`, `outfits`, or another).
- `unverified`: the official distribution of `style` values and whether
  official `styled_chat` always carries `look`.
- `unverified`: dynamic rendering behavior; no client or server was run in
  this task.

## 9. Method / limits

- Headless Binary Ninja only (isolated server, port 8141), plus `llvm-objdump`
  and raw PE scans. No GUI was used.
- HLIL of the 83 KiB dispatcher `0x14029cba0` and of some jump-table functions
  is truncated or unavailable; conclusions there use disassembly.
- Linear disassembly can desync on embedded data, so raw byte-pattern hits were
  only accepted when confirmed by decoded instructions.
- Static only.

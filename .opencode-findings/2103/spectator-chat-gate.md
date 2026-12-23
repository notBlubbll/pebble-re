# Spectator chat gate on 2103 - why chat dies, what was changed, how to verify

**Answer first.** Spectator mode alone does **not** block chat on 2103. The dev-server
log of the same 2103 client shows `channel_chat` arriving while the server had the
player in spectator:

```
09:02:23.576 C>S {"type":"channel_chat","text":".gamemode 2",...}
09:02:23.658 S>C {"type":"game_mode","mode":"spectator"}
09:15:03.046 C>S {"type":"channel_chat","text":"hello probe",...}          <- still spectator
09:15:12.172 C>S {"type":"channel_chat","text":".gamemode creative",...}   <- still spectator
09:15:12.270 S>C {"type":"game_mode","mode":"creative"}
09:24:26.424 C>S {"type":"channel_chat","text":".gamemode 2",...}
09:24:26.513 S>C {"type":"game_mode","mode":"spectator"}
09:33:33.892 C>S {"type":"channel_chat","text":".gamemode 1",...}          <- still spectator
```

The chat goes silent only after the spectator falls and dies:
`{"type":"respawned"}` at 09:38:09, 09:40:07, 09:41:51 and 09:44:24, and no chat line
between 09:34:02 (the second `.gm 2`) and 10:13:09. So the blocking state is a **stuck
post-death / transition state**, not the `spectator` flag itself. This matches the
report that `/c` and `/s` change the HUD but not the block, and that a restart clears it.

This is corroborated by `docs/mods/MOD_COMMANDS.md`, which already documents the same
2103 behaviour on its `.rejoin` row: *"a fresh `joined` on the same connection did not
clear the 2103 death screen, and the death screen blocks chat"* - `.rejoin` is the
existing recovery, but it is itself a server command, so it cannot be typed while chat
is blocked.

**What was changed.** Nothing on the client. Per the repo rule ("evidence for every
address or leave it unported"), no hook was shipped: the exact stuck flag could not be
proven statically (see *Ruled out*), and a wrong hook in the chat path would be worse
than none. The server-side name/number mapping is tested instead (pebble-re
`_re/test_server_protocol.py` and znw `tests/ZnwPbServer.Tests`), together with this
documentation of the anchors.

**How to verify in game** (once a candidate fix exists):
1. Join the dev server, type `/gamemode 2` (or `.gamemode 2`); expect
   `Game mode set to Spectator. The others can't see you.` and the hotbar hidden.
2. Fall until you die, click Respawn. The HUD returns to survival.
3. Type `/gamemode 0` and `.gamemode survival`; a correct fix makes both reach the
   server: the server log shows `C>S {"type":"channel_chat","text":".gamemode 0"...}`
   followed by `S>C {"type":"game_mode","mode":"survival"}`.
4. As a control, repeat step 1-2 and check whether `hello` plain chat is also sent.

---

## Proven anchors (2103 exe, SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`)

All addresses are image-base VAs (`0x140000000`).

### The `game_mode` S>C apply (variant `0x89`, mode 2)

Tag `game_mode` is decoded at `0x14121FC77`; the variant byte `0x89` is stored at
`0x141221212`:

```
0x141221212  mov byte [rax+1], 0x89
0x141221216  jmp 0x141221552
```

The apply arm is at `0x1403E8208`:

```
0x1403e8208  movzx esi, byte [rsp+0x691]      ; mode: 0 survival, 1 creative, 2 spectator
0x1403e8210  test rsi, rsi
0x1403e8213  setne dl
0x1403e8216  cmp rsi, 0x2
0x1403e821a  sete r8b
0x1403e821e  mov rcx, [rsp+0x40]              ; client
0x1403e8223  sete byte [rcx+0xb295]
0x1403e822a  cmp rsi, 0x1
0x1403e822e  sete byte [rcx+0xb296]
0x1403e8235  call 0x14038ec40                ; apply(client, mode != 0, mode == 2)
0x1403e823f  mov eax, [rcx+0x19d90]
0x1403e8245  cmp eax, 0x2
0x1403e8248  mov edx, 0x1
0x1403e824d  cmovl eax, edx
0x1403e8262  mov [rcx+0x19d90], eax
```

`0x14038EC40` (the shared mode applier, also used by the stock `/gm` handler and by
slash-prefix `/c` and `/s` through `_H2103["MODE_APPLY"]`):

```
rax = 1
if (arg2 == 0) rax = arg3
[client+0x1a389] = rax       ; fly capability
[client+0x1a38a] = arg3      ; fly toggle
```

2103 client fields (from `mods/clientside/src/unlock_1207.py`, 2103 table, and
`docs/tooling/OFFSETS.md`):

| field | 2103 |
|---|---:|
| creative mode | `0xB294` |
| latch / spectator-ish (`sete` on mode 2) | `0xB295` |
| `sete` on mode 1 | `0xB296` |
| operator | `0xB297` |
| fly capability | `0x1A389` |
| fly toggle | `0x1A38A` |
| camera/perspective | `0x19D90` |

`/c` and `/s` call `0x14038EC40` with `arg3 = 0`, so they clear `0x1A38A` but never
touch `0xB295`, `0xB296` or `0x19D90` - consistent with "the HUD changes but chat stays
blocked".

### The chat-send path

The 2103 T-chat route (slash-prefix `ROUTE_HOOK`):

```
0x14004CE87  test r15, r15
0x14004CE8A  je 0x14004D371
0x14004CE90  cmp byte [r14], '/'
0x14004CE94  jne 0x14004D371          ; plain chat / dot command
0x14004CE9A  mov rcx, rdi
0x14004CE9D  mov rdx, r14
0x14004CEA0  mov r8, r15
0x14004CEA3  call 0x1400788F0         ; chat-submit (slash path, slash-prefix lives here)
0x14004CEA8  jmp 0x14004F45F          ; cleanup
```

Plain chat entry `0x14004D371` (trim, then):

```
0x14004D3B9  cmp qword [rdi+0x6728], 0
0x14004D3C1  je 0x14004F06C
```

Channel-aware send `0x14004F06C`:

```
0x14004F06C  lea r15, [rdi+0xba0]          ; outgoing dispatcher state
0x14004F073  call 0x1407a82e0             ; test-realm predicate
0x14004F07D  jne 0x14004F43F
0x14004F083  cmp byte [rdi+0xc969], 0      ; channel-chat latch (PBCHST v4)
0x14004F08A  je 0x1400512E1                ; -> untagged path
0x14004F090  lea rcx, [rdi+0x186b2]        ; look source
0x14004F097  call 0x1400fbcd0
0x14004F0C3  ...
0x14004F0EE  mov qword [rsp+0x660], 0x4c   ; Message::ChannelChat
0x14004F105  call 0x1407a1af0             ; dispatch
```

Untagged `chat` path `0x1400512E1`:

```
0x1400512E1  cmp byte [rdi+0x186c4], 0     ; global selected
0x1400512E8  jne 0x14004F43F               ; global + no latch = nothing sent
0x14005130E  mov qword [rsp+0x660], 0x49   ; Message::Chat
0x140051325  call 0x1407a1af0
```

Message layout, from the `0x4C` construction and from the serializer arm at
`0x1412128C9`:

```
+0x00 tag (u64)            +0x08 String cap     +0x10 String ptr   +0x18 String len
+0x20 look Option tag(u32) +0x24 look value     +0x28 global       +0x29 friends
```

Serializer (same function family):

```
0x1412128C9  lea rdx, [0x142e2b988]   ; "channel_chat"
0x1412128D5  mov r8d, 0xc
0x1412128DE  call 0x141247a00
0x1412128E7  mov rax, [rsi+0x18]
0x1412128F0  lea rdx, [0x142e2b968]    ; "text"
0x1412128FD  mov rcx, rdi
0x141212900  call 0x1412443e0
0x14121290A  lea rdx, [0x142e2b994]    ; "global"
0x141212911  mov r8d, 0x6
0x14121291A  call 0x141247890
```

Outgoing channel_chat is serialized by `0x141211DD0`, called from `0x14002FC4E` and
`0x14003B086`; the outgoing enum dispatcher is `0x1407A1AF0`.

## Ruled out as the gate

- **`[client+0x1A38E]`** (set at `0x140049CD4` together with `[0x19E00] = 0xE`, cleared
  at `0x1400AD366`) is **not** a chat gate. Starting from the `cmp byte [rdi+0x1a38e],0`
  at `0x14004EFF1` the reachable instruction set (1485 instructions) contains no call
  to the outgoing dispatcher `0x1407A1AF0` and none to the chat printer `0x14032BDB0`.
- **`[client+0x6728]`** (the `je` at `0x14004D3C1`) is only written by the `/test`
  realm save/restore code (`0x1401A4128`, `0x1401A41B6`, `0x1401A42B1`, `0x1401A569C`),
  so it is not a spectator field.
- The chat-send function `0x140049810..0x140053D34` reads **none** of the apply
  fields `0xB295`, `0xB296`, `0x1A389`, `0x1A38A`, `0x19D90`.
- The stock spectator notice `You are spectating, unseen: /gamemode 0 to chat.`
  (`0x1427F1791`) has **no code reference** in the 2103 image (no rip-relative, no
  pointer, no RVA reference), so it cannot be used to locate the check.
- `0x1A38A` is the fly toggle, not the spectator flag: `docs/tooling/OFFSETS.md` and the
  HUD hearts gate (`0x140048470`: hearts hidden when `[0x1A38A] != 0`).

## Not proven

Which field the death/respawn leaves stuck. A live watchpoint on `[0x19DF8]`,
`[0x19E00]`, `[0xB295]` and the dispatcher call at `0x14004F105` across a spectator
death/respawn would settle it; that needs a running client, which this agent must not
touch. Until then no native hook is justified.

# Chat and portrait investigation

Current target: Pebble.exe build **2026121602** (SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
45,645,824 bytes, image base `0x140000000`). Historical notes below keep the
build they were observed on; the original investigation used build
**2026121207** (SHA-256
`8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610`).

These observations concern the unmodified client with protocol version 4. Wire
examples are schemas, not private messages or appearance values. Captures,
credentials and player state are not distributed.

## Observed channel traffic

In a transparent official session, the client sent `channel_chat` for Global,
World and Friends selections, with `global` and `friends` flags distinguishing
them. The server echoed `styled_chat`; its `from` object included an ID, name
and realm, and the observed messages carried a packed `look`. The player's own
chat look matched that client's own published head look and outfit in the
sample. A single connection cannot establish who else receives a message.

The same executable and protocol version connected to the local server but sent
untagged `chat` instead. Untagged messages do not encode the selected audience,
so the local server rejects them by default. A test-only global fallback can
expose private intent and is not a privacy-preserving solution. The tested
client intercepted slash commands locally; server-side `/global`, `/world` and
`/friends` are not established workarounds for that client.

## Capability investigation

Static analysis of the **1207** client located a per-process latch at `app+0x6215` controlling
the `chat` versus `channel_chat` send branch. The documented `PBCHST` v4 record
dispatch arm writes it; the investigated codec and queue pipeline feeds that
dispatch path. The precise message or field that causes the v4 record remains
unknown. In **1602** the latch is `client+0xB982`: the `PBCHST` v4 arm at
`0x1403417E5` writes it, and its only reader is `0x140047CF6`
(`cmp byte [rsi+0xb982],0`) followed by the branch at `0x140047CFD`.
Official and local `welcome` frames both reported protocol version 4;
that alone does not explain the difference. Receiving the tested local plain,
empty-name `styled_chat` notices did not activate channel-aware sending.

The 1207 image-base virtual addresses used in this analysis include
`0x14003fd6f` (send branch), `0x1402a8cef` (record comparison), and
`0x1402acb71` (latch write). They apply only to the investigated executable,
not earlier builds. A fresh-process isolated runtime trace would be needed to
identify the producer; an asynchronous queue can prevent a consumer breakpoint
from retaining the original producer's call stack.

**Local-server fix.** The clientside `chat-channels` mod NOPs the send branch so
the client always takes the channel-aware `channel_chat` path and sends its
Global/World/Friends flags: `0x140047CFD` (`je 0x140047FD5`) in 1602, where the
latch is `client+0xB982`, and `0x14003fd76` (`je 0x140041902`) in the historical
1207 build.
The local server also accepts untagged `chat` as current-realm World chat by
default, and supports `.global` / `.world` / `.friends` explicit channel
commands (with the usual `/global`, `/world`, `/friends` slash forms).

## Chat submit path and dispatcher (1602)

Re-derived for build 2026121602 from the exact installed file (read-only PE
parsing + Capstone; nothing was executed). The 1207 cluster pattern no longer
matches: the text pointer moved from `rbx` to `r15`, the stack slot from
`[rsp+0xf8]` to `[rsp+0x680]`, and the connection-state displacement from
`0x39c8` to `0x8328`. The invariant prefix `48 8b bc 24 ?? ?? ?? ?? 83 b8` has
exactly one hit in the image.

| Anchor | 1207 VA | 1602 VA | Delta |
|---|---:|---:|---:|
| `chat.slash_hook` | `0x140038E0F` | `0x14003FB58` | +0x6D49 |
| `chat.tp_hook` | `0x140038E17` | `0x14003FB60` | +0x6D49 |
| `chat.tp_offline` | `0x14003B791` | `0x140041696` | +0x5F05 |
| `chat.slash_target` | `0x14003B7A3` | `0x1400416A9` | +0x5F06 |
| `chat.formatter` | `0x140DEEFD0` | `0x14071B1A0` | -0x6D3E30 |
| `chat.epilogue` | `0x14003E75F` | `0x140046DB7` | +0x8658 |
| `chat.printer` | `0x14021C670` | `0x1402C37B0` | +0xA7140 |
| `dispatcher.entry` | `0x1400685E0` | `0x14006CF30` | +0x4950 |
| `field.connection_state` | `0x39C8` | `0x8328` | n/a |

The 1207 column is the pinned reference set in `docs/OFFSETS.md`; no 1207
executable is present here, so the old side was not re-read.

```text
0x14003fb58  48 8b bc 24 80 06 00 00   mov rdi, [rsp+0x680]        ; chat.slash_hook
0x14003fb60  83 b8 28 83 00 00 ff      cmp dword [rax+0x8328], -1  ; chat.tp_hook
0x14003fb67  0f 84 29 1b 00 00         je 0x140041696              ; chat.tp_offline
0x14003fb6d  48 85 ff                  test rdi, rdi               ; chat.tp_connected / chat.god_hook
0x14003fb70  74 0a                     je 0x14003fb7c
0x14003fb72  41 80 3f 2f               cmp byte [r15], 0x2f         ; chat.speed_hook
0x14003fb76  0f 84 2d 1b 00 00         je 0x1400416a9              ; chat.slash_target
0x14003fb7c  4c 89 f9                  mov rcx, r15                ; chat.summon_dot_hook
0x14003fb7f  48 89 fa                  mov rdx, rdi
0x14003fb82  e8 19 b6 6d 00            call 0x14071b1a0            ; chat.formatter
0x14003fb87  48 85 d2                  test rdx, rdx               ; chat.summon_dot_resume
0x14003fb8a  0f 84 27 72 00 00         je 0x140046db7              ; chat.epilogue
```

The slash target at `0x1400416A9` is
`mov rcx,[rsp+0x70]; mov rdx,r15; mov r8,rdi; call 0x14006CF30; jmp 0x140046DB7`.
The dispatcher's `.pdata` range is `0x14006CF30..0x14006F1B1`; adjacent
`.pdata` functions continue the command code, so the 1207 single range
`0x1400685E0..0x140073D0D` is now split into several functions.

The hook spans are unchanged from 1207 (8, 13, 5, 10 and 11 bytes for slash,
tp, god, speed and summon-dot), but any 1602 stubs must be rewritten for the
new register/stack layout (`rbx` -> `r15`, `[rsp+0xf8]` -> `[rsp+0x680]`).
Exact replacement `E9 rel32` values are UNKNOWN until 1602 cave/stub
addresses are chosen.

**Removed session fallback.** The 1207 string `That command is unavailable in
this session.` does not occur anywhere in 1602 (whole-image search for the
exact bytes and for the fragments `in this session`, `command is unavailable`
and `unavailable in`; all remaining `unavailable` strings are unrelated UI
text). The generic no-match fallback now loads a template at `0x14006EC8A`:

```text
15 c2 a7 63 55 6e 6b 6e 6f 77 6e 20 63 6f 6d 6d 61 6e 64 3a 20 2f c0 01 2e 00
 = 0x15, "§c" (section-sign + red colour code), "Unknown command: /", placeholder, ".", NUL
```

It formats the typed command name (`call 0x142281260`) and prints the result
through `chat.printer` (`0x1402C37B0`, same `rcx=client, rdx=text, r8=len`
convention as the 1207 printer) at `0x14006ECB5`. The fixed refusal is gone;
the fallback now echoes the command name as `Unknown command: /<cmd>.`.
Per-command permission gates can still emit their own messages, but no
session-unavailable equivalent string exists in the image.

Confidence: the VAs and hook bytes above were re-read from the 1602 image and
match the supplied offset report; the semantic labels (`formatter`, `printer`,
`connection_state`) are inherited from 1207 and are positional, not independent
semantic proofs. UNKNOWN for 1602: the portrait renderer and the exact stub
replacement bytes.

## Clientside mods (1602)

The default 1602 mod set comes from `mods/clientside/src/build_pbmod.py`; the
modules in that set keep their `*_1207.py` names while their constants target
2026121602.
Chat-related patches:

- `slash-prefix` hooks the chat-submit path at `0x14003FB58`
  (`mov rdi,[rsp+0x680]`); its stub continues at `0x14003FB60` and uses
  `0x140046DB7` as the command epilogue. It rewrites `/<cmd>` to `.<cmd>`,
  `//<cmd>` to the stock slash form, and handles `/c`, `/s`, `/fly`, `/gold`,
  `/spawn`, `/setspawn`, `/spawnpoint`, `/cc`, `/cls` and `/hub`; `/clearchat`
  stays with the stock handler. `/summon ...` is only rewritten to `.s ...`;
  the 1602 client has no local summon handler.
- `chat-channels` NOPs `0x140047CFD` so the `channel_chat` path is always taken
  (latch `client+0xB982`).
- `pose-motion` NOPs the pose-builder branch at `0x1403B786D`
  (`jne 0x1403B787D`, latch `client+0xB94A`); the server's +1 `PBMOTN` pong
  makes it redundant.
- `chat-notice` hooks the server-error arm at `0x140341AA1` (resume
  `0x140341AA9`), keeps its stub in `.reloc` padding, and prints through
  `0x1402C37B0`.
- `summon-unlocker` is not in the 1602 set: 1602 removed `/summon`, its summon
  completion table and its local spawn handler. The 1207 mod's other sites
  (`0x140038E32` dot hook, now `0x14003FB7C`; `0x14006957B` dispatcher branch,
  now `0x14006D98F`) are unpatched in 1602.

## Portraits and notices

Static analysis of the 1207 chat renderer at `0x140db9110` found direct-head,
channel-icon and separate cached/badge paths. The client parses an optional
`look` field in `styled_chat`, but the path used for an ordinary chat portrait
and the producer of the cached head value remain unverified. The server relays
only a player's own reported appearance; it does not copy appearances from
captures. Supplying a made-up look would not be a valid fix. The 1602 portrait path
has not been re-derived; its addresses remain UNKNOWN.

In one transparent session, none of 22,805 outfit entries received with the
self ID known referred to that self ID, including 22,229 entries after the
client sent its own outfit. This is a limited observation, not proof for other
connections or a demonstration that self-outfit packets affect portraits.

Native `join_leave` recipient and display rules are not established. The
local server instead sends a plain `styled_chat` notice with an empty sender
name; a targeted notice was reported visible, while multi-client join/leave
presentation remains unverified.

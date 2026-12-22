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

The same executable and protocol version connected to an earlier local server
but sent untagged `chat` instead. Untagged messages do not encode the selected
audience; the local server now accepts them as current-realm World chat by
default, while `PEBBLE_UNTAGGED_CHAT=global` is a test-only fallback that can
expose private intent. The tested client intercepted slash commands locally;
server-side `/global`, `/world` and `/friends` are not established
workarounds for that client. In the current 1602 build the client sends its own
`PBCHST\0\x03` ping and a server that answers with the v4 pong
(`PBCHST\0\x04`) sets the channel-chat latch, so a compliant server gets
`channel_chat` without the clientside mod.

## Capability investigation

Static analysis of the **1207** client located a per-process latch at `app+0x6215` controlling
the `chat` versus `channel_chat` send branch. The documented `PBCHST` v4 record
dispatch arm writes it. In **1602** the latch is `client+0xB982`: the
`PBCHST` v4 arm at `0x1403417E5` writes it, and its only reader is
`0x140047CF6` (`cmp byte [rsi+0xb982],0`) followed by the branch at
`0x140047CFD`. A live 1602 session against the local server sent
`PBCHST\0\x03` (24 times across joins) and the server's +1 pong returned
`PBCHST\0\x04`, so the latch is set natively by a compliant server.
Official and local `welcome` frames both reported protocol version 4; that
alone does not explain the earlier untagged local sessions. Receiving the tested
local plain, empty-name `styled_chat` notices did not activate channel-aware
sending.

The 1207 image-base virtual addresses used in this analysis include
`0x14003fd6f` (send branch), `0x1402a8cef` (record comparison), and
`0x1402acb71` (latch write). They apply only to the investigated executable,
not earlier builds.

**Local-server fix / fallback.** A server that answers the client's
`PBCHST\0\x03` ping with `nonce + 1` sets the latch; the local server does
this. The clientside `chat-channels` mod remains a fallback that NOPs the send
branch so the client always takes the channel-aware `channel_chat` path and
sends its Global/World/Friends flags: `0x140047CFD` (`je 0x140047FD5`) in
1602, where the latch is `client+0xB982`, and `0x14003fd76`
(`je 0x140041902`) in the historical 1207 build. It is redundant with the
local server's +1 pong. The local server also accepts untagged `chat` as
current-realm World chat by default, and supports `.global` / `.world` /
`.friends` explicit channel commands (with the usual `/global`, `/world`,
`/friends` slash forms).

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

The 1207 column is the pinned reference set in `docs/tooling/OFFSETS.md`; no 1207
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
  stays with the stock handler. `/summon ...` is rewritten to `.s ...`, where
  `summon-1602` handles known 1602 mob names/kinds `0..26`; other tokens
  (notably `.s item ...`) fall through to the proxy's item mirror.
- `chat-channels` NOPs `0x140047CFD` so the `channel_chat` path is always taken
  (latch `client+0xB982`); redundant with the local server's +1 `PBCHST` pong.
- `pose-motion` NOPs the pose-builder branch at `0x1403B786D`
  (`jne 0x1403B787D`, latch `client+0xB94A`); the server's +1 `PBMOTN` pong
  makes it redundant.
- the server-owned znw `chat_notice` mod hooks the server-error arm at `0x140341AA1` (resume
  `0x140341AA9`), keeps its stub in `.reloc` padding, and prints through
  `0x1402C37B0`.
- the server-owned znw `hub_night_vision` mod is a non-chat per-tick hook at `0x1402D92B1` that gives
  Night Vision (effect id 4) in the Hall, refreshed every ~30 s with a 30 s
  duration through the client's effect apply routine `0x1401AB430`.
- `summon-1602` hooks the connected chat path at `0x14003FB7C` and handles
  `.s <mob>` (also `/summon <mob>` through `slash-prefix`) for the 27 known
  1602 mob kinds (0..26) or decimal ids, spawning through `0x140CD6670` and
  sending the `SUMMON_SYNC` ping. `.s item ...` falls through to the proxy's
  summon-item mirror. The 1207 `summon-unlocker` is still pinned to 1207 and
  is not loaded.

## Portraits and notices

Static analysis of the 1207 chat renderer at `0x140db9110` found direct-head,
channel-icon and separate cached/badge paths. A 1602 `styled_chat` entry
carries an optional `look` at entry offset `+0x30` (present flag) / `+0x34`
(packed look), with the style byte at `+0x39` and prefix selector at `+0x38`.
The 1207 layout builder `0x14018d0d0` and draw function `0x140db9110` draw the
real head portrait when a look is present and the channel icon (globe for
global) when it is absent; live tests with the local server's native
`styled_chat` confirmed both. The server relays only a player's own reported
appearance; it does not copy appearances from captures. Supplying a made-up
look would not be a valid fix. The 1602 layout builder/draw addresses have not
been re-derived beyond the styled-text draw routine `0x140B900B0`.

The renderer expects styled entries to keep the native `Name » Text` layout
until the layout builder strips the prefix. On 1602 the clientside
`styled-chat-format` mod hooks the styled-chat handler at `0x14031E4A6`
(resume `0x14031E4AB`), with a 544-byte stub in `.rdata` at `0x14262DF00`
plus a 193-byte style-dispatch/empty-text patch in the free gap at
`0x14262E2F0` (between the summon-1602 stub and the znw chat_notice helper).
It rewrites both the entry's from-name String (`entry+0x18/+0x20/+0x28`) and
the entry text String (`entry+0x00/+0x08/+0x10`), sets `entry+0x38 = 1` so
the builder uses the from-name-only prefix with a space separator, and NOPs
the six-byte text color-code gate at `0x140B90578` so section-sign colors are
parsed in styled entries. Own lines use `style: "gold"` (`entry+0x39 == 1`)
and other players use `style: "plain"` (`entry+0x39 == 0`); both become
`§eName §8>> §fText` (yellow name, dark-gray `>>`, white message text).
`style: "pebble"` (`entry+0x39 == 2`, used by the proxy's `CHEATS` replies on
the official server - `PEBBLE_PROXY_DROP_REPLY=cheats`, the default - and by
the local server's legacy `PEBBLE_COMMAND_NOTICE=cheats` mode) renders the
from-name with a per-character gradient that does not
parse section-sign colour codes, so the stub keeps that from-name plain
(`Name`, without the `§e` prefix) and rewrites the line as
`Name §8>> §fText`. The local server's default command replies are head-less
marker lines instead (`0x01 0x02` + color + text), printed by the znw
`chat_notice` mod.
For an empty-text pebble line (the `Enjoy your time here :)`
greeting) the stub copies the name into the text String so the prefix-strip
leaves nothing after the gradient name and sets `entry+0x3a = 0xff`, which
suppresses the channel icon and its reserved width; the result is the native
gradient drawn across the whole line with no `>>` or icon. The 1207 hook was
`0x140268bb6` with the color gate at `0x14109bbf8`; two 1207 live clients
verified the real head portrait and both color schemes.

The 1602 `styled-chat-format` mod (version `0.3.0`) extends the native
gradient path with four extra palettes while keeping wire compatibility. The
server sends `style: "pebble"` and prefixes `from.name` with `"\ue000<id>"`
(U+E000, 3 UTF-8 bytes, because the client's styled_chat formatter strips
control bytes); palette IDs are `2` pebble cyan→violet `(92,232,255)→(196,132,255)`,
`3` blue→cyan `(48,104,255)→(0,240,255)`, `4` sunset orange→pink
`(255,140,0)→(255,61,127)`, `5` emerald green→cyan `(92,255,122)→(0,207,255)`
and `6` red→gold `(255,77,77)→(255,210,74)`. The styled_chat stub strips the
sentinel and rewrites `entry+0x39` to the palette ID. A new hook at
`0x1407F28EB` (`mov dword [rsp+0x74],0` patched to a RIP-relative style store
in spare `.data` byte `0x14233B3FF`) records the style, and the gradient color
hook at `0x1404C0C78` jumps to a palette stub in `.rdata` at `0x14278ED7F`
that lerps the selected RGB ramp with `roundf` before resuming at
`0x1404C0D25`. The mod packages `gradient-style-hook`, `gradient-color-hook`,
`gradient-selector` and `gradient-code` patches; dry-run verification covers
89 patches.

The server relays only a player's own reported appearance; it does not copy
appearances from captures. Supplying a made-up look would not be a valid fix.
In one transparent session, none of 22,805 outfit entries received with the
self ID known referred to that self ID, including 22,229 entries after the
client sent its own outfit. This is a limited observation, not proof for other
connections or a demonstration that self-outfit packets affect portraits.

## 2103 palette notes (2026122103)

The same design re-linked for 2103, and what was wrong with the first port:

- Style hook `0x140D504AE` (`mov dword [rsp+0x68],0` -> 8-byte store plus a
  `movzx` of `[rsp+0x1F0]` into the selector) in the name-style function
  `0x140D4FF50`. `[rsp+0x1F0]` is the function's 7th stack argument: the very
  byte the client itself tests (`0` plain, `1` gold, anything else gradient),
  so reading it is correct.
- Gradient colour hook `0x1406B2276` in `0x1406B21A0`, the per-glyph colour
  function the shaper `0x1406411F0` calls for every character (two call sites
  `0x140641207` first glyph / `0x140641300` the rest). `t` is
  `glyph index / (glyph count - 1)`; the index only advances for
  non-whitespace glyphs, so two glyphs around a space share `t`.
- Palette stub at `0x143021440`, selector at `0x14343A1FF` (last byte of the
  `.tls` padding), table at `0x143021640`. The 2103 renderer mixes the stops
  in `0x140E95C90`, which the hook precedes, so the stub packs the
  `0xBBGGRR` return itself and jumps to the epilogue `0x1406B22F4`.
- `roundf` (`0x142644528`, IAT `0x143435A28`) is a normal CRT callee: it may
  clobber every volatile register and spill register arguments into
  `[rsp..rsp+0x20)` of its caller. The first stub kept the palette cursor in
  `r8` and `t` in `xmm2` across the three `roundf` calls, so only the red
  channel (computed before the first call) was exact; green and blue read
  whatever the CRT left behind. In game that was a flat dark-red greeting
  line whose colour changed between frames. The stub now spills `t`
  (`[rsp+0x28]`), the cursor (`[rsp+0x40]`) and the rounded channels
  (`[rsp+0x30..0x38]`) above the shadow space and reloads them before use.

Native `join_leave` recipient and display rules are not established. The
local server instead sends a plain `styled_chat` notice with an empty sender
name; a targeted notice was reported visible, while multi-client join/leave
presentation remains unverified.

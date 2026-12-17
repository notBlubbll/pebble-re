# Chat and portrait investigation — build 2026121207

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

Static client analysis located a per-process latch at `app+0x6215` controlling
the `chat` versus `channel_chat` send branch. The documented `PBCHST` v4 record
dispatch arm writes it; the investigated codec and queue pipeline feeds that
dispatch path. The precise message or field that causes the v4 record remains
unknown. Official and local `welcome` frames both reported protocol version 4;
that alone does not explain the difference. Receiving the tested local plain,
empty-name `styled_chat` notices did not activate channel-aware sending.

The 1207 image-base virtual addresses used in this analysis include
`0x14003fd6f` (send branch), `0x1402a8cef` (record comparison), and
`0x1402acb71` (latch write). They apply only to the investigated executable,
not earlier builds. A fresh-process isolated runtime trace would be needed to
identify the producer; an asynchronous queue can prevent a consumer breakpoint
from retaining the original producer's call stack.

**Local-server fix.** The clientside `chat-channels` mod NOPs the branch at
`0x14003fd76` (`je 0x140041902`) so the client always takes the
channel-aware `channel_chat` path and sends its Global/World/Friends flags.
The local server also accepts untagged `chat` as current-realm World chat by
default, and supports `.global` / `.world` / `.friends` explicit channel
commands (with the usual `/global`, `/world`, `/friends` slash forms).

## Portraits and notices

Static analysis of the 1207 chat renderer at `0x140db9110` found direct-head,
channel-icon and separate cached/badge paths. A `styled_chat` entry carries an
optional `look` at entry offset `+0x30` (present flag) / `+0x34` (packed look).
The layout builder (`0x14018d0d0`) copies that look and the sender name into the
rendered layout item; the draw function (`0x140db9110`) draws the real head
portrait when a look is present and the channel icon (globe for global) when it
is absent. Live tests with the local server's native `styled_chat` confirmed
both the real head portrait and the globe fallback.

The renderer expects styled entries to keep the native `Name » Text` layout
until the layout builder strips the prefix. The clientside `styled-chat-format`
mod therefore rewrites both the entry's from-name String (`entry+0x18/+0x20/+0x28`)
and the entry text String (`entry+0x00/+0x08/+0x10`), sets `entry+0x38 = 1` so
the builder uses the from-name-only prefix with a space separator, and patches
the text color-code gate at `0x14109bbf8` so section-sign colors are parsed in
styled entries. Own lines use `style: "gold"` (`entry+0x39 == 1`) and become
`§eName §8>> §eText`; other players use `style: "plain"` and become
`§7Name §8>> §fText`. Two live clients verified the real head portrait and both
color schemes.

The server relays only a player's own reported appearance; it does not copy
appearances from captures. Supplying a made-up look would not be a valid fix.
In one transparent session, none of 22,805 outfit entries received with the
self ID known referred to that self ID, including 22,229 entries after the
client sent its own outfit. This is a limited observation, not proof for other
connections or a demonstration that self-outfit packets affect portraits.

Native `join_leave` recipient and display rules are not established. The
local server instead sends a plain `styled_chat` notice with an empty sender
name; a targeted notice was reported visible, while multi-client join/leave
presentation remains unverified.

# Chat portrait / channel latch trigger analysis (build 2026121207)

Target: unmodified installed client
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(PE image base `0x140000000`). Analysis was headless Binary Ninja only
(`bn_open/bn_disasm/bn_hlil` over the installed exe) plus read-only capstone byte scans.
Nothing was patched, no client/server/settings/captures were modified, no process was run.
No player names, identifiers, messages or credentials are reproduced here.

Inputs: `.opencode-findings/chat-channels-deep-dive.md`, `.opencode-findings/character-data.md`
(their addresses may refer to an earlier build; every address below was re-derived in 2026121207).

## Executive summary

1. **`app+0x6215` is set by one arm of a huge internal event dispatcher.** The arm is selected by
   the 64-bit event ID `0x5042434853540004` = ASCII `PBCHST` + version `4`
   (`"PB" + "CHST"`, u48 string shifted left 16, OR version). It is compared in a binary search at
   `0x1402a8ced`-`0x1402a8cfa` inside function `0x14029cba0`-`0x1402c0f82` (PE `.pdata`).
2. **This selector is an event marker, not JSON.** The compared qword is dequeued from an internal
   event queue: record tag byte at `+0`, event ID at `+8`, record stride `0x120`, end sentinel
   `0xfe` (`0x14029f665`-`0x14029f6eb`). The JSON `type` string is consumed by a serde layer
   before this point; the JSON name never reaches this comparison.
3. **The ID vocabulary is a designed internal message/capability namespace**, e.g.
   `PBSTOP03`, `PBOPER06`, `PBHEAD03/04`, `PBOUTF03/04/05/06`, `PBDMSG03/04`, `PBCHLV03`,
   `PBCHBA04`, `PBCHES04`, `PBCHHM04`. Many IDs are enqueued together at `0x1402c24e0`.
4. **Interpretation (inference, not proof): `CHST` = "CHat STyled"**, i.e. the event produced
   when a `styled_chat` server message of a particular shape arrives. I could not locate the
   JSON-name -> event-ID mapping function, so this remains unverified.
5. **`app+0x6215` is monotonic per process.** A full `.text` operand scan finds exactly two
   instructions touching it: the read `0x14003fd6f` (chat send branch) and the write
   `0x1402acb71`. No zeroing exists, so once set it stays set for the session.
6. **publish_head_look** is `ClientMessage` tag `0x12`, sent from `0x1402b1227` once per realm
   join, only when the packed look differs from the last published one.
7. **outfit** (C>S) is `ClientMessage` tag `0x42`, sent from `0x1402f42f9` only when the current
   outfit differs from the last sent outfit (change detection, not periodic).
8. **Chat portrait source: unverified.** The `look` field of `styled_chat` is optional on the
   wire; `outfits` is the separate live appearance broadcast; `player_head_look` is the stored
   head look. I did not locate the chat portrait render path in the available time.

## (1) What sets `app+0x6215` at `0x1402acb71`

### The write and the dispatch chain

```
0x1402acb6c  mov rax, qword [rsp+0x70]        ; rax = app
0x1402acb71  mov byte [rax+0x6215], 0x1
0x1402acb78  jmp 0x1402a6fbe                  ; common continuation
```

Reached from the binary-search compare chain (BN disasm, verbatim):

```
0x1402a8cc7  mov rcx, 0x504242534e500003      ; "PBBSNP" v3
0x1402a8cd1  cmp rax, rcx
0x1402a8cd4  jle 0x1402aa47b
0x1402a8cda  mov rcx, 0x504242534e500004      ; "PBBSNP" v4
0x1402a8ce4  cmp rax, rcx
0x1402a8ce7  je  0x1402acbbc
0x1402a8ced  mov rcx, 0x5042434853540004      ; "PBCHST" v4
0x1402a8cf7  cmp rax, rcx
0x1402a8cfa  je  0x1402acb6c
0x1402a8d00  mov rcx, 0x5042444c4b550004      ; "PBDLKU" v4
0x1402a8d0a  cmp rax, rcx
0x1402a8d0d  jne 0x1402aa54b                  ; default
```

ID decomposition (verified against many IDs): `id = (u64 big-endian of 6 ASCII bytes) << 16 | version`.
For `PBCHST` v4: `0x504243485354 << 16 | 4 = 0x5042434853540004`; as big-endian text
`'PBCHST\0\4'`.

The compared value is loaded from the event record:

```
0x1402a559e  mov rax, qword [rsp+0x238]
0x1402a55a6  mov rcx, 0x50424f5045520005      ; first compare of the chain
```

and `[rsp+0x238]` is filled from the event queue:

```
0x14029f640  mov rdx, qword [rsp+0x90]        ; current record
0x14029f648  cmp rdx, qword [rsp+0x88]        ; end
0x14029f665  movzx esi, byte [rdx]            ; record tag
0x14029f668  cmp esi, 0xfe                    ; sentinel
0x14029f67f  mov r12, qword [rdx+0x8]         ; event ID
...
0x14029f6eb  mov qword [rsp+0x238], r12
```

The same record format (tag qword, ID at `+8`) is produced elsewhere, e.g. the event-batch
initializer `0x1402c24e0` (`mov qword [rsp+0x28], 0x48; mov qword [rsp+0x30], <PB id>;
call 0x1411a1a70`) and the realm-join block `0x1402b1080` (`PBBERD` v3, `PBHDIS` v3).

### Corroborating adjacent latches (same dispatcher)

Each arm latches a byte keyed by a feature family:

| arm | sets | event ID |
|---|---|---|
| `0x1402acb4a` | `[app+0x6213]=1` | `PBBNDR` v4 |
| `0x1402acb5b` | `[app+0x6212]=1` | `PBBLST` v4 |
| `0x1402acb6c` | `[app+0x6215]=1` | `PBCHST` v4 |
| `0x1402acbcd` | `[app+0x6211]=1` | `PBDMSG` v4 |
| `0x1402acbde` | `[app+0x620f]=1` | `PBGRAV` v4 |

`0x6211` is read only in the direct-message command handler (`0x14006962b`, `0x14006b441`,
inside `0x1400685e0`-`0x140073d0d`), which supports "latch = server has demonstrated this
message family". `0x6215` is read only in the chat send branch (`0x14003fd6f`), which chooses
`channel_chat` (tag `0x30`) over plain `chat` (tag `0x2e`).

### Can the local server trigger it with a known wire message?

- **Only wire-message candidate: `styled_chat`.** Under the `CHST = chat styled` reading, the
  event is the internal marker for an incoming `styled_chat`. The local server already sends
  `{"type":"styled_chat","from":...,"text":...,"global":...}` (`_re/server.py` reply, ~lines
  507-508) but without `look`.
- **Version/shape matters (unverified).** The ID carries version `4`; JSON has no explicit
  version, so the version must come from the message shape (which optional fields are present).
  Official captures show `styled_chat` with and without `style`/`look`; local captures show
  untagged `chat` from the client in sessions where the local server never echoed `look`.
- **Not proven:** the mapping from the JSON name/shape to `PBCHST` v4. I did not find the
  generated mapping code. `unverified: exact JSON shape that yields PBCHST v4`.

## (2) When the client sends `outfit` or `publish_head_look`

Both tag numbers come from the `ClientMessage` jump table at `0x142209e18` (index = tag-3,
entries are signed rel32 to the case block, dispatch pattern at `0x1411248a2`-`0x1411248c0`).

### publish_head_look (tag `0x12`)

```
0x141126ccf  ... serializer case (tag 0x12)
0x141126cfe  lea r9, [rel 0x14220f789]   ; "publish_head_look"
0x141126d22  lea rdx, [rel 0x14220f552]   ; "look"
0x141126d34  mov r9, rsi
0x141126d37  call 0x14125fd10            ; write u32
```

Sole send site in this build: `0x1402b1227` (inside `0x14029cba0`-`0x1402c0f82`):

```
0x1402b120a  cmp dword [rax+0x1878], 0x1
0x1402b1211  jne 0x1402b1220
0x1402b1218  cmp dword [rax+0x187c], esi   ; esi = packed look
0x1402b121e  je  0x1402b1261               ; already published -> skip
0x1402b1227  mov qword [rsp+0x8e0], 0x12
0x1402b1243  call 0x1411a1a70
0x1402b1251  mov dword [rax+0x1878], 0x1
0x1402b125b  mov dword [rax+0x187c], esi
```

Conditions:
- one-shot latch `app+0x39c0` (`0x1402b10fe`-`0x1402b110e`; also read at `0x1402b106c`);
- reached in the realm-join context: just before, a 0x24-byte (36-char) id is written at
  `[app+0x5570]`/`[app+0x5578]`/`[app+0x5580]` (`0x1402b0f95`-`0x1402b0fa7`) and events
  `PBBERD` v3 (`0x1402b1080`) / `PBHDIS` v3 (`0x1402b10ba`) are enqueued;
- the look is packed from the in-memory appearance bytes `[app+0xd7ec..0xd7f7]`
  (`0x1402b1124`-`0x1402b11da`, same bit layout as documented in `character-data.md`);
  beard bits are only included when `cl == 3` (`0x1402b11dc`-`0x1402b11ec`);
- skipped when the look equals the cached last-published value.

Captured traffic is consistent: one `publish_head_look` early after join
(`_re/captures/session-20261212-224756.log:273` in the earlier report's numbering).

### outfit (tag `0x42`)

```
0x141126d55  ... serializer case (tag 0x42)
0x141126d84  lea ..., [rel 0x14220fa90]  ; "outfit"
```

Sole send site: `0x1402f42f9` (function ending `0x1402f4389`):

```
0x1402f4208  movzx eax, word [rsi+0x6042]
0x1402f420f  cmp ax, word [rsp+0x92]
0x1402f4217  jne 0x1402f4272
0x1402f4219  movzx eax, byte [rsi+0x6046]
0x1402f4220  cmp al, byte [rsp+0x96]
...
0x1402f4258  mov eax, dword [rsi+0x5fd4]
0x1402f425e  cmp eax, dword [rsp+0x24]
0x1402f4262  je  0x1402f3ff8              ; unchanged -> skip
0x1402f4272  lea rcx, [rsi+0x680]
...
0x1402f42f9  mov qword [rsp+0x118], 0x42
0x1402f430d  call 0x1411a1a70
0x1402f431a  add rsi, 0x5fd0              ; commit sent outfit
```

Condition: the outfit candidate differs from the last-sent copy (words at `+0x6042`,
`+0x6044`, bytes `+0x6046`, `+0x6047`, dword `+0x5fd4`). It is change-driven, not periodic.
`outfit` (C>S, singular) is distinct from `outfits` (S>C, plural, live appearance of players).

## (3) Is `styled_chat.look` or `outfits` required for the chat portrait?

Established facts:

- `styled_chat.look` is optional on the wire: the serializer case for the chat family tests
  `Option<u32>` (`0x141127dde`-`0x141127eb0`, `look` name at `0x14220f552`).
- `outfits` (S>C) carries `players:[{id, outfit:{held, armor, shield, shield_out, back, look, left}}]`
  and is the live appearance broadcast (`character-data.md`).
- `player_head_look` (S>C) carries a stored head look (`{owner, look|null}`), and
  `publish_head_look` uploads the local one.

What I could not establish: the chat portrait render path (which of these it reads).
`unverified: chat portrait data source`. What can be said with the evidence available: most
official `styled_chat` lines in captures have no `look` (earlier aggregate: ~1159 with/without
`style`/`look`), so if a portrait appears for them it cannot come from the chat message itself
and must come from the player appearance cache (`outfits`/`player_head_look`). This is an
inference, not proof.

## Proposed safe server changes (no leaks, no new messages)

1. **`styled_chat` shape parity (to test the latch):** in the existing `styled_chat` reply,
   echo the same optional fields the official server echoes for a normal chat line - at minimum
   `look` (packed u32, available from the sender's last `channel_chat.look` or `outfit`),
   and `global`/`friends` exactly as already routed. Do not add new message types and do not
   change text, sender or routing.
2. **Test incrementally:** `styled_chat` is an internally-tagged enum with fixed shapes; an
   unknown field can fail deserialization of the whole frame. Add one optional field at a time
   and capture whether the client switches from `chat` to `channel_chat`. If it does, the
   `PBCHST` latch hypothesis is confirmed; if not, revert - the version may encode something else.
3. **Keep `app+0x6215` out of server control otherwise:** the server has no direct lever; its
   only influence is the shape of messages it sends (no server-only way to set the flag).
4. **Head look:** accept `publish_head_look` (tag `0x12`, field `look` u32) and answer
   `player_head_look {owner, look}`; the client already sends it once after join when changed.
5. **Outfit:** handle the incoming `outfit` message (tag `0x42`) and broadcast the existing
   `outfits` message to other players; never echo it into chat.
6. **Untagged chat:** keep the existing fail-closed default; do not infer a channel from text.

## Uncertainty / limits

- `unverified`: JSON name/shape -> `PBCHST` v4 mapping. I found no table of these IDs in
  `.rdata`; they are compile-time constants materialized in code, and the deserializer that
  produces the event record was not located.
- `unverified`: meaning of the version suffix (`4`). It likely encodes a message shape
  (optional fields), but no proof.
- `unverified`: chat portrait data source.
- BN's HLIL for the 83 KB dispatcher is incomplete (5013 lines, truncated mid-function), so
  conclusions use disassembly, not HLIL.
- The full-`.text` scan for `[app+0x6215]` operands is a linear disassembly; embedded data can
  desync it, so "only two references" is strong but not absolute proof.
- Static only: no dynamic run, no client/server interaction, no capture was taken or edited.

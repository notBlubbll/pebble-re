# PBCHST v4 producer / capability analysis (build 2026121207)

Target: unmodified installed client
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(image base `0x140000000`). Headless Binary Ninja (`bn_open`/`bn_disasm`) over the installed
exe plus read-only capstone/byte scans and a small register emulator for one straight-line
function. Nothing was patched, no client/server/settings/captures were modified, no process ran.
No client names, player IDs, message text or credentials are reproduced.

This file only records NEW work; it does not repeat the prior report except where it must be
corrected.

## Executive summary

1. **The PB IDs are an internal protocol-message/event vocabulary, not JSON strings.** Records
   in the app event queue are `{u8 tag at +0; u64 id at +8; payload at +0x10/+0x18/+0x20; stride
   0x120; 0xfe = end}` (consumer loop `0x14029f640`-`0x14029f6eb`). The id decomposes as
   `u48 ASCII << 16 | u16 version`, e.g. `PBCHST` v4 = `0x5042434853540004`.
2. **`PBCHST` v4 is the only thing that latches `app+0x6215`** (arm `0x1402acb6c`, write
   `0x1402acb71`), and the arm consumes no payload - it is a pure capability marker. `0x6215`
   is read only by the chat send branch `0x14003fd6f`.
3. **`PBCHST` v3 is granted by the local baseline capability batch**, but **v4 is not**:
   function `0x1402c24e0` enqueues (tag `0x48`) a long list of message IDs on reset paths;
   emulating it shows `PBCHST` v3 at `0x1402c28d7` (built at `0x1402c28ba` from `PBCHBA03`),
   and no v4. So the v4 grant must come from a different, server-dependent path.
4. **The v4 grant site was not located.** `0x5042434853540004` is materialized exactly once in
   the whole image (`0x1402a8ced`, the comparison). A full scan of 118 `PB*` 64-bit bases found
   no `lea`/`add` that constructs it either. IDs are built from bases with `lea/add` at runtime
   (several examples below), so an immediate search cannot rule out a producer, but no
   candidate was found.
5. **Capability negotiation is better supported than "derived event from styled_chat"**, but
   the question is not closed: the v4 arm is payload-free, v3 is baseline while v4 is not, and
   the same latch block keys other feature flags to other message families. The exact JSON
   message/shape that upgrades v3 -> v4 remains `unverified`.
6. **`publish_head_look`/`outfit` send conditions are confirmed** (section 3).

## 1. Event record format and dispatch (new evidence)

Consumer loop in the 83 KB handler `0x14029cba0`-`0x1402c0f82`:

```
0x14029f640  mov rdx, qword [rsp+0x90]     ; current record
0x14029f648  cmp rdx, qword [rsp+0x88]     ; end
0x14029f665  movzx esi, byte [rdx]         ; tag
0x14029f668  cmp esi, 0xfe                 ; end sentinel
0x14029f67f  mov r12, qword [rdx+0x8]      ; event/message id
0x14029f683  mov r15, qword [rdx+0x10]
0x14029f687  mov rbp, qword [rdx+0x18]
0x14029f68b  movzx ebx, byte [rdx+0x20]
0x14029f6c7  mov byte [rsp+0x230], sil     ; tag saved for dispatch
0x14029f6eb  mov qword [rsp+0x238], r12    ; id saved for dispatch
```

Tag dispatch (`0x1402a6fbe`/`0x1402a01bc`, table `0x141f2d018`/`0x141f2bfb8`, 0x81 entries)
selects the id chain at index `0x55` (`0x1402a559e`), where the id is compared against the
sorted table of `PB*` constants (binary search; `PBCHST` v4 at `0x1402a8ced`).

## 2. Producer / enqueue paths of `0x5042434853540004`

### What was proven

- **Single materialization:** byte/exact-imm64 scans over the whole image find
  `0x5042434853540004` only at `0x1402a8ced` (consumer comparison). No `.rdata` occurrence.
- **No construction from PB bases:** I collected all 118 `movabs` immediates with the `PB`
  prefix (`imm >> 48 == 0x5042`) in `.text` and searched for `lea r,[r+disp32]` and
  `add r,imm32` whose displacement equals `target - base` for each base. Only the already
  known baseline instruction `0x1402c28bd` (`add r14,0x11130000`, `PBCHBA03` -> `PBCHST03`)
  matched (for a different target). Nothing builds v4.
- **Baseline batch:** `0x1402c24e0` (called from `0x1402ada19` in the handler and
  `0x140327759` in a connection-teardown path) enqueues 72 events with tag `0x48`. Emulated
  sequence starts `PBSTOP03, PBSTOP0100, PBWHOM03, PBSTRM01, PBDLKU03, ...` and contains
  `PBCHST03` at `0x1402c28d7` but never `PBCHST04`. Adjacent examples of runtime ID
  construction: `0x1402c2686` (`PBCHBA03 + 0x3120000 = PBCHES03`), `0x1402c28ba`
  (`PBCHBA03 + 0x11130000 = PBCHST03`).
- **v4 arm is payload-free:** `0x1402acb6c` only does `mov rax,[rsp+0x70]` /
  `mov byte [rax+0x6215],1` / `jmp 0x1402a6fbe`. The record payload (`+0x10/+0x18/+0x20`)
  is never read in that arm.
- **`0x6215` is monotonic:** full `.text` operand scan finds only `0x14003fd6f` (read) and
  `0x1402acb71` (write); no clearing exists.

### Interpretation (explicitly inference)

The mechanism is a capability/feature-level table: the client holds a per-feature level
(`PBCHST` v3 baseline, v4 newer), and only v4 turns on the rich `channel_chat` sender. One
plausible upgrade source is an inbound `styled_chat` whose shape includes the newer optional
field (e.g. `look`), but this is **not proven**: the JSON-name/shape -> `PBCHST` v4 mapping was
not found, and no wire message can currently be shown to set the latch.
`unverified: producer of PBCHST v4; whether it is styled_chat-derived or negotiated`.

## 3. Send conditions for `publish_head_look` and `outfit` (confirmed)

`ClientMessage` jump table `0x142209e18` (index = tag-3) gives the tags.

### publish_head_look - tag `0x12`

Serializer case `0x141126ccf` (`"publish_head_look"` at `0x14220f789`, field `"look"` at
`0x14220f552`, u32 write at `0x141126d37`). Sole send site `0x1402b1227`:

```
0x1402b120a  cmp dword [rax+0x1878], 0x1
0x1402b1211  jne 0x1402b1220
0x1402b1218  cmp dword [rax+0x187c], esi    ; esi = packed look
0x1402b121e  je  0x1402b1261               ; unchanged -> skip
0x1402b1227  mov qword [rsp+0x8e0], 0x12
0x1402b1243  call 0x1411a1a70
0x1402b1251  mov dword [rax+0x1878], 0x1
0x1402b125b  mov dword [rax+0x187c], esi
```

Conditions: realm-join context (a 0x24-length id is written at `[app+0x5570]` just before,
`0x1402b0f95`); one-shot latch `app+0x39c0` (`0x1402b10fe`-`0x1402b110e`); and the look
(encoded inlined from `[app+0xd7ec..0xd7f7]`, `0x1402b1124`-`0x1402b11da`; beard only when
`cl == 3`) must differ from the last published value.

### outfit (C>S, singular) - tag `0x42`

Serializer case `0x141126d55` (`"outfit"` at `0x14220fa90`). Sole send site `0x1402f42f9`:

```
0x1402f4208  movzx eax, word [rsi+0x6042]
0x1402f420f  cmp ax, word [rsp+0x92]
0x1402f4217  jne 0x1402f4272
...          ; +0x6044, +0x6046, +0x6047, dword +0x5fd4 compared
0x1402f42f9  mov qword [rsp+0x118], 0x42
0x1402f430d  call 0x1411a1a70
0x1402f431a  add rsi, 0x5fd0              ; commit as last sent
```

Change-driven only: sent when the candidate outfit differs from the last-sent copy. This is
distinct from `outfits` (S>C plural broadcast).

## 4. Chat portrait source

`unverified`. What is established: `styled_chat.look` is an optional u32 by schema (serializer
`Option` test `0x141127dde`-`0x141127eb0`); `outfits` (S>C) is a separate full-appearance
broadcast; `player_head_look` is the stored head look. The chat-related handler chain
`0x14031636b` processes `PBCHLV`/`PBCHBA`/`PBCHES`/`PBCHHM` and sets UI state bytes (e.g.
`0x1403163bd  mov byte [rsi+0x52c5], 1`), but no `PBCHST` arm is present there, and the
portrait renderer was not traced. `PBCHST` v4 has no payload use in its arm, so the portrait
cannot come from that arm's event payload.

Note on captures: `styled_chat` with `look` and without `look` both occur across the capture
files; the earlier claim that most official `styled_chat` lines lack `look` is retracted - the
with/without aggregate did not establish it, and an independent scan of one session found
`look` on all 436. The currently modified official MITM (creative mode) is not treated as
transparent.

## 5. Proposed safe server changes

1. Do not invent new message types for the chat latch. Keep `styled_chat` shape parity with the
   official server and test whether echoing `look` in `styled_chat` changes the client from
   `chat` to `channel_chat` (one optional field at a time; the enum is internally tagged and an
   unknown field can fail the whole frame).
2. Keep routing as-is: `channel_chat.friends:true` fail-closed or friends-only, `global:true`
   to all joined players, `global:false` realm-scoped, `direct_chat` recipient-only.
3. Accept `publish_head_look {look:u32}` and answer `player_head_look {owner, look}`; accept
   the incoming `outfit` message and rebroadcast the existing `outfits` to other players.
4. Never infer a chat channel from text; the untagged `chat` frame carries no channel.

## 6. Uncertainty

- `unverified`: the producer/enqueue site of `PBCHST` v4 and the JSON message/shape that
  upgrades v3 -> v4.
- `unverified`: chat portrait data source and render path.
- HLIL of the 83 KB handler is truncated; conclusions use disassembly.
- The tag/id dispatch tables were scanned with signed rel32 semantics; a table entry outside
  the scanned range cannot be excluded.
- Static only; no dynamic confirmation was performed and the modified official capture was not
  used as ground truth.

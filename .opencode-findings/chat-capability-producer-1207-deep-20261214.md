# Chat-capability producer (`PBCHST` v4 / `app+0x6215`): record pipeline and decisive-test design (build 2026121207)

Target: unmodified installed client
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, sha256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
image base `0x140000000`). Static only: read-only PE/capstone/Binary Ninja analysis of that exe,
plus metadata-only greps of private captures (type names and counts only). Nothing was
patched, no client/server/settings/captures were modified, and no process was started or
attached to. No player name, id, token, message text or appearance value is reproduced.

This file adds to `chat-capability-negotiation-1207.md`,
`chat-capability-producer-1207.md`, `chat-channels-ui-wire-1207-followup.md`,
`chat-channels-deep-dive.md` and `supporter-protocol.md`. Prior facts are restated only when
the new evidence touches them. Every address below was re-derived in this exact 1207 exe.

## Executive summary

1. **New structural link: the `PBCHST` v4 record is not enqueued by the local capability
   code; it arrives in the 0x120-byte record stream consumed by the dispatcher.** The chain is
   JSON frame -> codec `0x140968700` -> `0x1409e89e0` -> `0x140a3d4c0` -> MPSC push
   `0x140a336c0` -> dispatcher `0x14029cba0`. The codec writes the record id (the qword the
   dispatcher later compares at `0x1402a8cf7`) into its output struct at `[r14]`; the record
   tag `0xff` and the 0x120 record envelope are assembled at `0x1409e8abf`-`0x1409e8ac4`.
2. **No literal producer exists.** A full scan of `.text` for immediate tag-`0x48` stores
   finds 108 sites; the tag-`0x48` records that can be produced are the baseline capability
   batch (`0x1402c24e0`), `FIXTURE` v1 (`0x1402b095a`), `PBBERD` v3 (`0x1402b10b1`),
   `PBHDIS` v3 (`0x1402b10e3`) and `PBMUSE` v1 (`0x1402b4f26`). None is `PBCHST` v4.
   `PBSTOP` v`0x101` is pushed on a separate queue path (`0x1408fdc00`, callers
   `0x1402a4916` / `0x1402b0695`).
3. **No mask-based v3 -> v4 recomputation exists.** None of the 64-bit masks that would keep
   the ASCII base and replace the version (`0xffffffffffff0000`, `0xfffffffffffffffc`,
   `0xfffffffffffffffb`, `0xfffffffffffffff8`) occurs anywhere in `.text`. The only
   materialisation of the v4 id is still the consumer compare immediate at `0x1402a8cef`.
4. **The server does not transmit the id literally in observed captures.** A metadata-only
   byte scan of `_re/captures/*` found zero occurrences of `PBCHST` or
   `5042434853540004`. One very large capture could not be whole-file scanned
   (`MemoryError`), so that file is `unverified`, not proven clean.
5. **Supporter-family messages are not the observed discriminator.** `supporter_chat`,
   `supporter_direct_chat`, `supporter_reward` and `tier_cape` occur zero times in every
   capture and local-profile log scanned. For reference, the `ServerMessage` variant for
   `supporter_chat` is `0x3e` (its payload parser is `0x140697f30`); `styled_chat` is `0x3f`
   (`0x140699030`).
6. **Best-supported hypothesis (not proof):** the v4 id is produced by the codec from the
   shape of a server chat/appearance message. Official sessions always carry `styled_chat`
   with `look`, plus high-volume `player_head_look` and `outfits`; local sessions carry
   `styled_chat` without `look` and almost no appearance traffic. This is correlation only.
7. **Decisive safe test:** a fresh-process, isolated client+server run with a conditional
   debugger breakpoint on the codec id store / latch write, logging only the last server
   message type and boolean field presence. Exact controls are in section 7. Blocker:
   dynamic instrumentation is outside this research-only pass and needs explicit approval.

## 1. Record pipeline (new evidence)

The dispatcher consumes records of stride `0x120` with tag at `+0`, id at `+8`
(`chat-channels-ui-wire-1207-followup.md:24-33`). The new trace connects that record back to
the JSON codec:

- `0x1409e89e0` copies the frame into a 0x100-byte buffer and calls the codec
  `0x140968700` (`0x1409e8a49`).
- The codec returns a 0x28-byte result at `[rsp+0x48]`. `0x1409e8a4e` loads its first qword,
  `cmp r14, -1` treats it as an `Option` discriminant, and `0x1409e8abf` sets the record tag:
  ```
  0x1409e8ab8  mov byte ptr [rsp + 0x90], bl
  0x1409e8abf  mov byte ptr [rsp + 0x70], 0xff
  0x1409e8ac4  mov rax, qword ptr [rsp + 0x40]
  ```
- `0x140a3d4c0` receives that record and, for channel 1, calls the MPSC push
  `0x140a336c0` (`0x140a3d515`):
  ```
  0x140a338d2  movzx ebp, byte ptr [rsi]
  0x140a338d8  lea rcx, [rsp + 0x2a]
  0x140a338e3  mov rdx, rsi
  ```
  `0x140a336c0` copies one tag byte plus `0x11f` payload bytes, i.e. the 0x120 record.
- The dispatcher `0x14029cba0` is the consumer of that queue
  (`0x14029f640`-`0x14029f6eb`).

Consequence: the `PBCHST` v4 id at record `+8` is the codec's returned `Option<u64>` value
(record `+8` = codec output `+0`), written by the codec at `[r14]`. It is not a value the
dispatcher or the capability batch invents locally.

## 2. Literal tag-`0x48` producers (complete scan)

Scan of `.text` for the two encodings of an immediate qword store of `0x48` to a stack slot
(`48 c7 84 24 <disp32> 48 00 00 00`, `48 c7 44 24 <disp8> 48 00 00 00`): 108 sites.
Mapping each to the next call of the submit function `0x1411a1a70` within 0x400 bytes gives:

| record | id stored | site |
|---|---|---|
| baseline capability batch | `PBSTOP` v3/v0x100, `PBWHOM` v3, ... `PBCHST` v3 ... | `0x1402c24e0`-`0x1402c2ef2` |
| fixture/debug event | `FIXTURE` v1 (`0x4649585455524501`) | `0x1402b095a` |
| realm boundary | `PBBERD` v3 | `0x1402b10b1` |
| realm boundary hide | `PBHDIS` v3 | `0x1402b10e3` |
| music event | `PBMUSE` v1 | `0x1402b4f26` |

`PBCHST` v3 is built as `PBCHBA` v3 + `0x11130000`:
```
0x1402c267c  movabs r14, 0x5042434842410003
0x1402c28ba  add r14, 0x11130000
0x1402c28d7  call 0x1411a1a70
```
No site adds the extra 1 that would make v4. A separate register-held-tag check (any
`mov ..., 0x48` in the 40 instructions before each of the 219 `0x1411a1a70` call sites) found
only the same baseline/dispatcher sites, so no hidden tag-`0x48` producer was missed by the
immediate-store pattern.

`0x1408fdc00` is a different (0x100-byte message) push; its only callers are
`0x14028c85b`, `0x1402a4916`, `0x1402b0695` and the forwarding tail inside `0x1411a1a70`
(`0x1411a1bba`). The first three push `PBSTOP` v`0x101` or a copied record, not `PBCHST` v4.

## 3. No version-mask recomputation

If code upgraded a v3 record to v4 by masking, one of these 64-bit immediates would appear:

| mask | purpose | occurrences in `.text` |
|---|---|---|
| `0xffffffffffff0000` | keep ASCII base, clear version | 0 |
| `0xfffffffffffffffc` | clear low 2 version bits | 0 |
| `0xfffffffffffffffb` | clear bit 2 | 0 |
| `0xfffffffffffffff8` | clear low 3 bits | 0 |

This extends the earlier immediate/arithmetic negatives (`chat-capability-negotiation-1207.md:40-43`)
with the specific masks a v3 -> v4 rewrite would need. A multi-step rewrite using other
masks cannot be excluded, but no simple one exists.

## 4. Captures do not carry the id

Whole-file byte counts over readable `_re/captures/*`:

- `PBCHST`: 0 in every file scanned.
- `5042434853540004`: 0 in every file scanned.
- `CHST`: nonzero counts, but all are substrings of unrelated longer strings/bytes; the same
  metadata scan is why this is reported only as a raw-byte caveat, not as evidence.

One large capture failed with `MemoryError` during a whole-file read and is therefore
`unverified`. No capture content was printed.

Metadata-only type counts (no payload) show why the supporter family is not the discriminator:

- `supporter_chat`, `supporter_direct_chat`, `supporter_reward`, `tier_cape`: **0 in all
  scanned captures and local-profile logs**.
- Official sessions: `styled_chat` (with `look` in the sampled transparent session), high
  `join_leave`, `player_head_look`, `outfits`, and `channel_chat`.
- Local sessions: `styled_chat`, `outfits`, `name_styles` also occur, but the sampled local
  `styled_chat` frames lacked `look`, and `player_head_look`/`join_leave` are absent or rare.

The local server does send `styled_chat` (`_re/server.py:649`, `:740`, `:747`), so "the local
server never sends styled_chat" would be false; the difference is shape/field presence, not
type presence.

## 5. ServerMessage variant mapping (new, for reference)

The type matcher `0x14112f6e0` assigns variant bytes. Delta-decoded comparisons:

- `supporter_chat` -> variant `0x3e`:
  ```
  0x14112f8fe  movabs rcx, 0x6574726f70707573   ; "supporte"
  0x14112f90b  movabs r9, 0x746168635f64656c    ; "led_chat"
  0x14112f915  add r9, 0xe0008                  ; -> "ter_chat"
  ```
  The two overlapping 8-byte compares spell `supporter_chat`; the handler is
  `0x141129d88` -> payload parser `0x140697f30`.
- `styled_chat` -> variant `0x3f`; the per-variant jump table is
  `0x14220a070` (`0x141129836` `lea rcx, [rip + 0x10e0833]`), entry `0x3f` =
  `0x14112a426` -> payload parser `0x140699030`.

This mapping is exact for the two strings quoted; it does not by itself say which variant
sets `app+0x6215`.

## 6. Hypothesis vs proof

Proven:

- The v4 id is consumed from the 0x120 record stream and is the codec's returned id.
- The only image occurrence of the v4 id is the compare immediate `0x1402a8cef`; the only
  branch to the latch arm is `0x1402a8cfa` (rel32 scan of `E8`/`E9`/`0F 8x`: exactly one hit).
- The latch `[app+0x6215]` is monotonic per process and is read only by the chat send branch.
- Literal tag-`0x48` producers are enumerated and none is `PBCHST` v4.

Hypothesis (not proof):

- The codec derives the id from the JSON message variant/shape. The official/local
  correlation points at a chat/appearance shape difference (`styled_chat.look`, real sender,
  `player_head_look`, `outfits`), but no single field has been shown to change the id.
- The low 16 bits may be a field bitmask rather than a linear version; both fit the data
  (`chat-capability-negotiation-1207.md:66-80`).

`unverified`: the exact JSON message and field combination that makes the codec return
`0x5042434853540004`.

## 7. Safe decisive test (recommended, requires approval)

Do not attach to the active official/local clients. Use a fresh process and separate
ports/directories; the latch is per process and survives reconnects
(`chat-capability-negotiation-1207.md:44-46`).

Controls:

1. Fresh client process per run; fresh `PEBBLE_SAVES` and `PEBBLE_STATE_DIR`; separate local
   server port (e.g. 28445) and separate transparent recorder port (e.g. 28446). No active
   server/proxy is restarted or touched.
2. Recorder logs only frame type names and boolean key presence; never text, names, ids,
   tokens or appearance values.
3. One variable per run, everything else identical:
   - A (baseline): local server unchanged; send one ordinary chat.
   - B: a `styled_chat` with a non-empty real sender and **no** `look`.
   - C: a `styled_chat` with the client's own genuinely reported `look` (from its own
     `publish_head_look`/`outfit`) and no synthetic appearance.
   - D: the `player_head_look` exchange only.
   - E: `outfits` including the client's own entry only.
   - F: join the Hall before home, no other change.
4. Observable: the first C>S ordinary chat type (`chat` vs `channel_chat`) **and** a
   conditional debugger breakpoint on the codec id store / latch write
   (`0x1402acb71`, or `0x1409689da` with `[r14] == 0x5042434853540004`). At the hit, record only
   the last S>C message type and which optional keys were present.
5. Treat only `chat` vs `channel_chat` as the binary outcome. A run that resumes a connection
   is invalid for the test because of the monotonic latch.

Blocker: this pass is research-only; running an isolated client under a debugger needs
explicit user approval. Static identification of the producer is exhausted without it.

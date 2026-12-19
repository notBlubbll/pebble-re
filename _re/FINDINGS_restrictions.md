# Pebble client restrictions — source and server-side override

Target: `Pebble.exe` build **2026121207** (`%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046…535610`), the same build the live proxy session ran.
Live evidence: `_re/captures/session-20261214-111937.log` (11:21–12:07, your session).

Address convention: image-base VAs (`0x140……`). Two scans are cited:
- **byte-true** addresses from `flag_scan.py` (displacement-pattern scan, multi-start decode) — authoritative.
- the whole-function dumps (`fn_apply.txt`, `fn_dispatcher.txt`) drifted −0x400 in places
  because linear-sweep misaligned past a data byte; their jump targets are still correct
  relative to each other. Where both appear, the byte-true address is quoted.

---

## 1. Short answer

**The client's restrictions are not one check — they are a set of per-feature capability
flags in one big client-state struct, plus a few item/realm checks.** Each flag is read by a
command gate and written by exactly one kind of producer:

| restriction | flag (client struct offset) | gate reads it at | written by |
|---|---|---|---|
| operator commands (`/gamemode`,`/tp`,`/op`,`/deop`,`/kick`,`/ban`) | `+0x5ec8` (level), `+0x5ecb` (operator-record latch) | `0x140068b9a`, `0x140068e7f`, `0x140068eb2` | `operator` wire msg → **PBOPER** v6 arm (`0x1402acbef`, sets `+0x5ecb`); the level itself comes from the parsed value via switch arm 0 (`0x1402aa59a`) |
| fly (`/fly`) | `+0xee11` | `0x14006e3b3` | game-mode apply (`game_mode` msg), mode 1/2 set, 0 clears |
| fly toggle state | `+0xe6e1` | `0x14006e3c3` | `/fly` handler toggles it (`0x14006e3cf`) |
| mirror capability (`/tpa`,`/visit`) | `+0x3bc0` | `0x14006a08c` (dispatch gate), `0x1400df829`, `0x1400e00bd` | **PBFRTV v4** record arm (`0x1402acc66`) |
| DM capability (`/msg`,`/r`) | `+0x6211` | `0x14006962b`, `0x14006b441` | **PBDMSG v4** record arm (`0x1402acbd2`) |
| test-realm / server-owner (`/test`) | `+0x3790` | `0x140069999` | **PBTEST v4** record arm (`0x1402acc49`) |
| kick/ban gate | `+0x5eca` | `0x140068ba6` | **PBMODE v4** record arm (`0x1402acb9f`) |
| chat channel selector | `+0x6215` | send branch `0x14003fd6f` | **PBCHST v4** record arm (`0x1402acb71`) |
| parser route (`== -1` alt route) | `+0x39c8` | ~248 sites | internal |

Plus two non-flag restrictions:
- **`/home`, `/tpa`** also accept **inventory item `0x1f4` (Magic Mirror)** as an alternative
  to their capability check. `/tpa` reads the byte flag `+0x3bc0` (`0x1400df829`) and falls
  back to the item; `/home` instead tests the mirror-state dword `+0x3bc8 == 1`
  (`0x140069d61`) and falls back to the item (`0x140069d81`).
- **creative inventory** requests are limited client-side before the packet is sent, and the
  **server** additionally rejects some stacks (see §4).

**Can a server-side answer override them?** For the flags yes — they are written by the
server-message state applier, and your proxy already proves two of them live (`operator`,
`game_mode`). For `/give` specifically, **no**: `/give` is a pure client-side command with no
server round-trip, so there is no server answer to override anything — and it carries no
client gate either. Details and the full record table below.

---

## 2. Where the restrictions live (the applier function)

All the capability-flag writes are in **one function, `0x14029cba0..0x1402c0f82`** (148 KB,
27 847 instrs), called from exactly one site (`0x140255364`). It is the server-message
**state applier**: it decodes an incoming record and mutates the client struct.

Two dispatch mechanisms inside it:

1. **Record-tag dispatch** — an ordered compare chain over packed 8-byte record tags
   (`movabs rcx, 0x5042xxxxxx00vv; cmp rax, rcx; je <arm>`). Each tag is six ASCII chars
   + NUL + a version byte, e.g. `0x5042434853540004` = `"PBCHST\0"` v4.
2. **A 4-case switch** (`lea ecx,[rsi-0x58]; cmp ecx,3; ja; jmp rax`) whose arm 0 copies a
   parsed byte into the **op flag**: `mov byte ptr [rcx+0x5ec8], al` at **`0x1402aa59a`**.

Byte-true write sites (`flag_scan.py`, re-verified instruction-by-instruction):

```
[W] 0x1402aa59a: mov byte ptr [rcx + 0x5ec8], al   <- op flag, from parsed value
[W] 0x1402acbf4: mov byte ptr [rax + 0x5ecb], 1    <- PBOPER v6 arm (latch, not the level)
[W] 0x1402acb9f: mov byte ptr [rax + 0x5eca], 1    <- PBMODE v4 arm
[W] 0x1402acc49: mov byte ptr [rax + 0x3790], 1    <- PBTEST v4 arm (test owner)
[W] 0x1402acc66: mov byte ptr [rax + 0x3bc0], 1    <- PBFRTV v4 arm (mirror capability)
[W] 0x1402acbd2: mov byte ptr [rax + 0x6211], 1    <- PBDMSG v4 arm (DM capability)
[W] 0x1402acb71: mov byte ptr [rax + 0x6215], 1    <- PBCHST v4 arm (chat channel)
```

The fly flag is written elsewhere, in the **command dispatcher** `0x1400685e0..0x140073d0d`:
game-mode apply sets/clears it (`0x14006eb13` `mov byte[rax+0xee11],0`; `0x14006eb85`
`mov byte[rax+0xee11],bl`), and `/fly` toggles `+0xe6e1` at `0x14006e3cf`.

### Decoded record tags (from the compare chain)

```
PBOPER  v6   operator            -> 0x5ecb = 1 (latch); parsed value goes to switch arm 0 -> 0x5ec8
PBMODE  v4   game mode           -> 0x5eca = 1
PBTEST  v3/4 test realm          -> 0x3790 = 1   (v4 arm; v3 falls to the generic path)
PBCHST  v4   chat channel state  -> 0x6215 = 1   (docs/mods/CHAT_RESEARCH.md confirms)
PBBSNP  v3/4                     -> 0x6210 = 1
PBTIER  v4                       -> 0x620c = 1
PBDMSG  v4                       -> 0x6211 = 1   (DM capability)
PBFRTV  v4   mirror capability   -> 0x3bc0 = 1   (v3 falls to the generic path)
PBDLKU  v4                       -> 0x577c = 1
PBSHOP  v3/4, PBOUTF v4/5/6, PBPSHW v3/4, PBPTSH v4, PBPEEK v4, PBABOU v2,
PBAUCT v6, PBBNDR v3/4, PBBDS v3/4, PBBOTL v4, PBDSMG v4, PBDRMG v4,
PBGRAV v4, PBHEAD v4, PBMOTN v4, PBMILE v4, PBTLMT v4,
PBLRST v4, PBMATL v4, PBSTOP v4/5/255, PBMOTN, ...
```

The arms that set **mirror (`0x3bc0`)** and **DM (`0x6211`)** are in the same chain and are
fed by **`PBFRTV` v4** (`je` at `0x1402a8dae`) and **`PBDMSG` v4** (`je` at `0x1402aa4bf`)
respectively; test-owner is fed by **`PBTEST` v4** (`0x1402a9ccb`), kick/ban by **`PBMODE` v4**
(`0x1402a9d8b`) and the chat selector by **`PBCHST` v4** (`0x1402a8cfa`). However — as
`docs/mods/CHAT_RESEARCH.md` and `docs/protocol/PROTOCOL.md` already state — the **wire message that produces
these PBxxxx records is not yet verified**; the tags above are the internal record tags, and no
JSON message has been shown to reach these arms. So: the server *can* set them (the applier
trusts the record), but no specific wire message has been proven to carry them yet.

---

## 3. `/give` — client-side, ungated, no server answer

Dispatcher arm: `cmp dword ptr [r14], 0x65766967` ("give") at **`0x14006a6c0`** →
`je 0x14006bdb4`. The arm is two instructions:

```
0x14006bdb4: mov rcx, rsi
0x14006bdb7: mov r8,  [rsp+0x40]
0x14006bdbc: call 0x14007b240      <- give handler
0x14006bdc1: jmp  0x14006c761      <- epilogue
```

The same arm is also reached from the first-character dispatch on `'i'` (`0x14006a03c`
`jmp 0x14006bdb4`).

No flag gate on the arm (matches `docs/mods/COMMANDS.md`: "no specific gate identified").
The handler `0x14007b240..0x14007d4fb` (0x22bb bytes, 2 028 instructions by linear sweep,
80 call sites / 32 distinct callees) is all inventory/string/allocation helpers — it never
reads `+0x5ec8`, `+0x3790`, `+0x3bc0`, `+0x39c8` or `+0xee11`, never calls the message
encoder `0x140df5120` or the send wrapper `0x140defc42`, and **never sends a packet**.
(The `@<material-id>` form is real: the handler tests for `'@'` at `0x14007b6d4` before
parsing the numeric id.) So `/give` mutates the local inventory only.

Consequence for your question: there is **no server-side answer to `/give`** to override
anything, and `/give` has **no client restriction** to override. Its only server interaction
is indirect: the item persists only if a later `save_progress` is accepted.

---

## 4. What the live session actually hit (your capture)

From `session-20261214-111937.log`:

- `11:21:06 S>C {"type":"operator","op":false}` → proxy rewrote to `op:true`.
  **The official server said you are NOT an operator; the proxy overrode the client flag.**
- `11:21:19 C>S {"type":"set_game_mode","mode":"creative"}` → proxy injected `game_mode`.
- `11:21:30` and `11:59:27` `C>S {"type":"creative_stack","item":5,"count":64}` →
  `S>C {"type":"error","message":"That stack is unavailable in live creative mode."}`
  (twice). That string is **not in the client** — it is a server-side check. The client also
  limits which items it will request before sending (docs/protocol/PROTOCOL.md).
- `11:29:02 C>S {"type":"op_teleport","player":"DaviMinion007"}` — an operator command the
  client allowed *because* the proxy set the op flag; no server reply captured.
- **577 × `progress_rejected {"reason":"invalid account checkpoint"}`** vs 2 ×
  `progress_saved`. Nearly every progress upload was rejected this session — so items gained
  via `/give`/creative mostly did **not** persist.

---

## 5. Verdict on "overwritten by server-side answers"

- **Operator flag (`+0x5ec8`)** — YES. Server `operator` message (PBOPER v6 record; the parsed
  value reaches switch arm 0 at `0x1402aa59a`) writes it; your proxy already flips it. This is
  the cleanest server-overridable restriction.
- **Game mode / fly (`+0xee11`,`+0xe6e1`)** — YES. Server `game_mode` message drives the
  dispatcher's mode-apply path.
- **Test-owner (`+0x3790`), mirror (`+0x3bc0`), DM (`+0x6211`), chat (`+0x6215`), kick (`+0x5eca`)**
  — the applier writes them from `PBTEST` v4 / `PBFRTV` v4 / `PBDMSG` v4 / `PBCHST` v4 /
  `PBMODE` v4 records, so a server that emits the matching record can set them; but the
  producing wire message is unverified for these (only PBOPER/PBMODE/PBCHST have a
  known/likely wire source). `welcome.mirror` exists (serde field list for
  `ServerMessage::Welcome`, 6 elements) but no evidence ties it to the `PBFRTV` arm, so it is
  not shown to bypass the `/tpa` item check.
- **`/give`** — NO server answer exists; it is client-local and ungated. Nothing to override.
- **creative_stack** — the restriction is split: client-side item whitelist + server-side
  "unavailable in live creative mode" availability check. The server's `error` reply does not
  change any client flag.

Practical upshot while connected through the proxy: the server (via the proxy) can already
override the **operator** and **game-mode/fly** restrictions. The remaining latches
(mirror/DM/test-owner) are settable by the applier but have no confirmed wire producer, and
`/give` is outside the whole server-override question because it never talks to the server.

---

## 6. Reproduce

```
python C:\Users\502ch\Downloads\pebble-re-run\flag_scan.py     # flag read/write sites
python C:\Users\502ch\Downloads\pebble-re-run\dump_funcs.py    # whole-function dumps
python C:\Users\502ch\Downloads\pebble-re-run\scan_capture.py  # live capture inventory
```
These three helpers live in the session folder, not in this repo. Dumps land in the same
folder (`fn_apply.txt`, `fn_dispatcher.txt`, `fn_apply_caller.txt`, `capture_inventory.txt`,
`flag_scan_report.txt`, `pdata_report.txt`, `write_sites_report.txt`).
All read-only over the repo; nothing in `pebble-re-main` was modified.

The live captures cited in §4 (`_re/captures/session-*.log`) are also untracked, so the
counts there (577 rejected vs 2 saved, 522 `edit_blocks` → 517 `blocks_changed`) are quoted
from the session and cannot be re-derived from a clean checkout.

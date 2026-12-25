# Book Tower on 2301 - the shared_book was missing its `reference` (fixed, deployed 2026-12-25 21:51)

Supersedes `book-tower-trip-2301.md` (same directory): the "drop is the first half of a trip"
theory and the "unannounced destination / tag / custom" theories were all wrong.

## Verdict

- **Root cause:** from build 2001 the client's `ServerMessage::SharedBook` is a struct variant with
  two required fields, `book` and `reference` (a 16-byte array). The server sent `book` alone, so
  every `shared_book` it sent was a decode error; the client's connection task closes the connection
  42-65 ms later. The frame never reaches the game's message dispatch.
- **Fix:** znw main `4eb1963` (deployed to dev 21:50:51-21:51:35, outage 5.4 s, nobody online).
  The frame now carries `reference` for builds >= 2001; a 2301 `tower_book` is answered again.
- **Proof on a real 2301 client (lab qf12t 21:40):** `case x5 ; handler x5 ; closes x0 ; accepts x0
  ; connect x1` - five tower_book answers in 10 s, all dispatched, no reconnect, no crash.
- **Not proven:** builds before 2001 (no 1602 client on disk; they still get the book alone), and
  what the player sees on opening a tower book (the lab cannot click).

## Static evidence (2301, SHA-256 ec7ed143...; Binary Ninja via 127.0.0.1:8097, HLIL dumps in
`C:\Users\User\AppData\Local\Temp\opencode\cc-verify\quiet-re\`)

1. **Handle switch.** `0x1403d29f0 lea rcx,[0x1426d9140]` / `movsxd rax,[rcx+rax*4]` / `add rax,rcx`
   / `jmp rax` - 187 dword entries relative to the table. Dump (`jump.py`): `12 shared_book 0x1403d8120`,
   `186 dimension_added 0x1403d3f51`. The ServerMessage VARIANTS array is at `0x140796a48` (190 names).
   Arm 12 copies 0xb8 bytes and calls `0x1400ffbc0` at `0x1403d8203`.
2. **Variant decoder `0x140928100..0x1409290dc`** (`hlil_0x140928100.txt`):
   - line 333: `var_308 = "referencestruct variant ServerMessage::SharedBook with 2 elements"`
   - line 137: `rbx_2 = sub_1409fa920(0, &data_142731760)` (missing field 0), line 160 the same for
     field 1; line 190: `if (r14_1 != 2)` -> invalid length (the sequence form wants exactly 2).
   - map path: line 347 `sub_1409768a0(&var_308, &var_3c8)` (reference), line 386
     `sub_14098df60(&var_3c8, &var_308, r15)` (book).
3. **Array decoder `0x1409768a0`** (`hlil_0x1409768a0.txt`): 16 unrolled invalid-length checks,
   `sub_1409fa920(0..0xf, ...)` - the same function decodes `seal` (line 401 of the book decoder),
   so `reference` is 16 bytes, like the seal.
4. **Book decoder `0x14098df60`** + key matcher `0x14153d300` (compares `seal`, `auth|or`,
   `destinat|ination`, `page|s`; any other key -> `sub_1409fa890(key, len, list@0x142e535e8, 4)`,
   an unknown-field error). `destination` -> `0x14098c550` + matcher `0x14153d050` (`key`, `terr|ain`,
   `titl|e`, `show|n`, `cust|om`, `seed`; unknown -> error, 6 names at `0x142e53570`). `custom` is
   `Option<..>` decoded by the wrapper chain `0x1409796a0 -> 0x1408848c0`.
5. **Drop glue `0x140026890`:** destination 0x78 bytes, author String, `pages: Vec<String>` (0x18-byte
   elements), a 16-byte tail (seal). `0x1400273f0` is the DimensionInfo drop (same type in
   `dimension_added` and inside `book`).
6. **Builds:** the 2001, 2103 and 2301 exes all contain
   `referencestruct variant ServerMessage::SharedBook with 2 elements` (`refcheck.py`). The 1602 exe is
   not on disk (`Pebble-1602\...` missing).
7. **Handler `0x1400ffbc0(client, &book, &reference)`:** the arm loads the 16 bytes with one
   `movups` from `[rsp+0x251]`; the handler uses them as a map key (`sub_1418ae210(lock, &var_558, ..)`
   at client+0x10a40, `sub_141a334d0(.. + 0x10b28, &var_558)`) and tests `(*(arg3 + 8) | *arg3) != 0`.

## Dynamic evidence (labs on `book_trace.ps1`, 2301 client qflat1t, server built from a commit)

| lab | server | reference on the wire | result |
|---|---|---|---|
| 19:54 | znw f521f09 (stopgap off, lab flag) | none | 4 answers, 4 closes, `case x0 handler x0` |
| 21:15 | znw 4e76629 (my first fix) | 8 bytes | 4 answers, 4 closes, `case x0 handler x0` |
| 21:40 | znw c27fb09 (= main 4eb1963 minus one comment) | 16 bytes | `case x5 handler x5`, closes x0 |

21:40 log: `C:\Users\User\AppData\Local\Temp\opencode\live-lab\qf12t\logs\server-20261225-214016-563.log`
(trace: `cc-verify\book-trace-214004.log`). It also carries 21 `dimension_added` frames, seven with a
Hub `custom` object (`Misty Bastion`, `Silver Meadow`, `Solar Isle`, `Dusk Reach`, ...), all decoded -
the Hub `custom` is byte-for-byte the client's own `floating-tree-grid` definition (template at
`0x142df1f48`). Wire tail: `...,"pages":["Beryl Hollow"]},"reference":[179,230,47,11,126,200,44,186,84,179,2...`.

Suites: znw `853 passed, 0 failed` (`cc-verify\bookref3-suite.out.txt`, 230 s, run alone; a run made
concurrently with a cargo build lost one unrelated group to a load-induced connection reset).
Python reference server: `_re.test_server_protocol` 145 OK, `_re.test_book_dimensions` 4 OK.

## The change

znw main `4eb1963` (merge of `b0b231f`; branch `book-tower-2301` deleted on origin):
- `src/ZnwPbServer.Core/Features/BookDimensions.cs:100` `public const ulong ReferenceBuild = 2026122001;`
- `BookDimensions.cs:132` `public static JsonArray Reference(string dimKey, ulong seed)` - seed as 8
  big-endian bytes, then the first 8 bytes of the seal digest; `SharedBookFrame(dimKey, book, reference)`.
- `src/ZnwPbServer.Core/Server/GameServer.World.cs:573` `if (state.Build >= BookDimensions.ReferenceBuild)`
  (in `SendSharedBook`); `HandleTowerBook` (line 522) answers every build again - the 2301 stopgap and
  the lab-only `TowerBookAnswer` switch are gone.
- tests: `CarriesReference(...)`; a 2103 and a 2301 wire client get the reference, a 1602 client does not.

pebble-re working tree (NOT committed - left for the user, like the earlier findings):
- `_re/server.py:4011` `def with_book_reference(frame, dim_key, state):`, used at the two send sites
  (line 8190 and the `tower_book` arm); `_re/test_server_protocol.py:4677`
  `for build, wants_reference in ((2026122301, True), (2026121602, False)):`
- `docs/protocol/PROTOCOL.md:1190` Decode rule paragraph, `:1226` Resolved note;
  `docs/builds/2301/protocol.md:135` correction block and `:152` decode rule (section 4 rewritten);
  `docs/server/LOCAL_SERVER.md:297`.

## Corrections to earlier notes (mine included)

- `0x1401d1790`, labelled `lost` in the lab_trace ring, is called from the **welcome** arm
  (`0x1403d7e3d..0x1403d7ff0`, call at `0x1403d7feb`): the `lost` events one second after each
  reconnect were the reconnect's welcome being processed, not a teardown.
- The 2103 "acceptance rule" in `docs/builds/2301/protocol.md` section 4 attributed the drop to the
  destination (tag / announcement / Hall). It was the missing field on every build checked.
- Wrong turn 1 (mine): the Hub `custom` object as the poison - disproved by the client's own template
  and by 21 decoded `dimension_added` frames. Wrong turn 2 (mine): `reference` 8 bytes long - I read
  the decoder's `0x40` as a byte count; it is `2 x 0x20`, the two-element sequence check. The array
  decoder has 16 unrolled checks.
- `lab_trace.dim_added` (hook at `0x1403d408b`) did not fire for 21 decoded `dimension_added` frames:
  that call is not on the arm's main path. Not a reliable signal (noted in the mod's header).

## Open / left for the user

1. Builds before 2001: unverified (no 1602 client on disk). They still get `book` alone on
   `tower_book`; if they carry the two-field variant too, they drop as before - not worse than today.
2. Opening a tower book in the UI (reading it / the work-item lookup at `0x1401bc220` -> `open_work`)
   was never exercised: the lab has no input in a disconnected session.
3. `get_shared_books` stays off by default (`sharedBooks`), now only because of item 1.
4. pebble-re `mods/znw` pin is still `bd0b8ce` (a pebble-re commit - the user's call).
5. `TowerBookTravel` (default off) is on znw main and obsolete; its comments now say so.
6. Left in place on purpose: lab logs `live-lab\qf12t`, the branch worktree `znw-quiet-flat` (local
   branch `book-tower-2301`, remote deleted), the worktrees `znw-slow-sfplain*`, the 57 other
   `znwlab_`/`znwtest_` databases, the lab server `live-lab\cfix`. Dropped: `znwtest_bookref`,
   `znwlab_qf12t`; removed: worktree `znw-slow-qf12t`. New helper: `diag\dropdbs` (drops only
   `znwtest_`/`znwlab_` names).

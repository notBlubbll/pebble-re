# 2103 profile saves: the client never uploads, and the profile-save native mod

2026-12-23. Build 2103 (`2026122103`), exe
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe`,
SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`.
All VAs are image-base VAs.

> **Round 8 (static, 2026-12-24) corrects sections 1, 6 and 13-15 below:** `client+0x69F0` is the
> game connection, not an unset slot; `-2` from the journal step is either a started write or
> `edit writer failed`, not "journal written"; and the checkpoint is starved because every pass
> enters the journal step while the player is in a realm. See `profile-save-round8.md` next to
> this file.

## 1. Why saves never reached the server

The 2103 client has the `save_progress` message and the local save machinery,
but nothing turns the local checkpoint into a `save_progress` upload in a live
session:

- **The message exists.** `ClientMessage` serializer dispatch `0x141211DD0`
  (`mov rax,[rcx]; sub rax,3; jmp [0x142E25030 + rax*4]`). Jump-table index 63
  (tag 66) is the `save_progress` arm at `0x14121560F`:
  `movzx r9d, word [rsi+0x20]` -> `"index"`, `movzx r9d, word [rsi+0x22]` ->
  `"total"`, `mov r9,[rsi+0x10]`/`mov rax,[rsi+0x18]` -> `"data"` (the Rust
  `String` is `{cap, ptr, len}` = `+0x08/+0x10/+0x18`).
- **The local save path is real and serializes the whole profile.**
  `0x14133A210` is the progress JSON serializer (it emits `location`,
  `inventory`, `book`, `arts`, `wands`, ...). It is called from the save worker
  in the client tick at `0x14024D8D4` (inside the function at `0x14024B360`),
  and from the disconnect/diagnostic path at `0x1411F05F6`. Right after the
  call the worker SHA-256s the JSON (`0x14024D92C -> 0x140030450`) and feeds
  the journal/checkpoint writer.
- **The upload attempt is gated on an `Option` that is not set.** After the
  checkpoint the worker tries `sub_14144C740(&client+0x69F0, ...)` only when
  `client+0x69F0 != -1` (`0x14024D9EB: cmp dword [rax], 0xffffffff; je ...`).
  Teardown paths explicitly store `-1` there (`0x1403EE193`, `0x1403EE3C6`,
  `0x1403EEB20`, `0x1403EEEEB`, `0x1403EFF9C`). In the live 45-minute session
  (inventory changes + a signed book) no `save_progress` frame was sent, so in
  practice that branch never uploaded; the exact reason the slot stays `None`
  is not proven from the code.
- **No UI or realm trigger either.** "Save and Quit to Title" sends only
  `{"type":"leaving","why":"title"}` and closes (live capture). No `checkpoint`
  or `confirmation` C>S frame was ever observed on our servers.

So the profile (inventory, books, dimensions) exists only in the local edit
journal (`<saves>\multiplayer\account-<hex>.edits-<hex>-<n>.json`,
`Pending {base, op, data, checksum, links, borrowed, parents}`); a fresh install
starts empty and our servers never see the player's dimensions.

Comparison: an older build (1207) in `_re/captures/session-20261213-041729`
sent `save_progress` bursts of 45-47 pages continuously, and again right after
`leaving`. The 2103 client kept the local serializer but not the upload.

## 2. What I changed: the `profile-save` native mod

New native mod in `mods/native/pebble_native/src/mods/profile_save.rs` (+
`manifest/profile_save.json`, registered in `mods/mod.rs`).

Two mid-function hooks, both `Entry::Jmp`:

| hook | VA | displaced bytes | resume |
|---|---|---|---|
| `profile_save.capture` | `0x14024D8D9` | `48 8b 9c 24 e0 0b 00 00` (`mov rbx,[rsp+0xbe0]`) | `0x14024D8E1` |
| `profile_save.send` | `0x142643958` | `ff 25 a2 25 df 00` (`jmp [rip+0xdf25a2]`, the `ws2_32!send` thunk, IAT `0x143435F00`) | `0x14264395E` |

**capture** reads the String the client's own serializer just produced
(`[rsp+0xbe0]` = cap, `-1` on error; `[rsp+0xbe8]` = ptr; `[rsp+0xbf0]` = len),
and only when the JSON actually changed (FNV-1a) turns it into a pending save:
gzip (stored deflate blocks; no compressor is available in the dependency-free
DLL), base64, 7,500-character pages, one complete length-prefixed
`{"type":"save_progress","index":i,"total":n,"data":"..."}` frame per page.

**send** inspects every whole frame (or batch of frames) written to any socket.
The first `pose_motion` frame identifies the game socket. On that socket the
pending save is written, one page per frame, at most once per 60 s, and
immediately before a `leaving` frame goes out. The pages are written with the
real `send` pointer read from the IAT (`0x143435F00`), on the same thread that
was already writing the socket, so no other writer can interleave with them.

Why the `send` thunk: Rust `std::net::TcpStream::write` on Windows calls
`ws2_32!send`; the client's socket layer is std (`src/multiplayer/wire.rs`,
`voice.rs`), and the voice encoder in this very binary writes through
`0x140DA2200 -> 0x1425EF690 -> send thunk`. The assumption that the game
connection takes the same std write path is the one part not proven by a live
trace here (the user runs the client); if a frame batch is ever written with
`WSASend` instead, the hook simply does not see it and nothing is sent.

The client's own bytes are uploaded: only the gzip encoder differs from the
older build (stored blocks vs its compressor), and the server/clients gunzip
both to the identical JSON.

## 3. Base / journal safety rule

- The server only ever sends the stored base in answer to `get_progress`
  (`HandleGetProgress` / `server.py` `t == "get_progress"`); nothing pushes a
  `progress` frame mid-session. The 2103 client applies it at login.
- The captured snapshot is taken at the checkpoint, after the journal commit
  for the same state (the checkpoint path is the journal writer's caller:
  `0x14024D8D4` then the journal write in `0x1402499A0`), so the uploaded base
  already contains those edits.
- Same install re-login: the journal entries were committed against that
  base, so a replay is idempotent (checksum-addressed records); no item is
  added twice.
- Fresh install: no journal, the base is the whole state.
- Two devices: a second device's journal is relative to its own base; if the
  server base differs, replay is the client's decision. That is inherent to
  base+journal and not changed by this work.
- Unproven: whether the client discards or replays the journal when the served
  base hash differs from the journal's `base`. The checkpoint SHA-256 of the
  serialized JSON (`0x140030450`) and the journal's 32-byte `base` field are
  consistent with a base-hash comparison, but I could not decompile the login
  apply path far enough to prove it. The server rule above (serve only on
  `get_progress`, never push mid-session) is safe under either behaviour.

## 4. Server side

Both servers already implement the older-build contract and were verified
again for 2103:

- `progress_saved` is sent once, after the last page (`GameServer.World.cs`
  `HandleSaveProgress`; `_re/server.py` `t == "save_progress"`).
- Pages are accumulated per session, reset on `index:0`, rejected on a
  `total` mismatch, bounded at `total <= 1000` (our pages: <= ~750).
- Storage is per player and slot (`InventorySlot` / `inventory_slot`), served
  back by `get_progress` from the same slot.
- Book dimensions found in the decoded progress are registered through
  `BookDimensions` (`HarvestBookDimensions` / `harvest_book_dimensions`), and
  registration only accepts `book-<16 hex>` keys (`SeedOf` / `book_seed`).

Added test: `_re/test_server_protocol.py::test_stored_block_progress_upload_is_accepted`
feeds exactly the stored-block gzip stream the mod produces and checks the
`progress_saved` reply and the stored JSON.

## 5. Tests

- `cargo test -j 2 --release` in `mods/native/pebble_native`: 134 passed.
- `python -m _re.native_check --hook profile_save.encode`: PASS (5 cases; the
  native frames are reassembled and gunzipped and must equal the input).
- `python -m mods.clientside.src.launcher --dry-run --native-mods all --build 2103`:
  verifies both hooks against the 2103 image (`profile_save.capture at
  0x14024D8D9`, `profile_save.send at 0x142643958`).
- `python -m unittest _re.test_server_protocol -k stored_block`: OK.

## 6. How to verify in game

1. Launch 2103 with `--native-mods all` (or
   `--native-mods profile_save.capture,profile_save.send`).
2. Log in, change the inventory (drop/pick an item, sign a book), stay in
   world ~10 s, then quit to title or just reconnect.
3. Server log: `profile saved (N pages, M bytes, slot normal)` and a
   `progress_saved` on the wire.
4. Wipe the test client's saves folder
   (`...\Pebble\saves\multiplayer\account-*.edits-*.json` and the progress
   file), log in again: inventory, books and dimensions come back.
5. Optional negative control: launch without the two hooks - no
   `save_progress` frame appears.

## 7. Landed

- pebble-re `origin/main` `1fc0453` (merge of `fix/2103-profile-save`).
- znw_pb-server `origin/main` `cd0a376` (merge of `fix/2103-profile-save`;
  only the `ProgressCodec` stored-block test changed - the server behaviour
  already met the contract).

Ready to deploy / relaunch: the client fix is a native mod, so the client must
be relaunched with the hooks enabled; the servers need no behavioural change.

## 8. First live run: startup crash and re-site (2026-12-23, later)

Timeline:

1. `--native-mods all` refused: `NativeModError: DLL is missing export(s):
   PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_2103, PEBBLE_TRAMP_PROFILE_SAVE_SEND_2103`.
   The module used the `pebble_jmp_trampoline!` macro but never exported the
   trampoline statics the manifest names; fixed by the user in pebble-re
   `c01f90f` (the exports stay).
2. With the exports present, the throwaway client faulted at startup:
   `0xc0000005` at the `profile_save.send` continuation sled, right after
   `window presentation submitted` - the first `send()` of the pre-login
   probe connection.

Root cause: the send hook displaced the `ws2_32!send` import thunk
`jmp qword [rip+0xdf25a2]` (`ff 25 a2 25 df 00`). The sled replays the bytes
at another address, so the RIP-relative displacement pointed elsewhere and the
jump landed in invalid memory. The dry-run could not show this because it only
checks bytes and exports, not the replay semantics.

New site (both displaced streams position independent):

| hook | VA | displaced | resume | why |
|---|---|---|---|---|
| `profile_save.capture` | `0x14024D8D9` | `48 8b 9c 24 e0 0b 00 00` | `0x14024D8E1` | plain stack load |
| `profile_save.send` | `0x141211DD0` | `41 57 41 56 41 54` (`push r15; push r14; push r12`) | `0x141211DD6` | entry of the ClientMessage JSON serializer; no RIP-relative operand, no branch |

The send handler now reads the message tag (`[rcx]`, 8 bytes - the dispatch
does `sub rax,3`) and only when it is `pose_motion` (tag 96, table index 93,
arm `0x14121548A`) and a save is pending does it build a stack
`ClientMessage::SaveProgress` (`{tag 66, String{cap=0, ptr, len}, index u16,
total u16}`) and call the serializer recursively with the same writer. It
returns to the caller instead of the pose (`ACTION_RETURN`, `rax` = 0, the
serializer's success value), so the page goes out as a normal frame on
whichever transport the pose would have used - no socket identification. Every
second pose frame is left alone (the server keeps poses at 5 Hz anyway).

The exact socket write path cannot be hooked without this: `impl
Write for TcpStream` (`0x1425EF690`, capstone: `mov rcx,[rcx]; call
send`) is reached from client code indirectly, and the three `send` call
sites (`0x1425BE1D0`, `0x1425EF690`, `0x1425F21D0`) are shared std
instantiations. Rejected candidates: the send thunk (RIP-relative), the three
std write instantiations (cannot say which one the game connection uses
without a live trace; hooking all three is not a single site), the voice
encoders (`0x140DA2200 -> 0x1425EF690`, `0x14120B3C0/560/780`).

The launcher now fails closed: `native_mods.check_displaced` decodes every
`jmp`/`function` hook's `original` at select time and rejects
RIP-relative operands, short branches and undecodable/truncated streams (the
old thunk bytes are rejected by a unit test). `rel32` branches are relocated
by `make_continuation` (the two shipped hooks `back_command.chat` and
`tp_command.chat` carry one).

The first dry-run claim ("both hooks verified") was wrong in the sense that it
proved only the byte patches and exports, not that the displaced stream could
be replayed - the crash was in the replay. The new check makes that class of
error a launcher error.

## 9. Live verification recipe (re-site)

Every hook id is listed because naming only the two profile ids collides with
other mods' Python stubs (`chat-notice/stub` overlaps
`styled-chat-format/printer-trampoline`):

`
python -m mods.clientside.src.launcher --dry-run --build 2103 --native-mods "back_command.chat,god_mode.damage,god_mode.chat,hub_portal.record_a,hub_portal.record_b,hub_portal.preview_hall,look.command,profile_save.capture,profile_save.send,slash_prefix.router,slash_prefix.tick,styled_chat_format.format,tp_command.chat"
`

Then launch the 2103 client with that list (`explicit_only` keeps the two
profile hooks out of `all`), change the inventory / sign a book, wait, quit.
Expected: `save_progress` pages on the wire (7500-char `data` pages, one
`total`), `progress_saved` from the server, `profile saved (...)` in its
log. Wipe the client saves and log in again: inventory, books and dimensions
return.

Landed: pebble-re `origin/main` `1649baf` (merge of `fix/profile-save-resite`, 2026-12-23).

## 10. Third round (2026-12-23 15:35-15:50): two live runs, then the dump

### Round 1: hooks installed, nothing sent

pebble-re `8c930d2` (user fix) changed the handler to `JmpContext`; the
session sent no `save_progress` for 9 minutes although the checkpoint
rewrote the edit journal. The handler was reading the hook site's `rsi` as
the message pointer.

### Round 2: crash in the handler

`0xc0000005` at `pebble_handler_profile_save_send+0x34`
(`cmp qword [rdx],0x60`, `rdx = 0x40`), dump
`%LOCALAPPDATA%\CrashDumps\Pebble.exe.15796.dmp`. Reading the dump with cdb
(`-y <worktree>\target\release -i <2103 dir>`) gives the decisive facts:

* `rcx` at the fault is the handler context `0xe41d1ff360`; its memory is
  `+0x00 7ff67bb4f000  +0x08 e41d1ff458  +0x10 13e  +0x18 40  +0x20 100
  +0x28 fffff1beefffee3b`, which matches the **Context** layout (`rcx rdx r8
  r9 r10 r11`), not JmpContext (whose `+0x00` would be the hook-site rsp, a
  stack address).
* the handler faulted on `[ctx+0x18] = 0x40` - that is `r9`, not a message
  pointer. The real hook-site `rcx` was `0x7ff67bb4f000`.
* `0x7ff67bb4f000` = image VA `0x142E5F000`, in `.rdata`, holding a
  static `ClientMessage` with tag 105 and the bytes `\x01PBSTATS`: the
  pre-login probe's ping.
* the hook-site return address was `Pebble+0x120B7DC`, i.e. the call at
  `0x14120B7D7` in `0x14120B780` - the one-shot probe/private-test sender.

So the second fix read a `Context` as a `JmpContext`. The hook is a
function entry (`pebble_trampoline!` passes `Context`), and the message is
`Context::rcx` - the same field the user's fix uses, at the same offset for
rcx but not for r9.

### New design: Entry::Jmp at the serializer entry + allow-list

The hook is moved to `Entry::Jmp` (the user's JmpContext type fix stays) so
the handler can read the caller's return address from `[ctx.rsp]`:

* hook `0x141211DD0`, original `41 57 41 56 41 54` (`push r15; push r14;
  push r12`), resume `0x141211DD6`, skip `0x141216D3E` (the bare `retn`
  of the epilogue at `0x141216D2E`; the prologue is never replayed on skip,
  so `rsp` already holds the return address).
* the handler only dereferences `ctx.rcx` when `[ctx.rsp]` is one of the
  six call sites, both pointers are `>= 0x10000` and 8-aligned, and the tag
  is `pose_motion` (96). It then serializes one `save_progress` page with a
  nested dispatch call and returns `ACTION_SKIP`: the pose is **replaced**
  (not added) because the jmp trampoline special-cases only `ACTION_SKIP`
  (`cmp eax,3` in `trampoline.rs`). Every second pose is left alone.

### Call-site table (all `call 0x141211DD0` sites, `_re.xrefs_rip`)

| call | return | caller | what it is / evidence |
|---|---|---|---|
| `0x14002FC4E` | `0x14002FC53` | `0x14002FC00` | encode-to-Vec wrapper; its caller `0x1401A70D0` reads the `creative-test:` realm token (private test connection) |
| `0x14003B086` | `0x14003B08B` | `0x14003AEE0` | builds `drop_ground_item` (tag 141, arm `0x141213FD2`) - a real game-message encoder |
| `0x1411E0F6E` | `0x1411E0F73` | `0x1411E0F20` | generic encode-to-Vec helper, no direct caller (indirect) |
| `0x14120B417` | `0x14120B41C` | `0x14120B3C0` | voice encoder (`src/multiplayer/voice.rs` panic location) |
| `0x14120B5B7` | `0x14120B5BC` | `0x14120B560` | voice encoder (same) |
| `0x14120B7D7` | `0x14120B7DC` | `0x14120B780` | one-shot sender; the dump shows it serializing the static `PBSTATS` ping (tag 105) |

None of the six is statically proven to be the `pose_motion` writer - the
game's send is indirect, not a direct caller of the serializer. The allow-list
is therefore the complete call-site set (documented in
`ALLOWED_RETURNS_2103`), and the tag filter is what selects poses; the
diagnostics below resolve it from a live run.

### Diagnostics (cdb: `dq pebble_native!PEBBLE_PROFILE_SAVE_DBG_<name> L1`)

capture: `CAPTURE_CALLS`, `CAPTURE_ACCEPTED`, `CAPTURE_REJECTED`,
`CAPTURE_LAST_CAP`, `CAPTURE_LAST_LEN`, `GENERATION`.
send: `SEND_CALLS`, `SEND_ALLOWED`, `SEND_TAG_HITS`, `PAGES_SENT`,
`LAST_RCX`, `LAST_RET`, `LAST_TAG`.

All are `#[no_mangle] AtomicU64` exports.

### Verification

`cargo test -j 2 --release` (with `PEBBLE_EXTRA_MODS`): 212 passed.
`python -m unittest _re.test_native_mods`: 61 OK.
`_re.native_check --hook profile_save.encode`: PASS.
Launcher dry-run `--build 2103 --native-mods all`: OK (profile hooks are
`explicit_only`); with the full explicit id list: both hooks verified.

## 11. Fourth round (2026-12-23 16:xx): the live counters, and probe hooks

Live run of `3dbca6f` (no crash): `SEND_CALLS 471`, `SEND_ALLOWED 471`,
`SEND_TAG_HITS 242`, `PAGES_SENT 0`, `LAST_TAG 10`, and
`CAPTURE_CALLS 0`. Two conclusions:

* the serializer hook is on a real path: `pose_motion` was serialized 242
  times through it, and the tag filter worked. `LAST_RET` is one of the
  allow-listed sites (the base must be derived from the same run's launcher
  log, not from `LAST_RET` itself).
* the capture hook at `0x14024D8D9` never ran, although the edit journal was
  rewritten after an inventory change: the journal write does not serialize the
  full profile. `0x14024B360` is not the live profile-save path.

Diagnostics now also export `PEBBLE_PROFILE_SAVE_DBG_MODULE_BASE` and
`PEBBLE_PROFILE_SAVE_DBG_SEND_NOT_ALLOWED`. `SEND_ALLOWED == SEND_CALLS`
in that run meant every call came from an allow-listed site, not that the
allow-list is bypassed.

### Probe hooks (this round)

Because static reasoning about "which path runs" was wrong twice, the probe set
counts the candidate sites with hooks that do nothing else. Each is a
function-entry hook on the shared position-independent prologue
`41 57 41 56 41 55 41 54 56 57` (`push r15;r14;r13;r12;rsi;rdi`, resume
`VA+12`) and returns `ACTION_CALL_ORIGINAL`:

| id | site | counter |
|---|---|---|
| `profile_save.probe.checkpoint_worker` | `0x14024B360` (contains the serializer call `0x14024D8D4`) | `PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT_WORKER` |
| `profile_save.probe.connection_worker` | `0x1411EFB10` (contains the serializer call `0x1411F05F6`) | `PEBBLE_PROFILE_SAVE_PROBE_CONNECTION_WORKER` |
| `profile_save.probe.checkpoint` | `0x1402499A0` (calls the journal writer at `0x140249FD1`) | `PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT` |
| `profile_save.probe.journal` | `0x141341780` (the journal writer; callers `0x140249FD1`, `0x140255765`, `0x1403D53DC`) | `PEBBLE_PROFILE_SAVE_PROBE_JOURNAL` |
| `profile_save.probe.save_worker` | `0x140255360` (contains `0x140255765`) | `PEBBLE_PROFILE_SAVE_PROBE_SAVE_WORKER` |

The manifest supports a `group` field: `--native-mods profile_save.probe`
selects all five, so one id enables the probe set (hook ids stay unique).

After the run, read them with::

    dq pebble_native!PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT_WORKER L1
    dq pebble_native!PEBBLE_PROFILE_SAVE_PROBE_CONNECTION_WORKER L1
    dq pebble_native!PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT L1
    dq pebble_native!PEBBLE_PROFILE_SAVE_PROBE_JOURNAL L1
    dq pebble_native!PEBBLE_PROFILE_SAVE_PROBE_SAVE_WORKER L1

The capture hook moves to whichever serializer caller the counters prove.

## 12. Fifth round (2026-12-23 16:49): probe crash - the probe resumed past its own pushes

Live run of `9ab6d54` with the probe group: the client panicked 90 s after
launch, before any interaction. Dump
`%LOCALAPPDATA%\CrashDumps\Pebble.exe.12552.dmp`. Counters:
`PROBE_CHECKPOINT_WORKER 1`, every other probe 0, `DBG_CAPTURE_CALLS 0`,
`DBG_SEND_CALLS 115`, `DBG_SEND_ALLOWED 115`, `DBG_SEND_TAG_HITS 0`,
`DBG_LAST_TAG 105`, `DBG_MODULE_BASE 0x7FF678CF0000`.

(`DBG_LAST_RET` must be an allow-listed site because `SEND_ALLOWED` equals
`SEND_CALLS`; `base + 0x200B5BC` is not in the list, so that digit is a
transcription slip - the method is: RVA = LAST_RET - DBG_MODULE_BASE.)

### Cause: the probe's continuation skipped two pushes

`0x14024B360` starts with the full register save
(`push r15; r14; r13; r12; rsi; rdi; rbp; rbx` = 12 bytes) and its epilogue
at `0x14024BB15` pops exactly those eight registers before `ret`
(`0x14024BB21`). The probe manifest had a **10-byte** `original` but
`resume_va = hook + 12`: the sled replayed six pushes and jumped past
`push rbp; push rbx`. The function then ran its `__chkstk` prologue and,
at the epilogue, popped sixteen bytes that were never pushed - the return
address was consumed as a register and `ret` left the frame.

Evidence: capstone from the function start gives the 12-byte prologue; the
epilogue is `add rsp,0x2fe8; pop rbx; pop rbp; pop rdi; pop rsi; pop r12;
pop r13; pop r14; pop r15; ret`; `_re.xrefs_rip` shows no reference into
`[0x14024B360, 0x14024B36C)`, so the entry is the only way in.

The panic message itself is not recoverable from this dump (no formatted
panic text on the searched stack ranges); the fault at `Pebble+0x1CB7B1`
is an exception handler that itself faulted (`cmp dword [rcx+0x6A48],-1`
with `rcx = 0`) while a Rust panic unwound from the save runtime. The
stack imbalance is the only change in the run and the probe was entered
exactly once, so it is the cause we fix; if a panic recurs after the fix the
dump will have a clean stack.

### Fix

* `PROBE_PUSHES_2103` is now the complete 12-byte register save
  (`41 57 41 56 41 55 41 54 56 57 55 53`), so `resume_va` is still
  `hook + 12` and the sled replays the prologue byte-for-byte.
* `native_mods.hook_entry` now rejects any `jmp`/`function` entry whose
  `resume_va` is not `hook_va + len(original)` - this dry-run check would
  have caught the bug before the launch.

### Why function-entry is safe now

The continuation is a byte-identical copy of the prologue at another address;
pushes carry no position. The trampoline restores the hook-site `rsp`
exactly before `ACTION_CALL_ORIGINAL`, so after the sled the stack and
`rsp % 16` are exactly the unhooked state - `__chkstk` and the following
`movaps` see the same alignment as without the hook.

### Re-check of capture / send / skip (requested)

* capture `0x14024D8D9`: displaced `48 8b 9c 24 e0 0b 00 00` (8 bytes),
  resume `0x14024D8E1` = hook + 8. Mid-function, after the frame exists;
  no chkstk concern. Not reached live (capture site still under review).
* send `0x141211DD0`: displaced `41 57 41 56 41 54` (6 bytes), resume
  `0x141211DD6` = hook + 6; the remaining pushes (rsi, rdi, rbp, rbx) and
  `sub rsp,0x40` run normally. No chkstk.
* skip target `0x141216D3E`: that address is the bare `retn` - the
  epilogue's seven pops and `add rsp,0x40` are at `0x141216D2E`-
  `0x141216D3C`, *before* it. The hook skipped the seven pushes and the
  `sub rsp`, so the stack holds only the return address when `retn` runs:
  balanced.

## 13. Sixth round (2026-12-23 17:4x): where the live code is

Live run of `aae9aa3` with the probe group (3 min in Home, then `/gamemode 1`
and a Book taken from the creative inventory, journal file rewritten
17:46:16): `PROBE_CHECKPOINT_WORKER 167`, the other four probes 0,
`DBG_CAPTURE_CALLS 0`, `DBG_SEND_TAG_HITS 73`, `DBG_LAST_TAG 96`,
`DBG_LAST_RCX` a heap pointer, `DBG_LAST_RET` = image `0x14120B5BC`,
`DBG_PAGES_SENT 0`.

### Corrections to earlier labels

* `0x14120B560` is the **normal frame sender**: `pose_motion` is serialized
  at its `0x14120B5B7` call with an owned (heap) message. The
  `src/multiplayer/voice.rs` panic location on its encoder is a module
  artifact, not proof that the socket is the voice one. Live evidence wins.
* `0x141341780` is **not** the live journal writer. The journal write in the
  session goes through `0x141343B70`, called once at `0x14024D37F` in the
  hot worker `0x14024B360` (its only direct caller, `_re.xrefs_rip`), right
  where the "edit journal" log lives (`lea rdx,[0x142711824]` at
  `0x14024D393`).

### The guard on the profile serializer (`0x14024D8D4`)

The serializer block is entered from exactly one branch
(`0x14024D5AB: je 0x14024D863`), guarded by `cmp qword [rsp+0x520], -1`:
it runs only when `[rsp+0x520]` is `None` **and** `r12b == 0`.

`[rsp+0x520]` holds the journal result as an `Option`: `0x141343B70`
writes its result to `[rsp+0x298]` (`-2` = journal written), then
`0x14024D384 cmp qword [rsp+0x298], -2; jne 0x14024D45E` copies it into
`[rsp+0x520]`. So a successful journal write makes the Option `Some` and
**skips the profile serializer**. The `r12b` term comes from the realm checks
around `0x14024D299`-`0x14024D2DC` (`[rsp+0x48]` from the entry `r9`,
`[rsp+0x2618] == -2`, `[rsp+0x2520] | [client+0x4AC8]`,
`client+0x6D00` realm, `client+0x6E70`, `client+0x68E8`); `r12b = 1`
when the client is in a realm with a live key, which also blocks the
serializer.

So the full-profile serializer is the "no journal write and not in a live
realm" path - it is not an ordinary in-world save path.

### New probes (group `profile_save.probe`, all explicit_only)

| id | site | displaced |
|---|---|---|
| `profile_save.probe.journal_live` | `0x141343B70` (live journal writer entry) | `56 57 53 48 83 EC 80` (7) |
| `profile_save.probe.guard` | `0x14024D5A2` (the serializer branch) | `48 83 BC 24 20 05 00 00 FF` (9) |

Counters: `PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_LIVE`,
`PEBBLE_PROFILE_SAVE_PROBE_GUARD_EVALS`, `..._GUARD_NONE` (Option was -1),
`..._GUARD_SERIALIZE` (None and `r12b == 0`, i.e. the serializer runs).

### What is still unproven

Where the full profile JSON can be captured on a normal session. The two
serializer callers either skip the call (hot worker, guard above) or never run
(`0x1411EFB10`). The trigger experiments below are what the guard counters
are for.

## 14. Round 6: the journal_live probe bytes were wrong

Launch was refused by the new `native_mods.verify_sites` check
(pebble-re `b39b360`): `profile_save.probe.journal_live: bytes at
0x141343B70 are 5657534881ec80, expected 5657534883ec80`.

`0x141343B70` begins `56 57 53 48 81 EC 80 00 00 00` (`push rsi; push
rdi; push rbx; sub rsp, 0x80` in the imm32 form, 10 bytes), not the 7-byte
imm8 form I had written from a capstone window that started after the
function entry. Fixed: `original = 5657534881ec80000000`,
`resume_va = 0x141343B7A` (hook + 10). The stream is position independent
(no RIP-relative operand, no branch).

Every other profile_save hook was re-read from the installed 2103
executable and matches: capture `488b9c24e00b0000` @ `0x14024D8D9`,
send `415741564154` @ `0x141211DD0`, the five function probes
`415741564155415456575553` @ `0x14024B360`/`0x1411EFB10`/
`0x1402499A0`/`0x141341780`/`0x140255360`, guard
`4883bc2420050000ff` @ `0x14024D5A2`.

New test `_re/test_native_mods.py::ProfileSaveSitesTests` reads the
installed 2103 executable (skips when absent) and asserts every
`profile_save.*` hook's `original` equals the file bytes at `hook_va`
and that `hook_entry` accepts it.

The three profile_save hooks still cannot be selected alone:
`pbmod.apply_mods` rejects the remaining default roster with
`chat-notice/stub: overlaps styled-chat-format/printer-trampoline` - an
overlap between two other mods' Python stubs, unrelated to profile_save; the
full hook list avoids it.

## 15. Round 7: what the quit-path counter was, and the gate on both builds

### `0x1402499A0` is an event-queue dispatcher, not a save function

2103 `0x1402499A0` pops one 0x150-byte element from the queue at
`client+0x1A7C` (`sub_14144CE10`) and switches on the element kind,
dispatching to handlers: `0x43 -> 0x140255360`, `0x42 -> 0x140257150`,
`0x4C -> 0x140253020`, `0x48 -> 0x1401B8070`, `0x4B ->` the journal
writer `0x141341780`, `0x22/0x2D/0x2E/0x2F/0x30 -> 0x1403AF340/
0x1403BB5A0/0x1403B3990/0x1403CC160/0x1403CC470` and so on. The 2604 count on
"Save and Quit to Title" is the number of queued events drained at quit (about
the rate at which the hot worker enqueues them, ~3/s over the session), not a
count of sections or slots. It writes no file: the dispatched cases are world
and resource teardown, which is why nothing appeared in the saves root,
`%LOCALAPPDATA%\Pebble` or `%APPDATA%\Pebble`.

Direct callers of `0x1402499A0` (`_re.xrefs_rip`): `0x1401C00D0` (tick),
`0x14024A9C0`, `0x14024B360` (five sites), `0x140251560`, `0x1403B3340`.
The Game Menu button itself was not traced to one of them; the drain happens
from the tick/worker while the quit request unwinds.

### The gate on the profile serializer (2103)

The serializer block at `0x14024D863` is entered only from
`0x14024D5AB` (`je`) after `cmp qword [rsp+0x520], -1` and only when
`r12b == 0`. From the code at `0x14024D296`-`0x14024D2DC`:

* `[rsp+0x520]` is `-1` (None) on the `0x14024D2E2` path, and holds the
  journal result (Some) after `0x141343B70` returned anything but `-2`
  (`0x14024D384 cmp qword [rsp+0x298], -2; jne 0x14024D45E` copies it).
* `r12b` stays 0 exactly on the `0x14024D2E2` path, which is taken when
  `[rsp+0x48] == 0` **or** `[rsp+0x2618] != -2` **or**
  `([rsp+0x2520] | [client+0x4AC8]) != 0`. Otherwise the realm handling
  (`client+0x6D00` realm, `client+0x6E70`, `client+0x68E8`) sets
  `r12b = 1` and the serializer is skipped.

So on 2103 the profile serializer runs when one of those three holds and the
journal did not just write. `[rsp+0x48]` is the entry `r9.b` of the worker;
`[rsp+0x2618]` and `[rsp+0x2520]` are queue/state sentinels. In the live
session all three were false, so it never ran.

### 2001 comparison (static, no 2001 BN session this round)

2001's progress serializer is `0x141A775D0` (`personal_revision` string
`0x142EB3F40`) with the same two callers kind: `0x1402421B3` in
`0x1402404B0` and `0x14076D36F` in `0x14076D2C0`. The 2001 call site is
prepared identically (`out [rsp+0x690], progress [rsp+0x1960], flag
[rsp+0x15F], edx [rsp+0x30]`) and sits behind the same three-term gate shape:

`
0x140242126 cmp byte [rsp+0x40], 0
0x14024212B je 0x140242147
0x14024212D cmp qword [rsp+0x2598], -2
0x140242136 jne 0x140242147
0x140242138 cmp qword [rsp+0x24A0], 0
0x140242141 je 0x1402423D4
`

The 2103 version is the same shape at `0x14024D299`-`0x14024D2C1`
(`[rsp+0x48]`, `[rsp+0x2618] == -2`, `[rsp+0x2520] | client+0x4AC8`). The
code shape did not change; the *input state* decides. What made the 2001
session send was therefore a session state (a queued frame / dirty counter),
not a different code path - and the exact 2001 values were not recoverable
from the capture.

### The edits-file writer

The edit-journal `Pending` record serializer is `0x141343C20`. Its only
callers are `0x141341A66` in `0x141341780` and `0x141347696` in
`0x141346A80`. `0x141341780` stayed at 0 in the live session, so the
19:50:30 file was written by the `0x141346A80` family (4 callers:
`0x1402533C0`, `0x1411EF4C0`, `0x141342730`, `0x141343600`). The file
name pieces live at `0x142E3D20D` (`edits-`) / `0x142E3D218`
(`.json`) / `0x142E3D258` (`.tmp`) / `0x142E3D2A2`
(`edit journal conflict`, referenced by `0x141344880`) with no direct RIP
references, so the writer builds them from a table; the two `0x141343C20`
callers above are the reliable anchors.

### New probes

| id | site | displaced |
|---|---|---|
| `profile_save.probe.journal_file_a` | `0x141346A80` | 12-byte register save |
| `profile_save.probe.journal_file_b` | `0x141344880` | 12-byte register save |

Counters `PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_FILE_A` / `_B`. If one moves
when the `*.edits-*.json` mtime changes, that is the writer.

### Still not solved

No capture site is proven. The full-profile serializer is not on the ordinary
play path; the probes decide whether the journal-file path or a queued frame
can reach it.

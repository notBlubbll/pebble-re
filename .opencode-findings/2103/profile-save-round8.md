# Profile save, round 8 (static): why the 2103 client never checkpoints

Build 2103 (`2026122103`). All addresses are image-base VAs. This note corrects
`.opencode-findings/2103/profile-save.md` sections 1, 6 and 13-15; it was written
after round 7's live run and before any round-8 live run.

Structured decompiles used (Ghidra 12.2 headless, `_re/ghidra.py --build 2103`,
gitignored): `_re/decompiled/2103/FUN_14024b360__14024b360.c` (the save worker,
2095 lines), `FUN_141343b70__141343b70.c`, `FUN_14130c230__14130c230.c`,
`FUN_1413439d0__1413439d0.c`, `FUN_141343600__141343600.c`.

## 1. Round 7, live (2103, throwaway client, our dev server)

`profile_save.probe.journal_file_a` / `_b` counted 1 each at world join and never
again, not after block edits and not after a realm switch; the serializer call
site (`profile_save.capture`, `0x14024D8D9`) and the guard probe
(`profile_save.probe.guard`, `0x14024D5A2`) were never reached. So in a normal
session the worker never gets as far as the checkpoint. (Round 6 had already
shown `profile_save.probe.checkpoint_worker` at 167 in three minutes: the worker
runs about once a second.)

## 2. Corrections to earlier conclusions

### 2.1 `client+0x69F0` is the game connection, not an unset slot

Section 1 of the earlier note says "the upload attempt is gated on an `Option`
that is not set". That was inferred from the missing uploads. In fact
`client+0x69F0` is the first dword of a 0x50-byte connection object
(`+0x69F0 .. +0x6A40`, `-1` = none):

- created in the connect routine `0x140415000` (HLIL line 136:
  `__builtin_strncpy(rax_21, "Connecti", 8)`) by `FUN_14144d980`, which
  builds two 0x280-byte buffers, an `Arc` `{1,1,0}` and a stream from
  `FUN_141207270`, and stores a vtable pointer `&data_142e61b78`;
  `cc-verify/bn-out`: `sub_14144d980(&var_228, &var_1d0, &var_190)` then
  `*(arg1 + 0x69f0) = zmm0_5` (HLIL of `0x140415000`, lines 118-130).
- dropped through `sub_140009050(arg1 + 0x69f0)` and reset to `-1` only on
  disconnect/reset paths (`0x1401A5680`, `0x1401BF4F0`, `0x1401D2660`,
  `0x14047EF70`, the `0x1403CF4C0` family). A scan of every instruction with
  displacement `0x69F0` (`cc-verify/find_offset_accesses.py`, 64 hits) found
  **no** other writer: in a connected session the slot holds the connection.
- `FUN_14144c740(client + 0x69f0, record, flag)` queues a record on it, and the
  same call with the label `"work upload"` sits in `0x1401BC420` (HLIL line 49:
  `if (sub_14144c740(arg1 + 0x69f0, &var_88, 0) == 0)`), line 56
  `"work upload"`).

So the profile save is uploaded **on the game connection**, through the same
queue as works. No second connection is involved: today's dev-server logs have 0
frameless accepts (`cc-verify/frameless.py` on `server-20261223-234243-231.log`
and `server-20261223-153223-256.log`).

### 2.2 `-2` from the journal step does not mean "journal written"

`FUN_141343b70(out, client, snapshot)` (48 lines) is:

```c
lVar1 = FUN_14130c230(client + 0x48e8);           // the edit-journal manager
if (lVar1 == 0) {
    FUN_1413439d0(&rec, client);                  // make the journal record (file name)
    if (rec == -1) *out = -1;                     // nothing to journal
    else FUN_141343600(out, &rec, snapshot+0x9a0, snapshot+0x900, ...);   // start the write
} else { out[1] = lVar1; *out = 0xfffffffffffffffe; }   // -2 = an error taken from the manager
```

`FUN_14130c230(journal_mgr)` takes the pending result (`plStack_70 = *param_1;
*param_1 = -1; if (plStack_70 == -1) return 0;`). When the taken result is a
failure it returns an `io::Error` built as
`FUN_1425a7ea0(0x2a, &DAT_142e35688, 0x12)` - the 18 bytes at `0x142E35688` are
`edit writer failed` (neighbours in the pool: `private-edits`,
`edit writer ended`, `thread\lifecycle.rs`).

`FUN_141343600` itself also returns `-2` **with a handle** in its normal
hand-off case: when the record on disk already matches (`plVar2 != 0`, the two
32-byte compares pass) it opens the journal file with `FUN_1425e1dd0` and
`param_1[1] = plStack_120; uVar10 = 0xfffffffffffffffe;` (lines 162-165), and
again after `FUN_141346a80` returned `-2` (lines 183-186).

So the worker sees `-2` both for "a journal write was started" and for "the
edit writer failed". The live probes cannot tell these apart yet.

### 2.3 Both sides of the guard reach the serializer

`0x14024D5A2 cmp qword [rsp+0x520], -1` / `0x14024D5AB je 0x14024d863`; the
fall-through copies the journal result and jumps to `0x14024d865` with `al = 1`
(`0x14024D5D5 mov al, 1; 0x14024D5D7 jmp 0x14024d865`). The guard is the
**second entry** into the checkpoint, taken when the journal step is skipped;
it is not what blocks the checkpoint.

## 3. One pass of the save worker (`0x14024B360`), in order

Line numbers are those of `FUN_14024b360__14024b360.c`.

1. The snapshot is captured into the worker frame (`puVar50 + 0x1a50`) - the
   telemetry names for this are `diag_capture_main_ms`,
   `diag_capture_world_ms`, `diag_capture_inventory_ms`,
   `diag_capture_snapshot_ms` (pool at `0x142711756`).
2. Entry into the journal step, lines 1197-1201:

   ```c
   if ((puVar50[0x48] == '\0') || (*(longlong *)(puVar50 + 0x2618) != -2) ||
       (bVar59 = *(longlong *)(puVar50 + 0x2520) == 0,
        *(longlong *)(puVar50 + 0x2520) != 0 || *(longlong *)(param_1 + 0x4ac8) != 0 ||
        (*(int *)(param_1 + 0x6d00) != -1 && (bVar59 = true, *(longlong *)(param_1 + 0x6e70) != 0)))))
   ```

   `param_1 + 0x6d00` is the client's realm id (`-1` = none) and
   `param_1 + 0x6e70` is non-zero in a live realm (the reading of round 7,
   section 15 of the earlier note; not re-measured). **In a realm with a
   live key the journal step is entered on every pass.**
3. Journal step, line 1218: `FUN_141343b70(puVar50 + 0x298, param_1, puVar50 + 0x1a50);`
   then lines 1219-1231: on `-2`, log `"edit journal"` (`&DAT_142711824`, 12
   bytes), set `*(float *)(param_1 + 0x4ae4) = *(float *)(param_1 + 0x19efc) + 0.25`
   (retry in 0.25 s) and **leave the pass** (`goto LAB_14024d3de`).
4. Only otherwise: optional re-capture (`if (puVar50[0x30] != '\0')`,
   `FUN_14130be10`, `FUN_1401bb7d0(param_1) == 0` also leaves), then
   line 1296 `FUN_14133a210(puVar50 + 0xbe0, puVar50[0x30], puVar50 + 0x1a50, puVar50 + 0x39f)`
   (the profile serializer, output String at `+0xbe0`), line 1322
   `FUN_140030450` (SHA-256), the digest compare against the last upload
   (`param_1[0x4afb]`, `param_1 + 0x4afc`), line 1396 `FUN_14133e090` (build the
   upload record), line 1442 `cVar32 = FUN_14144c740(param_1 + 0x69f0, puVar50 + 0x880, puVar50[0x2f]);`.

So a checkpoint needs a pass in which the journal step returns something other
than `-2` - or is not entered. With the player in a realm it is entered every
time, and round 7 shows it never yielded.

## 4. The user's install agrees

`_re\local-profile\multiplayer` (read-only listing, 2026-12-24 00:16):

| file | size | last written |
|---|---|---|
| `account-adc1af…590a.edits-ea33e9….json` | 555,897 | **2026-12-22 12:35:31** |
| `account-adc1af…590a.json` | 90 | 2026-12-23 14:48:32 |

The game had been running and signed in since 2026-12-23 01:59. The account file
was rewritten at today's sign-in, the edit journal not for ~36 hours. The
journal is one pending record
`{"base":[32],"op":[32],"data":<555,477 chars>,"checksum":[32],"links":[1 link],"parents":{}`
(`cc-verify/journal_peek.py`). It has never been compacted into a checkpoint.

## 5. What the binary says about the intended flow

- `0x142711756`: `checkpoint` + `Final account save was not confirmed by the server.\n`
- `0x1427118d3`: `checkpoint unconfirmed on return to title.\n` + `Could not read
  your saved progress.` + `save_failed` + `save_ok` + `diag_save_reject_ms`
- `0x14271184f`: `checkpoint size` + `checkpoint` + `save queue disconnected` + `save worker`

So 2103 saves by **checkpoint**: serialize the profile, upload it on the game
connection, and the server must confirm (`save_ok` / `save_failed`); the final
one is expected on return to title. Our live capture shows "Save and Quit to
Title" sending only `{"type":"leaving","why":"title"}` and closing - the final
checkpoint did not run there either.

## 6. Proven / not proven

Proven (static, 2103): sections 2 and 3. Proven (live): section 1, and that no
`save_progress` leaves a 2103 client in our sessions.

**Not proven:** which `-2` the live passes take. Two candidates:

- **A.** the edit writer fails: `FUN_14130c230` returns `edit writer failed`
  on every other pass (spawn, fail, spawn, fail ...), and the on-disk journal
  never changes - which matches the stale mtime in section 4;
- **B.** new journal work is started on every pass (`FUN_141343600` hand-off),
  so the pending edits never drain and the checkpoint is starved during play.

The stale journal file (no write in 36 h) argues for A, but B is not excluded:
the hand-off path returns `-2` without writing anything.

## 7. Round 8, live: the measurement that decides

Add probes that record **return values**, not just calls (all `explicit_only`):

| what | where | value to record |
|---|---|---|
| journal step result | `0x14024D384` (first instruction after `call 0x141343b70`, result at `[rsp+0x298]`) | count of `-2` / `-1` / other |
| manager poll | return of `FUN_14130c230` | `0` vs error |
| write starts | entry of `FUN_141343600` and of `FUN_141346a80` | call counts |

Then a throwaway 2103 client, signed in, one block edit, counters read with
`dq pebble_native!PEBBLE_...` (non-invasive `-pv`). A and B give different
pictures: A shows `edit writer failed` alternating with write starts; B shows
write starts on every pass and no error.

## 8. Fix options once 7 is known (none implemented)

- If A: find why the writer fails (path / permissions / `edit journal conflict`
  at `0x142E3D2A2`, referenced by `0x141344880`) and remove the cause.
- If B: the checkpoint is starved during play by design. A `jmp` hook at the
  journal step's entry (`0x14024D2EE`, `LAB_14024d2ee`) whose handler returns
  `ACTION_SKIP` to `skip_va = 0x14024D5A2` (the guard; same frame, same `rsp`)
  at most once per N seconds would send the player to the client's **own**
  serialize / dedupe / upload / confirm path instead of the hand-built pages of
  `profile_save.capture` + `.send`. Risk to prove on a throwaway install first:
  the journal bookkeeping (`base`/`op` hashes, `links`, the on-disk pending
  record) after a checkpoint that was forced while a journal write is pending.

Rules unchanged: never on the user's saves or account `test`.

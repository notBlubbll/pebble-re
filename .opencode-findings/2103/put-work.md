# put_work / work (2103): the works library upload, not the progress save

Build 2103 (`2026122103`), exe
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe`,
SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`.
All VAs are image-base VAs.

## Short answer

- `put_work {local, index, total, data}` uploads **one library work** (a
  painting/book page), not the player profile. `data` is base64 of a piece of
  ONE gzip stream; the decoded JSON is
  `{"what":"Book","author":"","h":1,"pages":[...],"player_signed":false,
  "px":[...],"region":[0,0,0],"res":0,"signed":false,"title":"","w":1}`.
  `local` is the local work id, `index/total` chunk that stream.
- **Why the user's inventory/books/dimensions never reached the server:** the
  2103 client does not upload its profile with `put_work` at all, and in a
  twelve-hour dev-server log it **never sent `save_progress`** (0 frames) while
  it polled `get_progress` every 10 minutes. `put_work` frames we can decode are
  gallery/library works. The profile upload is a separate pipeline.
- The player's local edit journal
  (`account-<hex>.edits-<hex>-<n>.json`) is a different, local-only DAG store
  (`Pending {base, op, data, checksum, links, borrowed, parents}`, inner
  `data` = gzip of a fixed 2 MiB JSON page `[{"list":{...}}]`). The captured
  `put_work` payloads are **not** those records.
- What I changed: both servers now reassemble, validate, bound and durably store
  `put_work` uploads per account and work id, idempotently. I did **not**
  invent the acknowledgement frame: `personal_saved` is the candidate
  (`{operation, revision}`) but the types of both values are unproven.

## 1. What the client sends (evidence)

`ClientMessage` serializer, dispatch wrapper `0x141211dd0`
(`mov rax,[rcx]; sub rax,3; jump_table_142e25030`). The `put_work` arm is
table index 52, tag 55, at `0x141215359`:

```
0x141215359  mov     rcx, qword [rdi]
0x14121535c  lea     rdx, [rel 0x142e3131b]     ; "{" opens the JSON map
0x141215369  call    0x14062c9a0
0x141215378  lea     rdx, [rel 0x142e2b866]     ; "put_work"
0x141215384  mov     r8d, 0x8
0x14121538d  call    0x141247a00
0x141215392  mov     r9d, dword [rsi+0x20]      ; local: u32
0x141215396  lea     rdx, [rel 0x142e2b86e]     ; "local"
0x1412153a6  call    0x141247ae0
0x1412153ab  movzx   r9d, word [rsi+0x24]       ; index: u16
0x1412153b0  lea     rdx, [rel 0x142e2b873]     ; "index"
0x1412153c0  call    0x141247c20
0x1412153c5  movzx   r9d, word [rsi+0x26]       ; total: u16
0x1412153ca  lea     rdx, [rel 0x142e2b878]     ; "total"
0x1412153da  call    0x141247c20
0x1412153df  mov     r9, qword [rsi+0x10]       ; data: str ptr/len
0x1412153e3  mov     rax, qword [rsi+0x18]
0x1412153e7  mov     qword [rsp+0x20], rax
0x1412153ec  lea     rdx, [rel 0x142e2b3c0]     ; "data"
0x1412153f9  jmp     0x1412162aa
```

Wire fields are proven; the **maximum chunk size is not** (the client's chunker
was not located; every captured frame was `total:1`).

### What the payload is

Decoded from a real 2103 frame (dev server log, 11:24:27, work id 8):

```
put_work local=8 index=0 total=1 data=H4sIAAAAAAAE/+3TTQrCMBAF4KuUt86iRXCRpSdwJygikY5NMGTKJCX+4N0dC268gmVmNW9WD74n3FQ8CyweqY7CZ+pg4GE7g9ENlGEP2KfabD9Zs2OJPY6aRXcnOeUwJOphLy5m0utN39crs+zSwL82oDiEhsBJKbRGZz6oo9bgy6XIpFpKKJFU3i8vgzr7q94VjTfMV7ze8vRONKoDAAA=
gunzip ->
{"author":"","h":1,"pages":["Znw Probe World"],"player_signed":false,
 "px":[63,...256 entries...],"region":[0,0,0],"res":0,"signed":false,
 "title":"","w":1,"what":"Book"}
```

Every `put_work` payload on this machine (znw runtime logs and the 2103
captures that contain the message) decodes to such a work page. The `what`
enum pool is `Painting Photo Map Book Art` (`0x142e2aa5c`); the work-page field
pool is `…what wh px pages signed player_signed title author online_book
bottle_mail region res` (`0x142e2aa86`, serializer `0x14120d400` /
`0x1412663d0`).

### Why `local` is the work id (inference, not proof)

`local` is constant per record across all resends (2, 8, 31 in different
sessions) and the client's saved `arts` index is `{"list":[1..49…],
"next":49}` (decoded from a real `progress-*.json`). A small constant id that
survives resends fits a work id; it does not fit a per-session counter. Not
proven from code.

### The edit journal is a different thing

- `Pending` serde fields (`0x142eff536`, serializer `0x141343c20`):
  `base op data checksum links borrowed parents` (7 elements).
- A real `account-….edits-….json`: `{"base":[32B],"op":[32B],"data":"H4sI…",
  "checksum":[32B],"links":[[11,322,216]],"parents":{}}`; `data` gunzips to
  exactly 2 MiB of a truncated JSON page beginning `[{"list":{"398":{"what":
  "Painting",…`.
- The file writer is `0x141341780` ("edit journal", called from the checkpoint
  path in `0x1402499a0`). The journal is content-addressed local state; nothing
  in the `put_work` payloads matches it.

## 2. What the client expects back

The ServerMessage name table is at `0x142e2da98` (190 entries). Work-family
replies and their serde element counts:

| index | message | elements |
|---|---|---|
| 72 | `work_ready` | 3 |
| 73 | `work_content` | 2 |
| 74 | `work_unavailable` | 2 |
| 75 | `personal_saved` | 2 |

`personal_saved`'s field deserializer is `0x141230b40`: it compares the field
name against `revision` (8) and `operation` (9), then looks the name up in the
table at `0x142e2fe08` with count 2. So the two fields are **`operation` and
`revision`**; their value types were not established (the deserializer is
data-driven through `serde_json::Value`). The client resends the same record
every ~100 s while nothing answers; what it does with an unknown or missing
reply is likewise unproven.

`work_content`'s 2 elements line up with the field pool `work_id data`
(`0x1427195f5`), `work_ready`'s 3 with a page-style `{work_id,index,total}` -
both are **candidates, not proven field lists**.

## 3. How the client loads a base

- `get_progress` is sent at login and then every 10 minutes; the server
  answers with the stored `progress` pages (`progress` has `{index,total,data}`
  - field deserializer `0x141230980`, table `0x142e2fdc8`).
- `progress` JSON includes `arts` (`{"list":[ids],"next":n}`) - only the ids of
  the player's works - plus `book` (`list/lost/book_destinations`), inventory,
  location, etc. The works themselves are fetched separately by id.
- Therefore serving uploaded works back means answering the `fetch_work`
  family (or filling the works store the client reads), while `get_progress`
  only carries the id list. How the 2103 client merges a server base with its
  local edit journal (by the `base` hash?) was not established.

## 4. What was implemented

Both servers now treat `put_work` as a real, persisted client request instead
of a logged no-op (they previously decided it as `request` and ignored it).

Shared rules, in both implementations:

- Chunks are accumulated per session and work id; `index:0` starts a record,
  every later chunk must belong to a record with the same `total`.
- An identical repeated chunk is ignored (retry); a conflicting chunk, an
  out-of-order chunk or a malformed frame drops the record.
- Limits: `total <= 256`, chunk `<= 512 KiB` of base64, upload `<= 4 MiB` of
  base64, decoded `<= 8 MiB`, stored work `<= 2 MiB`, `<= 256` works per player.
- The complete stream is base64-decoded per chunk, concatenated, gunzipped with
  a size cap, required to be valid UTF-8 and a JSON object/array, hashed with
  SHA-256 and stored.
- Storage is per account and work id. The same hash keeps the revision;
  different content bumps it; a malformed upload never overwrites a stored one.

C# (`znw_pb-server`):

- `sql/schema.sql`: new `dbo.player_works(player_id, work_id, revision,
  content_hash, payload, updated_at)`, PK `(player_id, work_id)`, FK to
  `players` with cascade; `ResetProfile` wipes it.
- `SqlStateStore`: `SaveWork`, `LoadWork`, `ListWorks`, `CountWorks`.
- `ClientSession.WorkUploads`; `WorkUpload` (`Server/WorkUpload.cs`);
  `GameServer.HandlePutWork` / `StoreWork` (`GameServer.World.cs`), dispatched
  from `GameServer.Handle.cs`.

Python (`pebble-re`):

- `_re/server.py`: `works_path`/`load_works`/`save_work`/`handle_put_work`
  (STATE file `works-<id>.json` written atomically through a `.tmp` +
  `os.replace`), dispatch branch, removed from `NEW_2001_MESSAGES`, wiped by
  `reset_profile`.

No acknowledgement frame is sent, deliberately: the exact `personal_saved`
values cannot be derived from the client with evidence, and the project rule is
to never answer an unproven shape with a guessed frame.

## 5. Tests

- C# `tests\ZnwPbServer.Tests`: 632 passed, 0 failed. New checks: reassembly and
  storage, identical resend keeps the revision, changed content bumps it,
  malformed frame does not overwrite, listing per account.
- Python `_re\test_server_protocol.py`: 132 passed, 2 skipped. New
  `test_put_work_is_reassembled_and_idempotent`.

## 6. Unproven and how to verify in game

1. **Acknowledgement.** `personal_saved {operation, revision}` - types
   unknown. In game: upload a book/painting, watch the wire log; today the same
   `put_work` repeats every ~100 s. With my change the log shows
   `put_work stored work=N revision=1` once and `put_work unchanged …` on
   retries (idempotent), but the client will keep retrying because nothing is
   acked. If a future pass proves the values, one frame clears it.
2. **Fetch path.** `fetch_work/work_content/work_ready` field lists are
   candidates. In game: a fresh install of the same account should list the
   same `arts.list` ids after login (`get_progress`); if the library shows
   "work unavailable", the fetch reply is missing - that is the remaining
   server piece.
3. **Profile saves.** The client never sent `save_progress` in the observed
   sessions; if it only does so on a clean exit or a specific UI action, that
   is a client-side behaviour we cannot force from the server. Verify by
   logging out cleanly once and checking the log for `save_progress`; if it is
   still absent, the fix has to be client-side (a clientside mod that sends the
   serialized progress, `0x14133a210`, as `save_progress` pages).

## 7. Reproducing the payload decode

Any `put_work` line from a server log:

```python
import base64, gzip, json
data = frame["data"]
work = json.loads(gzip.decompress(base64.b64decode(data)))
```

# 2801 chat commands and item pickup - causes, fixes, verification

Recorded 2026-12-31. Two live regressions on build **2801** (`2026122801`) in our
Hub/Home, reported by a player running our launcher with the 50-hook native mod set
(`--native-mods` = `all` except `hub_backdrop.hall_plan*` and `superflat_plain.*`):

1. `/c` ("clear chat") stopped working; `.c` did nothing; dot commands appeared in
   chat as `<player> .xyz`.
2. Picking items up did not register on the 2801 client - the item was not shown
   as taken.

Targets: pebble-re
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (2801 exe
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`;
2301 exe `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`), znw server
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server` (dev server on
`127.0.0.1:28444`, log
`runtime\logs\server-20261231-144012-068.log`).

## Answers in one table

| reported symptom | cause | fix | status |
|---|---|---|---|
| `/c` (clear chat) no longer works | `/c` is **not** clear chat on either build: slash-prefix rewrites `/c` to `.c`, which the server handles as the creative/survival toggle (`GameServer.Social.cs:2432`). Stock clear chat is `/clearchat` (also `/cc`, `/cls`). The server did not refuse it: it answered `game_mode`, and the 2801 client applied it. | no change needed for `/c`; the real clear-chat commands were verified (`/cc` live chat length 6 -> 0, `/clearchat` dispatches to the stock handler) | verified |
| `.c` does nothing | it is the same `.c` toggle as `/c`; on 2801 it reaches the server and the client latch changes. (`game_mode` works on 2801.) | no change needed | verified |
| dot commands shown in chat as `<player> .xyz` | the stock chat-submit chain's local-display block prints every declined non-`/` line as `\t<Player> <text>` (`0x142e96a6e`) through the printer `0x1403C5F60`; the 2801 decline-mark stub resumed into that block. | 2801 decline-mark stub now saves the length, sets the forward flag and jumps to the epilogue, skipping the local echo; 2301 untouched | fixed and verified live |
| pickup does not register (block-break drops) | (a) 2801 block breaks send `harvest_ground_item` (tag `0xB4`) - the server had no case for it and dropped it as an unknown 2801 request; (b) `instant_pickup` on 2801 only handled `0xB3`; (c) `instant_pickup` treated a null return from the pickup wrapper as "add failed", but the wrapper's return is not a status - every game caller reads the leftover stack from `out`, and the 2801 wrapper returns null after a successful add. | (a) server routes `harvest_ground_item` through `HandleGroundItemUpdate` and adds it to `HubRules.Mined`; (b) `SiteConfig.harvest_tag = Some(0xB4)` on 2801 (`None` on 2301); (c) the handler reads the leftover from `out+0x16` and never ignores a null return | fixed and verified live (client); server part verified by the test suite (the running dev server was not restarted) |
| normal item pickup | works: `take_ground_items` -> `ground_taken` - live in Home and Hall | none | verified live |

## 1. `/c`, `.c`, clear chat and the dot-command echo

### 1.1 What `/c` really is

- **Client slash-prefix mod** (`mods/clientside/src/slash_prefix_1207.py`):
  - 2801 `_H2801` / `_make_declined` helper, lines 3934-3955:
    `cmp ax, '/c'` -> `c_dot` -> `mov byte [rsi], '.'`; the line is resumed as
    `.c`.
  - 2301 `_H2301` helper, lines 2932-2953: exactly the same (`/c` -> `.c`).
  - `/s` stays a local mode apply; `t_cs` only tests `/c` and `/s`.
- **Server** `src/ZnwPbServer.Core/Server/GameServer.Social.cs:2432`:
  ```csharp
  if (head == ".c" && parts.Length == 1)
  {
      SetPlayerModeByChoice(state, state.Mode == "creative" ? "survival" : "creative");
  }
  ```
  `SetPlayerMode` sends `{"type":"game_mode","mode":...}` (line 1400).
- **Clear chat** is stock `/clearchat`: the 2801 dispatcher `0x1404B0020`
  (decompile `_re/decompiled/zword/2801/dispatcher_2801__1404b0020.c` lines
  629-647, `case 8`, length 10) compares `/clearchat` and sets the chat vector
  length at `rcx[0x3530]` = `client + 0x1a980` to 0. `/cc` and `/cls` are
  slash-prefix aliases that call the dispatcher with `/clearchat`
  (`_make_clear_stub_2801`, lines 4510-4557); any other single-slash line falls
  through to the `.` rewrite.
- The `_re/proxy.py` `.c` handler (line 2123) and `_re/server.py` (line 5285) are
  also the creative/survival toggle, not clean chat.

### 1.2 Player/dev-server evidence

The launcher log the player's launch left is
`%LOCALAPPDATA%\Temp\opencode\user-launch\launcher.log` (written 17:50:21):

```
Started Pebble.exe pid 25236 (memory: 131 patches from 21 mod(s))
native: injected pebble_native.dll at 0x7fff5a3e0000 (50 hook(s), thunk page 0x7ff6b0860000)
```

So the player's launcher runs 50 hooks (same set as the task names). The 19:47:44
Pebble process in the dev log was the live probe session `v2801fix1`:

```
19:48:32.368 C>S 105: {"type":"hello","version":4,"name":"v2801fix1",...,"build":2026122801}
19:48:33.636 join home:5faea4bd4a72c540cbb76624f0fbcd15 for v2801fix1 in 177.4 ms
19:48:59.451 C>S 49: {"type":"channel_chat","text":".c","global":true}
19:48:59.618 S>C 38: {"type":"game_mode","mode":"survival"}
19:49:09.938 C>S 49: {"type":"channel_chat","text":".c","global":true}
19:49:10.027 S>C 38: {"type":"game_mode","mode":"creative"}
19:49:20.505 C>S 50: {"type":"channel_chat","text":".ct","global":true}
19:49:20.506 S>C 68: {"type":"error","message":"\u0001\u00027unknown cheat command: .ct"}
19:49:33.932 C>S 51: {"type":"channel_chat","text":".hub","global":true}
19:49:34.080 join hall for v2801fix1 in 108.0 ms
19:49:44.695 C>S 49: {"type":"channel_chat","text":".c","global":true}
19:49:44.784 S>C 38: {"type":"game_mode","mode":"survival"}
19:49:46.900 C>S 49: {"type":"channel_chat","text":".c","global":true}
19:49:47.023 S>C 38: {"type":"game_mode","mode":"creative"}
```

The `/c` arrived as `.c`; the server answered `game_mode`, never a refusal, and
creative was allowed in the Home. (The `.ct` line is a typing glitch of the probe,
not a server decision.) The earlier player session `www` on 2801 shows the same:

```
18:51:50.948 C>S 49: {"type":"channel_chat","text":"hb","global":true}
18:51:51.325 S>C 193: {"type":"styled_chat","from":{"id":"b203...","name":"www",...},"text":"hb",...}
18:51:51.960 C>S 50: {"type":"channel_chat","text":".hu","global":true}
18:51:51.961 S>C 68: {"type":"error","message":"\u0001\u00027unknown cheat command: .hu"}
18:51:53.943 C>S 51: {"type":"channel_chat","text":".hub","global":true}
18:51:54.072 join hall for www in 91.5 ms
18:52:07.785 C>S 49: {"type":"channel_chat","text":".c","global":true}
18:52:07.948 S>C 38: {"type":"game_mode","mode":"survival"}
18:52:12.123 C>S 49: {"type":"channel_chat","text":".c","global":true}
18:52:12.275 S>C 38: {"type":"game_mode","mode":"creative"}
```

`hb` there was plain chat (no dot) and the server broadcast it; `.hu` was answered
with `unknown cheat command: .hu`; `.hub` joined the Hall; `.c` toggled the mode.

### 1.3 Live verification of `/c` on 2801 after the fixes

Final run (`fix-live-8`, 50 hooks, Frida on the chat chain and client struct):

```
=== home_/c_1 ===
  ev main_stub '/c'
  ev dispatcher_entry '.c'
  ev decline_mark_hook '.c'
  ev call_stub_branch_send '.c'
  ev printer_entry 'Game mode set to Survival.'
  log: 21:11:12.356 C>S 49: {"type":"channel_chat","text":".c","global":true}
  log: 21:11:12.914 S>C 38: {"type":"game_mode","mode":"survival"}
  server_creative: 0 -> 0   fly_cap: 0 -> 0
=== home_/c_2 ===
  ev printer_entry 'Game mode set to Creative.'
  log: 21:11:18.015 C>S 49: {"type":"channel_chat","text":".c","global":true}
  log: 21:11:18.538 S>C 38: {"type":"game_mode","mode":"creative"}
  server_creative: 0 -> 1   fly_cap: 0 -> 1
=== home_/c_to_survival ===
  ev printer_entry 'Game mode set to Survival.'
  log: 21:11:25.366 C>S 49: {"type":"channel_chat","text":".c","global":true}
  log: 21:11:25.610 S>C 38: {"type":"game_mode","mode":"survival"}
  server_creative: 1 -> 0
```

`server_creative` is the 2801 client latch `client+0xD816` written by the game's
`game_mode` arm (see `znw_pb-server/mods/superflat_plain/native/mod.rs`
`CLIENT_SERVER_CREATIVE_2801`), `fly_cap` is `client+0x1C299` (`_H2801["FLY_CAP"]`).
It toggles, so the 2801 `game_mode` handler works.

### 1.4 Clear chat

- Live `/cc` (`fix-live-8`, reliable snapshots - the probe does not read the
  per-thread TLS template): `chat_len` `6 -> 0`, chain
  `main_stub '/cc'` -> `dispatcher_entry '/clearchat'` (the alias stub).
- `/clearchat` itself passes through the main stub unchanged (clear stub
  `pass`) and the stock dispatcher clears `client+0x1A980`; that is the same
  handler `/cc` reaches. An earlier probe run (`fix-live-3`) also showed
  `dispatcher_entry '/clearchat'`, but its before-snapshot had a probe bug
  (reading the .tls template), so it is not cited as the live proof.
- Offline `SlashPrefix2801Tests.test_2801_summon_and_clearchat_aliases`
  (`_re/test_slash_prefix_1207.py:1976`) asserts `/clearchat` passes through and
  `/cc`, `/cls` dispatch `/clearchat`.

### 1.5 The `<player> .xyz` echo: cause, 2301 comparison, fix

**Cause (stock client, both builds).** When the command dispatcher declines a
line whose first byte is not `/`, the chat-submit chain formats the line as a
player chat message and prints it locally. 2801 decompile
`_re/decompiled/zword/2801/chat_chain_2801.c`:

```c
uint64_t v3 = sub_1404b0020(rcx, v1);
if ((uint8_t)v3 != 0) return v3;
if (*(uint8_t*)v1 != 0x2f) {
    ...
    sub_142daa7b0(rsp - 0x4d8, 0x142e96a6e, rsp - 0x2b8);
    v4 = *(uint64_t*)(rsp - 0x4d0);
    v1 = sub_1403c5f60(rcx, v4, *(uint64_t*)(rsp - 0x4c8));   // local chat print
```

Instruction-level for 2801 (exe):

```
0x14008a466 lea rax, [rsp + 0x1a0]          <- CHAT_PATH (god_mode.chat hook)
0x14008a46e mov qword ptr [rsp + 0x420], rax <- DECLINE_MARK_HOOK
0x14008a485 lea rdx, [rip + 0x2e0c5e2]       -> 0x142e96a6e = "\t<Player> \xc0"
0x14008a49c call 0x142daa7b0                 (format)
0x14008a4b7 call 0x1403c5f60                 (chat printer)
0x14008a808                                    <- EPILOGUE
```

The 2301 equivalent is identical (different addresses):
`0x140078FC6 lea rax,[rsp+0x190]`, `0x140078FCE mov [rsp+0x3c0],rax`,
`0x1426e98b6 = "\t<Player> \xc0"`, printer `0x14032B0A0`. Its decline-mark stub
(`_make_decline_mark_stub_2301`, lines 3365-3390) also only saves the length and
replays the store; it does **not** zero or shorten the length.

**Conclusion about 2301:** we could **not** prove that 2301 showed no line - on the
contrary, the 2301 stock code and the 2301 stub are the same as the old 2801 ones,
so the 2301 build has the same local echo. The 2301 table was left untouched as
instructed.

**2801 fix.** `_make_decline_mark_stub_2801` (lines 4369-4412) now only runs on
the chain's local-display path (reached when the dispatcher returns 0 and
`text[0] != '/'`; the 2801 dispatch-decline stub returns 0 only for lines starting
with `.`). It:

1. checks `text[0] == '.'`;
2. sets the forward flag and saves the trimmed length into
   `DECLINE_LEN_ADDRESS` (used by the decline-call stub to forward the line);
3. jumps straight to `EPILOGUE` (`0x14008A808`) instead of resuming into the
   format + printer block.

The new stub is 0x26 bytes (was 0x38, slot 0x38) - it fits the cave. New offline
test `SlashPrefix2801Tests.test_2801_decline_mark_skips_the_local_dot_echo`
(`_re/test_slash_prefix_1207.py`) runs the stub in Unicorn and asserts
`ends == [EPILOGUE]`, no printer call, flag 1 and saved length for `.hub`, and
no flag for `hello`.

**Live proof:** in `fix-live-8`, `/c`, `/c`, `/c`, `.hu`, `.hub`, `.d 3 1` all
have `decline_mark_hook` -> `call_stub_branch_send` and **no** `printer_entry`
carrying `<Player> ...`; the only printer lines are the server/client notices,
e.g. `§7unknown cheat command: .hu`, `§7Joining the Hub`,
`§7dropped 1 item 3 at your feet`, `Game mode set to ...`. In `fix-live-2` the
`.hu` step printed only `§7unknown cheat command: .hu` after
`mark_stub` -> `epilogue` -> `call_stub_branch_send`.

## 2. Item pickup

### 2.1 The pickup wire path that works

Normal server ground items are taken in batches by the 2801 client with
`take_ground_items` (`claims: [[request, id, count]]`), and the server answers
`ground_news` gone + `ground_taken` (`GameServer.World.cs:3146-3166`,
`HandleTakeGroundItems` lines 3358-3388). Live:

- Home, `fix-live-8`, `.d 3 1`:
  ```
  21:12:36.348 C>S 53: {"type":"channel_chat","text":".d 3 1","global":true}
  21:12:37.334 S>C 199: {"type":"ground_news","realm":{"kind":"home",...},"items":[{"id":16492842785179590395,"stack":{"id":3,"n":1},...}],"gone":[]}
  21:12:37.345 C>S 133: {"type":"take_ground_items","realm":{"kind":"home",...},"claims":[[2,16492842785179590395,1]]}
  21:12:37.934 S>C 130: {"type":"ground_news","realm":{"kind":"home",...},"items":[],"gone":[16492842785179590395]}
  21:12:37.934 S>C 159: {"type":"ground_taken","realm":{"kind":"home",...},"request":2,"id":16492842785179590395,"stack":{"id":3,"n":1},"seq":4}
  ```
  `ground_len` went 18 -> 18 (spawned and removed).
- Home, earlier session 18:26: `take_ground_items` 18:26:27.295 -> `ground_taken`
  18:26:27.483 (request 1, stack 578).
- Hall, `fix-live-3`, `.d 3 1`:
  `take_ground_items` 20:42:15.269 -> `ground_taken` 20:42:15.763 (request 1,
  stack 3). So ordinary pickups register in both realms.

### 2.2 Cause A (server): `harvest_ground_item` (tag `0xB4`) was unhandled

The 2801 ClientMessage enum has both `mine_ground_item` (`0xB3`) and the new
`harvest_ground_item` (`0xB4`, `docs/builds/2801/protocol.md` line 1039,
serializer arm `0x141edcbd2`). The 2801 ground-item update
`0x140205450..0x140207c66` (`_re/decompiled/zword/2801/ground_items_2801.c`)
builds `0xB3` at line 1046 and `0xB4` at line 1069; both copies put the 32-byte
`ItemStack` at message `+0x60` (id `+0x14`, count `+0x16`), share the queue call
at `0x141514a50` (`0x1402075DC`) and the skip flag `+0xb8a` (line 592).

Live 2801 dev log shows ordinary block breaks using `0xB4`:

```
19:27:17.562 C>S 300: {"type":"harvest_ground_item","realm":{"kind":"home","owner":"ad8e..."},"item":{"id":13228533982643882710,"stack":{"id":3,"n":1},"p":[...],"delay":0.1166666,"held":true,"max":64},"cell":[1194,67,1237],"state":256,
   2801 request: harvest_ground_item ...
19:27:21.666 C>S 300: {"type":"harvest_ground_item","realm":{"kind":"home","owner":"ad8e..."},"item":{"id":16875688476466179576,"stack":{"id":234,"n":1},...},"cell":[1192,67,1239],"stat
```

and at 16:20:33.657 the line is short enough to show the tail:
`..."cell":[1252,69,1158],"state":256,"hand":1}`.

The server's switch in `src/ZnwPbServer.Core/Server/GameServer.Handle.cs` had only:

```csharp
case "drop_ground_item":
case "throw_ground_item":
case "mine_ground_item":
    HandleGroundItemUpdate(state, msg, t);
    break;
```

`harvest_ground_item` was listed in `New2801Messages` with `"request"`, so the
default branch logged `2801 request: harvest_ground_item` and dropped it. No
`ground_dropped`/`ground_news` reply, no entry in the ledger. The client kept
re-sending `harvest_ground_item` about once a second for the same stack while it
stayed pending - observed for item 5 in `fix-live-1` at 19:50:50.124 .. 19:50:57.931
(every ~0.8 s) and for item 3 in `fix-live-2` at 19:50:29.944 / 19:50:36.866.
Nothing ever picked it up; the item stayed visible ("not shown as taken").

**Server fix:**

- `GameServer.Handle.cs`: added `case "harvest_ground_item":` to the
  `HandleGroundItemUpdate` cases (now lines 424-429) and removed
  `["harvest_ground_item"] = "request"` from `New2801Messages`.
- `Features/HubRules.cs`: added `"harvest_ground_item"` to `HubRules.Mined`, so
  the Hub treats a harvested block as a real mined drop (`HubGroundItem.Accept`),
  never returning it or triggering the "Items can't be dropped in the Hub."
  notice (`GameServer.World.cs:3339`).
- Tests:
  - `tests/ZnwPbServer.Tests/HubRulesPureTests.cs`: new check
    `HubRules.GroundItem(true, false, "harvest_ground_item", 3, 1) == HubGroundItem.Accept`.
  - `tests/ZnwPbServer.Tests/Program.cs` (ground item section, around line 2911):
    a 2801-shaped `harvest_ground_item` with `item`, `cell`, `state`, `hand`, then
    asserts `ground_dropped`, `ground_news`, `take_ground_items` ->
    `ground_taken` ("harvest_ground_item drop is taken like a mine").

The 2301 behaviour is unchanged: `harvest_ground_item` does not exist on 2301,
`HubRules.Mined` only affects a frame type no 2301 client sends, and
`instant_pickup`'s 2301 site keeps `harvest_tag: None`.

### 2.3 Cause B (client): `instant_pickup` on 2801 ignored `0xB4` and misread the pickup wrapper's return

Two defects in `mods/native/pebble_native/src/mods/instant_pickup.rs`:

1. **Tag table.** `SiteConfig` held one `tag`. `SITE_2801.tag` was `0xB3`
   (`mine_ground_item`) and the module docs said `0xB4` "passes through". Live
   2801 breaks produce `0xB4`, so the hook returned `ACTION_CONTINUE`: it did not
   add the item to the inventory and did not mark the entry skipped.
2. **Return value.** `run_hook` did:
   ```rust
   let returned = add(out.as_mut_ptr(), client, stack.as_mut_ptr());
   if returned.is_null() {
       let _ = PEBBLE_INSTANT_PICKUP_DBG_ADD_FAILED.fetch_add(1, Ordering::Relaxed);
       return ACTION_CONTINUE;
   }
   ```
   The game's pickup wrapper `0x14037caf0` (2801, twin of 2301 `sub_1402ee0f0`)
   does **not** return a success/failure pointer. It returns `v3` from whatever
   its last internal call left in `rax`; on the early "nothing was added" path it
   ends with `sub_14228f840` (the Rust dealloc, void) and on 2801 a successful
   add also returned null in live runs. Every stock caller ignores `rax` and
   reads the leftover stack from the caller-provided `out` buffer: `out+0x14` =
   item id, `out+0x16` = leftover count (e.g. callers at `0x14039d432` reads
   `[rsp+0x184]`/`[rsp+0x186]`, `0x140185704` reads `[rsp+0xa4]`/`[rsp+0xa6]`,
   `0x140208a84`, `0x14020ccfe`, `0x1403e0e29`, `0x1404d2aeb`). The wrapper
   writes `out` at `pickup_2801__14037caf0.c:37-39`, before any return.

   Live proof of the misread: in `fix-live-6`, the 2801 hook ran 5 times on
   `0xB3`/`0xB4` block drops, `DBG_ADD_FAILED` rose 0 -> 5 and the mod passed the
   frames through, even though the wrapper had added to the inventory.

**Client fix:**

- `SiteConfig` gained `harvest_tag: Option<u64>`. `SITE_2301` = `None`,
  `SITE_2801` = `Some(TAG_HARVEST_GROUND_ITEM_2801)` (`0xB4`).
- `policy_for_tags(tag, mine_tag, harvest_tag, enabled)` handles both tags;
  `policy_for_tag` is kept as `policy_for_tags(tag, mine_tag, None, enabled)` for
  the 2301 path. `run_hook` uses `policy_for_tags(tag, site.tag, site.harvest_tag, enabled)`.
- `run_hook` now checks `game::module_base() != 0`, calls the wrapper, and reads
  the leftover from `out+0x16`; the wrapper's return value is ignored.
- Manifest `manifest/instant_pickup-2801.json` description updated.
- Rust tests (`cargo test --release instant_pickup`): **22 passed**, including
  new `policy_for_tags_adds_mine_and_harvest_on_2801`,
  `the_2801_seam_adds_harvest_tags_like_mine` (full/disabled/full-inventory/partial)
  and `a_null_return_from_the_wrapper_still_uses_the_leftover`.
- `_re/native_checks/instant_pickup.py`: `CASES_2801` now expects `0xB4` to be
  handled (add, full, partial, disabled); `expected_case` takes `harvest_tag`.
- `_re/native_check` for the four instant_pickup entries: **PASS** (20 2801
  cases, 1 2801 addresses, 16 2301 cases, 1 2301 addresses).

### 2.4 Live verification of the client pickup fix

`fix-live-7` (DLL rebuilt at 21:06:20, 50 hooks, fresh Home in survival):

```
=== home_break_1 ===
  pickup diff: {'DBG_HITS': (0, 1), 'DBG_ADDED': (0, 1), 'DBG_MARKED': (0, 1),
    'DBG_LAST_ITEM': (0, 3), 'DBG_LAST_COUNT': (0, 1),
    'DBG_LAST_TAG': (0, 180), 'DBG_LAST_INDEX': (0, 11)}
  log: 21:08:08.244 S>C 193: {"type":"blocks_changed",...,"edits":[{"position":[1252,67,1308],"state":0}]}
  log: 21:08:09.997 S>C 193: {"type":"blocks_changed",...,"edits":[{"position":[1252,66,1308],"state":0}]}
  extra: {'broke': True}
=== home_after_break ===
  pickup diff: {'DBG_HITS': (1, 2), 'DBG_ADDED': (1, 2), 'DBG_MARKED': (1, 2),
    'DBG_LAST_ITEM': (3, 5), 'DBG_LAST_INDEX': (11, 12)}
  log: 21:08:16.611 S>C 193: {"type":"blocks_changed",...,"edits":[{"position":[1252,65,1309],"state":0}]}
```

- `DBG_LAST_TAG` is `180` = `0xB4` (`harvest_ground_item`): the tag that used to
  pass through is now intercepted.
- For every break there is **no** `harvest_ground_item`, `mine_ground_item`,
  `ground_news`, `ground_dropped` or "Items can't be dropped in the Hub."
  notice in the dev log - only `blocks_changed`.
- `chat_len` stayed 3 during the breaks (no local echo, no notice).
- The item was added to the inventory and the ground entry marked skipped
  (`DBG_ADDED` = `DBG_MARKED` = 2).

The final run (`fix-live-8`) reproduced it on 6 drops in one drag: `DBG_HITS`
0 -> 7, `DBG_ADDED` 0 -> 6, `DBG_MARKED` 0 -> 6, `DBG_OTHER_TAG` 0 -> 1,
`DBG_LAST_TAG` 180, `DBG_LAST_ITEM` 5; the single other tag was a flower drop
(`ground_queue_call tag=172 item=578`), which the server filed and the client
took back at 21:11:39.828 (`take_ground_items`) -> 21:11:39.948
(`ground_taken` request 1, stack 578).

### 2.5 The Hub rule / Hall behaviour

- The read-only Hub is the server's room: a player's own drop there is returned to
  the owner (`ReturnHubGroundItem`, `GameServer.World.cs:3254`) and the notice
  "Items can't be dropped in the Hub." is rate-limited per player/stack/place to
  one per 10 s (`HubDropNotice`, `GameServer.World.cs:3320-3339`). This is by
  design for player drops.
- With `harvest_ground_item` in `HubRules.Mined`, a block broken in the Hub is
  treated as a real mined drop (`Accept`), so it does not trigger that notice and
  is not refused like a player drop.
- A block broken by a player running `instant_pickup` does not send any frame at
  all (the send is skipped in the client), so in the Hall it leaves no visible
  item and triggers no notice either.
- **Remaining observation (not fixed):** a 2801 client in the Hall re-sends its
  built-in Hall ground items about once a second as `drop_ground_item` (item 6
  `planks` twice and item 344 `canvas_3x2` once; the item id changes each time).
  The server's Hub rule returns each one to the owner and sends `ground_news`,
  which makes the client re-send it again: the Hall ledger keeps a new item id
  every ~0.5-1 s, and the rate-limited "Items can't be dropped in the Hub."
  notice still appears about every 10 s for every 2801 client in the Hall
  (observed 25 times for `www` in 18:50-18:51 and 21 times for `v2801fix1` in
  19:51-19:53). `HubRules.ClientSignItemId` is only the 2301 Wooden Sign (`609`),
  not these 2801 template items. This is a separate server-side HubRules topic
  (see `registry-ids.md` section 5) and was not changed here.

### 2.6 Local drop removal and pickup latency (2027-01-01)

The earlier `+0xb8a` check did not prove removal. Returning to `0x1402075e1`
with `al = 1` ran bookkeeping for a successful network send, including writing
an entity ID at `0x140207718`, even though the pickup was entirely local.
The 2801 handler now disposes of the unsent message and consumed ground entry,
then compacts the vector. Partial pickups retain the remaining count at
`entry+0x506` and in the outgoing message.

Exiting through `0x140207952` after each removal limited the handler to one
pickup per update. The handler now adjusts the unvisited indices from `r12`
to `[rsp+0xa0]`, charges one unit against `[rsp+0x98]`, and resumes at
`0x140206240`. The client still waits for confirmed block edits.

The server reuses the joined Home world metadata to avoid an extra player
query before each confirmation. On the local lab account, repeating an
unchanged cell edit took a median 95.5 ms before and 48 ms after the change
(12 warm samples per build, identical terrain snapshots). This measures
edit acknowledgements only. The batch continuation was tested with synthetic
indices and verified against the executable bytes.

## 3. Verification results

All commands run 2026-12-31 from the paths below; no commit was made.

| check | command | result |
|---|---|---|
| slash-prefix unit suite | `PEBBLE_EXTRA_MODS=<znw>\mods python -m unittest _re.test_slash_prefix_1207` (cwd pebble-re) | `Ran 95 tests ... OK` (94 before; +1 new test) |
| 2801 dry run | `python -m mods.clientside.src.launcher --dry-run --game <2801 exe> --native-mods all` | exit 0; `Verified 131 patches from 21 mod(s), skipped 1`; `native: 57 hooks from 23 mods; byte patches: 131`; `caves 2801: 23 runtime-verified, 0 proposed`; `Nothing written; no game process started.` |
| native differential | `python -m _re.native_check --hook instant_pickup.mine_ground_item@2801 --hook instant_pickup.addresses@2801 --hook instant_pickup.mine_ground_item@2301 --hook instant_pickup.addresses@2301` | exit 0; `result: PASS` (20 + 1 + 16 + 1 cases, 0 fail) |
| Rust crate (instant_pickup) | `cargo test --release instant_pickup` in `mods/native/pebble_native` | `22 passed; 0 failed` |
| Rust crate (all) | `cargo test --release --lib` | `488 passed; 0 failed` (contract: 2 passed) |
| DLL build | `cargo build --release` in `mods/native/pebble_native` | exit 0; `target\release\pebble_native.dll` 601,600 bytes, SHA-256 `CE39E149EEF66532E7D62842016108901E9E5F219B2A5F5C6829B5A7F616B4F4` |
| server build | `dotnet build ZnwPbServer.slnx -c Release --no-restore` (cwd znw_pb-server) | `Build succeeded. 0 Error(s)` |
| server tests | `dotnet run --project tests\ZnwPbServer.Tests\ZnwPbServer.Tests.csproj -c Release --no-build` | `1266 passed, 2 failed` (log `%LOCALAPPDATA%\Temp\opencode\znw-tests-chat2801.log`); new harvest checks pass: `harvest_ground_item drop broadcasts ground_dropped`, `... ground_news`, `... is taken like a mine`. The 2 failures are in the pre-existing `arrivals` group (`arrivals: back in the Home the entry landing names where it left; got: 1`, `arrivals: the place is kept with the account; got: {"feet":[1209.5,75,1169.5],...}`); an arrivals-only run also fails (`arrivals: leaving by /hub: .hub joins the hall; got: null`), so they are unrelated to these changes (baseline was 1264/1265). |

The dry run's hook count is 57 (not 56) because the concurrent 2801 hub_backdrop work
in the working tree added `hub_backdrop.hall_portal_stands` to the all-hooks roster;
the player's 50-hook subset (`fix-live-*`) is the one in the task.

## 4. Live run evidence

Runs used `bglogin.join_world` with a fresh guest account, the 50-hook list and
the dev server `127.0.0.1:28444`; the client was attached with Frida to the chat
chain (`route_hook 0x14005A964`, `main_stub 0x143D05DE4`,
`local_scan 0x143ACD9D0`, `dispatcher 0x1404B0020`, `chat_path 0x14008A466`,
`decline_mark 0x14008A46E`, `call_stub 0x143D3B654`, `printer 0x1403C5F60`,
`epilogue 0x14008A808`, ground queue call `0x1402075DC`) and client fields
(`ground items len` at `+0x19BD8`, chat vector len at `+0x1A980`,
`server_creative` at `+0xD816`, `fly_cap` at `+0x1C299`). Full JSON results:

- `%LOCALAPPDATA%\Temp\opencode\fix-live-1\result.json` - pre-fix reproduction
  (harvest frames sent and ignored; dot echo present in the server-only sense
  and pickup loop).
- `%LOCALAPPDATA%\Temp\opencode\fix-live-2\result.json` - after the first fixes
  (dot echo suppressed, `/c`/`.c` toggles).
- `%LOCALAPPDATA%\Temp\opencode\fix-live-3\result.json` - dot echo, clear chat.
- `%LOCALAPPDATA%\Temp\opencode\fix-live-6\result.json` - block breaks produced
  `0xB3`/`0xB4` that failed the old null-return check (`ADD_FAILED` 0 -> 5).
- `%LOCALAPPDATA%\Temp\opencode\fix-live-7\result.json` - after the null-return
  fix: block breaks added/marked (`LAST_TAG` 180).
- `%LOCALAPPDATA%\Temp\opencode\fix-live-8\result.json` - final combined run:
  `/c` toggle, 6 instant block-break pickups, `/cc` clear, `.d` pickup.

## 5. Changed files

pebble-re (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`):

- `mods/native/pebble_native/src/mods/instant_pickup.rs` - `SiteConfig.harvest_tag`,
  `SITE_2801` handles `0xB3` and `0xB4`, `policy_for_tags`, leftover read from
  `out` (no null-return failure), docs and tests.
- `mods/native/pebble_native/manifest/instant_pickup-2801.json` - description
  updated for both handled tags.
- `_re/native_checks/instant_pickup.py` - 2801 harvest cases and expected rule.
- `mods/clientside/src/slash_prefix_1207.py` - `_make_decline_mark_stub_2801`
  skips the stock local echo for dot lines; docstring.
- `_re/test_slash_prefix_1207.py` - new
  `test_2801_decline_mark_skips_the_local_dot_echo` (95 tests total).
- `docs/builds/2801/chat-commands-2801.md` - this report.
- Build artifact (not committed): `mods/native/pebble_native/target/release/pebble_native.dll`.

znw_pb-server (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server`):

- `src/ZnwPbServer.Core/Server/GameServer.Handle.cs` - `case "harvest_ground_item"`
  routed to `HandleGroundItemUpdate`; removed from `New2801Messages`.
- `src/ZnwPbServer.Core/Features/HubRules.cs` - `harvest_ground_item` added to `Mined`.
- `tests/ZnwPbServer.Tests/HubRulesPureTests.cs` - harvest Hub-floor check.
- `tests/ZnwPbServer.Tests/Program.cs` - end-to-end harvest drop/take test.

## 6. Unverified / open

- The running dev server (`127.0.0.1:28444`) was not restarted (per the shared
  brief), so the live 2801 runs above exercised the client fix
  (`instant_pickup`); the server-side `harvest_ground_item` handling is verified
  by the freshly built server test suite, not by the running dev server. Once
  the dev server is restarted, a 2801 client without `instant_pickup` will file
  its `harvest_ground_item` drops through `HandleGroundItemUpdate`.
- The 2801 Hall-load `drop_ground_item` replay (items 6/344) and the resulting
  repeated "Items can't be dropped in the Hub." notice / ledger growth are
  unchanged and need a separate HubRules decision (section 2.5).
- `2301` was only verified statically for this report (the 2301 tables and
  manifests were not changed); no 2301 live run was made in this pass.

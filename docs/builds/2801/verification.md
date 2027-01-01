# Build 2801 (`2026122801`) - verification record

Status on 2026-12-31 09:00: **`DEFAULT_ID` is `2801`.** Every rung of the
ladder in `docs/tooling/UPDATING.md` section 9 passed on 2801; 2301 stays
registered and fully ported (`--build 2301`). The last rung - the user in
game - is open.

## Identity

| field | value |
|---|---|
| number | `2026122801` |
| SHA-256 | `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2` |
| size | 64,183,808 bytes |
| PE timestamp | 1798602158 (2026-12-30 03:42:38 UTC) |
| updater copy (what a plain launch takes) | `C:\Users\User\AppData\Roaming\Pebble\updates\2026122801\Pebble\Pebble.exe` |
| working copy | `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe` |
| release zip | `C:\Users\User\Downloads\Pebble-Windows-x64_2026122801.zip` |

## Ladder

| rung | result | evidence |
|---|---|---|
| 1 dry run | `--native-mods all`: **131 patches from 21 mods, 54 native hooks from 23 mods (49 from 22 until the hub_preview port on 2026-12-31)**; default launch: 138 patches, 15 hooks from 10 mods; `--no-native`: 162 patches - all `exit 0`, the same counts as 2301; `caves 2801: 23 runtime-verified, 0 proposed`; only v-trigger is skipped (no 2801 table, as on 2301) | `_re/test_build_2801.py` (10 tests) runs all three modes against the real exe |
| runtime cave audit | 23 of 23 families zero from a vanilla client: pass 1 (210 s) launch to first Home; pass 2 (170 s) additionally `.hub` and `.home` | [`caves.md`](caves.md), [`cave-audit.md`](cave-audit.md), [`cave-audit-pass1.md`](cave-audit-pass1.md) |
| 2 six menu launches | **6 of 6 alive after 40 s on the title screen, no dump**: three with the default flags (138 patches / 15 hooks), three with `--native-mods all` (131 / 49) | [`menu-launches.md`](menu-launches.md) |
| 3 `verify_ingame --build 2801` | **PASS** three times on 2026-12-31: default flags (`v2801e2`, 08:1x: 606 poses in the 75 s watch, max gap 1.56 s); `--native-mods all` with 49 hooks (`v2801f2`, 08:1x: 688 poses, max gap 0.51 s); and again after the `hub_preview` port with all 54 hooks from 23 mods (`v2801g3`, 13:4x: 624 poses in 60 s) - no crash record for any of them | `%LOCALAPPDATA%\Temp\opencode\2801-ladder\verify-default-final.log`, `verify-all-final.log`, `verify-all-54hooks.log` |
| 3b later live runs on 2801 | 2026-12-31 evening: with the Hall hooks and the embedded 2301 template, all 57 hooks (`halltpl2801`, 19:57: 442 poses, max gap 2.6 s, no dump; counters `PLAN_SKIPS 151332`, `STAND_SKIPS 17`, `HALL_PLACES 1`, `HALL_CELLS 1151`, the world dump holds the 17 Portal Stand cells at the 2301 ring) - [`hub-layout-2801.md`](hub-layout-2801.md); with the 50-hook set the player's launcher uses (`v2801fix8`, 21:10: `/c` toggles the mode, six block-break pickups with no notice, `/cc` clears the chat, `.d 3 1` is dropped and taken, no local dot echo) - [`chat-commands-2801.md`](chat-commands-2801.md) |
| 3c `profile_save` live | bisected in four runs on 2026-12-31 (`--native-mods all,profile_save` = 65 hooks): the two jump hooks (`capture`, `send`) added to the 54 proven hooks **PASS**; the three call-path probes (`checkpoint_worker`, `connection_worker`, `checkpoint`) **PASS**; both halves of the save/journal probes (`save_worker` + `journal` + `journal_live`, and `journal_file_a` + `journal_file_b`) **crash the client twice** about 15 and 40 s after sign-in (an access violation through a null pointer in a registry-lookup routine `0x1407FEAA0`, then `0xc000041d`). The five are therefore parked in `profile_save-2801.json` (their handlers and trampolines stay in the DLL; `PARKED_PROBES` in `_re/native_checks/profile_save.py`), so `profile_save` on 2801 is six hooks: `capture`, `send`, `guard` and the three probes. The final run with that set is recorded in the next row | `verify-capture-send.log`, `verify-probe-A-calls.log`, `verify-probe-B1-save-journal.log`, `verify-probe-B2-journal-files.log`, `verify-all-plus-profile-save-final.log` |
| 4 the user in game | open | - |

Offline checks that went into the ladder: the Rust native crate (468 tests, 2
contract tests), the full native differential sweep (184 hook entries,
20,997 field comparisons), the launcher's 2801 acceptance tests, and the per-mod
Python suites.

## Defects found on 2801 and fixed

| where | what | fix |
|---|---|---|
| `slash_prefix_1207.py` decline-mark stub | carried over from 2301 with the 2301 frame slots (`[rsp+0x190]`, `[rsp+0x198]`) and the 2301 displaced store (`[rsp+0x3c0]`); on 2801 the chat-submit frame is `+0x1a0`/`+0x1a8`/`+0x420`. Every dot command (`.hub`, `.home`, `.arena`, ...) was dropped - the 2301 client typechecked no chat frame at all - and the stub crashed the client (`0xc0000005` at `0x143D3B624`, Windows Application Error log) | read the 2801 slots and replay the 2801 store; `_H2801["DECLINE_TEXT_SLOT"]`, `["DECLINE_LEN_SLOT"]` |
| `slash_prefix_1207.py` decline-call stub | restored the length into `r15` (the 2301 routing-function register); on 2801 the stock send reads it from `rbx` | `mov rbx,[len]` (`_H2801["DECLINE_LEN_REGISTER"]`) |
| `build_pbmod.py` | the `.xdata` main stub and the `.pdata` local scan straddle the raw end of their sections on 2801 (only 0x1C / 0x30 file-backed bytes) | written by VA in memory mode (`mapped`), like 2301's mapped-tail rows |
| `_re/native_checks/sprint.py` | slot strings compared case-sensitively (`0x40D0` vs `hex()`'s `0x40d0`) | compare as integers |
| `flat_world/native/native_check.py` | the expected preserved-register tuple hard-coded the 2301 dummy `rsp` | layout-aware, like the centre tuple |
| `verify_ingame.py` | stopped waiting at the command's chat line, before the server's pushed `joined` frame | keep waiting for `joined` when a realm command was given |

Live bisect that found the chat defect: without slash-prefix the patched client
sent `channel_chat ".hub"` (07:08); with it, nothing. A Frida trace of the
chat-submit path (`%LOCALAPPDATA%\Temp\opencode\2801-ladder\chat_trace.py`)
showed the flow reaching the decline-mark site, and the Windows Application
Error log placed the fault in the decline-mark stub.

## Register and frame changes the port had to absorb (2301 -> 2801)

- chat-submit function `0x140078E70 -> 0x14008A310` (+0x114A0 as a block):
  the text String slot `[rsp+0x190] -> [rsp+0x1a0]`, the argument store
  `[rsp+0x3c0] -> [rsp+0x420]`, the `lea` at the chat path
  `[rsp+0x190] -> [rsp+0x1a0]`;
- routing function `0x140049BB0 -> 0x140056BE0`: the text pointer travels in
  `r12` (2301 `r14`) and its length in `rbx` (2301 `r15`); the `cmp` is one
  byte longer, so `ROUTE_COMMAND = hook + 0xB`;
- client fields (full table in [`offsets.md`](offsets.md)): realm kind
  `0xB510 -> 0x40D0`, position `0x19EF4 -> 0x1BC50`, health `0x19F48 -> 0x1BCAC`,
  dead `0x19FB0 -> 0x1BD14`, mob registry `0x3A80 -> 0x10AF0`, mob record
  stride `0x360 -> 0x390`, actor record stride `0x2F0 -> 0x2C8` (shifted
  `-0x28` as a whole), inventory `0x1570 -> 0x19750` (size `0x400 -> 0x418`);
- allocator thunks `0x141AE8C60/C70/C80 -> 0x14228F830/840/850`, printer
  `0x14032B0A0 -> 0x1403C5F60`, dealloc `0x141AE8C70 -> 0x14228F840`.

## Not proven on 2801 yet

- **The Hall POI placement** (`hub_backdrop.hall_plan_data`, our own gzip
  Plan; `hall-poi-placement.md`) ran live twice on 2027-01-01 (accounts
  `poihub1` and `test`, 54 hooks): the Plan was delivered once per session
  with 36 props, 16 pictures, 10 arts and 17 stands, the stock ring and cell
  writes skipped, the 2301 template placed, no fault record. How the placed
  signs, trophies and pictures look next to the 2301 Hall is not compared
  yet; 2301 itself is not ported (its positions are immediates in
  `0x140DB1780`).
- **A crash at Hall entry at sign-in** (`0xc0000005` at fault offset `0x7FEAFF`, then `0xc000041d`, inside the client's table-lookup routine `0x1407FEAA0..0x1407FED03`; the account `test` joins the Hall at sign-in): now **guarded** by the 2801-only native hook `lookup_guard.null_identity` ([`native-hooks-lookup-guard.md`](native-hooks-lookup-guard.md)). The stock routine faults at `0x1407FEAFF` (`cmp rcx, [rax]`) when the key object's first qword (`*(*(rdx+0x10))`) is null (the crash dump has `rdx=0x25931d0110`, `r13=*(rdx+0x10)=0x25931cebd0` non-null, `rax=*r13=0`); the hook answers with the routine's own not-found result (`[rcx]=0`, `[rcx+8]=4`, `[rcx+0x10]=0`, `rax=rcx`) without running it. Three live sign-ins as `test` with the 53-hook list stayed alive 45 s after sign-in (no new Application Error event and no new crash dump) while the guard fired: `PEBBLE_LOOKUP_GUARD_DBG_NULL` reached 38, 37 and 68 by the 45 s mark and `PEBBLE_LOOKUP_GUARD_DBG_PASSED` 2589, 2316 and 2562. The root cause in the stock lookup's caller (why the key object's identity word is null on the Hall-entry message path) is still unknown.
  Follow-up 2027-01-01 (a read-only Frida trace of the call site `0x140499D2F` on the launcher's game in the Hall): the lookup runs from the main update's Hall arm (`0x140473BF0`), the client's table at `client+0xdc10` holds exactly one 0x38-byte record (kind 1, a 5-byte name, then 17, 65, 108, 4, the tag byte 1) and about every six seconds the caller passes an empty key (`r12 = 0`), which is where the stock code reads address 0; a client whose table is empty (a new account) takes the not-found path. The record does not come from the two server frames that were tried: with `lookup_dimensions ["zhub"]` answered `{"dimensions":[]}` and no `grave_owned` sent (znw `8042824`, `6261018`, `b63100c`) the guard still fired 163 times in 150 s. The frames that only this account gets in its first seconds in the Hall are 48 `dimension_added` (the book directory), `tier_cape`, `supporter_reward` and the `leaderboard` reply with rows; which of them makes the record is open. The guard stays in the launcher's hook list until it is found.
- **The `.creative` crash fix** (`superflat_plain`, the quiet-test-realm call
  site follows the 2801 layout, znw `a72f8e3`) passed a live check on
  2027-01-01. With the 54-hook launcher list and native resume, `poihub1`
  joined Home at 18:25:04, sent `.creative` at 18:25:22 and reached
  `[512.5,64,512.5]` at 18:25:25. The [flat world and Creative inventory](creative-home.jpg)
  rendered and the client stayed connected for another 50 seconds.
  Reconnecting directly to that same world exposed a separate problem.
  At 18:28:05 the server completed the flat-world join. The client
  [kept the Opening Home panel over the hotbar](creative-rejoin-overlay.jpg)
  during block interaction. It was [still there in the Hall](hall/overlay-after-hub.jpg)
  after `.hub` at 18:28:58. A trace of another direct login hit the
  intro renderer (`0x1400cbb0e`) 27 times and the pending-join renderer
  (`0x14021ae00`) zero times. The intro clock at `+0x16f70` was frozen.
  `superflat_plain.quiet_tick` now waits for 120 stationary ticks with
  no pending joins before releasing that stale intro on 2801 using
  the client's own cleanup (`0x1400187a0`). The same account on a fresh
  process showed a clear hotbar [on direct login at 18:59:08](creative-rejoin-fixed.jpg)
  and [after returning to the Hall at 18:59:32](hall/overlay-fixed.jpg).
  All 29 `superflat_plain` tests passed.
- **The 2301 stock Hall's own sign records and "Richest players" stands** are not
  reproduced on 2801 (`hub-layout-2801.md` section 4); the server-driven signs,
  heads, pictures and props are unaffected.
- **The Hall notice for a 2801 client's built-in items** (planks and canvases the
  client reports about once a second) is now skipped by the server rule
  `HubRules.QuietReturn` (znw, 2026-12-31 evening); it was verified by the
  server test suite, not yet by a client in the Hall.
- The user in game: every feature the live runs cannot see (the arena fight and
  keep-inventory, the sparring dummy's reactions as seen by a player, the
  styled chat as displayed, the online list, night vision, speed, signs,
  potlings, the backdrop).
- `hub_preview`'s five section hooks were ported to 2801 after the ladder ran
  (`docs/builds/2801/native-hooks-znw-preview.md`: preview function
  `0x140254610..0x14025798F`, column accessor `0x140155600` / `0x1416DE7B0`,
  section-record accessor `0x141003090` - the record lookup is inlined on 2801,
  so `section_block` is a mid-function jump hook); they are active with
  `--native-mods all` (54 hooks from 23 mods) but the preview as seen through
  a portal in game is not verified yet. `summon_1602.dot_s` is parked (its
  1602 site has no evidenced 2801 twin); `v_trigger` has no 2801 table (as on
  2301).
- `profile_save.*`: ported to 2301 and 2801 on 2026-12-31
  (`docs/builds/2801/native-hooks-profile-save.md`); explicit-only, so the
  plain launch and `--native-mods all` do not include it. On 2801 five of its
  eleven probes (the save/journal group) are parked because they crashed the
  client in the live bisect; the remaining six (`capture`, `send`, `guard` and
  the three call-path probes) passed in game. On 2301 all eleven are ported
  statically but none has run in game yet.

## Hall comparison, 2027-01-01

The 2801 client joined the dev Hall using the 54-hook launch profile
(preview hooks disabled). The runtime prop table contained three heads at
(88,69,64), (88,68,61), (88,68,67), three trophies one block below them and
three matching signs at x=86, y=65. The signs showed names and coin totals.
The gallery retained its stone ceiling after removing the client-side clear.

[Arrival](hall/arrival.jpg) | [Portal ring](hall/ring.jpg) | [Leaderboard](hall/ranks.jpg) | [Vendors](hall/market.jpg) | [Gallery](hall/gallery.jpg)

The arrival screenshot uses a test camera at (75.306,65,64.69) facing Home,
with Creative on the left and PvP on the right. It documents placement.
On the separate launcher sign-in the client joined Hall at 14:07:40,
requested signs at 14:07:43 and reported the stock 2801 pose (64.5,65,77.5),
yaw 0 at 14:07:59. The extra edge-on portal beside Home is consistent with the server's
14:03:38.118 `portal_opened` replay at (69,65,65), axis 0, `fresh:false`.
That position is outside the 17 built-in records. The offline comparison
checked all 17 positions and axes, three shops, nine painting anchors and
three ranks. These checks do not test travel through each portal.

On 2027-01-01 the server stopped replaying the single axis-0 stand at
`(69,65,65)` in the Hub when its lead points to `zhub` (the same world).
Its shape and tint match the old `/hubportal` debug door. The same test
account received four placed portals before the change and three after;
only that stand disappeared. The 15:48:44 live 2801 join confirmed a
[clear Welcome sign](hall/spawnfixed.jpg) and the [Home, Creative and
PvP layout](hall/spawnfront.jpg). The stored portal record remains intact.

The 2801 client now skips the 2301 stone floor and underside on both
portal wings. The live server snapshot supplied all 16 side supports
(`0x3380` at y=64). The test client placed 518 template cells and all 17
stands. Both river edges are clear: [z=37](hall/wing37.jpg) and
[z=91](hall/wing91.jpg).

Home portal (2027-01-01): a missing `realm_peek.page.home_size` let a
streamed Home wrap x/z by 3 × 384 blocks after landing. With the server
fix, both fresh and unchanged preview pages carried `streamed`. Two live
crossings in separate 2801 sessions landed at `(1247.9,67,1189.97)`
and stayed there through the 16-second samples. Each consumed one entry
marker. One additional simulated approach stayed in the Hall and was
excluded from the landing checks.

Potling arrival (2027-01-01): a simulated crossing into a book dimension
sent no spawn for the early Hub pose. After `(720.5,78,722.5)` the marker
decoded to `(722,78,722.5)`. In a [live Home crossing](hall/potling-arrival.jpg)
the 2801 mob list gained kind 15, ID `70000201`, at `(1249.5,67,1189.5)`
beside the player at `(1247.9,67,1189.97)`. It walked away over the next
three seconds.

Painting (2027-01-01): a wire client placed a blank canvas, checked a
stale removal, saved a checkerboard, reconnected, reopened and signed it.
Both signature flags and all 256 pixels matched. After hanging it by work
ID and overwriting the easel slot, a fresh 2801 client fetched the old
signed work and [rendered it in Home](wall-checkerboard.jpg). A separate
upload with the same local number survived. This check bypassed the
easel buttons and did not publish to the gallery.

Native session resume (2027-01-01): `--launch --local --login-as poihub1`
with isolated saves produced a `hello` with `invite:null` and a reconnect
session at 17:46:57, joined Home at 17:46:59, then took `.hub` at 17:47:38.
The three one-shot jumps dispatch Play (`0x14034689A`), load the selected
account (`0x1400CF8CF`), then enter the saved-name and session clone
(`0x1400E65ED` to `0x1400E660A`, call `0x1404C55D0`). No login input was
sent. The server-list ping alone also establishes a brief connection.

Arena placement baseline (2027-01-01): at `[15.5,65,112.5]`, a right-click
on the grass [placed Oak Planks and consumed the last block](hall/arena-before.jpg).
The server did not receive an `edit_blocks` request for the placement.

The [Stone reproduction](hall/arena-stone-before.jpg) traced the local
write through `0x1404382FF` → `0x140414160` → `0x140416B47` and reduced
the test stack from 4 to 3. With `hub_arena_pvp.no_place` added to the
launcher list (55 hooks), the 19:38:43 arena visit produced three use
calls, zero block writes and `placed:0`. [The floor and all four Stone
remained unchanged](hall/arena-stone-fixed.jpg). The isolated account's
temporary test slot was restored after the check.

The follow-up patch sets the initial pose to `DefaultHubSpawn` and skips
14 static NPCs in rendering and both interaction paths. The emulator checked
all three branches and the spawn record. A fresh client showed the
[empty guild spot](hall/guild.jpg) and [original vendors](hall/marketnew.jpg).
Terrain obscured the garden camera, so the frog check there is offline only.

## Azure Ridge, 2027-01-01

The client rolled a random Hallway for `book-b3e62f4d35814579` (terrain 33).
With `dimension_hallway` enabled, the 14:48:17 join still received 48 stored
stand portals. After the dev server replay filter, the 14:57:55 join on the
same account and seed had zero `portal_opened` frames. Both snapshots had
revision 0 and no block edits. The regular return portal remains usable
as a separate feature. See [before replay filtering](azure-ghosts.jpg)
and [after](azure.jpg). The offline test covers 256 seeds and 26 decisions.

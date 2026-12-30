# Hub → Home portal: what the 2301 client does on arrival

Build 2301 (`ec7ed143…`). Static: Zword on the installed exe `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`
(the `%LOCALAPPDATA%\Temp\opencode\Pebble-2301` cache was deleted at 13:57:48 on 2026-12-30 by something outside
this session). Dynamic: Frida hardware write watchpoints on `client+0xb510` (realm kind), `client+0x72b8` (portal
state) and `client+0x19ef4` (position), plus Interceptor hooks on the transition functions, in the lab client
(`spawn_probe2.js`, `spawn_trace.py --js2`, runs 5 and 7; `remember_trace.py` run 1). Scripts in
`%LOCALAPPDATA%\Temp\opencode\user-launch\`.

## Answer in one paragraph

The server sends no position when the Hub's Home portal is taken, and none is needed: the **client** decides where
you appear. `home_portal_opened` is only a trigger (and in the stock flow the client has already triggered itself);
`joined` makes the in-game controller switch the realm (`client+0xb510`), and the player is then placed at the
realm's **default spawn** by the client's own realm-entry code - not from any server frame, not from a remembered
place. The server's `{"type":"teleported","target":[x,y,z]}` is never applied by a stock 2301 client. The only
stock mechanism that picks a landing spot is `teleport_landing`, and it lands you at bed-claim → remembered slot
→ default, never at a server-chosen coordinate.

## Step by step (wire times from the user's 02:51 transit and lab run 7)

1. **Server → `home_portal_opened` (tag 26)** - `_re\decompiled\zword\2301\dispatch_1403ce880_lines.jsonl` line 10409 `case 0x1a:`.
   The arm reads `client+0x72b8` at `0x1403d549b` and drops the frame when the state is already 2
   (`if (v1183 == 2) {`, line 10419) or when `client+0x7320` (the client's own peek id) differs from `request`
   (line 10435 `if (v1182[0x1cc8] != *(uint32_t*)(v1 + 0x254))`). Otherwise it saves the pending portal, prints
   "Joining…", and writes `*(uint64_t*)(v1182 + 0x1cae /* 0x72b8 bytes */) = 2;` (line 10461). No position anywhere.
2. **Client-side trigger** - `sub_1404768d0(client, request)`: `if (*(uint32_t*)(rcx + 0x72b8) == 2 || *(uint32_t*)(rcx + 0x7320) != rdx) return;` … `rcx[0xe57] = 2;` (`portal_1404768d0.c` lines 16-20). Called by the HUD update `0x1402f2af0` when the player stands in a portal (`pstate_1402f2af0.c` lines 427-429). Lab run 7: `enter_home_portal(client, request=1)` fired the moment the client was put on the stand and wrote the portal state 0 → 2 itself; the server's frame arrived 77 ms later into state 2 and was dropped by step 1's first gate.
3. **Client → `join {home}`**, then **server → `joined` (tag 4)**. The `case 4:` arm (lines 11701-11755) only compares the joined realm with the current one; it touches no position.
4. **Realm switch** - in-game controller `0x1403bb850..0x1403c97e5` (one 57 KB function; Zword gives 80 lines, read with `func_sweep.py` / `disx_window.py`):
   ```
   1403bc6ea  new realm info <- [rsp+0xc30] (0x218 bytes: kind + RealmRef)
   1403bc728  old realm <- client+0xb510 (kept for the return portal)
   1403bc74b  mov [r12+0xb510], rdi        ; client realm kind = new kind
   1403bc753  client+0xb518 <- new RealmRef (0x210 bytes)
   1403bc76e  mov bpl, 1                   ; realm changed
   ```
   Watchpoint: the store after `0x1403bc74b` is the only writer of the kind; it fired for `.hub` (→1) and for the portal (→0), 20 ms after `joined`.
5. **Placement = default spawn.** The command path (`.hub`) passes an explicit spawn: `enter_by_name` `0x14030f390(client, name, len, Option<(f32,f32,f32,f32)>)` → `cmp dword [r12],1` / `mov rax,[rdi+0x19e04]` (remembered slot) → `call 0x140394a40` at `0x140310685` (`enter_realm`, store `0x140394bc9`). **The portal path calls neither** (no hook event). The position appears 5 ms after the switch through the per-frame copy `0x140315130 mov [rdi+0x19ef4],rax` (physics → client struct) as the block-centred spawn. Proof it is computed, not restored: lab run 4, server remembered `[1269.3,76,1285.5]`, client wrote `[1269.5,76,1285.5]`.
6. **"Entered realm" routine** ~50 ms later: `get_bed_claims`, `portal_opened` (the Home's return stand), `portal_lead` (→ hall), `vitals`, first pose; then the stock flow's formal `hello` (reconnect) → `join` → a second `joined`. (`bed_claims` arrives after the placement, so the placement does not depend on beds.)
7. **The remembered slot `client+0x19e04`** is set by the controller right after the switch to the *entry* position (`0x1403bd991`, `0x1403bec11`), not to a place from a previous visit.
8. **Why our `teleported [x,y,z]` does nothing.** Dispatcher apply block `0x1403f1885..`: target None → skip; `cmp eax,-1` → skip; realm check `0x14003fd60`; resolver `0x140001650`: `if (*rdx == 1) { copy position }` else treat the target as a player id and look it up - a bare coordinate array matches nothing (`resolved kind != 1 → skip` at `0x1403f18fb`). Only an **armed landing** (`client+0xfad0`, written by tag 113, cleared by tag 112: `case 0x70:` line 8269) yields kind 1. `.tp x y z` moved the lab client through its own local command code (`0x14007bfd6`), not through a server frame.
9. **`teleport_landing` (tag 113).** Deserializer matcher `0x141550d90` (`deny_unknown_fields`): len 6 `target`→0, `ticket`→2; len 8 `position`→1. Shape: `{"type":"teleport_landing","target":{realm},"position":[x,y,z],"ticket":n}`. Dispatcher (`case 0x71:` lines 8012-8051) stores the target realm at `client+0xfa80`, arms `*(client+0xfad0) = 1`, stores the ticket and `position`. Controller `0x1403c41b0..`: when armed for the *current* realm → `sub_14010f020(client, realm)` (`landing_resolve_14010f020.c`): bed claim at `position` (`client+0x3a80` map) → else `client+0x19e04` if non-zero → else default `client+0x19ffc`; wrong realm → `client+0x19fb0 = 1; client+0x19fb8 = 0xd`. So the server's `position` only matters for a claimed bed.
10. **Does the client remember a place?** `remember_trace.py`: lab client put at `[1286.5,66,1183.5]` for 30 s, `.hub`, portal → arrived `[1246.5,66,1183.5]` (its spawn); sign-in again with the same saves → `[1246.5,66,1183.5]`. No write at the distinct place at any point (the two arrival writes are 1 ms apart).

## Not reproduced

- The user's "briefly placed there, then at the world spawn". Test Homes (`home_size: "streamed"`, revision 0) switch 20 ms after `joined`; the user's Home (revision 2322) took 7.6 s ("Opening Home") and is placed by the load-completion path, which the lab accounts cannot enter.
- The exact instruction that feeds the default spawn into the physics state read by `0x140315130` (the slot is filled through a pointer inside `0x140314300`).

## Fix options

- A. Server only, today: arm a pose snap to the remembered place when the Home portal is opened (`ArmSnap`/`PoseSnapOnPose`; markers are re-sent until a pose lands there, so the load-completion placement is overwritten on the next marker). Result: spawn visible for up to one `SnapMarkerInterval`, then the remembered place.
- B. Native mod: latch the `teleported` coordinates and re-apply after the client's first placement in the new realm (first per-frame copy `0x140315130` with kind 0 after the switch). Same visible order as A, independent of marker timing; also fixes login and every dropped coordinate teleport.
- C. Seamless (never show the spawn): needs the spawn-feeding instruction (follow-up on `0x140314300`'s callees) or a `teleport_landing` experiment; C's landing rule makes it land at `client+0x19e04`, which the controller sets to the entry spawn, so it is not a fix by itself.

## Decompile artifacts

`_re/decompiled/zword/2301/`: `portal_1404768d0.c`, `portal_140476a40.c`, `portal_1404773b0.c`, `portal_done_14047d7d0.c`,
`portal_spawn_14047dc50.c`, `pstate_140249af0.c`, `pstate_1402521f0.c`, `pstate_1401e2a20.c`, `pstate_1401a4bb0.c`,
`pstate_1403b3710.c`, `pstate_1401a2960.c`, `realm_enter_14030f390.c`, `player_transform_1403122a0.c`,
`arrival_apply_1418b9480.c`, `landing_resolve_14010f020.c`, `game_ctrl_1403bb850.c` (80 lines, partial).

## Outcome (2026-12-30, the user chose C)

The realm-entry placement is the block `0x1403150c7..0x14031516c` of `0x140314300`: with `rdi` = client it copies
the new realm's default position from `[rsp+0x3350]` (x, y) / `[rsp+0x3358]` (z) into the spawn field
`client+0x19ffc` (`0x1403150ec`), the position `+0x19ef4`, the previous position `+0x19f00` and a zeroed
velocity. A hardware watchpoint on `client+0x19ef4` caught it as the only writer at the Home entry
(trap PC `0x140315137`), for the instant switch and for the loading-screen path (`kind = -1` → `realm_done`
`0x1402521f0` → kind 0 → placement 15 s later), and for `.creative` (kind 2). A Frida prototype that
rewrote the slot at `0x1403150f3` landed the client on the latched place with the spawn field untouched.

Shipped as znw `mods/entry_landing` (hook `0x1403150f3`, znw `4aee384`): the snap marker's sixth flag word
with bit 1 = an entry landing and bits 8..15 = the client realm kind; `chat_notice` hands it to the latch; the
server sends it before the `joined` (`GameServer.EntryLandingFor`) for the own Home's remembered place, an
owned dimension's, the Creative Home's centre - nothing for any other realm. Lab proof (`landing_proof.py`):
the first Home position after the Hub's portal was the remembered place `[1210.5, 63, 1315.5]` (spawn
`[1207.5, 66, 1315.5]`), `.creative` `[512.5, 64, 512.5]`; DLL counters REQUESTS 2, DONE 2.

Not reproduced by the lab accounts, and so not shown on a real transit: the user's "briefly placed there, then
at the world spawn" of a 7.6 s load - the hook sits before any placement write, so no spawn position is
written on the latched entry at all (the watchpoint list of the proof shows no other writer before
`0x140315130`). Not yet seen in a real client: an owned book dimension (wire-proven only).

Correction to step 1 above: in the stock flow the client arms itself - `sub_1404768d0` (standing in the
portal, request = its own peek id) writes the portal state 0 → 2 and sends `join`; the server's
`home_portal_opened` then arrives into state 2 and is dropped by the arm's first gate. The lab clients had the
state stuck at 2 with peek id 0 (`%LOCALAPPDATA%\Temp\opencode\user-launch\spawn_trace.py` sets both before
the transit to reproduce the stock flow). The user's five Creative joins of 2026-12-29 17:34-19:48 (the
re-sign-in route) all started at the stock Superflat spawn `[96.5, 64.01, 102.5]` with no centre snap logged.

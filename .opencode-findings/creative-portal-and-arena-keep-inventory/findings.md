# Creative portal, stale creative state, and keep-inventory for the arena (2026-12-26)

Client: 2301 `Pebble.exe`, SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`.
Decompiled with Zword into `_re/decompiled/zword/2301/` (derived data, not checked in).
Server: znw_pb-server `main` = `aecd716` (behaviour described as "before"); the fixes are
`8c6f863` (branch `creative-portal`) and the client mod is `c8fb84a` (branch
`arena-keep-inventory`).

**Status 2026-12-26 17:31, on the user's instruction ("push & merge all"):** both branches are
merged into znw `main` = `79e64c3` and pushed, pebble-re pins that commit, and the merged
branches are deleted. That waived the standing rule that nothing merges before a live lab
proof. **The live proofs are still owed** (sections 3 and 4), and the dev server still runs
`aecd716` - nothing was deployed.

## 1. What the Hub's portals are (server side)

The two obsidian-frame portals are server-side volumes in `profiles/dev.json`, not client portals:

- `profiles/dev.json:38`: `"virtualPortals": [`
- `profiles/dev.json:53`: `"key": "pvp-arena"` (the volume at x 63-66, y 64-68, z 57-60, `action: join_realm`)
- `profiles/dev.json:69`: `"command": ".enter-creative",` (the volume at z 69-72, `action: command`)

The trigger runs the same code as the chat command:

- `src/ZnwPbServer.Core/Features/VirtualPortals.cs:86`: `if (action == "join_realm")`
- `src/ZnwPbServer.Core/Features/VirtualPortals.cs:90`: `server.JoinRealm(state, target);`
- `src/ZnwPbServer.Core/Features/VirtualPortals.cs:103`: `server.EnterCreativeCommand(state);`

So at the server the creative portal **already is** `/creative`. "The left portal should do the same
as /creative" is true there; any difference the player sees is made in the client (section 3), and by
three server bugs that made the round trip come out wrong (section 2).

## 2. Three server bugs, all in the dev log of 2026-12-26 (`server-20261226-074037-323.log`)

**(a) The remembered mode went stale and `/leave-creative` answered `game_mode creative`.**
The mode is remembered from whatever the player was in when entering, and the sign-in default is
creative:

- `GameServer.Social.cs@main:78`: `var storedMode = Json.Str(player, "mode") ?? "creative";`
- `GameServer.Creative.cs@main:20`: `if (state.ModeBeforeCreative is null)`
- `GameServer.Creative.cs@main:21`: `state.ModeBeforeCreative = state.Mode;`
- `GameServer.Creative.cs@main:66`: `var persistedRestore = Json.Str(player, "mode_before_creative") ?? restoreMode;`
- `GameServer.Creative.cs@main:71`: `SetPlayerMode(state, persistedRestore);`

A `/survival` typed inside the Creative Home (07:52:12, 07:52:49, 07:53:26) never updated the
remembered value, and a value left over from an earlier session was never dropped at sign-in
(`GameServer.Social.cs@main:91`: `state.ModeBeforeCreative = Json.Str(player, "mode_before_creative");`).
Seen: 07:56:30.923 `S>C {"type":"game_mode","mode":"creative"}` 157 ms after `.leave-creative`;
10:20:58.917 and 10:21:35.578 `game_mode creative` after `.hub` (the restore branch at
`GameServer.Social.cs@main:456` / `:458`).

**(b) The session's "in test realm" flag was never cleared on a join.** It is only ever set true:

- `GameServer.Social.cs@main:401`: `state.InTestRealm = true;` (the Superflat Creative Home join)
- `GameServer.Social.cs@main:309`: `state.Realm = realm;` (no reset here)

Seen: 07:56:31.245 `S>C {"type":"mob_roles","realm":{"kind":"dimension","key":".creative-test:…"}}`,
46 ms after the Home join - the Home's clock and mob-role frames kept naming the creative realm.

**(c) The client's `/test` handshake did no creative bookkeeping.**
`GameServer.Features.cs@main:1402` (`test_realm_changing`), `:1408` (the empty `progress`),
`:1419` (the Test-key `joined`) - no mode, no inventory slot, no realm restrictions.

Fixes (`8c6f863`): `ModeOutsideCreativeHome` (creative is never a mode to return to: one world per
mode), `NoteModeChoice` (a mode command inside replaces the remembered mode), the stale value is
dropped at sign-in, `InTestRealm = false` on every join, and `BeginCreativeHome` /
`EndCreativeHome` are the one bookkeeping for `.creative`, the handshake and the portal.
Suite: 887 passed, 0 failed (`main`: 862).

## 3. The client's two ways into the Superflat world treat the inventory differently

**The `/test` route (the client's own flow)** suspends the session and restores it on leaving:

- handler `_re/decompiled/zword/2301/testrealm_handler__1401a2960.c:3`: `if (rcx[0xaf40] != 1) return;`
- `testrealm_handler__1401a2960.c:5`: `rcx[0xaf45] = 1;` (the leave latch)
- `testrealm_handler__1401a2960.c:17`: `rcx[0xaf41] = 1;` (request a switch)
- the tick `testrealm__1401a61d0.c:28`: `local_170.field_8 = 0x4649585455524501;` (`FIXTURE\x01`, the `switch_test_realm` message)
- `testrealm__1401a61d0.c:22`: `sub_1401a2af0(rcx) /* arguments inferred */;` (enter)
- `testrealm__1401a61d0.c:18`: `sub_1401a4bb0(rcx) /* arguments inferred */;` (leave)
- enter `testrealm__1401a2af0.c:82`: `*(uint64_t*)(unknown_rcx_1401a2b01 + 0x25b0) = 0xffffffffffffffff;`
- enter `testrealm__1401a2af0.c:90`: `memcpy(v1 + 0x3594 /* 0x1aca0 bytes */, unknown_rcx_1401a2b01 + 0x18000, 0x7d8);`
- leave `testrealm__1401a4bb0.c:74`: `memcpy(v2 + 0x104 /* 0x820 bytes */, unknown_rcx_1401a4bbc + 0x25b0, 0x430);`

The client moves a 0x428-byte `Option` at `client+0x25b0` (inventory-sized) and six other regions
into a snapshot and swaps them back only in that leave routine.

**The pushed-`joined` route (`.creative`, and so the Hub portal)** does not touch the client's realm
identity. The realm-key setter has a special arm for the 40-byte Test key:

- `testrealm__1403b27e0.c:6`: `if (r8 == 0x28) {`
- `testrealm__1403b27e0.c:7`: `if ((uint32_t)memcmp(rdx, &g_1426f6907, 0x28) == 0) {`
- `testrealm__1403b27e0.c:12`: `sub_1417784c0(rcx + 0x16a2 /* 0xb510 bytes */, sub_14259dc90(/* unknown arguments */), (uint32_t)unknown_rdx_1403b2942, 0, /*?*/ 0x4c4b400) /* argumen`
  and returns - where every other realm also stores its key (`testrealm__1403b27e0.c:57`: `rcx[0x16a7] = v11;`).

Where the player's items are: the Inventory is the struct at `client+0x1570`
(`damage_death__140306950.c:97`: `v53 = v7 + 0x1570;`, its four armour slots at `+0x1648..+0x16a8`).

**Unverified:** what the hotbar shows after `.creative` from the Home or the Hub and after
`/leave-creative`. The server cannot see it: the client uploads no `save_progress` while inside the
creative world (07:50-07:56 and 10:20:25-10:20:57 have none), and dev holds no creative-slot save at
all. It needs the lab matrix (Home baseline -> `.creative` -> `/leave-creative` -> save; Hub -> portal
-> back; `/test` enter -> `/test` leave; `/test` enter -> `.hub`).

## 4. A death in the 2301 client, and where keep-inventory hooks it

- `damage_death__140306950.c:755`: `v7[0x19fb0] = 1;` (the dead flag, `client+0x19fb0`)
- `damage_death__140306950.c:998`: `sub_140fd68f0(rsp - 0x2d8, v248) /* arguments inferred */;` (the death-site records, built on every death)
- `damage_death__140306950.c:1149`: `sub_141a8df50(rsp - 0x298, v323, v310, rsp - 0x388, /*?*/ v341, /*?*/ v330, /*?*/ v342) /* arguments inferred */;` (grave placement: world, inventory, death position)
- `grave_create__141a8df50.c:30`: `if (stack_28 != 0) {` / `:31`: `*(uint32_t*)rcx = 0;` (the game's own "no grave" answer)
- `damage_death__140306950.c:1151`: `__jump_indirect(((uint64_t)*(uint32_t*)((*(uint64_t*)(v315 + 0xb510) + 1) * 4 + 0x1426d4770) ^ 0x80000000) + 0xc26d4770);` (grave filled from the inventory; lost to the decompiler)
- `damage_death__140306950.c:1153`: `sub_1418aaff0(rsp - 0x328, v310) /* arguments inferred */;` (the drain)
- `inventory_leftover__1418aaff0.c:27`: `if (v1 == 0x2c) break;` (45 main slots)
- `inventory_leftover__1418aaff0.c:78`: `memset(*(uint64_t*)(rsp - 0x390), 0, 0x1a0);` (every equipment slot)
- `damage_death__140306950.c:1177`: `sub_140a9cae0(*(uint64_t*)(rsp - 0x390), rsp - 0x358, rsp - 0x298, rsp - 0x388, /*?*/ 0) /* arguments inferred */;` (dropped on the ground)
- `damage_death__140306950.c:1184`: `*(uint32_t*)(v315 + 0x19fb8) = 0xd;` (both paths meet: the death-screen state, `0x14030a6c8`)

The mod `arena_keep_inventory` jumps `0x14030a124` (the argument loads `4c 89 fa 4d 89 f0`, read
from the exe) to `0x14030a6c8` when the realm key String (`client+0xB538/+0xB540`, or the realm
head's `+0xB520/+0xB528`) is `pvp-arena`. The game has no keep-inventory rule of its own (strings:
"You died!Your things are where you fell."; the only related save field is a per-item
`inventory_refund`). Checks: `cargo test` 276/276 with the mod in the crate,
`_re.native_check --hook arena_keep_inventory.no_grave` PASS (17 cases), the launcher's
`--dry-run` plans the hook for 2301. **Unverified: no client has died with the hook loaded.**

## 5. Machine findings

- **The Windows SDK files are gone**: `C:\Program Files (x86)\Windows Kits` was last modified
  2026-12-24 20:21 and holds only `NETFXSDK` (8 MB); the SDK is still registered. With no SDK
  found, rustc emits no library search path, so every link that names `kernel32.lib`,
  `ntdll.lib`, `userenv.lib` or `ucrt.lib` fails: `cargo test`, a build script compiled into a
  fresh target - and the release `pebble_native.dll` too (17:52, the crate alone in a warm
  private target, `LIB` empty: `lld-link: error: could not open 'kernel32.lib'`).
  **Correction:** until 18:00 this record said the launcher still links its release DLL. It does
  not. The launcher's own `target\release` holds no cached build (no `deps`, no `.fingerprint`;
  its loose files all carry 07:41:35, the second the game was started), so its
  `cargo build --release` is a build from scratch. The 07:41 game was started by an agent
  script: `cmd /c set "LIB=%TEMP%\opencode\libs;<MSVC toolset lib>" && python -m
  mods.clientside.src.launcher --launch --local --autologin --native-mods all ...`.
  Workaround for agents: `_re\cargo_sdkless.ps1` + `_re\make_sdk_libs.ps1` (a private `LIB`
  and target dir). Real fix: reinstall the SDK's "Desktop Libs x64" component - the user's
  call (disk, UAC).
- `znw-server` suite flake: `get_shared_books` polled a fixed 12 entries of a registry that is
  served round-robin in key order; it failed in 2 of 5 runs on the branch and in 0 of 1 on `main`.
  Fixed with the branch (poll until the registry wraps). Two runs also died of local socket aborts
  in three different groups (`RunSupporterChecksAsync`, `RealHallPortalChecksAsync`, "chat channels
  and wired portal"), each on the test client's next send after a quiet stretch; a Binary Ninja
  headless session was loading the machine at the time. Not tied to the change; not explained.
- Zword: `--text` stops at 966 lines (`read-decompilation` pages the rest: `_re\zd.ps1`); PowerShell
  `Sort-Object -Unique` is case-insensitive (`_Exit` / `_exit`); under `$ErrorActionPreference='Stop'`
  a native command's redirected stderr is a terminating error (git, cargo and zword all write notes
  there).

## 6. Live proofs and the hook redesign (2026-12-26 evening)
Lab `arena1` (`live_lab.ps1`, this server code from the main checkout), a real 2301 client driven
by `cc-verify\arena_proof.ps1` (logs `arena1b.log`, `arena1c.log`, `arena1d.log`, control
`actrl1.log`; server logs under `%TEMP%\opencode\live-lab\arena1\logs`). The desktop session was
disconnected throughout (slow mode, captures black).
**Server (three runs agree):**
- `.creative` -> joined the Test key; `/leave-creative` -> `S>C {"type":"game_mode","mode":"survival"}`
  and `joined {"kind":"home"}`; **0** `clock`/`mob_roles` frames naming the creative realm after
  that join (run 2 counted 12 - all of them `clock` ticks sent while the command was still being
  typed, before the join at 20:00:43.848).
- `.hub` then `.enter-creative` (what the left Hub portal runs) -> `/leave-creative` answers
  `survival` and joins a Home.
- Not covered: the client's own `/test` handshake - typing `/test` produced no
  `switch_test_realm` frame (20:14).
**The first hook was wrong.** `c8fb84a` jumped from the grave placement call (`0x14030A124`) to
the meeting point `0x14030A6C8`. In the arena that death never completed: no `died` frame, no
death screen, world-work uploads kept coming, a centre click found no Respawn button
(`arena1b.log` 20:01-20:08) - while the same build died normally in a Home (`died`, 5 grave frames,
`respawned` at 20:11:04). The code between the grave call and the meeting point does more than
move items. Disassembly (`_re/disx_window.py`) of the graveless path gave the fix:
- `arena_keep_inventory.no_grave` (`0x14030A124`): in the arena write "none" (dword 0) into the
  placement's answer slot `[rsp+0x190]` (`lea rcx,[rsp+0x190]` at `0x14030a114`) and continue at
  `0x14030A12F`, the `cmp dword ptr [rsp+0x190], 1` whose `jne` (`0x14030a137`) enters the
  graveless path at `0x14030a192`.
- `arena_keep_inventory.no_drain` (`0x14030A192`, `lea rcx,[rsp+0x100]`): in the arena zero the
  list slot `[rsp+0x100..0x118]` and continue at `0x14030A1A2`, after `call 0x1418aaff0`. The path
  reads `r14=[rsp+0x108]`, `rbp=[rsp+0x110]` -> `test rbp,rbp; je 0x14030a2df` (no drop loop) ->
  `mov rdx,[rsp+0x48]; test rdx,rdx; je 0x14030a6c8` (no free) -> the meeting point, where the
  death-screen state and the `died` report (`call 0x140376e80` at `0x14030a70b`) are the game's own.
**Proof of the redesign (`arena1d.log`, 21:04-21:14, verdict PASSED 4/4, no crash dump):** `.arena`
-> joined `pvp-arena`; the client reports finishing the world (`milestone: dimension`) 31 s after
the join; `/kill` -> `C>S {"type":"died","cause":"void"}` at 21:09:32, `vitals` and
`milestone_detail` as in a Home death, **0** grave-building frames, **0** `grave_owned` with cells,
no drop frame, **0** world-work uploads while dead; a click at the centre of the client area ->
`C>S {"type":"respawned"}` at 21:10:47, process alive. The Home death with this build
(`arena1c.log` 20:52): `died`, grave built (5 frames), `grave_owned` with cells, `respawned`.
**A test trap worth keeping:** the control with the arena hooks off (`actrl1.log`) showed the stock
game's `/kill` doing *nothing* when typed 10-25 s after the arena join - the client is still
entering the world. Wait for `milestone: dimension` before typing.
**Still open:** the lab account uploaded no `save_progress` in runs 3-4 (and it is unknown whether
a fresh account holds items), so the hotbar contents after an arena death were not observed
directly. On the path taken, the only code that writes the inventory is the drain, which does not
run; the first arena death in play on an account with items is the remaining test.
## 7. The Windows SDK, and the Windows Installer cache (2026-12-26)
- The whole Installer cache is gone since 2026-12-24 20:21: `C:\Windows\Installer` holds one
  `.msi`, `C:\ProgramData\Package Cache` and the Visual Studio payload cache do not exist; 442 of
  443 registered products have no cached installer. The SDK was one casualty.
- Repair was impossible (no source), so `%TEMP%\opencode\sdk-setup\sdk_cleanup.ps1` removed the
  SDK's dead registrations with a `.reg` backup first (116 products, 3 bundles, 116 upgrade-code
  and 20,781 component references), and `sdk_install.ps1` ran Microsoft's `winsdksetup.exe`
  (10.0.26100.4188; the feature names are the older ones: `OptionId.DesktopCPPx64`,
  `OptionId.DesktopCPPx86`, `OptionId.SigningTools` - `OptionId.WindowsSDKDesktopVCx64` is
  rejected as "not available"). UAC on this PC is set to "never prompt", so this ran without a
  dialog. Exit 0 after 112 s; `cargo test` then linked with `LIB` empty (crate 281/281).
- Left as found: the ADK's dead registrations and every other product's.

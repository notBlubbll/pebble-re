# Build 2103 - index and consolidated findings

Build **2103** is the Pebble client build after 2001 and the current default
(`DEFAULT_ID`): the whole default roster has a 2103 table except `v-trigger`,
and the build was verified in-game (see "In-game status" below).

Static re-derivation of build **2026122103** against the documented build
**2026122001** (the previous port target) and the 1602 baseline. No 2103 client
was launched for this note; every address below was confirmed against the
pristine 2103 image's bytes and disassembly.

## Build identity

| | value |
|---|---|
| build id | `2103` |
| build number | `2026122103` (docs call it "2103") |
| `Pebble.exe` | `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe` |
| `Pebble.exe` size | 54,910,976 bytes (`0x345E000`) |
| SHA-256 | `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada` |
| PE timestamp | 2026-12-21 09:28:37 UTC (`0x6B28F145`) |
| image base | `0x140000000` |
| `SizeOfImage` | `0x3464000` |
| rustc | 1.100.1 |
| archive | `Pebble-Windows-x64_2026122103.zip` (kept untouched) |
| baseline | build `2026122001`, 54,460,928 bytes, SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816` |

## Contents of this folder

| file | contents |
|---|---|
| `README.md` | this index and the consolidated findings |
| `drift.md` | generated 2001 -> 2103 drift report (moved/ambiguous/not-found/cave rows per mod pin) |
| `analysis-pack.md` | summary of the shared analysis working set (Ghidra project, Rust source map, key functions, name pools, PE layout, module plan; no saved Binary Ninja database) |
| `caves.md` | the runtime-audited cave map (see `mods/clientside/src/caves.py`) |
| `protocol-formats-saves.md` | 2103 protocol, formats and save notes |
| `items.md` | item record array, id space, creative catalogue, hard-denied ids, full 2103 table |
| `blocks.md` | block registry/lookup/constructor, state decode, copy list |
| `loot-tables.md` | loot roller and tables, chest filter, server impact |
| `hub-as-dimension-research.md` | making the Hub a dimension so Home portals preview OUR map: realm/portal model, peek paging, join, directory visibility, doors, plan and risks |
| `reconnect-crash.md` | the 2026-12-22/23 reconnect crash at `Pebble+0x3EE176`: the chat-notice 2103 skip exit dropped the displaced `mov r13,[rsp+0xd8]`, and the fix |

Cross-check notes live in `docs/tooling/UPDATING.md` (the "2103 in porting"
paragraph) and `docs/tooling/RETOOLS.md` (Ghidra/Binary Ninja setup).

## Working set (volatile, not checked in)

The analysis artifacts are too large to commit and live outside the repo:

- Ghidra: `_re/ghidra_proj_2103` (gitignored), program `Pebble-2103.exe`,
  queried with `python _re\ghidra.py --build 2103 <subcommand>`.
- Binary Ninja: `%TEMP%\opencode\bn-2103\` - the generated maps and notes
  (no saved `.bndb`: the full 2103 analysis was too heavy and was stopped; use
  the Ghidra 2103 database or Tarnish for fast queries). It is a temp
  directory and disappears with a reboot or cleanup.
- Rust source and module maps are regenerated from the exe with
  `_re/rust_panic_map.py` and `_re/rust_module_map.py` (see the analysis pack).

Entity documentation for 2103:

- [`entities.md`](entities.md) - mob kinds, death causes, model keys, mob rules,
  the mob/critter/actor/roster record layouts and the 2001 -> 2103 function
  relocation table.
- [`mob-spawn.md`](mob-spawn.md) - spawning a mob client-side (mob spawner,
  SYNC ping) and the critter spawner.
- [`dialogue-character.md`](dialogue-character.md) - dialogue pools and
  character-model anchors.
- [`mob-ai-kinds.md`](mob-ai-kinds.md) - mob AI pipeline, per-kind dispatch
  tables, the 27-kind table, determinism/RNG and render-vs-AI split.
- [`mob-ai-potling.md`](mob-ai-potling.md) - the potling (kind 15) state machine
  in full, with constants; [`mob-ai-potling.json`](mob-ai-potling.json) is the
  machine-readable summary.
- [`mob-ai-framework.md`](mob-ai-framework.md) - the shared mob/NPC AI
  framework: update loop, dispatch tables, look-at, locomotion, the
  `mob_frame` JSON fields and the 27 mob kinds.
- [`mob-ai-snowfolk.md`](mob-ai-snowfolk.md) - the Hub snowman (snowfolk NPC
  actor) AI in full: record layout, state machine, wander, constants;
  [`mob-ai-snowfolk.json`](mob-ai-snowfolk.json) is the machine-readable
  summary.
- [`mob-frame-schemas.md`](mob-frame-schemas.md) - the `mob_frame` wire
  schemas: the 12 frame fields, the base64 + LEB128 codec of `mobs`/`folk`,
  `shops`/`noises`/`sent`/`folk_gone`, follower materialisation and
  interpolation, and the server-as-sender constraints;
  [`mob-frame-snowman-example.json`](mob-frame-snowman-example.json) is the
  prototype frame set.
- [`folk-track-to-actor.md`](folk-track-to-actor.md) - whether `folk` records
  can drive NPC actors (they cannot: the folk map has no actor reader), the
  record field semantics that are proven, actor ids vs folk ids, and the
  marker-based spec for a server-steered Hub snowman.

## Client field shifts (2001 -> 2103)

| field | 2001 | 2103 |
|---|---:|---:|
| creative mode | `0xB354` | `0xB294` |
| operator flag | `0xB357` | `0xB297` |
| creative latch | `0xB358` | `0xB295` |
| time permission | `0x6912` | `0x6852` |
| test owner | `0x67F0` | `0x6730` |
| mirror capability | `0x6DB8` | `0x6CF8` |
| home mirror state | `0x6DC0` | `0x6D00` |
| fly capability | `0x1A3E9` | `0x1A389` |
| pose latch | `0xC68A` | `0xC69A` |
| NPC actor vector | `0x18C38` | `0x18868` |
| player position | `0x19D9C` | `0x19D3C` |
| mob registry | `0xFBF0` | `0xF820` |

## Ported mods

Ported and verified against the 2103 image in this tree:

| mod | patches | key 2103 sites |
|---|---:|---|
| `creative-unlocker` | 25 | dispatcher `0x14040066F`, `0x140400678`, `0x140400C2B`, `0x140400C59`, `0x140400C62`, `0x140400E6D`, `0x140400C82`; creative inventory `0x14046D8C0` (16 gates `0x14046D93E`..`0x14046DA00`, hard denies `0x14046DA55` / `0x14046DA6C`, catalogue `0x142EB1E90`, 755 entries) |
| `test-realm` | 1 | `0x1401A3430` (`/test` handler `0x1401A3420`, owner byte `0x6730`) |
| `tpa-unlocker` | 6 | `0x140104F3E`, `0x140105452`, `0x1401055FD`, `0x140401D4B`, `0x14040F92C`, `0x140412ECB` |
| `pose-motion` | 1 | `0x1403FFEA4` (pose builder `0x1403FFC50`) |
| `no-splash` | 1 | `0x140D84B06` (`mov r9d, 0x90800000` -> `0x80800000`) |
| `tp-command` | 4 | hook `0x140078982` (`test rdx,rdx; je`); coordinate stub `.reloc` tail `0x143463A00` -> teleport `0x14007B640`; player stub `0x143021780`, data `0x1431A7890`; fall `0x14007898B`; epilogue `0x140078DE8` |
| `god-mode` | 3 | chat `0x140078A46` (`lea rax,[rsp+0x190]`, continuation `0x140078A4E`); damage `0x1403079B0` (resume `0x1403079B6`); stub `.reloc` tail `0x143463B10` (`+0x110`, flag `+0x19B`, damage entry `+0x13C`); max-health `0x1400E94F0`; printer `0x14032BDB0` |
| `back-command` | 3 | hook `0x14007899F` (`test al,al; jne`, resume `0x1400789A7`); stub `0x14313FD33`, data `0x1430216C0`; damage resume `0x1403079B6`; `void` cause index 31 (`&str` table `0x142786F28`, string `0x142786ED5`) |
| `hub-speed` (znw extra mod) | 4 | chat hook `0x14007899A` (dispatcher call, resume `0x14007899F`); stat hook `0x1403434DD` (`movss [r15+0x19DD8],xmm0`); stub `.tls` `0x14343A010`; creative byte `0xB294`, realm `0x6D00` |
| `hub-snowman` (znw extra mod) | 10 + native `hub_snowman.hall_gate` | marker `0x10` slot `0x142E3C5D8`, Hall gate `0x142E3C660`, spawn handler `0x142EC4048`, right-click stub `0x142EC3FEE` (hook `0x14038CB42`, `call 0x140797430`), immunity stub `0x142EC4118` (hook `0x14038C352`, `call 0x14077D030`), server-steered handler `0x143432A00` with marker claims `0x142E3C5F0`/`0x142E3C5F8`/`0x142E3C600`; native gate resume `0x142E3C6A0`, slots realm `0x6D00`, actor vector `0x18868`, player `0x19D3C`, constructor `0x140798900` |
| `hub-potlings` (znw extra mod) | 3 | stub `0x143140038`; marker claims `0x142E3C5E0` / `0x142E3C5E8`; mob record `0x360` (kind `0x356`, id `0x338`, y/z `0x1D4`/`0x1D8`), registry `0xF820`, spawner `0x140B8D950`, record destructor `0x140618CA0` |
| `hub-signs` (znw extra mod) | 2 | `0x140E37686`, `0x140E3768E` (realm/session-state stores of the signs initializer) |

The `bglogin` driver treats 2103 like 2001 (the sign-in form, `T` opens chat in
the world); its `--build` value only selects those UI steps.

## Hub creatures

| creature | owner | status |
|---|---|---|
| snowman (actor kind 0) | `hub_snowman` (znw) | **server-steered on 2103**: the server plans one snowman's walk over the standable Hub cells and sends `S`/`W`/`R` markers (`0x13`/`0x14`/`0x15`); the handler at `0x143432A00` spawns the actor and hands it a walk waypoint (`+0x230/+0x234/+0x238`, state `+0x2EC = 1`), which the game's own snowfolk AI follows - it turns the body (max 8 rad/s), steps with its collision resolver and plays the hop animation. No marker carries a position or a yaw while walking. The legacy `0x10` marker still spawns a standing snowman (`hubSnowmanSteer: false`). Look-at toward nearby players is the client's own AI (`mob-ai-snowfolk.md` section 5) - no server field. |
| potlings (mob kind 15) | `hub_potlings` (znw) | server-driven cycle `0x11` (cycle ids) + `0x12` kill list, run by the mob authority; the Hub relay drops hits on their ids. |

Measured in game (2026-12-22, throwaway 2103 client): `client+0x6D00` is `0`
in Home, `2` in OUR Hub dimension and `1` in the real Hall.  The legacy Hall
gate compares it with `1`, so it never spawns the `0x10` snowman in OUR Hub on
2103; the server-steered handler accepts both Hub refs (`1` and `2`).  (The
potling stub has the same `== 1` comparison - worth checking.)

The command-family stubs are all rel32/rip-relative (the local-command row
handlers are row-relative), so they work under ASLR; the emulation tests run
each 2103 stub at the preferred base and at a relocated base. The local-command
table rows are registered through the same API as 2001 (indices 0-4 in
`slash_prefix_1207.LOCAL_ROWS`) at the 2103 table `0x142EC53AC`.

Still 1602-only: `v-trigger` (the launcher skips it for 2103 and 2001).

The composed chain found one real integration bug in this run: god-mode and
back-command exited through `0x143463D98`, which on 2103 is slash-prefix's
T-chat/WE replace stub, not the handler return router. Both now use the shared
router at `0x1434328E8` (`.xdata + 0x80`), the same role it has on 2001; the
per-mod tests now map the real router, and `_re/test_chat_chain_2103.py`
regresses it.

Details and per-patch tables are in `mods/clientside/PATCHES.md` and
`docs/tooling/OFFSETS.md`.

Nothing in this folder launches the game; the verification ladder in
`docs/tooling/UPDATING.md` is what gates the switch.

## Files

| File | Scope | Baseline doc it extends |
|---|---|---|
| [`items.md`](items.md) | item record array, id space, creative catalogue, hard-denied ids, full 2103 table | `docs/builds/2001/items.md`, `docs/src/items/ITEMS.md` |
| [`blocks.md`](blocks.md) | block registry/lookup/constructor, state decode, copy list | `docs/builds/2001/blocks.md`, `docs/src/blocks/BLOCKS.md` |
| [`loot-tables.md`](loot-tables.md) | loot roller and tables, chest filter, server impact | `docs/builds/2001/loot-tables.md`, `docs/server/CHESTS.md` |

## Chat-family port status (2001 -> 2103)

Verified with `launcher --dry-run --build 2103` against this exe
(`PEBBLE_EXTRA_MODS` = the znw worktree mods):

| mod | owner | patches | notes |
|---|---|---:|---|
| `chat-channels` | pebble-re | 1 | branch `0x14004F08A`, latch `client+0xC969` |
| `styled-chat-format` | pebble-re | 11 | full re-link incl. the 2103 palette stub |
| `summon-1602` | pebble-re | 4 | stub `0x142EC3C68`, table `0x142EC5793`, rows 5/6; mobs + critters |
| `chat-notice` | znw | 20 | Python stub/helper/hook + native `manifest-2103.json` |
| `hub-night-vision` | znw | 5 | hook `0x1403434E6`, realm byte `client+0x6D00` |
| `hub-online-list-style` | znw | 5 | wrapper `0x142EC5908`, call `0x1400B9B29` |

## Native hooks on 2103

Everything the 2103 roster needs has a native slot. After the 2026-12-21
in-game run, eleven hooks are `"default": true` on this build (proven in game:
`slash_prefix.router`/`.tick`, `god_mode.chat`/`.damage`,
`back_command.chat`, `tp_command.chat`, `styled_chat_format.format`,
`chat_notice.dispatch`, `hub_night_vision.hall_effect`,
`hub_online_list_style.self_name`, `hub_snowman.hall_gate`). Still opt-in:
`hub_snowman.rightclick` (installed and survived, but no background
right-click hit the actor), `hub_portal.preview_hall` (installed and survives;
it makes the portal preview fall through for a `hall` destination instead of
taking the client's no-image branch, so the server can answer the peek with OUR
Hub page - its in-game effect is unproven because the owner client does not
send `peek_realm` for its own portal in the driven test) and
`hub_speed.chat`/`.stat` (they share one stub;
`.speed 3` passed through to the non-admin dev account, the stat field read the
Hall factor, but the `Speed set.` branch was never reachable). Not available on
2103: `hub_snowman.immune` (1602 only), `hub_potlings.*` / `hub_preview.*`
(empty 2103 manifests), `summon_1602.dot_s` and `v_trigger.vanish` (no 2103
table). Details in `docs/tooling/NATIVE_MODS.md`.

## Hub as a dimension - client status

The server keeps the Hub as ONE world record with two realm references: the
Hall type (`{"kind":"hall"}`, what `/hub`, `/edit` and old portals join) and the
hidden DIMENSION `zhub` that portals name, so a Home portal can name it and the
client peeks it instead of the built-in Hall. Client-side state:

- `hub_portal.record_a` / `.record_b` (native, opt-in,
  `manifest/hub_portal.json`): while the current realm is a Home world
  (`[client+0x6D00] == 0`) a new portal's default Hall key is rewritten to
  `zhub` in the 4-byte buffer the site allocated. `zhub` is exactly as long as
  `hall`, so the resumed length store still writes 4 and only the displaced
  store is skipped. Other realms replay the original instructions.
  Differential checks: `_re/native_checks/hub_portal.py`.
  In a live 2103 run (2026-12-22, `--native-mods all`) a freshly DRAWN Home
  portal still announced `portal_lead id 1 {"realm":{"kind":"hall"},
  "open_both":false,"exit_open_both":true}` and was neither previewed nor
  enterable as a Hub. Static follow-up: both sites live in
  `sub_1402f3e60` (0x1402F3E60-0x1402FD89A), which resolves realms and updates
  portal records (`client+0xd8c0`, stride 0x128, id at `+0xf0`) and only
  READS the destination caches (`client+0x6a48`, `+0xe780`); they do not own
  the drawn portal's default lead. The client also deliberately skips a Hall
  destination: `sub_1404825e0` builds no preview image and sends no join when
  the resolved key is `hall` (at the preview call 0x140485FC0 and the entry
  call 0x140488690, both compared as `len == 4 && key == "hall"`).
  A 2103 source map (regenerate with
  `python _re/rust_panic_map.py --exe <2103 exe> --allow-mismatch --out <map.json>`,
  see `docs/tooling/RUST_SOURCE_MAP.md`) now labels the record walk: the
  vector is `client+0xd8c8`/`+0xd8d0`, and a record carries its key String at
  `+0x08/+0x10`, the destination Option at `+0x18`, flags at `+0x68`, the
  shape kind at `+0xe0` (5 = drawn), a byte at `+0xec` and the id at `+0xf0`.
  Drawing itself could not be reproduced in a driven client: posted mouse
  messages drive the winit menus but not the in-world pencil (no
  `portal_stroke` for any hotbar slot), while keyboard input, `.tp`, `.look`
  and chat commands do work - see the findings
  `.opencode-findings/2103/home-hub-portals.md`.
- The dimension key is `zhub`, not `hub`: the realm-key normaliser
  `0x1402CF5F0` folds a key of exactly `hub` into `hall` (`0x1402CF70B`), and
  the official client treats `hub` as a Hall alias in several places
  (`0x1401F28D0`, `0x140307020`). No client patch is needed for the fold with
  `zhub`.
- `/hub` and `/edit` join the Hall type, so the client renders its built-in
  Hall base under our overlay instead of generated terrain around the deck.
  `/hub` is `editable:false`, `/edit` (admin) is `editable:true`; neither gets
  a `teleported`.
- `slash_prefix.tick` (native, default) sets the Hub flag for the Hub realm
  and, when the `/hub` arm is pending, snaps ONCE to the Hub arrival point
  (70.7053, 65.0, 64.4698; yaw +pi/2, pitch 0 - the same pose as the Hall snap)
  and drains the arm. The server does not teleport (its `teleported` frame
  disconnected the client). The `/hub` guard accepts realm 1 or 2 while that
  flag is 1.
- The `zhub` peek is unchanged and still pages OUR cells. No evidenced
  seed/terrain makes its GENERATED base empty: a Creative Home is void only
  because its `DimensionInfo.custom` pack is `{"kind":"void",...}` (see
  `docs/server/CREATIVE_HOME.md`), and `realm_peek` pages carry no `custom`
  field - only `seed`/`terrain` (a terrain version, not a world type). So no
  `hub.peekSeed`/`hub.peekTerrain` knob was added; suppressing the base needs a
  client-side generator or a preview route that carries the pack.
- Portal entries: the experimental `hub.portalEntryJoinsHall` server flag
  answers a `zhub` join with the Hall-kind `joined`; unproven until a real
  client accepts a Hall `joined` in reply to a dimension join.
- `.hubportal` leads now carry the Hall exit stand
  (`{"exit":{"kind":"stand","stands":[[64,65,64]],"axis":1},"open_both":true,
  "exit_open_both":false}`), so the exit-side preview peeks around (64,65,64)
  instead of never peeking `zhub`. Arriving through a portal needs no
  `teleported` (the captures show none after a portal `join`).
- `slash_prefix.tick` (native, default) sets the Hub flag in the Hub dimension
  (realm kind 2 + key `zhub`) and, when the `/hub` arm is pending, snaps ONCE to
  the Hub arrival point (70.7053, 65.0, 64.4698; yaw +pi/2, pitch 0 - the same
  pose as the Hall snap) and drains the arm. The server no longer teleports
  (its `teleported` frame disconnected the client). The `/hub` guard accepts
  realm 1 or 2 while that flag is 1, so `/hub` inside the Hub dimension answers
  `Already in the Hub.` with no snap, and `/hall` + `/hub` back still snaps
  once.
- `.edit` and `/edit` arm the same arrival snap (the 2103 helper and the bare-dot
  trampoline treat `edit` like `hub`; the line itself is still sent to the
  server and handled there). Without it an edit join kept the previous world's
  coordinates (the Hub map is 0..127) and the player stood in the void.
- `look.command` (native, opt-in, `manifest/look.json`): `.look <yaw> [pitch]` /
  `.look at <x> <y> <z>` aims the local camera; proven in game (see
  `docs/mods/MOD_COMMANDS.md`).
- Exercised in game on 2026-12-22: `.edit` joined
  `{"kind":"dimension","key":"zhub"}` (`editable:true`) and `.hub` inside it
  answered `Already in the Hub.`. After a `.hubportal` stand portal 4 blocks
  ahead, the client still peeked its own Home
  (`peek_realm {"kind":"home","owner":...}`), never `zhub`, so the page-size
  probe stays unproven (the preview appears to peek the exit side, which a
  `.hubportal` stand does not open: `exit_open_both:false`).
- Fourth pass (2026-12-22, detail in
  `.opencode-findings/2103/portal4-drawn-binding.md`): a drawn portal relayed
  to the client with the drawn default lead
  (`{"realm":{"kind":"hall"},"open_both":false,"exit_open_both":true}`) is
  re-announced under the receiver's local id (`2^60+1`) and CLOSED 4 ms
  later, so an unbound drawn portal cannot survive in the client. The same
  drawn shape with an exit-bearing lead (`exit` stand `[64,65,64]`,
  `open_both:true`) is kept and previewed
  (`watch_realms [{"kind":"hall"}]`, no `peek_realm` - the client never peeks
  Hall from Home). `hub_portal.preview_hall` (0x1404835B1) does not change
  that; the other two `cmp dword [reg],0x6c6c6168` sites in
  `sub_1404825e0` are 0x140483A4F and 0x140483B17. An owner-side echo of a
  changed `portal_lead` is NOT adopted: the client drops the connection and
  enters the reconnect loop, so binding the lead server-side cannot fix the
  owner's own portal.

## In-game status

Verified with the launcher from this tree, the full roster, and throwaway
accounts on the local parity server (`_re/server.py` + `_re/local_auth.py`) and
once on the dev server (`ZnwPbServer.exe`, used, never restarted).

**Verified in-game**

| item | evidence |
|---|---|
| sign-in through the form -> Home | bglogin drive logs; `joined home:<owner>` |
| `/hub` -> Hall + landing snap | server log pose `[70.7053, 65.0, 64.4698]`, yaw `1.5707964` |
| `.hub` inside the Hub -> `Already in the Hub.`, no frame | screenshot; no `channel_chat` frame |
| `.home` | `joined home:<owner>`, `Joining Home` reply |
| `.where` | server reply rendered plain (`You are in a private world.` / dev reply) |
| `.back` (no death) | `No death to go back to.` |
| `.godmode` on/off, `.heal` | `God mode enabled.` / `God mode disabled.` / `Healed.` (after the router fix below) |
| `.speed 3` | `Speed set.` |
| `.tp 100 65 100` | player moved to `(100, 65, 100)` at midnight by the local teleport |
| `/summon potling`, `.summon pig`, `/s horse` | mob and critter spawned (pig visible in the shot) |
| Night Vision icon in the Hub | top-right icon in the Hub shot |
| `verify_ingame --visible --inject-marker` | PASS: 1249 poses, max gap 0.1 s, no new crash dump, snowman marker injected |

**Ported but unverified in-game**

- the summon SYNC ping (`0x53594E43`): never seen in the server log (same gap
  as 2001); spawn itself works.
- `//pos1` / `//set stone` reaching the server: no server frame was observed in
  the parity-server run (admin-gated there); WorldEdit routing is server.
- visible snowman / potlings / signs / online-list styling / Hub preview:
  the marker path is exercised by the relay, the visuals need the user.
- chat close-up colours: own echo + head portrait and the plain server reply
  were seen; the pebble-gradient greeting rendered dark red in one capture.
- `/tp <player>` beside a second player, speed/night-vision feel, right-click
  control without the patch.

**Not ported**

- `v-trigger` (no 2103 table).

Native 2103 slots: `chat_notice.dispatch` and `hub_snowman.hall_gate` have
2103 manifests (`hub_potlings` and `hub_preview` declare an empty 2103
manifest on purpose); `hub_night_vision.hall_effect` and
`hub_online_list_style.self_name` stay 1602-only.

# Update archive and sync-fix retirement checklist

This file records the pre-update snapshot of the local stack for client build
`2026121207` (SHA-256 `8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610`)
and lists the local sync fixes that may become obsolete when the next Pebble
client update is installed.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

For build `2026122001` set `TARGET_BUILD = 2026122001` and
`SOURCE_SHA256 = 25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`,
re-run `_re/harvest_offsets.py`, then dry-run the launcher against the 2001 exe
and rebuild every patcher whose byte anchors moved - starting with `no_splash`
(new patch site `0x14098F528`, original `00 00 80 90` -> `00 00 80 80`). Keep
`portable.txt` (content `zip`) next to the exe when running from an extracted
zip, and write `build 2026122001` in `gpu.txt`. The drift report numbers are in
[`docs/builds/2001/drift.md`](../../builds/2001/drift.md) and the update runbook
[`UPDATING.md`](../../tooling/UPDATING.md). Full distribution diff:
[`docs/builds/2001/render-engine-distribution.md`](../../builds/2001/render-engine-distribution.md).

## 2026121602 sync-fix status (researched)

The installed 2026121602 client now sends the v3 `PB...` record pings itself
(89 distinct tags in a live session), and the local server's +1 `pong` reply
sets the 1602 latches. That retires several 1207 sync fixes for the custom
server/client pair:

| Area | 1602 status with the local server | Action |
|---|---|---|
| Chat send path | `PBCHST\0\x03` -> v4 sets `client+0xB982`; client takes the `channel_chat` path | `chat-channels` mod **redundant** (keep as fallback) |
| Pose/pitch/motion | `PBMOTN\0\x03` -> v4 sets `client+0xB94A`; client emits `pose_motion` | `pose-motion` mod **redundant** |
| Magic Mirror capability | `PBFRTV\0\x03` -> v4 sets `client+0x8568`; `/tpa`, `/visit`, friends panel gates pass | `tpa-unlocker` mod **mostly redundant**; `/home` still checks `client+0x8570` or item 500 (guest mirror injection covers saved profiles) |
| Chat formatting/portraits | Native `styled_chat` renders `Name >> Text` and portraits; server sends `look`/`style` | `styled-chat-format` optional cosmetic |
| Join/leave and snowman | Server uses `error` markers `\x01\x02<color>` and `\x01\x03snowman`; 1602 has no snowman mob kind, so `chat-notice` spawns a kind-0 walking NPC actor in the Hall | `chat-notice` **keep** |
| Hall illumination | WGSL curve unchanged | `full-illumination` archived optional cosmetic (off by default) |
| Custom slash commands | 1602 removed `/heal`, `/fly`, `/spawnpoint`, `/speed`, `/summon` and most 1207 commands | `slash-prefix`, `god-mode`, `speed-command`, `tp-command`, `summon-1602` **keep** |
| Creative/test gates | 14-gate creative-inventory cluster, operator/time/visit gates | `creative-unlocker` **keep**; `test-realm`, `v-trigger` opt-in |
| Ground items | `PBGRND` +1 still required; 1602 `take_ground_items` claims implemented, other new ground variants logged/ignored | keep ledger + pickup sync fixes enabled by default; drops expire after 300 s |

The rest of this file is the historical 1207 snapshot/checklist.

## Snapshot

- Git tag: `archive-tag/sync-fixes-2026121207`
- Git branch: `archive/sync-fixes-2026121207`
- Commit: see `git rev-parse archive/sync-fixes-2026121207`
- Source tree: `_re/` (local server, tests, state), `mods/clientside/src/`
  (all 15 built-in clientside mods, 84 patches), `docs/protocol/PROTOCOL.md`, `docs/`.
- Local runtime state (not committed): `_re/state/`, `_re/local-profile/`,
  `_re/captures/`; keep these when switching builds so worlds, portals, spawn,
  chests and graves can be compared.
- A binary git bundle of the archived history can be recreated with:
  `git bundle create _re/archive/pebble-sync-fixes-2026121207.bundle archive/sync-fixes-2026121207`

## Sync fixes likely made obsolete by a client update

Treat each item as *verify first, then retire* after the new build connects:

| Area | Current local fix | Where | Retire if the new client... |
|---|---|---|---|
| Chat send path | `chat-channels` NOPs the latch branch so `channel_chat` carries channel flags | `chat-channels` mod | sends channel-aware `channel_chat` natively |
| Chat formatting/portraits | server sends native `styled_chat` with `look` and `style` gold/plain; `styled-chat-format` rewrites from-name + text, sets `entry+0x38=1`, forces ? parsing | `_re/server.py` `channel_chat`, `styled-chat-format` mod | renders colored `Name >> Text` with portraits natively |
| Join/leave notices | server sends queued `error` marker `\x01\x02<color><text>`; `chat-notice` prints locally | `_re/server.py`, `chat-notice` mod | native `join_leave` is visible and styled correctly |
| Hall snowman | server sends `error` marker `\x01\x03snowman`; client helper spawns a walking snowman actor only when `client+0x8570 == 1` | `_re/server.py`, `chat-notice` helper | native mob sync or hub population replaces the marker |
| Hall portals | 600 s rotation via `hub_portals.py`, progress overlay, Hall-client RST refresh | `_re/hub_portals.py`, `_re/server.py` | native portal/progress handling matches or rotation is unneeded |
| Hall snapshot | sorted 7-byte cell cache, paged `block_snapshot_cells` | `_re/server.py`, `_re/hub_template.py` | new snapshot format/layout is supported natively |
| Hall illumination | WGSL `fn curve` patch for Hall void sky | `full-illumination` archived mod | new build lights the Hall correctly |
| Hall spawn/commands | `/hub`, `/spawn`, `/setspawn`, `/spawnpoint`, auto speed/godmode | `slash-prefix`, `god-mode`, `speed-command` mods + server | client implements the commands or realm behavior natively |
| Mob authority | ping nonce `0x53594e43` requests simulation authority; sorted peer/clock snapshots | `_re/server.py` | new client syncs mobs without local authority handoff |
| Appearance/outfit sync | `outfit`, `outfits`, `wearing`, `name_styles`, complete per-viewer roster | `_re/server.py` | new build handles appearance/roster natively |
| Pose/pitch/motion | `pose_motion`/`poses_moving` relay, pitch and pose validation | `_re/server.py` | new protocol includes equivalent pose sync |
| PvP | `player_slain` uses `PlayerInfo` objects for `victim`/`by`; PvP relay enabled | `_re/server.py` | new build's PvP payload shape matches |
| Vehicles | vehicle relay matches official message shapes; death/boats stay connected | `_re/server.py` | new build syncs vehicles natively |
| Chests/graves | chest ledger, grave block id 237, owner-only hiding/loot/break, progress backfill | `_re/server.py` | new build provides native graves/chests |
| Edit batches | server acknowledges `edit_blocks` with original edits before corrected state | `_re/server.py` | new client's edit protocol handles acks/corrections itself |
| Paintings/Discord | painting PNG upload (512 px) and forum thread names; chat/join webhooks local only | `_re/painting_png.py`, `_re/discord_webhook.py` | Discord bridge is no longer needed or is replaced |

## Update procedure

1. Keep the archived branch/tag untouched; work on a new branch for the new
   build (for example `update/<build>`).
2. Run `python _re/harvest_offsets.py --json _re/harvested_<build>.json` and
   follow `docs/tooling/OFFSETS.md` "Applying a new harvest". Update `SOURCE_SHA256`,
   `target_build`, cave addresses and every stub byte array. Remember the two
   new mods (`chat_notice_1207.py` and `styled_chat_1207.py`) and the new
   `COLOR_PARSE_VA` patch at `0x14109bbf8`.
3. Run `python -m mods.clientside.src.launcher --dry-run` against the new
   executable; rebuild any patchers whose byte anchors moved.
4. Start the local server and one client, then two clients. Check in order:
   login/join notices, channel chat + portraits + colors, `/hub` spawn and
   portals, snowman only in Hall, `/summon`, `/s`, PvP, chests/graves,
   paintings, and Discord webhooks.
5. For each row in the table above, mark *keep* (still needed), *retire*
   (native client now covers it), or *update* (protocol changed). Retire only
   after a two-client verification; keep the archived tag as the rollback.
6. Run the test suites before committing:
   `_re.test_pbmod`, `_re.test_chat_notice_1207`, `_re.test_server_protocol`.

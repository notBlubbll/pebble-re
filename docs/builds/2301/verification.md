# Build 2301 (`2026122301`) - verification record

Status on 2026-12-23 21:40: **`DEFAULT_ID` is `2301`.** Every rung of the ladder
below has passed on 2301 and the systematic audit of 2301 struct offsets against
the game code is in (`offsets.md`, `_re/offset_drift.py`: 24,370 aligned function
pairs, no stale offset left). Three stale addresses were found by live runs alone
today. The final gate - the user in game - is open.

## Ladder (`docs/tooling/UPDATING.md` section 9)

| rung | result | evidence |
|---|---|---|
| 1 dry-run | plain: `Verified 129 patches from 19 mod(s), skipped 1`, `native: 11 hooks from 9 mods`; `--native-mods all`: 122 patches, 18 hooks; `caves 2301: 23 runtime-verified, 0 proposed` | `v-trigger` has no 2301 table; `--no-native` applies 153 patches (not run live) |
| runtime cave audit | 23 of 24 families zero from sign-in through Hub | `cave-audit.md`; `rdata_god_stub` held a relocated pointer and moved to `text_padding` |
| 2 three menu launches | 3 of 3 alive after 40 s on the title screen (122 patches, 18 hooks), no dump | 20:05-20:08, `cc-verify\menu_launches.ps1` |
| 3 `verify_ingame --build 2301` | **PASS** | see the runs below |
| 4 the user in game | open | - |

`verify_ingame` runs (throwaway accounts, `--native-mods all`, worktree
`pebble-re-2301-verify`, 75 s watch in the Hub):

| time | pebble-re / znw | result |
|---|---|---|
| 20:15 | `75838ba` / `9725622` | tool failure, not a client one: run from a worktree it read the server log next to that worktree; `--server-log-dir` fixes it |
| 20:17 | `75838ba` / `9725622` | **FAIL - crash**: `Pebble.exe.3708.dmp`, 18 s after the Hub join |
| 20:42 | `3858150` / `9bd5002` | **PASS**: 200 poses after the join, max gap 1.0 s, no close, no dump; the server logged two `hub potling cycle 0 broadcast to 1 client(s) in hall` |
| 20:54 | `fb8943a` / `9bd5002` | **PASS** with `--inject-marker --relay-marker '\u0001\u0011CA#00000000'`: the relay log shows the snowman marker and then the potling cycle injected into this client right after `joined hall`; 188 poses, no dump |
| 21:21 | default flags (pebble-re `ec68306`, znw `aad21c3`) | **PASS**, plain launch (no `--native-mods`: 129 patches, 11 hooks) with the same two markers injected: 204 poses, max gap 1.03 s, no dump - the configuration a launch without options now selects |

## The crash and its fix

Dump analysis (`cdb`, no symbols needed): fault at `0x140B00DD4`, an
out-of-range read of a 32-byte-entry table through `[struct+0xAC8]`, called from
the 2301 mob spawner `0x140AEB110` (2103 `0x140B8D950`), called from
`0x143127C0C` in znw `hub-potlings/stub`, with `chat_notice.dispatch`'s return
address `0x1403D3E31`, the marker table `0x142718818` and the allocator thunk
`0x141AE8C70` on the same stack.

The stub passed the spawner `client + 0xF820` (2103's registry). The 2301 game
code passes `client + 0x3A80`: `lea rax,[rdi+0x3a80]; mov [rsp+0x80],rax; ...
mov rdx,[rsp+0x80]; call 0x140AEB110` in `0x1401295A0`. An instruction-by-
instruction alignment of that function with 2103's `0x1401292F0` (14,993
instructions each) moves `0xF820 -> 0x3A80` at all six sites and keeps
`0x4C0`, `0x4D8`, `0x4E0`, `0x360`, `0x356`, `0x338`, `0x1D4`, `0x1D8`.

The potlings 2301 table *said* `MOB_REGISTRY 0x3A80`; its baked `STUB` and
`SPAWN_STUB` bytes did not (0xF820 and 0x3A20). The emulated spawner in the
mod's tests ignored its second argument. Fixed in znw `9bd5002` with a test
that decodes what both stubs hand over.

## What else was proven live on 2301 (manual session 19:00-19:18, `probe2301a`)

- `god_mode.damage`: a 10-block fall with god on ran the hook once and returned
  early (`PEBBLE_GOD_MODE_DAMAGE_CALLS 1`, `..._ABORTS 1`, flag 1, realm 0) with
  all ten hearts intact; god off cost four hearts (`CALLS 2`, `ABORTS 1`);
  `.heal` restored ten.
- `tp_command.chat` (`Teleported to 1189 76 1239.`), `back_command.chat`
  (`No death to go back to.`), `slash_prefix.router` (`/gamemode 1` on the wire
  as `.gamemode 1`, HUD switches), `styled_chat_format.format`, `look.command`
  (`Looking 1.571, 0.000.`, pose yaw 1.5708), `hub_portal.preview_hall` (portal
  preview spheres), `hub_speed.chat` (`.speed 3` passes to the server).
- Tick hooks `hub_speed.stat`, `hub_night_vision.hall_effect`,
  `slash_prefix.tick` ran for minutes in the Hub without a crash.
- The snowman marker path (`hub_snowman.hall_gate`) and the potling cycle
  (`chat_notice.dispatch` -> potlings stub) in the relay run above.

## Defects found on 2301 on 2026-12-23

| where | what | fix |
|---|---|---|
| `god_mode.rs` / `god_mode_chat.rs` | flag address stayed at the stub's old cave; god mode silently off | pebble-re `ac2d6ac` + `god_mode.flag-address` check |
| styled-chat / chat-notice 2301 tables | realloc thunk where alloc / dealloc belongs (Python-only path) | pebble-re `d6bb33d`, znw `4055122` |
| znw hub-potlings baked stubs | 2103 registry offset `0xF820` (and `0x3A20`) instead of `0x3A80`; crash | znw `9bd5002` |
| launcher | a manifest could name bytes that are not at the site | `native_mods.verify_sites`, pebble-re `b39b360` |
| `verify_ingame.py` | broken import since `ac2d6ac` (my indentation) | pebble-re `75838ba` |
| bglogin drive | 2301 took the 1602 menu walk; fast typing dropped characters | znw `1318549` |

## Not proven on 2301 yet

- `hub_online_list_style.self_name` (posted input cannot hold Tab),
  `hub_snowman.rightclick`, `hub_portal.record_a` / `record_b`, `.back` after a
  death, the night-vision and speed effects as seen by a player.
- `profile_save.*` (2103 only, explicit-only) and `v-trigger` (no table).
- Every 2301 struct offset that no live path has touched yet: the audit
  (`_re/offset_drift.py`, `offsets.md`) is the answer to that.

# Clientside patch details

Technical notes, patch addresses, behavior and cave layout for the built-in
clientside mods on **Pebble build 2026121602**.

- Target executable:
  `D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe`
  (45,645,824 bytes, image base `0x140000000`), SHA-256
  `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`.
- The Python patchers are still named `*_1207.py` (historical filenames), but
  every patcher in the current set targets 2026121602. Build 2026121207
  (`8ade0046...5610`) is only the historical baseline; the obsolete
  `summon_unlock_1207.py` is still pinned to it and is not loaded.
- Per-build tables: a module's own constants are its 1602 table; another build
  is declared with a `BUILDS` dict in the same module and selected through the
  SHA-256 registry `builds.py`. A mod with no table for the target build is
  skipped (`skipped <mod>: no table for build <id>`), never built from another
  build's constants. The per-build cave map is `caves.py`. See
  [`docs/tooling/UPDATING.md`](../../docs/tooling/UPDATING.md#porting-a-mod-to-a-new-build).
- The names below are the built-in Python mods from
  `build_pbmod.default_mods`; `.pbmod` is only an optional export format.
- The current built-in default set is **13 mods / 75 patches**;
  `mods\launch.cmd --dry-run` verifies it against the installed build. The
  server-owned mods (chat_notice, hub_snowman, hub_speed, hub_night_vision,
  hub_online_list_style) live in `znw_pb-server/mods` and load as extra mods
  through `mods/znw` (see `docs/mods/MOD_COMMANDS.md`, "Extra mods").
  `full-illumination` is archived (1 patch, off by default, opt in with
  `--archived`).
- **Build 2801 (`2026122801`) is the current default build since 2026-12-31**
  (`DEFAULT_ID = "2801"` in `mods/clientside/src/builds.py`; `--build 2301`
  selects the previous build). The 2801 pin tables are
  `docs/builds/2801/pins-*.md`, the native hook tables
  `docs/builds/2801/native-hooks-*.md`, the cave map
  `docs/builds/2801/caves.md` and the ladder record
  `docs/builds/2801/verification.md`. Launcher counts on 2801: `--native-mods
  all`: 131 patches from 21 mod(s), 54 native hooks from 23 mods (49 from 22 until the hub_preview port on 2026-12-31); default
  launch: 138 patches, 15 hooks from 10 mods; `--no-native`: 162 patches. Only
  `v-trigger` is skipped.
- Memory patching is the default: the installed executable is read, never
  modified, and the patches are applied to the suspended child's mapped image.

| mod | version | patches | cave(s) |
|---|---:|---:|---|
| `creative-unlocker` | 1.3.0 | 24 | none (scalar patches) |
| `test-realm` | 0.1.0 | 1 | none |
| `v-trigger` | 0.3.0 | 2 | PE headers `0x140000318`, 102 B |
| `tp-command` | 0.3.0 | 4 | `.reloc` tail `0x142B8E800`, 252 B; `.rdata` `0x1428ACB33`, player stub; `0x1427B5650`, player data |
| `god-mode` | 0.4.0 | 3 | `.reloc` tail `0x142B8E910`, 412 B |
| `slash-prefix` | 0.6.7 | 17 | `.xdata` `0x142B5E640`; `.idata` `0x142B6525C`; `.rsrc` `0x142B75580`; `.reloc` tail `0x142B8EB00` / `0x142B8EB98` / `0x142B8EC60` |
| `pose-motion` | 0.1.0 | 1 | none |
| `tpa-unlocker` | 1.2.0 | 6 | none |
| `chat-channels` | 0.1.0 | 1 | none |
| `styled-chat-format` | 0.3.0 | 9 | `.rdata` `0x14262DF00`, 544 B; gradient palette stub `0x14278ED7F` |
| `summon-1602` | 0.2.0 | 3 | `.rdata` `0x14262E120`, 461 B; table `0x14266A3C0`, 373 B |
| `back-command` | 0.1.0 | 3 | `.rdata` `0x1427B5278` (code + slots); messages `0x1427B58E0` |
| `no-splash` | 0.1.0 | 1 | none (style immediate) |

Archived (not in `default_mods`): `full-illumination` 0.1.0, 1 patch (in-place
WGSL text patch, opt in with `--archived`).

## `creative-unlocker` - local command and creative-inventory gates

Version 1.3.0, 24 same-length byte patches, no stub. Every original byte is
asserted before it is replaced.

### Dispatcher gates (8)

| patch | VA | original | replacement |
|---|---|---|---|
| `operator-block-creative` | `0x14006D25D` | `75 47` | `90 90` |
| `operator-block-flag` | `0x14006D266` | `74 3E` | `90 90` |
| `day-night-creative` | `0x14006D532` | `74 30` | `EB 30` |
| `time-weather-mode` | `0x14006D562` | `74 31` | `90 90` |
| `time-weather-permission` | `0x14006D56D` | `75 26` | `90 90` |
| `visit-mirror` | `0x14006D8EF` | `0F 84 E0 13 00 00` | `90 90 90 90 90 90` |
| `local-dispatch-in-test-realm` | `0x14006D58F` | `0F 84 CF 00 00 00` | `E9 D0 00 00 00 90` |
| `time-set-permission` | `0x1400E4984` | `74 31` | `90 90` |

These are the dispatcher's local-state gates in `0x14006CF30` (plus the
`/time set` function `0x1400E4610`). The fields they read are
`client+0xB550` (creative/operator mode), `client+0xB552` (operator flag),
`client+0x8130` (time permission) and `client+0x8568` (Magic Mirror
capability, `/visit`). The `/day`/`/night` patch turns the `je` into a `jmp` to
keep its target; the test-realm patch does the same for the restricted local
branch. Nothing here grants server permission: gated commands still send the
same request and the server still decides.

### Creative-inventory gates (14) and hard denies (2)

The creative give path is function `0x1403B70E0`
(`.pdata 0x1403B70E0..0x1403B74D0`). Its 14 conditional branches all target the
silent deny block `0x1403B71DC` (`mov byte [rsi+0x1C], 0xFF`); NOPing them lets
the item path run without the live-world/test-realm/state preconditions.

| # | VA | original | # | VA | original |
|---|---|---|---|---|---|
| 1 | `0x1403B7135` | `0F 85 A1 00 00 00` | 8 | `0x1403B7189` | `75 51` |
| 2 | `0x1403B7142` | `0F 84 94 00 00 00` | 9 | `0x1403B7192` | `75 48` |
| 3 | `0x1403B714F` | `0F 85 87 00 00 00` | 10 | `0x1403B719E` | `75 3C` |
| 4 | `0x1403B715C` | `75 7E` | 11 | `0x1403B71AA` | `74 30` |
| 5 | `0x1403B7168` | `75 72` | 12 | `0x1403B71B3` | `75 27` |
| 6 | `0x1403B7174` | `75 66` | 13 | `0x1403B71BC` | `74 1E` |
| 7 | `0x1403B7180` | `75 5A` | 14 | `0x1403B71C5` | `74 15` |

Every branch is replaced by NOPs of the same length. Gate 10 checks the
server/realm address string against `.creative-test:` (`0x1406C4060`), so even
an operator is normally refused outside that realm.

The item check after the gates is a native range check over the 749-entry
catalogue at `0x142576F98` (0x60-byte records, ids 1..749):
`lea eax,[r15-0x2EE]; movzx eax,ax; cmp eax,0xFD13; jae give`. The 1207
206-entry whitelist jump table no longer exists, so there is no item-arm patch.
Two catalogue ids are still hard-denied after the range check and are NOPed:

| patch | VA | original | id |
|---|---|---|---|
| `creative-inventory-hard-deny-1` | `0x1403B722D` | `74 AD` | 314 `MINECART` |
| `creative-inventory-hard-deny-2` | `0x1403B7236` | `74 A4` | 637 `WIZARD_HAT` |

Forcing these gates means the give arm can run without its usual container,
realm and save preconditions; an inventory or save inconsistency is possible.
Keep a copied save root and do not point this at an account or world you care
about.

### Build 2001 (`2026122001`)

The same mod declares a 2001 table (`BUILDS` in `unlock_1207.py`, resolved by
`builds.mod_table`). The client struct was relaid out non-uniformly, so each
site was re-identified by its role and its tested field re-derived:
creative `0xB354`, operator `0xB357`, creative latch `0xB358`, time permission
`0x6912`, mirror capability `0x6DB8`, home discriminant `0x6DC0`, test owner
`0x67F0`, fly capability `0x1A3E9`.

| patch | VA | original | replacement |
|---|---|---|---|
| `operator-block-creative` | `0x1403F690F` | `75 48` | `90 90` |
| `operator-block-flag` | `0x1403F6918` | `74 3F` | `90 90` |
| `day-night-creative` | `0x1403F6ECB` | `74 2E` | `EB 2E` |
| `time-weather-mode` | `0x1403F6EF9` | `74 2D` | `90 90` |
| `time-weather-permission` | `0x1403F6F02` | `75 24` | `90 90` |
| `visit-mirror` | `0x1403F710D` | `0F 84 2C 1F 00 00` | 6 x `90` |
| `local-dispatch-in-test-realm` | `0x1403F6F22` | `0F 84 D8 00 00 00` | `E9 D9 00 00 00 90` |

`time-set-permission` has no 2001 row: the 1602 `test dil, dil` branch was
constant-taken and the 2001 `/time` handler `0x140102B30` runs the block
unconditionally (`0x140102DD5`), so there is nothing left to patch.

The creative inventory is `0x140462620` (deny block `0x140462775`, catalogue
`0x142DF8B58`, 755 entries, bound `0x2F4`). Its 16 gate branches to the deny
block are NOPed (the 1602 nine in the same order, then `0x14046271C`,
`0x14046272B`, `0x14046273A` -> `EB 0B`, `0x140462745`, `0x14046274E`,
`0x140462757`, `0x140462760`); the hard denies are `0x1404627CC` (`74 A7`,
314 `MINECART`) and bit 0 of the bitmap `0x8201580001` at `0x1404627B5`
(`48 BA 01 00 58 01 82 00 00 00` -> `48 BA 00 00 58 01 82 00 00 00`,
637 `WIZARD_HAT`).

### Build 2103 (`2026122103`)

Same key set as the 2001 table. The struct moved again:
creative `0xB294`, operator `0xB297`, creative latch `0xB295`, time permission
`0x6852`, mirror capability `0x6CF8`, home discriminant `0x6D00`, test owner
`0x6730`, fly capability `0x1A389`.

| patch | VA | original | replacement |
|---|---|---|---|
| `operator-block-creative` | `0x14040066F` | `75 48` | `90 90` |
| `operator-block-flag` | `0x140400678` | `74 3F` | `90 90` |
| `day-night-creative` | `0x140400C2B` | `74 2E` | `EB 2E` |
| `time-weather-mode` | `0x140400C59` | `74 2D` | `90 90` |
| `time-weather-permission` | `0x140400C62` | `75 24` | `90 90` |
| `visit-mirror` | `0x140400E6D` | `0F 84 2C 1F 00 00` | 6 x `90` |
| `local-dispatch-in-test-realm` | `0x140400C82` | `0F 84 D8 00 00 00` | `E9 D9 00 00 00 90` |

`time-set-permission` again has no row: the 2103 `/time` path keeps the 2001
shape (no `test dil, dil` gate).

The creative inventory is `0x14046D8C0` (deny block `0x14046DA15`, catalogue
`0x142EB1E90`, 755 entries, bound `0x2F4`). Its 16 gate branches to the deny
block are NOPed: `0x14046D93E`, `0x14046D94B`, `0x14046D958`, `0x14046D965`,
`0x14046D975`, `0x14046D985`, `0x14046D995`, `0x14046D99E`, `0x14046D9A7`,
`0x14046D9BC`, `0x14046D9CB`, `0x14046D9DA` -> `EB 0B`, `0x14046D9E5`,
`0x14046D9EE`, `0x14046D9F7`, `0x14046DA00`; the hard denies are `0x14046DA6C`
(`74 A7`, 314 `MINECART`) and the bitmap `0x8201580001` at `0x14046DA55`
(`48 BA 01 00 58 01 82 00 00 00` -> `48 BA 00 00 58 01 82 00 00 00`,
637 `WIZARD_HAT`). Gates 14/15 were `ambiguous` in the drift report; they are the
two consecutive branches between gate-13 and gate-16 in the same deny chain
(`[0x6EE0]!=1`, `[0x4AF8]==0`), with the same 9/9/9-byte spacing as the 2001
cluster - not a guess.

### Build 2801 (`2026122801`)

`BUILDS["2801"]` in `unlock_1207.py`, same 25 patches (7 dispatcher gates,
16 creative-inventory gates, 2 hard denies; full rows in
`docs/builds/2801/pins-unlock.md`). Fields: creative `0xD814`, creative latch
`0xD815`, operator flag `0xD817`, creative gate tail `0xD818`, time permission
`0x3DEA`, mirror capability `0x40C8`, home discriminant `0x40D0`, test owner
`0xB4D0` (neighbours `0xB4D1`/`0xB4D3`), fly capability `0x1C299`, fly toggle
`0x1C29A`, creative gate 4/5/6/7/14/15 fields `0x77A8`/`0xB758`/`0x4300`/`0x4320`/`0x42F8`/`0x3C58`.

| patch | VA | original | replacement |
|---|---|---|---|
| `operator-block-creative` | `0x1404B05E8` | `75 48` | `90 90` |
| `operator-block-flag` | `0x1404B05F1` | `74 3F` | `90 90` |
| `day-night-creative` | `0x1404B0BAA` | `74 2E` | `EB 2E` |
| `time-weather-mode` | `0x1404B0BD8` | `74 2D` | `90 90` |
| `time-weather-permission` | `0x1404B0BE1` | `75 24` | `90 90` |
| `visit-mirror` | `0x1404B0E02` | `0F 84 CB 21 00 00` | 6 x `90` |
| `local-dispatch-in-test-realm` | `0x1404B0C01` | `0F 84 D8 00 00 00` | `E9 D9 00 00 00 90` |
| `creative-inventory-gate-1..16` | `0x140523DCE`, `-2 0x140523DDB`, `-3 0x140523DE8`, `-4 0x140523DF5`, `-5 0x140523E05`, `-6 0x140523E15`, `-7 0x140523E25`, `-8 0x140523E2E`, `-9 0x140523E37`, `-10 0x140523E4C`, `-11 0x140523E5B`, `-12 0x140523E6A`, `-13 0x140523E75`, `-14 0x140523E7E`, `-15 0x140523E87`, `-16 0x140523E90` | branches to deny `0x140523EA5` NOPed; gate-12 `75 0B` -> `EB 0B` |
| `creative-inventory-hard-deny-1` | `0x140523EFC` | `74 A7` | `90 90` |
| `creative-inventory-hard-deny-2` | `0x140523EE5` | `48 BA 01 00 58 01 82 00 00 00` | `48 BA 00 00 58 01 82 00 00 00` |

The creative inventory function is `0x140523D50` (deny block `0x140523EA5`,
catalogue `0x1437199B0`, 815 entries, bound `0x2F4`); the dispatcher is
`0x1404B0020` (`0x1404B0020..0x1404B35A9`).

## `test-realm` - `/test` owner gate (unverified)

Version 0.1.0, 1 patch:

| patch | VA | original | replacement |
|---|---|---|---|
| `test-realm-owner-gate` | `0x14016B790` | `75 14` | `90 90` |

The `/test` handler `0x14016B780` (called from the dispatcher arm at
`0x14006D65A`) checks the owner byte `client+0x8030`, whose only writer is the
internal `PBTEST` v4 event (`0x14034F807`). NOPing the branch falls through into
the local realm-switch preparation instead of returning early.

Build 2001: handler `0x14019FFA0`, gate `0x14019FFB0` (`75 14` -> `90 90`),
owner byte `client+0x67F0`; the following instructions
(`cmp qword [rcx+0x67E8],0` / `mov byte [rsi+0x67F5],1`) are the 1602 pair with
the same field shifts.

Build 2103: handler `0x1401A3420`, gate `0x1401A3430` (`75 14` -> `90 90`),
owner byte `client+0x6730` (the following `cmp qword [rcx+0x6728],0` /
`mov byte [rsi+0x6735],1` pair matches the 2001 shape at the new offsets).

This mod is kept separate because the switch saves, swaps and restores realm
state locally and its return path has never been exercised in a real client.
It is included in the default set, but use it only with a throwaway profile.

Build 2801 (`2026122801`): `/test` handler `0x1401F13A0`, gate `0x1401F13B0`
(`75 14` -> `90 90`), owner byte `client+0xB4D0`. The 2801 PBTEST pong compare
is `0x14048F6CC` (`48 B9 04 00 54 53 45 54 42 50 48 39 C8` -> `48 89 C1 48 C1
E9 08 81 F9 00 54 53 45`), its `je` target `0x140492F48` reaches `mov byte
[rax+0xB4D0],1` at `0x140492F4D`; the PBTIER compare follows at `0x14048F6DF`.

## `v-trigger` - experimental `/v` trigger

Version 0.3.0, 2 patches. The stub uses PE header slack at file offset `0x318`
(VA `0x140000318`): `SizeOfHeaders` is `0x400`, so `0xE8` bytes are available
and `0x82` remain after the 102-byte stub. The hook is the dispatcher v-route.

| patch | location | original | replacement |
|---|---|---|---|
| `stub` | file offset `0x318` (VA `0x140000318`) | 102 zero bytes | 102-byte stub |
| `hook` | `0x14006CF7C` | `41 83 BC 24 28 83 00 00 FF 0F 84 AD 12 00 00` | `E9 97 33 F9 FF 90 90 90 90 90 90 90 90 90 90` |

The stub replays the original `cmp dword [r12+0x8328],-1` / `je` (offline at
`0x14006E238`, connected resume at `0x14006CF8B`), then accepts exactly the
two-byte token `/v` (case-insensitive). It builds a ping message at
`[rsp+0x80]` (variant `0x48`, nonce `0x504256414E495348`), calls the send
wrapper `0x1406BF720` with `rcx = client+0x41F0`, and jumps to the shared
dispatcher return `0x14006ECD5`. The proxy and emulator read the reserved
nonce as a private vanish toggle. The trigger path is experimental and
unverified in a real client.

Native: `v_trigger.vanish` (`Entry::Jmp` at `0x14006CF7C`, opt-in with
`--native-mods`) replaces `stub` and `hook`. It always selects the
continuation with `Action::Skip` (the displaced `je` is a relative branch and
cannot be replayed by the continuation sled) and reads the hook-site `rsp`
from `JmpContext` for the message buffer.

Build 2801 (`2026122801`): not ported. No 2801 table or manifest exists
(`manifest/v_trigger.json` is `"builds": ["1602"]`); the 1602 site
`0x14006CF7C` has no evidenced 2801 twin, and `v-trigger` is the only mod the
2801 launcher skips (`docs/builds/2801/native-hooks-native-b.md`,
`docs/builds/2801/native-constants-native-b.md` section `v_trigger`).

## `tp-command` - coordinate and player-name teleport without a client gate

Version 0.3.0, 4 patches. The hook is on the chat-submit path at
`0x14003FB60`, before the client splits slash text from plain chat.

| patch | location | original | replacement |
|---|---|---|---|
| `stub` | `0x142B8E800` (`.reloc` mapped zero tail) | 252 zero bytes | 252-byte coordinate stub |
| `player-stub` | `0x1428ACB33` (`.rdata` zero run) | N zero bytes | N-byte player-name stub |
| `player-data` | `0x1427B5650` (`.rdata` zero run) | M zero bytes | M-byte message/buffer block |
| `hook` | `0x14003FB60` | `83 B8 28 83 00 00 FF 0F 84 29 1B 00 00` | `E9 xx xx xx xx 90 90 90 90 90 90 90 90` |

The hook now enters the player-name stub, which matches `.tp <name>` /
`/tp <name>` (exactly one token) and otherwise jumps to the unchanged
coordinate stub at `0x142B8E800`. The coordinate stub replays the
connection-state compare and the `rdi`/`/` checks, then parses the trimmed
text: leading `.` or `/`, `tp ` case-insensitively, length at least 5, and the
remaining text split on spaces/tabs into up to three argument slices. It calls
the client's coordinate-teleport routine `0x14006F1C0` with `rcx` = client
(taken from `rax` at the hook), `rdx` = token array and `r8d = 3`. That routine
accepts `x y z` and `~`/`^` relative coordinates, applies the client's own
bounds/flooring, writes position/previous position, zeroes velocity and resets
the `0x348`-byte state block at `client+0x80`. The client then streams its new
pose upstream as normal movement.

The player-name stub resolves the token in the online roster
(`client+0xAC00`, 0x50-byte records, name `+0x40`/`+0x48`) with the `.tpa`
rule (exact or unique prefix, case-insensitive), reads the remote-player render
entry (`client+0x1180`, count `+0x1188`), verifies its id string against the
roster id and snaps through the shared `position_snap_1207` writer (the same
one `back-command` uses). It queues no `teleport_request`/`teleport_accept`;
with more than one remote player the entry cannot be attributed and the
command replies `<name> is not in this world.` instead of guessing.

Every other line follows the original branch (plain chat, or the slash
dispatcher for `/`), so invalid `.tp` forms still reach the proxy's usage reply.
No server permission is granted; the client position is authoritative and is
sent as pose data.

Native: `tp_command.chat` (`Entry::Jmp` at `0x14003FB60`, opt-in with
`--native-mods`, 1602 only) replaces the whole chain - `hook`, `stub`,
`player-stub` and `player-data` - with one Rust handler
(`src/mods/tp_command.rs`). The displaced `je` is a relative branch the
continuation sled cannot replay, so every path returns `ACTION_SKIP` with its
exact target: `0x140041696` offline, `0x14003FB6D` for non-commands (registers
untouched: `rax = client`, `r15 = text`, `rdi = length`), and the chat epilogue
`0x140046DB7` after a teleport or a reply. The 2001 tables stay Python.

Build 2103 (`2026122103`) is supported through the per-build tables. The hook is
`0x140078982` (`test rdx,rdx; je`, original `48 85 D2 0F 84 5D 04 00 00`) in
chat-submit `0x1400788F0`; the coordinate stub is at `.reloc` tail
`0x143463A00`, calls the teleport routine `0x14007B640` and falls back to
`0x14007898B`. The player-name stub is `0x143021780` (data `0x1431A7890`) and
still forwards the one-name form to the server; it falls back to the coordinate
stub. Epilogue `0x140078DE8`, printer `0x14032BDB0`.

Native 2103: `tp_command.chat` (`Entry::Jmp` at `0x140078982`, `manifest/tp_command-2103.json`)
supersedes `hook`, `stub`, `player-stub` and `player-data`. The handler takes
`rax` = text, `rdx` = length and `rbx` = client, calls `0x14007B640` for the
three-token form and otherwise continues at `0x14007898B`; an empty line goes
to the epilogue. The 2103 coordinate stub stops after the third token, so a
fourth token is ignored exactly like the stub.

Build 2801 (`2026122801`): hook `0x14008A3A2` (`48 85 D2 0F 84 5D 04 00 00`,
patch `E9 19 BB 80 03 90 90 90 90 90`, resume `0x14008A3AB`, epilogue
`0x14008A808`) in chat-submit `0x14008A310` (frame `0x698`); stub `0x143D3B800`
(`reloc_tail` + 0, 236 bytes), player-stub `0x143895EC0` (`rdata_tp_player_stub`
+ 0, 174 bytes), player-data `0x143A18FD0` (`rdata_tp_player_data` + 0, 41
bytes; that cave family shrank `0x130 -> 0x30`). Teleport routine `0x14008D080`,
printer `0x1403C5F60`, max-health getter `0x1401084A0`. Client fields: position
`0x1BC50`, previous `0x1BC5C`, velocity `0x1BC68`, health `0x1BCAC`, dead
`0x1BD14`, realm kind `0x40D0`, realm key ptr/len `0x40E0`/`0x40E8`, fly
capability/toggle `0x1C299`/`0x1C29A`; DeathOrigin position `0x100B8`, realm
len/ptr `0x10090`/`0x10098`. The 2801 chat function keeps the client in `rbx`
(2301: `[rsp+0x70]`); the native `tp_command.chat` uses slot
`PEBBLE_TP_COMMAND_CLIENT_SLOT = 0x28` (`JmpContext::rbx`).

## `god-mode` - `.godmode`/`.god` damage immunity and `.heal`

Version 0.4.0, 3 patches sharing one 412-byte stub at `0x142B8E910` in the
`.reloc` mapped zero tail.

| patch | location | original | replacement |
|---|---|---|---|
| `stub` | `0x142B8E910` | 412 zero bytes | 412-byte stub |
| `chat-hook` | `0x14003FB6D` | `48 85 FF 74 0A` | `E9 9E ED B4 02` |
| `damage-hook` | `0x1402A2BD0` | `41 57 41 56 41 55` | `E9 77 BE 8E 02 90` |

The chat hook is the connected plain-chat path (`test rdi,rdi; je ...`) after
`tp-command`'s hook. The stub matches `.godmode`, `/godmode`, `.god`, `/god`,
`.heal` and `/heal` case-insensitively and tolerates trailing spaces or words.
`.godmode`/`.god` toggles the flag byte at `stub+0x19B` and prints
`God mode enabled.` / `God mode disabled.` through the local chat printer
`0x1402C37B0`; `.heal` calls the max-health routine `0x1400CF400`, writes the
result to `client+0x145A4` and prints `Healed.`. Both lines are consumed locally.

The damage hook jumps to `stub+0x13C` from the local damage/death function
`0x1402A2BD0`. If the flag is set, or the realm discriminant `client+0x8570`
is 1 (Hall), the stub returns immediately, skipping health loss, knockback,
hurt cooldown and death. Otherwise it replays the three overwritten pushes and
resumes at `0x1402A2BD6`. The Hall exemption applies even when the flag is off.

Native: `god_mode.chat` (`Entry::Jmp` at `0x14003FB6D`, opt-in with
`--native-mods`)
replaces `chat-hook`: the handler parses the line, toggles the flag, runs
`.heal` through the max-health routine and the printer, and selects its
continuation (call site, next hook or epilogue) itself. `god_mode.damage`
replaces `damage-hook` when requested. The `stub` patch stays in both cases -
it writes the flag byte `0x142B8EAAB` that both hooks read, and the launcher
only makes that page writable because of it.

Build 2001 (`2026122001`) is supported through the per-build table. The chat
hook is the plain-chat path entry `0x140079466` (`lea rax,[rsp+0x190]`,
continuation `0x14007946E`) in the chat-submit function `0x140079310`; there
`rsi`/`rdi` hold the trimmed text/length and `rbx` the client. The damage hook
is `0x140300760` (prologue `41 57 41 56 41 55`, resume `0x140300766`) in the
player damage/death function (the mob damage core is `0x140AC82F0`). 2001
fields: health `0x19DF0`, realm discriminant `0x6DC0`; max-health getter
`0x1400E96C0`, printer `0x1403243D0`, epilogue `0x140079808`. The stub lives in
the `.reloc` mapped tail at `0x1433F6910` (`+0x110`), flag at `+0x19B`, damage
entry at `+0x13C`.

Build 2103 (`2026122103`): the chat hook is `0x140078A46`
(`lea rax,[rsp+0x190]`, continuation `0x140078A4E` - the declined-dot mark hook
starts exactly there, so the 8 displaced bytes stay owned by this hook), the
damage hook is `0x1403079B0` (prologue `41 57 41 56 41 55`, resume
`0x1403079B6`). 2103 fields: health `0x19D90`, realm discriminant `0x6D00`;
max-health getter `0x1400E94F0`, printer `0x14032BDB0`, epilogue
`0x140078DE8`. The stub lives in the `.reloc` mapped tail at `0x143463B10`
(`+0x110`), flag `+0x19B`, damage entry `+0x13C`.

Native 2103 (`manifest/god_mode-2103.json` and `god_mode_chat-2103.json`):
`god_mode.damage` replaces `damage-hook` (`Entry::Function` at `0x1403079B0`,
realm `client+0x6D00`) and `god_mode.chat` replaces `chat-hook`
(`Entry::Jmp` at `0x140078A46`, resume `0x140078A4E`; ordinary chat replays the
displaced `lea rax,[rsp+0x190]`, a consumed command skips to `0x140078DE8`).
The `stub` patch stays - it owns the flag byte `0x143463CAB` and the
`local-row-godmode/god/heal` rows the native hooks do not replace.

Build 2801 (`2026122801`): stub `0x142DCD850` (`text_padding` `0x142DCD4D0` +
`0x380`, 417 bytes = `0x1A1`, flag at `+0x19B` = `0x142DCD9EB`, written by VA
in memory mode: the stub lies in the mapped zero tail of `.text`); chat-hook
`0x14008A466` (`48 8D 84 24 A0 01 00 00`, `lea rax,[rsp+0x1a0]`, patch
`E9 E5 33 D4 02 90 90 90 90`, resume `0x14008A46E`, store `[rsp+0x420]`,
epilogue `0x14008A808`); damage-hook `0x1403AA330` (`41 57 41 56 41 55`,
patch `E9 57 36 A2 02 90`, resume `0x1403AA336`, frame `0x2D8`); local rows
`0x14372DE5C` / `0x14372DE6C` / `0x14372DE7C` (`rdata_padding`
+0/+0x10/+0x20). Fields: health `0x1BCAC`, realm kind `0x40D0`, dead
`0x1BD14`, position `0x1BC50`; max-health getter `0x1401084A0`, printer
`0x1403C5F60`. Native `god_mode.damage` / `god_mode.chat` use client slot
`0x28` for the chat hook.

## `back-command` - `.back` and `.kill`

Version 0.1.0, 3 patches: a stub in the zero `.rdata` padding at
`0x1427B5278`, its message/slot block at `0x1427B58E0`, and a hook on the
chat-formatter call `0x14003FB82` (`E8 19 B6 6D 00` -> `E9 ...`), the tail of
the connected chat chain after `summon-1602`.

- `.back` / `/back` reads the client's own DeathOrigin at `client+0x13E40`
  (eyes position `+0x0`, realm length `+0x10`, realm pointer `+0x18`, no-death
  tag `-2`) and, if the recorded realm matches the current one
  (`client+0x1CC0` tag, key `+0x1CD8`/`+0x1CE0`), snaps position, previous
  position and velocity to the death point (+0.5 y).
- `.kill` / `/kill` jumps into the local damage/death function at
  `0x1402A2BD6` (past god-mode's entry hook) with lethal damage and the
  `void` death cause, clearing the hurt cooldown and creative-fly guards for
  the one call and restoring the fly flags afterwards. The normal death path
  then runs (death screen, `died` frame, grave), which also gives `/back` its
  death point.

Native: `back_command.chat` (`Entry::Call` at `0x14003FB82`, opt-in with
`--native-mods`, 1602 only) replaces `stub`, `data` and `chat-hook` with one
Rust handler (`src/mods/back_command.rs`). Non-commands tail-jump to the
formatter; a handled line returns to `0x14003FB87` with `rdx = 0`, so the
resumed `test rdx,rdx; je` takes the chat epilogue the stub jumped to. The
`.kill` call builds the stub's exact frame (three entry pushes, cleanup
address at `[rsp+0x18]`, cause length/index at `[rsp+0x20]`/`[rsp+0x28]`) on a
16-aligned stack, so the damage function's `movaps` spills stay aligned.

Build 2103 (`2026122103`): hook `0x14007899F`
(`test al,al; jne`, original `84 C0 0F 85 41 04 00 00`, resume `0x1400789A7`)
in chat-submit `0x1400788F0`; stub `0x14313FD33`, data `0x1430216C0`; damage
resume `0x1403079B6`; printer `0x14032BDB0`; epilogue `0x140078DE8`; shared
handler router `0x143463D98`. Client fields: DeathOrigin `0x195E8`
(realm `0x195F8`/`0x19600`), current realm `0xE780`/`0xE7A0`/`0xE7A8`,
position `0x19D3C`, previous `0x19D48`, velocity `0x19D54`, health `0x19D90`,
hurt cooldown `0x19D98`, dead `0x19DF8`, fly `0x1A389`/`0x1A38A`. The `void`
death cause is still index 31 (`&str` table `0x142786F28`, string
`0x142786ED5`).

Native 2103: `back_command.chat` (`Entry::Jmp` at `0x14007899F`,
`manifest/back_command-2103.json`) supersedes only `chat-hook`. The handler
reads the client from `[rsp+0x70]` and the line from `rsi`/`rdi`, runs the same
`.back`/`.kill` logic on the 2103 layout and skips to `0x140078DE8` (handled) or
`0x1400789A7` (fall-through), replaying the displaced `test al,al; jne` in the
chosen target. The `.kill` frame writes the damage arguments at
`[rsp+0x40]`/`[rsp+0x48]`, where the 2103 damage function reads them (the 1602
frame used `0x20`/`0x28`). The stub, its data and the `local-row-back/kill` rows
stay Python.

Build 2801 (`2026122801`): chat-hook `0x14008A3BF` (`84 C0 0F 85 41 04 00 00`,
patch `E9 AF A1 92 03 90 90 90 90`, resume `0x14008A3C7`, epilogue
`0x14008A808`); stub `0x1439B4573` (`rdata_back_stub` + 0, 707 bytes), data
`0x143895E00` (`rdata_back_data` + 0, 182 bytes); local rows `0x14372DE8C` /
`0x14372DE9C`; damage entry `0x1403AA330` (resume `0x1403AA336`); shared
handler router `0x143D05E64`; printer `0x1403C5F60`. Fields: DeathOrigin
position `0x100B8`, realm len/ptr `0x10090`/`0x10098`, third word `0x100A0`;
current realm `0xFD00`/`0xFD20`/`0xFD28`; position `0x1BC50`, previous
`0x1BC5C`, velocity `0x1BC68`, health `0x1BCAC`, hurt cooldown `0x1BCB4`,
dead `0x1BD14`, fly capability/toggle `0x1C299`/`0x1C29A`, realm kind
`0x40D0`. Native `back_command.chat` at `0x14008A3BF` uses client slot
`0x28` (`JmpContext::rbx`).

## `no-splash` - hide the native "Loading Pebble…" startup window

Version 0.1.0, 1 patch, no stub:

| patch | VA | original | replacement |
|---|---|---|---|
| `hide-splash-window` | `0x140600D86` | `41 B9 01 02 80 90` | `41 B9 01 02 80 80` |

The client's first window is not the winit window: a dedicated thread runs
`0x140600C60`, which creates a 320x90 centered topmost `STATIC` window titled
`Loading Pebble…` (`CreateWindowExW(0x88, "STATIC", L"Loading Pebble…",
0x90800201, ...)`) and then pumps its own message loop. The style
`0x90800201` is `WS_POPUP | WS_VISIBLE | WS_DISABLED | SS_CENTER |
SS_CENTERIMAGE`; the patch changes the standalone `mov r9d, imm32` immediate to
`0x80800201`, clearing only `WS_VISIBLE`. The window is still created, the
thread still publishes its id, the loop still runs, and the join-handle drop
`0x140C0A2E0` still ends it with `PostThreadMessageW(thread id, WM_QUIT, 0, 0)`
followed by the thread's own `DestroyWindow` - the splash is simply never
shown. The main window is not parented or owned by it (`hWndParent = hMenu =
0`), it hosts no event loop or GPU surface, and `startup.txt` ("first frame
shown") is written by the game's own startup path, so startup timing is
unchanged.

Build 2001 (`2026122001`) is supported through the per-build table as well.
The splash is now a 480x150 cancellable startup dialog created by
`0x14098F450`: `mov r9d, 0x90800000` (`WS_POPUP | WS_VISIBLE | WS_BORDER`) at
`0x14098F526`, patched to `0x80800000` (`41 B9 00 00 80 90` ->
`41 B9 00 00 80 80`). The window is still the top-level `STATIC` window
(`CreateWindowExW(0x88, "STATIC", NULL, ...)`), and the only `ShowWindow` in
that function targets the "Keep waiting" child, so clearing `WS_VISIBLE` at
creation still hides the splash. The original instruction is unique in the
2001 image.

Build 2103 (`2026122103`): the 2001-style startup dialog again, `mov r9d,
0x90800000` at `0x140D84B06`, patched to `0x80800000` (`41 B9 00 00 80 90` ->
`41 B9 00 00 80 80`). The 0x60 bytes around the instruction are byte-identical
to the 2001 site (only the call targets differ), and the original is unique in
the 2103 image. The patch is exactly 6 bytes over a 6-byte original.

Build 2801 (`2026122801`): `hide-splash-window` at `0x141E412D6`, original
`41 B9 00 00 80 90`, replacement `41 B9 00 00 80 80` (function
`0x141E41200..0x141E419C3`; `CreateWindowExW(0x88, ..., 0x90800000, ...)`,
`docs/builds/2801/pins-unlock.md`).

## `slash-prefix` - `/` as the custom-command prefix

Version 0.6.7, 17 patches. The main 411-byte stub is in `.xdata` padding at
`0x142B5E640`; the other stubs are in `.idata` (`0x142B6525C`, `0x142B65359`),
`.rsrc` (`0x142B75580`) and the `.reloc` mapped zero tail (`0x142B8EB00`,
`0x142B8EB98`, `0x142B8EC27`, `0x142B8EC60`). Section virtual sizes are raised to raw sizes and
the code sections are marked executable. The hook at `0x14003FB58` replaces
`mov rdi,[rsp+0x680]`; the main stub starts with that displaced load and
rewrites the line before the dot-command hooks (tp, god-mode, speed when loaded) run.

The `//` WorldEdit routing is a launch mode, selected by
`--worldedit-routing <auto|local|server>` (`auto` follows the preset:
`--local` -> local, `--proxy` or any non-emulator server -> server). In
`local` mode the stub shifts `//x` to `/x` and the `.rsrc` helper rewrites the
four WorldEdit forms to dot commands. In `server` mode the same 16 patches are
applied but two stubs differ: the main stub's shift block becomes
`mov rax,[rsp+0x70]; jmp 0x14003FB60` (the text and length are untouched), and
the WorldEdit router becomes an inert `mov rcx,[rsp+0x70]; jmp 0x1400416AE`
(replay + resume). The `.rsrc` helper is therefore unreachable in server mode
and `//pos1` reaches the server's own WorldEdit verbatim.

Three of these patches are superseded when the corresponding native hook is
selected (`--native-mods slash_prefix.router,slash_prefix.tick`):
`slash-we-replace` and `slash-we-replace-hook` by `slash_prefix.router`, and
`tick-hook` by `slash_prefix.tick`. The WorldEdit router native handler has no
launch-mode variant, so it is only selected in local routing; in server mode
the Python inert router must stay. `spawn-helper` is still written (the chat
stub jumps into it), so the tick handler shares its data at fixed VAs and the
section-padding patches are all still required.

Build 2103 has its own entries (`manifest/slash_prefix-2103.json` in the native
mod): `slash_prefix.router` at `0x14007898B` (`48 89 C6 48 89 D7`, resume
`0x140078991`, chat path `0x140078A46`) and `slash_prefix.tick` at
`0x1403434EF` (`49 8B 8F F0 D6 00 00`, resume `0x1403434F6`). The 2103 helper is
one instruction stream split over eight caves, and the tick is its tail:
selecting the tick hook supersedes `tick-hook` plus `spawn-helper-4` through
`spawn-helper-7`, the pieces placed after the tick entry, so those cave slots
(`.idata +0xC0`, `.pdata +0xC6`, `.rsrc +0x5F`, `.text +0x00`) stay free. The
rest of the helper (dispatch, `/hub`, `/hall`, `/fly`, `/spawn`, the arm and the
in-Hub guard) is still needed by the chat stub, so `spawn-helper-0..3`, the data
block (`spawn-helper-8`) and every page-permission patch stay. The snap's arm
counter and Hub flag still live in the helper data block because the arm and
the guard are chat-path code. On 2103 the guard forwards `/hub`/`.hub` (and
`/edit`/`.edit`) without arming while already in OUR Hub, so the server owns the
reply (read-only reload from `/edit`, `Already in the Hub.` otherwise) and the
player keeps their position.

| patch | location | original | replacement |
|---|---|---|---|
| `map-xdata-padding` | file offset `0x230` | `40 B6 1B 00` (`0x1BB640`) | `00 B8 1B 00` (`0x1BB800`) |
| `xdata-executable` | file offset `0x24C` | `40 00 00 40` | `40 00 00 60` (`\|= 0x20000000`) |
| `stub` | `0x142B5E640` | 411 zero bytes | 411-byte main stub |
| `map-idata-padding` | file offset `0x280` | `5C 52 00 00` (`0x525C`) | `00 54 00 00` (`0x5400`) |
| `idata-executable` | file offset `0x29C` | `40 00 00 40` | `40 00 00 60` |
| `spawn-stub` | `0x142B6525C` | 253 zero bytes | `/spawn` stub |
| `gold-stub` | `0x142B65359` | 100 zero bytes | `/gold` stub |
| `map-rsrc-padding` | file offset `0x2D0` | `80 E5 00 00` (`0xE580`) | `00 E6 00 00` (`0xE600`) |
| `rsrc-executable` | file offset `0x2EC` | `40 00 00 40` | `40 00 00 60` |
| `worldedit-stub` | `0x142B75580` | 127 zero bytes | `//pos1` `//pos2` `//set` `//undo` rewrite |
| `slash-we-replace` | `0x142B8EB98` | 143 zero bytes | `//replace` `//copy` `//paste` router stub |
| `slash-we-replace-hook` | `0x1400416A9` | `48 8B 4C 24 70` | `E9 <rel32 to 0x142B8EB98>` |
| `hub-trampoline` | `0x142B8EC27` | 42 zero bytes | `.hub` diversion into the in-Hub guard |
| `clear-stub` | `0x142B8EB00` | 152 zero bytes | `/clearchat`, `/cc`, `/cls` helper |
| `spawn-helper` | `0x142B8EC60` | 928 zero bytes | `/setspawn`, `/spawnpoint`, `/hub`, `/spawn` wrapper, `/fly`, tick snap |
| `tick-hook` | `0x1402D92B9` | `48 8D 8C 24 90 02 00 00` | `E9 C2 5B 8B 02 90 90 90` |
| `hook` | `0x14003FB58` | `48 8B BC 24 80 06 00 00` | `E9 E3 EA B1 02 90 90 90` |

Anchors and client fields used by the stubs:

| anchor / field | value |
|---|---|
| `HOOK` | `0x14003FB58` |
| `CONTINUE` (tp hook) | `0x14003FB60` |
| `TICK_HOOK` / `TICK_RESUME` | `0x1402D92B9` / `0x1402D92C1` |
| `DISPATCHER` | `0x14006CF30` |
| `MODE_APPLY` | `0x14031E5D0` |
| `PRINTER` | `0x1402C37B0` |
| `EPILOGUE` | `0x140046DB7` |
| `/clearchat` string | `0x1425119E8` |
| fly capability / toggle | `client+0x14DF5` / `client+0x1460B` |
| coins | `client+0x12F68` |
| spawn (canonical) | `client+0x1474C` (z `0x14754`) |
| spawn (respawn copy) | `client+0x14404` (z `0x1440C`) |
| Hall spawn / pending snap | `helper+0x300` / `helper+0x310` |
| realm discriminant | `client+0x8570` |
| spectator flag | `client+0xB551` |

Behaviour:

- `/foo ...` becomes `.foo ...` and continues through the normal dot chain
  (`.tp`, `.godmode`/`.god`, `.heal`, `.speed`, proxy dot commands). For
  example `/d <item>` becomes `.d <item>`.
- `//foo ...` in **local routing** has one leading `/` stripped in place, so
  the stock slash dispatcher receives `/foo ...`. `//pos1`, `//pos2`,
  `//set <block>` and `//undo [count]` are rewritten to `.pos1`, `.pos2`,
  `.set <block>` and `.undo [count]` by the `.rsrc` stub so the local server's
  WorldEdit dot commands run; other `//` commands stay vanilla.
  `//replace <from> <to>` is routed to `.replace <from> <to>` by the separate
  `.reloc` tail stub, which hooks the stock slash-dispatch entry
  `0x1400416A9` (`mov rcx,[rsp+0x70]`): at that point a leading `/` can only
  come from the `//` shift, so the stub matches the exact token `replace`
  (case-insensitive, followed by space/tab/end of line), rewrites the first
  byte to `.` and jumps back to the plain-chat path `0x14003FB7C`; anything
  else re-executes the displaced load and resumes at `0x1400416AE`.
- In **server routing** (`--proxy`, official server, or any non-emulator
  server) every `//...` line is left completely untouched - no shift, no dot
  rewrite, no replace router - so the stock client sends `//pos1` and friends
  verbatim to the server's own WorldEdit. Single-slash `/foo` -> `.foo` and
  all the direct commands below still apply.
- `/c` and `/s` (exactly) switch the local game mode by calling `0x14031E5D0`
  with creative or survival and clearing the spectator flag `client+0xB551`.
  `/s <mob ...>` still becomes `.s <mob ...>`.
- `/fly` checks the fly capability `client+0x14DF5`: when set it toggles
  `client+0x1460B` and prints `Flying.` / `Landed.`; otherwise it prints
  `You can't fly here.`. The line is consumed either way (the stock `/fly`
  command is gone in 1602).
- `/clearchat` is left to the stock handler. `/cc` and `/cls` call the stock
  slash dispatcher with `/clearchat` directly.
- `/gold <n>` parses a decimal amount, writes it to `client+0x12F68` and prints
  `Gold set.`.
- `/spawn` resets position/previous position/velocity and clears the
  `0x348`-byte state block at `client+0x80` from the canonical spawn
  (`0x1474C`/`0x14754`), or from the Hall spawn when `client+0x8570 == 1`, then
  prints `Respawned.`.
- `/setspawn` and `/spawnpoint` copy the current position to the canonical
  spawn (`0x1474C`), the respawn copy (`0x14404`) and the Hall spawn in the
  helper (`helper+0x300`), then continue as `.setspawn` / `.spawnpoint` so the
  local server persists it and prints the confirmation.
- `/hub` arms the pending word at `helper+0x310` with a bounded tick count
  (`ARM_TICKS`, 600) and becomes `.hub`; the proxy maps `.hub` to the normal
  Hall join (the local server also handles it). The tick hook runs right after
  the speed stat store: while the pending word is set and the realm is Hall it
  drains one tick from the counter, then - if the position differs from the
  Hall spawn - snaps position/previous position to the Hall spawn, zeroes
  velocity, clears the counter and restores the `/hub` facing once (yaw
  `+pi/2` at `0x14574`, pitch `0` at `0x14578`). The client's native Hall
  spawn faces `-pi/2` (`0x1f7b780`: spawn `67.5, 65, 64.5`, yaw
  `-1.5707964`), so `/hub` deliberately turns the player 180 degrees around to
  `+pi/2` - the value the old every-tick helper wrote and the user expects.
  Because the snap clears the
  counter, that facing write happens exactly once per armed snap and never on
  the following ticks (the old every-tick write was the movement freeze), and
  the bounded counter means a stale arm expires instead of pinning the player.
  Typing `/hub` (or a bare `.hub`, diverted by the 42-byte trampoline at
  `0x142B8EC27`) while already in OUR Hub is swallowed with an
  `Already in the Hub.` notice: no join frame, no reload, no snap and no facing
  change. A flag byte at `helper+0x312` tracks the realm (0 outside the Hall,
  1 OUR Hub, 2 after `/hall`); the tick maintains it, so a portal entry counts
  as OUR Hub while `/hall` still joins the real Hall.
- `/summon ...` is rewritten to `.s ...`, which `summon-1602` handles for
  known 1602 mob names/ids; `.s item ...` still falls through as plain chat to
  the proxy's summon-item mirror.
- Remaining commands are generic rewrites for the proxy/local server, e.g.
  `/home` -> `.home`, `/join` -> `.join`, `/time`, `/day`, `/day-on`,
  `/day-off`, `/night`, `/tpa`, `/tpaccept`, `/tpdeny`.

The Hall spawn default is `70.7053, 65.0, 64.4698`. `load_hall_spawn()` reads
`_re/state/hall/spawn.json` when available and bakes the coordinates into the
helper at `helper+0x300`.

**Build 2801** (`BUILDS["2801"]`, `_H2801` in `slash_prefix_1207.py`, full rows
in `docs/builds/2801/pins-slash.md`): the 2301 chat chain moved as one block by
`+0x114A0` (`chat-submit 0x140078E70 -> 0x14008A310`); routing function
`0x140049BB0..0x1400540D4 -> 0x140056BE0..0x1400655C8`; dispatcher
`0x1403FF380 -> 0x1404B0020`; printer `0x14032B0A0 -> 0x1403C5F60`; epilogue
`0x140079368 -> 0x14008A808`; mode apply `0x14038DE80 -> 0x140434600`;
`/clearchat` string `0x1426F2339 -> 0x142EA29D9`.

| anchor | 2801 VA | note |
|---|---:|---|
| `HOOK` / `RESUME` | `0x14008A38D` / `0x14008A392` | `e8 0e 1d a8 01` (`call 0x141B0C0A0`) |
| `REPLACE_HOOK` / `REPLACE_RESUME` | `0x14008A3AB` / `0x14008A3B1` | `48 89 C6 48 89 D7` |
| `CHAT_PATH` | `0x14008A466` | `48 8D 84 24 A0 01 00 00` (`lea rax,[rsp+0x1a0]`, 2301 `+0x190`) |
| `DECLINE_MARK_HOOK` / resume | `0x14008A46E` / `0x14008A476` | `48 89 84 24 20 04 00 00` |
| `EPILOGUE` | `0x14008A808` | 2301 `0x140079368` |
| `DISPATCHER` / `DISPATCH_REPLAY` | `0x1404B0020` / `0x1404B0026` | call at `0x14008A3BA` |
| `ROUTE_HOOK` / `ROUTE_COMMAND` / `ROUTE_CHAT` | `0x14005A964` / `0x14005A96F` / `0x14005ABE1` | `41 80 3C 24 2F 0F 85 72 02 00 00`; text pointer in `r12` (2301 `r14`); `ROUTE_COMMAND = hook + 0xB` |
| `DECLINE_CALL_HOOK` | `0x14005A978` | `e8 93 f9 02 00` (`call 0x14008A310`) |
| `SEND_HOOK` / `SEND_RESUME` | `0x14005F3C9` / `0x14005F3D0` | `80 BF 98 E3 00 00 00` (`cmp byte [rdi+0xe398],0`) |
| `DECLINE_CLEANUP` / `SEND_CLEANUP` | `0x14005F673` | |
| `TICK_HOOK` / `TICK_RESUME` | `0x1403E629D` / `0x1403E62A4` | sim tick `0x1403D5970..0x140413049` |
| local scan / miss router / local table / shared router / helper data | `0x143ACD9D0` / `0x143ACDA44` / `0x14372DE5C` / `0x143D05E64` / `0x14372DECC` | `pdata_padding` +0x70 / +0xE4, `rdata_padding`, `xdata_padding` +0x80, `rdata_padding` +0x70 |

Client fields: realm `0x40D0`, realm key ptr/len `0x40E0`/`0x40E8`, position
`0x1BC50`, previous `0x1BC5C`, velocity `0x1BC68`, yaw `0x1BC74`, pitch
`0x1BC78`, spawn `0x1BD6C`/`0x1BD74`, respawn `0x1BB1C`/`0x1BB24`, coins
`0x19B50`, fly cap/toggle `0x1C299`/`0x1C29A`, flying byte `0x1BD13`, packer
`0x140299EA0`, variant `0x7A`; chat-channels latch `0xE398`, pose-motion latch
`0xE1C2`.

Deliberate differences from the 2301 stub:

1. The routing stub is `0x13` bytes (`mov al,[r12]`, `41 8A 04 24`) instead of
   `0x12`: on 2801 the text pointer travels in `r12` (2301 `r14`) and the length
   in `rbx` (2301 `r15`), and the `cmp` is one byte longer, so
   `ROUTE_COMMAND = hook + 0xB`. Helper piece 1 therefore starts at
   `xdata_padding + 0xAD` (`0x143D05E91`).
2. The decline-mark stub uses the 2801 chat-submit frame slots `[rsp+0x1a0]` /
   `[rsp+0x1a8]` and replays the 2801 displaced store `[rsp+0x420]` (2301
   `[rsp+0x190]` / `[rsp+0x198]` / `[rsp+0x3c0]`); the decline-call stub restores
   the length into `rbx` (2301 `r15`) - `_H2801["DECLINE_TEXT_SLOT"]`,
   `["DECLINE_LEN_SLOT"]`, `["DECLINE_LEN_REGISTER"]`
   (`docs/builds/2801/verification.md`).

Sections whose stubs are written by VA in memory mode (`mapped`): the main stub
(0x7E bytes at `0x143D05DE4`) reaches past the `0x1C` file-backed bytes of
`.xdata` into the mapped page tail; the local-command scan in `.pdata`
(`0x143ACD9D0`, `0x30` file-backed bytes) and `spawn-helper-4` in `.data`
(`0x142E687C0`, `0x90` file-backed bytes) do the same. `build_pbmod` marks them
`mapped: True`; `pbmod._patch_offset` reports `virtual_tail`. Other 2801 cave
sites: stub `0x143D05DE4`, spawn-stub `0x143D0C2FC`, gold-stub `0x143D0C35C`,
chat-route-stub `0x143D05E7E`, decline-mark-stub `0x143D3B61C`,
decline-call-stub `0x143D3B654`, dispatch-decline-stub `0x143D0D1D0`,
worldedit-stub `0x143D1C580`, slash-we-replace `0x143D3BB38`, hub-trampoline
`0x143D3BBAA`, clear-stub `0x143D3BAB0`, spawn-helper-0..10 as listed in
`docs/builds/2801/pins-slash.md`. Native `slash_prefix.router` is at
`0x14008A3AB`, `slash_prefix.tick` at `0x1403E629D`
(`docs/builds/2801/native-hooks-slash.md`).

## `tpa-unlocker` - Magic Mirror gates for `/tpa`, `/visit`, `/home`, friends panel

Version 1.2.0, 6 patches, no stub. The mirror capability is `client+0x8568`
and the home mirror state is `client+0x8570`. The `/visit` dispatcher gate
`0x14006D8EF` is already NOPed by `creative-unlocker`, so it is deliberately
not repeated here.

| patch | VA | original | replacement |
|---|---|---|---|
| `tpa-mirror-gate` | `0x1400E655E` | `74 0A` | `90 90` |
| `tpa-send-helper-mirror-gate` | `0x1400E6A72` | `75 18` | `EB 18` |
| `visit-helper-mirror-gate` | `0x1400E6C1D` | `80 B9 68 85 00 00 01 75 22` | 9 x `90` |
| `home-mirror-gate` | `0x14006E1F7` | `74 19` | `EB 19` |
| `friends-panel-mirror-flag` | `0x14036DDAE` | `0F B6 AE 68 85 00 00` | `BD 01 00 00 00 90 90` |
| `friends-panel-mirror-gate` | `0x1403717CB` | `80 B9 68 85 00 00 00` | `80 B9 68 85 00 00 FF` |

The 1207 `/tpa` offline-branch gate is merged in 1602: the handler
`0x1400E6540` has a single mirror compare (`0x1400E6557` / branch
`0x1400E655E`), so one NOP covers both old anchors. The send helper is
`0x1400E6A40`, the `/visit` helper `0x1400E6C10`. These gates only bypass local
item/capability checks; the request is still sent to the server as
`teleport_request` and the target still accepts with `/tpaccept`. `/tpaccept`
itself has no mirror gate.

Build 2001 (`2026122001`): mirror capability `client+0x6DB8`, home mirror
state `client+0x6DC0`.

| patch | VA | original | replacement |
|---|---|---|---|
| `tpa-mirror-gate` | `0x14010447E` | `74 0A` | `90 90` |
| `tpa-send-helper-mirror-gate` | `0x140104992` | `75 18` | `EB 18` |
| `visit-helper-mirror-gate` | `0x140104B3D` | `80 B9 B8 6D 00 00 01 75 22` | 9 x `90` |
| `home-mirror-gate` | `0x1403F7FEB` | `74 18` | `EB 18` |
| `friends-panel-mirror-flag` | `0x140405C9A` | `44 0F B6 B8 B8 6D 00 00` | `41 BF 01 00 00 00 90 90` |
| `friends-panel-mirror-gate` | `0x1404090EB` | `80 B8 B8 6D 00 00 00` | `80 B8 B8 6D 00 00 FF` |

The three capability reads at `0x140104477`, `0x14010498B` and `0x140104B3D`
are the only `[reg+0x6DB8]` byte compares in the image, in the same order and
function shape as the 1602 trio; the friends-panel pair are the only
`movzx`/`cmp` readers left. The `/visit` dispatcher gate is `0x1403F710D`.

Build 2103 (`2026122103`): mirror capability `client+0x6CF8`, home mirror
state `client+0x6D00`.

| patch | VA | original | replacement |
|---|---|---|---|
| `tpa-mirror-gate` | `0x140104F3E` | `74 0A` | `90 90` |
| `tpa-send-helper-mirror-gate` | `0x140105452` | `75 18` | `EB 18` |
| `visit-helper-mirror-gate` | `0x1401055FD` | `80 B9 F8 6C 00 00 01 75 22` | 9 x `90` |
| `home-mirror-gate` | `0x140401D4B` | `74 18` | `EB 18` |
| `friends-panel-mirror-flag` | `0x14040F92C` | `44 0F B6 B8 F8 6C 00 00` | `41 BF 01 00 00 00 90 90` |
| `friends-panel-mirror-gate` | `0x140412ECB` | `80 B8 F8 6C 00 00 00` | `80 B8 F8 6C 00 00 FF` |

The `/visit` helper gate at `0x1401055FD`, the friends-panel `movzx` at
`0x14040F92C` and the friends-panel `cmp` at `0x140412ECB` are each the unique
`[reg+0x6CF8]` reader of their shape in the 2103 image, in the same function
shape as the 2001 trio. The `/visit` dispatcher gate is `0x140400E6D` in the
creative-unlocker table.

Build 2801 (`2026122801`): mirror capability `client+0x40C8`, home mirror state
`client+0x40D0`.

| patch | VA | original | replacement |
|---|---|---|---|
| `tpa-mirror-gate` | `0x140133EFE` | `74 0A` | `90 90` |
| `tpa-send-helper-mirror-gate` | `0x140134412` | `75 18` | `EB 18` |
| `visit-helper-mirror-gate` | `0x1401345BD` | `80 B9 C8 40 00 00 01 75 22` | 9 x `90` |
| `home-mirror-gate` | `0x1404B1FA5` | `74 18` | `EB 18` |
| `friends-panel-mirror-flag` | `0x1404C0F19` | `0F B6 B8 C8 40 00 00` | `BF 01 00 00 00 90 90` |
| `friends-panel-mirror-gate` | `0x1404C385B` | `80 B8 C8 40 00 00 00` | `80 B8 C8 40 00 00 FF` |

## `pose-motion` - always emit `pose_motion`

Version 0.1.0, 1 patch:

| patch | VA | original | replacement |
|---|---|---|---|
| `pose-motion-branch` | `0x1403B786D` | `75 0E` | `90 90` |

The pose builder `0x1403B7830` reads the latch `client+0xB94A` (set by the
`PBMOTN` v4 pong handler) and otherwise skips the motion packer `0x1403B74D0`,
emitting bare `pose` (variant `0x4C`). NOPing the branch always packs the
motion u64, whose bits 16..23 carry the signed head pitch, and emits
`pose_motion` (variant `0x4D`). It uses no cave bytes and is harmless when the
latch is already set.

Build 2001: the pose/motion branch is `0x1403F6144` (`74 2A`, `je
0x1403F6170`). The latch is `client+0xC68A` (written by the `PBMOTN` v4 handler
at `0x1403DF737`); the motion path calls the packer `0x140226340` and uses
variant `0x60`, the bare path uses `0x5F`.

Build 2103 (`2026122103`): the branch is `0x1403FFEA4` (`74 2A`, `je
0x1403FFED0`) in the pose builder `0x1403FFC50`. The latch is `client+0xC69A`;
the motion path calls the packer `0x14022C260` and uses variant `0x60`, the
bare path uses `0x5F`. Still redundant with a server that answers the `PBMOTN`
record, so the mod keeps the same status.

Build 2801 (`2026122801`): `pose-motion-branch` at `0x1404AFE14` (`74 2A` ->
`90 90`) in pose builder `0x1404AFBC0..0x1404AFF60`; latch `client+0xE1C2`
(2301 `0x10FD2`), packer `0x140299EA0`, variant `0x7A`
(`docs/builds/2801/pins-slash.md`).

## `chat-channels` - channel-aware chat send

Version 0.1.0, 1 patch:

| patch | VA | original | replacement |
|---|---|---|---|
| `channel-chat-send-branch` | `0x140047CFD` | `0F 84 D2 02 00 00` | `90 90 90 90 90 90` |

The branch tests the per-process latch `client+0xB982`, which is set by the
`PBCHST` v4 pong handler (`0x1403417E5`). When clear, the client builds untagged
`chat` (message tag `0x37`); NOPing the branch forces the channel-aware path
(tag `0x39`) so the selected Global/World/Friends flags are sent. The 1602
client itself sends `PBCHST\0\x03`; a server replying `nonce + 1` sets the
latch, so this patch is redundant with the local server (kept as a fallback).
The local server routes global to everyone, world to the same realm and
friends-only to accepted friends. No cave bytes.

Build 2001: the latch is `client+0xC959` (written by the `PBCHST` v4 handler at
`0x1403E23C2`) and the branch is `0x14004FBBC` (`0F 84 2F 22 00 00`, `je
0x140051DF1`). When clear the client sends chat tag `0x49`; the fall-through
builds tag `0x4C` with the channel flags from `client+0x18A93`/`0x18A94`.

Build 2103: latch `client+0xC969` (`cmp byte [rdi+0xC969],0` at `0x14004F083`)
and branch `0x14004F08A` (`0F 84 51 22 00 00`, `je 0x1400512E1`). Same
fall-through channel-flag path as 2001.

Build 2801 (`2026122801`): `channel-chat-send-branch` at `0x14005F3D0`
(`0F 84 EC 34 00 00` -> 6 x `90`), latch `client+0xE398` (2301 `0x112A2`)
(`docs/builds/2801/pins-slash.md`).

## `styled-chat-format` - colored `Name >> Text` styled chat

Version 0.1.1, 4 patches. The 544-byte stub lives in the `.rdata` zero run at
`0x14262DF00`; the mod marks `.rdata` executable and combines with
`summon-1602` and the znw server-owned mods that share the `.rdata` zero run.

| patch | location | original | replacement |
|---|---|---|---|
| `stub` | `0x14262DF00` | 544 zero bytes | 544-byte stub |
| `hook` | `0x14031E4A6` | `49 8D 54 24 01` | `E9 55 FA 30 02` |
| `color-parse` | `0x140B90578` | `0F 84 B2 00 00 00` | 6 x `90` |
| `rdata-executable` | `.rdata` header + `0x24` | section characteristics | `\|= 0x20000000` |

The hook runs right after the styled-chat entry copy in the 1602 handler at
`0x14031E290` (resume `0x14031E4AB`). The stub finds the chat Vec at
`client+0x13848/+0x13850/+0x13858`, allocates new from-name and text strings
with `0x141777B10`, rewrites the entry to
`§eName §8>> §fText` for both own (`style: "gold"`, `entry+0x39 == 1`) and
other players (`style: "plain"`, `entry+0x39 == 0`), and to
`Name §8>> §fText` (plain from-name) for `style: "pebble"`
(`entry+0x39 == 2`), sets `entry+0x38 = 1`, and frees the old strings with
`0x141777B20`. The pebble style draws the from-name with a per-character
gradient that does not parse section-sign codes; prefixing it with `§e` would
render the literal `e` (previously `7`) in the gradient. The entry's look at
`+0x30/+0x34` is left intact for the head portrait. The color gate at
`0x140B90578` in draw routine `0x140B900B0` is NOPed so section-sign colors
render in styled chat text and names.

Build 2001 re-links the same code: hook `0x14038761B` (the 1602
`0x14031E490..0x14031E4D3` block is instruction-identical at
`0x140387605..0x140387648`), resume `0x140387620`, chat Vec
`0x19200/0x19208/0x19210`, alloc `0x141AA4420` / dealloc `0x141AA4430`
(the same jmp-thunk block, called as the deallocator at `0x14038768C`),
stub `0x14270FD60`, stub-extra `0x142710150`, gradient code `0x142FBC47F`.
The color gate is `0x140D8EF58` (`74 16`, a short `je`, so 2 x `90`) inside
the 2001 text-draw function `0x140D8EB80` (called by the style hook at
`0x140AE58F1`; 1602: `0x140B900B0` called at `0x1407F28E1`) - the same
`cmp byte [rsp+0x210],0` / `cmp r9d,0xa7` pair, and BN HLIL reads
`if (arg14 == 0 || r9_3 != 0xa7)`. The gradient style/color hooks are
`0x140AE58FB`/`0x1406A9718` (same original bytes, same resume blocks
`0x140AE5903`/`0x1406A97C5`); the `roundf` thunk is `0x1425E0CB0` (1602
`0x1422A2B28` -> IAT `0x142B619E0`; 2001 IAT `0x1433C8A18`); the 1.0f/255.0f
constants live in the style hook's padding. The gradient selector byte is
the last byte of the `.tls` padding (`0x1433CD1FF`, after hub-speed's
`0x1433CD010+0x1A1` stub): `.tls` is writable, so the selector works in both
memory and `--copy` mode.

The entry formatter is also available as a Rust native hook
(`styled_chat_format.format`, `--native-mods`): it hooks the 0xB8-byte entry
copy call at `0x14031E4A1` (resume `0x14031E4A6`), performs the copy and the
same String rewrite through the client allocator, and supersedes the `stub`,
`stub-extra` and `hook` patches. The two gradient hooks are mid-function `jmp`
sites and stay in Python.

**Build 2103** (`BUILDS["2103"]`, all patches re-linked): hook
`0x14038EB0B` (`49 8D 54 24 01`, resume `0x14038EB10`) in `0x14038E8C0` - the
2103 twin of the 2001 append function; chat Vec
`client+0x19108/0x19110/0x19118`; alloc `0x141AE7E30` / dealloc
`0x141AE7E40` (adjacent thunks, 10115 call xrefs); stub `0x142EC3A48`,
stub-extra `0x142EC3E38`; color gate `0x140EE1618` (`74 16`, same two-test
gate, 2 x `90`); gradient style hook `0x140D504AE` (2103 original
`C7 44 24 68 00 00 00 00`, style byte at `[rsp+0x1F0]`, resume
`0x140D504B6`); gradient color hook `0x1406B2276` with the 2103 palette stub
(the 2103 renderer builds a colour-stop struct and calls `0x140E95C90`, so the
stub packs the client's `0xBBGGRR` return itself and jumps to the function
epilogue `0x1406B22F4`; `roundf` thunk `0x142644528`); selector
`0x14343A1FF` (last byte of the 2103 `.tls` padding); gradient code
`0x1430213FF`; printer copy hook `0x14032BFBF` (`E8 0C 84 31 02`, memcpy
`0x1426443D0`, printer `0x14032BDB0`) with its trampoline at
`0x142E5F07A`.

The 2103 palette stub is hand-assembled for `0x143021440` and keeps every
value it needs across its three `roundf` calls ABOVE the Win64 shadow space
(`t` at `[rsp+0x28]`, the palette cursor at `[rsp+0x40]`, the rounded channels
at `[rsp+0x30/+0x34/+0x38]`). Every register except `rbx/rbp/rsi/rdi/r12-r15`
is volatile, and a callee owns `[rsp..rsp+0x20)` of its caller on entry, so
neither registers nor the low shadow-space slots survive a call. The first
2103 stub kept the cursor in `r8` and `t` in `xmm2`; the real 2103 CRT
`roundf` clobbered both, so only the red channel (computed before the first
call) was exact and green/blue read whatever the callee left behind - the
greeting rendered as a flat dark-red line that changed colour between frames.
`_verify_palette_stub_2103` re-checks every rel32 field of the blob (table,
`1.0f`/`255.0f`, selector, the three `roundf` calls, the epilogue jump)
against the cave layout so a cave move or a careless edit fails loudly. The
1602/2001 base stub keeps its verified bytes; its CRT `roundf` did not clobber
the same registers in game.

Native 2103: `styled_chat_format.format` (`Entry::Call` at `0x14038EB06`, the
entry-copy call whose resume is the Python hook `0x14038EB0B`;
`manifest/styled_chat_format-2103.json`) performs the copy and the same entry
rewrite through the 2103 allocator `0x141AE7E30` / deallocator `0x141AE7E40`,
superseding `stub`, `stub-extra` and `hook`. The gradient style/colour hooks and
the printer trampoline stay Python.

**Build 2301** (`BUILDS["2301"]`, the 2103 instruction streams re-linked): hook
`0x14038DD4B` (native `Entry::Call` at `0x14038DD46`), chat Vec
`client+0x192C0/0x192C8/0x192D0`, alloc `0x141AE8C60` / dealloc `0x141AE8C70`,
color gate `0x140D2C2E8` (`74 16`), gradient style hook `0x140C8D2FE` (original
`C7 44 24 68 00 00 00 00`, resume `0x140C8D306`), gradient color hook
`0x1406B7EE6` (`C6 44 24 2E FF`, resume `0x1406B7F64`), selector `0x1434211FF`,
gradient code `0x14300743F`, printer copy hook `0x14032B2AF`, trampoline
`0x142ED5EE2`.

**The from-name cap (2301, 2026-12-29).** Four more patches, `name-limit-1..4`
at `0x1403DCED9`, `0x1403DD15B`, `0x1403DD418`, `0x1403DD9F9` in the frame
dispatcher `0x1403CE880`: each is the 12-byte `mov qword ptr [rsp+0x810/0x420],
0x18` that hands the chat from-name to the client's limiter `0x14144D370` right
before the entry builder `0x14038DB00`; the limiter copies code points (skipping
`§` codes) and stops after that many. 24 code points is the stock cap, and the
palette sentinel `\uE000<digit>` is two of them, so a gradient from-name showed
at most 22 characters and the 23-character greeting `Enjoy your time here :)`
lost its `)`. The patches raise the cap to 64 (`18 00 00 00` -> `40 00 00 00`,
the imm32 only; the other builds' sites are not pinned). Found with the
`glyph_probe` native mod and the admin API's `/v1/chat` (a ladder of names:
every name up to 22 characters drew in full, 23 and 24 lost exactly their last
glyph, by code points not bytes or width), then the entries read back from
memory: `{cap 0x16, len 0x16}` for every long name.

**Build 2801** (`BUILDS["2801"]`, full rows in
`docs/builds/2801/pins-styled.md`): hook `0x1404344CB` (native `Entry::Call` at
`0x1404344C6`) in `0x140434280..0x1404345F2`, chat Vec
`client+0x1A970/0x1A978/0x1A980`, alloc `0x14228F830` / dealloc `0x14228F840` /
realloc `0x14228F850` (`-> 0x142D43E10` / `0x142D43E80` / `0x142D43EB0`),
color-parse `0x14216BDA6` (`75 18` -> `EB 18`), gradient style hook
`0x141A366BE` (original `C7 44 24 70 00 00 00 00`, resume `0x141A366C6`, style
byte `[rsp+0x1F0]`), gradient color hook `0x14083B986` (`C6 44 24 2E FF`,
resume `0x14083BA04`), selector `0x142E687BF` (`data_padding` + 0x4F), gradient
code `0x143895B3F`, printer copy hook `0x1403C616F`, trampoline `0x143748942`,
stub `0x1437453C8`, stub-extra `0x1437457B8`. The four from-name cap patches
are at `0x140484BD3`, `0x140484983`, `0x14048501D`, `0x140485D4A` (limiter
`0x14169BE60`; `name-limit-4` disp `0x3D00`, 2301 `0x420`). Style write slot
`0x70` (2301 `0x68`). Native `styled_chat_format.format` is at `0x1404344C6`,
resume `0x1404344CB` (`docs/builds/2801/native-hooks-styled.md`).

## `summon-1602` - client-side `/summon <mob|critter>`

Version 0.2.0, 3 patches. The 461-byte stub is in `.rdata` at
`0x14262E120` and the 373-byte name table at `0x14266A3C0`; `.rdata` is
made executable by `styled-chat-format`.

| patch | location | original | replacement |
|---|---|---|---|
| `stub` | `0x14262E120` | 461 zero bytes | 461-byte stub |
| `name-table` | `0x14266A3C0` | 373 zero bytes | 27 mob + 8 critter name entries |
| `hook` | `0x14003FB7C` | `4C 89 F9 48 89 FA` | `E9 9F E5 5E 02 90` |

The hook intercepts the connected chat path after the `.tp`, `.god` and
`.speed` (znw hub_speed) hooks. It accepts `.s <mob>` (also what `slash-prefix` turns
`/summon <mob>` into) for the 27 known 1602 mob kinds 0..26 or a decimal kind,
spawns the mob 1.5 units east/south through `0x140CD6670` (container
`client+0x400`, registry `client+0x29c0`, position from
`client+0x14550`), and sends the `SUMMON_SYNC` ping nonce `0x53594E43`
through `0x1406BF720` so the server promotes this client to mob authority.
Critter names (pig 3, skeleton/red_skeleton 4, goblin 5, mage/goblin_mage 6,
horse 7, deer 8) are table entries with kind | 0x80 and spawn locally through
the 0x3b8-byte critter collection spawner `0x140C9DED0` (manager
`client+0x778`). Anything else (notably `.s item ...`) resumes the original
path (`0x14003FB82`).

Native: `summon_1602.dot_s` (`Entry::Jmp` at `0x14003FB7C`, opt-in with
`--native-mods`) replaces `stub`, `name-table` and `hook`; the name table is
embedded in the Rust module and no-match lines continue through the launcher's
continuation sled to `0x14003FB82`. The Python stub stays the oracle
(`--no-native` restores all three patches).

**Build 2001** (same mod, `BUILDS["2001"]`): 4 patches - `stub` at
`0x14270FF80`, `name-table` at `0x142E0AE97` and the two local-command rows
`local-row-summon` / `local-row-s` at `0x142E0AB14` / `0x142E0AB28` (no chat
hook of its own; see [`docs/builds/2001/mob-spawn.md`](../../docs/builds/2001/mob-spawn.md)).
The handler is assembled for the slash-prefix choke point
(`rsi` text, `rdi` length, `rbx` client), spawns through `0x140ABBF00`
(`client+0x4C0`, `client+0xFBF0`, position `client+0x19D9C`) and sends the
`Ping` discriminant `0x69` with the same `SUMMON_SYNC` nonce through
`0x140FC7220` (`client+0x6B08`). Critter names fall through on 2001.

**Build 2103**: 4 patches - `stub` at `0x142EC3C68`, `name-table` at
`0x142EC5793` and the rows `local-row-summon` / `local-row-s` (slash-prefix's
2103 table). The handler is the same local-command stub re-linked: spawner
`0x140B8D950` (`src/world.rs:366`, container `client+0x4C0`, registry
`client+0xF820`, position `client+0x19D3C`), sender `0x1407A1AF0`
(connection `client+0x6A48`), `Ping` `0x69` with the same `SUMMON_SYNC` nonce.
Critter names now spawn through `0x140B57440` (manager `client+0x186E8`,
`spawn(manager, kind, pos)`, kinds 3..8) on both 2001 (`0x140A889A0`,
manager `client+0x18AB8`) and 2103.

`summon_1602.dot_s` has no 2103 native entry on purpose. On 2103 `.summon`/`.s`
are rows of slash-prefix's local-command table that jump straight into the summon
stub (`0x142EC3C68`); there is no chat-chain hook to re-pin like the 1602
`Entry::Jmp` at `0x14003FB7C`. A native summon would have to own a new hook in
the slash-prefix chain (its scan/router stubs are still Python), so it stays
Python until that chain is ported as a whole.

**Build 2801** (`BUILDS["2801"]`, `_values_2801`, `_make_table_2801`,
`_STUB_2801`; full rows in `docs/builds/2801/pins-styled.md`): 4 patches -
`stub` at `0x1437455E8` (`rdata_block` + 0x257, 460 bytes), `name-table` at
`0x14372E243` (`rdata_summon_table` + 0xB, 373 bytes), `local-row-summon` at
`0x14372DEAC` (`rdata_padding` + 0x50), `local-row-s` at `0x14372DEBC` (+0x60).
Spawner `0x1411BAC70`, send/queue `0x141514A50` (message `0x150` bytes),
critter spawner `0x14213D410`, container `0x4C0`, registry `0x10AF0`, position
`0x1BC50`, connection `0x3EC0`, critter manager `0x19B68`, ping discriminant
`0x85` (2301 `0x69`), name table encodes `0x80 | (kind + 0x3f)` for critters.
Native `summon_1602.dot_s` is parked on 2801 (`manifest/summon_1602-2801.json`
has no hook address; `--native-mods all` skips it).

## `summon-unlocker` - obsolete 1207 mod

The 1207 `summon-unlocker` (`summon_unlock_1207.py`, still pinned to the 1207
hash) is not in `default_mods`; it was replaced by `summon-1602`. It has no
2801 table.

## Archived: `full-illumination` - Hall-only terrain illumination

Archived and disabled by default: no longer in `build_pbmod.default_mods`; use
`--archived` (or `build_pbmod --archived`) to opt in. The 2801 sources carry no
2801 table for it (not yet harvested).

Version 0.1.0, 1 patch: a 161-byte in-place WGSL text replacement at
`0x1425F6FAB` in `.rdata`. The replacement has exactly the same length, so no
section header or offset changes.

Original:

```wgsl
fn curve(l: vec3<f32>) -> vec3<f32> {
    let x = 1.0 - clamp(l, vec3<f32>(0.0), vec3<f32>(15.0)) / 15.0;
    return (1.0 - x) / (x * 3.0 + 1.0) * 0.95 + 0.05;
}
```

Replacement (same length, padded with spaces before the closing brace):

```wgsl
fn curve(l:vec3<f32>)->vec3<f32>{
if(g.extra.y < -0.5 && g.fog.z > 5.0){return vec3<f32>(1.0);}
return l/(60.0-3.0*l)*0.95+0.05;
                               }
```

The Hall's void sky (`g.extra.y = -1`) and sky-light subtraction
(`g.fog.z = 11`) select full brightness; Home and normal dimensions keep the
original curve. Face shading and corner AO are untouched. No code is executed
and no section header changes, so it combines with every other mod.

## Cave allocation

`cave = VA + VirtualSize`, `spare = SizeOfRawData - VirtualSize`. Every spare
region used below is zero-filled. File-backed caves:

| region | cave VA | spare | user | stub size | left |
|---|---|---|---:|---:|---:|
| PE headers | `0x140000318` | `0xE8` (232) | `v-trigger` | 102 | `0x82` |
| `.xdata` | `0x142B5E640` | `0x1C0` (448) | `slash-prefix` main | 411 | `0x25` |
| `.idata` | `0x142B6525C` | `0x1A4` (420) | `slash-prefix` spawn + gold | 253 + 100 | `0x43` |
| `.rsrc` | `0x142B75580` | `0x80` (128) | `slash-prefix` WorldEdit | 127 | `0x01` |
| `.rdata` zero run | `0x14262DF00` | `0x720` (1824) | `styled-chat-format` / `summon-1602` (+ znw mods in the same run) | 544 + 432 + 304 | `0x91` |

Mapped zero tail of `.reloc` (RVA `0x2B8E800`..`0x2B8F000`, `0x800` bytes,
memory-only):

| user | VA | size | end |
|---|---|---:|---:|
| `tp-command` | `0x142B8E800` | 252 | `0x142B8E8FC` |
| `god-mode` | `0x142B8E910` | 412 | `0x142B8EAAC` |
| `slash-prefix` clear stub | `0x142B8EB00` | 152 | `0x142B8EB98` |
| `slash-prefix` `//replace` router | `0x142B8EB98` | 143 | `0x142B8EC27` |
| `slash-prefix` hub trampoline | `0x142B8EC27` | 42 | `0x142B8EC51` |
| `slash-prefix` helper | `0x142B8EC60` | 928 (`0x3A0`) | `0x142B8F000` |

`0x77` bytes remain in the gaps. The file ends at RVA `0x2B8E800`; the
following `0x800` bytes up to `SizeOfImage` `0x2B8F000` are the mapped zero
tail. They are not file-backed, so they are used only in memory mode, where
`memory_patch.py` makes the suspended process's pages RWX. For `--copy`,
`pbmod.make_copy_loadable` extends the last section (`.reloc`) header:
VirtualSize and SizeOfRawData grow (raw rounded to `FileAlignment`) and the
characteristics get `0x20000000 | 0x80000000` (execute + write), so the tail
becomes file-backed and writable. The slash-prefix helper keeps mutable Hall
spawn, pending-snap and Hub-realm flag data there, which is why the writable
bit matters.

Section headers extended by the patchers themselves:

| mod | section | edits |
|---|---|---|
| `slash-prefix` | `.xdata`, `.idata`, `.rsrc` | same |
| `styled-chat-format` | `.rdata` | Characteristics `\|= 0x20000000` |

`v-trigger` uses header slack and `tp-command`/`god-mode` use the mapped tail,
so they patch no section header. `pbmod.apply_mods` rejects overlapping
patches, so no two mods patch the same header field; in the `--copy` path
`make_copy_loadable` runs after `apply_mods`.

## Build 2001 (port status of the command family)

The 2001 client is registered in `mods/clientside/src/builds.py`; each mod
declares its 2001 pins in a module-level `BUILDS` table (the module constants
stay the 1602 table). Full address evidence is in
`.opencode-findings/2001-commands-anchors.md` and `.opencode-findings/2001/offsets.md`.

| mod | 2001 table | patches | notes |
|---|---|---:|---|
| `slash-prefix` | yes | 29 | same feature set; the 2001 chat chain is at `0x14007938D` (main), `0x1400793AB` (WorldEdit router), helper/trampoline/clear in the `.reloc` mapped tail. It also owns the pre-dispatch local-command scan/table, miss router and handler router in `.pdata`/`.xdata` padding; god-mode and back-command claim table rows. T-chat input routing (`0x14004D9AC`, stub `0x1433C5BEE`) lets lines starting with `.` enter the same chain as `/` lines; the dispatcher entry is hooked (`0x1403F6350`, stub `0x1433CD1D0`) so it declines dot lines, and a declined dot line is forwarded once to the stock chat send (hooks `0x14004D9BF` / `0x14007946E`, stubs in `.text` padding `0x1425E2110`) - see `docs/builds/2001/commands-anchors.md` |
| `tp-command` | yes | 4 | `.tp x y z` works (`0x14007C050` teleport); `.tp <player>` is **server-side** on 2001 (the client has no stable remote pose store, so the player stub hands one name token back to the dispatcher; the server resolves it same-realm and sends `teleported`). The 2001 player stub/data moved off the `.data`/`.rdata` proposals that were not free at runtime: stub `0x142FBC800` (gradient run tail), data `0x14313F8D0` |
| `god-mode` | yes | 6 | chat hook `0x140079466` (continuation `0x14007946E`), damage hook `0x140300760` (resume `0x140300766`), max-health `0x1400E96C0`, health `0x19DF0`, realm `0x6DC0`, stub `0x1433F6910`; three local-table rows (`godmode`, `god`, `heal`) so the dispatcher never sees them |
| `pose-motion` | yes | 1 | branch `0x1403F6144`; pose latch `0xC68A`, motion variant `0x60` vs pose `0x5F` |
| `chat-channels` | yes | 1 | branch `0x14004FBBC`; channel latch `0xC959`, channel flags `0x18A93`/`0x18A94` |
| `back-command` | yes | 5 | `/back` reads the 2001 DeathOrigin record `client+0x19648` (realm tag/len `+0x10`, pointer `+0x18`, `-2` = none) and compares it with the current realm Option `client+0xEB50` (tag), key pointer `+0xEB70`, key length `+0xEB78`; `/kill` jumps to `0x140300766` (past god mode's entry guard) with lethal damage, the `void` cause (entry 31 of the 43-entry table `0x1427029C8`, string `0x142702975`) and the cause kind/length on the stack. Hook `0x1400793BF` (`test al,al; jne`, after the dispatcher), stub `0x1430DAE73` (`.rdata` run), data `0x142FBC740` (gradient run tail); two local-table rows (`back`, `kill`) |
| `styled-chat-format` | yes | 9 | entry hook `0x14038761B` (resume `0x140387620`), chat Vec `0x19200/0x19208/0x19210`, color-parse gate `0x140D8EF58` (`74 16`, 2 x `90`), gradient style/color hooks `0x140AE58FB`/`0x1406A9718`, alloc `0x141AA4420` / dealloc `0x141AA4430`, stub `0x14270FD60`, stub-extra `0x142710150`, gradient code `0x142FBC47F` (shared run), gradient selector `0x1433CD1FF` (last byte of `.tls` padding) |

2001 anchors for these mods: chat-submit `0x140079310`, dispatcher
`0x1403F6350`, trimmer `0x1417E3320`, teleport routine `0x14007C050`, printer
`0x1403243D0`, mode apply `0x140387750`, epilogue `0x140079808`, damage/death
`0x140300760`. 2001 client fields: position `0x19D9C`, previous `0x19DA8`,
velocity `0x19DB4`, yaw `0x19DC0`, pitch `0x19DC4`, spawn `0x19EA4`,
respawn `0x19CAC`, realm discriminant `0x6DC0`, coins `0xD6E8`, fly capability
`0x1A3E9`/`0x1A3EA`, fly toggle `0x19E57`, health `0x19DF0`, hurt cooldown
`0x19DF8`, dead `0x19E58`, online roster `0xB730`/`0xB738` (stride `0x50`,
name `+0x40/+0x48`). Death/realm fields for `/back`: DeathOrigin record
`0x19648` (realm tag/len `+0x10` = `0x19658`, pointer `+0x18` = `0x19660`),
current realm Option `0xEB50` (key pointer `+0x20` = `0xEB70`, key length
`+0x28` = `0xEB78`).

## Build 2801 (port status of the command family)

Build `2026122801` (`bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, image base `0x140000000`, PE timestamp 1798602158) is the
**current default build** since 2026-12-31 (`DEFAULT_ID = "2801"`, `--build
2301` selects the previous build). Every mod with a 2301 table has a 2801 table
(only `v-trigger` is skipped). Launcher counts, from
`docs/builds/2801/verification.md`: `--native-mods all`: **131 patches from 21
mods, 54 native hooks from 23 mods (49 from 22 until the hub_preview port on 2026-12-31)**; default launch: **138 patches, 15 hooks
from 10 mods**; `--no-native`: **162 patches**. `caves 2801: 23
runtime-verified, 0 proposed`.

| mod | 2801 table | 2801 notes |
|---|---|---|
| `slash-prefix` | yes | hook `0x14008A38D` in chat-submit `0x14008A310..0x14008CA0D`; routing function `0x140056BE0..0x1400655C8`; dispatcher `0x1404B0020`; printer `0x1403C5F60`; local scan `0x143ACD9D0`; local table `0x14372DE5C`. Deliberate differences: routing stub `0x13` bytes with the text pointer in `r12` and `ROUTE_COMMAND = hook + 0xB`; decline stubs on the 2801 frame `[rsp+0x1a0]`/`[rsp+0x1a8]`/`[rsp+0x420]` with the length restored into `rbx`; main stub, local scan and `spawn-helper-4` written by VA in memory mode (`mapped`). See the `slash-prefix` section and `docs/builds/2801/pins-slash.md` |
| `tp-command` | yes | hook `0x14008A3A2`, stub `0x143D3B800`, player-stub `0x143895EC0`, player-data `0x143A18FD0`, teleport `0x14008D080`; native `tp_command.chat` uses slot `0x28` (`rbx`) |
| `god-mode` | yes | stub `0x142DCD850` (flag `0x142DCD9EB`), chat-hook `0x14008A466`, damage-hook `0x1403AA330`, local rows `0x14372DE5C/6C/7C`, max-health `0x1401084A0` |
| `back-command` | yes | chat-hook `0x14008A3BF`, stub `0x1439B4573`, data `0x143895E00`, local rows `0x14372DE8C/9C`; shared router `0x143D05E64` |
| `creative-unlocker` | yes | 25 patches: dispatcher gates at `0x1404B05E8..0x1404B0C01`, creative inventory `0x140523D50` (deny `0x140523EA5`, catalogue `0x1437199B0`, 815 entries), gates 1..16 at `0x140523DCE..0x140523E90`, hard denies `0x140523EFC` / `0x140523EE5` |
| `test-realm` | yes | gate `0x1401F13B0` (`75 14` -> `90 90`), handler `0x1401F13A0`, owner `client+0xB4D0`, pong `0x14048F6CC` |
| `tpa-unlocker` | yes | 6 patches at `0x140133EFE`, `0x140134412`, `0x1401345BD`, `0x1404B1FA5`, `0x1404C0F19`, `0x1404C385B`; capability `0x40C8`, home state `0x40D0` |
| `pose-motion` | yes | branch `0x1404AFE14`; latch `0xE1C2`, packer `0x140299EA0`, variant `0x7A` |
| `chat-channels` | yes | branch `0x14005F3D0`; latch `0xE398` |
| `styled-chat-format` | yes | hook `0x1404344CB` (native call `0x1404344C6`), color-parse `0x14216BDA6`, gradient hooks `0x141A366BE`/`0x14083B986`, allocators `0x14228F830/840/850`, name-limit 1..4 `0x140484BD3`/`0x140484983`/`0x14048501D`/`0x140485D4A` |
| `summon-1602` | yes | stub `0x1437455E8`, name-table `0x14372E243`, local rows `0x14372DEAC`/`0x14372DEBC`; spawner `0x1411BAC70`, queue `0x141514A50`; native `summon_1602.dot_s` parked |
| `no-splash` | yes | `hide-splash-window` `0x141E412D6` |
| `v-trigger` | no | skipped (1602-only manifest, no evidenced 2801 twin) |
| `auto-reconnect` | yes | `retry-never-expires` `0x140475317`, `disconnect-never-expires` `0x140497206` (`docs/builds/2801/pins-unlock.md`) |

2801 anchors for these mods: chat-submit `0x14008A310` (range
`0x14008A310..0x14008CA0D`), epilogue `0x14008A808`, dispatcher
`0x1404B0020`, routing function `0x140056BE0..0x1400655C8`, printer
`0x1403C5F60`, local scan `0x143ACD9D0`, local table `0x14372DE5C`, teleport
`0x14008D080`, max-health `0x1401084A0`, damage/death `0x1403AA330`. 2801
client fields: position `0x1BC50`, previous `0x1BC5C`, velocity `0x1BC68`, yaw
`0x1BC74`, pitch `0x1BC78`, spawn `0x1BD6C`/`0x1BD74`, respawn
`0x1BB1C`/`0x1BB24`, realm kind `0x40D0`, realm key ptr/len
`0x40E0`/`0x40E8`, coins `0x19B50`, fly capability/toggle
`0x1C299`/`0x1C29A`, health `0x1BCAC`, hurt cooldown `0x1BCB4`, dead
`0x1BD14`, inventory `0x19750` (size `0x418`), mob registry `0x10AF0`, mob
record stride `0x390`, actor record stride `0x2C8`, mob Vec container / ptr /
len `0x4C0` / `0x4D8` / `0x4E0` (unchanged). Every pin and its evidence is in
`docs/builds/2801/pins-*.md`, `native-hooks-*.md` and
`native-constants-*.md`.



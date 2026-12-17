# Client offsets and re-harvesting

This is the address map for the clientside mods and the documented RE
catalogues, plus the procedure for re-deriving every anchor after a Pebble
client update. All addresses in this file and in the mods are **image-base VAs**
for build `2026121207` (`Pebble.exe`, image base `0x140000000`, SHA-256
`8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610`). The
repository-root `Pebble.exe` is the older 1206 build; do not reuse its values.

ASLR is enabled (`DYNAMIC_BASE`), so a runtime patch must use the RVA/VA with
the loaded image base or RIP-relative addressing inside injected stubs. The
launcher applies patches by RVA and verifies original bytes, so the hardcoded
addresses below must be regenerated when the executable changes.

## Quick start after an update

```powershell
# default: newest %APPDATA%\Pebble\updates\<build>\Pebble\Pebble.exe
python _re/harvest_offsets.py --json _re/harvested_<build>.json

# explicit executable
python _re/harvest_offsets.py --exe "C:\path\to\Pebble.exe" --json out.json

# CI / current reference build: require every value to equal 2026121207
python _re/harvest_offsets.py --verify-1207
```

The harvester exits `0` when every anchor resolves uniquely. Each anchor is
reported as `OK` (matches 1207), `CHANGED` (resolved uniquely but the new build
moved it), or `ERROR` (pattern/table/function no longer resolves). On a new
build, `CHANGED` is expected; `ERROR` names the locator that needs inspection.
The JSON report includes:

- `build`: SHA-256, image base, size, and every PE section's VA/VirtualSize,
  raw size, padding cave VA and spare bytes;
- `anchors`: every named address/offset/field/count with its 1207 reference
  value, resolved value, status and derivation method;
- `tables`: table VA, file offset, entry count and full decoded entries for
  the help, multiplayer, summon, death-cause, model-key and `MobRules` tables.

### Applying a new harvest

1. Update `SOURCE_SHA256` in the patchers that still target 1207:
   `mods/clientside/src/unlock_1207.py`, `tp_bridge_1207.py`,
   `god_mode_1207.py`, `speed_1207.py`, `summon_unlock_1207.py`,
   `slash_prefix_1207.py`, `full_illumination_1207.py`,
   `chat_notice_1207.py`, `styled_chat_1207.py`, and
   `mods/mitm/commands/v_bridge_1207.py`.
   `build_pbmod.py` reads the hashes from those modules. Also update the
   `target_build` integer in `build_pbmod.py` (use the new update directory
   name) and any hash-pinned tests.
2. Replace every VA/field offset from the report using the mod mapping below.
   `cave.<section>` gives each mod's stub base; `gold-stub` and
   `clear-stub` in `slash_prefix_1207.py` are `cave.idata + len(SPAWN_STUB)` and
   `+ len(GOLD_STUB)` (currently `0x1426df340` and `0x1426df3a6`). Confirm the
   spare bytes still fit and remain zero before relying on a cave.
3. Check fields embedded **inside stub byte arrays**, not just Python
   constants: `slash_prefix_1207.py` embeds `field.spectator`,
   `field.coins`, `field.spawn_point`, `field.position`, `field.prev_position`,
   `field.velocity`, `field.cleared_state_offset` and
   `field.cleared_state_length`; `god_mode_1207.py` embeds `field.health`;
   `speed_1207.py` embeds `field.speed_stat` in its stat hook. The stubs also
   contain baked relative call/jump displacements to the target anchors, so
   rebuild or patch those displacements whenever any target VA changes.
4. Re-run verification and tests. The launcher reads the Python mod definitions
   directly, so no `.pbmod` rebuild is needed; `mods\launch.cmd --dry-run`
   verifies every built-in mod against the installed build before launching.
   If you also export optional packages, write them to a fresh directory
   (`build_pbmod.py` refuses to overwrite existing `.pbmod` files).

## How the offsets were derived

### PE section caves

The clientside mods place injected code in section padding. For each section
the stub base is `image_base + section.VirtualAddress + section.Misc_VirtualSize`;
the patchers raise `Misc_VirtualSize` to `SizeOfRawData` and set
`IMAGE_SCN_MEM_EXECUTE` (`0x20000000`). The padding is verified to be all zero
and the stub must fit in `SizeOfRawData - Misc_VirtualSize`. The harvester
reports these values directly from the PE header (`cave.*` and `cave.*.spare`).

### Chat submit path cluster

The whole chat hook chain was located by disassembling the connected chat-submit
function and matching one instruction cluster at `0x140038e0f`:

```text
0x140038e0f  mov rdi, [rsp+0xf8]
0x140038e17  cmp dword [rax+0x39c8], -1
0x140038e1e  je  0x14003b791              ; offline branch
0x140038e24  test rdi, rdi
0x140038e27  je  0x140038e32              ; empty input
0x140038e29  cmp byte [rbx], '/'
0x140038e2c  je  0x14003b7a3              ; slash dispatch target
0x140038e32  mov rcx, rbx
0x140038e35  mov rdx, rdi
0x140038e38  call 0x140deefd0             ; plain-chat formatter
0x140038e3d  test rdx, rdx
0x140038e40  je  0x14003e75f              ; chat epilogue
```

The `cmp [client+0x39c8], -1` displacement gives
`field.connection_state = 0x39c8`. The slash target at `0x14003b7a3` contains
`mov rcx,[rsp+0x68]; mov rdx,rbx; mov r8,rdi; call 0x1400685e0; jmp
0x14003e75f`, which yields `dispatcher.entry = 0x1400685e0` and
`chat.epilogue = 0x14003e75f`. `chat.formatter` is the call target at
`0x140038e38`. These values were then reused as the anchor for all four hooks
on that path:

- `slash_prefix_1207.HOOK = 0x140038e0f` (`chat.slash_hook`);
- `tp_bridge_1207.HOOK = 0x140038e17` (`chat.tp_hook`),
  `CONNECTED = 0x140038e24`, `OFFLINE = 0x14003b791`,
  `DONE = 0x14003e75f`;
- `god_mode_1207.CHAT_HOOK = 0x140038e24` (`chat.god_hook`);
- `speed_1207.CHAT_HOOK = 0x140038e29` (`chat.speed_hook`);
- `summon_unlock_1207.DOT_HOOK = 0x140038e32` (`chat.summon_dot_hook`),
  resume `0x140038e3d` (`chat.summon_dot_resume`).

### Command dispatcher and gates

`dispatcher.entry = 0x1400685e0` (function `0x1400685e0..0x140073d0d`) is the
large command dispatcher. Its gates were found by reading the inline command
name comparisons and the branches that skip local handlers. Each is now located
by an instruction pattern inside the dispatcher function, with wildcarded
displacements and relative branches:

| patch / anchor | 1207 site | evidence |
|---|---|---|
| `dispatcher.v_hook` | `0x14006880a` | `cmp dword [rsi+0x39c8],-1; je 0x140069e7e; lea r12,[rsi+0x39c8]` (`CONNECTED=0x140068817`, `OFFLINE=0x140069e7e`) |
| `unlock.operator_block_creative` | `0x140068ba4` | `jne` after `movzx ecx,[rdx+0x5ec8]; cmp cl,1` |
| `unlock.operator_block_flag` | `0x140068bad` | `je` after `cmp byte [rdx+0x5eca],0` |
| `unlock.day_night_creative` | `0x140068e86` | `je` after `cmp byte [rax+0x5ec8],1` in the `/day`/`/night` arm |
| `unlock.time_weather_mode` | `0x140068eb9` | `je` after `cmp byte [rax+0x5ec8],0` in the `/time`/`/weather` arm |
| `unlock.time_weather_permission` | `0x140068ec7` | `jne` after `cmp byte [rax+0x3878],1` |
| `unlock.visit_mirror` | `0x14006a093` | `je` after `cmp byte [rsi+0x3bc0],0` in the `/visit` arm |
| `unlock.local_dispatch_in_test_realm` | `0x140068f50` | `je` after the test-realm predicate call `0x1411b0390` |
| `tpa.home_mirror_gate` | `0x140069d68` | `je` after `cmp dword [rsi+0x3bc8],1` in the `/home` arm |
| `summon.hook` | `0x14006957b` | `jne` after the `/friend` and `/unmute` inline comparisons |
| `dispatcher.epilogue` | `0x14006c761` | dispatcher cleanup block after local handlers; its `je` at `+0x2b` targets `dispatcher.v_done = 0x1400704d7` |
| `chat.unavailable_emitter` | `0x140069a01` | xref to `"That command is unavailable in this session."` at `0x141f43762`; its call target is `chat.printer = 0x14021c670` |

The inline command comparisons use immediate ASCII (`/day`, `/time`, `/vis`,
`/friend`, `/unmute`, etc.), which is why the patterns include those
immediates plus the gate instructions rather than relying on old addresses.

### TPA, `/visit`, `/home` and friends-panel Magic Mirror gates

The 1207 client stores the server Magic Mirror capability at `client+0x3bc0`
and the home mirror state at `client+0x3bc8`; the `/tpa`, `/visit`, `/home` and
friends-panel handlers each re-check one of them, with inventory item `0x1f4`
(500, Magic Mirror) as the fallback. The gates were found by tracing those
handlers from the dispatcher and the unique Magic Mirror message:

- `"Teleport requests need a Magic Mirror on this server."` is referenced only
  at `0x1400df9c0`, inside the `/tpa` handler `0x1400df810..0x1400dfc7a`
  (`tpa.handler`).
- `/tpa` dispatcher arm at `0x140069527` calls `0x1400df810` directly.
- Inside the handler, `cmp byte [rcx+0x3bc0],0; jne` at
  `0x1400df829`/`0x1400df830` is `tpa.handler_mirror_gate`; the offline
  branch repeats the check at `0x1400df952`/`0x1400df959`
  (`tpa.handler_offline_branch_gate`).
- The separate send helper `0x1400dfee0` has the same gate at
  `0x1400dff0b`/`0x1400dff12` (`tpa.send_helper_mirror_gate`).
- The `/visit` helper `0x1400e00b0` checks `cmp byte [rcx+0x3bc0],1; jne` at
  `0x1400e00bd` (`visit.helper_mirror_gate`); the patch NOPs the 9-byte
  compare+branch pair.
- The `/home` gate is the `0x140069d68` branch described above.
- The friends panel reads the flag with `movzx ebp,byte [rax+0x3bc0]` at
  `0x1402c545d` (`friends.panel_flag`) and gates with
  `cmp byte [rax+0x3bc0],0` at `0x1402c83e8` (`friends.panel_gate`).

### Creative inventory

`sub_1402f3010` (`creative_inventory.function`) is located from the two xrefs
to `"Live creative inventory is unavailable right now."` (`0x1402f32cf` and
`0x1402f32f3`). The function has 14 local-state gates that all branch to the
refusal block at `0x1402f32a0`; the harvester disassembles the function,
finds the refusal target with the most incoming local branches (14 in 1207)
and returns all branch sites as `creative_inventory.gates`:

```text
0x1402f306d, 0x1402f307a, 0x1402f3087, 0x1402f3094,
0x1402f30a4, 0x1402f30b4, 0x1402f30c4, 0x1402f30d1,
0x1402f30de, 0x1402f30ee, 0x1402f30fe, 0x1402f310b,
0x1402f3118, 0x1402f3125
```

The item lookup at `0x1402f312b` (`creative_inventory.item_arm`) is matched by
its `movzx eax,bp; dec eax; cmp eax,0xcd; ja deny; lea rcx,[rip+table];
movsxd rax,[rcx+rax*4]; add rax,rcx; jmp rax` sequence. The harvester extracts:

- `creative_inventory.item_table = 0x141f2f214` from the `lea` target;
- `creative_inventory.item_count = 206` from `0xcd + 1`;
- `creative_inventory.give_arm = 0x1402f314b` immediately after `jmp rax`;
- `creative_inventory.deny_arm = 0x1402f330e` from the `ja` target.

The last gate's operator latch compare is at `0x1402f311e` and gives
`field.operator_latch = 0x5ecb`.

### Local handlers, hooks and stub targets

- `/tp` and `/summon` are adjacent handler calls in the dispatcher at
  `0x14006bdd8` and `0x14006bde5`: `call 0x140077e20`
  (`tp.teleport_routine`) and `call 0x1400651d0` (`summon.handler`). The
  harvester matches the two-call sequence and decodes both call targets.
- `/heal` in the dispatcher at `0x14006dea3` loads `client+0xe67c`, calls
  `0x1400c61d0` (`heal.max_health`), clamps against current health and stores
  back to `client+0xe67c`; this gives `field.health = 0xe67c`.
- `god_mode` hooks the damage function at `0x1401fe480` (`god.damage_hook`);
  its first three `push` instructions are replaced, so the resume point is
  `0x1401fe486` (`god.damage_resume`). The function is located by a signature
  after its prologue rather than by its stack frame size.
- `speed_1207` hooks the per-tick speed-stat store `movss [rsi+0xe6c4],xmm1`
  at `0x14022c999` (`speed.stat_hook`, resume `0x14022c9a1`). The surrounding
  Boots-of-Swiftness/clamp sequence gives `field.speed_stat = 0xe6c4`.
- `slash.mode_apply = 0x140268ce0` is the call target immediately after the
  game-mode state applier's spectator update at `0x1402aa738`:
  `sete byte [rcx+0x5ec9]; ...; call 0x140268ce0`; this also gives
  `field.spectator = 0x5ec9`. The same block confirms `field.health`.
- `v.send = 0x1411a1a70` is the client message-send wrapper, located by its
  prologue/`cmp dword [rcx+0x33c0],-1; cmp byte [rcx+0x5b96],0` sequence.
- `/spawnpoint` in the dispatcher at `0x14006a36f` compares the inline
  `spawnpoint` literal and copies the current position
  (`client+0xe628`, z at `+0xe630`) to the spawn point (`client+0xeadc`, z at
  `+0xeae4`); the harvester extracts `field.position = 0xe628` and
  `field.spawn_point = 0xeadc`.
- The teleport routine `0x140077e20` writes position/previous-position at
  `0x140077efa..0x140077f2c` (`field.position = 0xe628`,
  `field.prev_position = 0xe634`, `field.velocity = 0xe640`) and clears the
  local state with a `0x348`-byte memcpy at `0x140077f71..0x140077f85`
  (`field.cleared_state_offset = 0x80`,
  `field.cleared_state_length = 0x348`).
- The coin field `0x70c0` is extracted from the shop purchase deduction
  sequence at `0x14015a660`:
  `mov eax,[rsi+0x70c0]; ...; sub ecx,edx; mov [rsi+0x70c0],ecx`. Other
  coin read/write sites (`0x140213207`, `0x1402b5bcb`, `0x14021320d`, etc.)
  corroborate the same offset.
- `slash_prefix_1207` also needs the standalone `/clearchat` literal at
  `0x142218338` (`slash.clearchat_string`), which immediately precedes the
  multiplayer command table in `.rdata`; the harvester selects the unique
  NUL-terminated `/clearchat` occurrence in `.rdata`.
- `/test`'s owner byte is at `client+0x3790`; the gate pattern at
  `0x14014c86c`/`0x14014c873` gives `field.test_owner = 0x3790` and
  `test_realm.owner_gate = 0x14014c873`.
- `/time`'s dispatcher arm at `0x140069bd8` calls `0x1400ddfb0`
  (`time.set_function`); inside that function the `test dil,dil; je` gate at
  `0x1400de321`/`0x1400de324` is `unlock.time_set_permission`.

### Client struct fields

Fields used by the patched stubs were found by inspecting the stock instruction
that reads or writes them; the harvester matches that instruction (with
wildcarded displacement) and reads the displacement:

| field | 1207 offset | evidence / harvester anchor |
|---|---:|---|
| connection/parser state | `0x39c8` | `cmp dword [client+0x39c8],-1` at `0x140038e17` and `0x14006880a` |
| creative/operator mode | `0x5ec8` | operator/day/time gates at `0x140068b9a`, `0x140068e7f`, `0x140068eb2` |
| operator record latch | `0x5ecb` | creative gate compare at `0x1402f311e` |
| operator flag | `0x5eca` | `cmp byte [rdx+0x5eca],0` at `0x140068ba6` |
| operator/admin level | `0x5ec8` | `operator` wire value (PBOPER arm); live `op:true` sets it; speed-command checks it for admin-only `/speed` |
| operator/admin level | `0x5ec8` | `operator` wire value (PBOPER arm); live server `op:true` sets it; speed-command checks it for admin-only `/speed` |
| test owner | `0x3790` | `cmp byte [rcx+0x3790],0` at `0x14014c86c` |
| time permission | `0x3878` | `cmp byte [rax+0x3878],1` at `0x140068ec0` |
| Magic Mirror capability | `0x3bc0` | `/tpa`, `/visit`, friends-panel gates above |
| home mirror state / realm discriminant | `0x3bc8` | `cmp dword [rsi+0x3bc8],1` at `0x140069d61`; live diff shows 1 in Hall, 0 in Home (speed-command uses 1=Hall) |
| fly capability | `0xee11` | `/fly` handler at `0x14006e3b3` |
| fly toggle | `0xe6e1` | `/fly` handler at `0x14006e3c3` / `0x14006e3cf` |
| spectator flag | `0x5ec9` | `sete byte [rcx+0x5ec9]` at `0x1402aa738` |
| health | `0xe67c` | `/heal` handler at `0x14006dea3` / `0x14006deb4` |
| speed stat | `0xe6c4` | `movss [rsi+0xe6c4],xmm1` at `0x14022c999` |
| coins | `0x70c0` | coin deduction sequence at `0x14015a660` |
| spawn point (x,y,z) | `0xeadc` | `/spawnpoint` store at `0x14006a3a4` (z at `+0xeae4`) |
| position (x,y,z) | `0xe628` | teleport stores at `0x140077efa` and `/spawnpoint` load at `0x14006a39d` |
| previous position | `0xe634` | teleport stores at `0x140077f13` |
| velocity | `0xe640` | teleport zero store at `0x140077f2c` |
| cleared state base/length | `0x80` / `0x348` | teleport `lea [rsi+0x80]` + `mov r8d,0x348` before `memcpy` at `0x140077f71` |

### String tables and catalog anchors

The string tables are arrays of 16-byte `(pointer, length)` records in
`.rdata`. The harvester scans all consecutive valid pairs and selects tables by
their content invariants, then reports each table's VA, file offset, count and
decoded entries. Known 1207 values:

- `table.help` at `0x141f394b0` (file offset `0x1f370b0`), 78 syntax/description
  pairs = 156 strings. The command help handler loads it at `0x14007da00`
  (inside `0x14007d9c0`); a second identical copy exists at `0x1421589f0`
  (`table.help_duplicate`) and is referenced elsewhere. The harvester selects
  the lower-address copy and records both.
- `table.multiplayer` at `0x142218348` (file offset `0x2215f48`), 13 command
  names; `slash.clearchat_string` at `0x142218338` is the standalone
  `/clearchat` literal immediately before it.
- `table.summon` at `0x141f366b0` (file offset `0x1f342b0`), 36 names, xref at
  `0x1400668d7` in the legacy summon branch; its 36-entry copy
  `table.summon_duplicate` is at `0x14221a9c8` (file offset `0x22185c8`),
  referenced at `0x1411e36ef` for command completion.
- `table.death_cause` at `0x141fb3f10` (file offset `0x1fb1b10`), 42 labels;
  the `DeathCause` enum name is referenced at `0x140caf7b8` and the matcher is
  at `0x140cb1000`.
- `table.model_keys` at `0x1421bdc78` (file offset `0x21bb878`), 161 names,
  referenced at `0x140faeb39`.
- `table.mob_rules` at `0x141fa4c60` (file offset `0x1fa2860`), 9 field names,
  passed with the `MobRules` type at `0x140ab2578`.
- `table.item_names` at `0x1422043f8` is the item name/token literal marked by
  `stickStickcoalCoalappleApple`. The item registry initializer is
  `0x1410ad700..0x1410b94aa` (`item.registry_init_start/end`), found from the
  `"item ids out of order"` assertion xref at `0x1410b8f57` and `.pdata`.
- `block.constructor_start = 0x1410c1b90` is the function containing the
  initial `air`/`Air` record builder at `0x1410c1bff`; the bounded probe stop
  `block.constructor_stop = 0x1410d4cdd` is the call immediately before
  name-to-index map construction.

The existing catalogue scripts remain the place to regenerate the detailed
catalogues after changing their build pin and bounds:

- `_re/item_catalog.py` scans RIP-relative `lea` targets inside the item
  initializer to tokenise the item string literal and models numeric records,
  material tables and late flower/tool/cosmetic records. It also pins several
  record-table/literal addresses (`0x1421cad28`, `0x141fa5360`, `0x142205080`,
  `0x142208fc0`, etc.); the harvester covers the initializer range and item
  string table start, so review those additional constants if the item layout
  changed.
- `_re/entity_catalog.py` checks the four entity string tables above and the
  summon duplicate copy; `_re/entity_kinds.py` uses bounded Unicorn emulation
  of the summon/death matchers (`0x140ef8b05`, `0x140ef97a5`, `0x14006687c`,
  `0x140066a9d`, `0x1400668c9`, `0x140cb1000`), with expected outputs
  documented in `docs/ENTITIES.md`.
- `_re/block_constructor_probe.py` runs the block registry constructor in
  Unicorn with modeled helpers; its internal probe addresses and helper stubs
  are documented in `docs/BLOCKS.md` and still need manual review if the
  constructor code changes. The harvester supplies its start/stop anchors.
- `_re/command_catalog.py` checks the help and multiplayer tables against
  `docs/COMMANDS.md`; its file offsets are the `offset` fields of
  `table.help` and `table.multiplayer` in the harvest JSON.

## Mod constant mapping

| module | constants / patches | harvest anchors |
|---|---|---|
| `unlock_1207.py` | `SCALAR_PATCHES` command gates | `unlock.operator_block_creative`, `unlock.operator_block_flag`, `unlock.day_night_creative`, `unlock.time_weather_mode`, `unlock.time_weather_permission`, `unlock.visit_mirror`, `unlock.local_dispatch_in_test_realm` |
| `unlock_1207.py` | creative inventory gates (`mode` .. `gate-13`, `gate-operator`) | `creative_inventory.gates[0..13]` (order matches address order; `gates[13]` is the operator gate) |
| `unlock_1207.py` | `time-set-permission` | `unlock.time_set_permission` |
| `unlock_1207.py` | `creative-inventory-item-arm` | `creative_inventory.item_arm` |
| `unlock_1207.py` | `WHITELIST_TABLE`, `WHITELIST_ENTRIES`, `WHITELIST_GIVE_ARM`, `WHITELIST_DENY_ARM` | `creative_inventory.item_table`, `creative_inventory.item_count`, `creative_inventory.give_arm`, `creative_inventory.deny_arm` |
| `unlock_1207.py` | `TEST_REALM_PATCHES` | `test_realm.owner_gate` |
| `build_pbmod.py` | `tpa_unlocker` patches | `tpa.handler_mirror_gate`, `tpa.send_helper_mirror_gate`, `tpa.handler_offline_branch_gate`, `visit.helper_mirror_gate`, `tpa.home_mirror_gate`, `friends.panel_flag`, `friends.panel_gate` |
| `tp_bridge_1207.py` | `HOOK`, `CONNECTED`, `OFFLINE`, `TELEPORT`, `DONE` | `chat.tp_hook`, `chat.tp_connected`, `chat.tp_offline`, `tp.teleport_routine`, `chat.epilogue`; cave `cave.text` |
| `v_bridge_1207.py` | `HOOK`, `CONNECTED`, `OFFLINE`, `SEND`, `DONE` | `dispatcher.v_hook`, `dispatcher.v_connected`, `dispatcher.v_offline`, `v.send`, `dispatcher.v_done`; cave `cave.pdata` |
| `summon_unlock_1207.py` | `HOOK`, `DOT_HOOK`, fixups | `summon.hook`, `chat.summon_dot_hook`, `summon.handler`, `dispatcher.epilogue`, `chat.unavailable_emitter`, `table.summon`, `chat.formatter`, `chat.summon_dot_resume`, `chat.epilogue`; caves `cave.rdata` (+ `0x40` for dot stub) |
| `god_mode_1207.py` | `CHAT_HOOK`, `DAMAGE_HOOK`, `DAMAGE_RESUME`, fixups | `chat.god_hook`, `god.damage_hook`, `god.damage_resume`, `chat.printer`, `chat.epilogue`, `heal.max_health`, `chat.summon_dot_hook`, `chat.speed_hook`; cave `cave.data`; embedded `field.health` |
| `speed_1207.py` | `CHAT_HOOK`, `STAT_HOOK`, `STAT_RESUME`, fixups | `chat.speed_hook`, `speed.stat_hook`, `speed.stat_resume`, `chat.printer`, `chat.epilogue`, `chat.slash_target`, `chat.summon_dot_hook`; cave `cave.tls`; embedded `field.speed_stat` |
| `slash_prefix_1207.py` | `HOOK`, stub bases, baked targets/fields | `chat.slash_hook`, `slash.mode_apply`, `slash.clearchat_string`, `dispatcher.entry`, `chat.epilogue`, `chat.printer`, `chat.tp_hook`, `chat.slash_target`; caves `cave.xdata` and `cave.idata`; embedded `field.spectator`, `field.coins`, `field.spawn_point`, `field.position`, `field.prev_position`, `field.velocity`, `field.cleared_state_offset`, `field.cleared_state_length` |

## 1207 anchor reference

Generated from `python _re/harvest_offsets.py --exe <1207>\Pebble.exe --verify-1207`;
all 112 anchors below matched the installed 2026121207 build.

| anchor | 1207 value | derivation / locator |
|---|---:|---|
| `cave.text` | `0x141e802f0` | .text VA + VirtualSize |
| `cave.text.spare` | `0x110` | .text raw size - VirtualSize |
| `cave.data` | `0x141f182a0` | .data VA + VirtualSize |
| `cave.data.spare` | `0x160` | .data raw size - VirtualSize |
| `cave.rdata` | `0x1424bd610` | .rdata VA + VirtualSize |
| `cave.rdata.spare` | `0x1f0` | .rdata raw size - VirtualSize |
| `cave.pdata` | `0x142544a48` | .pdata VA + VirtualSize |
| `cave.pdata.spare` | `0x1b8` | .pdata raw size - VirtualSize |
| `cave.xdata` | `0x1426d8e64` | .xdata VA + VirtualSize |
| `cave.xdata.spare` | `0x19c` | .xdata raw size - VirtualSize |
| `cave.idata` | `0x1426df25c` | .idata VA + VirtualSize |
| `cave.idata.spare` | `0x1a4` | .idata raw size - VirtualSize |
| `cave.tls` | `0x1426e0010` | .tls VA + VirtualSize |
| `cave.tls.spare` | `0x1f0` | .tls raw size - VirtualSize |
| `chat.slash_hook` | `0x140038e0f` | chat submit cluster pattern |
| `field.connection_state` | `0x39c8` | cmp dword [client+disp], -1 in chat cluster |
| `chat.tp_hook` | `0x140038e17` | chat cluster +8 |
| `chat.tp_offline` | `0x14003b791` | je target at tp hook |
| `chat.tp_connected` | `0x140038e24` | chat cluster +0x15 |
| `chat.god_hook` | `0x140038e24` | chat cluster +0x15 |
| `chat.speed_hook` | `0x140038e29` | chat cluster +0x1a |
| `chat.summon_dot_hook` | `0x140038e32` | chat cluster +0x23 |
| `chat.summon_dot_resume` | `0x140038e3d` | chat cluster +0x2e |
| `chat.formatter` | `0x140deefd0` | call target in plain-chat path |
| `chat.epilogue` | `0x14003e75f` | jmp target after dispatcher call |
| `chat.slash_target` | `0x14003b7a3` | je target for '/' input |
| `dispatcher.entry` | `0x1400685e0` | call target from slash dispatch target |
| `dispatcher.v_hook` | `0x14006880a` | v-route pattern in dispatcher |
| `dispatcher.v_offline` | `0x140069e7e` | je target at v hook |
| `dispatcher.v_connected` | `0x140068817` | v-route pattern +0x0d |
| `unlock.operator_block_creative` | `0x140068ba4` | jne after cmp cl,1 in operator block |
| `field.creative_mode` | `0x5ec8` | cmp byte [client+disp],0 for /time,/weather |
| `unlock.operator_block_flag` | `0x140068bad` | je after operator flag compare |
| `field.operator_flag` | `0x5eca` | cmp byte [client+disp],0 in operator gate |
| `unlock.day_night_creative` | `0x140068e86` | je after creative flag compare for /day,/night |
| `unlock.time_weather_mode` | `0x140068eb9` | je after creative flag compare for /time,/weather |
| `unlock.time_weather_permission` | `0x140068ec7` | jne after permission byte compare for /time,/weather |
| `field.time_permission` | `0x3878` | cmp byte [client+disp],1 for /time,/weather |
| `unlock.visit_mirror` | `0x14006a093` | je after mirror compare in /visit arm |
| `field.mirror_capability` | `0x3bc0` | cmp byte [client+disp],0 in friends panel |
| `unlock.local_dispatch_in_test_realm` | `0x140068f50` | je after test-realm predicate call |
| `tpa.home_mirror_gate` | `0x140069d68` | je after home mirror-state compare |
| `field.home_mirror_state` | `0x3bc8` | cmp dword [client+disp],1 in /home gate |
| `summon.hook` | `0x14006957b` | jne after /friend,/unmute comparisons |
| `dispatcher.epilogue` | `0x14006c761` | dispatcher epilogue pattern |
| `dispatcher.v_done` | `0x1400704d7` | je target in dispatcher epilogue |
| `tpa.handler` | `0x1400df810` | call target in /tpa dispatcher arm |
| `tpa.handler_mirror_gate` | `0x1400df830` | jne after mirror compare in tpa handler |
| `tpa.handler_offline_branch_gate` | `0x1400df959` | je after mirror compare in tpa offline branch |
| `tpa.send_helper_mirror_gate` | `0x1400dff12` | jne after mirror compare in tpa send helper |
| `tpa.send_helper` | `0x1400dfee0` | function containing tpa send-helper gate |
| `visit.helper_mirror_gate` | `0x1400e00bd` | cmp byte [client+disp],1 ; jne in visit helper |
| `visit.helper` | `0x1400e00b0` | function containing visit-helper gate |
| `friends.panel_flag` | `0x1402c545d` | movzx byte [client+disp] in friends panel |
| `friends.panel_gate` | `0x1402c83e8` | cmp byte [client+disp],0 in friends panel |
| `test_realm.owner_gate` | `0x14014c873` | je after owner byte compare |
| `test_realm.function` | `0x14014c860` | function containing test-realm owner gate |
| `field.test_owner` | `0x3790` | cmp byte [client+disp],0 in test-realm gate |
| `time.set_function` | `0x1400ddfb0` | call target in /time dispatcher arm |
| `unlock.time_set_permission` | `0x1400de324` | je after test dil,dil in /time set function |
| `creative_inventory.function` | `0x1402f3010` | function containing unavailable-message xref |
| `creative_inventory.item_arm` | `0x1402f312b` | item lookup pattern |
| `creative_inventory.item_table` | `0x141f2f214` | lea rcx,[rip+disp] target in item lookup |
| `creative_inventory.give_arm` | `0x1402f314b` | instruction after jmp rax in item lookup |
| `creative_inventory.deny_arm` | `0x1402f330e` | ja target in item lookup |
| `creative_inventory.item_count` | `0xce` | cmp eax, imm ; count = imm + 1 in item lookup |
| `creative_inventory.gates` | 14 sites (`0x1402f306d`..`0x1402f3125`) | conditional branches to refusal block `0x1402f32a0` |
| `field.operator_latch` | `0x5ecb` | cmp byte [client+disp],0 before item lookup |
| `tp.teleport_routine` | `0x140077e20` | call target for coordinate teleport in dispatcher |
| `summon.handler` | `0x1400651d0` | call target for /summon in dispatcher |
| `field.health` | `0xe67c` | mov [client+disp],eax in /heal handler |
| `heal.max_health` | `0x1400c61d0` | call target inside /heal handler |
| `god.damage_hook` | `0x1401fe480` | function containing damage function signature |
| `god.damage_resume` | `0x1401fe486` | first three pushes overwritten by damage hook |
| `field.spectator` | `0x5ec9` | sete byte [client+disp] in game-mode state applier |
| `slash.mode_apply` | `0x140268ce0` | call target after spectator update |
| `field.fly_capability` | `0xee11` | cmp byte [client+disp],0 in fly handler |
| `field.fly_toggle` | `0xe6e1` | xor/load/store in fly handler |
| `field.position` | `0xe628` | movss stores in coordinate teleport routine |
| `field.spawn_point` | `0xeadc` | qword store [client+disp] in /spawnpoint handler |
| `field.coins` | `0x70c0` | coin subtract sequence in shop purchase path |
| `field.prev_position` | `0xe634` | second movss store group in coordinate teleport routine |
| `field.velocity` | `0xe640` | zeroed qword store in teleport routine |
| `field.cleared_state_offset` | `0x80` | lea rcx,[client+disp] before state clear memcpy |
| `field.cleared_state_length` | `0x348` | mov r8d,imm before state clear memcpy |
| `field.speed_stat` | `0xe6c4` | movss [client+disp],xmm1 in speed stat store |
| `speed.stat_hook` | `0x14022c999` | speed stat store instruction |
| `speed.stat_resume` | `0x14022c9a1` | instruction after speed stat store |
| `chat.unavailable_emitter` | `0x140069a01` | xref to unavailable-command message |
| `chat.printer` | `0x14021c670` | call target inside unavailable-command emitter |
| `v.send` | `0x1411a1a70` | send-function prologue pattern |
| `table.help` | `0x141f394b0` | string table help |
| `table.help.count` | `0x4e` | help table pairs |
| `table.help_duplicate` | `0x1421589f0` | string table help_duplicate |
| `command.help_handler` | `0x14007d9c0` | function containing help-table xref |
| `table.multiplayer` | `0x142218348` | string table multiplayer |
| `table.multiplayer.count` | `0xd` | multiplayer table entries |
| `slash.clearchat_string` | `0x142218338` | standalone NUL-terminated /clearchat literal in .rdata |
| `table.summon` | `0x141f366b0` | string table summon |
| `table.summon_duplicate` | `0x14221a9c8` | string table summon_duplicate |
| `table.summon.count` | `0x24` | summon completion table entries |
| `table.death_cause` | `0x141fb3f10` | string table death_cause |
| `table.death_cause.count` | `0x2a` | death-cause table entries |
| `table.model_keys` | `0x1421bdc78` | string table model_keys |
| `table.model_keys.count` | `0xa1` | model-key table entries |
| `table.mob_rules` | `0x141fa4c60` | string table mob_rules |
| `table.mob_rules.count` | `0x9` | MobRules field entries |
| `table.item_names` | `0x1422043f8` | item name/token literal marker |
| `item.registry_init_start` | `0x1410ad700` | function containing 'item ids out of order' xref |
| `item.registry_init_end` | `0x1410b94aa` | end of item registry initializer from .pdata |
| `block.constructor_start` | `0x1410c1b90` | function containing initial air/Air record builder |
| `block.constructor_stop` | `0x1410d4cdd` | call before block name-to-index map construction |

## Limitations

- Locators are semantic patterns, not a full decompiler. If an update changes
  the instruction sequence, the harvester reports the first failed anchor; use
  the 1207 disassembly evidence above (or Binary Ninja / Ghidra) to update that
  pattern in `_re/harvest_offsets.py`.
- A `CHANGED` value must still be sanity-checked: the pattern resolved uniquely,
  but a new code path could reuse the same instruction shape elsewhere.
- Hash-pinned catalogue generators still require updating their own
  `BUILD_SHA256` and internal bounds; the harvester covers the main addresses
  and tables but does not rewrite those scripts.

### Local chat notice mod (1207)

- `chat_notice_1207.py`: stub in `.reloc` padding at `0x142705f98` (104 bytes
  available; mapped executable by the mod), hook at `0x1402a56c9` (the `error`
  message arm of the server-message dispatcher, original
  `48 8b 84 24 f8 00 00 00`), local chat printer `0x14021c670`, dealloc
  `0x1413541b0`, next message loop `0x14029f640`. Marker
  `0x01 0x02 <color> <text>` is rewritten in place to UTF-8 section-sign +
  `<color><text>` and printed locally. A helper in PE-header slack at
  `0x140000380` handles marker `0x01 0x03` by calling the local summon handler
  `0x1400651d0` with the single argument `snowman`, after checking the realm
  discriminant at `client+0x3bc8 == 1` (Hall/hub); outside the Hall it only
  consumes the marker.
- `v_bridge_1207.py` `/v` stub moved to PE header slack at `0x140000318` so
  `.reloc` padding is available for `chat-notice`. Memory-patch mode maps the
  header page executable; `--copy` mode only needs it for `/v`.

### Styled chat format mod (1207)

- `styled_chat_1207.py`: stub in zero `.rdata` space at `0x14221b490`
  (executable via `summon-unlocker`), hook at `0x140268bb6` (after the styled
  chat entry memcpy, original `49 8d 54 24 01` = `lea rdx,[r12+1]`), resume
  `0x140268bbb`, Rust allocator `0x1413541a0`, dealloc `0x1413541b0`.
  Entry layout: text String cap/ptr/len at `+0x00/+0x08/+0x10`, from-name
  String at `+0x18/+0x20/+0x28`, look flag/value at `+0x30/+0x34`, style at
  `+0x39`, friends/prefix selector at `+0x38`. The hook rewrites both Strings,
  sets `+0x38 = 1`, and frees the old buffers.
- `0x14109bbf8`: six-byte `je` in `0x14109b730` (`0f 84 b2 00 00 00`) that
  gates section-sign color parsing; NOPed to `90` x6 by `styled-chat-format`.
- Chat renderer offsets used during verification: layout builder
  `0x14018d0d0` (prefix strip at `0x14018dffd`/`0x14018e034`), draw function
  `0x140db9110`, portrait draw helper `0x140cfc960`, from-name draw
  `0x140cfe360`, separator `0x140cfbd30` / separator string `0x141fb6ad0`,
  text draw `0x14109b730`.

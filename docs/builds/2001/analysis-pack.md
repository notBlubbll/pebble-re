# 2001 analysis pack (shared)

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2001\Pebble\Pebble.exe`
(SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`,
54,460,928 bytes, PE timestamp 2026-12-20 21:16:46 UTC, image base `0x140000000`,
`SizeOfImage = 0x33F7000`).
Reference: 1602 build `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe`
(SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`).

The pack itself (Binary Ninja database, Rust source map, module plan, name pools)
is a working set under `%TEMP%\opencode\bn-2001\` and is not checked in; this
file is its summary. The 2001 `.bndb` is warm - opening it needs no analysis.

> **Status 2026-12-21, 13:50:** the working set no longer exists - the PC restart at
> 11:33 wiped `%TEMP%\opencode\bn-2001\` (the `.bndb` and every file in the table
> below). It is deliberately **not** rebuilt: the 2001 client is about to be replaced
> by a newer build. Until then use the Ghidra 2001 database (`_re/ghidra_proj`,
> queried with `_re/ghidra.py`) or a fresh Binary Ninja analysis of the exe
> (`_re/bn.py`, about 40 s, copied to your own temp path); the "do not start another
> full analysis" rule below applied only while a shared database existed. The
> addresses in the `docs/builds/2001/` documents are unaffected (they were verified
> against the exe). For the next client build follow `docs/tooling/UPDATING.md`.

## Contents

| file | contents |
|---|---|
| `Pebble-2001.bndb` | Binary Ninja database, 54,460,928 bytes, full auto-analysis complete |
| `rust_source_map_2001.json` | Rust source map from panic `Location` statics, same schema as `_re/rust_source_map.json` |
| `modules_plan_2001.txt` | `rust_decompile_modules.py plan --all` output for the 2001 module map |
| `pe_sections_2001.md` | PE section table, caves/spares, zero-padding families, 1602 deltas |
| `name_pools_2001.md` | Message/field name pools + command tables with 2001 VAs and diff vs 1602 |
| `key_functions_2001.md` | 1602 key functions relocated into 2001 (source-map name / size / LCS), confidence |

## How to use the BN database

The database is warm - opening it needs no analysis. Query it **read-only, one
query at a time**, or copy it first if you need to modify it.

Through the `bn` plugin tools in Code Mode:

```js
await tools.bn.open({ path: "C:\\Users\\User\\AppData\\Local\\Temp\\opencode\\bn-2001\\Pebble-2001.bndb" })
await tools.bn.hlil({ addr: "0x140AC0EB0" })
await tools.bn.xrefs({ addr: "0x142E597A0" })
await tools.bn.stop()
```

Or with the repo HTTP server:

```powershell
& "$env:LOCALAPPDATA\Programs\Vector35\BinaryNinja\plugins\python\python.exe" `
    _re\bn_server.py "C:\Users\User\AppData\Local\Temp\opencode\bn-2001\Pebble-2001.bndb" --port 8101 --no-analysis
# GET /funcs?q=... /hlil?addr=0x... /xrefs?addr=0x... /strings?q=... /disasm?addr=0x... /dump?addr=0x...&out=...
```

Do **not** start another full analysis of the 2001 build - this database already
has one.

### How the database was produced (caveats)

Full auto-analysis completed on the fifth attempt. Four earlier runs failed:
two access-violation crashes in `binaryninjacore.dll` under memory pressure, one
run killed by an OpenCode server restart, one crash with 4 worker threads. The
successful run used `analysis.limits.workerThreadCount = 2`,
`analysis.correlatedMemoryValuePropagation = false` and
`max_function_size_for_analysis = 0x400000`, and took ~2h45m on this loaded
machine. Because of the function-size cap, a `.text` function larger than 4 MB
may be left unanalyzed (none of the key functions below are that large).
56,312 functions were present when the session was queried; `.pdata` has 53,718
entries.

## Rust source map: 1602 vs 2001

Same rustc commit `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf` (Rust 1.100.1).

| metric | 1602 | 2001 |
|---|---:|---:|
| `Location` statics | 12,246 | **12,848** |
| unique panic sites | 10,626 | 11,204 |
| code references | 25,026 | 27,009 |
| `.pdata` functions | 49,595 | 53,718 |
| labelled functions | 6,665 | 7,218 |
| source files (all) | 1,029 | 1,083 |
| first-party files | 314 | 358 |
| third-party files | 592 | 600 |
| std files | 123 | 125 |
| third-party crates | 94 | 95 |

47 new first-party source files (e.g. `src/language.rs`, `src/works.rs`,
`src/multiplayer/op_commands.rs`, `src/multiplayer/pantry.rs`,
`src/multiplayer/player_market.rs`, `src/controller/*`, `src/pixel_actors.rs`,
`src/startup/package.rs`); 2 first-party files gone (`src/dims/liminal.rs`,
`src/shellboat/hull.rs`). Module map: 7,218 labelled -> 8,408 of 53,718 functions
(+1,190 inferred by address); 1602 was 6,665 -> 7,709 of 49,595 (+1,044).

## Module plan

`913 module(s)` in the 2001 map, `299` of them first-party `src/**` paths
(1602: 250 first-party modules). `src/world.rs` alone has 650 functions.

## PE layout

`.text` grew from 0x22A2F70 to 0x25E1110 (+0x33E1A0); `SizeOfImage` 0x2B8F000 ->
0x33F7000. Section deltas are **not uniform** - do not translate a 1602 address
by a constant. Cave/spare per section (2001): `.text` `0x1425E2110`/0xF0,
`.data` `0x14267B940`/0xC0, `.rdata` `0x14313F8D0`/0x130, `.pdata`
`0x1431DD710`/0xF0, `.xdata` `0x1433C5B54`/0xAC, `.idata` `0x1433CC2FC`/0x104,
`.tls` `0x1433CD010`/0x1F0, `.rsrc` `0x1433DC580`/0x80, `.reloc`
`0x1433F67E0`/0x20. The `.reloc` mapped zero tail is `0x1433F6800..0x1433F7000`
(0x800); the mapped-but-not-file-backed tail is `0x1433F0200..0x1433F7000`
(0x6E00). The 1602 `.rdata` zero run at `0x14262E3F3` (run
`0x14262DEC9`, length 0x757) has a size-class analogue at `0x14270FD29`
(length 0x787) - matched by position/size, not proven.

## Name pools (diff summary)

Method: packed name runs are located, then every 16-byte `(pointer, length)`
record pointing into them is decoded. Message names and field names share the
packed runs, so one token set mixes both. A name that is not referenced
anywhere is invisible.

- Client message/field pool: 1602 `0x14237D8A0..0x14237E1D9` -> 2001
  `0x142E56420..0x142E5701D`. 92 -> 108 referenced tokens, overlap 80.
  - added (28): `after at count fan filled local mailbox motion op_where
    operator order p pantry_stock platform player_lead pose revision set slot
    slots stacks state to token traits unit view work`
  - removed (12): `book coins data height item items letter n pages painting
    request title`
- Server tag pool: 1602 `0x14237F1E0..0x14237F8B3` -> 2001
  `0x142E597A0..0x142E59FBA`. 131 -> 157 referenced tokens (100% coverage),
  overlap 130.
  - added (27): `blocks_refused book_available deck_impact dungeon_volley
    fair_workers fishing_bite fishing_line home_rejected letter_available
    market_board op_cleared op_dimension_ready op_done op_given op_healed
    op_inv_ask op_inv_slot op_inv_view op_samples_ready op_summoned
    painting_available personal_saved sleepers traveler_created work_content
    work_ready work_unavailable`
  - removed: `operator` (the string moved into the client pool - it is not gone
    from the vocabulary)
- Server tag table: `0x14237F8B8` (158 entries) -> `0x142E59FC0` (190 entries).
- Multiplayer command table: `0x1425119F8` (13 entries) -> `0x14276E3F0`
  (12 entries) - `/realm` is gone. 2001 adds an operator command table at
  `0x1426ADE40` (14 entries): `/help /test /clear /gamemode /gm /give /tp
  /teleport /spawn /time /day /night /weather /clearchat`.
- No "renamed" tag is proven: a rename appears as one removed + one added string;
  `name_pools_2001.md` lists heuristic rename candidates (shared prefix/suffix)
  for the field pools, none strong enough to assert for the message tags.

## Key functions (1602 -> 2001)

Full table and per-key detail in `key_functions_2001.md`.

| key | 1602 | 2001 candidate | confidence |
|---|---:|---:|---|
| S=8 preview world start | 0x1410D7F40 | 0x140832FF0 | high (same panic name, size x0.99, LCS 13) |
| startup Hall world | 0x14118BF30 | 0x140DD6900 | high (size x1.00, LCS 16) |
| mob damage core | 0x140CE2110 | 0x140AC0EB0 | high (same panic name, size x1.02) |
| teleport routine | 0x14006F1C0 | 0x14007A310 | medium (size x1.12; `TELEPORT_CLEAR_PATTERN` hit at 0x14007C4DD inside it) |
| dispatch/chat cluster | 0x14003FB60 | 0x14019AA20 (alt 0x14004B320) | low |
| portal preview range start | 0x140197E40 | 0x14032A000 | low |
| S=8 preview world end | 0x1410DB41D | 0x140836790 | low |
| splash thread | 0x140600C60 | 0x141929290 | low |
| main update 0x14007DBC0, portal preview 0x140196E40, destination->world 0x140199F30, spawner 0x140CD6670, sign editor 0x1415B1E10, signs-session init 0x1415B0700, damage/death 0x1402A2BD0 | | unresolved | - |

Unresolved keys are addresses that fall in unlabelled 1602 functions; resolving
them needs the BN database (xrefs from anchor strings) rather than the source map.

### Open disagreements

These addresses are reported differently by different 2001 passes. Both values
are kept here; neither is resolved by guesswork.

| thing | this pack | other finding | note |
|---|---|---|---|
| mob damage core | **0x140AC0EB0** (high) | 0x140AC82F0 (`entities.md`) | .pdata: 0x140AC0EB0 is inside `0x140ABFEB0..0x140AC82E2`; 0x140AC82F0 starts `0x140AC82F0..0x140AC948F` |
| teleport routine | **0x14007A310** (medium) | 0x14007C050 (`commands-anchors.md`) | .pdata: 0x14007A310 is inside the chat-submit function `0x140079310..0x14007B9D2`; 0x14007C050 starts `0x14007C050..0x14007C944` and is the routine the tp stub calls |
| friends panel function | 0x1403FE870 (matched, 0.845) | 0x1403FF870..0x14040BF52 (proposed correction) | .pdata + HLIL: `0x1403FE870..0x14040AF52` is one function whose HLIL renders the "Social" panel; the proposed range is +0x1000 at both ends and is not a function boundary |

## Byte-pattern anchors that still resolve in 2001

`harvest_offsets.py --exe <2001>` aborts on the first anchor (the chat submit
cluster pattern has 0 matches in 2001). Running its patterns individually
(repo code imported read-only) gives unique hits for `BLOCK_AIR_PATTERN`
`0x140CE5E7F`, `CREATIVE_CATALOGUE_PATTERN` `0x141A8E60E`, `CREATIVE_EARLY_PATTERN`
`0x140001820`, `HEALTH_RESET_PATTERN` `0x14030E9EC`, `LOCAL_TEST_DISPATCH_PATTERN`
`0x1403F6F1B`, `POSE_BUILDER_PATTERN` `0x140226484`, `TPA_HANDLER_GATE_PATTERN`
`0x140104477`, `VISIT_HELPER_GATE_PATTERN` `0x140104B3D`; two hits for
`SPAWN_RESPAWN_PATTERN` (`0x14010E400`, `0x140AC0480`); 30 for
`TELEPORT_CLEAR_PATTERN`. The chat cluster, send function, v-route, operator
gates, day/night, time/weather, max-health, mode-apply, speed-stat, damage,
teleport-stores, mirror, test-realm, tpa-send, friends, spectator, pose-motion,
spawn-point, coins, dispatch-epilogue and creative hard/range locators have 0
matches and must be re-derived for 2001.

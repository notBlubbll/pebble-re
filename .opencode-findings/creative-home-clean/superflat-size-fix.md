# The Creative Home on 2301: what the Superflat world is, why it was not "the whole world", and the fix (2026-12-26)

Target: client 2301 (`%TEMP%\opencode\Pebble-2301\Pebble\Pebble.exe`, SHA-256 `ec7ed143…a119d9`),
znw branch `creative-clean` (now `e2c99b0`), lab `cf1ta` / account `cflat1a`
(`testRealm=true;creativeHomeSuperflat=true` - what `profiles\dev.json` runs).

Tags: **OBSERVED** = read from an exe, a lab log, a debug log or a screenshot on this day;
**INFERRED** = deduced. Earlier reports in this folder (`flat-everywhere.md`, `one-biome.md`,
`no-creatures.md`) name the hook sites; where they disagree with this file, this file wins.

## 1. What `/creative` does on dev (OBSERVED)

The server lands the player's slot in the `flat-<id>` dimension but answers with the client's
private Test realm and streams no blocks for it:

```
S>C {"type":"joined","realm":{"kind":"dimension","key":".creative-test:00000000000000000000003026121811"},"seed":0,"terrain":8,"revision":0,"editable":true,"home_size":"streamed"}
S>C {"type":"mob_roles","realm":{…creative-test…},"authority":"","peers":["<player>"]}
C>S {"type":"get_block_snapshot","realm":{…creative-test…}}
S>C {"type":"block_snapshot_cells","realm":{…creative-test…},"revision":0,"cells":"","complete":true}
```

`src/ZnwPbServer.Core/Server/GameServer.Social.cs:390`:

```csharp
var superflatHome = nowCreative && _profile.CreativeHomeSuperflat;
if (superflatHome) { … joined["realm"] = Json.Obj(("kind", "dimension"), ("key", TestRealmClientKey));
    joined["seed"] = 0; joined["terrain"] = LegacyTerrain; … }
```

No `switch_test_realm` frames are sent. So the world is **entirely the client's own**: the
preview job `0x141509f60` takes its flat branch and calls the flat chunk-result wrapper
`0x1417aa3a0` (its only caller), i.e. `flat_world(&world, 12)` plus a result header.

## 2. Why it looked like "not the whole world" (OBSERVED)

The wrapper hard-codes the size 12 **twice**, and nothing else depends on it:

| site | bytes | instruction |
|---|---|---|
| `0x1417aa3ba` | `ba 0c 00 00 00` | `mov edx, 0xc` - the `size` of `call 0x1407fbeb0` (`flat_world(out, size)`) at `0x1417aa3bf` |
| `0x1417aa496` | `48 b8 07 00 00 00 0c 00 00 00` | `movabs rax, {7, 12}`, stored at `result+0x1940` |

`flat_world` loops `size x size` chunks (two 8 KB sections per chunk) and takes any size.
Stock world: 12 x 12 chunks = 192 x 192 blocks, **void all around** - not terrain. Player
poses in the lab server log (`pose_motion.position`), 05:22 run:

```
05:22:20  x=96.5  y=64  z=102.5      spawn, feet on the grass line
05:22:50  x=96.5  y=62.99  z=193.44  the edge (z = 192): falling
05:23:20  x=96.5  y=0  z=296.74      frozen like this until the client is closed
```

Screenshots `probe\cflat1a\shots\flat-before-walk.png` (flat green) and `flat-after-walk.png`
(only sky). With a render distance of 11 chunks (`settings.json` of `_re\local-profile`) the
edge is in view from the spawn.

Seven entry probes on candidate terrain producers (stream wrapper `0x14179bb00`, chunk probe
`0x141731030`, dims generator `0x141203d10`, full preview `0x141935e80`, record preview
`0x140d79ea0`, whole-world generator `0x14110c370`, dims preview builder `0x1417be8c0`)
counted **0** entries during a 140 s visit including the walk: the client generates nothing
beyond the patch, so no generator hook can extend it.

## 3. The fix (OBSERVED, live)

`flat_world.superflat_size` (jmp over `mov edx, 12`, handler writes `rdx`, `ACTION_SKIP`) and
`flat_world.superflat_header` (jmp over the 10-byte `movabs`, handler writes `rax = 7 | size << 32`).
Size 64 by default (`PEBBLE_FLAT_WORLD_SIZE`, clamped 12..128). Proof `creative-test-20261226071832`
(`cc-verify\creative_proof.ps1 -Route test`): **PASSED all checks**, 0 crash dumps:

```
test P3 counters at spawn: … superflat_builds=1 superflat_size=64 superflat_world_size=64 superflat_sections=32768
test P3 walk: spawn (96.5, 64.01, 102.5) -> end (96.5, 64, 296.7393), 194 blocks
test P5 walk: spawn (96.5, 64.01, 102.5) -> end (96.5, 64, 231.98022), 129 blocks   (builds 1 -> 1)
flat_world.superflat_header|tid=13820|size=64|world_size=64|sections=32768
```

The same 194-block walk that froze at y = 0 now ends on the grass at y = 64
(`flat-after-walk.png` of the 06:40 and 07:24 runs: grass to the horizon). The spawn stays at
`(96.5, 64, 102.5)`; the client does not rebuild the world on re-entry (the wrapper runs once
per process). Counters read before `/creative` show `superflat_builds=0`: sign-in never touches
the wrapper.

## 4. Creatures in that world (OBSERVED)

The simulation tick's critter call site `0x14035cd52` is **not reached** while the client is
in its Test world: `flat_world.no_creatures`' counters `ran` / `skipped` do not move for
65 to 140 s in three runs, and the client sends no `living_mobs` frame for that realm. The
server also sends `mob_roles` with `authority: ""` for it. `no-creatures.md` §0.1 ("it runs in
the Creative Home too") was a statement about the function's internals; the call site is skipped.
`flat_world.no_creatures` nevertheless names the world now, by the client's own test
(`byte [client+0xaf40] == 1`, realm id String `client+0xb520` / `+0xb528`, tag 2 at `+0xb510`).

## 5. The other route: the `flat-<id>` dimension (OBSERVED) - not a clean flat world

With `creativeHomeSuperflat=false;creativeHomeFlat=client` (lab `cf1hb` / `cflat1b`):

- `.creative` joins `{"kind":"dimension","key":"flat-<id>"}` with the marked seed
  (`18446706512181946182`). **No terrain producer is entered, walk included**; the record
  preview `0x140d79ea0` (`src/dims.rs:2771`) is entered once per join - it builds that
  dimension's world. `flat_world.dims_flatten` (tail of `0x141203d10`) therefore never fires
  there, and neither do the legacy hooks.
- What the client shows is the **Dimension Lab**: khaki mottled grass (the lab palette picked
  from the seed), a torch on a sandstone pillar at spawn, raised dark plateaus with dead trees
  beyond (`probe\cflat1b\shots\flat-before-walk.png`, `flat-after-walk.png`).
- **Sign-in gap**: a client that signs in while its slot is in that dimension gets
  `welcome`, a roster naming the dimension, and then **no `joined`** (05:27:58 - 05:35, twice);
  it stays on "Opening Home - Dusting off the blocks" (`world.png`) until something else
  signs it in. The server's sign-in path sends `joined` only through the `.creative` command
  path. `flat_world.no_creatures` does work there once inside (24 677 ticks skipped).

## 6. Lab notes (OBSERVED, not about the mod)

- With `creativeHomeSuperflat=true` every sign-in is landed in the Hall while the 2301 client
  asks `join home`. Two of ten sign-ins in that route this morning did not finish: one sat on
  its server screen with "Disconnected" (06:29, no `close` logged by the server), one on the
  "Opening Home - Dusting off the blocks" dialog with an empty bar (06:50, `world.png` of that
  run). The server frames were identical to the ones in the eight successful sign-ins, and no
  flat_world hook runs during a sign-in. (The two `cf1hb` sign-ins on the same dialog are the
  `joined` gap of section 5, a different cause.) `creative_proof.ps1` now restarts a dropped
  sign-in (reported as NOTE lines, counted in the verdict) and keeps the display on
  (`SetThreadExecutionState`): after 15 idle minutes Windows turns the display off, and typed
  commands were then not delivered (07:03 - 07:10, four attempts).
- `flat-everywhere.md` / the old README text "generates everything beyond the patch as ordinary
  terrain" was wrong: beyond the patch is void.

## 7. Open

- The sign-in drop above (server/client interaction, independent of this mod): the server
  could answer the client's `join home` with the Home instead of redirecting to the Hall.
- The `flat-<id>` route needs a server `joined` at sign-in and a different client hook
  (`0x140d79ea0`) if it is ever to be a clean flat world.

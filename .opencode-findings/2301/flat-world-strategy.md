# Flat world for the Creative Home — strategy (build 2301)
> **Resolution of "pending 7b" (2026-12-24; see `terrain-generator-pipeline.md` section 7b and
> `docs/builds/2301/terrain-generator.md` section 8.3):** the flat builder is the client's own
> private **Test world** (realm id `.creative-test:00000000000000000000003026121811`, the
> "Superflat" label) and its world-preview generator. No realm record selects it; the existing
> `switch_test_realm` -> `test_realm_changing` handshake does (C# server flag `TestRealm`; the
> client mod `test-realm` skips the owner gate). Route D therefore means: make the Creative Home
> the client's private Test world. D-prime (a generator-boundary redirect into `flat_world`) is
> the fallback. A live run of the Test world on our server is still outstanding.

**Question.** The user wants a REAL client-side flat world type for the Creative Home (the
dimension realm `/enter-creative` hands to a player). How should we go?

**Target.** `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`
(54,808,064 bytes, SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`);
2103 = `...\Pebble-2103\Pebble\Pebble.exe` (the build the user plays; counterpart addresses
from the pipeline report). All VAs below are **true VAs in 2301**; the Rust source map stores
VAs +0x1000 too high (map VA = true VA + 0x1000).

**Sources.** Round 1-4b findings (`origin/main:.opencode-findings/2301/flat-world-generator.md`);
`mods/flat_world/native/{mod.rs,manifest.json}` (znw); `src/ZnwPbServer.Core/Server/GameServer.World.cs`
+ `Config.cs` (znw); first live log `%TEMP%\opencode\cc-verify\flat-show.log` (11:31-11:38
2026-12-24), lab `%TEMP%\opencode\live-lab\flat1\logs\server-20261224-113141-572.log`,
screenshots `cc-verify\ui-shots\flat-{ground,above}.png`; sibling reports
`.opencode-findings/2301/terrain-generator-pipeline.md` (pipeline, section 7 flat builder) and
`dimension-parameters.md` (early corpus tabulation); own BN/HLIL/disassembly on the 2301 exe;
main-session evidence verified here (Superflat overlay `0x140047400`, lab wire strings,
lab palette strings).
Labels: **OBSERVED** = read from code/disasm/log/bytes; **INFERRED** = reasoned, not directly
quoted; **FROM LOG** = the live evidence.

---

## 10-line summary

1. Three ways exist to make the Creative Home flat: (A) record-only parameters — **impossible**
   for constant height (both generators are noise-driven and the dims Overworld height has a
   base-noise term independent of `relief`); (B) a client hook that rewrites blocks after
   generation (round-4 mod — works only on the generator it hooks, and fights the generator);
   (C) the server-streamed template (`flat = "stream"`, already shipped, finite 128x128);
   (D) **use the client's own flat builder** `0x1407fbeb0` (`flat_world`, worldgen.rs:47) /
   `0x1417aa3a0` (0x1988 chunk-result wrapper) — the real flat terrain generator, and the
   thing the client itself labels **"Superflat"** in its debug overlay.
2. **Recommended: route D** — prefer a server-selectable path into the client's flat builder if
   the sibling's section 7b shows a realm/frame reaches it; otherwise a native hook that
   **redirects the generator call to the flat builder** (or returns its 0x1988 chunk result at
   the generator boundary) for the marked Creative Home seed. Keep route C as the no-mod
   fallback. In one phrase: route D is **"make the Creative Home a Superflat world in the
   client's own terms"**.
3. Why the round-4 mod failed its first live test: the Creative Home is a **dims/custom realm**
   (`custom.kind = "overworld"`, `terrain: 8`), so the client generates it with the
   **dims generator `0x141203d10`**, kind 4 builder `0x1417b7430` — it never calls the legacy
   streaming generator `0x1412258c0` / fill `0x141091360` that the mod's three hooks target.
   The 11:31 run (znw `a4eb0d7`) predates the debug instrumentation, so `flat-show.log` has no
   hook lines; the screenshots show ordinary rolling dims hills, grey trees and ruins (H1).
4. The 2301 Overworld dims height function is `0x141715cb0` -> `0x14188d120` (OBSERVED, HLIL +
   disassembly): octave loop over `octaves` (u8, min(·,6); **0 -> NaN**), `noise_cells` (u8,
   max(1,·) << octave), `persistence` (f32, clamp [0,1]), `ridge` (f32 blend
   `n + ridge*(0.6 - 1.6|n| - n)`), then `mountains` (u8 enum + 2 payload bytes), then
   `arg4 = clamp01(0.55+norm)*shape + relief*norm` and a final base-noise term (`0x14188d120`,
   seeds `0x2ad`/`0x2ae`, scales `world/11`, `world/43`). **No parameter value gives constant
   height**: `relief: 0` kills only the relief term, the base noise stays.
5. `recipe.terrain.pattern` is a **13-variant** enum (`Natural`, `Stripes{bands,along_x}`,
   `FoldedStripes{width,folds,bend}`, `CrossingStripes`, `FaultedStripes{seams,offset}`,
   `ContourStripes{pitch}`, `VerticalStripes`, `WaterlineStripes`, `TicTacToe{repeats,rotation}`,
   `IslandGrid{step,lift}`, `HollowMoons{span,crust,openings}`, `Plates{thickness,clearance}`,
   `Spiral{turns,arms,rise,clockwise}`) — round 4 read a different 4-variant legacy enum.
   None is a flat mode. `solids` (`SolidSpacing{minimum_size,maximum_size,altitude_spread}`)
   and `block_grid` (`GridSpacing{horizontal,vertical}`) are feature-spacing options, null in
   all 8 corpus records; no literal block-palette route is proven. `recipe.palette` is only
   `Coordinated{hue, scheme}` (`scheme` = Analogous/Complementary/Monochrome) or `Free`.
6. `kind` selects one of 5 dims builders via a jump table at `0x142e080e0` on `desc+0x175`:
   0 -> `0x140d675c0`, 1 -> `0x140d6ded0` (Hell), 2 -> `0x140d6c1f0`, 3 -> `0x141208328`,
   4 -> `0x1417b7430` (Overworld). `void` (custom.kind) gives no base terrain (empty, not a
   flat floor); the built-in flat builder is reached from `0x140d79ea0` (dims.rs:2771) via
   `0x1417be8c0` (flat+features). The lab has wire frames (`BuildCarry` 3 fields, `LabCarry`
   2 fields), so a lab realm is plausibly a server-known realm in multiplayer — **pending 7b**
   whether a realm kind/frame selects it.
7. The client itself calls `flat_world` worlds **"Superflat"**: debug overlay `0x140047400`
   labels `Biome: ` "Superflat" (0x1426e8a95) by default, "Unclassified" or a biome name
   (table 0x1426e8a00: Plains, Snowy Forest, Redwoods, Desert, Snowy Plains, Autumn Forest, +2)
   when `*(client+0x29e0) == -1` (legacy seed world), and "Dimension" (0x1426e8a8c) when that
   field is not -1 (dimension-record world).
8. Ground levels disagree by one block: the client's flat builder tops out at **stone y=63**
   (air 64+, lab features stamped at y=64 -> feet y=64); the server template
   (`flat = "stream"`, `CreativeHomeLayers`) puts **grass at y=64** (feet y=65). Both routes
   must be aligned to one ground level; to keep the template's grass top, stamp dirt/grass
   (0xc0/0x100) at y=64 on the flat-builder result (or lower the template one block).
9. Route D is structurally cleaner than B: `flat_world` builds the exact World layout the
   engine expects (uniform sections, no 4096-u16 block arrays, no feature passes to overwrite)
   and `0x1417aa3a0` emits the same 0x1988 chunk-result layout as the legacy streaming
   generator, so a hook can replace the generator's output instead of patching it afterwards.
10. The debug-log hypotheses from round 4b: **H1 (dims generator) is supported** — realm record
    is `dimension` + `custom.kind: overworld`, `dimension_added`/`joined` seed
    `12441162122536432710` (bit 63 set), empty snapshot; H2/H3/H4 (seed transformed / wrong
    World / flatten wrote wrong thing) are excluded because the legacy hooks never ran. The
    instrumented run (`PEBBLE_FLAT_WORLD_DEBUG`) is still needed to see zero hook lines.
11. **Pending:** section 7b (what triggers the client's flat builder / whether a server can
    route a realm into it — the lab wire frames `BuildCarry`/`LabCarry` are being decoded by
    the sibling), the parameter-space sibling's final parser schema, and whether a record
    palette can reproduce the lab grass look (record palette is `Coordinated`/`Free`; the lab
    grass palette is a seed-hash pick from an internal 29-entry table, not a name).

---

## Decision: ranked routes

### D (RECOMMENDED) — use the client's own flat builder (`0x1407fbeb0` / `0x1417aa3a0`)

**Idea.** The game already contains a complete flat-world builder: `flat_world(out, size)` at
`0x1407fbeb0` (`src/worldgen.rs:47`) = bedrock y=0, stone y=1..63, air y=64..127;
`flat_world_with_features` at `0x1407fd660` adds 14 scattered features at y=64 (the dimension
LAB base); `0x1417aa3a0` wraps `flat_world(&world, 0xc)` into the 0x1988-byte chunk-result
layout. Either the server selects a realm/frame that reaches this builder (no mod), or a
native hook redirects the generator call into `flat_world` / `0x1417aa3a0` for the marked
Creative Home seed instead of flattening after generation. **Route D is "make the Creative
Home a Superflat world in the client's own terms"**: the client's debug overlay
(`0x140047400`, `sub_140047400__140047400.c` lines 115-151) prints `Biome: ` as **"Superflat"**
(string `0x1426e8a95`) by default — i.e. for worlds that are neither a legacy seed world
(`*(client+0x29e0) == -1`, labelled "Unclassified" or a biome name from table `0x1426e8a00`:
Plains, Snowy Forest, Redwoods, Desert, Snowy Plains, Autumn Forest, +2) nor a dimension-record
world (`*(client+0x29e0) != -1`, labelled "Dimension" at `0x1426e8a8c`) — which is exactly
what `flat_world` produces. OBSERVED in disassembly: default `r13 = &data_1426e8a80[0x15]`
("Superflat", len 9); `0x1400479af cmp qword ptr [r15+0x29e0], -1; je 0x14004853b` (legacy
branch -> "Unclassified"/biome), else `0x1400479bd lea r13, [0x1426e8a8c]` ("Dimension").

- **Evidence.** OBSERVED by sibling (`terrain-generator-pipeline.md` section 7): the three
  functions and their layouts; callers `0x1417be8c0` <- `0x140d79ea0` (dims.rs:2771) for the
  features variant, and `0x141509f60` <- `0x14160e6e0` <- job-table row `{size 8, fn}` at
  `0x142e518a0` instantiated in `0x14151eea0` for the 12-chunk wrapper; also `0x141935e80`
  (preview/world generator). Own OBSERVED: the dims streaming generator `0x141203d10` writes
  the same 0x1988 chunk result (caller `0x141731030` copies 0x1988 bytes at
  `0x1417310f9..0x14173110c`), so the wrapper's output is layout-compatible with the
  generator boundary.
- **Why cleaner than B.** The round-4 mod rewrites every block section after the generator
  and every feature pass ran: it must allocate 4096-u16 arrays (`0x141ae8c60(0x2000, 2)`) for
  each of the `S*S*8` sections it touches, knows World offsets `+0x1844/+0xac8/+0xad0` and the
  layer encoding, and silently discards trees/structures/caves the generator wrote (the
  screenshots' trees/ruins are overwritten). Calling `flat_world` produces the World in the
  engine's own canonical form (uniform sections where possible, full sections from a static
  template) and nothing has to be undone. Returning the flat chunk result at the generator
  boundary avoids even the flatten loop.
- **Risks / open questions (pending 7b).** (a) Whether a server can select the builder via a
  realm record/frame (which `kind`/`custom`/lab realm, whether the lab features variant
  applies to a dims realm, and whether the 12-chunk wrapper is reachable for a streaming
  dimension). The lab talks to the server: the wire frames **`ClientMessage::BuildCarry`
  (3 fields)** and **`ServerMessage::LabCarry` (2 fields)** exist (expecting strings around
  `0x14272de88` / `0x14272ded8`), so a lab realm is plausibly a server-known realm in
  multiplayer — the pipeline sibling is decoding them and tracing the trigger (section 7b);
  **pending 7b**. (b) If a hook is needed, which boundary is hit for a dimension realm: the
  dims generator has exactly two non-recursive callers (`0x141731085` in `0x141731030`, the
  chunk probe wrapper; `0x14179c6e0` in `0x14179bb00`, the big wrapper) plus its own recursive
  seam call at `0x141206898`; it does **not** go through the legacy job worker `0x14121d4c0` ->
  `0x1412258c0`. (c) Ground-level mismatch (see below). (d) 2103 pins: flat builder
  `0x14132b700`, features `0x14132ceb0`, wrapper `0x141ac1490`; dims generator `0x141ac2200`.
- **Proven today.** The builder exists, its block layout and the "Superflat" naming are
  OBSERVED. NOT proven: that the Creative Home can be routed into it without a hook (7b),
  nor a live render of it.

**Ground-level alignment (required whichever way D is taken).** The client's flat builder
writes bedrock at y=0, stone y=1..63, air 64..127 -> top solid y=63, player feet at y=64; the
lab stamps its 14 features at y=64. The server template `flat = "stream"`
(`GameServer.World.cs` `CreativeHomeLayers = {(58,9),(59,1),(60,1),(61,1),(62,3),(63,3),(64,4)}`,
states 576/64/192/256, `CreativeHomeGround = 64`) has **grass at y=64** -> top solid y=64,
player feet at y=65. To make D and C agree on the same ground level: either (1) after the
flat builder, stamp a grass cap (state `0x100`) at y=64 and dirt (`0xc0`) at y=63 (and
optionally lower bedrock to y=58 to match the template's layers), giving top solid y=64 /
feet y=65 exactly like the template; or (2) lower the template one block (bedrock 57, stone
58-60, dirt 61-62, grass 63) so both have top solid y=63 / feet y=64. Option (1) keeps the
Creative Home's documented ground at y=64 and gives the grass top the Creative Home should
have; the flat builder's stone-only top is not acceptable as final ground for the Home.

### B (FIXED ROUND-4 MOD) — record marker + client hook

**Idea.** Keep the bit-63 seed marker (`CreativeHomeFlatSeedBit = 1UL << 63`, inert to
unmodded clients because the generator masks the seed to 48 bits) and the native mod, but fix
the hook target: hook the **dims generator** boundary (`0x141203d10` return / its two call
sites `0x141731085`, `0x14179c6e0`, plus the recursive call) instead of the legacy generator,
or (simplest minimal change) flatten the dims generator's World/result for marked seeds.

- **Evidence.** OBSERVED: the marker works (`joined` seed `12441162122536432710` =
  `0xaca7e308cad43446`, bit 63 = 1, FROM LOG); hooks inject and patch (launcher lines in
  `flat-show.log`); the flatten code and unit tests/native_check pass offline (round 4).
  OBSERVED: the legacy hooks are not reached for a dims realm (H1; no hook lines in the
  11:31 log, hills in screenshots).
- **Risks.** Post-hoc overwrite of generated blocks (fights the generator: 0x2000-byte alloc
  per full section, discards features, depends on World offsets/encoding); the fix must cover
  both dims callers and the recursive seam call; the "client flat" mode keeps the realm a
  dims realm (`custom.kind: overworld`) so the dims generator still runs (wasted work) unless
  the kind is `void`; if the dims generator is redirected, the code is essentially route D.
- **Proven today.** Marker + hook injection + flatten correctness offline. NOT proven: any
  live flat render; the fixed hook has not been written or run.

### C (FALLBACK, SHIPPED) — server-streamed flat template (`flat = "stream"`)

**Idea.** Server sends a dimension record with `custom.kind = "void"` (no base terrain) and
streams the 128x128 flat template in `block_snapshot_cells` / `realm_peek` edits
(`worlds/creative/creative_home_cells.txt`, znw `38c75a2`).

- **Evidence.** OBSERVED: server code (`CreativeHomeLayers`, cells `<HHBH` `(x,z,y,state)`,
  state = block_id << 6, `BaseCells`/`CurrentBlockCell`/`BaseBlockCell`, empty snapshot only
  in client mode); round-3 server tests (660 passed). The Hall uses the identical streaming
  mechanism and is observed working live (poses flow, 675629 cells, round-3 notes).
- **Limits.** Finite **128x128** (8x8 chunks) home, 7 y-layers (58..64), only works inside
  the template; edits travel as `put_work` round trips; the client must accept
  `kind:void` + streamed cells; the template's floor is grass at **y=64** (feet y=65);
  round-3 live render of the Creative Home was never observed (driver could not deliver
  `/enter-creative`; screenshots black).
- **Proven today.** Server path and tests. NOT proven: live client render of the Creative
  Home (the same mechanism works for the Hall).

### A (RECORD-ONLY PARAMETERS) — fails for constant height

**Idea.** Send a dimension record whose `recipe.terrain` parameters make the generator emit a
constant-height surface.

- **Evidence.** OBSERVED from the Overworld dims height function (section 1): `relief: 0`
  removes only the relief term; `0x14188d120`'s own base noise (seeds `0x2ad`/`0x2ae`, scales
  `world/11`, `world/43`) still varies with x,z; `octaves: 0` -> NaN; `persistence: 0` /
  `ridge: 0` / huge `noise_cells` only change the noise mix. The legacy path has no recipe
  parameters at all (seed + numeric `terrain` u32). `pattern` has no flat variant.
- **Verdict.** No record-only flat world. A record-only route only exists as "void kind +
  server template" (= route C), or (not determined) if a record palette could reproduce the
  lab grass look (see section 4.2).

---

## 1. Height function and which parameter values give constant height

### 1.1 Legacy path (Homes, tag -1) — from sibling pipeline report

`0x1412258c0` per chunk: 3 NoiseSets (world 156, local 12, per-chunk salted) ->
height grid `0x14121ed80` -> per-octave height `0x1410512f0`: noise samples blended by
smoothstep, scaled by `amplitude * -2.4`, added to a base, clamped to `[min, 127]`, then
**linearly interpolated through a 128-entry relief curve table** (`arg4[floor] +
(arg4[floor+1]-arg4[floor])*frac`). Noise is Java-Random-shuffled Perlin (perm table `0x1410c2a10`,
48-bit seed mask `0x14106fde0`). The numeric `terrain` u32 is compared inline in the fill
(`0x141091360`) for 35, 34, 20, 19, 22, 7 (e.g. terrain 22 switches base height 0x40 vs
0x60); 39 = normal Home matches none. **There are no recipe parameters on this path**; the
only record-level levers are the seed and the numeric terrain (special cases, none flat).

### 1.2 Dims / recipe path — Overworld builder (the Creative Home's path)

The Creative Home is a dims realm (`custom.kind = "overworld"`, `terrain: 8`); the dims
generator `0x141203d10` (dims/streaming.rs:83) dispatches on `desc+0x175` via the jump table
`0x142e080e0` to the kind builders (section 4). Kind 4 = **`0x1417b7430`** (dims.rs:10,
`"Overworld dimensions carry a recipe"`). OBSERVED from its HLIL (`h_1417b7430.c`) and the
height function `0x141715cb0` (`h_141715cb0.c` + disassembly `0x141715d60..0x141715f00`,
`0x141716100..0x141716170`) and `0x14188d120` (`h_14188d120.c`).

Terrain struct offsets (OBSERVED from the record `Terrain` serializer body `0x140cf7320`:
`lea r9,[rsi+0xNN]` before each `serialize_field`; field-name list `0x142dcc038`, fields
array `0x142dcc0c8`):

| field | offset | type |
|---|---|---|
| `relief` | +0x00 | f32 |
| `persistence` | +0x04 | f32 |
| `ridge` | +0x08 | f32 |
| `cave_scale` | +0x0c | f32 |
| `pattern` | +0x10 | enum (tag + payload to +0x15) |
| `biome_cells` | +0x16 | u8 |
| `noise_cells` | +0x17 | u8 |
| `octaves` | +0x18 | u8 |
| `biomes` | +0x19 | enum |
| `caves` | +0x1c | enum (5 variants, payload +0x1d/+0x1e) |
| `mountains` | +0x1f | enum (payload +0x20/+0x21) |
| `trees` | +0x22 | enum |
| `structures` | +0x23 | enum |
| `solids` | +0x24 | Option/enum |
| `block_grid` | +0x29 | Option/enum |
| `cave_roof_patches` | +0x2c | Option/enum |

The Overworld builder passes `desc+0xa0` (= the inline Terrain record) to the helpers. Height
= `sub_141715cb0(ctx, x, z, ...)` -> `sub_14188d120(...)`.

**`0x141715cb0` (octave blend), OBSERVED disassembly:**
- `0x141715d86 movzx ecx, byte ptr [r15+0x17]` / `0x141715d8b cmp cl,1; adc ecx,0`
  -> `noise_cells = max(1, u8@+0x17)`; cell size per octave = `noise_cells << i`
  (`0x141715df0 mov eax,ebp; shl eax,cl`).
- `0x141715d65 cmp al,6; mov eax,6; cmovb eax,ecx` -> `octaves = min(u8@+0x18, 6)`;
  `0x141715e9b test al,al; jne 0x141715d7c; movss xmm12,[0x142e6a860]` -> **octaves == 0
  yields 0x7fc00000 (NaN)** (not 1, not skipped).
- `0x141715d9c movss xmm9, dword ptr [r15+8]` -> `ridge = f32@+0x08`.
- `0x141715da5 maxss xmm0,[r15+4]` ... `minss xmm11,xmm0` -> `persistence =
  clamp(f32@+0x04, 0, 1)` (0 allowed).
- Loop (`0x141715df0..0x141715e58`): `n = 1.7 * noise(seed^salt, x, z, cell, world_size)`;
  `v = n + ridge*(0.6 - 1.6*|n| - n)` (`mulss xmm0,1.7; andps |x|; mulss -1.6; addss 0.6;
  subss n; mulss ridge; addss n`); `sum += v*amp; amp_sum += amp; amp *= persistence`;
  then `0x141715e5a divss xmm12, xmm7` -> `norm = sum / amp_sum`.
- `0x141715e69..0x141715e76`: `rbx = u8@+0x20`, `rbp = u8@+0x21`, `eax = u8@+0x1f`
  -> `mountains` enum + its two payload bytes.
- Mountains switch (jump table `0x142e6a8d4`): case 0 (`0x141716126`) shape `xmm0 = 0`
  (Natural); case 1 (`0x141715ed3`, Sawtooth, period `rbx`, amplitude `rbp`); case 2
  (`0x141715f7a`, Ripples: `sin(2*pi*x/world) * rbp`, `sin^2 * 12`); case 3
  (`0x141716038`, Crossed: bearing `rbx*3`, `sin^4` sum `* 18`).
- `0x141716126`: `xmm1 = 0.55 + norm; clamp01(xmm1) * shape` -> `arg4`; then
  `0x14171614e cmp dword ptr [rcx],2; jne 0x1417161f6` where `rcx = arg1[4]` (the
  builder's `var_3244`): if `var_3244 != 2`, `xmm12 *= *r15` (**relief = f32@+0x00**) and
  `arg4 += xmm12`. `var_3244` is `2` unless `*(u32*)(Terrain+0x10) == 12` (pattern tag 12 =
  `Spiral`, with zero payload), in which case it is a seed-hash 0/1.

**`0x14188d120` (final height), OBSERVED:**
- `arg1` = the builder's derived params block (`var_3244..var_3224`, 0x24 bytes: +0x08 world
  size f32, +0x0c rand 0..1, +0x10..+0x20 floats built from the clamped byte fields);
  `arg5` = `0x38` (56), `arg6` = `arg4` from `0x141715cb0`.
- `x' = mod(x, world) - world/2`, `z' = mod(z, world) - world/2`;
  `n1 = sub_140d382d0(seed, x', z', world/11, world/11, 0x2ad)`;
  base = `56 - (3.5*n1 + 17)`; then a second noise `0x2ae` (scale `world/43`), `atan2f`
  polar term, and `round(clamp(4*arg4 + 0.86*f + 0.4*arg4, 10, 36) * smoothstep) + 57`
  (`h_14188d120.c` lines 103-134, `result = rax_2 + arg5 + 1`).
- **Key fact:** `0x14188d120` always samples its own noise (`0x2ad`, `0x2ae`) at scales
  derived from `world_size`, independent of `relief`, `noise_cells`, `octaves`,
  `persistence`, `ridge`, `mountains`. So even with `arg4 = 0` the height varies with x,z.

**Kind-0 builder `0x140d675c0` (dims.rs:1031) — OBSERVED, for comparison:** reads
`relief` (`*0.6f`), `persistence` (`max(0,·)` then `min(1.0,·)`), `ridge`, `noise_cells`,
`octaves` (`if 0 -> 1; else min(·,6)`), and packs the pattern u32s at +0xb0/+0xb4 into
`var_33d0.q`; base heights 40/56 depending on `arg2+0x173`, scales 26/44. Also noise-based.

**Candidate parameter values -> constant height (checked against the code):**

| candidate | what the code does | constant? |
|---|---|---|
| `relief: 0` | zeroes the relief term (`xmm12 *= relief` -> 0; `arg4` loses it) when `u32@Terrain+0x10 != 12`; the `0x14188d120` base noise (`0x2ad`/`0x2ae`) still varies | **NO** |
| `octaves: 0` | `min(0,6)=0` -> `xmm12 = 0x7fc00000` (NaN) -> `clamp01(0.55+NaN)` NaN -> height NaN/garbage (`f32 as i32` -> 0) | **NO** (garbage, not a clean constant) |
| `persistence: 0` | allowed (clamp [0,1]); amp of octaves >0 becomes 0 -> only octave 0 contributes; noise remains | **NO** |
| `ridge: 0` | `v = n + 0*(...) = n` -> plain noise; no flattening | **NO** |
| huge `noise_cells` | u8, max 255; cell = `max(1,nc) << i` -> very coarse octave noise; base noise in `0x14188d120` unaffected | **NO** |
| clamps / defaults | `noise_cells` 0 -> 1; `octaves` 0 -> NaN (Overworld) / 1 (kind 0); `persistence` clamped [0,1]; kind-0 builder clamps `biome_cells` [3,18] (hell builder) and reads pattern payload bytes clamped [2,5]/[1,2]/[42,65]/[8,28] in the Overworld builder | zeros do not survive except persistence/ridge |

**Conclusion (Q1):** in the dims/recipe path **no record parameter value produces a
constant-height surface**; the surface height always contains the `0x14188d120` base noise.
The legacy path has no recipe parameters. `relief: 0` is the closest ("flat-ish" only in that
it removes the relief term), not flat.

**Surface material in the dims Overworld builder (OBSERVED `h_1417b7430.c` lines
1150-1210):** the top/sub-surface states are chosen per biome id (`rax_203.b`) by a switch:
`case 0, 3, 7, 0x19, 0x1a, 0x1b: rdi_20 = 0x100 (grass), r14_4 = 0xc0 (dirt)`;
`case 8: 0x100 / 0xdc0`; `case 9: 0x2cc0 / 0xc0`; `case 0xa: 0x2e80 / 0x2d40`;
`case 0xc: 0x2e80 / 0x2e80`; `case 0xd: 0x1900 / 0x1900`; default: `0xf40 / 0x40 (stone)`.
So a dims flat surface would **not reliably be grass** — only the biomes mapped to case
0/3/7/0x19/0x1a/0x1b (and 8) get grass (0x100) with dirt (0xc0) under it; others get stone
(0x40) or other materials. The Creative Home should end with grass on top (state 0x100), so
neither the dims recipe path nor the raw `flat_world` (stone top at y=63) gives grass without
an overlay (see route D alignment).

---

## 2. `terrain.pattern`, `solids`, `block_grid`

**Pattern enum (OBSERVED).** The record `recipe.terrain.pattern` is serialized by
`0x140cf2e40` (jump table `0x142dbf78c`); variant names live in the concatenated string at
`0x142dcbb50` (`Stripesbandsalong_xFoldedStripeswidthfoldsbendCrossingStripescrossFaultedStripesseamsoffsetContourStripespitchVerticalStripesWaterlineStripesTicTacToerepeatsrotationIslandGridstepliftHollowMoonsspancrustopeningsPlatesthicknessclearanceSpiralturnsarmsriseclockwise`),
`Natural` at `0x142dcb930`. 13 variants:

1. `Natural` (unit)
2. `Stripes { bands, along_x }`
3. `FoldedStripes { width, folds, bend }`
4. `CrossingStripes { cross }` (corpus records carry `{width, cross}`; field list per the
   serializer: `width`, `folds`, `bend`, `cross`, `seams`, `offset`, `pitch`, `repeats`,
   `rotation`, `step`, `lift`, `span`, `crust`, `openings`, `thickness`, `clearance`,
   `turns`, `arms`, `rise`, `clockwise`)
5. `FaultedStripes { seams, offset }`
6. `ContourStripes { pitch }`
7. `VerticalStripes` (unit)
8. `WaterlineStripes` (unit)
9. `TicTacToe { repeats, rotation }`
10. `IslandGrid { step, lift }`
11. `HollowMoons { span, crust, openings }`
12. `Plates { thickness, clearance }`
13. `Spiral { turns, arms, rise, clockwise }`

(Round 4's note "`Natural, Backrooms, Arcade, Atrium, Replica, Grid`; no flat/banded variant"
read a **different, 4-variant enum**: serializer `0x140cf85d0` with names at `0x142dcc3e8`
(`Natural`, `Backrooms`, `ArcadeAtrium`, `ReplicaGrid`). That is the legacy/other enum, not
`recipe.terrain.pattern`.)

**What `pattern` does in the dims path.** The Overworld builder reads it as a u32 at
`desc+0xb0` (= Terrain+0x10) only to compare with 12 (`var_3244`) — pattern does not switch
the height formula there; the kind-0 builder `0x140d675c0` packs the u32s at +0xb0/+0xb4 into
`var_33d0.q` and uses them in its land layout. No pattern variant removes the base noise; none
is a flat/constant-height mode. (The parameter-space sibling will map each variant's exact
geometry.)

**`solids` / `block_grid` (OBSERVED strings; semantics INFERRED).** String table at
`0x142dcbf80`: `SolidSpacing` `minimum_size` `maximum_size` `altitude_spread`; at
`0x142dcbff8`: `GridSpacing` `horizontal` `vertical`. So `solids` is an option enum with a
`SolidSpacing{minimum_size, maximum_size, altitude_spread}` variant (spacing/size of solid
masses), and `block_grid` an option enum with `GridSpacing{horizontal, vertical}` (grid
spacing of blocks/features). Both are `null` in all 8 corpus records. They are **not** a
literal block palette or literal block grid in the sense of "record supplies the blocks"; the
serializer offsets are `solids` +0x24 (0x5 bytes) and `block_grid` +0x29 (0x3 bytes). No
record-only literal-block override is proven; the code path was not traced in depth (left to
the parameter sibling).

**Record-only route to flat:** none (section 1.2 conclusion; no flat pattern variant; no
literal block grid proven).

**`recipe.palette` (OBSERVED).** Palette serializer strings at `0x142dcb930`:
`Coordinated` + `scheme` + `Free`; scheme variants at `0x142dcb980`: `Analogous`,
`Complementary`, `Monochrome`. So the record palette is `Coordinated { hue, scheme }` or
`Free` — there is no palette **name** field. The Dimension Lab has its own named palettes
(UI label `"Dimension palette · {place}"` at `0x1426f11c5`; panic
`"missing Dimension Lab grass palette"` at `0x142758ac0`, referenced at `0x140a56fda` in
`0x140a56aa0` next to `lab/colors.rs` `0x140a55980`), but the grass palette there is chosen by
a **seed hash** from an internal 29-entry table (`data_142756378`, validity bitmask
`0x106f7f87`, `0x140a56aa0`), not by a name. So a record palette cannot name the lab grass
palette; whether `Coordinated`/`Free` can approximate the lab grass look is **not determined**
(the dims Overworld biome switch already produces grass state `0x100` for some biomes, above).

---

## 3. Water / sea level / banks / beach stages

- **Legacy generator (sibling stage catalogue, OBSERVED):** after the terrain fill
  `0x141091360`, per-chunk stages run: post-fill `0x14116b4e0`, cave biomes `0x1410cf050`,
  ocean `0x1410d5f60` (24088 B) and small ocean `0x14104e890` (6903 B), relief `0x1410555d0`,
  banks/shore `0x14104bc10` / `0x14104a850` / `0x14104ace0`, spawn camp `0x14120a980`,
  beach spawn `0x14101d260` etc., structures `0x140d43b70`, mineshaft, trees `0x1410edad0`,
  tidy `0x140e80820`, streaming post `0x14121adc0`. Most are marked "always" (not gated by a
  record flag) in the sibling's table; the record's `ocean` bool (false in all 8 corpus
  records) is the ocean flag. **These stages re-carve the surface** (water, banks, shores),
  so a hook that flattens must run after them (the round-4 `flatten_stream` at `0x1412289bc`
  does sit after all feature passes; `flatten_full` at `0x14110ddeb` sits right after the
  fill, before the whole-world features — a subtle hole if the whole-world path were used).
- **Dims path:** the Overworld builder `0x1417b7430` computes the cave density with
  `0x1417b4f30` (5-variant `caves` enum, `cave_scale` at +0x0c) and runs its own feature
  passes; the `ocean`/`poison`/`caves`/`trees`/`structures` record flags are not read by the
  slice I traced (it reads `desc+0xc3` = Terrain+0x23 `structures` and `desc+0x68/+0x70` =
  `lands`). Exact dims water/banks re-carving: NOT DETERMINED in detail here (parameter
  sibling). For routes C and D it does not matter: C streams cells with no base terrain
  (void), D replaces the generator output / calls the flat builder.

---

## 4. What `kind` selects

- **Record `kind`** (`Dim` record, serde `struct Dim with 27 elements`): corpus values `Sky`
  (2), `Overworld` (3), `Void` (1), `Hell` (2).
- **Dims descriptor kind** (`desc+0x175`, OBSERVED) dispatches in `0x141203d10` through the
  jump table at `0x142e080e0` (5 entries):
  - 0 -> `0x14120414e` -> calls `0x140d675c0` (dims.rs:1031) — reads relief/persistence/
    ridge/pattern/noise_cells/octaves; base 40/56, scales 26/44.
  - 1 -> `0x1412041da` -> calls `0x140d6ded0` (dims.rs:1633_2) — **Hell** (`"PEBBLE_HELL"`,
    `"hell land"`; biome_cells clamp [3,18]; 3D density grid sampled every 4 blocks from
    y=16..128, 29 samples, trilinear, solid when density <= 0).
  - 2 -> `0x141204194` -> calls `0x140d6c1f0` (dims.rs, 82 calls, no strings).
  - 3 -> `0x141208328` (reached from the table; builder not traced).
  - 4 -> `0x141204225` -> calls `0x1417b7430` (dims.rs:10, **Overworld**, `"Overworld
    dimensions carry a recipe"`; the builder the Creative Home's `custom.kind: overworld`
    reaches).
  (0/2 = Sky/Void in some order — NOT pinned down here; the parameter sibling is mapping the
  `custom.kind` strings to numeric kinds.)
- **`custom.kind`** in the built-in dimension pack: `overworld`, `void`, `sky` (server
  `CreativeHomeCustom`: `"overworld"` for `flat = "client"`, `"void"` for `flat = "stream"`).
  **Void is empty (no base terrain), not a flat floor**: round 3 shipped `kind: void` and
  saw empty void with no floor (the round-3 notes; and `0x1417b7430` panics
  `"Overworld dimensions carry a recipe"` when `desc+0x60 == -1`). No kind is inherently
  flat; the client's flat builder (`flat_world`) is reached via `0x140d79ea0` (dims.rs:2771)
  -> `0x1417be8c0` -> `flat_world_with_features` (the dimension LAB) and via the job-table
  wrapper `0x1417aa3a0` — **pending 7b** whether a realm kind/frame can select it.

### 4.1 The client's own name for flat worlds: "Superflat" (OBSERVED)

Debug overlay `0x140047400` (decompile `%TEMP%\opencode\terrain-re\main\sub_140047400__140047400.c`
lines 115-151; disassembly `0x1400479af..0x1400479cc`): the `Biome: ` value is chosen as:
- default `r13 = &data_1426e8a80[0x15]` = **"Superflat"** (`0x1426e8a95`, len 9);
- if `*(client+0x29e0) == -1` (legacy seed world): `"Unclassified"` (len 0xc) or, when the
  biome lookup succeeds (`var_2c8.d == 1`, index `<= 7`), a biome name from table
  `0x1426e8a00` (Plains, Snowy Forest, Redwoods, Desert, Snowy Plains, Autumn Forest, +2);
- else (`*(client+0x29e0) != -1`, a dimension-record world): `lea r13, [0x1426e8a8c]` =
  **"Dimension"** (len 9).
So the worlds that are neither a legacy seed world nor a dimension-record world — the ones
made by `flat_world` — are what the client itself calls **Superflat**. Route D is therefore
"make the Creative Home a Superflat world in the client's own terms".

### 4.2 Lab wire frames and lab palettes (OBSERVED strings; PENDING 7b)

- `ClientMessage::BuildCarry` (3 fields) and `ServerMessage::LabCarry` (2 fields) exist
  (strings around `0x14272de88` / `0x14272ded8`: `struct variant ServerMessage::BuildCarry
  with 3 elements`, `struct variant ServerMessage::LabCarry w...`). The lab talks to the
  server, so a lab realm is plausibly a server-known realm in multiplayer; the pipeline
  sibling is decoding the frames and tracing the trigger (section 7b) — **pending 7b**.
- Lab palettes: `"Dimension palette · {place}"` (`0x1426f11c5`), `"missing Dimension Lab
  grass palette"` (`0x142758ac0`, referenced at `0x140a56fda` in `0x140a56aa0` next to
  `lab/colors.rs` `0x140a55980`). The lab grass palette is selected by a seed hash from an
  internal 29-entry table (`data_142756378`, bitmask `0x106f7f87`), not by a name; the record
  `recipe.palette` enum is only `Coordinated{hue, scheme}` / `Free` (section 2), so a record
  cannot name the lab palette; whether a record palette can reproduce the lab grass look is
  **not determined**.

---

## 5. The round-4 native mod, the live log, the hypothesis, the fix

### 5.1 What the mod does (OBSERVED `mods/flat_world/native/mod.rs`)

- **Marker:** bit 63 of the `joined` seed (`FLAT_SEED_BIT = 1 << 63`, server
  `CreativeHomeFlatSeedBit = 1UL << 63`). Inert for unmodded clients because the terrain
  RNG masks the seed to 48 bits (`0x14106fde0: and rax, 0xffffffffffff; xor rax, 0x5deece66d`).
- **Hooks (2301 only, opt-in, manifest group `flat_world`):**
  - `flat_world.seed_stream` @ `0x1412258C0` (entry, `Entry::Function`, 6-byte prologue
    `41 57 41 56 41 55`, resume `0x1412258C6`): records `ctx->rdx` (the seed) in a
    thread-local `STREAM_SEED`; legacy per-chunk streaming generator entry.
  - `flat_world.flatten_full` @ `0x14110DDEB` (jmp hook displacing
    `48 8b 94 24 b8 01 00 00` `mov rdx,[rsp+0x1b8]`, resume `0x14110DDF3`): reads the seed at
    `rsp+0x210`, flattens the World at `rsp+0x3e8` when bit 63 set (whole-world generator
    `0x14110c370`, immediately after its `0x141091360` call).
  - `flat_world.flatten_stream` @ `0x1412289BC` (jmp hook displacing
    `48 8d b4 24 80 08 00 00` `lea rsi,[rsp+0x880]`, resume `0x1412289C4`): right before the
    result copy at `0x1412289d5`, flattens the temp World at `rsp+0x2208` when the
    thread-local seed has bit 63 set (after all feature passes).
- **Flatten (`flatten_world`):** for every column (size from `world+0x1844`, ptr `+0xac8`,
  len `+0xad0`, 32-byte stride): y_chunk 3 -> full section, y_local 10 (y=58) state 576
  (bedrock 9<<6), 11..13 (y=59..61) 64 (stone 1<<6), 14..15 (y=62..63) 192 (dirt 3<<6);
  y_chunk 4 -> y_local 0 (y=64) 256 (grass 4<<6); all other sections uniform air (state 0).
  Full sections without a blocks array get `0x141ae8c60(0x2000, 2)`; existing arrays are
  reused/zeroed.

### 5.2 The live log (`flat-show.log`, 11:31-11:38, FROM LOG)

- Launcher: `native: injected pebble_native.dll at 0x7fffa54b0000 (3 hook(s), thunk page ...)`;
  `hook flat_world.seed_stream at 0x7ff72dda58c0 -> thunk ...`;
  `hook flat_world.flatten_full at 0x7ff72dc8ddeb -> ...`;
  `hook flat_world.flatten_stream at 0x7ff72dda89bc -> ...`.
- Frames: `dimension_added` `{"key":"flat-4ea02355efed86520fde642a5e1a6227","title":"Your
  Creative Home","seed":12441162122536432710,"terrain":8,"custom":{"kind":"overworld",
  "id":"creative-flat","weight":0,...}}`; `joined` `{"realm":{"kind":"dimension","key":"flat-
  ..."},"seed":12441162122536432710,"terrain":8,"revision":0,"editable":true,
  "home_size":"streamed"}`; `game_mode creative`; `block_snapshot_cells ... "cells":"",
  "complete":true`.
- `joined: 11:33:15.866 join dimension:flat-4ea02355efed86520fde642a5e1a6227 for flt in 236.4 ms`;
  `NO got_control in the Creative Home within 200 s` (slow mode in a disconnected session);
  screenshots `flat-ground.png` / `flat-above.png`: rolling dark hills, grey branching trees,
  flowers and stone ruins/arches — ordinary natural dims terrain, not flat.
- Seed `12441162122536432710` = `0xaca7e308cad43446`: bit 63 = 1.
- **No hook debug lines exist for this run**: the lab was created at znw commit `a4eb0d7`
  (`flat_show_launch.ps1` default `-Commit a4eb0d7`), i.e. *before* the debug instrumentation
  `3b8386c` (`PEBBLE_FLAT_WORLD_DEBUG`), and `flat_show.ps1` at that time did not yet print
  the hook summary (the summary block was added later). The `flat-debug.log` file was not
  preserved. The absence of any `flat_world.*` debug lines in `flat-show.log` therefore only
  reflects the pre-debug build.

### 5.3 Which hypothesis the evidence supports

**H1 (dims recipe generator) is supported; H2, H3, H4 are excluded.**

- H1's prediction: "no `seed_stream`/`flatten_stream` lines for the Creative Home; no
  `flatten_full` with `bit63=1`" — consistent with the log (no hook lines at all) and with
  the screenshots (natural hills + trees + ruins = the dims generator). The realm record is
  `realm.kind = "dimension"` with `custom.kind = "overworld"`; the client's world-source
  descriptor is a dims descriptor (tag != -1) -> `0x141203d10` -> kind 4 builder
  `0x1417b7430`; the legacy generator `0x1412258c0` (and its `0x141091360` fill) is never
  called for it.
- H2 (seed transformed): would need `seed_stream` lines with a different seed / `bit63=0`;
  there are none (the hooks never fired for this realm).
- H3 (marker seen, wrong World rendered): would need `seed_stream|...|bit63=1` and
  `flatten_stream|...|bit63=1|flattened=...`; none.
- H4 (flatten wrote wrong thing): same, none.
- Definitive confirmation: the next run with the instrumented mod (`PEBBLE_FLAT_WORLD_DEBUG`)
  should show **zero** `flat_world.*` lines for the flat realm (or only `bit63=0` lines from
  other legacy worlds).

### 5.4 The fix — specification

**Condition that must hold for the Creative Home to come out flat:** the marked seed must be
read where the *dims* generator runs, and every chunk-generation entry that can produce a
Creative Home chunk must be intercepted (or the flat builder must be selected upstream).

Two equivalent specifications (pick one; (a) is route D, (b) is the minimal B fix):

(a) **Redirect to the client's flat builder (preferred).** For a marked seed, make the chunk
generation produce the flat chunk result directly: intercept the dims generator boundary —
the two non-recursive call sites `0x141731085` (in the chunk probe wrapper `0x141731030`) and
`0x14179c6e0` (in the big wrapper `0x14179bb00`), and the recursive seam call at `0x141206898`
inside `0x141203d10` — or hook the return of `0x141203d10`. Condition: the seed at
`desc+0x08` (or `joined.seed`) has bit 63 set. Write the 0x1988-byte chunk result from the
client's flat builder: `0x1417aa3a0` (which calls `flat_world(&world, 0xc)` and emits the
0x1988 layout) or call `0x1407fbeb0(out_world, size)` directly and fill the metadata, then
stamp the grass/dirt cap at y=64/63 (state `0x100` / `0xc0`) if the template ground level is
kept. For a 12-chunk streaming chunk the flat builder's 12x12-chunk World is exactly the
temp-World size the legacy streaming generator uses; the dims generator's own World size is
chosen from the realm/`desc` — the wrapper `0x1417aa3a0` hard-codes 12 (`0xc`), so either
mirror the chunk size or call `flat_world(out, size)` with the size the dims path uses.

(b) **Minimal fix to the existing mod.** Keep the bit-63 marker and `flatten_world`; move the
hook from the legacy generator to the dims generator: hook after `0x141203d10` has filled its
World / before it returns its 0x1988 result (or at both call sites' return), flatten the
World sections exactly as `flatten_world` does (or flatten the 0x1988 result's World at
offset 0), and stamp the same layers (bedrock 58, stone 59-61, dirt 62-63, grass 64). The
seed must be read from the dims descriptor (`desc+0x08`) or captured at the call site;
condition = bit 63. Must cover both callers and the recursive seam call so no chunk is
generated unflattened.

---

## 6. Streamed template fallback (`flat = "stream"`): limits

- Server: `CreativeHomeCustom(flat = "stream")` -> `custom.kind = "void"`, `id =
  "creative-flat"`, `weight 0`, `sky/fog/time/day_speed/haze/structures` fields; `CreativeHomeFlatSeedBit`
  is only set for `flat = "client"`; `CreativeHomeLayers` = `{(58,9),(59,1),(60,1),(61,1),
  (62,3),(63,3),(64,4)}` (bedrock 9, stone 1, dirt 3, grass 4; states 576, 64, 192, 256;
  ground y=64); cells file `worlds/creative/creative_home_cells.txt` (128x128, cells `<HHBH`
  `(x,z,y,state)`, state = block_id << 6). `BaseCells`/`CurrentBlockCell`/`BaseBlockCell`
  serve template cells; `GameServer.cs` loads the cells file.
- Limits: **finite 128x128** footprint (8x8 chunks) x 7 y-layers (58..64); anything outside
  is void/air; edits travel through `block_snapshot_cells` / `realm_peek` and `put_work`
  round trips; the client must accept a `kind: void` record and streamed cells; the
  template floor is grass at **y=64** (top solid y=64, feet y=65). Same streaming mechanism
  as the Hall (observed live working: 675629 cells, poses flow). Round-3 live render of the
  Creative Home was not observed (driver could not deliver `/enter-creative`; screenshots
  black). No mod needed; no per-block client work.

---

## 7. Route D in detail — why call the builder instead of patching after it

- **The client's own flat builder (OBSERVED by sibling, section 7):**
  - `0x1407fbeb0` (`src/worldgen.rs:47`, 6064 B): `flat_world(out, size)` — bedrock y=0
    (`0x0240`), stone y=1..63 (`0x0040`), air y=64..127; sections 0 and 3 full with the
    static template, 1 and 2 uniform stone, 4..7 uniform air.
  - `0x1407fd660` (7568 B): `flat_world_with_features(out, size, seed)` — calls `flat_world`
    then stamps 14 scattered features (polar placement around centre, radius rand*26+7,
    splitmix64 from seed) at y=0x40 (64) via `0x1419256b0`; this is the dimension LAB base.
  - `0x1417aa3a0` (302 B): wraps `flat_world(&world, 0xc)` into the **0x1988 chunk-result
    layout** (metadata 8,8,4,4,4,4,4,8,4 + `{7,12,0,...}`); called from `0x141509f60` <-
    `0x14160e6e0` <- job-table row `{size 8, fn 0x14160e6e0}` at `0x142e518a0` instantiated
    in `0x14151eea0`.
  - Other callers: `0x1417be8c0` (called by `0x140d79ea0` dims.rs:2771 and `0x1417bf090`) ->
    `flat_world_with_features`; `0x141935e80` (preview/world generator, also calls
    `0x14110c370` and `0x14106fde0`).
  - 2103 counterparts: `0x14132b700`, `0x14132ceb0`, `0x141ac1490`.
- **Why the round-4 mod fights the generator:** it lets the dims generator (kind 4 builder
  `0x1417b7430`) compute a full 3D-density World with caves, trees, structures and then
  overwrites every block section; it allocates a 4096-u16 array for every full section it
  touches, relies on World layout offsets (`+0x1844/+0xac8/+0xad0`) and on the layer
  encoding, and throws away everything the feature passes wrote. It also has to know every
  generator path (it hooked the wrong one: legacy `0x1412258c0`/`0x141091360`, not the dims
  generator).
- **Why calling the builder at the generator boundary is cleaner:** `flat_world` produces
  the World in the engine's own canonical form (uniform sections, no per-column block arrays,
  no metadata repair), and `0x1417aa3a0` emits the exact **0x1988-byte chunk result** the
  legacy streaming generator writes and the wrappers copy (`0x141731030` copies 0x1988 bytes
  at `0x1417310f9..0x14173110c`). Replacing the generator's output (or redirecting the call)
  means no flatten loop, no dependence on World offsets for patching, no feature overwrite,
  and one consistent block layout (bedrock bottom, stone, air) for every chunk.
- **Ground level:** `flat_world` tops at stone y=63 (player y=64); the lab features sit at
  y=64. The server template (`flat = "stream"`) has grass y=64 (player y=65). Both routes
  must agree: to keep the template's documented grass ground at y=64, stamp dirt y=63
  (`0xc0`) and grass y=64 (`0x100`) on the flat result (and optionally move bedrock to
  y=58); or lower the template to grass y=63. Recommendation: keep **y=64 grass** (matches
  the existing `CreativeHomeLayers`, the Hall's y=64 ground and the mod's LAYERS) and add
  the grass/dirt cap to route D.
- **Open questions — pending 7b:** (1) what realm kind / frame / UI action triggers
  `0x1417aa3a0` / `0x1417be8c0` / `0x1407fd660` and whether a server can route the Creative
  Home into it (then D needs no mod at all); the lab has server wire frames
  (`ClientMessage::BuildCarry`, `ServerMessage::LabCarry`), so a lab realm is plausibly a
  server-known realm in multiplayer (pending 7b); (2) whether the lab features variant
  (`flat_world_with_features`, 14 features at y=64) applies to a dims realm and whether it
  is acceptable for the Home (or must be avoided); (3) the best hook site if not
  server-selectable (the sibling is tracing this).

---

## 8. Concrete steps for the recommended route (D)

1. **Wait for 7b, then decide server-selectable vs hook.** If section 7b shows a record/frame
   that makes the client call `0x1417aa3a0` / `0x1407fd660` for a dimension realm, send that
   record from the server for the Creative Home (`custom.kind` / lab kind) and verify the
   generated ground is flat (client's flat builder) — no mod needed.
2. **If a hook is needed: replace the post-generation flatten with a generator-boundary
   redirect.** In `mods/flat_world/native/mod.rs`, keep the bit-63 marker; change the hook
   set to the dims generator boundary: `0x141203d10` return (or the two call sites
   `0x141731085` / `0x14179c6e0` plus recursive `0x141206898`). When `desc+0x08` (seed) has
   bit 63, write the flat chunk result: call `0x1407fbeb0(out_world, size)` (or `0x1417aa3a0`
   for a 12-chunk result) instead of the dims generator's output. For 2103 derive the
   counterpart addresses from the sibling's table (`dims streaming 0x141ac2200`, flat builder
   `0x14132b700`, wrapper `0x141ac1490`).
3. **Add the grass/dirt cap and align the ground level.** After the flat World is built,
   stamp y=63 = dirt (`0xc0`) and y=64 = grass (`0x100`) (and optionally move bedrock to
   y=58: `0x240`), so the top solid block is y=64 / feet y=65 — identical to
   `CreativeHomeLayers` and the existing mod's LAYERS. If instead you prefer the flat
   builder's native top (stone y=63, feet y=64), lower `CreativeHomeLayers` and the mod's
   LAYERS by one (bedrock 57, stone 58-60, dirt 61-62, grass 63).
4. **Keep the marker inert and the server unchanged** for unmodded clients: the seed bit 63
   does not affect the 48-bit-masked noise; `creativeHomeFlat = "client"` still sends
   `custom.kind = "overworld"` so the client generates the realm normally (or `"void"` if
   the redirect replaces generation entirely), empty snapshot.
5. **Test:** offline `cargo test` + `python -m _re.native_check` for the new hook sites; then
   one live lab run with `PEBBLE_FLAT_WORLD_DEBUG` (expect the new hook to fire with
   `bit63=1` for the Creative Home and the old legacy hooks to stay silent for it), check the
   screenshots show a flat grass surface at the template height, then flip
   `creativeHomeFlat` default to `"client"` and add `"default": true` to the manifest group.
6. **Fallback:** leave `flat = "stream"` (route C) as the default until the live proof passes.

---

## 9. Address table (2301 true VAs; 2103 counterparts where known)

| address | role |
|---|---|
| `0x1412258c0` | legacy streaming per-chunk generator (mod hook `seed_stream`; 0x1988 out) |
| `0x1412289bc` / `0x1412289c4` / `0x1412289d5` | legacy result copy (mod hook `flatten_stream` at `0x1412289bc`) |
| `0x14110c370` / `0x14110ddeb` / `0x14110ddf3` | whole-world generator / mod hook `flatten_full` / resume |
| `0x141091360` | legacy terrain fill (150904 B) |
| `0x141203d10` | dims/recipe streaming generator (dims/streaming.rs:83); callers `0x141731085` (`0x141731030`), `0x14179c6e0` (`0x14179bb00`), recursive `0x141206898` |
| `0x142e080e0` | dims kind dispatch jump table (index `desc+0x175`): 0->`0x14120414e`->`0x140d675c0`; 1->`0x1412041da`->`0x140d6ded0` (Hell); 2->`0x141204194`->`0x140d6c1f0`; 3->`0x141208328`; 4->`0x141204225`->`0x1417b7430` (Overworld) |
| `0x1417b7430` | Overworld dims builder (dims.rs:10, "Overworld dimensions carry a recipe") |
| `0x141715cb0` | Overworld dims height function (octave blend, clamps, mountains switch) |
| `0x14188d120` | Overworld dims final height (base noise 0x2ad/0x2ae, scales world/11, world/43, `+57`) |
| `0x1417b4f30` | Overworld dims cave density (5-variant caves enum, cave_scale at Terrain+0x0c) |
| `0x140d675c0` | kind-0 dims builder (dims.rs:1031; reads relief/persistence/ridge/pattern/noise_cells/octaves; base 40/56, scales 26/44) |
| `0x140d6ded0` | kind-1 dims builder (Hell; "PEBBLE_HELL"/"hell land"; 3D density 4-block grid, y16..128) |
| `0x140d6c1f0` | kind-2 dims builder |
| `0x140d13000` | dims recipe resolution -> 0x98-byte Terrain config (dims/recipe.rs:261) |
| `0x140db9930` / `0x140d792f0` | recipe builder/resolver (recipe.rs:564 / wrapper) |
| `0x1411fba50` | dims custom recipe features (dims/custom.rs:55) |
| `0x140ea4910` / `0x1417c0b00` | dims lab regions / lab hallway (Hall) |
| `0x140cf7320` | `Terrain` record serializer body (field offsets: relief+0x00, persistence+0x04, ridge+0x08, cave_scale+0x0c, pattern+0x10, biome_cells+0x16, noise_cells+0x17, octaves+0x18, biomes+0x19, caves+0x1c, mountains+0x1f, trees+0x22, structures+0x23, solids+0x24, block_grid+0x29, cave_roof_patches+0x2c) |
| `0x142dcc038` / `0x142dcc0c8` | Terrain field-name list / fields array |
| `0x140cf2e40` | Pattern serializer (13 variants); names at `0x142dcbb50`, `Natural` at `0x142dcb930` |
| `0x140cf85d0` | 4-variant legacy enum serializer (`Natural`/`Backrooms`/`ArcadeAtrium`/`ReplicaGrid` at `0x142dcc3e8`) |
| `0x142dcb930` / `0x142dcb980` | Palette enum strings (`Coordinated`, `scheme`, `Free`; schemes `Analogous`/`Complementary`/`Monochrome`) |
| `0x142dcbf80` / `0x142dcbff8` | `SolidSpacing` / `GridSpacing` strings (`solids` / `block_grid`) |
| `0x140047400` | debug overlay; `Biome: ` label: default "Superflat" (`0x1426e8a95`), `*(client+0x29e0)==-1` -> "Unclassified" / biome table `0x1426e8a00`, else "Dimension" (`0x1426e8a8c`) |
| `0x14272de88` / `0x14272ded8` | lab wire frames: `ServerMessage::BuildCarry` (3 elements) / `ServerMessage::LabCarry` strings |
| `0x1426f11c5` / `0x142758ac0` / `0x140a56aa0` / `0x140a55980` | "Dimension palette · {place}" / "missing Dimension Lab grass palette" / lab grass palette picker (seed hash, table `0x142756378`, bitmask `0x106f7f87`) / `lab/colors.rs` |
| `0x1407fbeb0` | client flat world builder `flat_world(out, size)` (worldgen.rs:47): bedrock y=0, stone y=1..63 |
| `0x1407fd660` | `flat_world_with_features(out, size, seed)`: +14 features at y=64 (dimension LAB) |
| `0x1417aa3a0` | flat chunk-result wrapper (calls `flat_world(&world, 0xc)`, emits 0x1988 layout); caller `0x141509f60` <- `0x14160e6e0` <- job row `0x142e518a0` / `0x14151eea0` |
| `0x1417be8c0` / `0x140d79ea0` | dims.rs:2771 -> `flat_world_with_features` |
| `0x141935e80` | preview/world generator (calls whole-world + flat) |
| `0x141923b60` / `0x141923c50` / `0x1419256b0` / `0x14191cb00` | section accessor / block setter / set_block / World::new |
| `0x14106fde0` | NoiseSet::new (seed & 0xffffffffffff ^ 0x5deece66d; 48-bit mask) |
| `0x1410512f0` | legacy per-octave height + 128-entry relief curve |
| `0x14121ed80` | legacy height/relief grid |
| `0x14104bc10` / `0x1410d5f60` / `0x1410cf050` / `0x140e80820` | legacy banks / ocean / cave biomes / tidy |
| 2103: `0x140a6d800` / `0x141ac2200` / `0x14132b700` / `0x14132ceb0` / `0x141ac1490` | legacy streaming / dims streaming / flat builder / flat+features / flat wrapper |

## 10. Not determined (open)

- **Pending 7b** (sibling): what triggers the client's flat builder (`0x1417aa3a0` /
  `0x1417be8c0` / `0x1407fd660` / job row `0x142e518a0`), whether a server realm/frame (lab
  wire frames `BuildCarry`/`LabCarry`) can reach it for the Creative Home, and the best hook
  site if not.
- Parameter-space sibling: numeric mapping of `custom.kind` strings -> kind values (0/2 =
  Sky/Void), `solids`/`block_grid` semantics, per-pattern geometry, dims water/banks stages.
- Whether a record `recipe.palette` (`Coordinated`/`Free`) can reproduce the lab grass look
  (the lab grass palette is a seed-hash pick from an internal 29-entry table, not a name).
- Whether the instrumented mod's next live run indeed logs zero `flat_world.*` lines for the
  Creative Home (expected under H1) — the 11:31 run was pre-instrumentation.
- 2103 pins for the new route-D hook sites (only the flat builder / dims streaming
  counterparts are known from the pipeline report).

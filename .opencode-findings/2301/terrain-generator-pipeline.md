# The terrain generator pipeline — build 2301 (static RE, documented)

**Scope.** This file documents the *generator itself*: entry points, every stage from a world's
parameters to blocks, the noise implementation, data layout, threading, and the 2103 vs 2301
difference. The parameter space (all dimension kinds / record fields) and the flat-world
strategy are covered by sibling agents and only referenced here.

**Address convention.** All VAs below are **true VAs in the 2301 image**
(`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`,
SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`).
The Rust source map (`_re\rust_source_map_2301.json`) stores VAs **+0x1000 too high**:
map VA = true VA + 0x1000 (verified again: `0x141091360` -> map key `0x141092360`).
Map function names (`src_terrain_rs_1186`, ...) come from panic `Location` statics and are
often the *inlined* module, not the true owner; they are quoted only as hints.

Evidence labels: **OBSERVED** = read from decompiled HLIL / disassembly / raw bytes of the
2301 exe. **INFERRED** = conclusion not directly proven by a single quoted instruction.

---

## 10-line summary

1. Two generators exist: the **legacy seed generator** (`0x1412258c0` streaming per chunk,
   `0x14110c370` whole world) for `tag == -1` worlds, and the **dims/recipe generator**
   (`0x141203d10` -> `0x140d13000` recipe -> `0x1411fba50` custom / lab) for dimension records.
2. The legacy generator takes `(out, seed, terrain_u32, cx, cz, flag_u8, probe_u8)`; the
   numeric `terrain` (39 = normal Home) is NOT a preset-table index — it is stored at
   `NoiseSet+0x194` and compared **inline** in the pattern stage (`>= 12`) and in the fill
   (`0x23, 0x22, 0x14, 0x13, 0x16, 7` special cases).
3. Noise is a **Java-Random-shuffled Perlin permutation table** (`0x1410c2a10`, Java LCG
   `state*0x5DEECE66D+0xB mod 2^48`); a `NoiseSet` (`0x14106fde0`) holds 11 `Vec<Noise>` of
   lengths 16,16,8,4,4,10,16,8,4,4,2 (92 instances) built from `(seed & 0xffffffffffff) ^ 0x5DEECE66D`.
4. Per chunk (`0x1412258c0`): build 3 NoiseSets (world 156 chunks, local 12 chunks, per-chunk
   salted seed `seed ^ k1*wx ^ k2*wz` with `wx=cx mod 156, wz=cz mod 156`) -> height/relief
   grid `0x14121ed80` -> pattern stage `0x141079920` -> **fill `0x141091360`** -> ~20 feature
   passes -> tidy `0x140e80820` -> recursive seam call.
5. Height comes from `0x1410512f0`: noise samples blended by a smoothstep, scaled by
   amplitude `*-2.4`, added to a base, clamped to `[min,127]`, then **linearly interpolated
   through a 128-entry relief curve table** (`arg4[floor]..arg4[floor+1]`).
6. World = `size` chunks/side (`size<<4` blocks, `size` at `+0x1844`), height **128** blocks
   (8 sections of 16). Sections live in a `size*size*8` array, 32-byte slot = two 16-byte
   layers: layer 0 is blocks (`kind u8@0`, `state u16@2` if uniform, `*u16 blocks@8` if full),
   cell order `(x&15) | ((z&15)<<4) | ((y&15)<<8)`.
7. Block state is `u16`; **block id = state >> 6**, low 6 bits = metadata/flags
   (`0x141923c50`: `arg3.w >> 6`, `(arg3 & 0x3c) ^ 0x20`). Bedrock = `0x240` (576), stone =
   `0x40` (64), dirt = `0xc0` (192), grass = `0x100` (256).
8. A generated chunk result is a `0x1988`-byte struct = World (`0x1868`) + `0x120` bytes of
   height/spawn/extra metadata; the narrowest "blocks final" point is the temp World inside
   `0x1412258c0` just before the result copy (`0x1412289bc`/`0x1412289c4`/`0x1412289d5`).
9. Threading: `0x14160d2d0` builds a chunk job -> `0x1415083b0` runs it -> `0x14121d4c0`
   (worker) calls `0x1412258c0`; the per-world context is passed as arguments (seed, terrain,
   descriptor) — nothing global is needed except the loadbar span (`0x140a09870`).
10. **A built-in flat world builder exists**: `0x1407fbeb0` (`src/worldgen.rs:47`, size arg)
    builds a World of bedrock bottom layer + stone to y=63; `0x1407fd660` adds ~14 scattered
    features at y=64; `0x1417aa3a0` wraps it into the 0x1988 chunk-result layout. Same sizes
    in 2103 (`0x14132b700` / `0x14132ceb0` / `0x141ac1490`). See section 7b for what
    triggers it (the client's private Test world, ".creative-test:...").

---

## 1. Entry points: how a realm becomes generated terrain

### 1.1 The world-source descriptor

The generator never sees the `joined` frame or the dimension record directly: it sees a
**world-source descriptor** copied into the World at `+0x900` (0x1c0 bytes, copied with
`sub_1426253a0(dst, src+0x900, 0x1c0)` in `0x14179bb00`, prior round + re-observed in the
decompile: the local copy `&var_84c8` is compared against `-1`).

Layout (OBSERVED from the decompile of `0x14179bb00` and `0x141731030`):

| offset | type | meaning |
|---|---|---|
| +0x00 | u64 | tag: `-1` = legacy seed world; otherwise a dims descriptor tag |
| +0x08 | u64 | **seed** (passed verbatim to the generator; the generator masks it to 48 bits) |
| +0x10 | u32 | **terrain number** (39 = normal Home) — stored at `NoiseSet+0x194` |
| +0x14 | u8 | flag byte (passed as `arg6` to the streaming generator) |

`0x14179bb00` dispatch (OBSERVED, decompiled):
```
if (var_84c8 == -1) {
    var_85e0 = var_84b4; var_85e8 = r15_5; var_85d8 = 0;
    sub_1412258c0(&var_6700, var_84c0 /*seed*/, var_84b8 /*terrain u32*/, r14_6 /*cx*/, var_85e8 /*cz*/, var_85e0 /*flag u8*/, 0);
} else {
    sub_141203d10(&var_4d78, &var_84c8 /*desc*/, r14_6, r15_5, arg5, arg6, zmm6);
}
```
(`sub_14179bb00__14179bb00.c` lines 543–561.)

### 1.2 (a) A Home from the `joined` frame (`seed` + `terrain` number)

- The joined/realm record fields are `seed`, `terrain` (string run
  `0x142e1c4d5 'seedterrainstoreslocksprops...'` OBSERVED) -> copied into the descriptor
  above with tag `-1` (legacy path).
- **Chunk probe entry**: `0x141731030(out, desc*, cx, cz, ...)` (424 bytes, OBSERVED):
  ```
  if (*arg2 == -1) {
      var_3360 = *(arg2 + 0x14);
      var_3368 = arg4;
      sub_1412258c0(&var_19a8, arg2[1] /*seed*/, arg2[2].d /*terrain*/, arg3 /*cx*/, var_3368 /*cz*/, var_3360 /*flag*/, 0);
      ...
      memcpy(&var_3330, &var_19a8, 0x1988);
  } else { sub_141203d10(&var_3330, arg2, arg3, arg4, arg5, arg6, zmm6); }
  ```
- **Big wrapper**: `0x14179bb00(world*, pos12*, ...)` (5194 bytes, OBSERVED) calls the same
  two functions and then meshes/streams (`sub_141735e80`, `sub_14188df80`).
- **Whole-world** generation: `0x14110c370(out, seed, size_chunks, flag, terrain)` (12283
  bytes, OBSERVED) builds the NoiseSet `sub_14106fde0(&var_1ae8, arg3, arg2, arg4, arg12)` and
  runs the full pipeline (section 2.1).
- **Streaming** per chunk: `0x1412258c0(out, seed, terrain, cx, cz, flag, probe)` (15455
  bytes, OBSERVED):
  ```
  int32_t rsi = arg4;  arg4.b = 1;
  sub_14106fde0(&var_3710, arg2, 0x9c /*156*/, arg4.b /*=1*/, arg3 /*terrain*/);   // world noise set
  sub_14106fde0(&var_33e0, arg2, 0xc  /*12*/,  0,             arg3);              // local noise set
  // wx = cx mod 156, wz = cz mod 156  (magic -0x2df2df2d = /156)
  sub_14106fde0(&var_18c0, (-0x5f89e29b87429bd1 * wx) ^ arg2 ^ (-0x18fc812e5f4bd725 * wz), 0xc, 0, arg3);
  ```
  So the world is a **156×156-chunk torus** (2496×2496 blocks) for noise sampling, and each
  chunk is generated inside a **12×12-chunk temp World** (`World::new(&world, 0xc)`).
- The `NoiseSet::new` signature (OBSERVED, `0x14106fde0` decompiled):
  `NoiseSet::new(out, seed: u64, size_in_chunks: u32, flag: bool, terrain: u32)`:
  ```
  var_8c0 = (arg2 & 0xffffffffffff) ^ 0x5deece66d;     // Java Random seed scramble
  ... 11 Vec<Noise> allocated and filled via sub_1410c2a10 ...
  arg1[0x23] = arg2; arg1[0x24] = arg2;                 // +0x118, +0x120 = raw seed
  arg1[0x31].d = arg3 << 4;                             // +0x188 = size in blocks
  *(arg1 + 0x18c) = -((arg3 + (arg3>>>31)) >> 1);       // -(size/2) centre offset
  arg1[0x32].d = flag ? (arg3 << 4) : 0;                // +0x190
  arg1[0x2c].d = 3; arg1[0x30].d = 3;                   // +0x160, +0x180
  *(arg1 + 0x194) = arg5;                               // terrain number
  ```

### 1.3 (b) A dimension ("book") from its record (`seed`, `kind`, `recipe.terrain {...}`)

- Record fields observed as strings: `0x142e1d287 'terrain_versionstruct Dim with 27 elements'`,
  `0x142ee5b09 'terrain_versionhome_layoutinventory...'`; `recipe.terrain` is the 16-field
  `Terrain` struct (`0x142e1e6f3 'struct Terrain with 16 elements'`: `pattern solids block_grid
  biome_cells biomes relief noise_cells octaves persistence ridge mountains
  cave_roof_patches cave_scale trees structures`).
- `0x141203d10(out, desc*, cx, cz, ...)` (`src/dims/streaming.rs:83`, 20166 bytes, OBSERVED):
  call list in order (decompiled):
  `0x140d675c0` (dims record build) -> `0x14191cb00(World::new, size=rdx>>4)` ->
  `0x140d13000` (**recipe resolution** -> 0x98-byte `Terrain` config) -> `0x141264940`
  (`cavebiomes/dimension.rs:38`) -> `0x140d59c60` -> `0x1411f8b70` (`dimension_pack.rs`) ->
  `0x1411d47c0` (`dims/rich.rs:347`) -> `0x140db7330` -> **`0x1411fba50` (`dims/custom.rs:55`)** ->
  `0x140ea4910` (`dims/lab/regions.rs:107`) -> `0x1417c0b00` (`dims/lab/hallway.rs:262`) ->
  `0x141260730` -> `0x140b1b9d0` -> `0x141912e10` -> `0x141924ac0` -> `0x140d79790` ->
  `0x1416738b0`.
- `0x140d13000` (`dims/recipe.rs:261`, 1628 bytes, OBSERVED) resolves the recipe: it reads
  record fields at `+0x118..+0x175` and, if `*(arg2+0x118)==1`, copies an inherited 0x98
  recipe (`memcpy(arg1, &var_f0, 0x98)`); it calls `0x140d792f0`, `0x141a68d80`,
  `0x141a45970` (8×), `0x141a67370`, and hashes the seed (`-0x61c8864680b583eb + (0xac1db011 ^
  seed)`, splitmix-style) for a random recipe choice. The result is the 0x98-byte `Terrain`
  parameter struct consumed by the dims generator.
- `0x1411fba50` (`dims/custom.rs:55`, 24370 bytes, OBSERVED) parses the **custom recipe
  strings** and places custom features: `"placesrc/terrain/spawn_camp.rs"`,
  `"thingtreesislandstructurespillarblockwidthtopdeckdeck_blockname..."`,
  `"speciesleavesstoneposefacingspacinglayoutgridheightjitterchanceisland_topisland_body"` —
  i.e. custom trees/islands/structures/pillars.
- The built-in pack kinds (`overworld`/`void`/`sky`) and recipe presets are the sibling
  agent's parameter-space work; this generator path is the `dims` one.

### 1.4 (c) The Hall

- The Hall is a **dims** realm whose generator functions are the lab modules in the dims path:
  `0x140ea4910` (`src/dims/lab/regions.rs:107`, 6636 bytes), `0x1417c0b00`
  (`src/dims/lab/hallway.rs:262`, 23686 bytes), with siblings `lab/rolls.rs` (`0x140d3e150`,
  `0x140d3f590`, `0x140ea1940`), `lab/colors.rs` (`0x140a55980`), `lab/variety.rs`
  (`0x14125c340`, `0x14125e2c0`). Both are called from `0x141203d10` (OBSERVED, call list
  above) — the Hall has no separate legacy-generator path.

### 1.5 Where the numeric `terrain` kind turns into parameters

**No preset table / no index into a recipe preset array** — the number is carried into the
generator and consulted **inline** (OBSERVED):

- Stored by `NoiseSet::new` at `NoiseSet+0x194` (`*(arg1 + 0x194) = arg5`).
- Pattern stage `0x141079920`: `if (*(rbp_11 + 0x194) u>= 0xc)` — terrain >= 12 selects the
  pattern/grid pass (line 2822 of the decompile).
- Fill `0x141091360` (disassembly, `fill_digest.txt`): inline compares of `[reg+0x194]`:
  `0x14109fb2c cmp dword [rdx+0x194], 0x23` (35), `0x1410a7e05 cmp dword [rax+0x194], 0x22`
  (34), `0x1410a887e cmp dword [rdx+0x194], 0x14` (20), `0x1410a96ca cmp dword [rax+0x194],
  0x23`, `0x1410b1143 cmp dword [rax+0x194], 0x13` (19), `0x1410b2200 cmp dword [rax+0x194],
  0x16` (22), `0x1410b2893 cmp dword [rax+0x194], 7`, `0x1410b418c cmp dword [rcx+0x194],
  0x16`. Examples of what they change: `0x1410b2200` -> `setb cl; shl ecx,5; lea r8d,[rcx+0x40]`
  (base height 0x40 or 0x60); `0x1410b418c` -> `eax=0x1e; r9d=0x28; cmovae r9d,eax` (threshold
  30 vs 40).
- Terrain 39 (normal Home) matches none of the special values -> default natural terrain; the
  `>= 0xc` pattern check is true for 39 (it gates the pattern block, which for natural terrain
  falls through to the natural layout).
- The fill also reads `NoiseSet+0x108` bit 0 and `+0x10c`/`+0x110` (e.g. `0x1410a96e2 test
  byte ptr [rdx + 0x108], 1; mov eax, 0x540; xor eax, dword ptr [rdx + 0x10c]; ... xor ecx,
  0x480`), and `0x1410ce3a0` reads `*(arg2+0x108) & 1` to choose `*(arg2+0x114)` instead of
  `*(arg2+0x188)` as the world size. (These fields are 0 in a fresh `NoiseSet::new`; set by
  callers that mutate the NoiseSet, e.g. the recipe/dims path.)

---

## 2. The chunk pipeline in order

### 2.1 Whole-world pipeline (`0x14110c370`, `src/terrain.rs:1544`, OBSERVED)

Decompiled call order (`sub_14110c370__14110c370.c`):

| # | call | meaning (INFERRED from callee behaviour) |
|---|---|---|
| 1 | `sub_14191cb00(&var_1950)` | `World::new` |
| 2 | `sub_14106fde0(&var_1ae8, arg3, arg2, arg4, arg12)` | build `NoiseSet` (seed, size, flag, terrain) |
| 3 | `sub_140a09870(&data_142df69c8, ...)` | loadbar/progress span (`"PEBBLE_TRAVEL\tloadbar: "`) — before every stage |
| 4 | `sub_141070fb0(&var_1ae8, rdi_1, 8, ...)` (×2) | first terrain stage (`terrain.rs:1878`, 16345 bytes) |
| 5 | `sub_140c81b00`, `sub_140c81470`, `sub_1419b5e10`, `sub_140f15830(...,1)`, `sub_142462f10` | setup helpers |
| 6 | `sub_1425c76f0(&var_1c88, "PEBBLE_LANDS", 0xc)` | string tag "PEBBLE_LANDS" |
| 7 | `sub_141085310` (`terrain.rs:1186_5`) | fill pre-stage |
| 8 | `sub_1410d4780` (`ocean.rs:73_2`) + `sub_14108e080` | ocean/water mask |
| 9 | `sub_141060e50` (`terrain.rs:1186_2`, 16278 B) | **relief / height** |
| 10 | `sub_14106a1f0`, `sub_14106eed0` | helpers |
| 11 | `sub_14104bc10` (`terrain.rs:1186` / `banks.rs:87`, 11382 B) | banks/shore |
| 12 | `sub_141050390`, `sub_14106ced0` (`terrain.rs:1186_3`, 8178 B) | helpers/pattern |
| 13 | `sub_14104ace0` (`banks.rs:67`), `sub_14107fdc0` (`terrain.rs:1186_4`, 21829 B), `sub_14105cfb0` | banks / surface |
| 14 | **`sub_141079920(&var_1ae8, &var_1950, ...)`** | **pattern stage** (25755 B) |
| 15 | **`sub_141091360(&var_1c88, &var_1ae8, &var_1950, &var_1ca0, var_1d18, var_1d10)`** | **terrain fill** (150904 B) |
| 16 | `sub_1410167d0(&var_1ae8)` | free NoiseSet |

### 2.2 Streaming per-chunk pipeline (`0x1412258c0`, OBSERVED, decompiled)

`sub_1412258c0(out, seed, terrain, cx, cz, flag, probe)`:

| # | call (line in decompile) | meaning |
|---|---|---|
| 1 | `sub_14106fde0(&var_3710, seed, 0x9c, 1, terrain)` | world `NoiseSet` (156 chunks) |
| 2 | `sub_14106fde0(&var_33e0, seed, 0xc, 0, terrain)` | local `NoiseSet` (12 chunks) |
| 3 | `wx = cx mod 156; wz = cz mod 156; sub_14106fde0(&var_18c0, seed ^ (-0x5f89e29b87429bd1*wx) ^ (-0x18fc812e5f4bd725*wz), 0xc, 0, terrain)` | per-chunk salted `NoiseSet` |
| 4 | `sub_14121e9a0(&var_3578, seed, wx<<4, wz<<4)` | per-chunk base/position struct |
| 5 | `sub_14121ed80(&var_3888, &var_18c0, &var_3710, &var_3578, World::new(&var_18c0, 0xc), ..., wx, wz, ...)` | **heightmap / relief grid** (27447 B) for the 12-chunk window |
| 6 | **`sub_141079920(&var_3710, &world, ..., sub_1410ce3a0(&var_3780, &var_3710), ...)`** | **pattern stage** (biome cells computed by `0x1410ce3a0` and passed in) |
| 7 | **`sub_141091360(&var_3248, &var_33e0, &world, &var_3888, ...)`** | **terrain fill** into the temp World |
| 8 | `sub_14116b4e0(&world, &var_18c0, ..., ...)` ×4 | post-fill stage (`terrain.rs:666_2`, 9559 B) — 4 quadrants/passes |
| 9 | `sub_1411055f0`, `sub_141209b60`, `sub_140686280`, `sub_14120c7d0`, `sub_1411adb10` ×3, `sub_141215430`, `sub_140cfea70`, `sub_141214ec0` (beach_spawn.rs:70_3), `sub_141213b70` ×2, `sub_1411b6420` ×2, `sub_1406860a0`, `sub_14149a4a0`, `sub_14121c9c0` | features: spawn/beach, caves, structures, trees (see 2.4) |
| 10 | `sub_140d43b70` (`structures.rs:1065`, 11505 B), `sub_141148600` | **structures** |
| 11 | `sub_141016a20`, `sub_141014fb0` | free/cleanup helpers |
| 12 | `sub_140d91360`, `sub_140d9c8e0`, `sub_140d989d0`, `sub_140d9e670`, `sub_1411cccc0`, `sub_1411ccf10`, `sub_140da76e0` | mineshaft / dungeon stages |
| 13 | `sub_14121adc0(&world, &var_18c0, ..., ...)` (`streaming.rs:84`, 5649 B) | streaming post-pass |
| 14 | `sub_141941aa0(&var_18c0, cx >= 0x17, sub_141832ad0(...))` | profiling/optional helper |
| 15 | `sub_141923c50(&world, ...)` ×3, `sub_14197ece0`, `sub_140b22560` | section writes / flags |
| 16 | `sub_14104e890` (`ocean.rs:73`, 6903 B), `sub_141050ed0` | **ocean** |
| 17 | `sub_1410c60b0(&world, &var_3248)` | read-back (get_block) |
| 18 | `sub_14120bd00`, `sub_14149a4a0`, `sub_141208ee0` | extra passes |
| 19 | **`sub_140e80820(&var_18c0, ...)`** (`terrain/tidy.rs:59`, 6990 B) | **tidy / final cleanup pass** |
| 20 | `sub_141912e10(&var_18c0)` | loadbar |
| 21 | `sub_1412258c0(&var_3248, seed, wx, wz, ..., 1, ...)` (recursive, line 1710) | recursive call for the **neighbouring chunk** (seam features) with probe=1 |

Then the temp World + summary are copied into the 0x1988-byte result at `0x1412289bc`/`0x1412289c4`/
`0x1412289d5` (`memcpy(dst=rsp+0x880, src=rsp+0x2208, 0x1868)` — prior round, re-verified).

### 2.3 The terrain fill `0x141091360` in detail (OBSERVED, disassembly only)

Signature (prologue at `0x141091360`, 150904 bytes, stack `0xd98`):
```
rcx = out summary (0x60 bytes)     -> [rsp+0xce8]
rdx = NoiseSet (0x198 bytes)       -> [rsp+0x98]   ; reads [rdx+0x188] = size<<4
r8  = World (temp, 0x1868 bytes)   -> [rsp+0x50]
r9  = heightmap/relief grid        -> [rsp+0xc60]
5th = config/recipe struct         -> [rsp+0xe00]   ; fields +0x20, +0x28, +0x48 ...
6th = optional extra (0x14110c370 passes var_1d10)
```
It is a **single monolithic function** (BN's decompiler returns None on it — 150904 bytes).
Its call sequence (`fn_digest --all`, 934 calls, 609 runs) groups into phases (INFERRED from
callee identity; addresses are call sites):

1. **Setup** `0x141091407..0x141094837`: section access `0x141923c50`; 2 fresh `Noise::new`
   (`0x1410c2a10` at `0x1410917d7`); noise samplers `0x141052170` (12×); cavebiomes helper
   `0x1410cda10` (`cavebiomes.rs:139`) at `0x141092dd8`; rocks `0x1410e3bb0` (`rocks.rs:102`)
   at `0x141094837`.
2. **Column / height pass** `0x141094853..0x141099667`: `0x140c814e0`/`0x140c81470`,
   `0x141035b90` (`terrain.rs:1300`), `0x1410c6220` (get_block variant), `0x14103d220`,
   `0x1410c60b0` (get_block), `0x14197b790`/`0x14197b3b0` (block-state tests), `0x1410e78b0`,
   `0x14110ad30`, `0x14111a250` (15×).
3. **Surface / material pass** `0x1410999bd..0x14109a730`: `0x1406f6570`, `0x140c84400`,
   `0x140634c40`, `0x140611870`, `0x14110a950`, `0x1406b25a0`, `0x140c81860`, `0x14110b070`,
   `0x14074ce50`, `0x14083e320`, `0x14123f480` (`mineshaft_geology.rs:19`).
4. **Mineshaft / structures pre-pass** `0x14109a9d6..0x14109aedf`: `0x1406a7ac0`,
   `0x141a33370` (`mineshaft/trestles.rs:84`), `0x1416590b0`, `0x141681190`, `0x1418bbe40`.
5. **Terrain stage A** `0x14109b4a5..0x14109e617`: `0x14197b3b0` (blocks.rs:1638),
   `0x14103a880` (×7), `0x1410f8390`, `0x14195f6f0`, `0x14110f370`/`0x14110be00` (trees-like
   helpers), `0x1406db650`.
6. **Terrain stage B** `0x14109ecd6..0x14109f5ab`: `0x141074f90` (`terrain.rs:1300_4`, 18824 B)
   at `0x14109facd`; `0x141039e80` (×15); `0x14110f760`; `0x1410f8240` (25×); `0x141039c90`
   (`mineshaft_drifts.rs:280`, ×11); `0x1418b8380`; `0x1419256b0` (set_block, ×18).
7. **Caves / cave biomes** `0x1410a6792..0x1410a7db0`: `0x141a8d480` (×6); **`0x1410cf050`
   (`cavebiomes.rs:46_2`, 19800 B) at `0x1410a7d0c`**; then **`0x141086eb0` (`terrain.rs:1186_6`,
   28945 B) at `0x1410a7df8`**; terrain-number check `0x22` at `0x1410a7e05`.
8. **Relief / ocean / shores** `0x1410a7e6e..0x1410a96bd`: `0x1414be910`, `0x1414bd2c0`,
   `0x141066580` (noise grid), `0x1411ad100`, `0x1414c19a0`, `0x14180e840`, `0x141471db0`,
   `0x1414bfac0`, `0x1414c0230`, `0x1414c42e0`, `0x141050bc0`, `0x1414beac0`, `0x1414c0900`,
   `0x1414bf500`, `0x1414c3700`, `0x1414c2810`, **`0x1410555d0` (`relief.rs:1213`, 4392 B) at
   `0x1410a96bd`**; terrain check `0x23` at `0x1410a96ca`.
9. **Foliage / ore / detail** `0x1410a9eaa..0x1410ad01e`: `0x1406682f0`, `0x14103a070` (49×),
   `0x14110ad30`, `0x14110bca0`, `0x1410cd1c0`, `0x1410df9c0`, `0x140d93330`, `0x141a30c00`
   (12×), `0x1419256b0` (set_block ×9), `0x1417dda10`, `0x1418066e0`, `0x141038fd0` (×11).
10. **Terrain stage C / caves** `0x1410adf35..0x1410af055`: `0x141035ce0`, `0x141035b90`,
    `0x14100d8b0`, `0x140d90da0`, `0x1410df9c0`, `0x141066580` (×4).
11. **Ocean** `0x1410afdc0..0x1410b0a61`: `0x1410bf340` (×2), **`0x1410d5f60` (`ocean.rs:73_3`,
    24088 B) at `0x1410afdee`**; `0x140a088c0`.
12. **Shore / beach / fishing** `0x1410b0aed..0x1410b283d`: `0x1410f6500` (`fishing.rs:158`),
    `0x14186d0f0`, `0x1417dda10`, `0x141035db0` (×19), `0x14111a250`, `0x141924700`,
    `0x14103b880`, `0x1410376b0` (×10), `0x14103aee0` (×11), `0x1418ba5d0`, `0x141a30da0`,
    `0x1417df600` (×3).
13. **Final detail pass** `0x1410b2e2d..0x1410b60d1`: `0x140d39e00`, `0x141119d50` (std
    thread_local accessor), `0x141036390` (×10), `0x14083e320`, `0x141013910`,
    `0x141a62140`/`0x141a62380`/`0x1425ab8c0` loops (last call `0x1410b60d1`).
14. Summary written to `out` (0x60 bytes) at the tail (`0x1410b3441..`, prior round).

**Block writes**: every block write inside the fill goes through `0x141923c50(world, pos,
state)` (2721 bytes; OBSERVED: reads `arg3.w >> 6` for block id and tests `(arg3 & 0x3c) ^
0x20`, block id vs `0x2e`; reads World `+0x17f8`, `+0x1844`, `+0x1860`), and `0x1419256b0`
(`set_block`, 11440 bytes, bounds `y < 0x80`, `size<<4`; calls `0x14188de40(world, cx, cz)` to
check the chunk exists). Reads go through `0x1410c60b0` (`get_block`, 357 bytes: out-of-range
`y` returns `0x240` bedrock unless `World+0x1861 != 0`) and `0x1410c6220`.

### 2.4 Stage catalogue (function, size, module hint, gates)

| stage | address | size | module hint (map) | what it does / writes | gated by |
|---|---|---|---|---|---|
| height/relief grid | `0x14121ed80` | 27447 | `terrain.rs:1186_8` | allocates 0x14400 B (288×288) grid; loops 18×18 chunks (`arg7-3`,`arg8-3`, mod 156); samples `0x1410c8320` ×8; calls `0x1410512f0` for octave i=0..14 | always (streaming) |
| per-octave height | `0x1410512f0` | 891 | — | smoothstep + noise `sub_14111a750(seed^salt, ...)` + 128-entry curve interp (see 3.4) | amplitude > 0 |
| biome cells | `0x1410ce3a0` | 3246 | — | cell size = `size/96` (max 1); reads `NoiseSet+0x108` bit0 / `+0x114`; samples `0x14100d5b0` ×8, `0x141ac0ec0`, `0x141066580` | always (passed into pattern stage) |
| pattern stage | `0x141079920` | 25755 | `cavebiomes.rs:46` | 3 noise instances from `0x50fcbed73 ^ (seed&48bits)`; loops world columns; writes blocks via `world+0xac8`; palette table `arg3`; `terrain>=12` branch (grid/pattern overlay) | terrain>=12 branch, seed |
| terrain fill | `0x141091360` | 150904 | `blocks.rs:1638_22` | monolithic stage 2.3; writes every terrain block | always |
| post-fill ×4 | `0x14116b4e0` | 9559 | `terrain.rs:666_2` | `0x141066580` noise, `0x141924700`, `0x1411be360`; 4 calls | always |
| cave biomes | `0x1410cf050` | 19800 | `cavebiomes.rs:46_2` | cave biome carving | terrain checks `0x22`/`0x23` nearby |
| cavebiomes helper | `0x1410cda10` | 2436 | `cavebiomes.rs:139` | cave biome cells | — |
| ocean | `0x1410d5f60` | 24088 | `ocean.rs:73_3` | water fill/ocean mask | always |
| ocean (small) | `0x14104e890` | 6903 | `ocean.rs:73` | ocean mask (whole-world + streaming tail) | always |
| relief | `0x1410555d0` | 4392 | `relief.rs:1213` | relief pass (height smoothing/terraces?) | terrain check `0x23` |
| banks / shore | `0x14104bc10`, `0x14104a850`, `0x14104ace0` | 11382/1164/— | `terrain/banks.rs:87,68,67` | shore/bank blocks | — |
| spawn camp | `0x14120a980`, `0x141041070`, `0x141041a50` | 4983/790/2371 | `terrain/spawn_camp.rs:254` | spawn camp placement | — |
| beach spawn | `0x14101d260`, `0x141211f90`, `0x141214ec0`, `0x141213db0`, `0x141053360` | 4422/4574/744/1050/687 | `terrain/beach_spawn.rs:345,70,107,237` | beach spawn point | — |
| structures | `0x140d43b70`, `0x140d46bd0`, `0x140d4d700`, `0x140d4ae10` | 11505/16945/5438/2167 | `structures.rs:1065,1059,992,252` | structure placement | — |
| mineshaft | `0x14123f480`, `0x141039c90`, `0x141a33370` | 20996/11×?/4591 | `mineshaft_geology.rs:19`, `mineshaft_drifts.rs:280`, `mineshaft_trestles.rs:84` | mineshaft geology/drifts/trestles | — |
| tidy | `0x140e80820` | 6990 | `terrain/tidy.rs:59` | final cleanup pass (streaming tail) | always |
| streaming post | `0x14121adc0` | 5649 | `terrain/streaming.rs:84` | post-pass (calls `0x141035b90`, `0x14197b3b0`, `0x141216e30`) | always |
| trees | `0x1410edad0` | 9768 | `trees.rs:430` | tree placement | — |
| rocks | `0x1410e3bb0` | — | `rocks.rs:102` | rock placement | — |
| ore art | `0x140b89690`, `0x141a95ba0` | 1022/78 | `ore_art.rs:91,107` | ore visual variants | — |

(Whole-world equivalents: `0x1410f8780` `terrain.rs:4169` 51790 B is the top-level whole-world
function calling `0x14110c370`; `0x141070fb0` `terrain.rs:1878` 16345 B; `0x141085310`;
`0x141060e50`; `0x14104bc10`; `0x14107fdc0`; `0x141074f90`; `0x141086eb0`; `0x1410d5f60`.)

### 2.5 Reconstruction (Rust-like pseudocode — RECONSTRUCTION, not source)

```rust
// ---- entry: legacy streaming per chunk (0x1412258c0) ----
fn generate_chunk_stream(seed: u64, terrain: u32, cx: i32, cz: i32, flag: u8, probe: u8) -> ChunkResult {
    let world_noise = NoiseSet::new(seed, 156, true, terrain);      // 0x14106fde0
    let local_noise = NoiseSet::new(seed, 12, false, terrain);
    let wx = cx.rem_euclid(156);
    let wz = cz.rem_euclid(156);
    let chunk_seed = seed ^ (-0x5f89e29b87429bd1i64 as u64).wrapping_mul(wx as u64)
                          ^ (-0x18fc812e5f4bd725i64 as u64).wrapping_mul(wz as u64);
    let chunk_noise = NoiseSet::new(chunk_seed, 12, false, terrain);

    let pos = chunk_origin(seed, wx << 4, wz << 4);                 // 0x14121e9a0
    let mut world = World::new(12);                                 // 0x14191cb00 (12x12 chunks)
    let height = build_height_grid(&chunk_noise, &world_noise, &pos, &mut world, wx, wz); // 0x14121ed80
    let cells  = biome_cells(&world_noise);                         // 0x1410ce3a0
    apply_pattern(&world_noise, &mut world, cells, ...);            // 0x141079920
    fill_terrain(&mut summary, &local_noise, &mut world, &height, cfg); // 0x141091360
    for _ in 0..4 { post_fill(&mut world, &chunk_noise, ...); }     // 0x14116b4e0
    features(&mut world, ...);                                      // spawn/beach/caves/trees/structures/mineshaft...
    structures(&mut world, ...);                                    // 0x140d43b70
    ocean(&mut world, ...);                                         // 0x14104e890
    streaming_post(&mut world, &chunk_noise);                       // 0x14121adc0
    tidy(&mut world);                                               // 0x140e80820
    if !probe { generate_chunk_stream(seed, terrain, wx, wz, ..., 1); } // seam neighbour
    ChunkResult { world, summary, ... }                             // 0x1988 bytes
}

// ---- noise set (0x14106fde0 + 0x1410c2a10) ----
struct Noise { perm: [u32; 256], d0: f64, d1: f64, d2: f64 }        // 0x818 bytes
struct NoiseSet {
    vecs: [Vec<Noise>; 11],   // lens 16,16,8,4,4,10,16,8,4,4,2
    flags: u32,               // +0x108
    seed: u64,                // +0x118/+0x120
    size_blocks: i32,         // +0x188 = size_chunks << 4
    centre: i32,              // +0x18c = -(size_chunks/2)
    size_shifted: i32,        // +0x190 = flag ? size<<4 : 0
    terrain: u32,             // +0x194
}
fn java_random_next(state: &mut u64) -> u64 { *state = (*state * 0x5DEECE66Du64 + 0xB) & 0xFFFF_FFFF_FFFF; *state }
fn noise_new(seed_scrambled: u64) -> Noise {         // 0x1410c2a10
    let mut st = seed_scrambled.wrapping_mul(0x5DEECE66D);   // (passed as *arg2 * 0x5deece66d)
    let mut p: [u32; 256] = core::array::from_fn(|i| i as u32);
    for i in 0..256 {
        let j = (java_random_next(&mut st) >> 17) as u32 % (256 - i) as u32;
        p.swap(i, (i + j as usize) & 0xff);  // exact index math from 0x1410c2a10
    }
    Noise { perm: p, .. }
}

// ---- height formula (0x1410512f0, per octave; RECONSTRUCTION of the math) ----
fn height_octave(prev: f32, amp: f32, noise: &NoiseSet, curve: &[f32; 128],
                 x: f32, z: f32, base: f32, sample: f32, ...) -> f32 {
    let mut h = prev;
    if amp > 0.0 {
        let hi = base + sample + h + 1.0;
        if base <= hi {                       // (decompiled as: if !(arg6 <= zmm2) return -4.0)
            h = prev - 30.0;
            let t = ((base - h) / 14.0).clamp(0.0, 1.0);
            let s = (3.0 - 2.0 * t) * t * t;                 // smoothstep
            if s > 0.0 {
                let n1 = noise2d(noise.seed ^ 0x3a7e, x, z, base, 30.0, 14.0, noise.size_shifted);
                let n2 = noise2d(noise.seed ^ 0x3a7f, x, z, ..., 20.0, 8.0, noise.size_shifted);
                // other branch: (28,12) and (9,6); weights 0.12 / 0.28
                let n = n1 * 0.12 + n2;
                let d = (n - 0.5) * (amp * s) * -2.4;
                h = base + d;                                 // zmm6 = base + arg1
            }
        }
    }
    let hc = h.clamp(min_h, 127.0);                           // 128-high world
    let i = hc.floor() as usize;
    curve[i] + (curve[i + 1] - curve[i]) * (hc - i as f32)    // linear interp in 128-entry curve
}
```
(`0x1410512f0` body: `arg1.d = arg1.d f+ -30f; zmm7 = (arg6 - arg1)/14f; clamp 0..1; zmm3 =
t*t; zmm12 = (3 - 2t)*t*t; arg1 = (n - 0.5f) * (arg2 * s) * -2.4f; zmm6 += arg1;` then
`floorf`, clamp `0..=0x7f`, `arg4[i] + (arg4[i+1]-arg4[i])*frac`.)

---

## 3. Noise implementation (`src/noise.rs`)

### 3.1 Algorithm family (OBSERVED)

- `0x1410c2a10` (`Noise::new`, 1515 bytes) builds a **256-entry permutation table**
  (`[u32; 256]` at +0, 0x800 bytes) by Fisher-Yates shuffle using a **Java `java.util.Random`
  LCG**: `state = (state * 0x5DEECE66D + 0xB) & 0xFFFFFFFFFFFF`, `nextInt(bound) = ((state >>
  17) * bound) >> 31`-style rejection loop (decompile: `rbp = (rbp * 0x5deece66d + 0xb) &
  0xffffffffffff; ... rcx_5 = (rbp u>> 0x11).d; temp1_1 = modu(rcx_5, 0x100 - i)`).
  Each `Noise` is 0x818 bytes: perm table (0x800) + 3 f64 at +0x800/+0x808/+0x810.
- Seed mixing: the noise constructor is seeded with `(seed & 0xffffffffffff) ^ 0x5DEECE66D`
  (`0x14106fde0`: `int64_t var_8c0 = (arg2 & 0xffffffffffff) ^ 0x5deece66d`), then each
  `Noise::new` receives `state * 0x5DEECE66D` and advances the shared state. **Only the low
  48 bits of the world seed affect terrain.**
- `NoiseSet::new` (`0x14106fde0`, 4556 bytes) creates 11 vectors of Noise instances, lengths
  **16, 16, 8, 4, 4, 10, 16, 8, 4, 4, 2** (92 instances), i.e. per-feature octave banks.
  Vec layout (OBSERVED from the tail stores): each `Vec<Noise>` is `{cap, ptr, len}` with
  cap == len; ptr/len byte offsets: v0 +8/+0x10 (16), v1 +0x20/+0x28 (16), v2 +0x38/+0x40 (8),
  v3 +0x50/+0x58 (4), v4 +0x68/+0x70 (4), v5 +0x80/+0x88 (10), v6 +0x98/+0xa0 (16),
  v7 +0xb0/+0xb8 (8), v8 +0xc8/+0xd0 (4), v9 +0xe0/+0xe8 (4), v10 +0xf8/+0x100 (2).

### 3.2 Sampling (`0x1410900c0` noise.rs:62, 4762 B; `0x1410c8320`, 3831 B; `0x141065100` noise.rs:151, 4409 B)

- `0x141065100` (`noise.rs:151`): builds a **3D grid** of `n*n*n` f64 (allocates
  `arg12 * arg13 * arg12 << 3`; returns `Vec<f64>{len, ptr, cap}`), filling from `arg3`
  noise instances starting at `arg3*0x818 + noise_base`.
- `0x1410c8320`: wrapper that calls `0x141065100` with the NoiseSet's vec5 (10 instances),
  vec6 (16), vec2 (8), ... at coordinates `(x << 2, z << 2)` — i.e. the height sampler.
- `0x1410900c0` (`noise.rs:62`): fractal sampler. OBSERVED: coordinate shift `(x + c) << 4`
  (`_mm_slli_epi32(_mm_add_epi32(unpacklo(arg4, arg5), *(arg1+0x18c)), 4)`), 48-bit LCG state
  in `arg3`, `% 9` / `% 6` random choices, angle `x * 3.14159274f / size`, recursive calls to
  itself at `0x141091213` and `0x1410912ab` (octave loop). `arg11` = remaining octaves,
  `arg10` = level (if `-1`, derived from `rbx`). (Exact per-octave weight formula not
  reconstructed — see "not determined".)
- `0x141051a40` (`noise.rs:246`, 1635 B): small cached-sample helper (16-byte sample records;
  `arg2 != 1` early-out; reads `arg1[6].b`). Used by `0x140005ac0` and `0x1404c8b40`, not by
  the fill itself.

### 3.3 `noise_cells`, `octaves`, `persistence`, `ridge`, `relief` (OBSERVED + INFERRED)

- `noise_cells`: the coordinate quantization — samples are taken at `(coord << 4)` / shifted
  by `centre = -(size_chunks/2)`; in the recipe `Terrain` struct it is the cell scale field.
  The per-feature banks' instance counts (16/10/8/4/2) bound how many octaves can be used.
- `octaves`: the loop in `0x14121ed80` calls `0x1410512f0(..., i, ...)` for `i = 0..14` (15
  layers) — the number of noise layers actually used per feature is bounded by the NoiseSet
  vec length (16 max).
- `persistence`: the per-octave amplitude decay (the `amp` argument in `0x1410512f0`; its
  numeric application in `0x14121ed80` is via the `arg5`/`zmm` accumulators, not fully
  decoded — INFERRED).
- `ridge`: the `-2.4` scaling and smoothstep envelope in `0x1410512f0`; the two noise calls
  with salts `^0x3a7e` / `^0x3a7f` and scales `(30,14)+(20,8)` or `(28,12)+(9,6)` are the
  ridge/relief noise pair.
- `relief`: the **128-entry f32 curve** `arg4[0..128]` linearly interpolated by the height
  (`arg4[i] + (arg4[i+1]-arg4[i]) * frac`), height clamped to `[min, 127]` and floored.

### 3.4 Special noise in the pattern stage

`0x141079920` creates 3 fresh `Noise` instances seeded `0x50fcbed73 ^ (seed & 0xffffffffffff)`
(and later `seed ^ 0x5deece66d`, `0x5d2a22288 ^ (seed & 0xffffffffffff)`, `seed ^ 0xdee9`,
`seed ^ 0x3a7e/0x3a7f` in `0x1410512f0`): per-feature salted seeds, 48-bit masked.

---

## 4. Data layout

| item | value | evidence |
|---|---|---|
| World struct | 0x1868 bytes; `size` u32 @+0x1844, wrap u8 @+0x1860, empty-read flag @+0x1861, sections ptr @+0xac8, sections len @+0xad0, chunk map @+0x17f8, world-source desc @+0x900, `+0x1320` | `0x141923b60`, `0x1410c60b0`, `0x141923c50`, memcpy 0x1868 |
| world size | `size` chunks per side; block width = `size << 4` | `0x141923b60` (`r10 = [w+0x1844]`; index `(z*size+x)`), `0x1419256b0` (`[w+0x1844] << 4`) |
| world height | **128 blocks** (y 0..127); out-of-range read returns 0x240 (bedrock) unless `+0x1861` | `0x1419256b0` (`rsi_1 u<= 0x7f`), `0x1410c60b0` (`r10_1 u>= 0x80` -> `0x240`) |
| section array | `size*size*8` slots × 32 bytes; slot = `(z*size + x)*8 + y` (`0x141923b60`: `(r10_5 << 3) + arg2[1]`, `<< 5` stride); wrap (`+0x1860 != 0`) uses `mod size` | `0x141923b60` decompile |
| section slot | layer 0 @+0..15 (blocks), layer 1 @+16..31 (light/aux: kind 0, @2 = `0xf000`) | `0x1407fbeb0` (`[rdi+0x10] = 0xf0000000`), prior round |
| block layer | `kind: u8 @0` (0 = uniform, `state: u16 @2`; 1 = full, `blocks: *u16 @8` (4096 u16 = 0x2000 bytes)) | prior round (`0x14198c340`), `0x1407fbeb0` writes `0x400000` / `0x400001` |
| cell order | `(x & 15) | ((z & 15) << 4) | ((y & 15) << 8)` | prior round (verified in World drop / mesher) |
| block state | `u16`: **block id = state >> 6**, low 6 bits = metadata/flags | `0x141923c50`: `uint16_t r9_4 = arg3.w u>> 6`; `((arg3.w & 0x3c) ^ 0x20)` |
| known states | 0x240 (576) bedrock, 0x40 (64) stone, 0xc0 (192) dirt, 0x100 (256) grass | `0x1407fbeb0` templates (`0x0240`, `0x0040`), prior round server template |
| generated chunk result | **0x1988 bytes** = World (0x1868) + 0x120 metadata; `0x141731030` copies `0x1988`; `0x1417aa3a0` writes the metadata: +0x1868=0, +0x1870=8, +0x1888=8, +0x18a0=4, +0x18b8=4, +0x18d0=4, +0x18e8=4, +0x1900=4, +0x1918=8, +0x1930=4, +0x1938=0, +0x1940=`{7, 12, 0, ...}` (20 bytes) | `0x141731030`, `0x1417aa3a0` |
| chunk buffer location | temp `World` on `0x1412258c0`'s stack (size 12 chunks = 192×192 blocks, i.e. a 12×12-chunk window around the chunk) | `0x1412258c0` (`World::new(..., 0xc)`), prior round `rsp+0x2208` |
| "blocks final" point | after `0x140e80820` (tidy) in `0x1412258c0`, right before the result copy at `0x1412289bc`/`0x1412289c4` (`memcpy 0x1868`) | prior round + call order |
| whole-world World | local World in `0x14110c370` (`&rsp+0x3e8`), size from caller, copied to `arg1` (0x1868) | prior round |

---

## 5. Threading

- **Worker job path** (OBSERVED): `0x14160d2d0` builds a chunk job (copies the descriptor:
  tag +0x20, seed +0x28 — prior round) -> `0x1415083b0` runs it (`0x1415083e4 call
  0x14121d4c0`) -> `0x14121d4c0` (4001 bytes) calls `0x1412258c0(&var_3398, arg2 /*seed*/,
  arg3 /*terrain*/, r14_3[1], r14_3[2], 0, 0)` twice (lines 94 and 196 of the decompile).
  `0x14121d4c0` is invoked only from `0x1415083b0`; `0x1415083b0` only from `0x14160d2d0`.
- **Synchronous paths**: `0x141731030` (probe) and `0x14179bb00` (world stream wrapper) call
  `0x1412258c0` directly; `0x14110c370` is called from `0x1410f8780` (whole-world
  `terrain.rs:4169`), `0x141105440`, `0x14110b9a0`, `0x14110bac0`, `0x14110c290`,
  `0x1411c9680`, `0x141935e80` (×3).
- **Thread count / pool**: NOT determined (the spawn site was not located). The generator
  itself is thread-agnostic: it takes the seed/terrain as arguments and only touches its own
  stack (`rsp+0x3a88` frame in `0x1412258c0`), a loadbar span global (`0x140a09870` with
  `data_142df69c8`), and std thread-locals (`0x141119d50` in the fill). A native hook that
  needs per-world state must either read it from the arguments (`rdx` seed / `r8d` terrain of
  `0x1412258c0`, the `World` at `r8` of `0x141091360`, the `NoiseSet` at `rdx`) or use a
  thread-local set at the entry of the same call (the same approach the flat_world mod used).
- **Per-world context reachable from generating code** (OBSERVED): yes, as arguments —
  `0x1412258c0` has `(seed, terrain, cx, cz, flag, probe)`; the `NoiseSet` (0x198 bytes) carries
  `seed @+0x118/+0x120`, `size_blocks @+0x188`, `centre @+0x18c`, `size_shifted @+0x190`,
  `terrain @+0x194`, `flags @+0x108`; the temp `World` carries the descriptor at `+0x900`
  (tag +0x920, seed +0x928, terrain +0x930, flag +0x934).

---

## 6. 2103 vs 2301

Method: for each 2301 function, matched its unique 10-byte body windows in the 2103 image
(script `%TEMP%\opencode\terrain-re\verify2103b.py`) and compared `.pdata` sizes; the
`docs/builds/2301/offsets.md` displacement map confirms the only *field* changes are World
`size 0x1814 -> 0x1844` (1857 sites), `wrap 0x1830 -> 0x1860` (1170 sites).

| 2301 | 2103 | size 2301 | size 2103 | verdict |
|---|---|---|---|---|
| `0x14106fde0` NoiseSet::new | `0x1408b1770` | 4556 | 4556 | SAME |
| `0x1410c2a10` Noise::new | `0x1408fef10` | 1515 | 1515 | SAME |
| `0x1410900c0` noise.rs:62 | `0x1408d1a70` | 4762 | 4762 | SAME |
| `0x141065100` noise grid | `0x1408a6b00` | 4409 | 4409 | SAME |
| `0x141051a40` noise.rs:246 | `0x1408926e0` | 1635 | 1635 | SAME |
| `0x1410c8320` sampler | `0x1408ff7e0` | 3831 | 3831 | SAME |
| `0x141079920` pattern | `0x1408bb2a0` | 25755 | 25755 | SAME |
| `0x141086eb0` fill stage | `0x1408c8860` | 28945 | 28945 | SAME |
| `0x1410ce3a0` biome cells | `0x140905bd0` | 3246 | 3246 | SAME |
| `0x14121e9a0` | `0x140a666a0` | 846 | 846 | SAME |
| `0x14121adc0` streaming.rs:84 | `0x140c22d50` | 5649 | 5649 | SAME |
| `0x140d13000` recipe | `0x140ec87f0` | 1628 | 1628 | SAME |
| `0x140e80820` tidy | `0x1415f1a10` | 6990 | 6990 | SAME |
| `0x14110c370` whole-world | `0x1409578a0` | 12283 | 12283 | SAME |
| `0x141731030` probe | `0x14142ef80` | 424 | 424 | SAME |
| `0x14179bb00` big wrapper | `0x141498ed0` | 5194 | 5194 | SAME |
| `0x141923b60` section accessor | `0x141a4be70` | 235 | 235 | SAME |
| `0x1407fbeb0` flat builder | `0x14132b700` | 6064 | 6064 | SAME |
| `0x1407fd660` flat decorator | `0x14132ceb0` | 7568 | 7568 | SAME |
| `0x1417aa3a0` flat chunk result | `0x141ac1490` | 302 | 302 | SAME |
| `0x141091360` **fill** | `0x1408d2d10` | 150904 | 143484 | diff (-7420) |
| `0x1412258c0` **streaming** | `0x140a6d800` | 15455 | 15452 | diff (-3) |
| `0x14121ed80` height grid | `0x140a66a80` | 27447 | 28023 | diff (+576) |
| `0x14116b4e0` post-fill | `0x1409af8e0` | 9559 | 9613 | diff (+54) |
| `0x1410cf050` cavebiomes | `0x140906880` | 19800 | 19768 | diff (-32) |
| `0x141074f90` fill stage | `0x1408b69f0` | 18824 | 18603 | diff (-221) |
| `0x1410512f0` height octave | `0x140ad1800` | 891 | 1033 | diff (+142) |
| `0x141203d10` dims streaming | `0x141ac2200` | 20166 | 19628 | diff (-538) |
| `0x1411fba50` dims custom | `0x140a3d350` | 24370 | 24253 | diff (-117) |
| `0x14121d4c0` job worker | `0x140a651b0` | 4001 | 4046 | diff (+45) |
| `0x14191cb00` World::new | `0x141a44eb0` | 16901 | 16751 | diff (-150) |
| `0x141923c50` block setter | `0x141a4bf60` | 2721 | 2799 | diff (+78) |
| `0x1419256b0` set_block | `0x141a4da10` | 11440 | 11025 | diff (-415) |
| `0x140d43b70` structures | `0x140efc690` | 11505 | 11447 | diff (-58) |
| `0x1410d5f60` ocean | (not matched) | 24088 | — | — |
| `0x1410c60b0` get_block | (not matched) | 357 | — | — |

Conclusion: **the 2103 generator is the same pipeline and the same noise/pattern code** (all
noise, pattern, biome-cell, tidy, recipe, wrappers, flat-worldgen functions are byte-size
identical). Only the World-field offset move (0x1814->0x1844, 0x1830->0x1860) and minor codegen
changes explain the size differences in the big monoliths; the terrain-number comparisons
(`cmp dword [rbp+0x194], 0x23` etc.) are present in 2103 too (3 occurrences of the `0x23` one
in 2103 vs 1 in 2301 — a small re-inlining difference). The 2301 hook sites are NOT directly
reusable for 2103; the 2103 counterparts above are the starting points.

---

## 7. Built-in flat world generator (observed; sibling covers strategy)

- **`0x1407fbeb0`** (`src/worldgen.rs:47`, 6064 bytes, map name `src_world_rs_353_18`):
  `fn flat_world(out: *mut World, size: i32)`. `World::new` then for every `(x,z)` column:
  section +0 = full (`kind=1`), blocks = a copy of the template where **y-layer 0 (first 256
  u16) = 0x0240 (576 bedrock)** and the rest = `0x0040` (64 stone) (`memcpy(rsi, [0x14270ac80]
  "40 02 40 02...", 0x200)`); section +1 = uniform `0x40` (64 stone) (`mov dword [rbp],
  0x400000`); section +2 = uniform `0x40`; section +3 = full (`0x400001`) with a copy of the
  all-64 template; sections +4..+7 = uniform air (kind 0 state 0, layer 1 `0xf000`). Result:
  bedrock at y=0, stone y=1..63, air y=64..127 (a 4-section-tall solid slab).
  (`0x1407fbeb0__1407fbeb0.c`; raw bytes `0x14270ac70` = 0x0040 ×8, `0x14270ac80` = 0x0240 ×8.)
- **`0x1407fd660`** (7568 bytes): `flat_world_with_features(out, size, seed)` — calls
  `0x1407fbeb0(out, size)`, then loops `i = 0..0xe` (14) features: polar placement around
  the centre (angle = rand*2π, radius = rand*26 + 7, from a splitmix64-style hash of `arg3`),
  stamps blocks with `0x1419256b0` (set_block) at `y = 0x40` (64).
- **`0x1417aa3a0`** (302 bytes): wraps `0x1407fbeb0(&world, 0xc)` into the 0x1988 chunk-result
  layout (metadata: 8,8,4,4,4,4,4,8,4 + `{7, 12, 0, ...}`). Called from `0x141509f60`.
- Callers: `0x1407fd660` <- `0x1417be8c0` (called by `0x140d79ea0` `dims.rs:2771` and
  `0x1417bf090`) and `0x141935e80` (preview/world generator, also calls `0x14110c370` ×3 and
  `0x14106fde0`). `0x1417aa3a0` <- `0x141509f60` <- `0x14160e6e0`.
- **Important for a flat hook**: the game already has a complete flat-world builder
  (`0x1407fbeb0` + `0x1407fd660`) in the `worldgen` module; a native hook could either call it
  or mirror its exact section writes. The existing `flat_world` mod flattens after the fact,
  which is why it fights the normal generator.

---

## 7b. What triggers the flat builder (follow-up)

### 7b.1 The task/future system behind the flat call (OBSERVED)

`0x1417aa3a0` (the flat 0x1988 chunk-result wrapper) is called from **exactly one** site:
`0x141509f60` at `0x141509f81` (`call 0x1417aa3a0`), and only when a flag byte is non-zero.

**`0x141509f60`** (`0x141509f60..0x14150a0b4`, 340 bytes — no BN function, read by linear
disassembly): a task body taking `rcx = task = { state[0], state[8], state[0x10..0x20] }`
(task+0x10 = request+0x10, task+0x18..0x20 = request+0x18..0x20, so task+0x1c = request+0x1c):
```
0x141509f6f  mov rsi, rcx
0x141509f72  cmp byte [rcx+0x1c], 0
0x141509f76  je  0x141509fe1            ; flag == 0 -> full preview generator
0x141509f78  mov rdi, [rsi+0x10]
0x141509f7c  lea rcx, [rsp+0x40]
0x141509f81  call 0x1417aa3a0           ; FLAT: flat_world(&world, 0xc) -> 0x1988 result
0x141509f86  mov [rsp+0x3530], rdi
0x141509f8e  lea rcx, [rsp+0x1bd8]; lea rdx, [rsp+0x40]; mov r8d, 0x1958
0x141509fa1  call memcpy 0x1426253a0    ; copy 0x1958 bytes of the result
0x141509fa6  mov qword [rsp+0x1bd0], 4   ; result tag = 4
0x141509fb2  lea rcx, [rsp+0x40]; lea r8, [rsp+0x1bd0]; mov rdx, rsi
0x141509fc2  call 0x14174c0e0           ; send / complete result
...
0x141509fe1  mov rdi, [rsi+0x10]        ; flag == 0:
0x141509fe5  mov eax, dword [rsi+0x18]
0x141509fe8  cmp eax, 0xa; setb [rsp+0x30]; mov [rsp+0x28], eax; mov byte [rsp+0x20], 1
0x14150a001  lea rcx, [rsp+0x3760]; mov rdx, rdi; mov r8d, 1
0x14150a00a  call 0x141935e80           ; FULL preview generator (0x141935e80)
0x14150a017  call 0x14191b6f0
... copy 0x1958 bytes, tag 4, call 0x14174c0e0 ...
0x14150a074  call 0x1417d3490           ; drop the task
```
So the flat builder and the full preview generator are **two branches of the same world-preview
task**, selected by `request+0x1c != 0` (OBSERVED). The task is the poll of a boxed future:

- **`0x14160e6e0`** (vtable row at `0x142e518a0`: `{8, 0x14160e6e0, 0x1414ee9f0, 0x1e8}` —
  poll fn / drop fn / state size 0x1e8; OBSERVED from `qword_peek` at 0x142e518a0..0x142e518b8):
  copies the 0x1e8-byte state, calls `0x1415074b0` (→ `0x1425b2ab0`, a tiny helper), builds
  the 0x20-byte task `{state[0], state[8], state[0x10], state[0x18]}` and calls `0x141509f60`,
  then completes the oneshot at state+0x1e0 (refcount dec).
- **`0x1414ee9f0`** (120+ lines, row slot 0x142e518b0): `drop_in_place` of that 0x1e8-byte
  state (drops fields at +0x30, +0x20, +0x1c0, +0x1e0).
- **`0x14151eea0`** (`0x14151eea0..0x14151f3f2`, 1362 bytes): the **thread spawner** for this
  future type: reads env var `RUST_MIN_STACK` (`0x142e5a718`, len 0xe; default 0x200000),
  copies the 0x1c0-byte request (its 7th stack arg) into a fresh 0x1e8 state, stores the
  Arc/oneshot, loads the vtable pointer with `lea rax,[rel 0x142e518b0]` at `0x14151f1d1`
  (`mov [rsp+0x68], rax`), allocates a 0x18-byte box and calls `0x14259f600` (thread spawn);
  "failed to spawn thread" panic at 0x14173eb9b.
- Sibling future: row `0x142e51888` = `{8, 0x14160e500, 0x1414ee970, 0x48}`, spawned by
  `0x14151e8f0` (also reads `RUST_MIN_STACK`), poll `0x14160e500` → calls `0x1415074b0` +
  **`0x141509ea0`** (185 bytes; calls `0x14173c990` on state+0x10) — the sibling "world state"
  task, not the flat builder. Third future: row `0x142e51870` (`0x1414ee8e0`, size 0x1be0),
  spawned by `0x14151f400` (called from `0x14173d420`).
- Callers of `0x14151eea0`: **`0x14173e120`** (`call 0x14151eea0` at `0x14173e8ad`) and
  `0x14100cf50` (`call 0x14151eea0` at `0x14100cf97`; a 113-byte monomorphized wrapper with
  **no references outside .pdata** — dead/inlined). `0x14100ced0`/`0x14100cfd0` are the same
  wrappers for the other two futures.
- **`0x14173e120`** (3431 bytes, an async state machine): called by
  `0x1403b3710` (`src/multiplayer/quick_cross.rs:155`, call at `0x1403b5b93`),
  `0x1404d06c0` (`quick_cross.rs:262`, call at `0x1404d0fa9`) and `0x1403cbef0`
  (`world.rs:371`, call at `0x1403ccfcf`). It compares realm-id strings against
  `".creative-test"` (15-byte prefix at `0x14173e34e`; exact 47-byte string at `0x14173eaf4`
  with `cmp rdx, 0x2f` and SSE compares against `0x142e5ed4f`/`0x142e5ed5f`) and builds the
  0x1c0-byte request for `0x14151eea0` at `rsp+0x100` (0x14173e7c8..0x14173e8ad):
  +0x00 = message variant (1 or 2), +0x08 = Vec len, +0x10 = Vec ptr, +0x18 = Vec cap
  (`0x14173e820 mov qword [rsp+0x118], rax`), +0x20 = 1, +0x28 = r13,
  +0x30..+0x1b0 = 0x180-byte descriptor copy (`memcpy(rsp+0x130, [rbp+0x53e0], 0x180)`),
  +0x1b0 = r14, +0x1b8 = edi (u32), +0x1bc = byte `[rbp+0x53d8]`.
  In this path request+0x1c is byte 4 of the qword at +0x18 — for the `[rsi]==2` (realm-id
  string Vec) branch that is the Vec capacity's 5th byte = **0** for any realistic string, so
  the flag is 0 and the **full** preview generator `0x141935e80` runs (OBSERVED for that
  branch; the `[rsi]==1` branch jumps to the same join with `rsp+0x90`/`rsp+0xa0` not written
  in the same block — INFERRED to be the only way `request+0x1c` could be nonzero, or the
  flat branch is reached from code not found). The same function stores the
  `".creative-test..."` match byte into the 0x48-state job (`0x14173e6fa mov byte [rsp+0x11c], al`
  → `call 0x14151e8f0` at `0x14173e753`).

**Interpretation (INFERRED):** the `0x14151eea0`/`0x14160e6e0`/`0x141509f60` future is the
**world-preview / quick-cross snapshot job** — it produces a 0x1958-byte copy of a 0x1988
world result (tag 4) and sends it through `0x14174c0e0` to the quick_cross state machine
(`0x14173e120`'s callers). Its flat branch (`0x1417aa3a0`) builds the 12-chunk flat world as
that preview result.

### 7b.2 The client's own word: "Superflat" = the private Test world (OBSERVED, verified)

The debug overlay `0x140047400` (`0x140047400..0x14004880a`, 5130 bytes) computes the world
label (disassembly `0x1400478e3..0x1400479c4`, decompile `sub_140047400__140047400.c`
lines 115–160):
```
default: r13 = "Superflat" (0x1426e8a95, len 9)
0x1400478f7  cmp byte [r15+0xaf44], 1 ; jne 0x14004791f
0x140047911  cmp qword [r15+0xaf38], 0 ; jne 0x1400479c4      ; -> Superflat
0x14004791f  cmp byte [r15+0xaf40], 1 ; jne 0x1400479af
0x14004792d  mov rax, [r15+0xb510] ; cmp rax, -1 / eax, 2 ; jne normal
0x14004793f  mov rcx, [r15+0xb528] ; cmp rcx, 0xf ; jb normal
0x14004794c  mov rax, [r15+0xb520]
             xor with ".creative-test" (qwords 0x142e5ed40 / 0x142e5ed47)
             cmp rcx, 0x2f ; jne normal
             SSE compare [rax+0xf] vs 0x142e5ed4f, [rax+0x1f] vs 0x142e5ed5f
             all equal -> jmp 0x1400479c4                          ; -> Superflat
normal (0x1400479af):
  if [r15+0x29e0] == -1 {  label = "Unclassified" (0x1426e8a80, 12 chars)
                           if [r15+0x5278] != 0: 8-entry biome-name table at 0x1426e8a00
                           (Plains, Snowy Forest, Redwoods, Desert, Snowy Plains, Autumn Forest, ...) }
  else                     label = "Dimension" (0x1426e8a8c)
```
So the client calls a world **"Superflat"** iff
`(client+0xaf44 == 1 && client+0xaf38 != 0)` **or**
`(client+0xaf40 == 1 && realm-id string == ".creative-test:00000000000000000000003026121811")`
— i.e. the **private Test world** (`.creative-test:...`, 47 chars, string at `0x142e5ed40`).
Anything else is "Unclassified" (legacy seed world, tag == -1) or "Dimension" (any non-(-1)
world-source tag).

The same predicate (identical constants and offsets) is used in:
- `0x1402200d0` (5192 B, called from the artscreen `0x140049bb0` at `0x14004b2f3`,
  `0x140050ad2`) — the artscreen's "am I in the creative test world" check.
- `0x140463f70` (994 B, called from `homes_menu.rs` `0x1404644b0` at `0x140465605`,
  `0x1404661de`) — the homes-menu action that toggles the test world.
- `0x1403ff380` (12997 B, the **console command handler**, called from `commands.rs`
  `0x140078e70` at `0x140078f1a`, also in a command table in `.rdata` at 0x1430d23a5) —
  `case 5: if ((*(_Buf1+4) ^ 0x74) | (0x7365742f ^ *_Buf1)) == 0  →  sub_1401a2960(arg1)`
  i.e. the **`/test`** command. Its help string (0x1426f6f19 region):
  `"Magic Mirror: /homeOwner: /test switches between your private Test world and your current realm."`
  and `"/test exit   /spawn   /tp x y z   /gm creative|survival|spectator..."`.

### 7b.3 The client fields (OBSERVED / INFERRED)

| field | what it is | evidence |
|---|---|---|
| `client+0x29e0` | world-source descriptor **tag** of the current world (`-1` = legacy seed world; `!= -1` = dimension-record world). Same descriptor as `World+0x900` (tag at desc+0, seed desc+8, terrain desc+0x10, flag desc+0x14). Read by the overlay label. | `0x1400479af cmp qword [r15+0x29e0], -1`; `0x1400479bd lea r13, "Dimension"` |
| `client+0xb510` | current realm id enum tag (2 = string variant; 1 = numeric) | `0x14004793a cmp eax, 2`; `0x1402200d0` same |
| `client+0xb520` / `+0xb528` | realm id string ptr / len (len == 0x2f for the creative-test id) | `0x14004793f/0x14004794c` |
| `client+0x5278` | pointer to biome info (biome name lookup for legacy worlds) | `0x1400479af` region (`rdx_35 = *(arg1+0x5278); sub_141046430(&var_2c8, rdx_35+0x10, ...)`) |
| `client+0xaf40` | Test-world active flag (byte, ==1 while the private Test world is in use) | `0x14004791f`; `0x1401a2960: if (*(arg1+0xaf40) != 1) return;` |
| `client+0xaf38` | Test-world state counter/flag (qword; `!= 0` also forces Superflat) | `0x140047911`; `0x1401a2960: if (*(arg1+0xaf38) != 0) { *(arg1+0xaf45)=1; return; }` |
| `client+0xaf41, 0xaf43, 0xaf45, 0xaf46` | Test-world transition flags (set by `0x1401a2960`: `af45=1`, `af46=2`, `af41=1`) | `0x1401a2960` decompile |
| `client+0xaf44` | second "test world / creative" flag byte (==1 with af38!=0 also forces Superflat) | `0x1400478f7`; `0x140463f70`, `0x1402200d0`, `0x1403ff380` read it |

Test-realm module: `src/multiplayer/test_realm.rs` has one source-map function `0x1401a22f0`
(handles a **ServerMessage with `*(arg2+0x14) == 0x142`** — a TestRealm frame — updating maps
at `client+0x195c8`/`0x18fa0` and spawning work with tag 0x142), followed by the tick
`0x1401a2960` (392 B) which toggles the af4x flags. The realm id is a **compile-time constant**
`".creative-test:00000000000000000000003026121811"` (47 chars at `0x142e5ed40`), compared
byte-for-byte in all five sites above (no server field is read for it). The test world is the
player's **private Test world** toggled by `/test` (help text), the homes menu
(`0x140463f70`) and the artscreen (`0x1402200d0`).

### 7b.4 The lab chain (dims preview) and the size question (OBSERVED)

- `0x140d79ea0` (`dims.rs:2771`, 6260 B) → `0x1417be8c0` (1997 B) → `0x1407fd660(out, size, seed)`:
  `0x1417be8c0` computes the size from a record: `rdx_3 = max(var_3450*0x11, var_344c + 12*var_344c)`
  then `rdx_4 = rdx_3 + 0x2f` (or +0x3e), `size_chunks = rdx_4 >> 4` — **size is a computed
  parameter, not hard-coded** (only `0x1417aa3a0` hard-codes 0xc = 12).
- `0x140d79ea0` is called from `0x14030f390` (`world.rs:371`), `0x14150a0c0` (loading/diag
  "diag_prepare_ms / diag_capture_journal_ms / diag_capture_pages_ms"), `0x14150d8f0`,
  `0x1417acb60`; `0x141935e80` (the full preview generator that also calls `0x1407fd660`,
  `0x14110c370` ×3 and `0x14106fde0`) is called from `0x14011d1b0`, `0x141509f60`,
  `0x14150a0c0`, `0x1417acb60`, `0x141935e50`, `0x1419388e0`, `0x141939df0`. These are the
  **world preview / loading screen** generators (client-local, a preview world built for the
  realm you are about to enter — not the streamed realm itself).
- So `size` is a parameter of `0x1407fbeb0`/`0x1407fd660`; any size works (loops `size×size`
  columns, 0x2000 bytes per full section); 12 is used only by `0x1417aa3a0` (the lab/preview
  chunk result), and the dims-preview path computes its own size.

### 7b.5 The "Dimension Lab" and the lab wire frames (OBSERVED)

- Strings: `0x142e88eab "Dimension Lab"`, `0x142758ac8 "Dimension Lab grass palette"`,
  and WGSL source comments at `0x142eaeed9`:
  `"Dimension Lab keeps a compact swatch bank at the foot of the material atlas. Use the world
  seed and the tile, never the camera or chunk index. fn lab_kind(layer: u32) -> u32 { ... }
  fn lab_timber(rgb: vec3<f32>, p: u32) -> vec3<f32> { ... }"` — a **shader palette** for lab
  worlds.
- `0x140a56aa0` (the function containing the `"missing Dimension Lab grass palette"` panic at
  `0x140a56fda`): hashes the seed (splitmix-style: `(seed ^ salt) + -0x61c8864680b583eb`, ...)
  to pick one of **29 grass palette entries** (bitmask `0x106f7f87`) from the lab palette
  tables `0x1427608c9/8e6/903/920/93d/8ac`, next to `src/dims/lab/colors.rs` (`0x140a55980`,
  2871 B). The lab modules in the dims generator are `lab/regions.rs` (`0x140ea4910`),
  `lab/hallway.rs` (`0x1417c0b00`), `lab/rolls.rs`, `lab/colors.rs`, `lab/variety.rs` — the
  **Dimension Lab is the client's dimension-design preview world**: a `dims` realm generated
  by `0x141203d10` with the lab recipe, rendered with the lab shader/palette (not the legacy
  seed generator).
- Wire frames (strings): `ServerMessage::BuildCarry` with **3 elements** (`0x14272de88`) and
  `ServerMessage::LabCarry` with **2 elements** (`0x14272ded8`), both in the ServerMessage
  enum name table `0x142e65b53` ("BuildCarrystruct variant ServerMessage::LabCarry..."), so
  they are **server→client** frames; `ServerMessage::TestRealm` (fields `Changing OpHealed
  OpCleared GraveReturn Offer items`, `0x142e530fd`) and `ServerMessage::TestRealmRejected`
  (1 element, `0x14272eeee`) also exist. The exact field names of BuildCarry/LabCarry were
  not located (only the serde debug names with element counts).

### 7b.6 Verdict

**The flat builder is NOT server-selectable — it is the client's own private Test world /
world-preview generator.**

- The "Superflat" world the client knows is the **client-local private Test world**
  `".creative-test:00000000000000000000003026121811"` (compile-time 47-char constant; toggled
  by `/test` in the command handler `0x1403ff380`, the homes menu `0x140463f70` and the
  artscreen `0x1402200d0`; state flags at `client+0xaf38/0xaf40/0xaf44`; `test_realm.rs`
  `0x1401a22f0`/`0x1401a2960`). No `joined`-frame field feeds this id or the af4x flags; the
  server can at most send `ServerMessage::TestRealm` (variant 0x142, fields Changing,
  OpHealed, OpCleared, GraveReturn, Offer, items) / `TestRealmRejected`, which the test-realm
  handler consumes, but the realm id itself is fixed client-side.
- The flat builder functions (`0x1407fbeb0`, `0x1407fd660`, `0x1417aa3a0`) are reached only
  through client-local flows: the preview/quick-cross job (`0x141509f60` flat branch ←
  `0x14160e6e0` ← `0x14151eea0` ← `0x14173e120` called from quick_cross.rs/world.rs:371) and
  the preview generator `0x141935e80` → `0x1407fd660` ← `0x140d79ea0` (dims.rs:2771, called
  from world.rs:371 and the loading-screen `0x14150a0c0`/`0x14150d8f0`/`0x1417acb60`).
  A server realm is only a *preview input* (the 0x1c0-byte request with the 0x180-byte
  world-source descriptor copy) — the real realm blocks come from the streamed generator
  (`0x1412258c0`/`0x141091360`).
- **Hook (least fighting)**: the existing `flat_world` mod hooks the streaming generator
  (`0x1412258c0` entry or the copy at `0x1412289bc`/`0x1412289c4`) and flattens the temp World
  by hand. Instead, call the game's own builders at that same point: in `0x1412258c0` after
  the temp World exists (`World::new(&world, 0xc)`), replace its contents with
  `0x1407fbeb0(world, size)` (flat: bedrock y=0, stone y=1..63, air above; works for any
  `size` = chunks per side) optionally followed by `0x1407fd660(world, size, seed)` (adds the
  14 features at y=64), or simply replace the 0x1988 result with `0x1417aa3a0(out)` (fixed
  12-chunk flat world, the exact lab/preview result) at the copy site `0x1412289bc`. The
  World height limit is 128 blocks (8 sections) and `size` is in chunks (`size<<4` blocks);
  the flat builder fills sections 0..3 (bedrock y0, stone 1..63) and leaves 4..7 air.

---

## 8. Address table (2301 true VAs)

| address | size | role | 2103 counterpart |
|---|---|---|---|
| `0x141091360` | 150904 | terrain fill (monolith) | `0x1408d2d10` |
| `0x1412258c0` | 15455 | streaming per-chunk generator | `0x140a6d800` |
| `0x14110c370` | 12283 | whole-world generator wrapper | `0x1409578a0` |
| `0x14121ed80` | 27447 | heightmap/relief grid | `0x140a66a80` |
| `0x1410512f0` | 891 | height octave + 128-curve interp | `0x140ad1800` |
| `0x14111a750` | — | per-feature 2D noise sample (seed^salt) | — |
| `0x141079920` | 25755 | pattern stage | `0x1408bb2a0` |
| `0x1410ce3a0` | 3246 | biome cells (size/96) | `0x140905bd0` |
| `0x14106fde0` | 4556 | NoiseSet::new(seed, size, flag, terrain) | `0x1408b1770` |
| `0x1410c2a10` | 1515 | Noise::new (Java shuffle) | `0x1408fef10` |
| `0x1410900c0` | 4762 | fractal noise sampler | `0x1408d1a70` |
| `0x141065100` | 4409 | 3D noise grid builder | `0x1408a6b00` |
| `0x141051a40` | 1635 | cached sample helper | `0x1408926e0` |
| `0x1410c8320` | 3831 | noise sampler wrapper | `0x1408ff7e0` |
| `0x1410cf050` | 19800 | cave biomes | `0x140906880` |
| `0x1410cda10` | 2436 | cavebiomes helper | — |
| `0x1410d5f60` | 24088 | ocean | not matched |
| `0x14104e890` | 6903 | ocean (small) | — |
| `0x1410555d0` | 4392 | relief | — |
| `0x14104bc10` | 11382 | banks (whole-world) | — |
| `0x141074f90` | 18824 | fill stage B | `0x1408b69f0` |
| `0x141086eb0` | 28945 | fill stage (after cavebiomes) | `0x1408c8860` |
| `0x14116b4e0` | 9559 | post-fill ×4 | `0x1409af8e0` |
| `0x140d43b70` | 11505 | structures | `0x140efc690` |
| `0x14121adc0` | 5649 | streaming.rs:84 post-pass | `0x140c22d50` |
| `0x140e80820` | 6990 | tidy (last pass) | `0x1415f1a10` |
| `0x141203d10` | 20166 | dims/recipe streaming generator | `0x141ac2200` |
| `0x140d13000` | 1628 | dims recipe resolution -> 0x98 Terrain | `0x140ec87f0` |
| `0x1411fba50` | 24370 | dims custom recipe features | `0x140a3d350` |
| `0x140ea4910` | 6636 | lab/regions (Hall) | — |
| `0x1417c0b00` | 23686 | lab/hallway (Hall) | — |
| `0x141731030` | 424 | chunk probe wrapper (desc -> generator) | `0x14142ef80` |
| `0x14179bb00` | 5194 | big wrapper (world+pos -> generator -> mesh) | `0x141498ed0` |
| `0x14121d4c0` | 4001 | worker job (calls streaming generator) | `0x140a651b0` |
| `0x1415083b0` | — | job runner | — |
| `0x14160d2d0` | — | job builder (descriptor copy) | — |
| `0x14191cb00` | 16901 | World::new | `0x141a44eb0` |
| `0x141923b60` | 235 | section accessor | `0x141a4be70` |
| `0x141923c50` | 2721 | block setter (state>>6) | `0x141a4bf60` |
| `0x1419256b0` | 11440 | set_block (bounds y<0x80) | `0x141a4da10` |
| `0x1410c60b0` | 357 | get_block (oob -> 0x240) | not matched |
| `0x1410c6220` | — | get_block variant | — |
| `0x1407fbeb0` | 6064 | flat world builder (worldgen.rs:47) | `0x14132b700` |
| `0x1407fd660` | 7568 | flat world + 14 features | `0x14132ceb0` |
| `0x1417aa3a0` | 302 | flat chunk-result wrapper (size 12) | `0x141ac1490` |
| `0x1410f8780` | 51790 | whole-world top-level (terrain.rs:4169) | — |
| `0x141935e80` | 10834 | preview/world generator (calls whole-world + flat) | — |
| `0x140a09870` | 2036 | loadbar span (called before every stage) | — |
| `0x141509f60` | 340 | preview task: flat branch (`0x1417aa3a0`) vs `0x141935e80` | — |
| `0x14160e6e0` | 466 | poll of the 0x1e8-state preview future (calls `0x141509f60`) | — |
| `0x14151eea0` | 1362 | thread spawner for the 0x1e8-state future (RUST_MIN_STACK) | — |
| `0x1414ee9f0` | — | drop_in_place of the 0x1e8-state future | — |
| `0x14160e500` | 466 | poll of the sibling 0x48-state future (`0x141509ea0`) | — |
| `0x14151e8f0` | — | thread spawner for the 0x48-state future | — |
| `0x1414ee970` | — | drop_in_place of the 0x48-state future | — |
| `0x14173e120` | 3431 | quick_cross/world preview state machine; spawns `0x14151eea0` | — |
| `0x14173d420` | — | spawns the 0x1be0-state future (`0x14151f400`) | — |
| `0x1403b3710` | — | quick_cross.rs:155 (calls `0x14173e120`) | — |
| `0x1404d06c0` | — | quick_cross.rs:262 (calls `0x14173e120`) | — |
| `0x1403cbef0` | — | world.rs:371 (calls `0x14173e120`) | — |
| `0x140047400` | 5130 | debug overlay (world label: Superflat / Unclassified / Dimension) | — |
| `0x1401a22f0` | — | test_realm.rs:148 (ServerMessage variant 0x142 handler) | — |
| `0x1401a2960` | 392 | test-realm tick / toggle (af4x flags) | — |
| `0x1403ff380` | 12997 | console command handler (`/test` -> `0x1401a2960`) | — |
| `0x1402200d0` | 5192 | artscreen creative-test predicate | — |
| `0x140463f70` | 994 | homes-menu creative-test action | — |
| `0x140d79ea0` | 6260 | dims.rs:2771 preview builder (-> `0x1417be8c0`) | — |
| `0x1417be8c0` | 1997 | computes size, calls `0x1407fd660(size, seed)` | — |
| `0x14150a0c0` | — | loading-screen/diag preview orchestration | — |
| `0x140a56aa0` | — | Dimension Lab grass palette (seed-hashed, 29 entries) | — |
| `0x140a55980` | 2871 | lab/colors.rs | — |

---

## 9. Not determined / open

- Exact per-octave weight formula inside `0x1410900c0` (noise.rs:62) and how `persistence`,
  `octaves`, `ridge` from the recipe `Terrain` struct are applied numerically in `0x14121ed80`
  (the accumulator math there is heavily SIMD and was not reconstructed beyond the
  `0x1410512f0` height formula).
- Which fields of the 0x98-byte recipe `Terrain` config (`config+0x20`, `+0x28`, `+0x48`
  read by the fill) map to `noise_cells`, `octaves`, `persistence`, `ridge`, `relief`,
  `mountains`, `cave_roof_patches`, `cave_scale`, `trees`, `structures` — left to the
  parameter-space sibling.
- Worker-pool thread count and spawn site (only the job path `0x14160d2d0 -> 0x1415083b0 ->
  0x14121d4c0` is observed).
- The exact list of block ids written by each fill stage (would need per-stage block-state
  constants from the 150 KB disassembly; only bedrock/stone/dirt/grass states were confirmed).
- The 2103 counterpart of `0x1410d5f60` (ocean) and `0x1410c60b0` (get_block) — the 10-byte
  window matcher found no unique match; their 2103 addresses are still open.
- What the `u8` flag at descriptor+0x14 does (`arg6` of `0x1412258c0`, `var_5fa_1` in the
  decompile — its uses were lost by the decompiler).
- Which live path sets `request+0x1c != 0` in `0x141509f60` (the flat branch): in `0x14173e120`
  the `[rsi]==2` branch gives `request+0x18` = cloned Vec cap (byte +0x1c = 0), and the
  `[rsi]==1` branch's `rsp+0x90/0xa0` provenance was not traced; the `0x14100cf50` wrapper is
  unreferenced. The flat branch may be reachable only for one message variant or be dormant.
- The field names (wire names) of `ServerMessage::BuildCarry` (3 elements) and
  `ServerMessage::LabCarry` (2 elements), and what the client does with them (their handler
  functions were not located); the numeric ServerMessage discriminant for `TestRealm` beyond
  the `*(arg2+0x14) == 0x142` check in `0x1401a22f0`.
- Who writes `client+0x29e0` (the world-source descriptor tag) — the descriptor copy source
  was not traced (the label logic only reads it); it is the same descriptor layout as
  `World+0x900`.

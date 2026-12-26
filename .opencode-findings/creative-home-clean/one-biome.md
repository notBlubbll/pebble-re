# Creative Home (build 2301): where the grass colour comes from, and one-biome hook

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`
(SHA-256 `ec7ed143…a119d9`, image base `0x140000000`). All VAs below are **true VAs**
(read with the BN server on `127.0.0.1:8097` and pefile; the Rust source map stores VAs
+0x1000 too high, see `docs/builds/2301/terrain-generator.md:11-12`).

Status: static only (no game launched).

---

## Executive summary

1. **Biome for a position**: `0x141046430` (`biome_at`) samples a seed-driven noise/cell
   field and returns `(ok u32, biome id u8, weight f32)`. Its input struct (the world's
   `BiomeMap`, `*(World + 0x17f8) + 0x10`) is built from the **world seed** by
   `0x14121e8a0(seed)`; the raw seed is stored at `biome + 0x50`. Biome ids 0..7 map to the
   8-entry name table at `0x1426e8a00`: **0 Maple Oak Forest, 1 Mangrove, 2 Plains,
   3 Snowy Forest, 4 Redwoods, 5 Desert, 6 Snowy Plains, 7 Autumn Forest**.
2. **Grass colour**: the mesher turns `(biome id, weight)` into a 9-bit palette tag
   `(round(clamp(weight,0,1)*7) << 6) | (kind<<3) | biome` (e.g. grass block id 4 →
   `kind = 1`, computed in `0x1418de480` after the `0x141046430` call at `0x1418deece`),
   passes it to the vertex, and the GPU WGSL `field_palette` (`0x142ed1263`) maps
   `land = tag&7`, `kind = (tag>>3)&7`, `strength = tag>>6 / 7` to a colour (Plains:
   `grass = vec3f(.335,.665,.22)`). `tinted` (`0x142eb7a6e`) does the same for leaves.
   The seed therefore paints the flat Creative Home in 8 different land colours at 8
   different strengths — the darker/lighter patches.
3. **No "superflat" biome or per-dimension biome override exists** in the client. The
   "Superflat" text is only the debug overlay's default label; the built-in flat builder
   `0x1407fbeb0` writes **stone** up to y=63 and no grass block at all. The Creative Home
   in client-flat mode is built through the **block-snapshot path** (`0x141946c50` →
   `0x14179b5b0` = `World::set_legacy_source`, tag `-1`), which builds the seed-driven
   `BiomeMap` (`0x14121e8a0`) and generates with the legacy generator (the same one the
   `flat_world` mod flattens). So a server field cannot switch the biome off.
4. **Proposed hook (one site)**: `Entry::Function` at the biome sampler **`0x141046430`**
   (original bytes `41 56 56 57 55 53`, resume `0x141046436`). When the `BiomeMap` seed at
   `[rdx+0x50]` carries the flat marker `0xFFFF_0000_0000_0000` (the same
   `CreativeHomeFlatSeedMarker` the `flat_world` mod tests), write
   `out[0]=1`, `out[4]=2` (**Plains**), `out[8]=1.0f` (strength 7), `rax = out`, and
   `ACTION_RETURN`. Outside the marker, `ACTION_CALL_ORIGINAL`. Every consumer (grass
   palette, leaf tint, F3 overlay) then sees Plains everywhere.

---

## 1. Where the client samples the biome and where the colour comes from

### 1.1 The biome sampler `0x141046430` (`biome_at`)

- Entry bytes (pefile): `41 56 56 57 55 53 48 81 ec a0 00 00 00 44 0f 29 a4 24 90 00 00 00`
  (`push r14; push rsi; push rdi; push rbp; push rbx; sub rsp,0xa0; movaps …`).
- Signature (from the disassembly and the HLIL): `out = rcx` (12-byte result struct),
  `biome = rdx` (`*(World + 0x17f8) + 0x10`), `x = r8d`, `z = r9d`; returns `rax = out`.
- Result layout (disassembly `0x141046597`, `0x141046ae0`, `0x141046aec`, `0x141046af6`):
  ```
  0x141046597  mov     byte [rsi+0x4], 0x2      ; biome id 2 = Plains
  0x14104659b  movss   dword [rsi+0x8], xmm2    ; weight (0..1)
  ...
  0x141046af6  mov     eax, 0x1
  0x141046afb  mov     dword [rsi], eax         ; ok = 1
  0x141046afd  mov     rax, rsi                 ; return out
  ```
  i.e. `[out+0]` = ok (u32), `[out+4]` = biome id (u8, 0..7), `[out+8]` = weight (f32).
- Input struct (`rdx`, the inner `BiomeMap`, offsets relative to `rdx`):
  - `+0x18` = biome-cell Vec capacity (compared to `-1` as the "no map" sentinel:
    `0x14104646e cmp qword [rdx+0x18], 0xffffffffffffffff; je 0x1410465a5` → `*out = 0`);
  - `+0x20` = cell ptr, `+0x28` = cell count (`0x1410466d7 mov rax,[rbx+0x28]; 0x1410466e8 mov r8,[rbx+0x20]`);
  - `+0x4c` = cell radius (2500.0f), `+0x50` = **raw world seed** (`0x1410466db mov rdi, qword [rbx+0x50]`);
  - `+0x58` = wrap flag (`cmp dword [rdx+0x58], 1`), `+0x5c` = size, `+0x60`, `+0x64`.
- The sampler: within the radius of a biome cell it returns that cell's kind; otherwise it
  blends a noise field (the `sub_14111a250`/`sub_141066580` calls) and returns one of the
  climate ids (`0x2` Plains at `0x141046597`, `0x6` Snowy Plains at `0x14104660e`,
  `0x7` Autumn Forest at `0x141046ae0`, `0x0` Maple Oak Forest at `0x141046aec`, or the
  noise band `al`). The weight is the smoothstep blend value (`xmm2`/`xmm9`).
- Biome id → name table `0x1426e8a00` (8 × `(ptr,len)` pairs, read with pefile):
  ```
  0 'Maple Oak Forest'  1 'Mangrove'   2 'Plains'       3 'Snowy Forest'
  4 'Redwoods'          5 'Desert'     6 'Snowy Plains' 7 'Autumn Forest'
  ```
- Callers (`xrefs?addr=0x141046430`): the debug overlay `0x140048569`, commands
  `0x140079f59`, the mesher tile/vertex functions `0x1418cfc37`, `0x1418deece`,
  `0x1418e6ab2`, `0x1418f65ce`, `0x14190cea6`, `0x14197db0b`, the tiny wrapper
  `0x14199a5bb` (`0x14199a5a0`), and `0x1410f464e`. The overlay branch
  (`terrain-re\main\sub_140047400__140047400.c:122-136`) prints the name from this table:
  ```
  if (*(arg1 + 0x29e0) == -1)
      void* rdx_35 = *(arg1 + 0x5278)
      ...
      if (rdx_35 != 0) sub_141046430(&var_2c8, rdx_35 + 0x10, rbp, r14)
      if (var_2c8.d == 1) ... if (rax_72 u<= 7) r13_1 = *(rax_73 + &data_1426e8a00)
  ```

### 1.2 Where the BiomeMap comes from (seed)

- `0x14121e8a0(seed)` builds the `Arc<BiomeMap>` (0x78-byte allocation: refcount at +0,
  inner struct at +0x10, i.e. the pointer the sampler receives). Disassembly:
  ```
  0x14121e8eb  mov     qword [rsp+0x88], rsi      ; rsi = seed
  0x14121e93a  movups  xmm0, [rsp+0x88]
  0x14121e943  movups  [rax+0x60], xmm0           ; heap+0x60 = seed  (= rdx+0x50)
  ```
  and `0x14121e9a0(&map, seed, 0, 0)` scatters **20 biome cells** from `seed ^ 0x1a2d5eed`
  (HLIL of `0x14121e9a0`: `rbp_1 = arg2 ^ 0x1a2d5eed`, loop `while (j != 0x14)`, cell kinds
  `r15.b` = 1/3/4/5/6/7; Vec (cap,ptr,len) at map+0,8,0x10, flag `+0x28 = 1`,
  radius `+0x34 = 0x451c0000` (2500.0f), seed `+0x20`).
- The world stores it at `World + 0x17f8`: `0x14179b716 mov qword [rsi+0x17f8], rax`
  (after `call 0x14121e8a0` at `0x14179b6ed`, `rcx = rbx` = the seed argument).
- `0x14179b5b0` (`World::set_legacy_source(world, seed, terrain, flag, …)`) is the only
  caller of `0x14121e8a0` in the world setup (`xrefs`: `0x141948c6b`, `0x14179dc38`). It
  writes the legacy tag and the seed into the world source descriptor:
  ```
  0x14179b744  mov     qword [rsi+0x920], 0xffffffffffffffff   ; source tag = -1 (legacy)
  0x14179b74f  mov     qword [rsi+0x928], rbx                  ; seed
  0x14179b756  mov     dword [rsi+0x930], edi                  ; terrain
  0x14179b75c  mov     byte  [rsi+0x934], bpl                  ; flag
  ```
- Its caller `0x141948c6b` is the **block-snapshot page handler** (`0x141946c50`, the
  `PHS1` / `block_snapshot_cells` path): the snapshot record carries the seed and terrain
  and the call passes them straight in:
  ```
  0x141948c32  lea     r9, [r12+rsi]
  0x141948c36  mov     rdx, qword [r9+0x4]     ; seed (u64)
  0x141948c3a  mov     r8d, dword [r9+0xc]     ; terrain (u32)
  0x141948c63  lea     rcx, [rsp+0x2d0]        ; World
  0x141948c6b  call    0x14179b5b0
  ```
  This is why the Creative Home (client-flat, an empty snapshot carrying the marked
  `joined` seed) runs the **legacy** generator (`tag == -1`), the one the `flat_world` mod
  hooks (`0x1412258c0` / `0x14110c370`), and why its `BiomeMap` is built from that same
  raw wire seed. The server confirms the wire seed: `GameServer.World.cs:107-113`
  `CreativeHomeWireSeed` sets `CreativeHomeFlatSeedMarker = 0xFFFF_0000_0000_0000UL`
  (`GameServer.World.cs:95`) for `flat == "client"`, and the dimension seed/terrain pair
  is `(CreativeHomeWireSeed(...), LegacyTerrain)` (`GameServer.World.cs:294-295`,
  `LegacyTerrain = 8` at `GameServer.World.cs:44`).

### 1.3 Biome → grass colour (mesher tag → GPU shader)

- Mesher `0x1418de480` (the vertex/tile-state function for one block, `src/mesher.rs`-family
  around `0x1418c…0x1419a…`): calls the sampler and builds the palette tag.
  ```
  0x1418deea9  mov     rdx, qword [rax+0x17f8]     ; World + 0x17f8 = BiomeMap
  0x1418deec5  add     rdx, 0x10
  0x1418deece  call    0x141046430
  0x1418deede  movzx   edi, byte [rsp+0x2c]        ; biome id
  0x1418deee3  lea     eax, [rdi-0x8]              ; must be < 8
  0x1418deefa  movss   xmm0, dword [rel 0x142edcd90]  ; 1.0f
  0x1418def02  minss   xmm0, xmm1
  0x1418def06  mulss   xmm0, dword [rel 0x142edcd94]  ; 7.0f
  0x1418def0e  call    0x1426254f0                 ; roundf
  0x1418def3a  or      r14d, edi                    ; kind<<3 | biome
  0x1418def3d  shl     r9d, 0x6                     ; strength << 6
  0x1418def41  or      r9d, r14d                    ; palette tag
  0x1418def44  jmp     0x1418debcb                  ; -> call 0x1418cb820(…, r9d = tag)
  ```
  For the grass block (id 4) the kind is set to `0x8` (kind 1) at `0x1418dea6d
  mov r14d, 0x8` before the id-4 table entry (`0x142edcdc0[3]` → `0x1418dee0b`, which
  falls through to the tag code), so the tag is
  `(strength<<6) | (1<<3) | biome` (9 bits, 0..511).
- A second tag builder with the same encoding is `0x14197d8d0` (`src_mesher_rs_1245_2`):
  ```
  0x14197db0b  call    0x141046430
  0x14197db20  lea     eax, [rsi-0x8]        ; biome < 8
  ...
  r12_9 = round(clamp(weight,0,1)*7)
  r12_3 = r12_9 << 6 | r14_2 | rsi_14        ; tag
  ```
  and the leaf/foliage tint path `0x1418cd2c0` calls the sampler at `0x1418cfc37`
  (`r9d = biome id` → `0x140fcd9c0(ecx, &…, ok, biome)`).
- The tag reaches the vertex and the GPU shader unpacks it. WGSL source embedded in the
  exe (verbatim):
  - `0x142eaa94a`: `o.lawn=packet;` inside `terrain_vertex` (`0x142eaa627`), where the
    packet is decoded from `uv.y`: `let packet=u32(floor((uv.y-4096.)*.5));` and
    `o.lawn=packet;` (lawn word: low byte = `tinted` code, bits 8..16 = palette tag).
  - `0x142ed1263` `fn field_palette(col:vec4f, tag:u32)->vec4f { let land=tag&7u;
    let kind=(tag>>3u)&7u;` … `let strength=f32(tag>>6u)/7.;` … and the per-land colours:
    ```
    case 2u:{ // Plains
        grass=vec3f(.335,.665,.22); leaf=vec3f(.41,.565,.212);
        earth=vec3f(.51,.335,.255); rock=vec3f(.425,.47,.51);
    }
    ```
    (cases: 1 Mangrove, 2 Plains, 3 Snowy forest, 4 Redwoods, 5 Desert, 6 Snowy plains,
    7 Harvest woodland; `land==0` uses the kind-indexed `bank`/`mid` arrays).
  - `0x142eb7a6e` `fn tinted(c: vec4<f32>, code: u32)` — leaves: `land = (code>>2u)&3u`
    with `LAND_AUTUMN` / `LAND_SWAMP` / `LAND_DESERT` (`0x142eb5bc6`, comment at
    `0x142eb5ae7`: `"biome colours grass in other games."`).
  - The shader is applied as `if ((palette_tag&512u)!=0u) {col=meadow_plant(col,palette_tag);}
    else if (palette_tag!=0u) {col=field_palette(col,palette_tag);}` (string at
    `0x142eb32ec`).
- `field_palette` case for the current "Plains" id is therefore `tag & 7 == 2` and the
  strength is `tag >> 6` (0..7). A `weight` of 1.0 gives strength 7 (full tint); a weight
  of 0 gives no tag at all (`if (r9_9 != 0)` in the mesher skips it), which is why varying
  weights alone produce brightness patches even inside one land.

---

## 2. The client's built-in Superflat / Test realm — no biome override to switch on

- **"Superflat" is a label, not a biome.** `docs/builds/2301/terrain-generator.md:247-249`:
  > The client's own name for such worlds is **Superflat**: the debug overlay `0x140047400` prints
  > `Biome: Superflat` by default and only switches to `Unclassified` / a biome name for a legacy
  > seed world (`*(client+0x29e0) == -1`) or to `Dimension` for a record world.

  The string is `0x1426e8a95` (`'Superflat\x07Biome: '`, pefile) and it is the overlay's
  default when the world is neither a legacy-tag world nor a dimension-record world. There
  is no "flat"/"superflat" entry in the 8-biome table `0x1426e8a00`.
- **The flat builder writes no grass at all**: `0x1407fbeb0` (`flat_world`) = bedrock y=0,
  stone y=1..63, air above (`.opencode-findings/2301/terrain-generator-pipeline.md:600-607`:
  "sections +4..+7 = uniform air … Result: bedrock at y=0, stone y=1..63, air at y=64..127").
  The Test realm only gets features (at y=64) from `0x1407fd660`
  (`flat_world_with_features`), and its flat ground is stone. Its BiomeMap (if the world
  is legacy-tagged) is still the seed-built one — nothing forces a single biome there
  either.
- **No record field selects one biome.** `recipe.terrain.biomes` is a *distribution* enum
  (`dimension-parameters.md:301`: `Natural, Pockets, Patchwork, SuperRegions, ClimateLanes,
  VerticalStack, CaveLevels, Checkerboard (8)`), and `Dim.lands` is a required int list
  (`dimension-parameters.md:65`: `| lands | [int] | 8/8 | 8 distinct lists, length 2–4
  (e.g. [12,5,4], [12,8]) |`). Neither is the 8-entry biome id used for grass tint, and
  the Creative Home in client-flat mode does not even reach the dims recipe builder: the
  snapshot path `0x141946c50` → `0x14179b5b0` sets the legacy tag `-1` (§1.2) and builds
  the BiomeMap from the wire seed.
- `custom.kind` is `"overworld"` in both modes (server comment `GameServer.World.cs:120-123`:
  `// Always the default Overworld dimension kind: normal grass colour/sky;`), so it does
  not carry a biome choice either.

Conclusion: a uniform look cannot be switched on from the server without a hook; the
server only supplies the seed (marker) that the hook can gate on.

---

## 3. Proposed hook

### 3.1 Site (priority 1): the biome sampler entry `0x141046430`

| item | value |
|---|---|
| hook id | `flat_world.biome_plain` (suggested; same `flat_world` group in znw) |
| hook VA | `0x141046430` |
| original bytes | `41 56 56 57 55 53` (6 B: `push r14; push rsi; push rdi; push rbp; push rbx`) |
| entry | `function` (`Entry::Function`) |
| resume VA | `0x141046436` (`48 81 ec a0 00 00 00` = `sub rsp, 0xa0`) |
| original_export | e.g. `PEBBLE_ORIGINAL_FLAT_WORLD_BIOME` |
| trampoline_export | e.g. `PEBBLE_TRAMP_FLAT_WORLD_BIOME` |
| builds | `["2301"]` |
| exclude_patches | `[]` |

The 6 displaced bytes are position-independent pushes (`check_displaced` passes) and
`resume_va == hook_va + 6`. A function-entry abort is safe: the prologue has not run, so
`ACTION_RETURN` `ret`s straight to the caller.

### 3.2 Handler (Rust, in `znw_pb-server/mods/flat_world/native/mod.rs`)

At entry: `rcx` = out pointer (12-byte result struct), `rdx` = `BiomeMap` inner pointer,
`r8d` = x, `r9d` = z. `Context` gives `ctx->rcx/rdx/r8/r9/rax` (see
`mods/native/pebble_native/src/context.rs`: `pub rcx: u64, pub rdx: u64, …`).

```
seed = *(u64*)(biome + 0x50)            ; raw world seed, BiomeMap offset 0x50
if (seed & 0xFFFF_0000_0000_0000) == 0xFFFF_0000_0000_0000:   ; flat marker (same as flat_world)
    *(u32*)(out + 0) = 1                ; ok
    *(u8*) (out + 4) = 2                ; biome id 2 = Plains (table 0x1426e8a00)
    *(f32*)(out + 8) = 1.0              ; weight -> strength round(1.0*7) = 7
    ctx->rax = out                      ; the function returns out (0x141046afd mov rax,rsi)
    return ACTION_RETURN
else
    return ACTION_CALL_ORIGINAL         ; sled replays the 6 pushes -> 0x141046436
```

- Validate `out != 0` and `biome != 0` first; fail closed (`ACTION_CALL_ORIGINAL`).
- `seed` at `biome + 0x50` is the same field the sampler itself reads
  (`0x1410466db mov rdi, qword [rbx+0x50]`, `0x1410464b5 mov rcx, qword [rbx+0x50]`), and
  the flat marker is the same constant the mod already tests
  (`flat_world/native/mod.rs:118`: `pub const FLAT_SEED_MARKER: u64 = 0xFFFF_0000_0000_0000;`,
  `:162-163`: `pub fn seed_is_flat(seed: u64) -> bool { (seed & FLAT_SEED_MARKER) == FLAT_SEED_MARKER`).
- Forcing **biome id 2 (Plains)** and **weight 1.0** gives every grass block the tag
  `(7<<6)|(1<<3)|2 = 0x1CA` → `field_palette`: `land=2 (Plains)`, `kind=1 (grass)`,
  `strength=1.0` → one constant colour everywhere. Forcing the weight as well is needed:
  the strength is `round(clamp(weight)*7)` and a weight of 0 produces no tag at all.
- Alternative uniform look: biome id **0 (Maple Oak Forest)** + weight 1.0 → tag land 0,
  kind 1 → `field_palette` `land==0 && kind!=0` uses the fixed `bank[1]=(86,141,114)`
  (the plain green). Plains (2) is the recommended "plains biome" look.
- Gate: the seed marker lives in the BiomeMap, so it works on the mesher/render threads
  without the generator thread-local the existing `flat_world` hooks use (the mesher runs
  on a different thread from the chunk generator, so `STREAM_SEED` cannot be used here).
- Side effects while in the flat Creative Home: the F3 overlay (`0x140048569`), commands
  (`0x140079f59`), leaf tint (`0x1418cfc37`) and the small helpers (`0x1418e6ab2`,
  `0x1418f65ce`, `0x14190cea6`, `0x1410f464e`) all see Plains. Cosmetic only in a creative
  flat world; the overlay printing "Plains" is a convenient live proof.
- Manifest entry to add to `znw_pb-server/mods/flat_world/native/manifest-2301.json`
  (same shape as `flat_world.seed_stream`):
  ```json
  {
    "id": "flat_world.biome_plain",
    "group": "flat_world",
    "mod": "flat-world",
    "hook_va": "0x141046430",
    "original": "415656575553",
    "entry": "function",
    "resume_va": "0x141046436",
    "original_export": "PEBBLE_ORIGINAL_FLAT_WORLD_BIOME",
    "trampoline_export": "PEBBLE_TRAMP_FLAT_WORLD_BIOME",
    "exclude_patches": [],
    "builds": ["2301"],
    "description": "Biome sampler 0x141046430 entry: when the BiomeMap seed (rdx+0x50) carries the flat marker, return ok=1, biome=2 (Plains), weight=1.0 so the mesher's palette tag is uniform; otherwise replay push r14;rsi;rdi;rbp;rbx and resume at 0x141046436."
  }
  ```

### 3.3 Priority 2 (only if the sampler hook proves too hot or the gate is wrong)

`0x141046430` is called from the mesher per tile/face (the mesher's `0x1418de480` and
`0x14197d8d0` call it for each block whose tag they build), so the trampoline round trip
runs many times per frame. If that is measurable, the same uniform tag can be forced at
the tag builders (three sites, same `original`/`resume` style):

1. `0x1418de480` entry (grass/vertex tag builder; the biome call is at `0x1418deece`,
   tag built at `0x1418def3a..0x1418def44`) — override `r9d`/`rax` there is more complex
   (mid-function); a cleaner mid-function `Entry::Jmp` would be right after the weight
   clamp at `0x1418def31`, forcing `r9d = (7<<6)|(1<<3)|2` and skipping to `0x1418debcb`.
2. `0x14197d8d0` entry (`0x14197db0b` biome call, tag `r12_3` built near `0x14197db6f`).
3. `0x1418cd2c0` entry (leaf/foliage tint; biome call at `0x1418cfc37`).

A one-shot patch of the BiomeMap after `0x14179b716` (`mov [rsi+0x17f8], rax`) is **not**
enough on its own: the weight is a smoothstep of the distance to the nearest biome cell
(`0x1410466f4..0x141046860`), so the strength would still vary across the world even if
all 20 cells were changed to kind 2.

---

## 4. What remains unverified

- `unverified:` that the marked wire seed reaches `BiomeMap + 0x50` at runtime in the live
  Creative Home. Static chain: snapshot record seed at `[r9+4]` → `0x14179b5b0`
  (`0x141948c6b`) → `0x14121e8a0(seed)` → stored at heap+0x60 = `rdx+0x50`. Assumes the
  snapshot page's seed field is the `joined` seed (`CreativeHomeWireSeed`, marker set);
  no live capture of the field was taken.
- `unverified:` that the live Creative Home really takes the snapshot/legacy route in the
  current server build (the static call chain and the working `flat_world` flatten hooks
  say so; the 2026-12-24 run showed natural hills that were attributed to the dims
  generator, `flat-world-strategy.md:50-55`). If the Creative Home were a pure dims record
  world, the mesher's `World+0x17f8` could be null or a different map and the gate/behaviour
  would need re-checking.
- `unverified:` the exact packing of the palette tag into the vertex `uv.y` / `lawn` word
  (`0x1418cb820` writes it with the `8192.0`/`160.0`/`512.0` constants at `0x142edc670..`;
  the WGSL decodes `packet=u32(floor((uv.y-4096.)*.5)); o.lawn=packet;` at `0x142eaa94a`).
  The shader-side mapping (`field_palette`/`tinted`) and the mesher-side tag formula are
  verified; the intermediate bit shuffle was not traced end to end.
- `unverified:` runtime call frequency of `0x141046430` (performance of the function-entry
  hook) and the in-game proof (the game was not launched).
- `unverified:` the meaning of the `r14` kind for the non-grass block ids in
  `0x1418de480` (`0x1418dea6d` sets `r14d = 8` = kind 1 for the grass block path; other
  cases set 0x10/0x20/0x30/0x38 or table 0x142eee0e8). It does not affect the proposal:
  forcing the biome id and weight makes the tag constant for every block regardless of
  kind.

---

## 5. Evidence index

| what | VA / file |
|---|---|
| biome sampler `biome_at` | `0x141046430` (out=rcx, map=rdx, x=r8d, z=r9d; out[0]=ok, out[4]=id, out[8]=weight) |
| biome id name table (8 entries) | `0x1426e8a00` |
| BiomeMap builder from seed | `0x14121e8a0(seed)` → `0x14121e9a0(&map, seed, 0, 0)` (20 cells) |
| World::set_legacy_source | `0x14179b5b0` (tag `-1` at `0x14179b744`, seed `+0x928`, BiomeMap `+0x17f8` at `0x14179b716`) |
| snapshot page handler | `0x141946c50`, call `0x14179b5b0` at `0x141948c6b` (seed `[r9+4]`, terrain `[r9+0xc]`) |
| mesher grass tag | `0x1418de480` (biome call `0x1418deece`, tag `0x1418def3a..0x1418def44`) |
| mesher tag (2nd) | `0x14197d8d0` (biome call `0x14197db0b`) |
| leaf tint call | `0x1418cd2c0` (biome call `0x1418cfc37`) |
| WGSL `field_palette` | `0x142ed1263` (`let land=tag&7u; let kind=(tag>>3u)&7u;`, Plains at `0x142ed1b30`) |
| WGSL `tinted` (leaves) | `0x142eb7a6e`, constants `0x142eb5bc0..` |
| WGSL `terrain_vertex` / `o.lawn=packet` | `0x142eaa627` / `0x142eaa94a` |
| flat builder `flat_world` | `0x1407fbeb0` (stone y1..63, no grass) |
| flat marker (server) | `znw_pb-server/src/ZnwPbServer.Core/Server/GameServer.World.cs:95` |
| flat marker (client mod) | `znw_pb-server/mods/flat_world/native/mod.rs:118,162-163` |
| "Superflat" overlay label | `docs/builds/2301/terrain-generator.md:247-249`, string `0x1426e8a95` |

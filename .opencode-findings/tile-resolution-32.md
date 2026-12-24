# 32x32 block textures in Pebble build 2026121207

Read-only static analysis of the **installed, unmodified** build 2026121207 with Binary Ninja
headless (per `AGENTS.md`), cross-checked against the existing captured startup logs and the
extracted WGSL. No client, server, profile or save state was changed. Only temp decompiler
dumps were written (`%TEMP%\opencode\bn-tile-dump`).

Binary: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, 2026-12-12 22:39). Addresses below apply to **this** build only; the
`Pebble.exe` in the repo is a different build (`_re/FINDINGS.md:3-8` warns about exactly this).

## TL;DR

- A source PNG that is not **16x16** is **rejected and skipped**, with a printed warning:
  `warning: textures/{dir}/{name}.png is {w}x{h}, expected 16x16; skipped`. It is **not**
  accepted natively, **not** downscaled, **not** cropped.
- Every accepted tile is stored as a 16x16 RGBA image (0x400 bytes) and the GPU tile array is
  a `texture_2d_array` addressed by layer; the whole pipeline assumes 16 texels per tile.
- The 32x32 `stone.png` test is consistent with this: baseline startup shows **1978 tiles**,
  the 32x32-stone run shows **1977 tiles** (exactly one tile lost), atlas unchanged at
  2048x2048, app ready.
- The exact `wgpu` `create_texture` call site for the tile array was **not** located
  (see "Unverified"); everything about its 16x16xN shape is derived from the loader, the
  stored map values and the shader.

## Evidence base

- Installed binary above, opened with the `bn` headless plugin (Binary Ninja 5.3).
- Captured logs: `_re/local-profile/startup.txt`, `_re/local-profile/official-client-2/startup.txt`,
  `_re/local-profile/faithful-32-test-20261213-123639-628/client/startup.txt`.
- Trial asset copy: `C:\Users\User\AppData\Local\Temp\opencode\faithful-inspect-20261213-123411-059\trial-assets`.
- Extracted shaders: `_re/extracted/shader_00_0x21864d4.wgsl`, `shader_01_0x219416f.wgsl`,
  `shader_02_0x21a2bfd.wgsl`; overview in `docs/RENDERER.md:131-152`.

## 1. Asset loader for `textures/blocks/stone.png`

### Function and call chain

- `sub_140e8ace0` @ `0x140e8ace0` is the per-texture loader (558 blocks). It is called from
  `sub_140ea17c0` @ `0x140ea17c0`, the asset-pack loader/processor:
  `sub_140e8ace0(&var_1748, arg2, arg3)` (`sub_140ea17c0` dump line 8).
- The PNG is decoded by `0x1411e0bb0`, called at `0x140e8b12f`:
  `0x140e8b12f  call    0x1411e0bb0`.
- The loader builds the key `textures/{dir}/{stem}.png`. Format templates live at
  `0x14218c50c`-`0x14218c534`, e.g. the bytes at `0x14218c531`:
  `textures/` `0xC0 0x01` `/` `0xC0 0x04` `.png` (the `0xC0 xx` bytes are the game's own
  format-argument markers, which is why BN's string listing splits around them).

### The 16x16 gate (exact code)

After decoding, the dimensions are compared against 16:

```
0x140e8b14a  cmp     dword [rsp+0x58], 0x10
0x140e8b14f  jne     0x140e8b240
0x140e8b155  cmp     dword [rsp+0x5c], 0x10
0x140e8b15a  jne     0x140e8b240
```

`[rsp+0x58]` is width, `[rsp+0x5c]` is height (both are the values formatted into the warning
and copied into the stored tile record). A mismatch jumps to the warning block at
`0x140e8b240`; no resize/resample call exists on either path.

### The diagnostic

The template is in `.rdata`; printable text starts at `0x14218c54e` (raw bytes, `0xC0 xx`
are placeholder markers):

```
warning: textures/ [C0 01] / [C0 08] .png is [C0 01] x [C0 1a] , expected 16x16; skipped\n
```

The code references it at `0x14218c54d` (one byte before the `w`, the format prefix byte
`0x12`), so a naive xref on `0x14218c54e` finds nothing:

```
0x140e8b2a7  lea     rcx, [rel 0x14218c54d]
0x140e8b2ae  mov     rdx, rdi
0x140e8b2b1  call    0x141e1bd40
```

`0x141e1bd40` is the same print path used for other non-fatal warnings (e.g. the
`warning: models/burnt_log.bbmodel missing` message in the same loader). This is a warning,
not a panic: after printing, the loader frees the decoded image and continues with the next
texture.

### What is stored for an accepted tile

On the 16x16 path the tile is inserted into the tile map at `0x140e8b21c`:

```
0x140e8b21c  call    0x140e90130
```

with a value record that carries the pixel pointer, length and the checked dimensions. The
dimension pair appears literally as `0x1000000010` (two u32: 16, 16), e.g. in
`sub_140ea17c0`:

```
int64_t* _Size_55 = 0x1000000010
```

and the pixel buffer is always 0x400 bytes (16*16*4), allocated as:

```
char* rax = j_sub_141df6e00(0x400, 1)
```

(`sub_140ea17c0` dump line 10; the same 0x400 allocation/`memset(...,0xff,...)` appears at the
top of `sub_140e8ace0` for the fallback "missing"/"white" tiles).

### Special cases are NOT a size rescue

For 16x16 textures the loader has a per-pixel fix-up for two specific block names. The name
tests are:

```
0x140e8b160  cmp     qword [rsp+0x188], 0x6          ; dir length 6 = "blocks"
0x140e8b312  mov     rdx, 0x6f635f7973736f6d       ; "mossy_co"
0x140e8b33c  mov     edx, 0x74636163               ; "cact"
0x140e8b346  mov     edx, 0x5f737574               ; "us_"
```

This branch (`0x140e8b2f9` -> `0x140e8b355`) is only reachable from `0x140e8b187`, i.e. after
the 16x16 check passed; the non-16x16 path jumps to `0x140e8b240` and never reaches it.
It is a colour/alpha tweak for `mossy_cobble*`/`cactus_*` 16x16 tiles, **not** a rescale of
oversized ones. (The adjacent literal `rescale` at `0x141fb6e53` has no xref and is not
tied to this path - do not read it as texture rescaling.)

### Runtime consequence of a skipped tile

The name->layer lookup falls back to the `missing` tile when a name is absent (fragment at
`0x140e8aadd`, inside the tile map getter; it looks up the key beginning `missing...` and
returns its layer). So a skipped `blocks/stone` does not crash - it renders as the missing
texture.

## 2. The GPU tile array

### Verified

The tile texture is a 2D **array** sampled by an explicit layer, mip 0 only:

```
@group(0) @binding(1) var tiles: texture_2d_array<f32>;
```
- `_re/extracted/shader_02_0x21a2bfd.wgsl:1346`

```
raw = textureSampleLevel(tiles, samp, in.uv, i32(in.tex & 0x7FFFu), 0.0);
```
- `_re/extracted/shader_01_0x219416f.wgsl:560`

```
let n = vec2<i32>(textureDimensions(tiles));
    return premul(textureLoad(tiles, clamp(c, vec2<i32>(0), n - vec2<i32>(1)), layer, 0));
```
- `_re/extracted/shader_02_0x21a2bfd.wgsl:1407-1408`

The shader also hardcodes a 16-texel grid in the terrain math, e.g.

```
let t = (floor(clamp(in.uv, vec2<f32>(0.0), vec2<f32>(0.99999)) * 16.0) + 0.5) / 16.0;
```
- `_re/extracted/shader_01_0x219416f.wgsl:276` (also `:236`, `:470-471`, `:502`, `:541`, `:580`)

Combined with the loader (all layers are 0x400-byte 16x16 RGBA records, dimensions stored as
16x16), the tile array is **16x16 per layer, one layer per accepted tile, mip level 0**. The
layer count tracks the tile count printed at startup ("1977 tiles" / "1978 tiles").

### Unverified

- The exact `wgpu::Device::create_texture` call site and the `TextureDescriptor` for the tile
  array. The renderer setup is spread over very large inlined functions
  (`sub_140214dd0` alone builds a 0x1eff8-byte stack frame; the tile map fields are copied at
  its lines 2484-2489), and no descriptor with a recognizable `(16, 16, layer_count)` triple
  could be attributed with confidence. The texture format enum for the array is likewise not
  pinned down beyond "filterable float-sampled RGBA" implied by the WGSL `texture_2d_array<f32>`
  + `textureSampleLevel`.
- The 2048x2048 "atlas" in the startup line is the separate 2D `atlas` binding
  (`shader_02:1348`), not the block array; its creation site was not traced either.

## 3. The live 32x32 stone test

Trial assets (`...\faithful-inspect-20261213-123411-059\trial-assets`): 753 block PNGs, of
which **752 are 16x16** and exactly **one is 32x32** - `textures\blocks\stone.png` (RGBA).

Captured startup (`_re/local-profile/faithful-32-test-20261213-123639-628/client/startup.txt`):

```
[  0.00s] Pebble 0.1.0 build 2026121207 on windows x86_64                         (:1)
[  0.03s] assets: C:\Users\User\AppData\Local\Temp\opencode\faithful-inspect-...\trial-assets (:3)
[  3.09s] assets loaded: 1977 tiles, atlas 2048x2048                              (:5)
[  4.47s] limits: 2d textures up to 8192, 2048 tile layers, 3d up to 2048         (:8)
[ 20.61s] ready                                                                   (:12)
[ 21.21s] first frame shown                                                       (:13)
```

Baseline with the stock assets directory:

```
[  2.53s] assets loaded: 1978 tiles, atlas 2048x2048
```
- `_re/local-profile/startup.txt:5` (identical line in `official-client-2/startup.txt:5`)

Delta: **1978 -> 1977, exactly one tile**. Only `stone.png` differed in the asset set, and the
atlas size did not change. That is the signature of the 32x32 stone being skipped, not
accepted ("1978" would stay) and not downscaled ("1978" with a resampled 16x16 layer).

Note: the warning line is **not** present in the captured `startup.txt` - that file only holds
the timestamped status lines. The warning goes through `0x141e1bd40` (console/stderr-style
print), which the capture did not record.

## 4. What this means for Faithful 32x

- Dropping 32x32 PNGs into a Faithful-style asset pack does **not** give 32x32 block textures
  on this build. Each oversized PNG is dropped with a warning and its block falls back to the
  missing tile.
- There is no automatic downscale: to use Faithful art at all you would have to pre-resample
  the PNGs to 16x16 yourself (or patch the binary's check at `0x140e8b14a`/`0x140e8b155` and
  the 16x16 assumptions in the tile storage, mesher UVs and shaders - a much larger change:
  every tile buffer is 0x400 bytes and the shader multiplies UVs by 16.0).
- The texture array is not "forced to 16 by resizing"; it is 16x16 because only 16x16 sources
  are admitted at all.

## Address table (build 2026121207)

| item | address |
|---|---|
| per-texture asset loader `sub_140e8ace0` | `0x140e8ace0` |
| asset orchestrator `sub_140ea17c0` (calls loader) | `0x140ea17c0` |
| PNG decode call site (callee `0x1411e0bb0`) | `0x140e8b12f` |
| width check `cmp [rsp+0x58], 0x10` | `0x140e8b14a` |
| height check `cmp [rsp+0x5c], 0x10` | `0x140e8b155` |
| mismatch branch target (warning block) | `0x140e8b240` |
| warning template printable text | `0x14218c54e` (referenced from `0x14218c54d`) |
| warning call `call 0x141e1bd40` | `0x140e8b2b1` |
| normal tile insert `call 0x140e90130` | `0x140e8b21c` |
| special-case name checks | `0x140e8b160`, `0x140e8b312`, `0x140e8b33c`, `0x140e8b346` |
| tile-name getter fallback fragment | `0x140e8aadd` |
| "assets loaded" log call site (in `sub_140a80870`) | `0x140a80dfe` |
| "limits: ... tile layers" log call site (in `sub_1410714b0`) | `0x1410720da` |

## Method / repro

1. `bn.open` on the installed 2026121207 `Pebble.exe` with full analysis.
2. `bn.strings` for `textures/blocks`, `assets loaded`, `expected 16x16`, `tile layers`, `rescale`.
3. `bn.xrefs` on the exact `.rdata` addresses (the code often references one byte before the
   printable run because of the game's inline format markers).
4. `bn.hlil` / `bn.dump` of `sub_140e8ace0`, `sub_140ea17c0`, `sub_140a80870`,
   `sub_1410714b0`, `sub_140214dd0`.
5. Cross-check with the captured startup logs and `_re/extracted/*.wgsl`.

## Verified vs unverified checklist

- [x] 32x32 PNG is rejected, not accepted, downscaled or cropped (code + warning + live count).
- [x] Diagnostic text and its call site.
- [x] CPU tile representation is 16x16 RGBA (0x400 bytes), dimensions stored as 16x16.
- [x] Shader consumes a layer-indexed `texture_2d_array` with mip 0 and 16-texel assumptions.
- [x] No state was modified; analysis was read-only.
- [ ] Exact GPU `create_texture` descriptor/call site for the tile array (and its format enum).
- [ ] Exact creation site of the separate 2048x2048 2D atlas.

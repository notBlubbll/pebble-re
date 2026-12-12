# Renderer and shader layer

The renderer is a hand-written wgpu pipeline. Every module below was recovered
from `.rdata` as plain UTF-8 WGSL, so the shader layer is readable directly
rather than inferred; offsets and entrypoint counts are in
`_re/extracted/shaders_manifest.json`.

## Recovered modules

| file | offset | entrypoints | role |
|---|---|---|---|
| `shader_00_0x21864d4.wgsl` | `0x21864d4` | 1 | terrain **vertex**: world offset, liquid wave lift, plant/leaf/flower sway, coral rock, cobweb shake, chopped-tree shake |
| `shader_01_0x219416f.wgsl` | `0x219416f` | 12 | terrain **fragment** variants: `fs_opaque`, `fs_cutout`, `fs_trans`, `fs_crystal`, `fs_glow`, `fs_far` |
| `shader_02_0x21a2bfd.wgsl` | `0x21a2bfd` | 21 | void skin, water finishing, sky, UI, selection outline, light shafts, post |
| `shader_03_0x2231ff5.wgsl` | `0x2231ff5` | 4 | wgpu `TextureBlitter` (`blit.wgsl`) |
| `shader_04_0x2240f55.wgsl` | `0x2240f55` | 1 | wgpu indirect-draw validation (compute) |
| `shader_05_0x225be2c.wgsl` | `0x225be2c` | 2 | wgpu timestamp normalisation (compute) |

`shader_00` through `shader_02` are the game's own; `shader_03`–`shader_05` are
wgpu internals that happen to be linked in verbatim (`shader_03` even keeps the
`wgpu::util::TextureBlitter::` symbols in its tail, `shader_03:118`).

The renderer asks for these files by name (`_re/extracted/shader_names.txt:1-9`):

```
common.wgsl  post.wgsl  sky.wgsl  terrain.wgsl  ui.wgsl  void_skin.wgsl  waterfx.wgsl
```

plus the two wgpu-internal names `pipeline_layoutblit.wgsl` and
`timestamp_normalization.wgsl`. Note that `terrain.wgsl` is a single logical module
with several fragment entrypoints, and `waterfx.wgsl` is not a module of its own —
it is appended to the terrain module and its header says so:

> `// Water's finishing touches (appended to terrain.wgsl; src/waterfx.rs has`
> `// the CPU side and keeps the surf's timing alike):`
> — `_re/extracted/shader_02_0x21a2bfd.wgsl:166-167`

`common.wgsl` is textually prepended, and the file says how it is built:

> `// Must have "common.wgsl" preprocessed before this file's contents.`
> — `_re/extracted/shader_05_0x225be2c.wgsl:64`

## Terrain vertex

One entrypoint, `fn vs(v: VIn) -> VOut` (`shader_00:55-56`). All motion is
computed in **whole texels** so the result stays pixel-aligned:

```wgsl
let gust = pow(max(sin(t * 0.21 + p.x * 0.05 + p.z * 0.04), 0.0), 8.0);
let a = FLOWER_SWAY * high * (1.0 + LEAF_GUST * gust);
...
return round(off * LEAF_PX) / LEAF_PX;
```
(`shader_00:5-8`)

Motion sources, each with its own constant block and its own trigger:

- flowers and leaf sprigs, gusted (`FLOWER_SWAY`, `LEAF_GUST`, `shader_00:3-9`)
- coral, moving as one body in the current (`coral_move`, `shader_00:13-18`)
- cobwebs, still until something passes through, then shaking hardest at the
  middle (`WEB_SHAKE` 0.1 blocks, `web_move`, `shader_00:26-53`)
- water and lava surface lift, driven by the per-corner `wave`/`coverage` packed
  into `uv.y` (`shader_00:64-78`)
- a tree being chopped, shaking from the cut point up, its leaves shivering
  separately (`SHAKE_REACH`, `shader_00:91-100`)

The mesher hands the vertex stage its flags through `tex`, `uv` and the top byte of
`ao` (`mark = v.ao >> 24u`, `shader_00:84`); the comments name the packing
conventions explicitly, e.g. "the mesher marks a tree's logs 2 and leaves 3 in
ao's top byte" (`shader_00:80-83`).

## Terrain fragment variants

Six entrypoints, chosen per draw by the material class, all reading the same
`VOut` interpolants:

| entrypoint | line | purpose |
|---|---|---|
| `fs_opaque` | `shader_01:68` | plain blocks |
| `fs_cutout` | `shader_01:100` | alpha-tested (uses `@builtin(front_facing)`) |
| `fs_trans` | `shader_01:332` | water/translucency, surf and crest highlights |
| `fs_crystal` | `shader_01:516` | refraction: samples the scene behind, frosted |
| `fs_glow` | `shader_01:625` | emissive, bright where the background is dark |
| `fs_far` | `shader_01:650` | distance LOD, no cutaway logic |

They share the cutaway/iso-mask/room logic at the top of the file
(`room_hidden`, `iso_masked`, `shader_01:30-70`) and the behind-scene sampler
`behind_at` (`shader_01:439-440`).

## Sky, void skin, UI, post

`shader_02` is a concatenation of several modules in one `.rdata` span, in this
order: void skin (`fn void_skin`, `shader_02:25`, driven by the `VOID_SKIN`
`0x5EB00F1D` texel marker at `shader_02:21`), the waterfx tail
(`shader_02:165-...`), the sky (`vs_full` `shader_02:343`, `fs_sky_up` `768`,
`fs_sky` `970`, with birds, sun, moon and a `STAR_G` star grid), the UI pass
(`vs` `1367`, glyph/atlas text and `material_atlas` items), the block-selection
outline (`shader_02:1686-1700`), light shafts (`fs_shaft_coverage` `1727`,
`fs_shaft_tint` `1741`) and the post pass (`vs` `1846`, `fs` `1931`: heat haze,
underwater tint, radial blur). The void skin is the cape effect painted over the
void dimension's whole sky (`shader_02:15-20`), and the post pass reads the scene
alpha the terrain writes for hot pixels (`shader_02:1771`, `1805`).

## Bind groups and bindings

The whole game layer stays inside **three groups, six bindings**. Group 0 is the
frame uniform plus the texture/sampler set, group 1 is pass-local extras, group 2
appears once in an internal module:

| group | binding | resource | site |
|---|---|---|---|
| 0 | 0 | `var<uniform> g: Globals` | `shader_02:313`, `1345`, `1686`, `1792` |
| 0 | 1 | `tiles: texture_2d_array<f32>` | `shader_02:1346` |
| 0 | 2 | `samp: sampler` | `shader_02:1347` |
| 0 | 3 | `atlas: texture_2d<f32>` | `shader_02:1348` |
| 0 | 4 | `font: texture_2d<f32>` | `shader_02:1349` |
| 0 | 6 | `material_atlas: texture_2d<f32>` | `shader_02:1350` |
| 1 | 0 | `portal_view: texture_2d<f32>`, `sky_tex`, `shaft_mask` | `shader_01:668`, `shader_02:315`, `1738` |
| 1 | 1 | `var<uniform> ripples: Ripples` | `shader_01:676` |
| 2 | 0 | `var<storage, read_write> dst` | `shader_04:105` |

Binding 5 of group 0 is left empty in the UI module; the internal compute modules
use `(0,0)`/`(1,0)`/`(2,0)` only.

There are **no push constants**: every per-frame value (view-projection, camera,
fog, lights, shake, iso mask, portal ripples) is a field of a `Globals`/`Ripples`/
`Post` uniform block. The wgpu-internal modules use naga `var<immediate>` plus
`override` instead (`shader_04:79-99`, `shader_05:76-86`), and no module enables
`f16` or `subgroups`.

## Texture arrays and `textureLoad`

Block textures are a `texture_2d_array` addressed by an explicit layer, never a
`textureSample` with derivatives, so mip selection is manual:

```wgsl
return premul(textureLoad(tiles, clamp(c, vec2<i32>(0), n - vec2<i32>(1)), layer, 0));
```
(`shader_02:1408`)

```wgsl
exact = textureLoad(tiles, item_pixel, i32(layer), 0);
```
(`shader_02:1544`)

The layer comes out of the vertex data — `i32(in.tex & 0x7FFFu)` for blocks
(`shader_01:560`), the `UIn.layer` interpolant for UI (`shader_02:1367`) — and the
`0x100000` bit of `tex` switches the lookup to the single-layer `atlas`
(`shader_01:29-30`). The isometric mask is a 64×32×64 wrapped 3D lookup through a
2D texture (`ISO_MASK_SIZE`, `shader_01:4`, `36`), and the finished sky cube is
read with `textureLoad(sky_tex, ...)` (`shader_02:778`). `atlas`, `font` and
`material_atlas` are 2D and are the only resources ever `textureSample`d.

## Compilation and backend split

WGSL is compiled at runtime through **naga**: the binary carries naga's front end
(`src/front/wgsl/parse/{lexer,directive,number}.rs`, `src/front/wgsl/lower/*`,
`_re/extracted/source_modules.txt:329-338`), its validator (`src/valid/*`,
`742-750`) and its SPIR-V/HLSL/GLSL writers (`src/back/spv/*`, `src/back/hlsl/*`,
`src/back/glsl/*`), and the panic anchors for those modules are live. Nothing is
pre-baked to SPIR-V; the `.wgsl` sources are the shipped form, which is why they
are recoverable as text.

The backend is a runtime choice, not a build-time one: `dx12`, `vulkan`, `metal`,
`gl`/`gles` and `software` are all linked (`src/dx12/*`, `src/vulkan/*`,
`src/gles/*`, `src/d3d12/*`), selected by `PEBBLE_GPU`/`WGPU_BACKEND` or
`gpu.txt`, and resolved by the word matcher at `0x140ab7de0` against the enum name
table at `0x213b2d0` (`_re/FINDINGS.md:63-86`, `docs/DISTRIBUTION.md`). Adapter
bring-up at `0x140f644c0` walks the adapter list with a vendor-name heuristic and
logs `pebbleGPU device ready`.

Two consequences for anyone reimplementing: the shader text is the source of truth
for visuals (there is no shader bytecode to diff), and a port must reproduce the
`tex`/`uv`/`ao` bit packing the mesher and vertex stage share, or the sway, wave
and sway-suppression logic will not line up with the geometry.

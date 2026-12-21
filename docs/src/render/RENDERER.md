# Renderer and shader layer

The analyzed 1203 binary contains readable WGSL and wgpu-related text. The
files below are **heuristic text windows**, not independently recovered shader
modules:
`_re/extract.py` clusters textual entrypoint-like anchors and takes a fixed
2,500-byte margin. A window may start or end mid-function, join several source
strings without delimiters, or contain unrelated binary text. The offsets and
anchor counts in `_re/extracted/shaders_manifest.json` describe those windows,
not validated module boundaries or entrypoint counts. The excerpts were made
from the older 2026121203 build. The current target is build `2026121602`
(`Pebble.exe`, image base `0x140000000`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
45,645,824 bytes). No shader re-extraction for 1602 is available yet, so every
shader offset and line reference below is a 1203 value and must not be assumed
to hold in the installed build.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001` (54,460,928 bytes) names **11 shader modules** (1602: 9):
the new ones are **`tile_pages.wgsl`** and **`room_globals.wgsl`**; `common`,
`post`, `sky`, `terrain`, `ui`, `void_skin`, `waterfx` are unchanged. Block
texturing now goes through a tile-page layer (`src/render/tile_pages.rs`,
`0x142E62A00`): a 16px tile grid inside a texture array with two layouts chosen
at texture creation. New module `src/render/mist.rs`. Shader text windows were
**not** re-extracted for 2001 (gap). Details:
[`docs/builds/2001/render-engine-distribution.md`](../../builds/2001/render-engine-distribution.md).

## Recovered text windows (1203 build)

| file | offset | anchors | observed content |
|---|---|---|---|
| `shader_00_0x21864d4.wgsl` | `0x21864d4` | 1 | terrain **vertex**: world offset, liquid wave lift, plant/leaf/flower sway, coral rock, cobweb shake, chopped-tree shake |
| `shader_01_0x219416f.wgsl` | `0x219416f` | 12 | terrain **fragment** variants: `fs_opaque`, `fs_cutout`, `fs_trans`, `fs_crystal`, `fs_glow`, `fs_far` |
| `shader_02_0x21a2bfd.wgsl` | `0x21a2bfd` | 21 | void skin, water finishing, sky, UI, selection outline, light shafts, post |
| `shader_03_0x2231ff5.wgsl` | `0x2231ff5` | 4 | wgpu `TextureBlitter` (`blit.wgsl`) |
| `shader_04_0x2240f55.wgsl` | `0x2240f55` | 1 | wgpu indirect-draw validation (compute) |
| `shader_05_0x225be2c.wgsl` | `0x225be2c` | 2 | wgpu timestamp normalisation (compute) |

`shader_00` through `shader_02` contain game-related text; `shader_03`–`shader_05`
also include wgpu-internal text (`shader_03` includes a
`wgpu::util::TextureBlitter::` symbol in its tail). These labels describe
content, not complete, separable WGSL programs.

The binary contains these names (`_re/extracted/shader_names.txt:1-9`):

```
common.wgsl  post.wgsl  sky.wgsl  terrain.wgsl  ui.wgsl  void_skin.wgsl  waterfx.wgsl
```

plus the two wgpu-internal names `pipeline_layoutblit.wgsl` and
`timestamp_normalization.wgsl`. A recovered comment says the waterfx text is
appended to terrain; the precise source composition remains unverified:

> `// Water's finishing touches (appended to terrain.wgsl; src/waterfx.rs has`
> `// the CPU side and keeps the surf's timing alike):`
> — `_re/extracted/shader_02_0x21a2bfd.wgsl:166-167`

An internal shader comment describes preprocessing a `common.wgsl`, but this
does not independently establish how Pebble's game shaders are assembled:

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

`shader_02` includes text from several apparent sources in one `.rdata` window,
in this order: void skin (`fn void_skin`, `shader_02:25`, driven by the `VOID_SKIN`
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

The following group/binding declarations are visible in these windows. They are
not proof of the complete game-wide pipeline layout:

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

The visible game excerpts put many per-frame values in `Globals`, `Ripples`, or
`Post` uniform blocks. Internal excerpts include `var<immediate>` and `override`
(`shader_04:79-99`, `shader_05:76-86`). Incomplete windows cannot establish
that every module or pipeline excludes push constants, `f16`, or subgroups.

## Texture arrays and `textureLoad`

In the cited excerpts, block textures are a `texture_2d_array` addressed by an
explicit layer, not a `textureSample` with derivatives, so mip selection is manual:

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
`material_atlas` are 2D in the excerpts; this scan does not establish all
resources sampled elsewhere.

## Compilation and backend split

The binary carries **naga**'s WGSL front end
(`src/front/wgsl/parse/{lexer,directive,number}.rs`, `src/front/wgsl/lower/*`,
`_re/extracted/source_modules.txt:329-338`), its validator (`src/valid/*`,
`742-750`) and SPIR-V/HLSL/GLSL writer references (`src/back/spv/*`,
`src/back/hlsl/*`, `src/back/glsl/*`). This supports exploring Naga for parsing,
validation and translation, but linked names alone do not prove which backends
or sources actually compile at runtime or rule out other shader representations.

Naga requires a complete, correctly assembled WGSL module. The heuristic windows
above do not establish those boundaries or any required preprocessing, so a
parse failure on a window would not prove the game's shader is invalid.

### Bounded 1203 Naga experiment

A local offline probe using Naga 30.0.2 first parsed, validated and generated
SPIR-V for a synthetic compute control. It then tested four private inputs
recovered from the older executable with SHA256
`5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`.
The test used all Naga validation capabilities and default SPIR-V writer options;
the generated binaries also passed `spirv-val --target-env vulkan1.0`.

| input | source evidence (1203 image-base VA / file offset) | result |
|---|---|---|
| sky | descriptor at `0x140f85340`: offset `0x21a5f7f`, length `0x9516` | parsed and validated; 3 entry points, 16,888 SPIR-V words |
| post | descriptor at `0x140f8542d`: offset `0x21b4573`, length `0x1189` | parsed and validated; 5 entry points, 1,939 SPIR-V words |
| terrain, altered | copies at `0x140f85252` and `0x140f852c5`: offsets `0x2180fcb`/`0x218125b`, lengths `0x290`/`0x24d1d` | with a synthetic zero-valued palette prefix: parsed and validated; 8 entry points, 66,734 SPIR-V words |
| UI, altered | shared helper above and copy at `0x140f853af`: offset `0x21af495`, length `0x50d9` | with the same synthetic palette prefix: parsed and validated; 2 entry points, 11,535 SPIR-V words |

The sky and post inputs are the exact bounded strings in the observed descriptors.
The terrain and UI results above use a **substitute** palette: without a prefix
both partial inputs fail on a missing `TRIM_PALETTE` definition.

A second local experiment traced the palette-construction routine at
`0x140624010` and reconstructed its apparent color values from the routine's
immediates and data. With a separately formatted prefix using those values,
Naga parsed, validated and generated 66,934 SPIR-V words for terrain and 11,729
for UI; both passed the same Vulkan 1.0 `spirv-val` check. This reconstruction
has **not** been compared byte-for-byte with a runtime-generated prefix, and
neither experiment establishes visual equivalence.

None of these tests compiles a game pipeline, executes a shader on a GPU, or
establishes compatibility with the current build 2026121602. The extracted
inputs and SPIR-V remain local. Naga inspects shader logic; it does not recover
the game's CPU-side item registry or command gates.

The backend is a runtime choice, not a build-time one: `dx12`, `vulkan`, `metal`,
`gl`/`gles` and `software` are all linked (`src/dx12/*`, `src/vulkan/*`,
`src/gles/*`, `src/d3d12/*`), selected by `PEBBLE_GPU`/`WGPU_BACKEND` or
`gpu.txt`, and resolved by the word matcher at `0x140ab7de0` against the enum name
table at `0x213b2d0` (`_re/FINDINGS.md:63-86`, `docs/src/game/DISTRIBUTION.md`). Adapter
bring-up at `0x140f644c0` walks the adapter list with a vendor-name heuristic and
logs `pebbleGPU device ready`. These backend addresses are 1207-era values;
they have not been re-derived for build 2026121602.

For a visual reimplementation, the recovered text is useful evidence. A port
would also need to reproduce the observed `tex`/`uv`/`ao` packing shared by
the mesher and vertex-stage excerpts for the described motion to line up.

## Character pose motion (1602)

The pose builder's motion packing is client logic rather than shader code, but it
was verified in the 1602 binary (`offset_reports/caves_server.md`): the PBMOTN v4
reply handler at `0x14034f649` stores `1` at `client+0xb94a`; the pose builder
compares `[rdx+0xb94a],1` at `0x1403b7866` and branches at `0x1403b786d`
(`75 0e`) to skip the motion packer `0x1403b74d0` (message type `0x4c` -> `0x4d`).
The corresponding 1207 branch was `0x1402f376d`. This is a protocol/animation
gate, not a recovered shader entrypoint.

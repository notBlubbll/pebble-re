# Choosing a GPU backend

Current build: `2026121602` (`Pebble.exe`, 45,645,824 bytes, image base
`0x140000000`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`). Addresses
below are for 2026121602; the 1207 value is in parentheses where an anchor moved.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

In build `2026122001` the backend enum is still exactly five names in the same
order (`dx12`, `vulkan`, `metal`, `gl`, `software`), now contiguous at
`0x14276D7D0` (pointer array `0x142770770`, lengths `0x1427707A8` = 4,6,5,2,8);
`PEBBLE_GPU`/`WGPU_BACKEND` and the `gpu.txt` directive set are unchanged. The
`directx` alias is **gone** (0 matches); whether the other aliases were removed
is **unproven**. New graphics-failure recovery: `Pebble could not start graphics.`
dialog, `Try safe graphics once`, `gpu.lock`/`gpu-attempts.txt`,
`PEBBLE_RESET_GPU`, `PEBBLE_NO_DIALOG`. Details:
[`docs/builds/2001/render-engine-distribution.md`](../../builds/2001/render-engine-distribution.md).

Pebble picks a wgpu backend from three inputs, highest precedence first:

1. `PEBBLE_GPU` environment variable
2. `WGPU_BACKEND` environment variable
3. `%APPDATA%\Pebble\gpu.txt`

The resolver is `0x140bf2850` (1207: `0x140b0dfe0`): it reads `PEBBLE_GPU` (10 chars)
through the word parser, falls through to `WGPU_BACKEND` (12 chars), and returns `-1`
when neither is set. The config path (`0x1410f01c0`..`0x1410f2a54`) loads and parses
`gpu.txt` (`0x140bf2ae0`; 1207: `0x140b0e270`) and formats its text through
`0x140bf3280` (1207: `0x140b0ea10`); `0x140b9f560` combines the file value with the
resolver result and keeps the environment value when one was set (`cmp al, 0xff;
cmovne`).

## gpu.txt

One directive per line, `#`-less, lowercase:

| line | effect |
|---|---|
| `use <backend>` | force that backend |
| `trying <backend>` | accepted synonym, writes the same slot |
| `bad <backend>` | add to a deduped exclusion list |
| `build <n>` | only apply the file to that build number (the updater rewrites this) |

Words are matched by length and bytes in `0x140b69f50` (1207: `0x140ab7de0`) and map
to the enum table at `0x142589840` (RVA `0x2589840`; lengths at `0x142589868`). In 1207
the same table was at `0x213b2d0` (lengths `0x213b2f8`):

| value | word | aliases |
|---|---|---|
| 0 | `dx12` | `dx`, `d3d12`, `directx` |
| 1 | `vulkan` | — |
| 2 | `metal` | — |
| 3 | `gl` | `gles`, `opengl` |
| 4 | `software` | `cpu`, `warp`, `fallback` |

Anything else returns `0xff` and is ignored.

## Example

Force DX12 on the current build:

```
build 2026121602
use dx12
```

Force software rasterising (WARP on DX12, llvmpipe on GL):

```
use software
```

Environment equivalent, no file needed:

```powershell
$env:PEBBLE_GPU = "dx12"
.\Pebble.exe
```

## What happens on failure

The adapter is requested once; failures log `no window surface:`, `no GPU adapter:` or
`no GPU device on <backend>` and the client falls back to the title screen. The chosen
adapter is logged as `adapter: <name> (<backend>, <type>, driver <ver>)` and a successful
device as `pebbleGPU device ready` — see `%APPDATA%\Pebble\startup.txt`.

Adapter *type* is classified from the name (`llvmpipe`, `swiftshader`, `softpipe`,
`warp`, `apple m`, `intel uhd`, `nvidia geforce`, …) so `software` can also be reached by
letting auto-selection land on a software adapter.

For a Windows VM with no GPU, see [`NO_GPU.md`](NO_GPU.md) for the
working Mesa lavapipe (software Vulkan) setup and commands.

## Notes

- DX12 and Vulkan are the only accelerated paths on Windows; `gl` goes through
  `glow`/`glutin_wgl_sys`, `metal` is compiled in but unused here.
- Forcing an unsupported backend does not patch around missing features; the renderer
  still requests its normal limits (2d textures 8192, 2048 tile layers, 3d 2048) -
  confirmed in the 2026121602 live startup log as well as on 1207.
- On the no-GPU VM, `use dx12` selects Microsoft Basic Render Driver (WARP), which
  can take ~250 s to compile pipelines and then crash; `use gl` fails on the
  `textureLoad` depth shader and falls back to WARP. `use vulkan` with Mesa
  lavapipe works (first frame ~30-40 s); see `docs/src/render/NO_GPU.md`.

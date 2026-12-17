# Choosing a GPU backend

Pebble picks a wgpu backend from three inputs, highest precedence first:

1. `PEBBLE_GPU` environment variable
2. `WGPU_BACKEND` environment variable
3. `%APPDATA%\Pebble\gpu.txt`

The resolver is `0x140b0dfe0`: it reads `PEBBLE_GPU` (10 chars) through the word parser,
falls through to `WGPU_BACKEND` (12 chars), and returns `-1` when neither is set. `gpu.txt`
is only consulted by the config path (`0x140b0ea10` reads the file, `0x140b0e270` parses
the directives) after that.

## gpu.txt

One directive per line, `#`-less, lowercase:

| line | effect |
|---|---|
| `use <backend>` | force that backend |
| `trying <backend>` | accepted synonym, writes the same slot |
| `bad <backend>` | add to a deduped exclusion list |
| `build <n>` | only apply the file to that build number (the updater rewrites this) |

Words are matched by length and bytes in `0x140ab7de0` and map to the enum table at
`0x213b2d0`:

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
build 2026121204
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
  still requests its normal limits (2d textures 8192, 2048 tile layers, 3d 2048).

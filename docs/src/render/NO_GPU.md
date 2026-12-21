# Running Pebble without a GPU (Windows software Vulkan)

Tested on Windows 11 x64 (QEMU VM, Microsoft Basic Display Adapter, no
hardware GPU) with Pebble `0.1.0` build `2026121602` (Pebble.exe SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
45,645,824 bytes), Mesa 26.3.1 lavapipe.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

The same procedure applies to build `2026122001`; write `build 2026122001` (not
`2026121602`) in `gpu.txt` and keep `use vulkan`. The expected log lines are
unchanged (`adapter: llvmpipe (...)`, `limits: ...`, `GPU device ready`). This
was not re-run on a 2001 client. Details:
[`docs/builds/2001/render-engine-distribution.md`](../../builds/2001/render-engine-distribution.md).

## Why the normal launch fails

- The default `dx12` backend picks **Microsoft Basic Render Driver**
  (Windows WARP). On this VM it took ~250 s to compile pipelines and then
  crashed in `d3d10warp.dll` (`0xc000041d` / `0xc0000005`) on the first
  rendered frame.
- `use software` still selects the same DX12 WARP path on Windows.
- `use gl` with Mesa's OpenGL driver fails during pipeline creation:
  `WGSL textureLoad from depth textures is not supported in GLSL`, then
  falls through to WARP.
- Mesa's **lavapipe** Vulkan driver (a CPU Vulkan implementation) works.
  The first frame takes ~30-40 s to compile shaders on CPU; the window may
  show **Not Responding** during that time, which is expected.

## Setup

Run PowerShell **as Administrator** for the Vulkan driver registration step.

### 1. Install Mesa lavapipe

1. Download `mesa3d-26.3.1-release-msvc.7z` from
   <https://github.com/pal1000/mesa-dist-win/releases/tag/26.3.1>
   (SHA-256 `64e84cf13d67dd354640bf443ed0445e6a83afd06a5729f0750b3744d633b3f1`).
2. Extract it and use the `x64` folder.
3. Copy `vulkan_lvp.dll` and `lvp_icd.x86_64.json` into the Pebble install
   directory (default `%LOCALAPPDATA%\Programs\Pebble`).

```powershell
$pebble = "$env:LOCALAPPDATA\Programs\Pebble"
$mesaX64 = "C:\path\to\mesa\x64"
Copy-Item "$mesaX64\vulkan_lvp.dll", "$mesaX64\lvp_icd.x86_64.json" $pebble -Force
```

### 2. Point the ICD manifest at the copied DLL

Use an absolute path in the manifest. The loader ignored the relative
`.\vulkan_lvp.dll` path on this machine.

```powershell
$pebble = "$env:LOCALAPPDATA\Programs\Pebble"
$icd = "$pebble\lvp_icd.x86_64.json"
@{
  file_format_version = "1.0.1"
  ICD = @{
    library_path = "$pebble\vulkan_lvp.dll"
    library_arch = "64"
    api_version = "1.4.363"
  }
} | ConvertTo-Json -Depth 3 | Set-Content -Path $icd -Encoding ascii
```

### 3. Register the Vulkan ICD (Administrator PowerShell)

The Windows Vulkan loader only scans the registry when the process is
elevated; `VK_DRIVER_FILES` was ignored in that case. Register the manifest
path as a value name with DWORD `0`:

```powershell
$key = "HKLM:\SOFTWARE\Khronos\Vulkan\Drivers"
New-Item -Path $key -Force | Out-Null
$icd = "$env:LOCALAPPDATA\Programs\Pebble\lvp_icd.x86_64.json"
New-ItemProperty -Path $key -Name $icd -Value 0 -PropertyType DWord -Force | Out-Null
```

Driver deployment via the registry is the method Mesa3D documents for
Vulkan ICDs; the runtime reads the value name as the manifest path.

### 4. Force the Vulkan backend in `gpu.txt`

Create or edit `%APPDATA%\Pebble\gpu.txt`. Keep the `build` line equal to
the installed Pebble build (the game and updater use it as a build gate):

```
build 2026121602
use vulkan
```

### 5. Launch Pebble and wait for first-frame compilation

Start `Pebble.exe` normally. The startup log
(`%APPDATA%\Pebble\startup.txt`) should contain:

```
trying vulkan
adapter: llvmpipe (LLVM 23.1.6, 256 bits) (Vulkan, Cpu, driver llvmpipe Mesa 26.3.1 ...)
GPU device ready
drawing with vulkan
ready
...
first frame shown
```

On the test VM `ready` appeared at ~7.5 s and `first frame shown` at
~38 s. The installed build's startup log on this machine showed a later
run with `ready` at 9.7 s and `first frame shown` at 32.4 s, so the
compile time varies between runs. Do not close the window while it is
marked Not Responding during this first compile; the title screen appears
once it finishes.

## If DX12 was selected and the client hangs at "Loading Pebble…"

A failed probe can write `bad dx12`, `bad vulkan`, `bad software` or
`trying dx12` lines into the save root's `gpu.txt`. On this VM the default
DX12/WARP path can sit on `Loading Pebble…` for ~250 s and then crash; rewrite
`gpu.txt` with `build 2026121602` and `use vulkan` (no `bad vulkan` line)
before relaunching. The first frame takes ~30-40 s on lavapipe; do not close it
while it compiles.

## Reverting

```powershell
$icd = "$env:LOCALAPPDATA\Programs\Pebble\lvp_icd.x86_64.json"
Remove-ItemProperty -Path "HKLM:\SOFTWARE\Khronos\Vulkan\Drivers" -Name $icd -ErrorAction SilentlyContinue
Remove-Item "$env:LOCALAPPDATA\Programs\Pebble\vulkan_lvp.dll" -ErrorAction SilentlyContinue
Remove-Item $icd -ErrorAction SilentlyContinue
```

Then remove `use vulkan` from `%APPDATA%\Pebble\gpu.txt` (or delete the
file if it only contains `build <n>`).
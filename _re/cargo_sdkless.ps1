# cargo_sdkless.ps1 - run cargo for pebble_native on this machine as it was
# without a Windows SDK (2026-12-24 20:21 to 2026-12-26 21:00).
#
# 2026-12-26 21:00: the SDK is installed again (10.0.26100.4188, see
# docs/tooling/NATIVE_MODS.md), so plain cargo links. The wrapper stays for the
# day the files vanish again - and because the Windows Installer cache is still
# gone machine-wide.
#
# C:\Program Files (x86)\Windows Kits\10 has not existed since 2026-12-24 20:21
# (the SDK is still registered as installed). With no SDK found rustc emits NO
# library search path, and every link that names kernel32.lib, ntdll.lib,
# userenv.lib or ucrt.lib fails: the release pebble_native.dll itself (checked
# 2026-12-26 17:52 with LIB empty), a cargo test harness, a build script
# compiled into a fresh target directory. The game launcher's own
# `cargo build --release` fails the same way from a plain shell.
#
# This wrapper gives one cargo process what it needs and changes nothing else:
#   * LIB = the MSVC toolset's own lib folder first (libcmt, libvcruntime,
#     msvcrt, oldnames), then the import libraries make_sdk_libs.ps1 synthesizes
#     from the system DLLs (kernel32, ntdll, ucrt, synchronization, ...);
#   * CARGO_TARGET_DIR = a private directory by default, so the launcher's
#     target\release - the DLL the user's running game has loaded - is never
#     touched. -LauncherTarget builds into it instead (only when no game runs).
#   * PEBBLE_EXTRA_MODS = -ExtraMods when given (os.pathsep-separated roots).
#
# usage:
#   _re\cargo_sdkless.ps1                      # cargo test, private target
#   _re\cargo_sdkless.ps1 -CargoArgs test,flat_world
#   _re\cargo_sdkless.ps1 -CargoArgs build,--release
#   _re\cargo_sdkless.ps1 -ExtraMods "C:\src\znw-worktree\mods;C:\src\Pebble\mods\znw\mods" -CargoArgs test,arena_keep_inventory
#
# The real fix is to install the Windows SDK's "Desktop Libs x64" component again
# (Visual Studio Installer or winget); until then every agent build goes through
# this wrapper.
param(
    [string[]]$CargoArgs = @('test'),
    [string]$ExtraMods = '',
    [string]$TargetDir = '',
    [switch]$LauncherTarget
)
$ErrorActionPreference = 'Continue'
$pebble = Split-Path $PSScriptRoot -Parent
$libDir = Join-Path $env:LOCALAPPDATA 'Temp\opencode\sdk-libs'
$toolset = 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC\14.44.35207\lib\x64'
if (-not (Test-Path -LiteralPath $toolset)) {
    $toolset = Get-ChildItem -LiteralPath 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC' -Directory |
        Sort-Object Name -Descending | Select-Object -First 1 | ForEach-Object { Join-Path $_.FullName 'lib\x64' }
}
if (-not (Test-Path -LiteralPath (Join-Path $libDir 'ucrt.lib'))) {
    & (Join-Path $PSScriptRoot 'make_sdk_libs.ps1') -OutDir $libDir | Out-Null
}
# A copy named msvcrt.lib in the synthesized folder would shadow the toolset's
# real one (which carries the startup objects): it must not be there.
$stray = Join-Path $libDir 'msvcrt.lib'
if (Test-Path -LiteralPath $stray) { Remove-Item -LiteralPath $stray -Force }

if ($ExtraMods) { $env:PEBBLE_EXTRA_MODS = $ExtraMods }
if (-not $LauncherTarget) {
    if (-not $TargetDir) { $TargetDir = Join-Path $env:LOCALAPPDATA 'Temp\opencode\cargo-target-pebble-native' }
    $env:CARGO_TARGET_DIR = $TargetDir
}
$env:LIB = $toolset + ';' + $libDir

$crate = Join-Path $pebble 'mods\native\pebble_native'
Push-Location $crate      # rust-toolchain.toml is resolved from the current directory
$cargo = Get-Command cargo -ErrorAction SilentlyContinue
if (-not $cargo) { Pop-Location; Write-Error 'cargo not found on PATH'; exit 2 }
& cargo @CargoArgs
$code = $LASTEXITCODE
Pop-Location
if (-not $LauncherTarget) { Write-Host ("target dir: {0}" -f $env:CARGO_TARGET_DIR) }
exit $code

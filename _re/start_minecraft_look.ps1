<# Launch Pebble with the private Minecraft-look asset copy, not the originals.
   This uses the usual profile and server settings; do not launch two clients
   against the same profile. It does not start or restart any service. #>
param(
    [string]$GameExe = '',
    [string]$AssetDir = ''
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $GameExe) {
    $GameExe = Join-Path $env:APPDATA 'Pebble\updates\2026121207\Pebble\Pebble.exe'
}
if (-not $AssetDir) {
    $AssetDir = Join-Path $root '_re\minecraft-assets'
}
if (-not (Test-Path -LiteralPath $GameExe -PathType Leaf)) { throw "Pebble executable not found: $GameExe" }
if (-not (Test-Path -LiteralPath (Join-Path $AssetDir 'pebble-minecraft-look-manifest.json') -PathType Leaf)) {
    throw "Minecraft-look asset tree not found at $AssetDir; build it first."
}
if (Get-Process -Name 'Pebble' -ErrorAction SilentlyContinue) {
    throw 'A Pebble client is already running. Close it normally before starting another client with this look.'
}
$AssetDir = (Resolve-Path -LiteralPath $AssetDir).Path
$previous = [Environment]::GetEnvironmentVariable('PEBBLE_ASSETS', 'Process')
try {
    $env:PEBBLE_ASSETS = $AssetDir
    Write-Warning 'This launches the usual Pebble profile and server settings. Back up your saves first. The asset override has not been verified in a running client.'
    $game = Start-Process -FilePath $GameExe -WorkingDirectory (Split-Path -Parent $GameExe) -PassThru
    "Pebble PID $($game.Id); private asset override: $AssetDir"
} finally {
    [Environment]::SetEnvironmentVariable('PEBBLE_ASSETS', $previous, 'Process')
}

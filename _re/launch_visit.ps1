# launch_visit.ps1 — launch script for the /visit session (new pebble-re-main).
#
# Starts (or reuses) the real-server MITM proxy from this repo and launches the
# game through it. The proxy supplies the operator/creative state that makes
# /give usable unpatched, so /visit work starts from the ORIGINAL Pebble.exe.
#
# Run:  powershell -ExecutionPolicy Bypass -File .\_re\launch_visit.ps1
# Options:
#   -GameExe <path>   launch a specific exe (defaults to newest installed Pebble.exe)
#   -ProxyPort <n>    loopback listener port (default 28443)
#   -NoReuse          kill any existing listener on the port and start a fresh proxy
#   -ProxyOnly        start/verify the proxy, do not launch the game
#   -HandedOff        set PEBBLE_HANDED_OFF=1 (REQUIRED for patched copies, else the
#                     updater hands off to the installed build and discards the patch)
#   -SavesRoot <dir>  isolated PEBBLE_SAVES root (recommended for patched copies;
#                     defaults to <repo>\_re\state\patched-saves when -HandedOff)
#   -Root <dir>       repo root to run _re\proxy.py from (defaults to this script's parent)
#
# Proxy knobs — new proxy.py reads these env vars (set them before calling this
# script, or export them in your shell):
#   PEBBLE_PROXY_TRANSPARENT=1       record without modifying traffic
#   PEBBLE_PROXY_OPERATOR=0          disable operator injection (ON by default)
#   PEBBLE_PROXY_SUPPORTER=1         gold name/cape for the local client
#   PEBBLE_PROXY_PORT=n              listener port (default 28443; set from -ProxyPort)
#   PEBBLE_PROXY_DROP_UPSTREAM=0     /g answers locally without emitting a drop
#   PEBBLE_PROXY_SPLIT_SPECTATOR=1   (+ _VANISH_RETURN_MODE=survival|creative, _PRIVATE_UPSTREAM)
#   PEBBLE_PROXY_CAPTURE_DIR         capture dir (default <repo>\_re\captures)
param(
    [string]$GameExe = '',
    [int]$ProxyPort = 28443,
    [switch]$NoReuse,
    [switch]$ProxyOnly,
    [switch]$HandedOff,
    [string]$SavesRoot = '',
    [string]$Root = ''
)
$ErrorActionPreference = "Stop"
# Repo root: -Root, else the parent of this script's _re folder.
if (-not $Root) { $Root = Split-Path -Parent $PSScriptRoot }
$root = (Resolve-Path -LiteralPath $Root).Path
$run  = Join-Path $root "_re\state"
New-Item -ItemType Directory -Force $run | Out-Null
if (-not (Test-Path -LiteralPath (Join-Path $root "_re\proxy.py"))) {
    throw "proxy.py not found under $root\_re (pass -Root <repo>)"
}
# The proxy reads PEBBLE_PROXY_PORT; without this -ProxyPort would point the client
# at a port the proxy is not listening on.
$env:PEBBLE_PROXY_PORT = "$ProxyPort"

# --- 1. proxy: reuse if present (unless -NoReuse), else start from this repo root ---
$conn = Get-NetTCPConnection -LocalPort $ProxyPort -State Listen -ErrorAction SilentlyContinue
if ($conn -and -not $NoReuse) {
    Write-Host "proxy already listening on $ProxyPort (pid $($conn[0].OwningProcess)) - reusing it"
} else {
    if ($conn) {
        Write-Host "-NoReuse: stopping stale listener pid $($conn[0].OwningProcess)"
        Stop-Process -Id $conn[0].OwningProcess -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 500
    }
    Push-Location $root
    $p = Start-Process python -ArgumentList "_re\proxy.py" -WorkingDirectory $root `
        -RedirectStandardOutput "$run\proxy.log" -RedirectStandardError "$run\proxy.err" `
        -PassThru -WindowStyle Hidden
    Pop-Location
    $p.Id | Out-File "$run\proxy-pid.txt"
    Write-Host "started proxy pid $($p.Id) from $root (log: $run\proxy.log)"
    for ($i = 0; $i -lt 25; $i++) {
        Start-Sleep -Milliseconds 300
        if (Get-NetTCPConnection -LocalPort $ProxyPort -State Listen -ErrorAction SilentlyContinue) { break }
    }
    if (-not (Get-NetTCPConnection -LocalPort $ProxyPort -State Listen -ErrorAction SilentlyContinue)) {
        throw "proxy did not start listening on $ProxyPort; see $run\proxy.err"
    }
}
if ($ProxyOnly) { Write-Host "proxy ready on 127.0.0.1:$ProxyPort"; return }

# --- 2. launch the client through the proxy ---
if (-not $GameExe) {
    # Newest installed build, ORIGINAL exe (not Pebble_give_patched.exe).
    $build = Get-ChildItem (Join-Path $env:APPDATA 'Pebble\updates') -Directory |
        Where-Object { $_.Name -match '^\d+$' } | Sort-Object Name | Select-Object -Last 1
    $GameExe = Join-Path $build.FullName 'Pebble\Pebble.exe'
}
if (-not (Test-Path -LiteralPath $GameExe)) { throw "Game not found: $GameExe" }
$env:PEBBLE_SERVER = "127.0.0.1:$ProxyPort"
# Patched copies need PEBBLE_HANDED_OFF=1 + an isolated PEBBLE_SAVES root, or the
# updater hands off to the installed build and silently discards the patch.
if ($HandedOff) {
    $env:PEBBLE_HANDED_OFF = "1"
    if (-not $SavesRoot) { $SavesRoot = "$run\patched-saves" }
}
if ($SavesRoot) {
    New-Item -ItemType Directory -Force $SavesRoot | Out-Null
    $env:PEBBLE_SAVES = $SavesRoot
    Write-Host "isolated saves root: $SavesRoot"
}
# must run with its own folder as CWD, else it crashes with "assets folder is missing"
Start-Process -FilePath $GameExe -WorkingDirectory (Split-Path -Parent $GameExe)
Write-Host "client launched: $GameExe (via 127.0.0.1:$ProxyPort)"
Write-Host "Log in, then in game type:  /visit"

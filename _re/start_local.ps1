<#
Start a separate local emulator and experimental guest-login endpoint.
The real-server proxy remains on 28443; this launcher uses different ports.
Guest login is not real authentication and has not yet been verified in-game.
PEBBLE_SAVES redirects Pebble's account/save root in the analyzed build, but
isolation has not yet been verified with a running client.
#>
param(
    [int]$GamePort = 28444,
    [int]$WebPort = 28081,
    [string]$GameExe = '',
    [string]$ProfilePath = '',
    [switch]$NoGame,
    [switch]$GameOnly,
    [switch]$AllowSharedProfile,
    [switch]$GuestMode,
    [switch]$NoMods
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $GameExe) {
    $installed = Join-Path $env:LOCALAPPDATA 'Programs\Pebble\Pebble.exe'
    if (Test-Path -LiteralPath $installed -PathType Leaf) { $GameExe = $installed }
}
if (-not $GameExe) {
    $updates = Join-Path $env:APPDATA 'Pebble\updates'
    if (Test-Path -LiteralPath $updates -PathType Container) {
        $GameExe = Get-ChildItem -LiteralPath $updates -Directory |
            Where-Object { $_.Name -match '^\d+$' } |
            Sort-Object Name -Descending |
            ForEach-Object { Join-Path $_.FullName 'Pebble\Pebble.exe' } |
            Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
            Select-Object -First 1
    }
}
if (-not $GameExe) { $GameExe = Join-Path $env:LOCALAPPDATA 'Programs\Pebble\Pebble.exe' }
if (-not $NoGame -and -not (Test-Path -LiteralPath $GameExe -PathType Leaf)) { throw "Game executable not found: $GameExe" }
if ($GamePort -eq $WebPort -or $GamePort -lt 1 -or $GamePort -gt 65535 -or $WebPort -lt 1 -or $WebPort -gt 65535) {
    throw 'Choose two distinct valid TCP ports.'
}
if ($NoGame -and $GameOnly) { throw 'Choose -NoGame or -GameOnly, not both.' }
if (-not $NoGame -and -not $AllowSharedProfile) {
    throw 'Client profile isolation is unverified. Starting the game may modify your real Pebble account files. Back them up and pass -AllowSharedProfile only if you accept that risk.'
}
if (-not $GameOnly) {
    foreach ($port in @($GamePort, $WebPort)) {
        $probe = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $port)
        try { $probe.Start() } catch { throw "Local port $port is already in use." } finally { $probe.Stop() }
    }
}

# Preserve account files as a precaution, not as a substitute for isolation.
# Windows known-folder APIs may still resolve the real profile despite APPDATA.
$accounts = Join-Path $env:APPDATA 'Pebble\multiplayer'
$backups = Join-Path $root '_re\binaries'
$backup = Join-Path $backups ("accounts-backup-" + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
if (Test-Path -LiteralPath $accounts -PathType Container) {
    New-Item -ItemType Directory -Path $backup -ErrorAction Stop | Out-Null
    Get-ChildItem -LiteralPath $accounts -File -Filter 'account-*.json' | Copy-Item -Destination $backup -ErrorAction Stop
}
$profile = if ($ProfilePath) { [System.IO.Path]::GetFullPath($ProfilePath) } else { Join-Path $root '_re\local-profile' }
New-Item -ItemType Directory -Path $profile -Force | Out-Null

$names = @('PEBBLE_PORT', 'PEBBLE_SERVER', 'PEBBLE_SERVER_NAME', 'PEBBLE_WEB_URL', 'PEBBLE_BROWSER_LOGIN', 'PEBBLE_SAVES', 'PEBBLE_GPU', 'PEBBLE_ACCOUNT_DB', 'PEBBLE_ADMIN_USERS', 'PEBBLE_HALL_CELLS')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
try {
    $env:PEBBLE_PORT = "$GamePort"
    $env:PEBBLE_SERVER = "127.0.0.1:$GamePort"
    $env:PEBBLE_SERVER_NAME = 'Pebble custom'
    $env:PEBBLE_WEB_URL = "http://127.0.0.1:$WebPort"
    $env:PEBBLE_BROWSER_LOGIN = '0'
    $env:PEBBLE_SAVES = $profile
    $env:PEBBLE_GPU = 'dx12'
    $fitHall = Join-Path $PSScriptRoot 'state\hall_cells_hub_terraform_fit.txt'
    if (-not $env:PEBBLE_HALL_CELLS -and (Test-Path -LiteralPath $fitHall -PathType Leaf)) {
        $env:PEBBLE_HALL_CELLS = $fitHall
    }
    if (-not $GameOnly) {
        if (-not $env:PEBBLE_ADMIN_USERS) { $env:PEBBLE_ADMIN_USERS = 'test' }
        if ($GuestMode) { $env:PEBBLE_ACCOUNT_DB = '' }
        elseif (-not $env:PEBBLE_ACCOUNT_DB) {
            $stateRoot = if ($env:PEBBLE_STATE_DIR) { $env:PEBBLE_STATE_DIR } else { Join-Path $PSScriptRoot 'state' }
            $env:PEBBLE_ACCOUNT_DB = Join-Path $stateRoot 'accounts.sqlite3'
        }
    }
    if (-not $GameOnly) {
        $authScript = Join-Path $PSScriptRoot 'local_auth.py'
        $serverScript = Join-Path $PSScriptRoot 'server.py'
        $auth = Start-Process python -ArgumentList @("`"$authScript`"", '--port', "$WebPort") -WorkingDirectory $root -WindowStyle Hidden -PassThru
        $server = Start-Process python -ArgumentList @("`"$serverScript`"") -WorkingDirectory $root -WindowStyle Hidden -PassThru
        "Local auth launcher PID $($auth.Id), local game-server launcher PID $($server.Id)"
    }
    if (-not $NoGame) {
        Write-Warning 'Profile isolation is unverified. Use only synthetic credentials, never your official password.'
        if ($NoMods) {
            $game = Start-Process -FilePath $GameExe -WorkingDirectory (Split-Path -Parent $GameExe) -PassThru
            "Game PID $($game.Id) (no mods)"
        } else {
            $launcherArgs = @('-m', 'mods.clientside.src.launcher', '--launch',
                '--game', "`"$GameExe`"",
                '--server', "127.0.0.1:$GamePort",
                '--server-name', 'Pebble custom',
                '--web-url', "http://127.0.0.1:$WebPort",
                '--saves', "`"$profile`"")
            $game = Start-Process python -ArgumentList $launcherArgs -WorkingDirectory $root -WindowStyle Hidden -PassThru
            "Client launcher PID $($game.Id) (mods memory-patched)"
        }
    }
    "Local game: $env:PEBBLE_SERVER; local website: $env:PEBBLE_WEB_URL"
    "Client save root: $env:PEBBLE_SAVES (not yet verified in-game)"
    if ($GameOnly) { 'GameOnly: authentication is controlled by the already-running local services.' }
    elseif ($GuestMode) { 'WARNING: Guest mode does not verify passwords.' }
    else { 'Local accounts: first login registers the name; later logins require the same password.' }
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process') }
}

<# Launch the newest installed Pebble build through an already-running proxy. #>
param([string]$GameExe = '', [int]$ProxyPort = 28443, [string]$ProfilePath = '', [switch]$NoMods)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $GameExe) {
    $updates = Join-Path $env:APPDATA 'Pebble\updates'
    $GameExe = Get-ChildItem -LiteralPath $updates -Directory |
        Where-Object { $_.Name -match '^\d+$' } |
        Sort-Object Name -Descending |
        ForEach-Object { Join-Path $_.FullName 'Pebble\Pebble.exe' } |
        Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
        Select-Object -First 1
}
if (-not $GameExe -or -not (Test-Path -LiteralPath $GameExe -PathType Leaf)) {
    throw 'An installed Pebble executable was not found.'
}
$listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
if ($ProxyPort -lt 1 -or $ProxyPort -gt 65535) { throw 'Invalid proxy port.' }
if (-not ($listeners | Where-Object { $_.Address.ToString() -eq '127.0.0.1' -and $_.Port -eq $ProxyPort })) {
    throw "Nothing is listening on 127.0.0.1:$ProxyPort; start the real-server proxy first."
}
$names = @('PEBBLE_SERVER', 'PEBBLE_WEB_URL', 'PEBBLE_SAVES', 'PEBBLE_GPU')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
try {
    $env:PEBBLE_SERVER = "127.0.0.1:$ProxyPort"
    $env:PEBBLE_WEB_URL = 'https://pebbleworlds.com'
    $profile = $null
    if ($ProfilePath) {
        $profile = [System.IO.Path]::GetFullPath($ProfilePath)
        New-Item -ItemType Directory -Path $profile -Force | Out-Null
        $env:PEBBLE_SAVES = $profile
    } else {
        [Environment]::SetEnvironmentVariable('PEBBLE_SAVES', $null, 'Process')
    }
    $env:PEBBLE_GPU = 'dx12'
    if ($NoMods) {
        $game = Start-Process -FilePath $GameExe -WorkingDirectory (Split-Path -Parent $GameExe) -PassThru
        "Proxied game PID $($game.Id) (no mods); executable: $GameExe; proxy: $ProxyPort"
    } else {
        $launcherArgs = @('-m', 'mods.clientside.src.launcher', '--launch',
            '--game', "`"$GameExe`"",
            '--server', "127.0.0.1:$ProxyPort",
            '--server-name', 'Pebble proxy',
            '--web-url', 'https://pebbleworlds.com')
        if ($profile) { $launcherArgs += @('--saves', "`"$profile`"") }
        $game = Start-Process python -ArgumentList $launcherArgs -WorkingDirectory $root -WindowStyle Hidden -PassThru
        "Proxied client launcher PID $($game.Id) (mods memory-patched); executable: $GameExe; proxy: $ProxyPort"
    }
    'The proxy records private session data. The website remains the official website.'
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process') }
}

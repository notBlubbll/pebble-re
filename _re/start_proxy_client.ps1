<# Launch the newest installed Pebble build through an already-running proxy. #>
param([string]$GameExe = '', [int]$ProxyPort = 28443, [string]$ProfilePath = '')
$ErrorActionPreference = 'Stop'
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
    if ($ProfilePath) {
        $profile = [System.IO.Path]::GetFullPath($ProfilePath)
        New-Item -ItemType Directory -Path $profile -Force | Out-Null
        $env:PEBBLE_SAVES = $profile
    } else {
        [Environment]::SetEnvironmentVariable('PEBBLE_SAVES', $null, 'Process')
    }
    $env:PEBBLE_GPU = 'dx12'
    $game = Start-Process -FilePath $GameExe -WorkingDirectory (Split-Path -Parent $GameExe) -PassThru
    "Proxied game PID $($game.Id); executable: $GameExe; proxy: $ProxyPort; GPU backend: dx12"
    'The proxy records private session data. The website remains the official website.'
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process') }
}

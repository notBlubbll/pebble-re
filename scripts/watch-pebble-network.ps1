<#
.SYNOPSIS
Watch every Pebble.exe for outbound connections that leave this machine.

.DESCRIPTION
Polls the TCP table of each running Pebble process and reports any remote
address that is not loopback, together with the owning pid, the connection
state and the executable path. During the survey of build 2103 a launcher
client (PEBBLE_SERVER / PEBBLE_WEB_URL pointed at 127.0.0.1) made no such
connection; this script is the repeatable check for that claim.

DNS lookups are name resolutions, not connections: also watch
Get-DnsClientCache (or a packet capture) when you need to prove that no
vendor name was even resolved.

.PARAMETER Seconds
How long to watch (default 300). 0 watches until Ctrl+C.

.PARAMETER IntervalSeconds
Poll period (default 2).

.PARAMETER Pid
Only watch these process ids (default: every process named Pebble).

.PARAMETER Log
Also append each reported line to this file.

.EXAMPLE
powershell -File scripts\watch-pebble-network.ps1 -Seconds 180
#>
[CmdletBinding()]
param(
    [int]$Seconds = 300,
    [double]$IntervalSeconds = 2,
    [int[]]$Pid,
    [string]$Log
)

function Test-Loopback([string]$address) {
    if (-not $address) { return $true }
    $parsed = $null
    if (-not [System.Net.IPAddress]::TryParse($address, [ref]$parsed)) { return $false }
    return [System.Net.IPAddress]::IsLoopback($parsed) -or
        $parsed.Equals([System.Net.IPAddress]::Any) -or
        $parsed.Equals([System.Net.IPAddress]::IPv6Any)
}

$seen = [System.Collections.Generic.HashSet[string]]::new()
$start = Get-Date
$deadline = if ($Seconds -gt 0) { $start.AddSeconds($Seconds) } else { [datetime]::MaxValue }
Write-Host ("watching Pebble for non-loopback connections for {0} ..." -f
    $(if ($Seconds -gt 0) { "$Seconds s" } else { "ever" }))

try {
    while ((Get-Date) -lt $deadline) {
        $games = if ($Pid) {
            Get-Process -Id $Pid -ErrorAction SilentlyContinue |
                Where-Object { $_.ProcessName -eq 'Pebble' }
        } else {
            Get-Process Pebble -ErrorAction SilentlyContinue
        }
        foreach ($game in $games) {
            $connections = Get-NetTCPConnection -OwningProcess $game.Id -ErrorAction SilentlyContinue
            foreach ($conn in $connections) {
                if ($conn.State -eq 'Listen') { continue }
                if (Test-Loopback $conn.RemoteAddress) { continue }
                $line = "{0:HH:mm:ss} pid {1} {2} -> {3}:{4} [{5}]" -f
                    (Get-Date), $game.Id, $game.Path, $conn.RemoteAddress, $conn.RemotePort, $conn.State
                if ($seen.Add($line.Substring(9))) {
                    Write-Host $line -ForegroundColor Red
                    if ($Log) { Add-Content -Path $Log -Value $line }
                }
            }
        }
        Start-Sleep -Milliseconds ([int]($IntervalSeconds * 1000))
    }
}
finally {
    if ($seen.Count -eq 0) {
        Write-Host "no non-loopback Pebble connection seen."
    } else {
        Write-Host ("{0} non-loopback connection(s) seen:" -f $seen.Count)
        $seen | ForEach-Object { Write-Host "  $_" }
    }
}

if ($seen.Count -gt 0) { exit 1 }
exit 0

# zd.ps1 - decompile one function of the 2301 client with Zword into a single file.
# `zword decompile --text` stops at 966 lines; this pages through the artifact.
# usage: _re\zd.ps1 -Addr 0x1401a2af0 [-Name testrealm_enter] [-Build 2301] [-Exe <path>]
# Pages through `read-decompilation` (128 lines per page past the first 966) and writes
# _re/decompiled/zword/<build>/<Name or addr>.c. Prints: path, line count, status.
param(
    [Parameter(Mandatory = $true)][string]$Addr,
    [string]$Name = '',
    [string]$Build = '2301',
    [string]$Exe = ''
)
# The caller's preference must not leak in: zword writes a harmless store-location
# note to stderr, which "Stop" would turn into a terminating error.
$ErrorActionPreference = 'Continue'
$zw = 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\zword\zword-v0.2.5-x86_64-pc-windows-msvc\zword.exe'
$store = Join-Path $env:LOCALAPPDATA ('Temp\opencode\zword\' + $Build)
$outDir = Join-Path 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\decompiled\zword' $Build
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
if (-not $Exe) { $Exe = Join-Path $env:LOCALAPPDATA ('Temp\opencode\Pebble-' + $Build + '\Pebble\Pebble.exe') }
$raw = (& $zw decompile $Exe $Addr --store $store --evidence 2>$null) -join ''
$j = $null
try { $j = $raw | ConvertFrom-Json } catch { }
if (-not $j.lines) { Write-Host ('no decompilation for ' + $Addr + ': ' + $raw.Substring(0, [Math]::Min(300, $raw.Length))); exit 1 }
$id = $j.binary_id
$art = $j.decompilation.artifact_id
$all = New-Object System.Collections.Generic.List[string]
foreach ($it in $j.lines) { $all.Add([string]$it.text) }
$off = [int]$j.next_offset
$total = [int]$j.decompilation.line_count
while ($j.next_offset -and $all.Count -lt $total -and $all.Count -lt 20000) {
    $raw = (& $zw read-decompilation $id $Addr $art --store $store --offset $off --limit 128 2>$null) -join ''
    $p = $raw | ConvertFrom-Json
    $cnt = 0
    foreach ($it in $p.lines) { $all.Add([string]$it.text); $cnt++ }
    if ($cnt -eq 0) { break }
    $off = [int]$p.next_offset
    if (-not $p.next_offset) { break }
}
if (-not $Name) { $Name = ($Addr -replace '^0x', '') }
$file = Join-Path $outDir ($Name + '.c')
[IO.File]::WriteAllLines($file, $all.ToArray())
Write-Host ('{0}  {1} lines  status {2}/{3}  confidence {4}' -f $file, $all.Count, $j.status, $j.analysis_status, $j.decompilation.confidence.summary)

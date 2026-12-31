# zd.ps1 - decompile one function of the 2801 client with Zword into a single file.
# usage: zd.ps1 -Addr 0x14008a3ab [-Name chat_chain]
param(
    [Parameter(Mandatory = $true)][string]$Addr,
    [string]$Name = '',
    [string]$Store = 'C:\Users\User\AppData\Local\Temp\opencode\zword\2801-slash',
    [string]$Exe = 'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe',
    [string]$OutDir = 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\decompiled\zword\2801'
)
$ErrorActionPreference = 'Continue'
$zw = 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\zword\zword-v0.2.5-x86_64-pc-windows-msvc\zword.exe'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$raw = (& $zw decompile $Exe $Addr --store $Store --evidence 2>$null) -join ''
$j = $null
try { $j = $raw | ConvertFrom-Json } catch { }
if (-not $j.lines) { Write-Host ('no decompilation for ' + $Addr + ': ' + $raw.Substring(0, [Math]::Min(500, $raw.Length))); exit 1 }
$id = $j.binary_id
$art = $j.decompilation.artifact_id
$all = New-Object System.Collections.Generic.List[string]
foreach ($it in $j.lines) { $all.Add([string]$it.text) }
$off = [int]$j.next_offset
$total = [int]$j.decompilation.line_count
while ($j.next_offset -and $all.Count -lt $total -and $all.Count -lt 20000) {
    $raw = (& $zw read-decompilation $id $Addr $art --store $Store --offset $off --limit 128 2>$null) -join ''
    $p = $raw | ConvertFrom-Json
    $cnt = 0
    foreach ($it in $p.lines) { $all.Add([string]$it.text); $cnt++ }
    if ($cnt -eq 0) { break }
    $off = [int]$p.next_offset
    if (-not $p.next_offset) { break }
}
if (-not $Name) { $Name = ($Addr -replace '^0x', '') }
$file = Join-Path $OutDir ($Name + '.c')
[IO.File]::WriteAllLines($file, $all.ToArray())
Write-Host ('{0}  {1} lines  status {2}/{3}  confidence {4}' -f $file, $all.Count, $j.status, $j.analysis_status, $j.decompilation.confidence.summary)
# also dump evidence json
$evfile = Join-Path $OutDir ($Name + '.evidence.json')
[IO.File]::WriteAllText($evfile, $raw)
$ev0 = Join-Path $OutDir ($Name + '.first.json')
[IO.File]::WriteAllText($ev0, ($j | ConvertTo-Json -Depth 20))

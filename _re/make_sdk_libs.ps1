# make_sdk_libs.ps1 - synthesize the Windows-SDK import libraries a fresh Rust/MSVC
# link needs, from the system DLLs themselves, into one private folder.
#
# Why: the Windows SDK files were removed from this machine (C:\Program Files (x86)\
# Windows Kits\10 has been gone since 2026-12-24 20:21). The release pebble_native.dll
# still links (Rust's std imports the system DLLs with raw-dylib and the CRT comes
# from the MSVC toolset), but every ordinary program link - a cargo test harness, a
# build script compiled into a fresh target dir - asks for kernel32.lib & co.
#
# This writes NOTHING outside -OutDir and changes no system setting. Use it by
# setting LIB=<OutDir> for the build process only.
#
# usage: make_sdk_libs.ps1 -OutDir <dir> [-Names kernel32,ntdll,...]
param(
    [Parameter(Mandatory = $true)][string]$OutDir,
    [string[]]$Names = @('kernel32', 'ntdll', 'userenv', 'ws2_32', 'dbghelp', 'advapi32', 'bcrypt', 'crypt32', 'rpcrt4', 'secur32', 'shell32', 'user32', 'ole32', 'oleaut32'),
    [string]$LlvmBin = "$env:USERPROFILE\scoop\apps\llvm\current\bin"
)
$ErrorActionPreference = 'Stop'
$readobj = Join-Path $LlvmBin 'llvm-readobj.exe'
$dlltool = Join-Path $LlvmBin 'llvm-dlltool.exe'
foreach ($t in $readobj, $dlltool) { if (-not (Test-Path -LiteralPath $t)) { throw "missing tool: $t" } }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

# (No `2>$null` on the native calls: under ErrorActionPreference Stop a redirected
# stderr stream turns any note the tools print into a terminating error.)
function New-ImportLib([string]$dllName, [string]$libraryName, [string]$dllPath) {
    if (-not (Test-Path -LiteralPath $dllPath)) { return "no dll" }
    # -CaseSensitive: ucrtbase.dll exports both `_Exit` and `_exit`, and the default
    # (case-insensitive) de-duplication kept only one of them.
    $exports = & $readobj --coff-exports $dllPath | Where-Object { $_ -match '^\s*Name:\s+(\S+)' } | ForEach-Object { [regex]::Match($_, 'Name:\s+(\S+)').Groups[1].Value } | Sort-Object -Unique -CaseSensitive
    if (-not $exports) { return "no exports read" }
    $def = Join-Path $OutDir ($libraryName + '.def')
    $lines = @("LIBRARY $dllName") + @('EXPORTS') + @($exports | ForEach-Object { "    $_" })
    [IO.File]::WriteAllLines($def, [string[]]$lines)
    $lib = Join-Path $OutDir ($libraryName + '.lib')
    & $dlltool -m i386:x86-64 -d $def -l $lib
    if (-not (Test-Path -LiteralPath $lib)) { return "dlltool produced nothing" }
    Remove-Item -LiteralPath $def -Force
    return ('{0} exports' -f $exports.Count)
}

$sys32 = Join-Path $env:SystemRoot 'System32'
foreach ($name in $Names) {
    $path = Join-Path $sys32 ($name + '.dll')
    '{0,-16} {1}' -f $name, (New-ImportLib ($name + '.dll') $name $path)
}
# synchronization.lib is the import library of the synch API set (std links it for
# WaitOnAddress / WakeByAddress*). kernel32.dll does not export those; the API set
# has a real file under downlevel, and the loader resolves its name.
$synch = Join-Path $sys32 'downlevel\api-ms-win-core-synch-l1-2-0.dll'
'{0,-16} {1}' -f 'synchronization', (New-ImportLib 'api-ms-win-core-synch-l1-2-0' 'synchronization' $synch)
# ucrt.lib: the Universal CRT's import library, which the toolset's msvcrt.lib
# forwards to (libcmt, libvcruntime, msvcrt and oldnames themselves are still in
# the MSVC toolset and must come from there; put that folder first in LIB).
'{0,-16} {1}' -f 'ucrt', (New-ImportLib 'ucrtbase.dll' 'ucrt' (Join-Path $sys32 'ucrtbase.dll'))
'--- folder'
Get-ChildItem -LiteralPath $OutDir -File | ForEach-Object { '  {0,8}  {1}' -f $_.Length, $_.Name }

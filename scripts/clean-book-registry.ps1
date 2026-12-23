# Remove invalid entries from the book registry (kv_store.book_dimensions).
#
# Usage (from anywhere, PowerShell; ZNW_SQL_PASSWORD must be in the user env):
#   .\scripts\clean-book-registry.ps1              # dry run: list kept/dropped
#   .\scripts\clean-book-registry.ps1 -Apply       # rewrite the registry, keep valid entries
#   .\scripts\clean-book-registry.ps1 -All -Apply  # empty the registry
#
# A valid entry: key book-<16 hex> whose seed's top 24 bits are the 0xb3e62f tag
# and seed == key hex. The server also skips invalid entries at serve time
# (BookDimensions.EntryDefect), so this script only tidies the stored data.
# It talks to the dev T-SQL database hardcoded below; edit $cs for another one.
param([switch]$Apply, [switch]$All)
$ErrorActionPreference = 'Stop'
$pw = [Environment]::GetEnvironmentVariable('ZNW_SQL_PASSWORD', 'User')
Add-Type -AssemblyName System.Data
$cs = "Data Source=tcp:dev,1433;Initial Catalog=dev;User ID=sa;Password=$pw;Connect Timeout=10"
$conn = New-Object System.Data.SqlClient.SqlConnection $cs
$conn.Open()
$cmd = $conn.CreateCommand()
$cmd.CommandText = "SELECT v FROM dbo.kv_store WHERE k = 'book_dimensions'"
$v = $cmd.ExecuteScalar()
if ($v -is [DBNull] -or -not $v) { 'registry row: none'; $conn.Close(); exit 0 }
$text = [string]$v
'registry json length ' + $text.Length
$tmpIn = Join-Path $env:TEMP 'opencode\cc-verify\registry-in.json'
$tmpOut = Join-Path $env:TEMP 'opencode\cc-verify\registry-out.json'
[IO.File]::WriteAllText($tmpIn, $text, (New-Object Text.UTF8Encoding $false))
$py = @'
import json, re, sys
src, dst = sys.argv[1], sys.argv[2]
data = json.load(open(src, encoding="utf-8"))
keep, drop = {}, []
for key, rec in data.items():
    m = re.fullmatch(r"book-([0-9a-f]{16})", key)
    seed = rec.get("seed") if isinstance(rec, dict) else None
    ok = bool(m) and isinstance(seed, int) and (seed >> 40) == 0xb3e62f and int(m.group(1), 16) == seed
    (keep.__setitem__(key, rec) if ok else drop.append((key, seed, (rec.get("title") if isinstance(rec, dict) else None))))
json.dump(keep, open(dst, "w", encoding="utf-8"), separators=(",", ":"))
print("kept", len(keep), "dropped", len(drop))
for d in drop:
    print("  DROP", d)
for k in keep:
    print("  KEEP", k, keep[k].get("title"))
'@
$pyFile = Join-Path $env:TEMP 'opencode\cc-verify\registry-filter.py'
[IO.File]::WriteAllText($pyFile, $py, (New-Object Text.UTF8Encoding $false))
if ($All) {
    [IO.File]::WriteAllText($tmpOut, '{}', (New-Object Text.UTF8Encoding $false))
    'kept 0 (All)'
} else {
    python $pyFile $tmpIn $tmpOut
}
if ($Apply) {
    $new = [IO.File]::ReadAllText($tmpOut)
    $u = $conn.CreateCommand()
    $u.CommandText = "UPDATE dbo.kv_store SET v = @v, updated_at = SYSUTCDATETIME() WHERE k = 'book_dimensions'"
    $p = $u.Parameters.Add("@v", [System.Data.SqlDbType]::NVarChar, -1)
    $p.Value = $new
    'updated rows: ' + $u.ExecuteNonQuery()
    $check = $conn.CreateCommand()
    $check.CommandText = "SELECT LEN(v) FROM dbo.kv_store WHERE k = 'book_dimensions'"
    'new length: ' + $check.ExecuteScalar()
} else { 'dry run (use -Apply to write)' }
$conn.Close()

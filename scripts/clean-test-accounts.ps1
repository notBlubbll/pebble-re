# Remove test data from the dev database so the server-list record shows real numbers.
#
# Usage (from anywhere, PowerShell; ZNW_SQL_PASSWORD must be in the user env):
#   .\scripts\clean-test-accounts.ps1                       # dry run: what would go, what stays
#   .\scripts\clean-test-accounts.ps1 -Apply                # do it (every deleted row is copied to a backup table first)
#   .\scripts\clean-test-accounts.ps1 -Keep test,test2,bob  # accounts to keep besides test,test2
#   .\scripts\clean-test-accounts.ps1 -Account znwdeployA -Apply   # remove ONE account and its home (deploy probes)
#   .\scripts\clean-test-accounts.ps1 -Apply -BlocksMined 1687     # also set the block-break counter
#
# What counts as test data (everything else is kept and listed):
#   - accounts named by the C# test harness: a fixed prefix + six hex characters
#     (+ an optional two-letter suffix), e.g. Zw887c4b, TqHabb8f6Aa
#   - accounts named by verification tooling and agents: a known prefix
#     (znw, probe, agent, chk, frog, hubtrace, ...), 24-hex names, or the
#     probe names P<letter><six hex>
#   - the home worlds of those accounts and of accounts that no longer exist
# Dimension rows are left alone: the server-list record no longer counts them.
# The tool talks to the dev T-SQL database hardcoded below; edit $cs for another one.
param(
    [switch]$Apply,
    [string[]]$Keep = @('test', 'test2'),
    [string]$Account = '',
    [string]$Database = 'dev',
    [long]$BlocksMined = -1
)
$ErrorActionPreference = 'Stop'
$pw = [Environment]::GetEnvironmentVariable('ZNW_SQL_PASSWORD', 'User')
if (-not $pw) { 'ZNW_SQL_PASSWORD is not set in the user environment'; exit 1 }
Add-Type -AssemblyName System.Data
$cs = "Data Source=tcp:dev,1433;Initial Catalog=$Database;User ID=sa;Password=$pw;Connect Timeout=10"
$conn = New-Object System.Data.SqlClient.SqlConnection $cs
$conn.Open()
$tx = $conn.BeginTransaction()

function Scalar([string]$sql) {
    $cmd = $conn.CreateCommand(); $cmd.Transaction = $tx; $cmd.CommandText = $sql
    try { return $cmd.ExecuteScalar() } finally { $cmd.Dispose() }
}
function Run([string]$sql) {
    $cmd = $conn.CreateCommand(); $cmd.Transaction = $tx; $cmd.CommandText = $sql; $cmd.CommandTimeout = 300
    try { return $cmd.ExecuteNonQuery() } finally { $cmd.Dispose() }
}
function Table([string]$sql) {
    $cmd = $conn.CreateCommand(); $cmd.Transaction = $tx; $cmd.CommandText = $sql
    $reader = $null
    try {
        $reader = $cmd.ExecuteReader(); $rows = @()
        while ($reader.Read()) { $row = @(); for ($i = 0; $i -lt $reader.FieldCount; $i++) { $row += [string]$reader.GetValue($i) }; $rows += , $row }
        return ,$rows
    } finally { if ($reader) { $reader.Close() }; $cmd.Dispose() }
}

try {
    if ($Account) {
        if ($Account -notmatch '^[A-Za-z0-9_]{1,32}$') { "refusing account name '$Account'"; exit 1 }
        if ($Keep -contains $Account) { "refusing: '$Account' is on the keep list"; exit 1 }
        $pattern = "name = '" + $Account + "'"
        $keepSql = "''"
    } else {
        $hex6 = '[0-9a-f]' * 6
        $pred = @()
        foreach ($p in @('Zs', 'Zw', 'Zt', 'Zb', 'Zr', 'Ze', 'Zm', 'Zk', 'Zp', 'WqT', 'WqC', 'TqZ', 'TqC', 'TqH')) {
            $pred += "(name LIKE '$p$hex6' OR name LIKE '$p$hex6[A-Za-z][A-Za-z]')"
        }
        $pred += "(name LIKE 'P[a-z]$hex6' OR name LIKE 'P[a-z][a-z]$hex6')"
        $pred += "(LEN(name) IN (24, 32) AND name NOT LIKE '%[^0-9a-f]%')"
        foreach ($p in @('znw', 'probe', 'expprobe', 'statusprobe', 'devstatus', 'officialprobe', 'bglogin', 'verify', 'ingame',
                         'agent', 'chk', 'frog', 'hubtrace', 'hubprobe', 'rejoinproof', 'switchprobe', 'deployprobe', 'iconprobe',
                         'gamemode', 'ttsurvey', 'ccprobe', 'relayprobe', 'markerprobe')) {
            $pred += "name LIKE '$p%'"
        }
        $pred += ('name IN (' + ((@('teastznwt', 'hub', 'where') | ForEach-Object { "'$_'" }) -join ',') + ')')
        $pattern = $pred -join ' OR '
        $keepSql = ($Keep | ForEach-Object { "'" + ($_ -replace "'", "''") + "'" }) -join ','
    }

    [void](Run "CREATE TABLE #del_players (player_id varchar(32) NOT NULL PRIMARY KEY);")
    [void](Run "INSERT INTO #del_players (player_id) SELECT player_id FROM dbo.players WHERE name NOT IN ($keepSql) AND ($pattern);")
    [void](Run "CREATE TABLE #del_worlds (realm_key nvarchar(256) NOT NULL PRIMARY KEY);")
    if ($Account) {
        # Single-account mode touches that account's own home only.
        [void](Run "INSERT INTO #del_worlds (realm_key) SELECT realm_key FROM dbo.worlds WHERE kind = 'home' AND owner IN (SELECT player_id FROM #del_players);")
    } else {
        [void](Run "INSERT INTO #del_worlds (realm_key) SELECT realm_key FROM dbo.worlds WHERE kind = 'home' AND (owner IS NULL OR owner NOT IN (SELECT player_id FROM dbo.players WHERE player_id NOT IN (SELECT player_id FROM #del_players)));")
    }

    $total = Scalar 'SELECT COUNT(*) FROM dbo.players'
    $del = Scalar 'SELECT COUNT(*) FROM #del_players'
    $homes = Scalar 'SELECT COUNT(*) FROM #del_worlds'
    $homesOwned = Scalar 'SELECT COUNT(*) FROM dbo.worlds w JOIN #del_worlds d ON d.realm_key = w.realm_key WHERE w.owner IN (SELECT player_id FROM #del_players)'
    $children = @(
        @('world_edits', 'world edits'), @('world_chests', 'chests'), @('world_signs', 'signs'), @('world_props', 'realm props'),
        @('world_portals', 'portals'), @('world_ground', 'ground items'), @('world_vehicles', 'vehicles'),
        @('world_spawns', 'spawns'), @('world_player_heads', 'player heads'))
    $childCounts = @()
    foreach ($c in $children) {
        $childCounts += $c[1] + ' ' + (Scalar "SELECT COUNT(*) FROM dbo.$($c[0]) WHERE realm_key IN (SELECT realm_key FROM #del_worlds)")
    }
    $leaderboard = Scalar 'SELECT COUNT(*) FROM dbo.leaderboard WHERE player_id IN (SELECT player_id FROM #del_players)'
    $progress = Scalar 'SELECT COUNT(*) FROM dbo.player_progress WHERE player_id IN (SELECT player_id FROM #del_players)'
    $kv = Scalar "SELECT COUNT(*) FROM dbo.kv_store WHERE k IN (SELECT 'worldedit:clipboard:' + player_id FROM #del_players UNION SELECT 'progress:creative:' + player_id FROM #del_players)"

    $mode = if ($Account) { "account '$Account'" } else { 'test-data patterns' }
    "database $Database ; mode: $mode ; " + $(if ($Apply) { 'APPLY' } else { 'dry run' })
    "accounts: $total total, $del would be removed, $($total - $del) kept"
    if (-not $Account) {
        '--- kept accounts:'
        foreach ($row in (Table "SELECT name, CONVERT(varchar(10), first_seen, 120), CONVERT(varchar(10), last_seen, 120) FROM dbo.players WHERE player_id NOT IN (SELECT player_id FROM #del_players) ORDER BY first_seen")) {
            '  {0,-24} first {1}  last {2}' -f $row[0], $row[1], $row[2]
        }
        '--- accounts to remove, by name prefix (top 25):'
        foreach ($row in (Table "SELECT TOP 25 LEFT(name, CASE WHEN LEN(name) > 6 THEN 6 ELSE LEN(name) END), COUNT(*), MIN(name) FROM dbo.players WHERE player_id IN (SELECT player_id FROM #del_players) GROUP BY LEFT(name, CASE WHEN LEN(name) > 6 THEN 6 ELSE LEN(name) END) ORDER BY COUNT(*) DESC")) {
            '  {0,6}  {1,-8} e.g. {2}' -f $row[1], $row[0], $row[2]
        }
    } else {
        foreach ($row in (Table "SELECT name, CONVERT(varchar(10), first_seen, 120), CONVERT(varchar(10), last_seen, 120) FROM dbo.players WHERE player_id IN (SELECT player_id FROM #del_players)")) {
            '  would remove: {0}  first {1}  last {2}' -f $row[0], $row[1], $row[2]
        }
    }
    "home worlds: $homes ($homesOwned owned by removed accounts, $($homes - $homesOwned) orphans) ; with them: " + ($childCounts -join ', ')
    "leaderboard rows: $leaderboard ; progress rows: $progress ; clipboard/creative kv rows: $kv"
    if ($BlocksMined -ge 0) { "block-break counter would be set to $BlocksMined (now " + (Scalar "SELECT v FROM dbo.kv_store WHERE k = 'server_status.blocks_mined'") + ')' }

    if (-not $Apply) { $tx.Rollback(); 'nothing changed (dry run)'; exit 0 }

    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $backs = @(
        @('players', 'p', 'JOIN #del_players d ON d.player_id = p.player_id'),
        @('player_progress', 'p', 'JOIN #del_players d ON d.player_id = p.player_id'),
        @('player_works', 'p', 'JOIN #del_players d ON d.player_id = p.player_id'),
        @('leaderboard', 'p', 'JOIN #del_players d ON d.player_id = p.player_id'),
        @('friend_invites', 'p', 'WHERE p.requester IN (SELECT player_id FROM #del_players) OR p.target IN (SELECT player_id FROM #del_players)'),
        @('friendships', 'p', 'WHERE p.low IN (SELECT player_id FROM #del_players) OR p.high IN (SELECT player_id FROM #del_players)'),
        @('auction_lots', 'p', 'JOIN #del_players d ON d.player_id = p.seller_id'),
        @('auction_receipts', 'p', 'JOIN #del_players d ON d.player_id = p.owner_id'),
        @('worlds', 'p', 'JOIN #del_worlds d ON d.realm_key = p.realm_key'))
    foreach ($c in $children) { $backs += , @($c[0], 'p', 'JOIN #del_worlds d ON d.realm_key = p.realm_key') }
    foreach ($b in $backs) {
        [void](Run "SELECT p.* INTO [dbo].[zz_backup_$($b[0])_$stamp] FROM [dbo].$($b[0]) p $($b[2]);")
    }
    "backup tables written: zz_backup_*_$stamp"

    # Deleting the world rows cascades to the world_* tables.
    [void](Run 'DELETE w FROM dbo.worlds w JOIN #del_worlds d ON d.realm_key = w.realm_key;')
    [void](Run 'DELETE FROM dbo.leaderboard WHERE player_id IN (SELECT player_id FROM #del_players);')
    [void](Run 'DELETE FROM dbo.friend_invites WHERE requester IN (SELECT player_id FROM #del_players) OR target IN (SELECT player_id FROM #del_players);')
    [void](Run 'DELETE FROM dbo.friendships WHERE low IN (SELECT player_id FROM #del_players) OR high IN (SELECT player_id FROM #del_players);')
    [void](Run 'DELETE FROM dbo.auction_lots WHERE seller_id IN (SELECT player_id FROM #del_players);')
    [void](Run 'DELETE FROM dbo.auction_receipts WHERE owner_id IN (SELECT player_id FROM #del_players);')
    # Deleting the players cascades to player_progress and player_works.
    [void](Run 'DELETE FROM dbo.players WHERE player_id IN (SELECT player_id FROM #del_players);')
    [void](Run "DELETE FROM dbo.kv_store WHERE k IN (SELECT 'worldedit:clipboard:' + player_id FROM #del_players UNION SELECT 'progress:creative:' + player_id FROM #del_players);")
    if ($BlocksMined -ge 0) {
        [void](Run "IF NOT EXISTS (SELECT 1 FROM dbo.kv_store WHERE k = 'server_status.blocks_mined') INSERT INTO dbo.kv_store(k, v) VALUES ('server_status.blocks_mined', '$BlocksMined'); ELSE UPDATE dbo.kv_store SET v = '$BlocksMined', updated_at = sysutcdatetime() WHERE k = 'server_status.blocks_mined';")
    }
    $tx.Commit()
    'removed ' + $del + ' account(s), ' + $homes + ' home world(s)'
    'accounts now: ' + (Scalar 'SELECT COUNT(*) FROM dbo.players') + ' ; homes: ' + (Scalar "SELECT COUNT(*) FROM dbo.worlds WHERE kind = 'home'") + ' ; worlds: ' + (Scalar 'SELECT COUNT(*) FROM dbo.worlds')
    if ($BlocksMined -ge 0) { 'block-break counter: ' + (Scalar "SELECT v FROM dbo.kv_store WHERE k = 'server_status.blocks_mined'") }
} catch {
    try { $tx.Rollback() } catch { }
    'FAILED (nothing changed): ' + $_.Exception.Message
    exit 1
} finally {
    $conn.Close()
}

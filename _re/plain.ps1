$out = "C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\plain.log"
$l = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 28443)
$l.Start()
"listening" | Set-Content $out
$deadline = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $deadline) {
    if (-not $l.Pending()) { Start-Sleep -Milliseconds 100; continue }
    $c = $l.AcceptTcpClient()
    $s = $c.GetStream(); $s.ReadTimeout = 4000
    $buf = [byte[]]::new(8192)
    try {
        $n = $s.Read($buf, 0, $buf.Length)
        $hex = ($buf[0..([Math]::Max(0,$n-1))] | ForEach-Object { $_.ToString('x2') }) -join ' '
        $asc = -join ($buf[0..([Math]::Max(0,$n-1))] | ForEach-Object { if ($_ -ge 32 -and $_ -lt 127) { [char]$_ } else { '.' } })
        "recv $n`nhex $hex`nascii $asc" | Add-Content $out
    } catch { "err $($_.Exception.Message)" | Add-Content $out }
    $c.Close()
}
$l.Stop()
"done" | Add-Content $out

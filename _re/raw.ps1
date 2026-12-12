$out = "C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\raw.log"
$l = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 28080)
$l.Start()
"listening" | Set-Content $out
$deadline = (Get-Date).AddSeconds(45)
while ((Get-Date) -lt $deadline) {
    if (-not $l.Pending()) { Start-Sleep -Milliseconds 150; continue }
    $c = $l.AcceptTcpClient()
    "accepted $($c.Client.RemoteEndPoint)" | Add-Content $out
    $s = $c.GetStream(); $s.ReadTimeout = 8000
    $buf = [byte[]]::new(4096)
    try { $n = $s.Read($buf, 0, $buf.Length); "read $n" | Add-Content $out; "hex " + (($buf[0..([Math]::Max(0,$n-1))] | ForEach-Object { $_.ToString('x2') }) -join ' ') | Add-Content $out }
    catch { "err $($_.Exception.Message)" | Add-Content $out }
    Start-Sleep -Seconds 3
    $c.Close()
}
$l.Stop()
"done" | Add-Content $out

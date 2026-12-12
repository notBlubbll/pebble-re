$ErrorActionPreference = "Stop"
$out = "C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\capture.bin"
$log = "C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\capture.log"
$listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 28080)
$listener.Start()
"listening $($listener.LocalEndpoint)" | Set-Content $log
$deadline = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $deadline) {
    if (-not $listener.Pending()) { Start-Sleep -Milliseconds 200; continue }
    $c = $listener.AcceptTcpClient()
    "accepted from $($c.Client.RemoteEndPoint)" | Add-Content $log
    $s = $c.GetStream()
    $s.ReadTimeout = 20000
    $ms = [System.IO.MemoryStream]::new()
    $buf = [byte[]]::new(65536)
    try {
        while ($true) {
            $n = $s.Read($buf, 0, $buf.Length)
            if ($n -le 0) { break }
            $ms.Write($buf, 0, $n)
            "chunk $n total $($ms.Length)" | Add-Content $log
            if ($ms.Length -ge 65536) { break }
        }
    } catch { "read end: $($_.Exception.Message)" | Add-Content $log }
    [System.IO.File]::WriteAllBytes($out, $ms.ToArray())
    $c.Close()
    break
}
$listener.Stop()
"done" | Add-Content $log

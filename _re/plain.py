import socket, time, datetime

LOG = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\plain.log"
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", 28443))
srv.listen(16)
srv.settimeout(1.0)
open(LOG, "w").close()

def log(m):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%H:%M:%S} {m}\n")

log("listening")
end = time.time() + 45
while time.time() < end:
    try:
        c, a = srv.accept()
    except socket.timeout:
        continue
    c.settimeout(3)
    try:
        data = c.recv(8192)
        log(f"recv {len(data)} {data[:200]!r}")
    except Exception as e:
        log(f"err {e!r}")
    c.close()
log("done")

import socket, ssl, time, datetime

LOG = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\tls\log.txt"
CERT = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\tls\srv.crt"
KEY = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\tls\srv.key"

ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain(CERT, KEY)
ctx.set_ciphers("DEFAULT@SECLEVEL=1")

srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", 28443))
srv.listen(4)
srv.settimeout(1.0)

def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%H:%M:%S} {msg}\n")

open(LOG, "w").close()
log("listening 127.0.0.1:28443")

deadline = time.time() + 90
while time.time() < deadline:
    try:
        raw, addr = srv.accept()
    except socket.timeout:
        continue
    log(f"tcp accept {addr}")
    raw.settimeout(8)
    try:
        tls = ctx.wrap_socket(raw, server_side=True)
        log(f"tls ok {tls.version()} {tls.cipher()}")
        tls.settimeout(10)
        try:
            data = tls.recv(65536)
            log(f"recv {len(data)}: {data[:400]!r}")
            tls.settimeout(3)
            try:
                more = tls.recv(65536)
                if more:
                    log(f"recv2 {len(more)}: {more[:400]!r}")
            except Exception:
                pass
        except Exception as e:
            log(f"recv error {e!r}")
        tls.close()
    except Exception as e:
        log(f"tls error {e!r}")
        try:
            raw.close()
        except Exception:
            pass
log("done")

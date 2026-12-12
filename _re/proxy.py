import socket, ssl, struct, threading, time, datetime

LOG = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\proxy.log"
LISTEN = ("127.0.0.1", 28443)
UPSTREAM = ("pebbleworlds.com", 28443)

def log(m):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%H:%M:%S.%f}"[:-3] + f" {m}\n")

def pump(src, dst, tag, label):
    buf = b""
    try:
        while True:
            d = src.recv(65536)
            if not d:
                break
            dst.sendall(d)
            buf += d
            while len(buf) >= 4:
                n = struct.unpack(">I", buf[:4])[0]
                if len(buf) < 4 + n:
                    break
                body = buf[4:4 + n]
                buf = buf[4 + n:]
                log(f"{tag} {label} frame {n}: {body[:600]!r}")
    except Exception as e:
        log(f"{tag} pump end {e!r}")
    finally:
        try: dst.shutdown(socket.SHUT_WR)
        except Exception: pass

def handle(c):
    log(f"accept {c.getpeername()}")
    ctx = ssl.create_default_context()
    up = socket.create_connection(UPSTREAM, timeout=10)
    up = ctx.wrap_socket(up, server_hostname=UPSTREAM[0])
    log(f"upstream tls {up.version()} {up.cipher()[0]}")
    t1 = threading.Thread(target=pump, args=(c, up, "C>S", "json"), daemon=True)
    t2 = threading.Thread(target=pump, args=(up, c, "S>C", "json"), daemon=True)
    t1.start(); t2.start(); t1.join(); t2.join()
    c.close(); up.close()

open(LOG, "w").close()
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(LISTEN); srv.listen(8); srv.settimeout(1.0)
log("listening")
end = time.time() + 70
while time.time() < end:
    try:
        c, a = srv.accept()
    except socket.timeout:
        continue
    threading.Thread(target=handle, args=(c,), daemon=True).start()
log("done")

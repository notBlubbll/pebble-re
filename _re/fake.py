import socket, json, struct, time, datetime, sys

LOG = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\fake.log"
PORT = 28443

def log(m):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%H:%M:%S} {m}\n")

def send(sock, obj):
    body = json.dumps(obj, separators=(",", ":")).encode()
    sock.sendall(struct.pack(">I", len(body)) + body)
    log(f"-> {body[:300]!r}")

srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", PORT))
srv.listen(16)
srv.settimeout(1.0)
open(LOG, "w").close()
log("listening")

REPLY = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {"type": "welcome"}

end = time.time() + 45
while time.time() < end:
    try:
        c, a = srv.accept()
    except socket.timeout:
        continue
    c.settimeout(6)
    log(f"accept {a}")
    buf = b""
    replied = False
    try:
        while True:
            chunk = c.recv(4096)
            if not chunk:
                log("eof")
                break
            buf += chunk
            while len(buf) >= 4:
                n = struct.unpack(">I", buf[:4])[0]
                if len(buf) < 4 + n:
                    break
                body = buf[4:4 + n]
                buf = buf[4 + n:]
                log(f"<- {body[:400]!r}")
                if not replied:
                    send(c, REPLY)
                    replied = True
    except Exception as e:
        log(f"err {e!r}")
    c.close()
log("done")

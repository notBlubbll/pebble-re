"""Mini server that captures the client's published head look.

Run: python _re/look_server.py [port]
Writes every received frame to _re/look_server.log and the published look to
_re/look_result.json. Exits after the look is received (or 120 s).
"""
import json
import os
import socket
import struct
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 28445
LOG = os.path.join(ROOT, '_re', 'look_server.log')
RESULT = os.path.join(ROOT, '_re', 'look_result.json')
SELF = 'b1fa4218b9051db29b355a396563d9bd'


def log(msg):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(f'{time.strftime("%H:%M:%S")} {msg}\n')


def send(sock, obj):
    body = json.dumps(obj, separators=(',', ':')).encode()
    sock.sendall(struct.pack('>I', len(body)) + body)


def recv_frames(sock):
    buf = b''
    while True:
        d = sock.recv(65536)
        if not d:
            return
        buf += d
        while len(buf) >= 4:
            n = struct.unpack('>I', buf[:4])[0]
            if len(buf) < 4 + n:
                break
            body = buf[4:4 + n]
            buf = buf[4 + n:]
            yield json.loads(body)


def handle(c):
    realm = {'kind': 'home', 'owner': SELF}
    try:
        c.settimeout(130)
        for msg in recv_frames(c):
            t = msg.get('type')
            log(f'C>S {t} {json.dumps(msg)[:200]}')
            if t == 'hello':
                send(c, {'type': 'welcome', 'version': 4,
                         'player': {'id': SELF, 'name': msg.get('name') or 'Probe', 'realm': {'kind': 'hall'}},
                         'reconnect': 'ab' * 32, 'home_seed': 10090746429497901987,
                         'home_terrain': 8, 'mirror': False})
                send(c, {'type': 'friends', 'players': []})
                send(c, {'type': 'roster', 'players': [
                    {'id': SELF, 'name': 'Probe', 'realm': realm},
                    {'id': 'a203d4c703e646001c05cfbd478b859a', 'name': 'Fake', 'realm': realm}]})
                send(c, {'type': 'poses', 'players': []})
                send(c, {'type': 'name_styles', 'players': []})
                send(c, {'type': 'wearing', 'players': []})
                send(c, {'type': 'outfits', 'players': []})
                send(c, {'type': 'operator', 'op': True})
            elif t == 'join':
                send(c, {'type': 'joined', 'realm': realm, 'seed': 10090746429497901987,
                         'terrain': 8, 'revision': 1, 'editable': True})
                for _ in range(4):
                    send(c, {'type': 'outfits', 'players': [
                        {'id': 'a203d4c703e646001c05cfbd478b859a',
                         'outfit': {'armor': [{'id': 559}, {}, {}, {}], 'look': 218212160}}]})
                    time.sleep(0.5)
            elif t == 'publish_head_look':
                json.dump({'look': msg.get('look')}, open(RESULT, 'w'))
                log(f'GOT LOOK {msg.get("look")}')
                return
            elif t == 'ping':
                send(c, {'type': 'pong', 'nonce': msg.get('nonce')})
            elif t == 'get_player_head_look':
                send(c, {'type': 'player_head_look', 'owner': msg.get('owner'), 'look': None})
    except Exception as e:
        log(f'err {e!r}')
    finally:
        c.close()


def main():
    open(LOG, 'w').close()
    try:
        os.remove(RESULT)
    except OSError:
        pass
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(('127.0.0.1', PORT))
    srv.listen(2)
    srv.settimeout(120)
    log(f'listening {PORT}')
    try:
        c, a = srv.accept()
        log(f'accept {a}')
        handle(c)
    except socket.timeout:
        log('timeout')
    finally:
        srv.close()


if __name__ == '__main__':
    main()

"""Probe the packed `look` value for a given character appearance.

Runs the client against a local mini-server that sends another player's outfit,
which makes the client publish its own head look. Records the look.

Usage:
  python _re/look_probe.py '{"eye_shape":1,...}'     # one run
  python _re/look_probe.py --sweep                   # baseline + one field at a time

Writes _re/look_probe_results.json incrementally, restores settings.json at exit.
"""
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS = os.path.join(os.environ['APPDATA'], 'Pebble', 'settings.json')
BACKUP = os.path.join(ROOT, '_re', 'settings.backup.json')
EXE = os.environ.get('PEBBLE_EXE') or os.path.join(ROOT, 'Pebble.exe')
RESULTS = os.path.join(ROOT, '_re', 'look_probe_results.json')
PORT = 28445

FIELDS = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth left_handed beard".split()

received = []
look_holder = {}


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


def serve_once(ready, stop):
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(('127.0.0.1', PORT))
    srv.listen(2)
    srv.settimeout(1)
    ready.set()
    try:
        while not stop.is_set():
            try:
                c, _ = srv.accept()
            except socket.timeout:
                continue
            handle(c, stop)
    finally:
        srv.close()


def handle(c, stop):
    state = {'id': 'b1fa4218b9051db29b355a396563d9bd', 'name': 'Probe'}
    look_holder['connected'] = True
    try:
        c.settimeout(120)
        for msg in recv_frames(c):
            t = msg.get('type')
            received.append(t)
            realm = {'kind': 'home', 'owner': state['id']}
            if t == 'hello':
                state['name'] = msg.get('name') or 'Probe'
                send(c, {'type': 'welcome', 'version': 4,
                         'player': {'id': state['id'], 'name': state['name'], 'realm': {'kind': 'hall'}},
                         'reconnect': 'ab' * 32, 'home_seed': 10090746429497901987,
                         'home_terrain': 8, 'mirror': False})
                send(c, {'type': 'friends', 'players': []})
                send(c, {'type': 'roster', 'players': [
                    {'id': state['id'], 'name': state['name'], 'realm': realm},
                    {'id': 'a203d4c703e646001c05cfbd478b859a', 'name': 'Fake', 'realm': realm}]})
                send(c, {'type': 'poses', 'players': []})
                send(c, {'type': 'name_styles', 'players': []})
                send(c, {'type': 'wearing', 'players': []})
                send(c, {'type': 'outfits', 'players': []})
                send(c, {'type': 'operator', 'op': True})
            elif t == 'join':
                send(c, {'type': 'joined', 'realm': realm, 'seed': 10090746429497901987,
                         'terrain': 8, 'revision': 1, 'editable': True})
                send(c, {'type': 'operator', 'op': True})
                send(c, {'type': 'game_mode', 'mode': 'creative'})
                # trigger: another player's outfit carries a look
                for _ in range(3):
                    send(c, {'type': 'outfits', 'players': [
                        {'id': 'a203d4c703e646001c05cfbd478b859a',
                         'outfit': {'armor': [{'id': 559}, {}, {}, {}], 'look': 218212160}}]})
                    time.sleep(0.5)
            elif t == 'publish_head_look':
                look_holder['look'] = msg.get('look')
                stop.set()
                return
            elif t == 'ping':
                send(c, {'type': 'pong', 'nonce': msg.get('nonce')})
            elif t == 'get_player_head_look':
                send(c, {'type': 'player_head_look', 'owner': msg.get('owner'), 'look': None})
    except Exception as e:
        look_holder.setdefault('error', repr(e))
    finally:
        c.close()


def run_once(character, timeout=90):
    print('run_once: writing settings', flush=True)
    with open(SETTINGS, encoding='utf-8') as f:
        full = json.load(f)
    full['character'] = character
    with open(SETTINGS, 'w', encoding='utf-8') as f:
        json.dump(full, f, indent=2)
    print('run_once: starting server', flush=True)
    ready = threading.Event()
    stop = threading.Event()
    th = threading.Thread(target=serve_once, args=(ready, stop), daemon=True)
    th.start()
    bound = ready.wait(5)
    env = dict(os.environ, PEBBLE_SERVER=f'127.0.0.1:{PORT}')
    proc = subprocess.Popen([EXE], cwd=ROOT, env=env)
    deadline = time.time() + timeout
    while time.time() < deadline and 'look' not in look_holder and 'error' not in look_holder:
        time.sleep(0.5)
    stop.set()
    code = proc.poll()
    proc.kill()
    try:
        proc.wait(20)
    except subprocess.TimeoutExpired:
        pass
    th.join(5)
    r = look_holder.copy()
    r['received'] = received[:40]
    r['exit_before_kill'] = code
    r['server_bound'] = bound
    r['server_alive'] = th.is_alive()
    return r


def load_results():
    try:
        return json.load(open(RESULTS, encoding='utf-8'))
    except Exception:
        return {}


def save_results(r):
    json.dump(r, open(RESULTS, 'w', encoding='utf-8'), indent=1)


def main():
    shutil.copyfile(SETTINGS, BACKUP)
    try:
        results = load_results()
        if sys.argv[1] == '--sweep':
            base = {f: 0 for f in FIELDS}
            jobs = [('baseline', dict(base))]
            for f in FIELDS:
                c = dict(base)
                c[f] = 1
                jobs.append((f + '=1', c))
            for label, ch in jobs:
                if label in results:
                    continue
                look_holder.clear()
                received.clear()
                r = run_once(ch)
                results[label] = {'character': ch, 'result': r}
                save_results(results)
                print(label, ch, '->', r, flush=True)
        else:
            if sys.argv[1].startswith('@'):
                ch = json.load(open(sys.argv[1][1:], encoding='utf-8'))
            else:
                ch = json.loads(sys.argv[1])
            look_holder.clear()
            received.clear()
            r = run_once(ch)
            print(json.dumps({'character': ch, 'result': r}))
    finally:
        shutil.copyfile(BACKUP, SETTINGS)


if __name__ == '__main__':
    main()

"""Dump every 2301/2801 row of the slash-prefix family for the report."""
import sys
sys.path.insert(0, r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble')
from mods.clientside.src import build_pbmod

EXE2801 = r'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe'
EXE2301 = r'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe'
src2301 = open(EXE2301, 'rb').read()
src2801 = open(EXE2801, 'rb').read()

fns = {
    'slash-prefix': lambda src, b: build_pbmod.slash_prefix(src, 'local', b),
    'chat-channels': lambda src, b: build_pbmod.chat_channels(src, b),
    'pose-motion': lambda src, b: build_pbmod.pose_motion(src, b),
}
for name, fn in fns.items():
    m2301 = fn(src2301, '2301')
    m2801 = fn(src2801, '2801')
    old = {p['name']: p for p in m2301['patches']}
    print('##', name, '2301:', len(m2301['patches']), '2801:', len(m2801['patches']))
    for p in m2801['patches']:
        o = old.get(p['name'])
        def loc(q):
            if q is None:
                return '-'
            return ('VA %#x' % q['va']) if 'va' in q else ('off %#x' % q['offset'])
        print('  %-30s | 2301 %-20s | 2801 %-20s | orig=%s | len=%#x%s' % (
            p['name'], loc(o), loc(p), p['original'][:16].hex(),
            len(p['original']), ' MAPPED' if p.get('mapped') else ''))

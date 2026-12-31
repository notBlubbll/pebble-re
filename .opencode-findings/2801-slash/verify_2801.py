"""Verify every 2801 slash-prefix / chat-channels / pose-motion row against the 2801 exe."""
import sys
sys.path.insert(0, r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble')
import pefile
from mods.clientside.src import (build_pbmod, chat_channels_1207, pose_motion_1207,
                                   slash_prefix_1207, native_mods)

EXE = r'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe'
src = open(EXE, 'rb').read()
pe = pefile.PE(data=src, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
fail = 0


def check_patches(mod, patches):
    global fail
    for p in patches:
        name = p['name']
        if 'offset' in p:
            off = p['offset']
            va = base + pe.get_rva_from_offset(off)
        else:
            va = p['va']
            off = pe.get_offset_from_rva(va - base)
        orig = p['original']
        got = src[off:off + len(orig)]
        mapped = p.get('mapped', False)
        ok = got == orig
        note = ''
        if not ok and mapped:
            # mapped tail: the file portion may be zero while the VA lies past the raw end
            note = 'MAPPED (file bytes differ; memory-mode patch)'
        status = 'OK' if ok else ('MAPPED-DIFF' if mapped else 'MISMATCH')
        if not ok and not mapped:
            fail += 1
        print('%-22s %-32s va=%#012x len=0x%x %-12s orig=%s got=%s %s' % (
            mod, name, va, len(orig), status, orig[:16].hex(), got[:16].hex(), note))


for mod, fn in (('slash-prefix', lambda: build_pbmod.slash_prefix(src, 'local', '2801')),
                 ('chat-channels', lambda: build_pbmod.chat_channels(src, '2801')),
                 ('pose-motion', lambda: build_pbmod.pose_motion(src, '2801'))):
    built = fn()
    print('== %s: %d patches, sha %s' % (mod, len(built['patches']), built['target_sha256']))
    assert built['target_sha256'] == __import__('hashlib').sha256(src).hexdigest()
    check_patches(mod, built['patches'])
print('mismatches:', fail)

# Native manifest 2801
man = native_mods.load_manifest(build='2801')
for hook in man['hooks']:
    if hook.get('mod') != 'slash-prefix':
        continue
    va = int(hook['hook_va'], 16)
    orig = bytes.fromhex(hook['original'])
    off = pe.get_offset_from_rva(va - base)
    got = src[off:off + len(orig)]
    print('native %-24s hook=%#x orig=%s got=%s %s resume=%s skip=%s' % (
        hook['id'], va, orig.hex(), got.hex(),
        'OK' if got == orig else 'MISMATCH',
        hook.get('resume_va'), hook.get('skip_va')))
    if got != orig:
        fail += 1
    assert int(hook['resume_va'], 16) == va + len(orig)
# compile-time targets
H = slash_prefix_1207._H2801
for key in ('TRIM', 'PRINTER', 'MODE_APPLY', 'DISPATCHER', 'EPILOGUE', 'CLEARCHAT_STR', 'CHAIN'):
    va = H[key]
    off = pe.get_offset_from_rva(va - base)
    print('target %-14s %#x bytes=%s' % (key, va, src[off:off + 12].hex()))
# PE header rows
from unicorn import Uc  # noqa
print('=== dry-run style summary')
print('xdata VS bytes', bytes(pe.get_data(0x230, 4)).hex())
print('idata VS bytes', bytes(pe.get_data(0x280, 4)).hex())
print('rsrc  VS bytes', bytes(pe.get_data(0x2d0, 4)).hex())
sys.exit(1 if fail else 0)

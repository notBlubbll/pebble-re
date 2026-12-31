"""Diagnose the 2801 launcher dry-run patches for slash-prefix / chat-channels / pose-motion."""
import sys
sys.path.insert(0, r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble')
import pefile
from mods.clientside.src import build_pbmod, pbmod

EXE = r'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe'
src = open(EXE, 'rb').read()
pe = pefile.PE(data=src, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase

mods = build_pbmod.default_mods(src, 'local', extra_mods=False, build='2801')
print('mods:', [m['name'] for m in mods])
for mod in mods:
    if mod['name'] not in ('slash-prefix', 'chat-channels', 'pose-motion'):
        continue
    print('==', mod['name'], len(mod['patches']))
    for p in mod['patches']:
        if 'offset' in p:
            off = p['offset']
            rva = pe.get_rva_from_offset(off)
            kind = 'offset'
            vt = False
        else:
            rva = p['va'] - base
            off, vt = pbmod._patch_offset(pe, base, rva)
            kind = 'va'
        if p.get('mapped'):
            # stock check: virtual_tail must be True (raw_end <= rva < aligned_end)
            ok = vt
            msg = 'MAPPED flag: pbmod virtual_tail=%s' % vt
            if not ok:
                # check what section bounds are
                for s in pe.sections:
                    start = s.VirtualAddress
                    raw_end = start + s.SizeOfRawData
                    if start <= rva < start + s.SizeOfRawData + 0x1000:
                        msg += ' (section %s raw_end=%#x rva=%#x)' % (
                            s.Name.rstrip(b'\0').decode(), base + raw_end, p['va'])
        else:
            got = src[off:off + len(p['original'])]
            ok = got == p['original']
            msg = 'bytes ' + ('OK' if ok else 'MISMATCH got=%s' % got[:12].hex())
        print('  %-28s %-6s %#012x %-6s %s' % (
            p['name'], kind, base + rva, 'OK' if ok else 'FAIL', msg))

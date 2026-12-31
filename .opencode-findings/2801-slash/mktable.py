"""Generate the 2801 slash-family pin table rows (markdown)."""
import json
import struct
import sys
sys.path.insert(0, r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble')
import pefile
from mods.clientside.src import build_pbmod

EXE2801 = r'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe'
EXE2301 = r'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe'
src2301 = open(EXE2301, 'rb').read()
src2801 = open(EXE2801, 'rb').read()
pe2301 = pefile.PE(data=src2301, fast_load=True)
pe2801 = pefile.PE(data=src2801, fast_load=True)
base = 0x140000000


def pdata_ranges(pe, data):
    pd = next(s for s in pe.sections if s.Name.rstrip(b'\0') == b'.pdata')
    raw = data[pd.PointerToRawData:pd.PointerToRawData + pd.SizeOfRawData]
    return [(base + b, base + e) for b, e, u in (
        struct.unpack_from('<III', raw, i)
        for i in range(0, len(raw) - 12, 12))]


ranges2801 = pdata_ranges(pe2801, src2801)


def fn_label(va):
    for b, e in ranges2801:
        if b <= va < e:
            return '`%#x`..`%#x`' % (b, e)
    return 'no .pdata function (cave)'


status = {}
for line in open('docs/builds/2801/drift.md', encoding='utf-8'):
    cells = [c.strip() for c in line.split('|')]
    if len(cells) > 7 and cells[1] in ('slash-prefix', 'chat-channels', 'pose-motion'):
        status[cells[2]] = cells[3]

fns = {
    'slash-prefix': lambda src, b: build_pbmod.slash_prefix(src, 'local', b),
    'chat-channels': lambda src, b: build_pbmod.chat_channels(src, b),
    'pose-motion': lambda src, b: build_pbmod.pose_motion(src, b),
}
lines = []
for name, fn in fns.items():
    m2301 = fn(src2301, '2301')
    m2801 = fn(src2801, '2801')
    old = {p['name']: p for p in m2301['patches']}
    for p in m2801['patches']:
        o = old[p['name']]
        va = p['va'] if 'va' in p else base + pe2801.get_rva_from_offset(p['offset'])
        ova = o['va'] if 'va' in o else base + pe2301.get_rva_from_offset(o['offset'])
        lines.append('| %s | %s | %#x | %s | %#x | `%s` | %s |' % (
            name, p['name'], ova, status.get(p['name'], '-'), va,
            p['original'].hex(), fn_label(va)))
open('.opencode-findings/2801-slash/table_rows.md', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
print('\n'.join(lines))

import sys
sys.path.insert(0, r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble')
from mods.clientside.src import slash_prefix_1207 as bridge
import capstone
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
H = bridge._H2801
for a, b in bridge._HELPER_2801_PIECES:
    for ins in md.disasm(b, a):
        if ins.mnemonic == 'call':
            print(hex(ins.address), ins.mnemonic, ins.op_str)
print('PRINTER', hex(H['PRINTER']))
print('labels', {k: hex(v) for k, v in bridge._HELPER_2801_OFFSETS.items()})

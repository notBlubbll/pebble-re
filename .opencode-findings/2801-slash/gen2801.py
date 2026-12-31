"""Generate the 2801 block of slash_prefix_1207.py from the 2301 block."""
import re

PATH = 'mods/clientside/src/slash_prefix_1207.py'
src = open(PATH, encoding='utf-8').read().split('\n')
start = next(i for i, l in enumerate(src) if l.startswith('_2301_SHA256 = '))
end = next(i for i, l in enumerate(src) if l.startswith('BUILDS = {'))
block = '\n'.join(src[start:end])

# Rename identifiers: 2301 -> 2801 (all module-level names use *_2301).
block = block.replace('_2301', '_2801')
block = block.replace('2301', '2801')
open('.opencode-findings/2801-slash/block_2801_raw.py', 'w', encoding='utf-8').write(block)
print(len(block.split('\n')), 'lines written')

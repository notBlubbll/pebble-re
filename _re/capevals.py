import re
import glob

capes = set()
for f in glob.glob('_re/captures/*.log') + glob.glob('_re/*.log'):
    t = open(f, encoding='utf-8', errors='replace').read()
    for m in re.finditer(r'"cape":"([a-z_]+)"', t):
        capes.add(m.group(1))
print('cape values:', sorted(capes))

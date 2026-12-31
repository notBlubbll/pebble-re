import subprocess, sys, os, json
ZW = r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\zword\zword-v0.2.5-x86_64-pc-windows-msvc\zword.exe'
EXES = {
    '2301': r'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe',
    '2801': r'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe',
}
STORES = {
    '2301': os.path.join(os.environ['LOCALAPPDATA'], r'Temp\opencode\zword\2301'),
    '2801': os.path.join(os.environ['LOCALAPPDATA'], r'Temp\opencode\zword\2801-styled'),
}
def decompile(build, va, name=None):
    exe = EXES[build]; store = STORES[build]
    out_dir = os.path.join('_re', 'decompiled', 'zword', build if build == '2801' else '2301')
    os.makedirs(out_dir, exist_ok=True)
    p = subprocess.run([ZW, 'decompile', exe, va, '--store', store, '--text'],
                        capture_output=True, text=True)
    if p.returncode != 0:
        print('FAILED', build, va, p.stdout[:500], p.stderr[:500]); return None
    if not name: name = va.replace('0x','')
    path = os.path.join(out_dir, name + '.c')
    open(path, 'w', encoding='utf-8', newline='\n').write(p.stdout)
    print(path, len(p.stdout.splitlines()), 'lines')
    return path
if __name__ == '__main__':
    decompile(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)

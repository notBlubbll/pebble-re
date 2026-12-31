"""Append SlashPrefix2801Tests to _re/test_slash_prefix_1207.py (from the 2301 class)."""
PATH = '_re/test_slash_prefix_1207.py'
with open(PATH, encoding='utf-8', newline='') as f:
    src = f.read()
assert 'class SlashPrefix2801Tests' not in src
start = src.index('class SlashPrefix2301Tests(unittest.TestCase):')
end = src.index('\r\nif __name__ == "__main__":')
cls = src[start:end].replace('\r\n', '\n')
cls = cls.replace('SlashPrefix2301Tests', 'SlashPrefix2801Tests')
cls = cls.replace('_H2301', '_H2801')
cls = cls.replace('_HELPER_2301', '_HELPER_2801')
cls = cls.replace('2301', '2801')

repl = {
    'self.assertLessEqual(len(bridge._make_route_stub_2801()), 0x12)':
        'self.assertLessEqual(len(bridge._make_route_stub_2801()), 0x13)\n'
        '        # The route stub ends where the helper stream\'s .xdata run starts.\n'
        '        self.assertEqual(h["ROUTE_STUB_ADDRESS"] + len(bridge._make_route_stub_2801()),\n'
        '                         h["HELPER_CAVES"][1][0])',
    'self.assertEqual(h["POSITION"], 0x19EF4)': 'self.assertEqual(h["POSITION"], 0x1BC50)    # 0x140105802 / 0x14008ca10',
    'self.assertEqual(h["PREVIOUS"], 0x19F00)': 'self.assertEqual(h["PREVIOUS"], 0x1BC5C)    # 0x140105802',
    'self.assertEqual(h["VELOCITY"], 0x19F0C)': 'self.assertEqual(h["VELOCITY"], 0x1BC68)     # 0x140105882 / 0x14008ce1d',
    'self.assertEqual(h["YAW"], 0x19F18)': 'self.assertEqual(h["YAW"], 0x1BC74)          # 0x14010560c / 0x1404afe01',
    'self.assertEqual(h["PITCH"], 0x19F1C)': 'self.assertEqual(h["PITCH"], 0x1BC78)        # 0x140105748',
    'self.assertEqual(h["SPAWN"], 0x19FFC)       # drive 0x14010f38d / 0x1402ab992':
        'self.assertEqual(h["SPAWN"], 0x1BD6C)       # 0x140075034 / 0x1405140e3',
    'self.assertEqual(h["SPAWN_Z"], 0x1A004)': 'self.assertEqual(h["SPAWN_Z"], 0x1BD74)     # 0x14007502c / 0x1405140d9',
    'self.assertEqual(h["RESPAWN"], 0x19E04)     # drive 0x14003f8ea':
        'self.assertEqual(h["RESPAWN"], 0x1BB1C)     # 0x14004b32a',
    'self.assertEqual(h["REALM"], 0xB510)         # 0x1400eedec':
        'self.assertEqual(h["REALM"], 0x40D0)         # 0x140127e57',
    'self.assertEqual(h["REALM_KEY_PTR"], 0xB520)  # 0x1400eee1b':
        'self.assertEqual(h["REALM_KEY_PTR"], 0x40E0)  # 0x140134339',
    'self.assertEqual(h["REALM_KEY_LEN"], 0xB528)  # 0x1400eee11':
        'self.assertEqual(h["REALM_KEY_LEN"], 0x40E8)  # 0x140134330\n'
        '        self.assertEqual(h["RESPAWN_Z"], 0x1BB24)   # 0x14004b332',
    'self.assertEqual(h["COINS"], 0x1958)         # 0x1400462d2':
        'self.assertEqual(h["COINS"], 0x19B50)        # coin add 0x1400533b0',
    'self.assertEqual(h["FLY_CAP"], 0x1A541)      # 0x140047de9':
        'self.assertEqual(h["FLY_CAP"], 0x1C299)      # 0x1401c1e51 / 0x140434600',
    'self.assertEqual(h["FLY_TOGGLE"], 0x19FAF)':
        'self.assertEqual(h["FLY_TOGGLE"], 0x1BD13)   # 0x1401058a5',
}
for a, b in repl.items():
    assert cls.count(a) == 1, a
    cls = cls.replace(a, b)

extra = '''

    def test_2801_route_stub_widens_to_dot_and_slash(self):
        """The chat-route stub accepts '.' and '/' (r12 is the text pointer on 2801)."""
        from unicorn.x86_const import UC_X86_REG_R12
        h = bridge._H2801
        for text, expect in ((b"/foo", h["ROUTE_COMMAND"]),
                              (b".foo", h["ROUTE_COMMAND"]),
                              (b"hello", h["ROUTE_CHAT"])):
            with self.subTest(text=text):
                machine = Uc(UC_ARCH_X86, UC_MODE_64)
                for address in {h["ROUTE_STUB_ADDRESS"] & ~0xFFF,
                                 h["ROUTE_COMMAND"] & ~0xFFF,
                                 h["ROUTE_CHAT"] & ~0xFFF,
                                 self.TEXT}:
                    machine.mem_map(address, 0x1000)
                machine.mem_write(h["ROUTE_STUB_ADDRESS"], bridge._make_route_stub_2801())
                machine.mem_write(self.TEXT, text + b"\\0")
                machine.reg_write(UC_X86_REG_R12, self.TEXT)
                ends = []

                def hook(uc, address, size, userdata):
                    if address in (h["ROUTE_COMMAND"], h["ROUTE_CHAT"]):
                        ends.append(address)
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, hook)
                machine.emu_start(h["ROUTE_STUB_ADDRESS"], 0, count=100)
                self.assertEqual(ends, [expect])
'''
cls = cls + extra
out = src[:end] + '\r\n\r\n' + cls.replace('\n', '\r\n') + src[end:]
with open(PATH, 'w', encoding='utf-8', newline='') as f:
    f.write(out)
print('appended', len(cls.split('\n')), 'lines')

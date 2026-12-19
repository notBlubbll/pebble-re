"""Tests of the bounded 1207 block constructor and synthetic lookup probe."""
import importlib.util
import os
from pathlib import Path
import unittest

from _re import item_catalog

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EXE = Path(os.environ.get('APPDATA', '')) / 'Pebble' / 'updates' / '2026121207' / 'Pebble' / 'Pebble.exe'
EXE = Path(os.environ.get('PEBBLE_1207_EXE', DEFAULT_EXE))
HAS_DEPS = bool(importlib.util.find_spec('capstone') and importlib.util.find_spec('unicorn'))


@unittest.skipUnless(HAS_DEPS, 'requires capstone and unicorn')
class BlockProbePinTests(unittest.TestCase):
    def test_empty_ranges_preserve_id_index_mapping(self):
        from _re import block_constructor_probe as probe
        table = [(121, 121, '', ''), (122, 122, '', ''),
                 (123, 275, '', ''), (124, 276, '', ''),
                 (125, 125, '', 'Oak Planks'), (126, 126, 'token', 'Named'),
                 (127, 127, '', '')]
        self.assertEqual(probe.table_markdown(table).splitlines()[2:], [
            '| 121-122 | 121-122 | *empty* | *empty* |',
            '| 123-124 | 275-276 | *empty* | *empty* |',
            '| 125 | 125 | *empty* | Oak Planks |',
            '| 126 | 126 | `token` | Named |',
            '| 127 | 127 | *empty* | *empty* |'])

    def test_refuses_wrong_build(self):
        from _re import block_constructor_probe as probe
        for fn, args in ((probe.constructor, (b'wrong',)),
                         (probe.lookup, (b'wrong', [0], 329, 323)),
                         (probe.special_definition_names, (b'wrong', [])),
                         (probe.fluid_query, (b'wrong', [53 << 6],))):
            with self.assertRaises(ValueError):
                fn(*args)

    def test_full_table_groups_only_compatible_consecutive_empty_or_fallback_rows(self):
        from _re import block_constructor_probe as probe
        all_data = tuple(range(64))
        groups = [[(all_data, 'index', 2, '', '')],
                  [(all_data, 'index', 3, '', '')],
                  [(all_data, 'index', 8, '', '')],
                  [(all_data, 'special', 0x123, '', '')],
                  [(all_data, 'fallback', probe.VECTOR, '', '')],
                  [(all_data, 'fallback', probe.VECTOR, '', '')],
                  [((0, 2, 3, 7), 'index', 12, 'test', 'Test | name'),
                   ((1,), 'index', 13, '', 'Label')]]
        self.assertEqual(probe.all_data_markdown(groups).splitlines()[2:], [
            '| 0-1 | 0-63 | 2-3 | *empty* | *empty* |',
            '| 2 | 0-63 | 8 | *empty* | *empty* |',
            '| 3 | 0-63 | special `0x123` | *unresolved* | *unresolved* |',
            '| 4-5 | 0-63 | *fallback* | *unresolved* | *unresolved* |',
            '| 6 | 0, 2-3, 7 | 12 | `test` | Test &#124; name |',
            '| 6 | 1 | 13 | *empty* | Label |'])


@unittest.skipUnless(HAS_DEPS and EXE.is_file(), 'requires capstone, unicorn and installed 1207 executable')
class BlockConstructorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from _re import block_constructor_probe as probe
        cls.probe = probe
        cls.data = EXE.read_bytes()
        if not item_catalog.check_build(cls.data):
            raise ValueError('installed 1207 executable does not match pinned SHA256')
        cls.rows, cls.counts, cls.writes, cls.late_base = probe.constructor(cls.data)
        cls.table = probe.zero_data_table(cls.data)
        cls.additional = probe.additional_names(cls.data)

    def test_constructor_prefix_and_known_names(self):
        self.assertEqual(len(self.rows), 329)
        self.assertEqual(self.late_base, 323)
        for index, token, label in ((0, 'air', 'Air'), (6, 'planks', 'Oak Planks'),
                                    (118, 'bed', 'Bed'), (256, 'red_torch', 'Red Torch'),
                                    (317, 'maple_planks', 'Maple Planks')):
            self.assertEqual(self.rows[index], (index, token, label))
        self.assertEqual(self.rows[11][1:], ('', ''))
        self.assertEqual(self.rows[103][1:], ('', 'Oak Planks'))
        self.assertEqual(self.rows[323:], [
            (323, 'spikes', 'Spikes'), (324, 'iron_bars', 'Iron Bars'),
            (325, 'chain', 'Chain'), (326, 'ladder', 'Rope'),
            (327, 'skull_post', 'Skull on a Stake'),
            (328, 'tnt_barrel', 'Explosive Barrel')])

    def test_actual_constructor_moves_earlier_entries(self):
        pcs = [pc for pc, _field, _size in self.writes[11]]
        self.assertIn(0x1410C2A39, pcs)
        self.assertIn(0x1410D391E, pcs)
        self.assertEqual(self.counts[0x140907F00], 1)
        self.assertEqual(self.counts[0x140393410], 1)
        self.assertEqual(self.counts[0x140D63470], 1)

    def test_volatile_register_sensitivity(self):
        rows, counts, _writes, late_base = self.probe.constructor(
            self.data, poison_volatile=True)
        self.assertEqual(rows, self.rows)
        self.assertEqual(counts, self.counts)
        self.assertEqual(late_base, self.late_base)

    def test_zero_data_not_always_same_registry_index(self):
        self.assertEqual(self.table[0], (0, 0, 'air', 'Air'))
        self.assertEqual(self.table[11], (11, 256, 'red_torch', 'Red Torch'))
        self.assertEqual(self.table[19], (19, 260, 'light_gray_pouch', 'Light Gray Pouch'))
        self.assertEqual(self.table[118], (118, 118, 'bed', 'Bed'))
        self.assertEqual(sum(bool(t and n) for _id, _index, t, n in self.table), 211)

    def test_data_variants_change_lookup(self):
        states = [6 << 6, (6 << 6) | 1, (6 << 6) | 2, (6 << 6) | 3,
                  (7 << 6) | 1, (18 << 6) | 4, (70 << 6) | 24,
                  (85 << 6) | 16, (118 << 6) | 4]
        self.assertEqual(self.probe.lookup(self.data, states, len(self.rows), self.late_base),
                         [('index', 6), ('index', 317), ('index', 318), ('index', 319),
                          ('index', 300), ('index', 260), ('special', 0x141E82EF0),
                          ('special', 0x141E82FB0), ('index', 118)])

    def test_special_names_assembled_and_copied_to_lookup_addresses(self):
        names = self.probe.special_definition_names(self.data, self.rows)
        self.assertEqual(names, {
            0x141E82EF0: ('flint_nodule', 'Loose Flint'),
            0x141E82F30: ('ground_stick', 'Fallen Sticks'),
            0x141E82F70: ('cauldron', 'Cauldron'),
            0x141E82FB0: ('snow_block', 'Snow Block'),
        })
        synthetic_rows = self.rows.copy()
        synthetic_rows[102] = (102, 'synthetic', 'Synthetic Name')
        altered = self.probe.special_definition_names(self.data, synthetic_rows)
        self.assertEqual(altered[0x141E82FB0], ('synthetic', 'Synthetic Name'))
        for address in (0x141E82EF0, 0x141E82F30, 0x141E82F70):
            self.assertEqual(altered[address], names[address])

    def test_all_fluid_data_values_select_the_same_named_definition(self):
        # This tests registry selection, not fluid rendering or behavior.
        for block_id, token in ((53, 'water'), (54, 'lava'), (175, 'icy_lava')):
            with self.subTest(block_id=block_id):
                states = [(block_id << 6) | data for data in range(64)]
                self.assertEqual(self.probe.lookup(self.data, states, len(self.rows), self.late_base),
                                 [('index', block_id)] * 64)
                self.assertEqual(self.rows[block_id][1], token)

    def test_liquid_query_clamps_water_and_lava_data(self):
        for block_id in (53, 54):
            with self.subTest(block_id=block_id):
                states = [(block_id << 6) | data for data in range(64)]
                self.assertEqual(self.probe.fluid_query(self.data, states),
                                 [(1, block_id, min(data, 8)) for data in range(64)])
        for bad in (-1, 65536, 175 << 6, 0):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.probe.fluid_query(self.data, [bad])

    def test_all_data_groups_reproduce_every_synthetic_lookup(self):
        groups = self.probe.all_data_groups(self.data)
        self.assertEqual(len(groups), 1024)
        results = self.probe.lookup(self.data, range(65536), len(self.rows), self.late_base)
        special_names = self.probe.special_definition_names(self.data, self.rows)
        counts = {'index': 0, 'special': 0, 'fallback': 0}
        for block_id, entries in enumerate(groups):
            seen = set()
            for metadata, kind, value, token, name in entries:
                self.assertTrue(metadata)
                for data in metadata:
                    self.assertNotIn(data, seen)
                    seen.add(data)
                    self.assertEqual(results[(block_id << 6) | data], (kind, value))
                    counts[kind] += 1
                if kind == 'index':
                    self.assertEqual((token, name), self.rows[value][1:])
                elif kind == 'special':
                    self.assertEqual((token, name), special_names[value])
                else:
                    self.assertEqual((token, name), ('', ''))
            self.assertEqual(seen, set(range(64)))
        self.assertEqual(counts, {'index': 21013, 'special': 43, 'fallback': 44480})
        self.assertEqual({value for entries in groups for _, kind, value, _, _ in entries
                          if kind == 'special'},
                         {0x141E82F70, 0x141E82EF0, 0x141E82F30, 0x141E82FB0})

    def test_document_full_table_matches_probe(self):
        text = (ROOT / 'docs' / 'blocks' / 'BLOCKS.md').read_text(encoding='utf8')
        generated = self.probe.all_data_markdown(self.probe.all_data_groups(self.data))
        self.assertIn('<!-- BEGIN ALL-DATA TABLE -->\n' + generated +
                      '\n<!-- END ALL-DATA TABLE -->', text)

    def test_cauldron_water_texture_generator_static_evidence(self):
        # The selector bytes are texture inputs, not water-block state IDs.
        import capstone
        base, sections = item_catalog.pe_sections(self.data)

        def at(va, size):
            offset = item_catalog.va_to_off(base, sections, va)
            return self.data[offset:offset + size]

        self.assertEqual(at(0x141F8BAF0, 16), bytes(range(16)))
        self.assertEqual(at(0x141F8BB00, 14), b'blocks/water_0')
        self.assertEqual(at(0x141F8BB0E, 23), b'\x16blocks/cauldron_water_')
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        loop = list(md.disasm(at(0x14095D3D0, 28), 0x14095D3D0))
        self.assertEqual([(i.mnemonic, i.op_str) for i in loop[:6]], [
            ('cmp', 'rbx, 0x10'), ('je', '0x14095d84f'),
            ('movzx', 'r14d, byte ptr [rsp + rbx + 0xe0]'),
            ('inc', 'rbx'), ('cmp', 'r14b, 2'), ('jb', '0x14095d3d0')])
        ins = next(md.disasm(at(0x14095D7A5, 5), 0x14095D7A5))
        self.assertEqual((ins.mnemonic, ins.op_str),
                         ('mov', 'byte ptr [rax + rdx + 3], 0xe1'))
        selector = next(md.disasm(at(0x1408CB218, 3), 0x1408CB218))
        self.assertEqual((selector.mnemonic, selector.op_str), ('cmp', 'dl, 1'))

    def test_later_variants_require_constructor_global(self):
        states = [(46 << 6) | d for d in (0, 4, 8, 12, 20, 24, 28)]
        self.assertEqual(self.probe.lookup(self.data, states, len(self.rows), self.late_base),
                         [('index', i) for i in (46, 323, 324, 325, 326, 327, 328)])
        self.assertEqual(self.probe.lookup(self.data, [states[1]], len(self.rows), 0),
                         [('index', 46)])
        self.assertEqual(self.probe.lookup(self.data, [1023 << 6], len(self.rows), self.late_base),
                         [('fallback', self.probe.VECTOR)])

    def test_additional_names_cover_all_named_records(self):
        self.assertEqual(len(self.additional), 35)
        self.assertIn((46, 4, 323, 'spikes', 'Spikes'), self.additional)
        self.assertIn((46, 28, 328, 'tnt_barrel', 'Explosive Barrel'), self.additional)
        zero_indices = {index for _id, index, token, name in self.table if token and name}
        additional_indices = {index for _id, _data, index, _token, _name in self.additional}
        named_indices = {index for index, token, name in self.rows if token and name}
        self.assertEqual(zero_indices | additional_indices, named_indices)

    def test_static_instruction_and_names(self):
        import capstone
        base, sections = item_catalog.pe_sections(self.data)

        def at(va, size):
            offset = item_catalog.va_to_off(base, sections, va)
            return self.data[offset:offset + size]

        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        ins = list(md.disasm(at(0x1403471BB, 8), 0x1403471BB))
        self.assertEqual([(i.mnemonic, i.op_str) for i in ins],
                         [('and', 'r9d, 0x3f'), ('shr', 'r10d, 6')])
        self.assertEqual(at(0x142206490, 6), b'airAir')
        self.assertEqual(at(0x142206531, 18), b'red_torchRed Torch')
        ins = next(md.disasm(at(0x1410D391E, 15), 0x1410D391E))
        self.assertEqual((ins.mnemonic, ins.op_str), ('mov', 'qword ptr [r12], 1'))
        ins = next(md.disasm(at(0x1410D4BD0, 7), 0x1410D4BD0))
        self.assertEqual((ins.mnemonic, ins.op_str),
                         ('mov', 'qword ptr [rip + 0x1604569], rbx'))

    def test_document_table_matches_probe(self):
        text = (ROOT / 'docs' / 'blocks' / 'BLOCKS.md').read_text(encoding='utf8')
        generated = self.probe.table_markdown(self.table)
        self.assertIn('<!-- BEGIN ZERO-DATA TABLE -->\n' + generated +
                      '\n<!-- END ZERO-DATA TABLE -->', text)
        generated = self.probe.additional_markdown(self.additional)
        self.assertIn('<!-- BEGIN ADDITIONAL-NAMES TABLE -->\n' + generated +
                      '\n<!-- END ADDITIONAL-NAMES TABLE -->', text)


if __name__ == '__main__':
    unittest.main()

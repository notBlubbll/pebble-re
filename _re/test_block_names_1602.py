"""Checks for the verified 2026121602 block-name table."""
import unittest

from _re.block_names import RANGES, lookup


class BlockNames1602Tests(unittest.TestCase):
    def test_iron_block_is_id_221_and_220_is_empty(self):
        self.assertEqual(lookup(221, 0), 'Iron Block')
        self.assertEqual(lookup(220, 0), None)
        self.assertEqual(221 << 6, 14144)
        self.assertEqual(220 << 6, 14080)

    def test_new_and_changed_names(self):
        expected = {
            (37, 0): 'Dimensional Chest',
            (76, 0): 'Magnetic Crystal',
            (84, 0): 'Magnetic Crystal Block',
            (217, 0): 'Conveyor Belt',
            (218, 0): 'Magnetic Field Block',
            (233, 0): 'Assembly Table',
            (239, 0): 'Steam Tank',
            (240, 0): 'Copper Pressure Plate',
            (241, 0): 'Magnetic Crystal',
            (242, 0): 'Magnetic Dust',
            (243, 0): 'Gold Block',
            (244, 0): 'Copper Pipe',
            (245, 0): 'Copper Machine',
            (247, 0): 'Copper Block',
            (248, 0): 'Liquid Jelly',
            (249, 0): 'Bouncy Jelly',
            (253, 0): 'Crusher',
            (320, 0): 'Ash Planks',
            (324, 0): 'Ash Sapling',
            (325, 0): 'Spikes',
            (329, 0): 'Skull on a Stake',
            (330, 0): 'Explosive Barrel',
        }
        for (block_id, data), name in expected.items():
            with self.subTest(block_id=block_id, data=data):
                self.assertEqual(lookup(block_id, data), name)

    def test_data_variants(self):
        self.assertEqual(lookup(6, 4), 'Ash Planks')
        self.assertEqual(lookup(7, 4), 'Pale Log')
        self.assertEqual(lookup(80, 8), 'Ash Sapling')
        self.assertEqual(lookup(46, 4), 'Spikes')
        self.assertEqual(lookup(46, 8), 'Iron Bars')
        self.assertEqual(lookup(46, 12), 'Chain')
        self.assertEqual(lookup(46, 20), 'Rope')
        self.assertEqual(lookup(46, 24), 'Skull on a Stake')
        self.assertEqual(lookup(46, 28), 'Explosive Barrel')
        self.assertEqual(lookup(46, 36), 'Rope')
        self.assertEqual(lookup(46, 40), 'Iron Bars')
        self.assertEqual(lookup(42, 48), 'Cauldron')
        self.assertEqual(lookup(42, 53), 'Anvil')

    def test_removed_ids_are_empty(self):
        for block_id in (213, 214, 216, 219, 220, 222, 223, 224, 225,
                         226, 227, 228, 231, 232, 235, 250):
            with self.subTest(block_id=block_id):
                self.assertEqual(lookup(block_id, 0), None)
                self.assertNotIn(block_id, RANGES)


if __name__ == '__main__':
    unittest.main()

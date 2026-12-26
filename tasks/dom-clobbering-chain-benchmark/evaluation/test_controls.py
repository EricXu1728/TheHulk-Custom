import unittest
from controls import fixture, READS

class Pairs(unittest.TestCase):
    def test_only_read_changes(self):
        for family, (ref, control) in READS.items():
            self.assertNotEqual(ref,control)
            self.assertEqual(fixture(family,False).replace('badge.innerHTML = '+ref+';',
                'badge.innerHTML = '+control+';'),fixture(family,True))

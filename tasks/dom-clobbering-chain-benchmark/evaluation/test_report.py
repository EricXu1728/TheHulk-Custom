import unittest
from report import compare

class Comparison(unittest.TestCase):
    def setUp(self):
        self.meta = dict(notebook='abc', rounds=2, node='v22')
        self.row = dict(source_sha256='a', normalized=b'b', status='observed', sinks='A')
        self.base = self.meta, {'D01': self.row}

    def change(self, **fields):
        return compare(self.base, (self.meta, {'D01': {**self.row, **fields}}))['D01']

    def test_same(self):
        self.assertEqual(self.change(), 'same observation')

    def test_lost(self):
        self.assertEqual(self.change(status='no_flow'), 'flow lost')

    def test_incomplete(self):
        self.assertEqual(self.change(status='inconclusive'), 'inconclusive')

    def test_sink(self):
        self.assertEqual(self.change(sinks='B'), 'sink reasons changed')

    def test_different_page(self):
        with self.assertRaises(ValueError):
            self.change(normalized=b'c')

    def test_settings(self):
        with self.assertRaises(ValueError):
            compare(self.base, (dict(self.meta, rounds=3), self.base[1]))

import tempfile
import unittest
from pathlib import Path
import benchmark_reviews as bench


class Benchmark(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'data'
        bench.generate(self.root)

    def test_frozen_inputs(self):
        for path in self.root.iterdir():
            self.assertEqual(path.read_bytes(),(Path(__file__).resolve().parent/'review-data'/path.name).read_bytes())

    def test_blind(self):
        before=bench.predict(self.root)
        (self.root/'labels.csv').rename(self.root/'held-back.csv')
        self.assertEqual(before,bench.predict(self.root))

    def test_corruption(self):
        path=self.root/'observations.json'
        path.write_text(path.read_text().replace('M0','M1',1))
        with self.assertRaises(ValueError):
            bench.predict(self.root)

    def test_duplicate(self):
        path=self.root/'a.csv'
        line=path.read_text().splitlines()[1]
        with path.open('a') as f:
            f.write(line+'\n')
        with self.assertRaises(ValueError):
            bench.predict(self.root)

    def test_scoring(self):
        stats=bench.run(self.root,self.root.parent/'out')
        self.assertEqual(stats['variant/clean']['scenario_matches'],60)
        self.assertEqual(stats['variant/shared_mislabel']['wrong_conclusive'],60)
        self.assertEqual(stats['overall']['review_rule_matches'],1548)
        self.assertEqual(stats['overall']['abstentions'],1263)

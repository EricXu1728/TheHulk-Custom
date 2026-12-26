import unittest
from stress import inventory, render, score, faults, classify, review


class Stress(unittest.TestCase):
    def test_design(self):
        cases=list(inventory())
        self.assertEqual(len({c['id'] for c in cases}),216)
        for c in cases:
            self.assertEqual(len(c['edges']),len(c['path'])-1)
            self.assertEqual(len(set(c['edges'])),4)
        self.assertNotIn('expected',render(cases))

    def test_partial(self):
        with self.assertRaises(ValueError):
            score(list(inventory()),[[],[],[]],None)

    def test_common_fault(self):
        t=dict(reads=['form'],base=dict(stages=['green'],executed=[0],saved=True,
               calls=['green'],before='green'),removals=[dict(stages=['blue'],executed=[],
               saved=True,calls=[],before='blue')])
        variants=dict(faults(t))
        self.assertEqual(len(variants),12)
        self.assertEqual(t['reads'],['form'])
        for fault,v in variants.items():
            pred=classify(v)
            self.assertEqual(review([t,t,v],[classify(t),classify(t),pred])[0],'inconclusive')
            self.assertEqual(review([v]*3,[pred]*3)[0],
                             'reached' if fault=='wrong_known_read' else 'inconclusive')

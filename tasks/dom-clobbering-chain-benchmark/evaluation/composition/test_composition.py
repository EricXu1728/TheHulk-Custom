import csv
import itertools
import unittest
from suite import HERE, KINDS, EDGES, inventory, check

class Composition(unittest.TestCase):
    def test_matrix(self):
        rows=list(inventory())
        self.assertEqual(len({c['id'] for c in rows}),444)
        pairs={(tuple(c['path']),c['edge']) for c in rows if len(c['path'])==2 and c['mode']=='linked'}
        self.assertEqual(pairs,set(itertools.product(itertools.product(KINDS,repeat=2),EDGES)))
        for _,group in itertools.groupby(rows,key=lambda c:c['group']):
            g=list(group)
            self.assertEqual([x['mode'] for x in g[:3]],['linked','guard','other'])
            self.assertEqual([x['cut'] for x in g[3:]],list(range(1,len(g[0]['path']))))

    def test_saved_evidence(self):
        with (HERE/'observations.csv').open() as stream:
            rows=list(csv.DictReader(stream))
        self.assertEqual(len(rows),1332)
        by_key={(r['id'],int(r['repetition'])):r for r in rows}
        for c in inventory():
            for rep in range(1,4):
                r=by_key[c['id'],rep]
                self.assertEqual((r['upstream'],r['saved'],r['status']),('green','True','pass'))
                self.assertEqual(int(r['calls']),int(c['expected']=='reached'))

    def test_unchanged_write_fails(self):
        c=list(inventory())[1]
        r=dict(executed=[0],stages=['green'],calls=['blue'],before='blue',saved=True,ablations=[])
        self.assertEqual(check(c,r),'sink mismatch')
        r.update(calls=[],stages=['blue'])
        self.assertEqual(check(c,r),'stage mismatch')

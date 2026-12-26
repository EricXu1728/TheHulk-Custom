import tempfile
import unittest
from pathlib import Path
import interactions as tool


class Review(unittest.TestCase):
    def setUp(self):
        self.obs=dict(status='recorded',records=[{},{}])
        self.a=dict(reviewer='A',record_index='0',relationship='joint',basis='observation',
                    control_basis='matched comparison',**dict.fromkeys(tool.FIELDS,'documented'))
        self.b=dict(self.a,reviewer='B')

    def result(self):
        return tool.assess(tool.GROUPS[-1],self.obs,self.a,self.b)[0]

    def test_distinct_outcomes(self):
        for label in ('joint','coexisting','interrupted'):
            self.a['relationship']=self.b['relationship']=label
            self.assertEqual(self.result(),label)

    def test_one_missing_mechanism(self):
        self.a['prototype_pollution']='unknown'
        self.assertEqual(self.result(),'inconclusive')
        self.assertEqual(tool.assess(tool.GROUPS[0],self.obs,self.a,self.b)[0],'joint')

    def test_bad_reviews(self):
        for changes in [dict(reviewer='a'),dict(record_index='1'),dict(record_index='-1'),
                        dict(relationship='coexisting'),dict(control_basis=''),dict(basis='')]:
            self.b=dict(self.a,reviewer='B')
            self.b.update(changes)
            self.assertEqual(self.result(),'inconclusive')

    def test_quiet(self):
        self.obs['status']='no_record'
        self.assertEqual(self.result(),'inconclusive')

    def test_snapshot(self):
        rows=list(tool.inventory())
        self.assertEqual(len(rows),40)
        for row,obs in rows:
            self.assertEqual(tool.assess(row['scope'],obs,None,None)[0],'inconclusive')

    def test_binding(self):
        row,_=next(tool.inventory())
        key=tuple(row[k] for k in tool.KEY)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.csv'
            tool.write(path,[dict(row,**self.a)])
            self.assertEqual(tool.load(path,{key})[key],self.a)
            with self.assertRaises(ValueError):
                tool.load(path,{('stale',*key[1:])})

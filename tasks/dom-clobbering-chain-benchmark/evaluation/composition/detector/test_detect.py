import unittest
from detect import analyze

def trial(values,executed,write=False):
    return dict(stages=values,executed=executed,calls=['green'] if write else [],
                before='green' if write else 'blue',saved=True)

class Evidence(unittest.TestCase):
    def setUp(self):
        self.base=trial(['green','green'],[0,1],True)
        self.removals=[trial(['blue','blue'],[1]),trial(['green','blue'],[0])]

    def result(self):
        return analyze(self.base,self.removals,['first','second'])

    def test_linked(self):
        self.assertEqual(self.result()['links'],'0>1:changed')
        self.assertEqual(self.result()['verdict'],'reached')

    def test_control(self):
        self.removals[0]['executed']=[]
        self.assertEqual(self.result()['links'],'0>1:skipped')

    def test_guarded(self):
        self.base=trial(['green','green'],[0,1])
        self.assertEqual(self.result()['verdict'],'blocked')

    def test_missing(self):
        self.removals.pop()
        self.assertEqual(self.result()['verdict'],'inconclusive')

    def test_unrelated_write(self):
        self.removals[0]=trial(['blue','blue'],[1],True)
        self.assertEqual(self.result()['verdict'],'inconclusive')

    def test_no_edge(self):
        self.removals[0]=trial(['blue','green'],[1])
        self.assertEqual(self.result()['verdict'],'inconclusive')

    def test_failed_save(self):
        self.base['saved']=False
        self.assertEqual(self.result()['verdict'],'inconclusive')

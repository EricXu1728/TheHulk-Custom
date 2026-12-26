import copy
import tempfile
import unittest
from pathlib import Path

from evidence_review import ambiguities, replay, review, run


class EvidenceReview(unittest.TestCase):
    def setUp(self):
        trial = dict(reads=['named','form'],
                     base=dict(stages=['green','green'],executed=[0,1],saved=True,calls=[],before='blue'),
                     removals=[dict(stages=['blue','blue'],executed=[1],saved=True,calls=[],before='blue'),
                               dict(stages=['green','blue'],executed=[0],saved=True,calls=[],before='blue')])
        self.trials = [copy.deepcopy(trial) for _ in range(3)]
        self.preds = [replay(trial) for _ in range(3)]

    def test_consensus(self):
        self.assertEqual(review(self.trials,self.preds),('blocked','consistent'))

    def test_missing(self):
        self.assertEqual(review(self.trials[:2],self.preds)[0],'inconclusive')

    def test_corrupt(self):
        self.trials[0]['base']['saved']='yes'
        self.assertEqual(review(self.trials,self.preds)[1],'malformed_trial')

    def test_stale_prediction(self):
        self.preds[1]['verdict']='reached'
        self.assertEqual(review(self.trials,self.preds)[1],'replay_mismatch')

    def test_same_prediction_different_evidence(self):
        self.trials[1]['removals'][0]['before']='green'
        self.trials[1]['removals'][0]['calls']=['green']
        self.trials[0]=copy.deepcopy(self.trials[1])
        self.trials[2]=copy.deepcopy(self.trials[1])
        self.trials[2]['removals'][1].update(calls=['green'],before='green')
        self.preds=list(map(replay,self.trials))
        self.assertEqual(self.preds[0],self.preds[2])
        self.assertEqual(review(self.trials,self.preds)[1],'trial_disagreement')

    def test_ambiguity(self):
        labels=[dict(id='a',mode='guard',expected='blocked'),
                dict(id='b',mode='other',expected='blocked')]
        self.assertEqual(ambiguities({'same':[0,1]},labels,'mode')['cases'],2)
        self.assertEqual(ambiguities({'same':[0,1]},labels,'expected')['cases'],0)

    def test_missing_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary=run(Path(tmp),Path(tmp)/'out')
            self.assertEqual(summary['reasons']['missing_record'],summary['total'])

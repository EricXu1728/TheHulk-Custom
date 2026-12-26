import unittest
from validate import DESIGN, ui_results, matched
from repair import propose, RULES
from report import metrics


class Validation(unittest.TestCase):
    def setUp(self):
        self.labels = [dict(id='a',family='test',pair_id='one',variant='shared',expected='violated')]
        self.trials = [dict(id='a',repetition=str(i),normal_behavior='True',startup='ok',
                            observed_property='violated',status='pass',evidence='[1]') for i in range(1,4)]

    def classify(self):
        return ui_results('test',self.labels,self.trials)[0]

    def test_blind(self):
        self.labels[0]['expected']='preserved'
        self.assertEqual(self.classify()['observed'],'violated')
        self.assertFalse(self.classify()['passed'])

    def test_missing(self):
        self.trials.clear()
        m=metrics([self.classify()])
        self.assertEqual(m['coverage']['value'],0)
        self.assertIsNone(m['recall']['value'])

    def test_unstable(self):
        for k in ('normal_behavior','startup','evidence','repetition','observed_property'):
            trial=self.trials[0].copy()
            self.trials[0][k]='invalid'
            self.assertEqual(self.classify()['observed'],'inconclusive')
            self.trials[0]=trial

    def test_no_control(self):
        with self.assertRaises(ValueError):
            matched([self.classify()])

    def test_revision(self):
        source=(DESIGN/'workflows.html').read_text()
        patched=propose(source,RULES)
        self.assertTrue(patched and patched!=source)
        self.assertIsNone(propose(patched,RULES))
        self.assertIsNone(propose(source,['unknown']))


class Integration(unittest.TestCase):
    def test_browser(self):
        import tempfile
        from pathlib import Path
        from validate import run
        from audit import audit
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run(Path(tmp)),0)
            result = audit(Path(tmp))
            self.assertEqual(result['interrupted_prefix']['value'],1)
            self.assertEqual(result['remediation']['value'],1)
            self.assertEqual(result['regression']['value'],0)

import json
import tempfile
import unittest
from pathlib import Path
import evaluate as ev


class SecurityEvidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.event = dict(sourceReason='SOURCE-FROM-WINDOW',sinkReason='SINK-TO-SCRIPT-TEXT',
                          taintedValue='INERT_MARKER_45',sinkLoc='private-location')

    def observe(self, samples, flows=2):
        for i,sample in enumerate(samples):
            (self.folder/f'trace-{i}.json').write_text(json.dumps(sample))
        return ev.observation(self.folder,dict(status='observed' if flows else 'no_flow',
                              flows=flows,rounds=2),2)

    def test_redaction_and_repeats(self):
        result = self.observe([[self.event],[self.event]])
        self.assertEqual(len(result['records']),2)
        self.assertTrue(result['same_category_counts'])
        for secret in ('INERT_MARKER_45','private-location'):
            self.assertNotIn(secret,json.dumps(result))

    def test_same_total_different_rounds(self):
        self.assertFalse(self.observe([[self.event,self.event],[]])['same_category_counts'])

    def test_missing_round(self):
        self.assertEqual(self.observe([[]],0)['status'],'inconclusive')

    def test_empty_trace_is_only_no_record(self):
        self.assertEqual(self.observe([[],[]],0)['status'],'no_record')

    def test_faults(self):
        for samples in [[[],[]], [None,[]], [[{},{}],[]]]:
            self.assertEqual(self.observe(samples)['status'],'inconclusive')

    def test_catalog(self):
        refs = ev.catalog(ev.COLLECTION.read_text())
        self.assertTrue(refs)
        for row in refs:
            self.assertEqual(set(row),{'library','listed_version','identifier','listed_status'})
            self.assertNotIn('<',json.dumps(row))

    def test_label_review(self):
        label=dict(expected='positive',reviewer_a='a',reviewer_b='A',basis='review',sha256='hash')
        with self.assertRaises(ValueError):
            ev.score.evaluate({'a':label},{})

    def test_archive(self):
        s,rows,pairs,_=ev.evaluate(ev.EVAL/'runs/baseline',ev.EVAL/'runs/paired')
        self.assertEqual((len(rows),len(pairs)),(10,8))
        self.assertEqual(s['seeded']['entries'],28)
        self.assertEqual(s['calibration']['changed']['counts']['recorded'],1)
        if not s['review']['scored']:
            self.assertIsNone(s['review']['precision'])

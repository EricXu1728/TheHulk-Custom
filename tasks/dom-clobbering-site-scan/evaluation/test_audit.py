"""Audit saved records only. No page execution or network access."""
import csv
import hashlib
import json
from pathlib import Path
import re
import unittest

if __package__:
    from .reporting import score
    from .test_reporting import record
else:
    from reporting import score
    from test_reporting import record

ROOT = Path(__file__).resolve().parent
RUN = ROOT / '2026-12-27-grammar'


class NegativeControls(unittest.TestCase):
    def test_synthetic_negatives(self):
        rows = [record(fixture=str(i), expected='negative', verdict=v)
                for i, v in enumerate(['chain', 'single-gadget', 'no-flow', 'no-chain'])]
        result = score(rows)
        self.assertEqual(result['false_positives'], [('seeded', '0')])
        self.assertEqual(result['matrix'], dict(tp=0, fp=1, tn=3, fn=0))
        self.assertEqual(result['false_positive_rate'], 0.25)

    def test_excluded_rows_do_not_dilute_false_positive_rate(self):
        rows = [record(fixture=str(i), expected='negative', **fields)
                for i, fields in enumerate([
                    {}, dict(verdict='no-flow', coverage_gaps=('gap',)),
                    dict(verdict='unknown'), dict(rounds=('baseline',)),
                    dict(evidence=' '), dict(reviewer=''), dict(returncode=1)])]
        result = score(rows)
        self.assertEqual(result['counts'], dict(scored=1, inconclusive=1, invalid=3, unscored=2))
        self.assertEqual(result['false_positive_rate'], 1)

    def test_duplicates_excluded(self):
        row = record(expected='negative')
        result = score([row, row])
        self.assertEqual(result['matrix']['fp'], 1)
        self.assertEqual(result['duplicates'], [('seeded', 'chain_x.html')])

    def test_no_negative_denominator(self):
        self.assertIsNone(score([record(expected='positive')])['false_positive_rate'])


class ArchivedEvidence(unittest.TestCase):
    def test_hashes(self):
        hashes = re.findall(r'^\| `([^`]+)` \| `[^`]+` \| `([0-9a-f]{64})`',
                            (RUN / 'provenance.md').read_text(), re.M)
        self.assertEqual(len(hashes), 9)
        for name, digest in hashes:
            self.assertEqual(hashlib.sha256((RUN / name).read_bytes()).hexdigest(), digest, name)

    def test_retrospective_control(self):
        # Independent label for gated reachability, see scorecard.md.
        report = json.loads((ROOT.parent / 'cases/dom-clobbering/pos/chain-page-concat.necessity-report.json').read_text())
        self.assertEqual([a['flowCount'] for a in report['ablations'] if a['necessary']], [1, 1, 1])
        self.assertFalse(report['errors'])
        row = record(mode='retrospective', fixture='concat', expected='negative',
                     evidence='scorecard.md', reviewer='Codex', verdict=report['verdict'],
                     rounds=[r['label'] for r in report['rounds']])
        self.assertEqual(score([row])['false_positives'], [('retrospective', 'concat')])

    def test_benchmark_totals(self):
        def index(path, expected):
            with path.open() as f:
                rows = list(csv.DictReader(f))
            keyed = {(r['mode'], r['fixture']): r for r in rows}
            self.assertEqual(len(rows), expected)
            self.assertEqual(len(keyed), expected)
            return keyed

        # labels.csv carries the two benchmark modes plus the two `cases` rows;
        # quality.csv carries the benchmark modes only. The seeded summary is
        # the post-fix run (seeded-summary.fixed.json); the superseded 14->10
        # run is preserved as seeded-summary.prev.json.
        labels = index(ROOT / 'labels.csv', 22)
        quality = index(RUN / 'quality.csv', 20)
        summary_name = {'seeded': 'seeded-summary.fixed.json',
                        'stripped': 'stripped-summary.json'}
        for mode, gaps, affected, inconclusive, invalid, flows in [
                ('seeded', 25, 7, 0, 0, (14, 14)),
                ('stripped', 15, 4, 1, 1, (0, 8))]:
            data = json.loads((RUN / summary_name[mode]).read_text())
            rows = []
            for r in data['fixtures']:
                key = (mode, r['fixture'])
                q = quality[key]
                rows.append({**labels[key], **r, **q, 'coverage_gaps': int(q['gap_count'])})
            self.assertEqual(len(rows), 10)
            self.assertEqual(sum(r['coverage_gaps'] for r in rows), gaps)
            self.assertEqual(sum(bool(r['coverage_gaps']) for r in rows), affected)
            self.assertEqual([r['fixture'][:8] for r in rows if r['warnings']], ['chain_06'])
            self.assertEqual(tuple(sum(r[k] for r in rows) for k in ('baseline_flows', 'fullset_flows')), flows)
            result = score(rows)
            self.assertFalse(result['duplicates'])
            self.assertEqual(result['counts']['inconclusive'], inconclusive)
            self.assertEqual(result['counts']['invalid'], invalid)
            # Scored positives are the false negatives; invalid rows are
            # excluded, so FN = 10 - inconclusive - invalid.
            self.assertEqual(result['matrix']['fn'], 10 - inconclusive - invalid)
            self.assertIsNone(result['false_positive_rate'])

    def test_cases_false_positive_rate(self):
        # The case suite is the only source of scored negatives, so the
        # false-positive rate is computable there even though the benchmark
        # dataset carries positive labels only.
        data = json.loads((RUN / 'cases-summary.json').read_text())
        rows = data['rows']
        result = score(rows)
        self.assertIsNotNone(result['false_positive_rate'])
        self.assertEqual(result['matrix'], dict(tp=1, fp=0, fn=0, tn=2))
        self.assertEqual(result['false_positive_rate'], 0.0)
        self.assertEqual(result['counts']['scored'], 3)
        # Every case row is labelled independently of the scanner verdict.
        self.assertEqual({r['expected'] for r in rows}, {'positive', 'negative'})

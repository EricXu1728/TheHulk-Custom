"""Audit saved records only. No page execution or network access."""
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import unittest

if __package__:
    from .reporting import score
    from .test_reporting import record
else:
    from reporting import score
    from test_reporting import record

ROOT = Path(__file__).resolve().parent
RUN = ROOT / '2026-12-27-grammar'
TASK = ROOT.parent
CASES = TASK / 'cases' / 'dom-clobbering'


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
        self.assertEqual(len(hashes), 10)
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

    def test_historical_invalid_chain09_report(self):
        # The 877d877 cross-origin stripped chain_09 run (aa23df) was pinned
        # `invalid` by a hardcoded rule in regenerate.py at that commit; the
        # report itself was overwritten at e5fcd18. It is recovered from git
        # and archived as a distinct file. Offline regression: it must be
        # present, hash-pinned, carry the complete-but-flowless experiment,
        # and stay outside every scored run directory.
        name = 'chain_09_cusdis_insertadjacenthtml.invalid-877d877.json'
        path = RUN / 'reports/prev-stripped' / name
        self.assertTrue(path.exists(), 'historical invalid report missing')
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(
            digest, 'aa23df023a2c897826a441feaa75a2dfa08668d7a2a90daea06091c3c517e8aa')
        pins = dict(l.split('  ', 1)[::-1]
                    for l in (RUN / 'archive.sha256').read_text().splitlines())
        self.assertEqual(pins['reports/prev-stripped/' + name], digest,
                         'archive.sha256 does not pin the recovered report')
        report = json.loads(path.read_text())
        # A complete experiment that recorded no flow: the old strip_payload
        # deleted the sink's base container. Not a broken run, not inconclusive.
        self.assertEqual(report['verdict'], 'no-flow')
        self.assertEqual(report['coverageGaps'], [])
        self.assertEqual(report['ablations'], [])
        self.assertNotIn('validity', report)
        # Exclusion from scored matrices: the scored run directories hold
        # exactly ten `*.necessity-report.json` files each, and the recovered
        # file matches neither the scored-name glob nor the summary index.
        for directory in ('curr-stripped', 'prev-stripped'):
            scored = sorted((RUN / 'reports' / directory).glob('*.necessity-report.json'))
            self.assertEqual(len(scored), 10, directory)
            self.assertNotIn(path, scored)
        # The invalid record classifies as invalid, so it never enters a
        # confusion matrix even when a row is built from it.
        row = record(mode='stripped', fixture='chain_09_cusdis_insertadjacenthtml.html',
                     expected='positive', verdict=report['verdict'],
                     rounds='baseline|full-set', validity='invalid')
        result = score([row])
        self.assertEqual(result['counts']['invalid'], 1)
        self.assertEqual(result['matrix'], dict(tp=0, fp=0, fn=0, tn=0))

    def test_benchmark_totals(self):
        def index(path, expected):
            with path.open() as f:
                rows = list(csv.DictReader(f))
            keyed = {(r['mode'], r['fixture']): r for r in rows}
            self.assertEqual(len(rows), expected)
            self.assertEqual(len(keyed), expected)
            return keyed

        # labels.csv carries the two benchmark modes plus the 18 `cases` rows;
        # quality.csv carries the benchmark modes only. The seeded summary is
        # the post-fix run (seeded-summary.fixed.json); the superseded 14->10
        # run is preserved as seeded-summary.prev.json.
        labels = index(ROOT / 'labels.csv', 38)
        quality = index(RUN / 'quality.csv', 20)
        summary_name = {'seeded': 'seeded-summary.fixed.json',
                        'stripped': 'stripped-summary.json'}
        for mode, gaps, affected, inconclusive, invalid, flows in [
                ('seeded', 25, 7, 0, 0, (14, 14)),
                ('stripped', 15, 4, 1, 0, (0, 9))]:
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
        self.assertEqual(result['matrix'], dict(tp=10, fp=0, fn=0, tn=8))
        self.assertEqual(result['false_positive_rate'], 0.0)
        self.assertEqual(result['counts']['scored'], 18)
        # Every case row is labelled independently of the scanner verdict.
        self.assertEqual({r['expected'] for r in rows}, {'positive', 'negative'})

    def test_document_rooted_seeding_reaches_candidate_pool(self):
        # Regression for the TASKS 0.2 document-rooted seeding: a payload-free
        # page that reads only `document.currentScript` must seed that name, so
        # the img carrier is synthesized. `sourceReadNames` misses it (the read's
        # base is the host object `document`), so without the third seeding pass
        # the candidate pool would be empty and the carrier never emitted.
        facts = _scanner_facts(
            (CASES / 'pos' / 'chain-page-currentscript.html').read_text())
        self.assertIn('currentScript', facts['rooted'])
        # The value-read filter keeps the clobberable property and drops the
        # IDL methods: an element named `createElement` shadows the method and
        # stops the page before the sink (the regression that made every
        # `document.createElement` fixture record no flow at all).
        self.assertIn('currentScript', facts['values'])
        self.assertNotIn('createElement', facts['values'])
        self.assertNotIn('querySelector', facts['values'])
        # The shape selector still chooses the img carrier for the seeded name.
        self.assertTrue(facts['needsImgShape'])
        # The seeded name reaches candidateFor and comes out as the
        # webpack/mavo/mathjax carrier, with a data-* attribute per dataset read.
        markup = facts['markup']
        self.assertTrue(markup.startswith('<img name="currentScript"'), markup)
        self.assertIn('data-dataset=', markup)
        self.assertIn('data-mode=', markup)
        self.assertIn('data-path=', markup)
        # A single carrier: `currentScript` is a named-access read, not a
        # collection read, so no second carrier is emitted.
        self.assertEqual(markup.count('<img'), 1)

    def test_window_seeded_fixture_still_uses_forms(self):
        # The new seeding pass must not change the shape of a window-rooted
        # fixture. `chain-page-concat.html` reads its stages through `window.`,
        # so the only document-rooted names are the IDL methods `createElement`
        # and the `head` property; neither is a *value* read of a clobberable
        # name, so `documentRootedValueNames` yields an empty set and every
        # stage keeps the form shape. (Before the method filter this fixture
        # injected `<img name="createElement">`, shadowed the IDL method, and
        # recorded no flow at all.)
        facts = _scanner_facts((CASES / 'pos' / 'chain-page-concat.html').read_text())
        self.assertIn('createElement', facts['rooted'])
        # `head` survives the method filter (it is a value read, `document.head`),
        # but it is not a *stage* name: it was already a candidate before this
        # change and the archived run injected it as `<img name="head">` without
        # affecting the verdict. What must not happen is `createElement`.
        self.assertEqual(facts['values'], ['head'])
        self.assertNotIn('createElement', facts['values'])
        self.assertNotIn('querySelector', facts['values'])
        self.assertFalse(facts['needsImgShape'] and 'createElement' in facts['values'])


def _scanner_facts(source):
    """Evaluate the scanner's pure functions on one source, offline.

    The scanner is a plain script with no browser dependency in these
    functions, so a single child node process answers every assertion. No
    browser, no proxy, no network.
    """
    program = r"""
const s = require(process.argv[1]);
const source = process.argv[2];
const names = [...s.documentRootedValueNames(source)];
const info = s.propertyReads(source, names);
process.stdout.write(JSON.stringify({
  rooted: [...s.documentRootedNames(source)],
  values: names,
  needsImgShape: names.some(n => s.needsImgShape(n, source)),
  markup: names.length ? s.candidateFor('currentScript', info, source) : ''
}));
"""
    script = TASK / 'discover-chains-necessary.js'
    # The scanner reads HULK_SITE_URL/HULK_OUTPUT_DIR at module load; the
    # functions under test do not use them, so a placeholder satisfies the
    # loader without starting a browser.
    env = {**os.environ, 'HULK_SITE_URL': 'http://127.0.0.1:1/',
           'HULK_OUTPUT_DIR': '/tmp', 'HULK_WORKSPACE': '/tmp',
           'HULK_RUN_ID': 'test'}
    result = subprocess.run(['node', '-e', program, str(script), source],
                            capture_output=True, text=True, check=True, env=env)
    return json.loads(result.stdout)

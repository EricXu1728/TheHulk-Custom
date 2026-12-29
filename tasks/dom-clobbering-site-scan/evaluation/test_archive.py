"""Read-only snapshot tests, including failure paths in a disposable copy."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

RUN = Path(__file__).resolve().parent / '2026-12-27-grammar'
spec = importlib.util.spec_from_file_location('archive_check', RUN / 'regenerate.py')
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)


class SnapshotTests(unittest.TestCase):
    def test_rebuild(self):
        for name, data in archive.build(RUN).items():
            self.assertEqual((RUN / name).read_bytes(), data.encode(), name)

    def test_tamper_and_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'snapshot'
            shutil.copytree(RUN, root)
            shutil.copyfile(RUN.parent / 'labels.csv', root.parent / 'labels.csv')
            report = next((root / 'reports/curr-seeded-fixed').glob('*.json'))
            report.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                archive.build(root)
            report.unlink()
            with self.assertRaisesRegex(ValueError, 'inventory'):
                archive.build(root)

    def test_metrics_and_published_totals(self):
        metrics = json.loads(archive.build(RUN)['metrics.json'])
        scorecard = (RUN.parent / 'scorecard.md').read_text()
        for mode in ('seeded', 'stripped'):
            result = metrics[mode]
            counts, matrix = result['counts'], result['matrix']
            values = [counts['invalid'], counts['unscored'], matrix['tp'],
                      matrix['fp'], matrix['tn'], matrix['fn']]
            line = ' | '.join(map(str, values))
            self.assertIn(f"| {mode.title()} | {line} | 0/{result['recall_denominator']} |", scorecard)
        cases = metrics['implementation_cases']
        self.assertEqual(cases['false_positive_rate_denominator'], 8)
        upper = cases['false_positive_rate_ci95'][1]
        self.assertAlmostEqual(upper, 0.3244156195108769)
        for name in ('scorecard.md', 'PHASE-0-REVIEW.md'):
            self.assertIn(f'[0.000, {upper:.3f}]', (RUN.parent / name).read_text())

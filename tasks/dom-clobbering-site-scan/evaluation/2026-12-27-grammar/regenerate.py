"""Verify this frozen evidence snapshot before regenerating offline tables."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from reporting import score

RUNS = {
    'curr-seeded-fixed': 'seeded-summary.json',
    'curr-stripped': 'stripped-summary.json',
    'curr-seeded': 'seeded-summary.prev.json',
    'prev-stripped': 'stripped-summary.prev.json',
    'prev-seeded': None,  # no matching top-level summary
}


def verify(root):
    pins = {}
    for line in (root / 'archive.sha256').read_text().splitlines():
        digest, name = line.split('  ', 1)
        pins[name] = digest
    actual = {p.relative_to(root).as_posix() for p in (root / 'reports').rglob('*.json')}
    if actual != {n for n in pins if n.startswith('reports/')} or len(actual) != 70:
        raise ValueError('Archived report inventory changed')
    for name, expected in pins.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Archive hash mismatch for {name}')


def quality(root, directory):
    mode = directory.split('-')[1]
    rows = []
    name = RUNS[directory]
    summary = json.loads((root / name).read_text())['fixtures'] if name else []
    index = {r['fixture']: r for r in summary}
    for path in sorted((root / 'reports' / directory).glob('*.necessity-report.json')):
        r = json.loads(path.read_text())
        fixture = path.name.removesuffix('.necessity-report.json') + '.html'
        rounds = {x['label']: len(x['flows']) for x in r['rounds']}
        if name:
            saved = index.pop(fixture)
            if (saved['verdict'], saved['baseline_flows'], saved['fullset_flows']) != (
                    r['verdict'], rounds['baseline'], rounds['full-set']):
                raise ValueError(f'Inconsistent summary for {directory}/{fixture}')
        # Validity is a property of the archived report. The old strip_payload
        # deleted chain_09's sink container, so that run was recorded invalid;
        # the rewritten strip_payload keeps benign containers and the re-run is
        # a valid experiment. A report that carries no validity field is valid.
        validity = r.get('validity', 'valid')
        rows.append(dict(mode=mode, fixture=fixture, rounds='|'.join(rounds),
                         gap_count=len(r['coverageGaps']), warnings=' '.join(r['errors']),
                         validity=validity,
                         report_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    if len(rows) != 10 or index or (name and len(summary) != 10):
        raise ValueError(f'Incomplete run {directory}')
    return rows


def table(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def build(root):
    verify(root)
    runs = {d: quality(root, d) for d in RUNS}
    current = runs['curr-seeded-fixed'] + runs['curr-stripped']
    previous = runs['prev-seeded'] + runs['prev-stripped']
    with (root.parent / 'labels.csv').open() as f:
        labels = {(r['mode'], r['fixture']): r for r in csv.DictReader(f)}
    results = {}
    for mode in ('seeded', 'stripped'):
        items = json.loads((root / (mode + '-summary.json')).read_text())['fixtures']
        qs = {r['fixture']: r for r in current if r['mode'] == mode}
        rows = []
        for item in items:
            key = mode, item['fixture']
            q = qs[item['fixture']]
            rows.append({**labels[key], **item, **q, 'coverage_gaps': q['gap_count']})
        results[mode] = score(rows)
    cases = json.loads((root / 'cases-summary.json').read_text())['rows']
    for row in cases:
        name = 'dom-clobbering__' + Path(row['fixture']).stem + '.necessity-report.json'
        case = json.loads((root / 'reports/curr-cases' / name).read_text())
        if case['verdict'] != row['verdict']:
            raise ValueError(f'Inconsistent case verdict for {name}')
    results['implementation_cases'] = score(cases)
    return {'quality.csv': table(current), 'quality.prev.csv': table(previous),
            'metrics.json': json.dumps(results, indent=2, sort_keys=True) + '\n'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='read-only comparison')
    args = parser.parse_args()
    outputs = build(HERE)
    for name, text in outputs.items():
        path = HERE / name
        if args.check:
            if path.read_bytes() != text.encode():
                raise SystemExit(f'Stale output {name}')
        else:
            path.write_bytes(text.encode())
    print('Archive verified. Outputs match.' if args.check else 'Archive verified. Tables regenerated.')


if __name__ == '__main__':
    main()

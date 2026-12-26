"""Summarize seeded observations, optionally comparing two complete runs."""
import argparse
import csv
import hashlib
import json
import re
import statistics
from pathlib import Path

def read_run(root):
    meta = json.loads((root/'run.json').read_text())
    with (root/'results.csv').open() as f:
        rows = list(csv.DictReader(f))
    with (Path(__file__).resolve().parents[4]/"benchmark-design/inventory.csv").open() as f:
        inventory = {r["id"]:r["sha256"] for r in csv.DictReader(f)}
    if {r["id"]:r["source_sha256"] for r in rows} != inventory:
        raise ValueError("Incomplete run or inventory mismatch")
    index = {r['id']: r for r in rows}
    if not rows or len(index) != len(rows):
        raise ValueError('Empty run or duplicate IDs')
    for key, row in index.items():
        page, = (root/key).glob('chain_*.html')
        data = page.read_bytes()
        if hashlib.sha256(data).hexdigest() != row['tested_sha256']:
            raise ValueError('Changed fixture '+key)
        if row['status'] != 'inconclusive':
            counts = [len(json.loads((root/key/f'trace-{i}.json').read_text()))
                      for i in range(int(row['rounds']))]
            if not counts or sum(counts) != int(row['flows']):
                raise ValueError('Trace mismatch '+key)
            row['first'] = str(counts[0])
        else:
            row['first'] = ''
        row['normalized'] = re.sub(rb'127\.0\.0\.1:\d+', b'127.0.0.1:PORT', data)
        if row['status'] not in ('inconclusive','observed','no_flow'):
            raise ValueError('Invalid status '+key)
    return meta, index

def summarize(root, meta, rows):
    done = [r for r in rows.values() if r['status'] != 'inconclusive']
    observed = sum(r['status']=='observed' for r in done)
    print(f"## {root.name} · `{meta['revision'][:12]}`\n")
    print(f"{len(done)}/{len(rows)} completed, {observed} with flows, {len(rows)-len(done)} inconclusive.\n")
    if done:
        first = sum(int(r['first'])>0 for r in done)
        total = sum(int(r['flows']) for r in done)
        print(f"{first} pages had flows in round zero. All rounds combined recorded {total} flows.\n")
        print(f"Median completed runtime was {statistics.median(float(r['seconds']) for r in done):.2f} s per page.\n")
    print('| Case | Observation | Rounds | Round zero | Flows | Attributed | Seconds | Sink reasons |')
    print('|---|---|---:|---:|---:|---:|---:|---|')
    for k,r in rows.items():
        print('|', k, '|', ' | '.join(r[x] or '—' for x in ('status','rounds','first','flows','attributed','seconds')),
              '|',r['sinks'].replace('|',', ') or '—','|')
    print()

def compare(a,b):
    for field in ('notebook','rounds','node'):
        if a[0][field] != b[0][field]:
            raise ValueError('Different settings for '+field)
    left,right = a[1],b[1]
    if left.keys() != right.keys():
        raise ValueError('Case sets differ')
    changes = {}
    for key,x in left.items():
        y = right[key]
        if any(x[f]!=y[f] for f in ('source_sha256','normalized')):
            raise ValueError('Different fixture '+key)
        pair = x['status'],y['status']
        if 'inconclusive' in pair:
            change = 'inconclusive'
        elif pair[0]!=pair[1]:
            change = 'flow gained' if pair[1]=='observed' else 'flow lost'
        elif x['sinks'] != y['sinks']:
            change = 'sink reasons changed'
        else:
            change = 'same observation'
        changes[key]=change
    return changes

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('baseline',type=Path)
    p.add_argument('candidate',type=Path,nargs='?')
    args = p.parse_args()
    base = read_run(args.baseline)
    if args.candidate:
        new = read_run(args.candidate)
        changes = compare(base,new)
    print('# Seeded local benchmark\n')
    print('Flows are summed across rounds and can repeat. Attributed counts are scanner associations with injected targets. Neither measure establishes independent discovery or complete chain recognition.\n')
    summarize(args.baseline,*base)
    if args.candidate:
        summarize(args.candidate,*new)
        print('## Changes\n')
        for key,change in changes.items():
            print(f'- {key} — {change}')

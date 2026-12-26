"""Check a completed run using the saved local trial evidence."""
import json
import statistics
import sys
from pathlib import Path
from validate import COMP, read
from report import rate


def prefix(trial):
    stages = trial['base']['stages']
    return next((i for i,v in enumerate(stages) if v!='green'),len(stages))


def audit(out):
    result = json.loads((out/'summary.json').read_text())
    rows = json.loads((out/'evidence.json').read_text())
    cases = read(COMP/'manifest.csv')
    observed = [r for r in rows if r['suite']=='composition']
    trials = [json.loads((out/f'composition/evidence-{i}.json').read_text()) for i in range(1,4)]
    if [r['id'] for r in observed]!=[c['id'] for c in cases] or any(len(t)!=len(cases) for t in trials):
        raise ValueError('Inventory mismatch')
    cuts = [i for i,c in enumerate(cases) if c['mode']=='cut']
    correct = sum(observed[i]['observed']=='blocked' and
                  all(prefix(t[i])==int(cases[i]['cut']) for t in trials) for i in cuts)
    times = list(result['seconds'].values())
    patch = result['repair']
    if patch['status']!='verified':
        raise ValueError('No verified repair batch')
    return dict(interrupted_prefix=rate(correct,len(cuts)),
                remediation=rate(len(patch['resolved']),len(patch['findings'])),
                unresolved=sorted(set(patch['findings'])-set(patch['resolved'])),
                regression=rate(len(patch['regressions']),patch['cases']),
                consistent=rate(patch['consistent'],patch['cases']),
                driver_batches=len(times),mean_seconds=statistics.mean(times),
                median_seconds=statistics.median(times))


if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))

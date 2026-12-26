"""Offline reproducibility and ambiguity checks for the synthetic badge suite."""
import argparse
import csv
import importlib.util
import json
from collections import Counter, defaultdict
from pathlib import Path

COMP = Path(__file__).resolve().parent.parent/'dom-clobbering-chain-benchmark/evaluation/composition'
spec = importlib.util.spec_from_file_location('badge_reference', COMP/'detector/detect.py')
reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def replay(trial):
    try:
        if not isinstance(trial['reads'], list) or not isinstance(trial['removals'], list):
            return None
        if any(kind not in ('named','explicit','form','inherited') for kind in trial['reads']):
            return None
        for row in [trial['base'], *trial['removals']]:
            if (row['saved'] is not True or not isinstance(row['stages'], list)
                    or not isinstance(row['executed'], list)
                    or any(type(i) is not int for i in row['executed'])):
                return None
        return reference.analyze(**trial)
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def review(trials, predictions):
    if len(trials)!=3 or len(predictions)!=3 or None in trials or None in predictions:
        return 'inconclusive', 'missing_record'
    results = [replay(t) for t in trials]
    if None in results:
        return 'inconclusive', 'malformed_trial'
    if results != list(predictions):
        return 'inconclusive', 'replay_mismatch'
    if len(set(map(canonical, trials))) != 1:
        return 'inconclusive', 'trial_disagreement'
    verdict = results[0]['verdict']
    return verdict, 'unsupported' if verdict=='inconclusive' else 'consistent'


def load_array(path, size, errors):
    try:
        data = json.loads(path.read_text())
        if isinstance(data,list) and len(data)==size:
            return data
        errors.append(f'{path.name} inventory mismatch')
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
    return [None]*size


def ambiguities(groups, labels, field):
    collisions = []
    for indices in groups.values():
        values = sorted({labels[i][field] for i in indices})
        if len(values)>1:
            collisions.append(dict(values=values, cases=[labels[i]['id'] for i in indices]))
    return dict(groups=len(collisions),cases=sum(len(g['cases']) for g in collisions),
                examples=collisions)


def run(folder, out):
    with (COMP/'manifest.csv').open() as f:
        labels = list(csv.DictReader(f))
    n = len(labels)
    errors = []
    profiles = [load_array(folder/f'evidence-{i}.json', n, errors) for i in range(1,4)]
    predictions = load_array(folder/'predictions.json', 3, errors)
    for i,p in enumerate(predictions):
        if not isinstance(p,list) or len(p)!=n:
            errors.append(f'Prediction profile {i+1} inventory mismatch')
            predictions[i] = [None]*n
    groups = defaultdict(list)
    rows = []
    for i,(trials,preds) in enumerate(zip(zip(*profiles),zip(*predictions))):
        verdict,reason = review(trials,preds)
        if reason=='consistent':
            groups[canonical(trials[0])].append(i)
        rows.append(dict(index=i,verdict=verdict,reason=reason))
    # Annotations enter only after all blind decisions and grouping.
    for row,label in zip(rows,labels):
        row.update(id=label['id'],expected=label['expected'])
    collisions = {field:ambiguities(groups,labels,field) for field in ('expected','mode','edge','path')}
    summary = dict(total=n,consistent=sum(map(len,groups.values())),distinct_records=len(groups),
                   reasons=dict(Counter(r['reason'] for r in rows)),
                   mismatches=sum(r['verdict'] not in ('inconclusive',r['expected']) for r in rows),
                   ambiguous_cases={k:v['cases'] for k,v in collisions.items()},errors=errors)
    out.mkdir(parents=True,exist_ok=False)
    for name,data in [('summary',summary),('decisions',rows),('ambiguities',collisions)]:
        (out/f'{name}.json').write_text(json.dumps(data,indent=2)+'\n')
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('composition',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    summary=run(args.composition,args.output)
    print(json.dumps(summary,indent=2))
    raise SystemExit(int(summary['consistent']!=summary['total'] or bool(summary['mismatches'])))

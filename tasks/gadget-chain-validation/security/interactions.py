"""Audit independent annotations against a frozen, redacted observation snapshot."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE/'snapshot/observations.json'
FIELDS = ('script_gadget','dom_clobbering','prototype_pollution')
GROUPS = ('script_gadget+dom_clobbering','script_gadget+prototype_pollution',
          'dom_clobbering+prototype_pollution','+'.join(FIELDS))
KEY = ('case','tested_sha256','snapshot_sha256','scope')
NOTES = ('reviewer','record_index',*FIELDS,'relationship','basis','control_basis')


def inventory():
    raw = SNAPSHOT.read_bytes()
    revision = hashlib.sha256(raw).hexdigest()
    for case, obs in json.loads(raw).items():
        for scope in GROUPS:
            yield dict(case=case,tested_sha256=obs['tested_sha256'],
                       snapshot_sha256=revision,scope=scope),obs


def write(path, rows):
    with path.open('x',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def load(path, keys):
    rows = {}
    with path.open(newline='') as f:
        reader = csv.DictReader(f)
        if sorted(reader.fieldnames or []) != sorted(KEY+NOTES):
            raise ValueError('Expected unchanged review sheet columns')
        for row in reader:
            if None in row or None in row.values():
                raise ValueError('Invalid row width')
            key = tuple(row[k] for k in KEY)
            if key not in keys or key in rows:
                raise ValueError('Duplicate or mismatched case, scope or revision')
            rows[key] = {k:row[k].strip() for k in NOTES}
    return rows


def assess(scope, obs, a, b):
    def unknown(reason):
        return 'inconclusive',reason
    if obs['status']!='recorded' or not obs['records']:
        return unknown('no recorded observation')
    if not a or not b or not a['reviewer'] or not b['reviewer']:
        return unknown('pending review')
    if a['reviewer'].casefold()==b['reviewer'].casefold():
        return unknown('same reviewer')
    for r in (a,b):
        if not r['basis'] or not r['control_basis'] or r['basis']==r['control_basis']:
            return unknown('missing distinct evidence references')
        index = r['record_index']
        if not index.isascii() or not index.isdecimal() or len(index)>9 or int(index)>=len(obs['records']):
            return unknown('invalid record')
        if any(r[m]!='documented' for m in scope.split('+')):
            return unknown('mechanism evidence incomplete')
    if a['record_index']!=b['record_index'] or a['relationship']!=b['relationship']:
        return unknown('review disagreement')
    if a['relationship'] not in ('joint','coexisting','interrupted'):
        return unknown('relationship unresolved')
    return a['relationship'],'review consensus'


def run(out, paths):
    items=list(inventory())
    keys={tuple(row[k] for k in KEY) for row,_ in items}
    reviews=[load(path,keys) for path in paths] if paths else [{},{}]
    results=[]
    for row,obs in items:
        key=tuple(row[k] for k in KEY)
        a,b=[sheet.get(key) for sheet in reviews]
        status,why=assess(row['scope'],obs,a,b)
        record=a['record_index'] if status!='inconclusive' else ''
        results.append(dict(row,status=status,reason=why,record_index=record))
    out.mkdir(parents=True)
    write(out/'review-template.csv',[dict(row,**dict.fromkeys(NOTES,'')) for row,_ in items])
    write(out/'decisions.csv',results)
    lines=['# Mechanism interaction review','',
           'Counts represent case and scope combinations. Scopes overlap. Joint means reviewer consensus on a documented interaction. It does not establish code execution.',
           '', '| Scope | Joint | Coexisting | Interrupted | Inconclusive | Total |',
           '|---|---:|---:|---:|---:|---:|']
    for group in GROUPS:
        counts=Counter(r['status'] for r in results if r['scope']==group)
        lines.append('| '+group.replace('+',' + ')+' | '+' | '.join(str(counts[s]) for s in
                     ('joint','coexisting','interrupted','inconclusive'))+f' | {sum(counts.values())} |')
    lines += ['','## Review status','']
    lines += [f'- {reason} ({n})' for reason,n in Counter(r['reason'] for r in results).items()]
    (out/'report.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--reviews',nargs=2,type=Path,metavar=('A','B'))
    args=parser.parse_args()
    run(args.out,args.reviews)

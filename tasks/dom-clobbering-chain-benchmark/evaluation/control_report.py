"""Compare observed HTML assignment flows with fixed synthetic UI outcomes."""
import argparse
import csv
import json
from pathlib import Path
from controls import READS
from run import digest

SINK = 'SINK-TO-DOM-ELEMENT-INNERHTML'

def load(root):
    meta = json.loads((root/'run.json').read_text())
    with (root/'controls.csv').open() as f:
        rows = list(csv.DictReader(f))
    cases = {r['id']:r for r in rows}
    expected = {family+'-'+suffix: outcome for family in READS
                for suffix,outcome in [('reference','changed'),('control','preserved')]}
    if cases.keys()!=expected.keys() or len(rows)!=len(cases) or meta['rounds']!=1:
        raise ValueError('Expected a complete set of one-round pairs')
    for key,row in cases.items():
        folder = root/key
        if digest(folder/(key+'.html'))!=row['tested_sha256'] or row['expected']!=expected[key]:
            raise ValueError('Fixture or label mismatch '+key)
        row['signal']='inconclusive'
        if row['status'] in ('observed','no_flow') and row['browser']==row['expected']:
            trace = json.loads((folder/'trace-0.json').read_text())
            if len(trace)!=int(row['flows']) or row['rounds']!='1':
                raise ValueError('Trace mismatch '+key)
            row['signal']='yes' if any(x.get('sinkReason')==SINK for x in trace) else 'no'
    return meta,cases

def report(root, candidate=None):
    meta, rows = load(root)
    print('# Matched badge controls\n')
    print(f"Baseline `{meta['revision'][:12]}` · {meta['browser']} · one seeded round per page\n")
    print('The browser checks the preview, badge before Save and badge after Save. A signal means a recorded innerHTML flow. These fixed-color examples measure UI integrity and flow coverage only.\n')
    extra = ''
    if candidate:
        other,new = load(candidate)
        if meta['browser']!=other['browser'] or any(r['tested_sha256']!=new[k]['tested_sha256'] for k,r in rows.items()):
            raise ValueError('Browser or tested pages differ')
        print(f"Candidate `{other['revision'][:12]}`\n")
        extra=' Candidate signal |'
    print('| Case | Expected | Browser | Baseline signal |'+extra)
    print('|---|---|---|---|'+('---|' if candidate else ''))
    for key,r in rows.items():
        print(f"| {key} | {r['expected']} | {r['browser']} | {r['signal']} |"+
              (f" {new[key]['signal']} |" if candidate else ''))
    for label,data in [('Baseline',rows)]+([('Candidate',new)] if candidate else []):
        for outcome in ('changed','preserved'):
            items = [r['signal'] for r in data.values() if r['expected']==outcome]
            print(f"\n{label}, badge {outcome} expected — {items.count('yes')}/{len(items)} signaled, {items.count('inconclusive')} inconclusive.")
    print('\nThe mixed fixture uses explicit DOM selection and a private prototype. Neither inheritance fixture modifies a global prototype. No flow does not establish safety.')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('baseline',type=Path)
    p.add_argument('candidate',type=Path,nargs='?')
    args=p.parse_args()
    report(args.baseline,args.candidate)

"""Deterministic synthetic annotation benchmark. No HTML or executable inputs."""
import argparse
import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

import interactions as audit

SCOPES = ('script_gadget+dom_clobbering','script_gadget+prototype_pollution',
          'dom_clobbering+prototype_pollution','script_gadget+dom_clobbering+prototype_pollution')
CLASSES = ('joint','coexisting','interrupted')
LAYOUTS = {'single':(1,0),'first':(3,0),'middle':(3,1),'last':(3,2),'boundary':(11,10)}
UNKNOWN = 'inconclusive'


def sha(value):
    return hashlib.sha256(value.encode()).hexdigest()


def generate(root):
    root.mkdir(parents=True)
    rng = random.Random(20261226)
    labels, observations, left, right = [], {}, [], []
    for scope in SCOPES:
        for truth in CLASSES:
            other = CLASSES[(CLASSES.index(truth)+1)%3]
            for layout,(size,index) in LAYOUTS.items():
                family = sha(f'{scope}/{truth}/{layout}')[:12]
                base = dict.fromkeys(audit.NOTES,'')
                base.update(reviewer='alpha',record_index=str(index),relationship=truth,
                            basis='note-'+family,control_basis='comparison-'+family)
                for field in scope.split('+'):
                    base[field]='documented'
                variants = {
                    'clean':({},{}),
                    'swap':({'reviewer':'beta'},{'reviewer':'alpha'}),
                    'padded':({},dict(relationship=' '+truth+' ')),
                    'absent_a':(None,{}),'absent_b':({},None),
                    'blank_reviewer':({},dict(reviewer='  ')),
                    'same_reviewer':({},dict(reviewer=' ALPHA ')),
                    'missing_basis':(dict(basis=''),{}),
                    'missing_control':({},dict(control_basis='')),
                    'reused_reference':({},dict(control_basis=base['basis'])),
                    'different_relationship':({},dict(relationship=other)),
                    'unknown_relationship':(dict(relationship='unknown'),dict(relationship='unknown')),
                    'shared_mislabel':(dict(relationship=other),dict(relationship=other)),
                    'empty_trace':({},{}),'quiet':({},{}),'failed_run':({},{}),
                    'wrong_record':({},dict(record_index=str((index+1)%size))),
                }
                if size==1:
                    del variants['wrong_record']
                for name,value in [('negative','-1'),('too_large',str(size)),('decimal','1.0'),
                                   ('unicode','０'),('empty',''),('huge','9'*25)]:
                    variants['index_'+name]=(dict(record_index=value),dict(record_index=value))
                for field in audit.FIELDS:
                    if field in scope.split('+'):
                        variants['missing_'+field]=({field:'unknown'}, {})
                    else:
                        variants['irrelevant_field']=({field:'unknown'},{field:'documented'})
                for variant,(a,b) in variants.items():
                    ident = f'R{rng.getrandbits(64):016x}'
                    state = {'quiet':'no_record','failed_run':'inconclusive'}.get(variant,'recorded')
                    records = [] if variant in ('empty_trace','quiet') else [
                        dict(marker=f'M{i}') for i in range(size)]
                    obs = dict(status=state,records=records)
                    observations[ident] = obs
                    key=dict(case=ident,tested_sha256=sha(family),
                             snapshot_sha256=sha(json.dumps(obs,sort_keys=True)),scope=scope)
                    if a is not None:
                        left.append({**key,**base,**a})
                    if b is not None:
                        right.append({**key,**base,'reviewer':'beta',**b})
                    expected = UNKNOWN
                    if variant in ('clean','swap','padded','irrelevant_field'):
                        expected = truth
                    if variant=='shared_mislabel':
                        expected = other
                    labels.append(dict(case=ident,family=family,layout=layout,scope=scope,
                                       variant=variant,scenario=truth,expected_review=expected))
    for name,rows in [('a',left),('b',right),('labels',labels)]:
        rng.shuffle(rows)
        audit.write(root/(name+'.csv'),rows)
    keys = [dict(zip(audit.KEY,k)) for k in sorted({tuple(row[f] for f in audit.KEY)
                                                  for row in left+right})]
    audit.write(root/'inventory.csv',keys)
    (root/'observations.json').write_text(json.dumps(observations,sort_keys=True)+'\n')


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def predict(root):
    obs=json.loads((root/'observations.json').read_text())
    keys=[tuple(row[f] for f in audit.KEY) for row in read(root/'inventory.csv')]
    if len(keys)!=len(obs) or {k[0] for k in keys}!=obs.keys():
        raise ValueError('Inventory mismatch')
    allowed=set(keys)
    a,b=(audit.load(root/name,allowed) for name in ('a.csv','b.csv'))
    results=[]
    for key in keys:
        ident,_,digest,scope=key
        if scope not in SCOPES or digest!=sha(json.dumps(obs[ident],sort_keys=True)):
            raise ValueError('Changed observation or scope')
        status,why=audit.assess(scope,obs[ident],a.get(key),b.get(key))
        results.append(dict(case=ident,status=status,reason=why))
    return results


def run(root,out):
    predictions=predict(root)
    out.mkdir(parents=True)
    audit.write(out/'predictions.csv',predictions)
    labels=read(root/'labels.csv')
    pred={r['case']:r['status'] for r in predictions}
    if len(labels)!=len(pred) or {r['case'] for r in labels}!=pred.keys():
        raise ValueError('Invalid scoring inventory')
    stats={}
    for row in labels:
        actual=pred[row['case']]
        for section in ['overall','variant/'+row['variant'],'scope/'+row['scope'],
                        'scenario/'+row['scenario'],'layout/'+row['layout']]:
            s=stats.setdefault(section,Counter())
            s['cases']+=1
            s['review_rule_matches']+=int(actual==row['expected_review'])
            s['abstentions']+=int(actual==UNKNOWN)
            s['scenario_matches']+=int(actual==row['scenario'])
            s['wrong_conclusive']+=int(actual not in (UNKNOWN,row['scenario']))
    (out/'summary.json').write_text(json.dumps(stats,indent=2,sort_keys=True)+'\n')
    lines=['# Synthetic interaction review benchmark','',
           'Rule agreement measures implementation behavior. Scenario agreement measures agreement with the generated scenario. Neither measures real vulnerability detection.',
           '', '| Group | Cases | Rule matches | Scenario matches | Wrong conclusive | Inconclusive |',
           '|---|---:|---:|---:|---:|---:|']
    for name in ['overall',*sorted(set(stats)-{'overall'})]:
        s=stats[name]
        lines.append(f"| {name} | {s['cases']} | {s['review_rule_matches']} | {s['scenario_matches']} | {s['wrong_conclusive']} | {s['abstentions']} |")
    (out/'report.md').write_text('\n'.join(lines)+'\n')
    print(stats['overall'])
    return stats


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--generate',action='store_true')
    args=parser.parse_args()
    if args.generate:
        generate(args.dataset)
    overall=run(args.dataset,args.out)['overall']
    raise SystemExit(int(overall['review_rule_matches']!=overall['cases']))

from collections import Counter
import json
from repair import RULES


def rate(n,d):
    return dict(n=n,total=d,value=n/d if d else None)


def metrics(rows):
    c = Counter((r['expected'] in ('reached','violated'),r['observed'] in ('reached','violated'))
                for r in rows if r['observed']!='inconclusive')
    tp,tn,fp,fn = (c[k] for k in [(True,True),(False,False),(False,True),(True,False)])
    return dict(tp=tp,tn=tn,fp=fp,fn=fn,coverage=rate(sum(c.values()),len(rows)),
                inconclusive=len(rows)-sum(c.values()),precision=rate(tp,tp+fp),recall=rate(tp,tp+fn),
                specificity=rate(tn,tn+fp),fpr=rate(fp,fp+tn),fnr=rate(fn,tp+fn),
                f1=rate(2*tp,2*tp+fp+fn))


def report(out, rows, repair, details, read):
    records = []
    for name, labels, trials, source in [
        ('preferences','cases.csv','pilot-runs.csv','pilot.html'),
        ('workflows','workflows.csv','workflow-runs.csv','workflows.html')]:
        cases = {r['id']:r for r in read(out/'ui'/labels)}
        raw = read(out/'ui'/trials) if (out/'ui'/trials).exists() else []
        for r in rows:
            if r['suite']!=name:
                continue
            c = cases[r['id']]
            prop,edge = (('Preview leaves saved preference intact until save',c['dependency'])
                         if name=='preferences' else RULES[c['family']][2:])
            records.append(dict(r,source='ui/'+source,property=prop,dependency=edge,
                                split=c['split'],trials=[t for t in raw if t['id']==r['id']]))
    comp = [r for r in rows if r['suite']=='composition']
    for i,(r,(c,p)) in enumerate(zip(comp,details)):
        path = c['path'].split('>')
        records.append(dict(r,source='page.html#trial',property='Preview cannot commit badge color',
                            dependency=c['edge'],documented=path,prediction=p,
                            kind='individual' if len(path)==1 else
                            'homogeneous' if len(set(path))==1 else 'heterogeneous',
                            trial_index=i,split='reference'))
    scores = {s:metrics([r for r in records if r['suite']==s]) for s in {r['suite'] for r in rows}}
    for kind in ('individual','homogeneous','heterogeneous'):
        scores[kind] = metrics([r for r in records if r.get('kind')==kind])
    scores['cooccurrence'] = metrics([dict(r,observed='reached' if r['prediction']['path'] else 'blocked')
                                     for r in records if 'prediction' in r and r['observed']!='inconclusive'] +
                                    [r for r in comp if r['observed']=='inconclusive'])
    positives = [r for r in records if r['expected']=='reached']
    scores['path_agreement'] = rate(sum(r['prediction']['path'].split('>')==r['documented']
                                        and r['passed'] for r in positives),len(positives))
    edges = [(r,i) for r in positives for i in range(len(r['documented'])-1)]
    scores['link_agreement'] = rate(sum(r['passed'] and
        f"{i}>{i+1}:"+('skipped' if r['dependency']=='control' else 'changed')
        in r['prediction']['links'].split(',') for r,i in edges),len(edges))
    for r in records:
        r['confidence'] = 'unknown' if r['observed']=='inconclusive' else 'three matching fixture trials'
    (out/'evidence.json').write_text(json.dumps(records,indent=2))
    lines = ['# Synthetic integrity checks','',f"Workflow repair **{repair['status']}**",
             '', '| Suite | TP | TN | FP | FN | Unknown |','|---|---:|---:|---:|---:|---:|']
    for name,m in sorted(scores.items()):
        if 'tp' in m:
            lines.append('| '+name+' | '+' | '.join(str(m[k]) for k in ('tp','tn','fp','fn','inconclusive'))+' |')
    lines += ['', 'See summary.json for denominators and environment.json for source hashes.',
              '', '| Case | Dependency | Variant | Expected | Observed |','|---|---|---|---|---|']
    lines.extend('| '+' | '.join(r[k] for k in ('id','dependency','variant','expected','observed'))+' |' for r in records)
    (out/'report.md').write_text('\n'.join(lines)+'\n')
    return scores

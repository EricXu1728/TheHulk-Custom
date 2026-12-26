"""Extended local badge tests. No changes to the reference detector."""
import argparse
import copy
import hashlib
import importlib.util
import json
import subprocess
from collections import Counter
from pathlib import Path

from evidence_review import COMP, reference, review, canonical


def module(name):
    spec = importlib.util.spec_from_file_location(name, COMP/(name+'.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


suite = module('suite')


def inventory():
    for n in (5,8,16):
        for pattern,cycle in [('repeat',['form']),('alternating',['explicit','inherited']),
                              ('rotating',list(suite.KINDS))]:
            for shift in range(4):
                path = [cycle[i%len(cycle)] for i in range(n)]
                edges = [suite.EDGES[(i+shift)%4] for i in range(n-1)]
                for mode,cut in [('linked',-1),('guard',-1),('other',-1),
                                 ('cut',1),('cut',n//2),('cut',n-1)]:
                    yield dict(id=f'{n}-{pattern}-{shift}-{mode}-{cut}',path=path,
                               edges=edges,mode=mode,cut=cut)


def render(cases):
    source = (COMP/'page.html').read_text().split('(async () => {')[0]
    for old,new in [('switch(c.edge)', 'switch(c.edges[i-1])'),
                    ('if(c.edge==="state")','if(c.edges[i]==="state")'),
                    ('/*CASES*/[]',json.dumps(cases))]:
        if source.count(old)!=1:
            raise ValueError('Badge fixture changed')
        source = source.replace(old,new)
    return source + """
const widget = read;
let reads;
read = (kind,value,index) => { reads.push(kind); return widget(kind,value,index); };
(async () => {
  const results = [];
  for (const c of cases) {
    reads = [];
    const base = await trial(c);
    const observed = reads;
    const removals = [];
    for (let i=0;i<c.path.length;i++) {
      reads = [];
      removals.push(await trial(c,i));
    }
    results.push({id:c.id, trial:{base,reads:observed,removals}});
  }
  document.getElementById('results').textContent = JSON.stringify(results);
})();
</script>
"""


def classify(t):
    try:
        return reference.analyze(**t)
    except Exception as err:
        return dict(verdict='error',error=type(err).__name__)


def faults(t):
    # One fault in the third profile. The other two remain untouched.
    for name,path,value in [
        ('unknown_read',('reads',0),'unknown'),
        ('wrong_known_read',('reads',0),'named' if t['reads'][0]!='named' else 'form'),
        ('boolean_index',('base','executed',0),False),
        ('string_saved',('base','saved'),'false'),
        ('failed_save',('base','saved'),False),
        ('missing_removals',('removals',),[]),
        ('invalid_color',('base','stages',0),'red'),
        ('null_calls',('base','calls'),None),
        ('null_stages',('base','stages'),None),
        ('duplicate_index',('base','executed'),[0,0]),
        ('missing_before',('base','before'),...),
        ('empty_reads',('reads',),[])]:
        altered = copy.deepcopy(t)
        obj = altered
        for key in path[:-1]:
            obj = obj[key]
        if value is ...:
            del obj[path[-1]]
        else:
            obj[path[-1]]=value
        yield name,altered


def score(cases,profiles,out):
    if len(profiles)!=3 or any([r['id'] for r in p]!=[c['id'] for c in cases] for p in profiles):
        raise ValueError('Incomplete or reordered browser run')
    clean, corrupt = [], []
    for c,*records in zip(cases,*profiles):
        trials = [r['trial'] for r in records]
        preds = list(map(classify,trials))
        actual,reason = review(trials,preds)
        expected = 'reached' if c['mode']=='linked' else 'blocked'
        # Independent UI contract for the generated cases, including ordinary save.
        valid = all(t['base']['before']==('green' if expected=='reached' else 'blue')
                    and t['base']['saved'] and all(a['saved'] and a['before']=='blue'
                    for a in t['removals']) for t in trials)
        clean.append(dict(id=c['id'],expected=expected,actual=actual,reason=reason,
                          ui_valid=valid,passed=valid and actual==expected))
        for fault,t in faults(trials[2]):
            p = classify(t)
            verdict,why = review(trials[:2]+[t],preds[:2]+[p])
            common,_ = review([t]*3,[p]*3)
            corrupt.append(dict(id=c['id'],fault=fault,single=p['verdict'],
                                reviewed=verdict,common=common,reason=why,passed=verdict=='inconclusive'))
    suite.dump(out/'clean.csv',clean)
    suite.dump(out/'faults.csv',corrupt)
    return dict(clean=len(clean),passed=sum(r['passed'] for r in clean),
                clean_verdicts=Counter(r['actual'] for r in clean),
                corrupted=len(corrupt),single=Counter(r['single'] for r in corrupt),
                reviewed=Counter(r['reviewed'] for r in corrupt),
                common_conclusive=Counter(r['fault'] for r in corrupt if r['common']!='inconclusive'),
                unsafe_acceptances=sum(not r['passed'] for r in corrupt))


def main(out):
    out.mkdir(parents=True)
    cases=list(inventory())
    page=out/'badge.html'
    page.write_text(render(cases))
    profiles=[]
    for i in range(3):
        profiles.append(suite.browser(page))
        (out/f'trials-{i+1}.json').write_text(canonical(profiles[-1]))
    result=score(cases,profiles,out)
    result['chrome']=subprocess.check_output(['google-chrome','--version'],text=True).strip()
    result['page_sha256']=hashlib.sha256(page.read_bytes()).hexdigest()
    print(json.dumps(result,indent=2))
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    return int(result['passed']!=len(cases) or result['unsafe_acceptances']>0)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    raise SystemExit(main(parser.parse_args().out.resolve()))

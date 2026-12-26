"""Build and verify the isolated color-widget composition suite."""
import argparse
import csv
import hashlib
import html
import itertools
import json
import re
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = ('named','explicit','inherited','form')
EDGES = ('data','control','state','deferred')

def paths():
    for k in KINDS:
        yield (k,)
    yield from itertools.product(KINDS,repeat=2)
    for i,k in enumerate(KINDS):
        yield (k,KINDS[(i+1)%4],k)
        yield KINDS[i:]+KINDS[:i]

def inventory():
    for path in paths():
        for edge in EDGES if len(path)>1 else ('none',):
            group = '-'.join((*path,edge))
            for mode,cut in [('linked',-1),('guard',-1),('other',-1)]+[
                    ('cut',i) for i in range(1,len(path))]:
                key = group+'-'+mode+(str(cut) if cut>0 else '')
                yield dict(id=key,group=group,path=list(path),edge=edge,mode=mode,cut=cut,
                           expected='reached' if mode=='linked' else 'blocked')

def check(c,r):
    linked = c['expected']=='reached'
    n = len(c['path'])
    stop = c['cut'] if c['cut']>0 else n
    if r['executed']!=list(range(stop if c['edge']=='control' else n)):
        return 'unexpected stage execution'
    if r['stages']!=['green']*stop+['blue']*(n-stop):
        return 'stage mismatch'
    if r['calls']!=(['green'] if linked else []) or r['before']!=('green' if linked else 'blue'):
        return 'sink mismatch'
    if not r['saved']:
        return 'save failed'
    if len(r['ablations'])!=(n if linked else 0):
        return 'ablation count'
    for i,a in enumerate(r['ablations']):
        active = range(i if c['edge']=='control' else n)
        if a['executed']!=[j for j in active if j!=i]:
            return 'ablation execution mismatch'
        if a['calls'] or a['before']!='blue' or not a['saved'] or a['stages']!=['green']*i+['blue']*(n-i):
            return 'ablation failed'
    return 'pass'

def render(cases):
    inputs=[{k:c[k] for k in ('id','path','edge','mode','cut')} for c in cases]
    return (HERE/'page.html').read_text().replace('/*CASES*/[]',json.dumps(inputs))

def browser(page):
    with tempfile.TemporaryDirectory() as tmp:
        p=subprocess.run(['google-chrome','--headless','--disable-gpu','--disable-background-networking',
                          '--no-first-run',f'--user-data-dir={tmp}','--dump-dom',page.as_uri()],
                         capture_output=True,text=True,check=True,timeout=90)
        m=re.search(r'<pre id="results">(.+?)</pre>',p.stdout,re.S)
        if not m:
            raise RuntimeError('No complete browser record')
        return json.loads(html.unescape(m[1]))

def dump(path,rows):
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True)
    cases=list(inventory())
    page=out/'batch.html'
    page.write_text(render(cases))
    dump(out/'manifest.csv',[dict(c,path='>'.join(c['path'])) for c in cases])
    version=subprocess.check_output(['google-chrome','--version'],text=True).strip()
    print(version,len(cases),flush=True)
    records=[]
    for rep in range(1,4):
        rows=browser(page)
        if [r['id'] for r in rows]!=[c['id'] for c in cases]:
            raise RuntimeError('Incomplete or misordered results')
        (out/f'raw-{rep}.json').write_text(json.dumps(rows))
        for c,r in zip(cases,rows):
            records.append(dict(id=c['id'],repetition=rep,upstream=r['stages'][0],
                executed='>'.join(map(str,r['executed'])),stages='>'.join(r['stages']),calls=len(r['calls']),before=r['before'],
                saved=r['saved'],ablations=len(r['ablations']),status=check(c,r)))
        print(rep, sum(r['status']!='pass' for r in records),'cumulative failures',flush=True)
    dump(out/'observations.csv',records)
    meta=dict(browser=version,repetitions=3,cases=len(cases),
              hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in (Path(__file__),HERE/'page.html',page,out/'manifest.csv')})
    (out/'environment.json').write_text(json.dumps(meta,indent=2)+'\n')
    if any(r['status']!='pass' for r in records):
        raise SystemExit(1)

if __name__=='__main__':
    main()

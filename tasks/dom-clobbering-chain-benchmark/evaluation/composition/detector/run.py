"""Exercise the local composition fixture. No URL or external page inputs."""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from detect import analyze

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import suite

# Exercise every bypass on every case. The original driver only does so on positives.
DRIVER = """
const readWidget=read;
let reads=[];
read=function(kind,value,index) {
  reads.push(kind);
  return readWidget(kind,value,index);
};
(async () => {
  const rows=[];
  for(const c of cases) {
    reads=[];
    const base=await trial(c);
    const observed=reads;
    const removals=[];
    for(let i=0;i<base.stages.length;i++){
      reads=[];
      removals.push(await trial(c,i));
    }
    rows.push({base,removals,reads:observed});
  }
  document.getElementById("results").textContent=JSON.stringify(rows);
})();
</script>
"""

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    out=parser.parse_args().out.resolve()
    out.mkdir(parents=True)
    cases=list(suite.inventory())
    inputs=[dict(c,id=str(i)) for i,c in enumerate(cases)]
    prefix,marker,_=suite.render(inputs).partition('(async () => {')
    if not marker:
        raise ValueError('Unexpected fixture driver')
    page=out/'trials.html'
    page.write_text(prefix+DRIVER)
    predictions=[]
    for rep in range(1,4):
        rows=suite.browser(page)
        if len(rows)!=len(cases):
            raise ValueError('Incomplete run')
        (out/f'evidence-{rep}.json').write_text(json.dumps(rows))
        predictions.append([analyze(**row) for row in rows])
    (out/'predictions.json').write_text(json.dumps(predictions))
    with (HERE.parent/'manifest.csv').open() as f:
        truth={r['id']:r for r in csv.DictReader(f)}
    if len(truth)!=len(cases) or set(truth)!={c['id'] for c in cases}:
        raise ValueError('Inventory mismatch')
    result=[]
    for case,repeat in zip(cases,zip(*predictions)):
        expected=truth[case['id']]
        pred=repeat[0].copy()
        stable=all(p==pred for p in repeat)
        if not stable:
            pred['verdict']='inconclusive'
        matches=pred['verdict']==expected['expected']
        if expected['expected']=='reached':
            matches &= pred['path']==expected['path']
        result.append(dict(id=case['id'],**pred,stable=stable,expected=expected['expected'],passed=matches))
    suite.dump(out/'results.csv',result)
    counts=Counter((r['expected'],r['verdict']) for r in result)
    summary=dict(cases=len(result),profiles=len(predictions),passed=sum(r['passed'] for r in result),
                 unstable=sum(not r['stable'] for r in result),
                 positives=counts['reached','reached'],negatives=counts['blocked','blocked'],
                 false_signals=counts['blocked','reached'],misses=counts['reached','blocked'],
                 inconclusive=sum(r['verdict']=='inconclusive' for r in result),
                 removals_per_profile=sum(len(r['removals']) for r in rows))
    print(json.dumps(summary,indent=2))
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    if summary['passed']!=len(cases):
        raise SystemExit(1)

if __name__=='__main__':
    main()

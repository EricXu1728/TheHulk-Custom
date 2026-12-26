"""Local fixture validation. Never modifies the benchmark or scans a URL."""
import argparse
import time
import resource
from repair import repair
from report import report as report_results

TIMES = {}
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESIGN = HERE.parents[2] / 'benchmark-design'
EVAL = HERE.parent / 'dom-clobbering-chain-benchmark/evaluation'
COMP = EVAL / 'composition'


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def ui_results(name, labels, trials):
    groups = defaultdict(list)
    for r in trials:
        groups[r['id']].append(r)
    if not labels or len(labels)!=len({r["id"] for r in labels}) or not groups.keys()<={r['id'] for r in labels}:
        raise ValueError(f'{name} inventory mismatch')
    rows = []
    for c in labels:
        reps = groups[c['id']]
        states = {r['observed_property'] for r in reps}
        complete = sorted(r['repetition'] for r in reps)==['1','2','3']
        stable = len(states)==1 and len({r['evidence'] for r in reps})==1
        functional = all(r['normal_behavior']=='True' and r['startup']=='ok' for r in reps)
        actual = next(iter(states)) if complete and stable and functional and states <= {'preserved','violated'} and all(r['evidence'] for r in reps) else 'inconclusive'
        ok = actual==c['expected'] and all(r['status']=='pass' for r in reps)
        rows.append(dict(suite=name,id=c['id'],family=c['family'],group=c['pair_id'],
                         variant=c['variant'],expected=c['expected'],observed=actual,passed=ok))
    return rows


def matched(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row['suite'],row['group']].append(row)
    checks = []
    for (suite,group),batch in groups.items():
        ref = 'linked' if suite=='composition' else 'shared'
        refs = [r for r in batch if r['variant']==ref]
        if len(refs)!=1 or len(batch)<2:
            raise ValueError('Missing reference or controls '+group)
        controls = [r for r in batch if r['variant']!=ref]
        safe = 'blocked' if suite=='composition' else 'preserved'
        eligible = refs[0]['expected'] in ('violated','reached')
        ok = refs[0]['passed'] and all(r['passed'] and r['observed']==safe for r in controls)
        checks.append(dict(suite=suite,group=group,reference=refs[0]['observed'],
                           eligible=eligible,controls=len(controls),passed=ok))
    return checks


def invoke(script, args, log):
    start = time.monotonic()
    with log.open('w') as stream:
        try:
            proc = subprocess.run([sys.executable,'-B',str(script),*args],stdout=stream,
                              stderr=subprocess.STDOUT,timeout=360)
        except subprocess.TimeoutExpired:
            stream.write("Driver timed out")
            TIMES[log.stem] = time.monotonic()-start
            return 124
    TIMES[log.stem] = time.monotonic()-start
    return proc.returncode


def run(out):
    work = out/'ui'
    work.mkdir()
    files = ['pilot.py','pilot.html','workflows.html','cases.csv','workflows.csv','runs.csv']
    for name in files:
        shutil.copyfile(DESIGN/name,work/name)
    inputs = [DESIGN/name for name in files]+[COMP/n for n in
              ('manifest.csv','page.html','suite.py','detector/run.py','detector/detect.py')]
    inputs.extend(HERE.glob('*.py'))
    meta = dict(git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=HERE,text=True).strip(),
                python=sys.version,chrome=subprocess.check_output(['google-chrome','--version'],text=True).strip(),
                hashes={str(p.relative_to(HERE.parents[2])):hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in inputs})
    (out/'environment.json').write_text(json.dumps(meta,indent=2)+'\n')
    rows = []
    errors = []
    for name,labels,report,flags in [('preferences','cases.csv','pilot-runs.csv',[]),
            ('workflows','workflows.csv','workflow-runs.csv',['--workflows'])]:
        if invoke(work/'pilot.py',flags,out/(name+'.log')):
            errors.append(name)
        rows.extend(ui_results(name,read(work/labels),read(work/report) if (work/report).exists() else []))
    if invoke(COMP/'detector/run.py',[str(out/'composition')],out/'composition.log'):
        errors.append('composition')
    cases = read(COMP/'manifest.csv')
    path = out/'composition/results.csv'
    results = read(path) if path.exists() else [
        dict(id=c['id'],verdict='inconclusive',stable='False',passed='False',path='',links='') for c in cases]
    if [r['id'] for r in cases]!=[r['id'] for r in results]:
        raise ValueError('Composition inventory mismatch')
    for c,r in zip(cases,results):
        rows.append(dict(suite='composition',id=c['id'],family=c['edge'],group=c['group'],
                         variant=c['mode'],expected=c['expected'],observed=r['verdict'],
                         passed=r['passed']=='True' and r['stable']=='True' and r['verdict']==c['expected']))
    checks = matched(rows)
    write(out/'cases.csv',rows)
    write(out/'groups.csv',checks)
    summary = {}
    for suite in sorted({r['suite'] for r in rows}):
        subset = [r for r in rows if r['suite']==suite]
        eligible = [r for r in checks if r['suite']==suite and r['eligible']]
        summary[suite] = dict(cases=len(subset),passed=sum(r['passed'] for r in subset),
                              observed=dict(Counter(r['observed'] for r in subset)),
                              eligible_groups=len(eligible),verified_groups=sum(r['passed'] for r in eligible))
    saved = EVAL/'runs/paired'
    if saved.exists():
        with (out/'historical.md').open('w') as f:
            subprocess.run([sys.executable,'-B',str(EVAL/'control_report.py'),str(saved)],
                           stdout=f,check=True)
    try:
        patch = repair(out, rows, read, invoke, write, ui_results)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        patch = dict(status='inconclusive',error=str(exc))
    if patch['status']!='verified':
        errors.append('repair')
    scores = report_results(out, rows, patch, list(zip(cases,results)), read)
    result = dict(metrics=scores,repair=patch,seconds=TIMES,
                  max_child_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,live=summary, historical_report=(out/'historical.md').exists(), errors=errors)
    print(out/'report.md',errors)
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    return int(bool(errors) or not all(r['passed'] for r in checks))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    output=parser.parse_args().output.resolve()
    output.mkdir(parents=True)
    sys.exit(run(output))

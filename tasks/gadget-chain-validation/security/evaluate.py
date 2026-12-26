"""Reconcile existing local benchmark records without opening a browser."""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3]
EVAL = HERE.parents[1]/'dom-clobbering-chain-benchmark/evaluation'
DESIGN = WORK/'benchmark-design'
COLLECTION = WORK/'data/dom-clobbering-collection/README.md'
sys.path.insert(0, str(DESIGN/'evaluation'))
import score

CATEGORIES = {
    'SINK-TO-SCRIPT-SRC':'script resource',
    'SINK-TO-SCRIPT-TEXT':'script text',
    'SINK-TO-EVAL':'code interpretation',
    'SINK-TO-FUNCTION':'code interpretation',
    'SINK-TO-DOCUMENT-WRITE':'HTML interpretation',
    'SINK-TO-DOM-ELEMENT-INNERHTML':'HTML interpretation',
    'SINK-TO-INSERTADJACENTHTML':'HTML interpretation',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def catalog(text):
    section = text.split('## DOM Clobbering Gadgets\n',1)[1].split('\n## ',1)[0]
    rows = []
    for line in section.splitlines():
        name = re.match(r'^\|\s*\[([^]]+)\]',line)
        if not name:
            continue
        fields = line.strip().strip('|').split('|')
        for cve in sorted(set(re.findall(r'\bCVE-\d{4}-\d{4,}\b', fields[-1]))):
            rows.append(dict(library=name[1],listed_version=fields[2].strip(),
                             identifier=cve,listed_status=fields[-2].strip()))
    if not rows:
        raise ValueError('No catalog associations found')
    return rows


def observation(folder, row, budget):
    records = []
    files = {}
    try:
        if row['status'] not in ('observed','no_flow') or int(row['rounds']) != budget or budget<1:
            raise ValueError('incomplete run')
        for i in range(budget):
            path = folder/f'trace-{i}.json'
            files[path.name] = digest(path)
            events = json.loads(path.read_text())
            if not isinstance(events,list):
                raise ValueError('invalid trace')
            for event in events:
                if not isinstance(event,dict) or not all(isinstance(event.get(k),str)
                    and event[k].strip() for k in ('sourceReason','sinkReason')):
                    raise ValueError('missing reason')
                source = event['sourceReason']
                sink = event['sinkReason']
                records.append(dict(round=i,source=source if source=='SOURCE-FROM-WINDOW' else 'other',
                                    category=CATEGORIES.get(sink,'other')))
        if len(records)!=int(row['flows']) or bool(records)!=(row['status']=='observed'):
            raise ValueError('flow count or status mismatch')
    except (ValueError, OSError, TypeError, KeyError) as error:
        return dict(status='inconclusive',reason=str(error),records=[],hashes=files)
    counts = [Counter((r['source'],r['category']) for r in records if r['round']==i)
              for i in range(budget)]
    return dict(status='recorded' if records else 'no_record',records=records,hashes=files,
                same_category_counts=all(c==counts[0] for c in counts) if budget>1 else None)


def evaluate(base, paired):
    inventory = score.load(DESIGN/'inventory.csv')
    rows = score.load(base/'results.csv')
    if not inventory or rows.keys()!=inventory.keys():
        raise ValueError('Seeded inventory mismatch')
    meta = json.loads((base/'run.json').read_text())
    evidence = {}
    for key,r in rows.items():
        original = WORK/inventory[key]['source']
        if digest(original)!=inventory[key]['sha256'] or digest(original)!=r['source_sha256']:
            raise ValueError('Source mismatch '+key)
        pages = list((base/key).glob('chain_*.html'))
        if len(pages)!=1 or digest(pages[0])!=r['tested_sha256']:
            raise ValueError('Tested revision mismatch '+key)
        evidence[key] = dict(source_sha256=r['source_sha256'],tested_sha256=r['tested_sha256'],
                             **observation(base/key,r,meta['rounds']))
    labels = score.load(base/'labels.csv')
    verdicts = score.load(base/'verdicts.csv')
    if labels.keys()!=rows.keys() or verdicts.keys()-rows.keys():
        raise ValueError('Review inventory mismatch')
    for key,label in labels.items():
        if label['sha256']!=rows[key]['tested_sha256']:
            raise ValueError('Review refers to different page '+key)
        if key in verdicts:
            v = verdicts[key]
            path = (base/v['evidence']).resolve()
            if (v['revision']!=meta['revision'] or not path.is_relative_to(base.resolve())
                    or not path.is_file() or v['sha256']!=label['sha256']):
                raise ValueError('Invalid review evidence '+key)
    usable = {k:v for k,v in verdicts.items() if evidence[k]['status']!='inconclusive'}
    score.evaluate(labels,verdicts)  # Validate even reviews excluded for incomplete traces.
    metrics = score.evaluate(labels,usable)
    events = [r for case in evidence.values() for r in case['records']]
    seeded = dict(revision=meta['revision'],cases=len(rows),entries=len(events),
                  matching_round_counts=sum(c.get('same_category_counts') is True for c in evidence.values()),
                  status=Counter(c['status'] for c in evidence.values()),
                  categories=Counter(e['category'] for e in events),
                  sources=Counter(e['source'] for e in events),
                  per_round=Counter(str(e['round']) for e in events))
    controls = score.load(paired/'controls.csv')
    pairs = {}
    expected = {f+'-'+s for f in ('named','explicit','mixed','inherited') for s in ('reference','control')}
    if controls.keys()!=expected:
        raise ValueError('Control inventory mismatch')
    cm = json.loads((paired/'run.json').read_text())
    for key,r in controls.items():
        if digest(paired/key/(key+'.html'))!=r['tested_sha256']:
            raise ValueError('Changed control '+key)
        obs = observation(paired/key,r,1)
        outcome = 'changed' if key.endswith('-reference') else 'preserved'
        valid = r['browser']==r['expected']==outcome and cm['rounds']==1
        pairs[key]=dict(browser=r['browser'],expected=outcome,sha256=r['tested_sha256'],
                        signal=obs['status'] if valid else 'inconclusive',trace=obs)
    calibration = {}
    for outcome in ('changed','preserved'):
        group = [p for p in pairs.values() if p['expected']==outcome]
        calibration[outcome]=dict(total=len(group),counts=Counter(p['signal'] for p in group))
    refs = catalog(COLLECTION.read_text())
    inputs = [Path(__file__), Path(score.__file__),COLLECTION,DESIGN/'inventory.csv',
              base/'labels.csv',base/'verdicts.csv',base/'results.csv',base/'run.json',
              paired/'controls.csv',paired/'run.json']
    return dict(seeded=seeded,review=metrics,calibration=calibration,control_revision=cm['revision'],
                catalog_rows=len(refs),distinct_ids=len({r['identifier'] for r in refs}),
                inputs={str(p.relative_to(WORK)):digest(p) for p in inputs}),evidence,pairs,refs


def main(out):
    summary, evidence, pairs, refs = evaluate(EVAL/'runs/baseline',EVAL/'runs/paired')
    s,m = summary['seeded'],summary['review']
    lines = ['# Security evidence review','',
             f"**{m['reviewed']}/{m['cases']} seeded pages independently labeled.** "
             f"Chain verdicts scored on {m['scored']} pages. Missing labels cannot establish safety.",
             '',f"Scanner revision `{s['revision']}` recorded {s['entries']} entries "
             f"across {s['cases']} seeded pages. Repeated rounds count separately.",
             '', f"Matching source and destination category counts across rounds on {s['matching_round_counts']}/{s['cases']} pages. "
             "These counts cannot establish distinct chains or JavaScript execution.",
             '', '| Recorded destination category | Entries |','|---|---:|']
    lines.extend(f'| {k} | {v} |' for k,v in sorted(s['categories'].items()))
    lines += ['','## Matched browser controls','',
              '| Browser expectation | Flow recorded | No record | Inconclusive | Total |',
              '|---|---:|---:|---:|---:|']
    for k,v in summary['calibration'].items():
        c=v['counts']
        lines.append(f"| {k} | {c['recorded']} | {c['no_record']} | {c['inconclusive']} | {v['total']} |")
    lines += ['','These controls measure agreement with a color change. A quiet trace alone does not show safety.',
              '', '## Local disclosure catalog','',
              f"{len(refs)} library associations reference {summary['distinct_ids']} distinct CVE identifiers. "
              'No mapping to seeded pages or independently verified execution is assumed.']
    out.mkdir(parents=True,exist_ok=False)
    for name,obj in [('summary',summary),('observations',evidence),('controls',pairs)]:
        (out/f'{name}.json').write_text(json.dumps(obj,indent=2)+'\n')
    with (out/'catalog.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=refs[0])
        writer.writeheader()
        writer.writerows(refs)
    (out/'report.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)

"""Prepare a separate review for transformed pages, preserving manual decisions."""
import argparse
import csv
import json
import runpy
from pathlib import Path
from report import read_run

SCORER = Path(__file__).resolve().parents[4]/'benchmark-design/evaluation/score.py'

def prepare(path, columns, rows):
    if not path.exists():
        with path.open('x', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(columns.split())
            writer.writerows(rows)

def review(root):
    meta, rows = read_run(root)
    scorer = runpy.run_path(str(SCORER))
    prepare(root/'labels.csv', 'id sha256 expected reviewer_a reviewer_b basis',
            ((k,r['tested_sha256'],'unknown','','','') for k,r in rows.items()))
    prepare(root/'verdicts.csv', 'id sha256 revision verdict evidence',
            ((k,r['tested_sha256'],meta['revision'],'inconclusive',k+'/scan.log') for k,r in rows.items()))
    labels = scorer['load'](root/'labels.csv')
    verdicts = scorer['load'](root/'verdicts.csv')
    if labels.keys()!=rows.keys() or verdicts.keys()!=rows.keys():
        raise ValueError('Case sets differ')
    for k,r in rows.items():
        v = verdicts[k]
        if (labels[k]['sha256']!=r['tested_sha256'] or v['revision']!=meta['revision']
                or not (root/v['evidence']).is_file()):
            raise ValueError('Invalid review record '+k)
        if r['status']=='inconclusive' and v['verdict']!='inconclusive':
            raise ValueError('Incomplete scan '+k)
    return scorer['evaluate'](labels,verdicts)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    print(json.dumps(review(parser.parse_args().directory),indent=2))

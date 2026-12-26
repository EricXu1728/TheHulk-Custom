"""Run the notebook's safe local fixtures and retain raw observation evidence."""
import argparse, csv, hashlib, json, os, shutil, subprocess, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
WORK = REPO.parent

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def capture(ctx, dest, case, source):
    page = ctx['SAFE_DIR'] / source.name
    row = dict(id=case, source_sha256=digest(source), tested_sha256=digest(page),
               status='inconclusive', rounds='', flows='', attributed='', sinks='', seconds='')
    folder = dest / case
    folder.mkdir()
    shutil.copy(page, folder / page.name)
    start = time.monotonic()
    try:
        with (folder / 'scan.log').open('w') as log:
            proc = subprocess.run([str(ctx['SCAN']), f"http://127.0.0.1:{ctx['SITE_PORT']}/{page.name}", str(ctx['PROXY_PORT'])],
                                  cwd=REPO, env=dict(os.environ, HULK_MAX_ROUNDS=str(ctx['MAX_ROUNDS'])),
                                  stdout=log, stderr=subprocess.STDOUT, timeout=180)
        proc.check_returncode()
        line = next(x for x in (folder/'scan.log').read_text().splitlines() if 'Scan output: ' in x)
        summary = Path(line.split('Scan output: ')[1].strip())/'discovery-summary.json'
        shutil.copy(summary, folder)
        rounds = json.loads(summary.read_text())
        if not rounds:
            raise ValueError('No rounds')
        flows = []
        for i, r in enumerate(rounds):
            trace = Path(r['tracePath'])
            shutil.copy(trace, folder/f'trace-{i}.json')
            records = json.loads(trace.read_text())
            if not isinstance(records, list) or len(records) != r['taintFlowCount']:
                raise ValueError('Invalid trace')
            flows.extend(records)
        row.update(status='observed' if flows else 'no_flow', rounds=len(rounds), flows=len(flows),
                   attributed=sum(len(r['flowsFromInjectedTargets']) for r in rounds),
                   sinks='|'.join(sorted({f['sinkReason'] for f in flows if f.get('sinkReason')})))
    except Exception as e:
        (folder/'error.txt').write_text(repr(e))
    row['seconds'] = round(time.monotonic()-start, 2)
    return row

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--proxy', type=int, default=8901)
    args = parser.parse_args()
    dest = args.directory.resolve()
    os.chdir(WORK)
    notebook = HERE.parent/'benchmark.ipynb'
    cells = json.loads(notebook.read_text())['cells']
    ctx = {}
    def cell(i):
        exec(''.join(cells[i]['source']), ctx)
    cell(1)
    ctx['PROXY_PORT'] = args.proxy
    cell(4)
    cell(2)
    with (WORK/'benchmark-design/inventory.csv').open() as f:
        cases = [(r['id'], WORK/r['source'], r['sha256']) for r in csv.DictReader(f)]
    if any(p.parent != ctx['DATASET'] or digest(p) != sha for _,p,sha in cases):
        raise ValueError('Inventory differs from source fixtures')
    dest.mkdir(parents=True)
    meta = dict(revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
                notebook=digest(notebook), rounds=ctx['MAX_ROUNDS'], proxy=args.proxy, node=ctx['NODE_VERSION'])
    (dest/'run.json').write_text(json.dumps(meta,indent=2))
    cell(3)
    try:
        with (dest/'results.csv').open('w',newline='') as f:
            for i,(case,source,_) in enumerate(cases):
                row = capture(ctx,dest,case,source)
                if i == 0:
                    writer = csv.DictWriter(f,fieldnames=row)
                    writer.writeheader()
                writer.writerow(row)
                f.flush()
                print(case,row['status'],row['flows'],flush=True)
    finally:
        for server in (ctx['site_server'],ctx['sink_server']):
            server.shutdown()
            server.server_close()

if __name__ == '__main__':
    main()

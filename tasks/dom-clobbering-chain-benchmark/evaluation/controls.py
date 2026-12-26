"""Matched local badge-integrity controls. Only fixed plain color strings are used."""
import argparse
import csv
import json
import shutil
import subprocess
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from run import REPO, capture, digest

# Only the badge read differs within each pair.
READS = {
    'named': ('window.previewSwatch.textContent', 'saved.textContent'),
    'explicit': ('document.querySelector(".swatch").textContent',
                 'account.querySelector(".swatch").textContent'),
    'inherited': ('preferences.color', 'Object.hasOwn(preferences,"color") ? preferences.color : saved.textContent'),
    'mixed': ('combined.color', 'Object.hasOwn(combined,"color") ? combined.color : saved.textContent'),
}

def fixture(family, negative):
    setup = {
        'inherited': 'const preferences = Object.create({color:"green"});',
        'mixed': 'const combined = Object.create({color:document.querySelector(".swatch").textContent});',
    }.get(family,'')
    return f"""<!doctype html><meta charset="utf-8">
<section><span class="swatch" id="previewSwatch">green</span></section>
<section id="account"><span class="swatch">blue</span></section>
<output id="badge">blue</output><button id="save">Save</button>
<script>
(() => {{
 const account = document.getElementById("account");
 const saved = account.querySelector(".swatch");
 const badge = document.getElementById("badge");
 const preview = document.getElementById("previewSwatch");
 document.getElementById("save").onclick = () => {{
   saved.textContent = preview.textContent;
   badge.textContent = saved.textContent;
 }};
 {setup}
 badge.innerHTML = {READS[family][negative]};
 console.log("BADGE_READY", badge.textContent);
}})();
</script>
"""

CHECK = """<script>
const before = document.querySelector("#badge").textContent;
const sample = document.querySelector("#previewSwatch").textContent;
document.querySelector("#save").click();
document.title = [sample,before,document.querySelector("#badge").textContent].join("/");
</script>"""

def observe(page):
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp)/'probe.html'
        probe.write_text(page.read_text()+CHECK)
        result = subprocess.run(['google-chrome','--headless','--disable-background-networking',
            '--disable-gpu','--no-first-run',f'--user-data-dir={tmp}/profile','--dump-dom',probe.as_uri()],
            capture_output=True,text=True,timeout=25,check=True)
        for color in ('blue','green'):
            if f'<title>green/{color}/green</title>' in result.stdout:
                return 'preserved' if color=='blue' else 'changed'
        return 'inconclusive'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--proxy',type=int,default=8901)
    args = parser.parse_args()
    out = args.directory.resolve()
    out.mkdir(parents=True)
    meta = dict(revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
                browser=subprocess.check_output(['google-chrome','--version'],text=True).strip(),
                generator=digest(Path(__file__)), rounds=1)
    (out/'run.json').write_text(json.dumps(meta,indent=2))
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1',0),
            partial(SimpleHTTPRequestHandler,directory=tmp)) as server, (out/'controls.csv').open('w',newline='') as stream:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        ctx = dict(SCAN=REPO/'tasks/dom-clobbering-site-scan/scan.sh',MAX_ROUNDS=1,
                   PROXY_PORT=args.proxy,SAFE_DIR=Path(tmp),SITE_PORT=server.server_port)
        writer = None
        for family in READS:
            for negative in (False,True):
                case = family + ('-control' if negative else '-reference')
                page = Path(tmp)/(case+'.html')
                page.write_text(fixture(family,negative))
                expected = 'preserved' if negative else 'changed'
                observed = observe(page)
                row = dict(family=family,expected=expected,browser=observed,
                           **capture(ctx,out,case,page))
                if writer is None:
                    writer = csv.DictWriter(stream,fieldnames=row)
                    writer.writeheader()
                writer.writerow(row)
                stream.flush()
                print(case,observed,row['status'],row['sinks'],flush=True)
        server.shutdown()

if __name__ == '__main__':
    main()

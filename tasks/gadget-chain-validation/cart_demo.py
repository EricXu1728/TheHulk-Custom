"""Replay the two reviewed cart implementations with their original inputs."""
import csv
import json
from pathlib import Path

root = Path(__file__).resolve().parent
review = root/'runs/reviewed'


def build():
    with (review/'ui/workflows.csv').open() as f:
        cases = [dict(id=r['id'],args=json.loads(r['inputs']),target=int(r['required']))
                 for r in csv.DictReader(f) if r['family']=='cart' and r['variant']=='shared']
    cases.sort(key=lambda c:-c['args'][1])
    methods = []
    for version in ['ui','patched']:
        source = (review/version/'workflows.html').read_text()
        start = source.index('  cart(panel')
        methods.append('({'+source[start:source.index('  list(panel',start)]+'}).cart')
    return """<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>One click, how many items?</title>
<style>
body{font:17px/1.55 system-ui;background:#f3f5f7;color:#162941;max-width:750px;margin:7vh auto;padding:18px}
small{font-weight:700;letter-spacing:.1em}h1{line-height:1.1}
section{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:22px 0}
article{background:white;padding:20px;border-radius:14px}b{display:block;font-size:46px}
button,select{font:inherit;padding:10px;border-radius:8px;background:white;border:1px solid #bbc7d2;max-width:100%}
button{cursor:pointer}#add{background:#153660;color:white}button:disabled{opacity:.5}
[data-ok=true]{color:#007057}[data-ok=false]{color:#ac3616}
</style>
<small>SYNTHETIC CART / WORKFLOW REPLAY</small>
<h1>One click, how many items?</h1>
<select id="cases" aria-label="Recorded case"></select>
<p id="rule"></p>
<section aria-live="polite"><article>Original<b></b><span></span></article>
<article>Patched<b></b><span></span></article></section>
<button id="add">Add one item to both carts</button> <button id="reset">Reset</button>
<p id="note"></p>
<p>Each run sends one Add click to each version. Quantities exist only on this page. No order or payment is submitted.</p>
<script>
const data = """+json.dumps(cases)+""";
const carts = ["""+','.join(methods)+"""];
const menu=document.querySelector('select'), add=document.querySelector('#add');
data.forEach(c=>menu.add(new Option(c.id)));
function show(run){
  const {args,target}=data[menu.selectedIndex];
  document.querySelector('#rule').textContent='Starting quantity: '+args[0]+' · Component mounts: '+args[1]+' · Expected after one click: '+target;
  document.querySelectorAll('article').forEach((card,i)=>{
    const n=run?Number(carts[i](document.createElement('div'),'shared',args)[1]):args[0];
    card.querySelector('b').textContent=n;
    card.dataset.ok=run?String(n===target):'';
    card.querySelector('span').textContent=!run?'Starting quantity':n===target?'Correct quantity':(n-target)+' extra items';
  });
  add.disabled=run;
  document.querySelector('#note').textContent=args[1]>1?'The original keeps old click listeners when the component mounts again. The patch removes each previous listener.':'Single mount control. Both versions should add exactly one item.';
}
menu.onchange=document.querySelector('#reset').onclick=()=>show(false);
add.onclick=()=>show(true);
show(false);
</script>"""


if __name__=='__main__':
    out=root/'runs/localhost-demo/cart.html'
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(build())

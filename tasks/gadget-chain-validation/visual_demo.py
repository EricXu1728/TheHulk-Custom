"""Build an interactive version of the local badge experiment."""
from pathlib import Path
from localhost_demo import fixture_cases, render

def build():
    source = render(fixture_cases()).split('const widget = read;')[0]
    logic = source[source.index('const cases ='):source.index('  const before =')]
    return """<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>Badge preview experiment</title>
<style>
body{max-width:680px;margin:8vh auto;padding:18px;background:#f3f6fa;color:#182c44;font:17px/1.55 system-ui}
article{background:white;border:1px solid #d9e1ec;padding:24px;border-radius:18px}
button,select{padding:12px;border:1px solid #ced7e4;background:white;color:inherit;border-radius:9px;font:inherit;margin:4px}
button:enabled{cursor:pointer}button:disabled{opacity:.45}#preview{background:#182c44;color:white}
section{display:flex;gap:16px;margin:24px 0}section div{flex:1}
strong{display:block;padding:26px 8px;text-align:center;color:white;background:#205dc3;border-radius:12px;font-size:24px}
strong[data-color=green]{background:#087653}small{color:#456187}#status{font-weight:600}
</style>
<small>LOCAL EXPERIMENT / BADGE SETTINGS</small>
<h1>Can a preview change your saved badge?</h1>
<p>Preview should change only the left badge. The right badge should stay blue until you save.</p>
<article>
<label>Scenario <select id="mode"><option>0 · Linked</option><option>1 · Guarded</option><option>2 · Independent</option><option>3 · Interrupted</option></select></label>
<section><div>Preview<strong id="draft"></strong></div><div>Saved badge<strong id="account"></strong></div></section>
<button id="preview">Preview green</button><button id="confirm">Save</button><button id="reset">Reset</button>
<p id="status" role="status"></p><small id="trace"></small>
</article><div hidden id="mount"></div>
<script>
"use strict";
""" + logic + """
  return {badge,save,writes,stages};
}
const get = id => document.getElementById(id);
function paint(id,color){
  get(id).dataset.color=color;
  get(id).textContent=color;
}
function resetDemo(){
  mount.replaceChildren();
  paint('draft',BLUE); paint('account',BLUE);
  get('preview').disabled=false;
  get('confirm').disabled=true;
  get('confirm').onclick=null;
  get('status').textContent='Ready. No changes yet.';
  get('trace').textContent='';
}
get('mode').onchange=get('reset').onclick=resetDemo;
get('preview').onclick=async()=>{
  get('preview').disabled=true;
  paint('draft',GREEN);
  const {badge,save,writes,stages}=await trial(cases[get('mode').selectedIndex]);
  paint('account',badge.textContent);
  get('status').textContent=writes.length?'Unexpected change! The saved badge turned green before Save.':'Saved badge stayed blue, as expected.';
  get('trace').textContent='Stage colors: '+stages.join(' → ')+' · Writes before Save: '+writes.length;
  get('confirm').disabled=false;
  get('confirm').onclick=()=>{
    save.click();
    paint('account',badge.textContent);
    get('status').textContent='You explicitly saved green.';
    get('confirm').disabled=true;
  };
};
resetDemo();
</script>"""

if __name__=='__main__':
    folder=Path(__file__).resolve().parent/'runs/localhost-demo'
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'visual.html').write_text(build())

import tempfile
import unittest
from pathlib import Path
from visual_demo import build
from localhost_demo import visit

class TestVisual(unittest.TestCase):
    def test_clicks(self):
        script = """<pre id="results"></pre><script>
        (async()=>{
          const rows=[];
          for(let i=0;i<4;i++){
            get('mode').selectedIndex=i;
            get('mode').dispatchEvent(new Event('change'));
            get('preview').click();
            for(let j=0;j<12;j++) await Promise.resolve();
            const before=get('account').textContent;
            get('confirm').click();
            const saved=get('account').textContent;
            get('reset').click();
            rows.push([before,saved,get('account').textContent]);
          }
          get('results').textContent=JSON.stringify(rows);
        })()</script>"""
        with tempfile.TemporaryDirectory() as d:
            page=Path(d)/'test.html'
            page.write_text(build()+script)
            self.assertEqual(visit(page.as_uri()),[[color,'green','blue'] for color in ['green','blue','blue','blue']])

import tempfile
import unittest
from pathlib import Path
from localhost_demo import visit
from cart_demo import build


class Cart(unittest.TestCase):
    def test_recorded_cases(self):
        with tempfile.TemporaryDirectory() as d:
            page=Path(d)/'test.html'
            page.write_text(build()+"""<pre id="results"></pre><script>
            const rows={};
            data.forEach((c,i)=>{
              menu.selectedIndex=i; menu.dispatchEvent(new Event('change'));
              add.click();
              rows[c.id]=Array.from(document.querySelectorAll('b'),b=>Number(b.textContent));
            });
            document.querySelector('#results').textContent=JSON.stringify(rows);
            </script>""")
            self.assertEqual(visit(page.as_uri()),{
                'W-cart-triple-shared':[8,6], 'W-cart-remount-shared':[2,1],
                'W-cart-first-shared':[1,1], 'W-cart-existing-shared':[10,10]})

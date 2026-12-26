import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from localhost_demo import main, fetch, render, fixture_cases


class UrlTest(unittest.TestCase):
    def test_rejected(self):
        for url in ['https://localhost/', 'http://example.org/', 'http://u@localhost/', 'file:///tmp/test']:
            with self.assertRaises(ValueError):
                fetch(url,b'')

    def test_replay(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            handler=partial(SimpleHTTPRequestHandler,directory=d)
            with ThreadingHTTPServer(('127.0.0.1',0),handler) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True)
                thread.start()
                try:
                    url=f'http://localhost:{server.server_port}/badge.html'
                    page=root/'badge.html'
                    page.write_bytes(render(fixture_cases()).encode())
                    self.assertEqual(main(root/'valid',url),0)
                    result=json.loads((root/'valid/report.json').read_text())
                    self.assertEqual(result['source_url'],url)
                    self.assertEqual(len(result['results']),4)
                    page.write_bytes(b'<title>Other page</title>')
                    self.assertEqual(main(root/'other',url),2)
                finally:
                    server.shutdown()
                    thread.join()

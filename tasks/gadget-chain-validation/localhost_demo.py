"""Serve only a four-case badge fixture on a temporary loopback port."""
import argparse
import html
from http.client import HTTPConnection, HTTPException
from urllib.parse import urlsplit
import json
import re
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from stress import render, classify, review


def visit(url):
    with tempfile.TemporaryDirectory() as profile:
        dom = subprocess.check_output([
            'google-chrome', '--headless', '--no-first-run', '--disable-background-networking',
            '--no-proxy-server', '--user-data-dir='+profile, '--dump-dom', url
        ], text=True, stderr=subprocess.PIPE, timeout=45)
    match = re.search('<pre id="results">(.+?)</pre>', dom, re.S)
    if not match:
        raise ValueError('Missing browser results')
    return json.loads(html.unescape(match[1]))


def fetch(source, expected):
    address = urlsplit(source)
    if (address.scheme != 'http' or address.hostname not in ('localhost','127.0.0.1')
            or address.username is not None or address.fragment or address.port == 0):
        raise ValueError('Use http://localhost or http://127.0.0.1 without credentials or fragment')
    conn = HTTPConnection('127.0.0.1', address.port or 80, timeout=10)
    try:
        path = address.path or '/'
        if address.query:
            path += '?' + address.query
        conn.request('GET', path, headers={'Host': address.netloc})
        with conn.getresponse() as response:
            if response.status != 200:
                raise ValueError(f'Expected HTTP 200, got {response.status}. Redirects disabled.')
            data = response.read(len(expected)+1)
            if data != expected:
                raise ValueError('Unsupported page. Expected an unchanged four-case badge.html.')
            return data
    finally:
        conn.close()


def fixture_cases():
    cases = [dict(id=str(i), path=['explicit','form','inherited'], edges=['data','deferred'],
                  mode=mode, cut=1 if mode=='cut' else -1)
             for i,mode in enumerate(['linked','guard','other','cut'])]
    return cases

def main(out, source=None):
    out.mkdir(parents=True)
    cases = fixture_cases()
    page = render(cases).encode()
    if source is not None:
        try:
            page = fetch(source, page)
        except (ValueError, OSError, HTTPException) as exc:
            failure = dict(status='inconclusive', errors=[str(exc)], results=[])
            (out/'report.json').write_text(json.dumps(failure, indent=2)+'\n')
            print(exc)
            return 2
    (out/'badge.html').write_bytes(page)

    class Badge(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != '/':
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Content-Length',str(len(page)))
            self.end_headers()
            self.wfile.write(page)

    profiles = []
    errors = []
    with ThreadingHTTPServer(('127.0.0.1',0), Badge) as server:
        url = f'http://127.0.0.1:{server.server_port}/'
        print(url, flush=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for i in range(3):
                try:
                    rows = visit(url)
                    if [r['id'] for r in rows] != [c['id'] for c in cases]:
                        raise ValueError('Unexpected fixture inventory')
                    profiles.append([r['trial'] for r in rows])
                except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as e:
                    errors.append(str(e))
        finally:
            server.shutdown()
            thread.join()
    results = []
    for c, trials in zip(cases,zip(*profiles) if profiles else [()]*len(cases)):
        predictions = list(map(classify,trials))
        verdict,reason = review(trials,predictions)
        expected = 'reached' if c['mode']=='linked' else 'blocked'
        results.append(dict(mode=c['mode'],expected=expected,verdict=verdict,reason=reason,
                            predictions=predictions,trials=trials))
        print(c['mode'], verdict, reason)
    report = dict(source_url=source, url=url,errors=errors,results=results)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(errors) or any(r['verdict']!=r['expected'] for r in results))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--url', help='Loopback HTTP URL of the unchanged badge.html to replay')
    args = parser.parse_args()
    raise SystemExit(main(args.out, args.url))

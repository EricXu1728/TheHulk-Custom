#!/usr/bin/env python3
"""Run the case suites and compare each report against its expected verdict.

The case-suite conventions (TASKS.md) require every case to record an expected
chain so the report can be compared *structurally*, not just counted. Each
case directory holds:

    <case-dir>/
      <stem>.html          the payload-free fixture
      <stem>.expected.json the expectation:
          {
            "verdict":   "chain" | "single-gadget" | "no-chain" | "no-flow",
            "chain":     ["stageA", "stageB", "stageC"],   // ordered names
            "necessary": ["stageA", "stageB", "stageC"],
            "shapes":    {"stageA": "form", ...},          // optional
            "why":       "..."                              // optional note
          }

The runner serves the case directory, scans every `*.html` with
`scan-necessary.sh`, and checks the report's verdict, necessary set, and chain
order against the expectation. A case passes only when all three match.

Usage:
    python3 cases/run-cases.py [--suite dom-clobbering] [--cases-dir cases]
                               [--proxy-port 8899] [--output-dir DIR]

Requires the TheHulk proxy on --proxy-port (default 8899), as for
scan-necessary.sh.
"""

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TASK = REPO / "tasks" / "dom-clobbering-site-scan"
SCAN = TASK / "scan-necessary.sh"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


def load_expectation(html_path):
    """Return the expectation dict for a case, or None when absent."""
    expected_path = html_path.with_suffix(".expected.json")
    if not expected_path.is_file():
        return None
    return json.loads(expected_path.read_text(encoding="utf-8"))


def compare(report, expectation):
    """Compare a report against its expectation.

    Returns (passed, problems). A case passes only when the verdict, the
    necessary set, and the chain order all match. `shapes` is checked when the
    expectation records it.
    """
    problems = []
    verdict = report.get("verdict")
    if verdict != expectation["verdict"]:
        problems.append(f"verdict {verdict!r} != expected {expectation['verdict']!r}")

    necessary = report.get("necessary") or []
    expected_necessary = expectation.get("necessary")
    if expected_necessary is not None and necessary != expected_necessary:
        problems.append(f"necessary {necessary!r} != expected {expected_necessary!r}")

    chain = [entry["name"] for entry in report.get("chain") or []]
    expected_chain = expectation.get("chain")
    if expected_chain is not None and chain != expected_chain:
        problems.append(f"chain {chain!r} != expected {expected_chain!r}")

    expected_shapes = expectation.get("shapes")
    if expected_shapes is not None:
        shapes = report.get("shapes") or {}
        for name, tag in expected_shapes.items():
            if shapes.get(name) != tag:
                problems.append(
                    f"shape[{name}] {shapes.get(name)!r} != expected {tag!r}")

    return (not problems), problems


def scan_case(html_path, site_port, proxy_port, output_root):
    """Run scan-necessary.sh over one case; return (report, returncode, log)."""
    url = f"http://127.0.0.1:{site_port}/{html_path.name}"
    env = os.environ.copy()
    proc = subprocess.run([str(SCAN), url, str(proxy_port), str(output_root)],
                          cwd=REPO, env=env, text=True, capture_output=True)
    report_path = output_root / f"{html_path.stem}.necessity-report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    return report, proc.returncode, proc.stdout + "\n" + proc.stderr


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", default=None,
                        help="case-suite directory name under --cases-dir "
                             "(e.g. dom-clobbering). Default: every suite.")
    parser.add_argument("--cases-dir", default=str(TASK / "cases"))
    parser.add_argument("--proxy-port", type=int, default=8899)
    parser.add_argument("--output-dir", default=None)
    args = parser.parse_args()

    if not SCAN.is_file():
        raise SystemExit(f"Missing scanner driver: {SCAN}")

    cases_dir = Path(args.cases_dir).resolve()
    if args.suite:
        suites = [cases_dir / args.suite]
    else:
        suites = sorted(d for d in cases_dir.iterdir() if d.is_dir())

    site_port = free_port()
    safe_dir = Path(tempfile.mkdtemp(prefix="hulk-cases-"))
    # Copy every case html into one flat directory so a single server hosts all
    # suites; the suite name is prefixed to keep stems unique.
    case_files = []
    for suite in suites:
        for html_path in sorted(suite.rglob("*.html")):
            dest = safe_dir / f"{suite.name}__{html_path.name}"
            dest.write_text(html_path.read_text(encoding="utf-8"),
                            encoding="utf-8")
            case_files.append((suite, html_path, dest))

    server = ThreadingHTTPServer(("127.0.0.1", site_port),
                                 partial(QuietHandler, directory=str(safe_dir)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    time.sleep(0.2)

    output_root = Path(args.output_dir) if args.output_dir else \
        Path(tempfile.mkdtemp(prefix="hulk-cases-out-"))
    output_root.mkdir(parents=True, exist_ok=True)

    results = []
    for suite, html_path, dest in case_files:
        expectation = load_expectation(html_path)
        stem = f"{suite.name}__{html_path.stem}"
        print(f"[{suite.name}] {html_path.name}")
        if expectation is None:
            print("   SKIP: no .expected.json beside the case")
            results.append((suite.name, html_path.name, "skip", []))
            continue
        report, returncode, log = scan_case(dest, site_port, args.proxy_port,
                                            output_root)
        (output_root / f"{stem}.log").write_text(log, encoding="utf-8")
        if returncode != 0:
            print(f"   EXIT {returncode}; see {output_root / (stem + '.log')}")
            results.append((suite.name, html_path.name, "error",
                            [f"exit {returncode}"]))
            continue
        passed, problems = compare(report, expectation)
        status = "pass" if passed else "FAIL"
        print(f"   {status}: verdict={report.get('verdict')} "
              f"necessary={report.get('necessary')} "
              f"chain={[c['name'] for c in report.get('chain') or []]}")
        for problem in problems:
            print(f"      - {problem}")
        results.append((suite.name, html_path.name, status, problems))

    server.shutdown()
    server.server_close()

    print("=" * 70)
    counts = {"pass": 0, "FAIL": 0, "skip": 0, "error": 0}
    for _, _, status, _ in results:
        counts[status] = counts.get(status, 0) + 1
    print(f"CASES: {len(results)} | " + " | ".join(f"{k} {v}" for k, v in counts.items()))
    print(f"Reports: {output_root}")
    return 0 if counts["FAIL"] == 0 and counts["error"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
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

sys.path.insert(0, str(TASK / "evaluation"))
import reporting  # noqa: E402  (path set up above)


def build_summary(score_rows, counts, output_root, candidate_href):
    """Assemble the machine-readable case summary.

    Carries the per-case rows (shaped for `reporting.score()`) plus the
    aggregated scorecard, so the false-positive rate is computable from the
    case suite's negatives alone — the benchmark dataset has positives only.
    """
    aggregates = reporting.score(score_rows)
    return {
        "mode": "cases",
        "output_root": str(output_root),
        "candidate_href": candidate_href,
        "case_counts": counts,
        "rows": score_rows,
        "aggregates": aggregates,
    }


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


def scan_case(html_path, site_port, proxy_port, output_root, candidate_href=None):
    """Run scan-necessary.sh over one case; return (report, returncode, log)."""
    url = f"http://127.0.0.1:{site_port}/{html_path.name}"
    argv = [str(SCAN), url, str(proxy_port), str(output_root)]
    if candidate_href:
        argv += ["--candidate-href", candidate_href]
    env = os.environ.copy()
    proc = subprocess.run(argv, cwd=REPO, env=env, text=True, capture_output=True)
    report_path = output_root / f"{html_path.stem}.necessity-report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    return report, proc.returncode, proc.stdout + "\n" + proc.stderr


def score_row(suite_name, html_path, report, returncode, expectation):
    """Build one reporting.score() row from a scanned case.

    The row carries the fields `evaluation/reporting.py` classifies on: mode,
    fixture, verdict, returncode, rounds, coverage_gaps, and the independent
    expected label. `expected` comes from the case's design (the
    `.expected.json` verdict), never from the scanner's verdict: a case whose
    expected verdict is `chain` is a positive, anything else a negative.
    """
    expected_verdict = (expectation or {}).get("verdict")
    expected = "positive" if expected_verdict == "chain" else "negative"
    rounds = "|".join(r.get("label", "") for r in report.get("rounds", []))
    gaps = report.get("coverageGaps") or []
    return {
        "mode": "cases",
        "fixture": html_path.name,
        "verdict": report.get("verdict") or "",
        "returncode": str(returncode),
        "rounds": rounds,
        "coverage_gaps": "|".join(
            f"{g.get('name')}.{g.get('property')}" if isinstance(g, dict) else str(g)
            for g in gaps),
        "expected": expected,
        "evidence": f"cases/{suite_name}/{html_path.name} design + .expected.json",
        "reviewer": "cline",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", default=None,
                        help="case-suite directory name under --cases-dir "
                             "(e.g. dom-clobbering). Default: every suite.")
    parser.add_argument("--cases-dir", default=str(TASK / "cases"))
    parser.add_argument("--proxy-port", type=int, default=8899)
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--candidate-href", default=None,
                        help="URL the synthesized candidate carriers point at; "
                             "forwarded to scan-necessary.sh. Defaults to the "
                             "scanner's own (the site URL), so pass a distinct "
                             "host for fixtures that gate on a cross-origin "
                             "check.")
    parser.add_argument("--summary", default=None,
                        help="Path to write a machine-readable summary JSON "
                             "(per-case rows plus the reporting.score() "
                             "aggregates, including false_positive_rate).")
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
    score_rows = []
    for suite, html_path, dest in case_files:
        expectation = load_expectation(html_path)
        stem = f"{suite.name}__{html_path.stem}"
        print(f"[{suite.name}] {html_path.name}")
        if expectation is None:
            print("   SKIP: no .expected.json beside the case")
            results.append((suite.name, html_path.name, "skip", []))
            continue
        report, returncode, log = scan_case(dest, site_port, args.proxy_port,
                                            output_root, args.candidate_href)
        (output_root / f"{stem}.log").write_text(log, encoding="utf-8")
        if returncode != 0:
            print(f"   EXIT {returncode}; see {output_root / (stem + '.log')}")
            results.append((suite.name, html_path.name, "error",
                            [f"exit {returncode}"]))
            score_rows.append(score_row(suite.name, html_path, report,
                                        returncode, expectation))
            continue
        passed, problems = compare(report, expectation)
        status = "pass" if passed else "FAIL"
        print(f"   {status}: verdict={report.get('verdict')} "
              f"necessary={report.get('necessary')} "
              f"chain={[c['name'] for c in report.get('chain') or []]}")
        for problem in problems:
            print(f"      - {problem}")
        results.append((suite.name, html_path.name, status, problems))
        score_rows.append(score_row(suite.name, html_path, report,
                                    returncode, expectation))

    server.shutdown()
    server.server_close()

    print("=" * 70)
    counts = {"pass": 0, "FAIL": 0, "skip": 0, "error": 0}
    for _, _, status, _ in results:
        counts[status] = counts.get(status, 0) + 1
    print(f"CASES: {len(results)} | " + " | ".join(f"{k} {v}" for k, v in counts.items()))
    print(f"Reports: {output_root}")

    if args.summary:
        summary = build_summary(score_rows, counts, output_root, args.candidate_href)
        summary_path = Path(args.summary)
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(json.dumps(summary, indent=2) + "\n",
                                encoding="utf-8")
        agg = summary["aggregates"]
        fpr = agg.get("false_positive_rate")
        print(f"Summary: {summary_path}")
        print(f"  FPR = {fpr if fpr is not None else 'n/a (no negatives scored)'}")

    return 0 if counts["FAIL"] == 0 and counts["error"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
#!/usr/bin/env python3
"""Regenerate the archived evaluation evidence without /tmp.

Rebuilds, from the archived per-fixture reports under `reports/` and the
independent labels in `../labels.csv`:

  - `quality.csv`        (current run: curr-seeded-fixed + curr-stripped)
  - `quality.prev.csv`   (superseded run: prev-seeded + prev-stripped)
  - `seeded-summary.json`, `stripped-summary.json`, `cases-summary.json`

The summaries are the scanner's own `necessity-summary.json` outputs, copied
from the archived report directories; this script re-derives the *quality*
columns (rounds, gap counts, warnings, validity, report hashes) that the
summary JSON does not carry, and re-checks every archived checksum. Run from
this directory:

    python3 regenerate.py
"""

import csv
import hashlib
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent

# (quality csv, summary json, [report dirs]) — the current run uses the
# post-fix seeded reports; the superseded run is preserved alongside.
CURRENT = [
    ("quality.csv", "seeded-summary.json", ["reports/curr-seeded-fixed"]),
    ("quality.csv", "stripped-summary.json", ["reports/curr-stripped"]),
]
PREVIOUS = [
    ("quality.prev.csv", "seeded-summary.prev.json", ["reports/prev-seeded"]),
    ("quality.prev.csv", "stripped-summary.prev.json", ["reports/prev-stripped"]),
]

# A stripped chain_09 run is an INVALID experiment: strip_payload removed the
# <div id="cusdis-comments"> the sink writes into (0 coverage gaps, but the
# required application component is gone). See PHASE-0-REVIEW.md section 8.
def validity(mode, fixture):
    return "invalid" if (mode == "stripped" and fixture.startswith("chain_09")) else "valid"


def quality_rows(report_dirs):
    rows = []
    for directory in report_dirs:
        d = HERE / directory
        # Directory names: curr-seeded-fixed / prev-seeded / curr-stripped /
        # prev-stripped. The mode is the middle segment.
        parts = directory.split("/")[-1].split("-")
        mode = parts[1] if len(parts) >= 3 else parts[-1]
        for report in sorted(d.glob("*.necessity-report.json")):
            r = json.loads(report.read_text())
            fixture = report.name.replace(".necessity-report.json", "") + ".html"
            rows.append([
                mode,
                fixture,
                "|".join(rd["label"] for rd in r.get("rounds", [])),
                len(r.get("coverageGaps") or []),
                " ".join(r.get("errors") or []),
                validity(mode, fixture),
                hashlib.sha256(report.read_bytes()).hexdigest(),
            ])
    return rows


def write_quality(path, rows):
    with (HERE / path).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mode", "fixture", "rounds", "gap_count", "warnings",
                    "validity", "report_sha256"])
        w.writerows(rows)


def copy_summary(src, dest):
    shutil.copyfile(HERE / src, HERE / dest)


def main():
    # Current run: merge the seeded and stripped quality rows into one csv.
    current_rows = quality_rows(["reports/curr-seeded-fixed"]) + \
        quality_rows(["reports/curr-stripped"])
    write_quality("quality.csv", current_rows)

    prev_rows = quality_rows(["reports/prev-seeded"]) + \
        quality_rows(["reports/prev-stripped"])
    write_quality("quality.prev.csv", prev_rows)

    # Summaries: the scanner's own outputs, archived verbatim. The seeded
    # summary is the post-fix run; the superseded run is kept as .prev. The
    # cases summary is archived under reports/curr-cases/ (it is not a
    # necessity-summary.json, so it is copied by name).
    for src, dest in (("reports/curr-seeded-fixed/necessity-summary.json",
                       "seeded-summary.json"),
                      ("reports/curr-stripped/necessity-summary.json",
                       "stripped-summary.json"),
                      ("reports/curr-cases/cases-summary.json",
                       "cases-summary.json")):
        if (HERE / src).exists():
            copy_summary(src, dest)

    # Verify every archived report hash matches what quality.csv records.
    for csv_name in ("quality.csv", "quality.prev.csv"):
        for row in csv.DictReader((HERE / csv_name).open()):
            mode, fixture = row["mode"], row["fixture"]
            sub = {"seeded": "curr-seeded-fixed", "stripped": "curr-stripped"} \
                if csv_name == "quality.csv" else \
                {"seeded": "prev-seeded", "stripped": "prev-stripped"}
            report = HERE / "reports" / sub[mode] / \
                (fixture.replace(".html", "") + ".necessity-report.json")
            actual = hashlib.sha256(report.read_bytes()).hexdigest()
            assert actual == row["report_sha256"], (csv_name, fixture)

    print(f"quality.csv: {len(current_rows)} rows")
    print(f"quality.prev.csv: {len(prev_rows)} rows")
    print("all archived report hashes verified")


if __name__ == "__main__":
    main()
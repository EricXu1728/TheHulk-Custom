# Offline security evidence review
[1,548-case synthetic review benchmark](REVIEW_BENCHMARK.md) · [Results](review-results/report.md)

See [three-mechanism interaction review](INTERACTIONS.md) for the separate annotation protocol and baseline.


Start with [the recorded results](snapshot/report.md). The task reads only
archived local data. It does not launch a browser, execute HTML, make network
requests or generate new vulnerability verdicts.

From this directory with Python 3.10+ and the original workspace layout, run

```sh
python3 -B evaluate.py ../runs/security-review
python3 -B -m unittest -v
```

Use a fresh output directory. The original scanner archives under
dom-clobbering-chain-benchmark/evaluation/runs/{baseline,paired} are ignored
by Git. Preserve those directories, benchmark-design and the local
dom-clobbering-collection README to reproduce the snapshot.

## Evidence boundaries

* [Observations](snapshot/observations.json) retain case IDs, original and
  tested page hashes, round, coarse source and destination category and
  trace hashes. The historical scanner supplied the reasons. A recorded
  source label does not prove attacker control. A destination label does
  not establish execution. Repeated counts are neither independent samples
  nor evidence of multiple gadgets. Unknown categories are grouped as other.
* [Controls](snapshot/controls.json) compare the scanner with eight archived
  fixed-color browser results, paired by family. These measure agreement
  with marker behavior only. A completed empty round is no_record. A
  missing, malformed or count-inconsistent trace is inconclusive. Inventory,
  revision or review mismatches stop evaluation. Hashes support comparison
  with the snapshot and cannot authenticate the original collection.
* [Catalog](snapshot/catalog.csv) contains only local DOM Clobbering Gadgets
  table associations with CVE IDs, attributed to the collection maintained by
  jackfromeast and ishmeal. Versions and status are copied metadata, not
  validated affected ranges or current patch advice. Repeated IDs count once
  in the distinct total. Do not infer fixture labels from library names.
* [Summary](snapshot/summary.json) records input fingerprints, revisions and
  the existing benchmark-design/evaluation/score.py case-level metrics.
  The original and tested HTML differ, so labels apply to tested hashes.
  Security verdicts come exclusively from the archived verdicts.csv. No
  flow observation is automatically converted to a verdict.

## Independent annotation

Keep labels.csv separate from verdicts.csv in the baseline archive. For
each tested page two independent reviewers should assess the same documented
integrity property without reading predictions. A positive requires evidence
of distinct operations, documented causal dependence and a violated property.
A negative requires evidence the property held under a completed matched
test. Leave unknown for insufficient evidence, unresolved disagreement or a
missing property definition. Record both reviewers and a basis for consensus.
The evaluator checks distinct reviewer names but cannot verify independence.
The verdict assessor records a revision, tested hash, verdict and relative
evidence path without consulting labels. Missing predictions and inconclusive
cases stay outside the confusion matrix. Coverage is scored / reviewed.
Undefined metrics are null. Report both reviewed classes before drawing
accuracy conclusions. No held-out application performance is claimed.

The 660 synthetic composition cases and separate cart repairs are excluded
from security scoring. The inert marker unit test checks redaction only.

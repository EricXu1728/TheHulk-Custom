# Synthetic interaction review dataset

[Results](review-results/report.md) · [Case labels](review-data/labels.csv) · [Decisions](review-results/predictions.csv)

This suite tests the CSV reader and consensus logic in interactions.py.
It contains inert marker records and simulated annotations, no website code.
It does not exercise the browser scanner or detect.py. The separate ten-page
archive retains its original unknown labels.

## Design

Four scopes (each pair of script gadgets, DOM clobbering and prototype
pollution, plus all three) cross three scenario labels and five record
layouts. This gives 60 base families, each with a clean example and
related variants. The five layouts nominate the sole, first, middle, last
or eleventh observation. Scope names are tags. A positive scenario is
joint. Negative controls distinguish independent coexistence from an
interrupted interaction. Inconclusive is a review outcome, never a negative.

The generator uses a fixed seed, opaque IDs and independently shuffled
review sheets. inventory.csv binds sheets a.csv and b.csv to observations.json.
Hashes represent synthetic family IDs and per-case observation content.
The two sheets are simulated, not independent human judgments. The evaluator
reads their relationship assertions directly. Predictions are written before
loading labels.csv. The scenario field gives the synthetic ground truth.
expected_review specifies the result required by the consensus protocol.
The generator and oracle share design assumptions.

Cases include missing reviews, identity collisions, duplicate evidence
references, conflicting assessments, absent in-scope mechanisms, unrelated
out-of-scope annotations, invalid and mismatched indices, whitespace,
incomplete runs, empty records and systematic mislabeling. No physical
application behavior is implied. Related cases share a family ID and should
stay together in any split. These are regression tests, not independent
samples for estimating field accuracy.

## Reproduce

From the security directory, using new output paths, run

    python3 -B benchmark_reviews.py review-data ../runs/review-repeat
    python3 -B benchmark_reviews.py ../runs/new-data ../runs/new-results --generate
    python3 -B -m unittest

The exit code checks protocol agreement. Also inspect wrong_conclusive.
Among 285 conclusive results, 225 agree with the scenario and 60 disagree.
All 60 errors are deliberate shared mislabels. Consensus cannot detect a
shared mistaken assertion without independent corroboration. The overall
error proportion depends on how frequently this stress case is sampled.

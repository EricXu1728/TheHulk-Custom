# Local composition detector

[Run summary](summary.json) · [Per-case results](results.csv) · [Fixture definitions](../README.md)

From this directory with Google Chrome available, use a fresh output folder.

```sh
python3 -B run.py runs/repeat
python3 -B -m unittest
```

The runner uses the existing badge widget and trial function, replacing the batch driver in a temporary copy. Each profile runs 444 baseline trials and 1,148 individual stage removals. Both classes receive exactly the same intervention procedure. No URL, proxy or site scanner is involved.

The classifier receives widget names observed at the instrumented read boundary, stage values and execution indexes, pre-Save writes, badge text and Save status. It receives no case ID, mode, cut, edge type or expected label. The fixture itself necessarily knows its configuration. Predictions are written before the scorer opens the published manifest.

* **Reached** requires a premature green write, successful Save, all stages executed and each removal preventing the write. Every adjacent stage must change value or stop running when its predecessor is removed.
* **Blocked** requires the upstream green observation and zero premature writes in both the baseline and all removal trials.
* **Inconclusive** covers inconsistent evidence, absent interventions or differing predictions across profiles. Browser startup and batch failures abort scoring.

The links column lists adjacent effects on the next widget, including partial paths on blocked cases. Necessary lists stages whose removal suppressed the premature write. Indexes start at zero. Scoring requires the verdict and, for positives, the observed widget sequence to match the manifest. Skipped execution and changed values are distinguishable. The evidence cannot distinguish direct data passing from state or deferred transfers with identical observations.

This measures the synthetic fixture's observable behavior with its own instrumentation. The result does not measure independent vulnerability discovery, held-out generalization or TheHulk scanner accuracy.

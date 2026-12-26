# Composition and blocked-output benchmark

[Case manifest](manifest.csv) · [Observed trials](observations.csv) · [Chrome version and hashes](environment.json)

A saved badge starts blue. The preview is green. Each widget is supposed to read saved state, yet its first read returns the preview color. The question is whether that earlier integrity failure leads to a call to the badge update function before Save. Only fixed colors are used. This is a synthetic browser calibration for dependency reasoning. It contains no real security-sensitive sinks or validated library vulnerabilities.

## Coverage

| Stages | Linked | Blocked | Total |
|---|---:|---:|---:|
| 1 | 4 | 8 | 12 |
| 2 | 64 | 192 | 256 |
| 3 | 16 | 64 | 80 |
| 4 | 16 | 80 | 96 |
| Total | 100 | 344 | 444 |

The four reads are window named element access, explicit DOM selection, inherited lookup on a private object and duplicate form field selection. Form selection overlaps with DOM access. A private inherited default models property resolution only. No prototype pollution is performed.

All 16 ordered pairs, including same-mechanism pairs, appear with each dependency type. Data passes a value directly. Control gates whether the next widget runs with its own green input. State passes through a shared map. Deferred passes a snapshot through a microtask. Longer paths sample repeated mechanisms and rotations of all four reads. Each path uses one dependency type throughout. The cases share one UI and belong in the same development split.

Each group has a linked reference, a final guard, a different destination that cannot update the account badge, and one cut for each internal boundary. A cut substitutes saved state at that boundary. Stage indexes start at zero. For example, `named-explicit-control-cut1` reads green at stage zero but skips stage one. The guard variant runs both stages and still records zero calls. The executed column distinguishes skipped stages from reads that returned blue.

## Acceptance and results

In each of three fresh Chrome profiles, 100 references called the update once before Save and 344 negatives made zero calls. All 444 first stages returned green. Of the negatives, 144 break an internal boundary, 100 guard the output and 100 route away from the account. Every case also passed Save. For each reference, substituting the correct saved value at each stage individually prevented the call in all 244 additional trials per profile. These are generator-defined expectations and automated observations. They are not independent security labels or scanner decisions.

## Reproduce

From this directory with Google Chrome on PATH, choose a fresh output directory.

```sh
python3 suite.py runs/repeat
python3 -m unittest
```

The runner generates batch.html with case inputs only, runs Chrome against a local file, and records raw JSON, the manifest, environment and observations. It checks execution order, intermediate values, call counts, badge text, individual stage removals and Save. A browser failure aborts the run. The tests check the published snapshot, coverage and failure handling. The local runs directory is ignored by Git. The original scanner report and its ten-case inventory are separate.

[Run the local composition detector](detector/README.md) to evaluate all cases using uniform stage removals.

# Case suites

Per-class case suites for the chain detector, following the conventions in
[TASKS.md](../TASKS.md):

- **`pos/`** — expected `chain` (or the class-specific positive verdict).
- **`neg/`** — expected `no-chain`, `no-flow`, or `single-gadget`; each states
  *which* verdict it expects and why.
- **`mixed/`** — two or more classes; expected `chain` with a multi-class chain.
- Every case is **payload-free by default** and records an **expected chain**
  (`<stem>.expected.json`) so the report is compared structurally, not counted.

## Runner

```sh
python3 cases/run-cases.py --suite dom-clobbering --proxy-port 8899
```

The runner serves the case directory, scans every `*.html` with
`scan-necessary.sh`, and checks the report's **verdict**, **necessary set**, and
**chain order** against `<stem>.expected.json`. A case passes only when all
three match (`shapes` is checked when the expectation records it). Requires the
TheHulk proxy on `--proxy-port`, as for `scan-necessary.sh`. Exit status is 0
only when no case fails or errors.

## dom-clobbering

### pos/

| Case | Expected | Status |
| --- | --- | --- |
| `chain-page-concat.html` | `chain`, necessary `stageA, stageB, stageC` in order, shapes `{stageA/B/C: form}` | **pass** |

`chain-page-concat.html` is the TASKS 0.2 acceptance fixture: a payload-free
page whose three stages each contribute their value to the sink
(`script.src = stageA.prefix + stageB.base + stageC.path`). The `+` operator
merges every stage's taint, so each stage is necessary and the verdict is a
genuine `chain`. The shape-selecting grammar answers the non-reflected
`N.prop` reads with a single `<form id=N>` per stage. The passing report and
synthesized markup are preserved beside the case
(`chain-page-concat.necessity-report.json`,
`chain-page-concat.necessary-chain-markup.html`).

### neg/ and mixed/

Not yet populated. TASKS 0.4 (negative cases) and the mixed-class cases are the
next work; each will state its expected verdict and reason.

## Baseline numbers (TASKS 0.5)

Recorded here as the regression baseline for the case suites:

- Original `scan.sh` (association criterion): 10/10 attributed flows on
  `data/multi-gadget-chains`.
- `necessity-benchmark.py --mode seeded`: 10/10 `no-chain` — the fixtures'
  payloads make every injected anchor redundant (the expected seeded outcome).
- `necessity-benchmark.py --mode stripped`: `chain 0, single-gadget 3, no-chain
  0, no-flow 7` under the shape-selecting grammar with the local-shadowing
  candidate fix (see
  [evaluation/2026-12-27-grammar/provenance.md](../evaluation/2026-12-27-grammar/provenance.md)).
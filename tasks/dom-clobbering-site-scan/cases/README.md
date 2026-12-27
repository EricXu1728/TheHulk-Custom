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

The expectation records a multi-source regression. Under the separate
control-flow definition this fixture is a retrospective negative and its
`chain` result is a false positive. See [review](../evaluation/scorecard.md).

### neg/ and mixed/

`neg/` now holds the two TASKS 0.4 "independent observations" controls;
`mixed/` is still empty.

| Case | Expected | Status |
| --- | --- | --- |
| `neg/chain-page-nopayload.html` | `no-chain`, nothing necessary | **pass** |
| `neg/chain-page-nopayload-reflected.html` | `single-gadget`, necessary `stageC`, shapes `{stageC: a}` | **pass** |

Both are payload-free three-stage gated chains. `chain-page-nopayload.html`
reads the sink value through a *non-reflected* attribute (`stageC.path`), which
the fixture's own default `{path:"/local/"}` already satisfies, so the injected
anchor is redundant and nothing is necessary (`no-chain`).
`chain-page-nopayload-reflected.html` reads it through a *reflected* attribute
(`stageC.href`), which only the anchor supplies, so `stageC` is necessary — but
`stageA`/`stageB` gate on truthiness only and are not necessary, giving
`single-gadget`. Each carries a `<stem>.expected.json` with a written `why`.

These two negatives are the suite's only scored negative predictions, so they
are what makes the false-positive rate computable: the benchmark dataset
carries positive labels only (`FP/(FP+TN)` has a zero denominator there). Run
`python3 cases/run-cases.py --suite dom-clobbering --summary <path>` to
regenerate `cases-summary.json`; the current matrix is `tp 1, fp 0, fn 0, tn 2`,
**FPR 0.0** (see
[evaluation/2026-12-27-grammar/cases-summary.json](../evaluation/2026-12-27-grammar/cases-summary.json)).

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

### Cross-origin candidate run (current baseline)

With `--candidate-href https://candidate.hulk/x/` (the default) the carriers are
cross-origin, which unblocks the fixtures that gate on
`!scriptUrl.startsWith(window.location.origin)`:

- `necessity-benchmark.py --mode seeded`: `chain 0, single-gadget 0, no-chain 7,
  no-flow 3` (baseline flows 14, full-set flows 10).
- `necessity-benchmark.py --mode stripped`: `chain 0, single-gadget 7, no-chain
  0, no-flow 3` (baseline flows 0, full-set flows 8). chain_08 gains a real flow
  via the two-carrier `document.scripts` shape; chain_09 stays `no-flow` because
  `strip_payload` removes the `<div id="cusdis-comments">` the sink writes into.
- `cases/run-cases.py --suite dom-clobbering`: 3 pass, 0 fail, 1 skip; FPR 0.0.
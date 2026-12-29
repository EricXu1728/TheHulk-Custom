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

| Case | Sink | Expected | Status |
| --- | --- | --- | --- |
| `chain-page-concat.html` | `script.src` | `chain`, necessary `stageA, stageB, stageC` in order, shapes `{stageA/B/C: form}` | **pass** |
| `chain-page-eval.html` | `eval` | `chain`, necessary `stageA, stageB, stageC` | **pass** |
| `chain-page-function.html` | `new Function` | `chain`, necessary `stageA, stageB, stageC` | **pass** |
| `chain-page-innerhtml.html` | `innerHTML` | `chain`, necessary `stageA, stageB, stageC` | **pass** |
| `chain-page-document-write.html` | `document.write` | `chain`, necessary `stageA, stageB, stageC` | **pass** |
| `chain-page-insertadjacenthtml.html` | `insertAdjacentHTML` | `chain`, necessary `stageA, stageB, stageC` | **pass** |
| `chain-page-script-text.html` | `script.textContent` | `chain`, necessary `stageA, stageB, stageC` | **pass** |
| `chain-page-gated.html` | `script.src` (branch-gated) | `chain`, necessary `stageA, stageB, stageC` | **pass** |
| `chain-page-cid-breakout.html` | `innerHTML` (attribute-value context) | `chain`, necessary `stageA, stageB, stageC`, shapes `{stageA/B/C: form}`, order `stageC@121 → stageA@161 → stageB@225` | **pass** |
| `chain-page-currentscript.html` | `script.src` (document-rooted first stage) | `chain`, necessary `stageB, stageC, currentScript`, shapes `{currentScript: img, stageB/B/C: form}`, order `currentScript@113 → stageB@337 → stageC@361` | **pass** |

The first seven record a multi-source regression: each stage's value is
concatenated into one sink expression, so all three are necessary, but the reads
are unconditional. Under the separate control-flow definition these fixtures are
retrospective negatives and their `chain` result is a false positive. See
[review](../evaluation/scorecard.md). `chain-page-gated.html` is the exception:
each stage's read sits inside a branch opened by the previous stage, so it is a
positive for the research definition as well as the implementation one. The
`innerHTML` and `insertAdjacentHTML` cases declare their container `<div>`
*before* the script, so `getElementById` resolves at sink time.

`chain-page-cid-breakout.html` and `chain-page-currentscript.html` are the two
TASKS 0.2 primitives. The first exercises a sink value that must survive an
*attribute-value* context; the second is the first fixture whose **first** stage
is a *document-rooted* read (`document.currentScript.dataset`), so the scanner
must seed the name from `documentRootedValueNames` and synthesize the
`<img name="currentScript" data-mode data-path>` carrier. Its `currentScript`
link is NECESSARY (removing it leaves 0/1 flows), which is what makes it the
first case where the img shape is a necessary link rather than only a branch
gate. Both are multi-source data flows for the gating question: their stageB/
stageC reads are unconditional.

### neg/ and mixed/

`neg/` holds the two TASKS 0.4 "independent observations" controls plus six
failure-mode negatives; `mixed/` is still empty.

| Case | Expected | Status |
| --- | --- | --- |
| `neg/chain-page-nopayload.html` | `no-chain`, nothing necessary | **pass** |
| `neg/chain-page-nopayload-reflected.html` | `single-gadget`, necessary `stageC`, shapes `{stageC: a}` | **pass** |
| `neg/chain-page-sanitized.html` | `no-flow` (sanitizer discards the clobbered value) | **pass** |
| `neg/chain-page-infeasible.html` | `no-flow` (gate condition never satisfiable) | **pass** |
| `neg/chain-page-unsinked.html` | `no-flow` (flow reaches `String.replace`, not a sink) | **pass** |
| `neg/chain-page-deadcode.html` | `no-flow` (gadget function never called) | **pass** |
| `neg/chain-page-wrongtype.html` | `no-flow` (page supplies a `<span>`, read resolves to `undefined`) | **pass** |
| `neg/chain-page-ordering.html` | `single-gadget` (ordering regression surfaces as a collision) | **pass** |

`chain-page-nopayload.html` reads the sink value through a *non-reflected*
attribute (`stageC.path`), which the fixture's own default `{path:"/local/"}`
already satisfies, so the injected anchor is redundant and nothing is necessary
(`no-chain`). `chain-page-nopayload-reflected.html` reads it through a
*reflected* attribute (`stageC.href`), which only the anchor supplies, so
`stageC` is necessary — but `stageA`/`stageB` gate on truthiness only and are
not necessary, giving `single-gadget`. `chain-page-ordering.html` is the
original ordering bug: the page's trailing `<a id="stageC">` collides with the
scanner's injected form, making `stageC` an `HTMLCollection` with a
`stageC.path` coverage gap, so the ordering regression surfaces as a
`single-gadget` collision rather than a clean negative. Each case carries a
`<stem>.expected.json` with a written `why`.

These eight negatives are the suite's scored negative predictions, so they are
what makes the false-positive rate computable: the benchmark dataset carries
positive labels only (`FP/(FP+TN)` has a zero denominator there). Run
`python3 cases/run-cases.py --suite dom-clobbering --summary <path>` to
regenerate `cases-summary.json`; the current matrix is `tp 10, fp 0, fn 0, tn 8`,
**FPR 0.0** (denominator 8, Wilson 95% CI [0.000, 0.324]; n = 18; see
[evaluation/2026-12-27-grammar/cases-summary.json](../evaluation/2026-12-27-grammar/cases-summary.json)).

## Baseline numbers (TASKS 0.5)

Recorded here as the regression baseline for the case suites:

- Original `scan.sh` (association criterion): 10/10 attributed flows on
  `data/multi-gadget-chains`. Confirmed from the archived
  `output/LOCAL-SITE-SCAN-12-22-*` runs — every fixture recorded ≥1 taint flow
  (chain_01 4, chain_02 4, chain_03 2, chain_04 2, chain_05 6, chain_06 2,
  chain_07 2, chain_08 2, chain_09 2, chain_10 2).
- `necessity-benchmark.py --mode seeded`: 10/10 `no-chain` — the fixtures'
  payloads make every injected anchor redundant (the expected seeded outcome).
  Post-fix run: 14/14 baseline-to-full-set flows
  ([seeded-summary.json](../evaluation/2026-12-27-grammar/seeded-summary.json)).
- `necessity-benchmark.py --mode stripped`: `chain 0, single-gadget 3, no-chain
  0, no-flow 7` under the shape-selecting grammar with the local-shadowing
  candidate fix (see
  [evaluation/2026-12-27-grammar/provenance.md](../evaluation/2026-12-27-grammar/provenance.md)).

### Cross-origin candidate run (current baseline)

With `--candidate-href https://candidate.hulk/x/` (the default) the carriers are
cross-origin, which unblocks the fixtures that gate on
`!scriptUrl.startsWith(window.location.origin)`:

- `necessity-benchmark.py --mode seeded`: `chain 0, single-gadget 0, no-chain 7,
  no-flow 3` (baseline flows 14, full-set flows 10) under the cross-origin
  carrier; **restored to `no-chain 10, no-flow 0` with 14/14 flows** after the
  `namesSuppliedByPage` `id`+`name` fix (see
  [evaluation/2026-12-27-grammar/seeded-summary.json](../evaluation/2026-12-27-grammar/seeded-summary.json)
  and [PHASE-0-REVIEW.md §9](../evaluation/PHASE-0-REVIEW.md)).
- `necessity-benchmark.py --mode stripped`: `chain 0, single-gadget 8, no-chain
  0, no-flow 2` (baseline flows 0, full-set flows 9). chain_08 gains a real flow
  via the two-carrier `document.scripts` shape. chain_09 was `no-flow` (an
  **invalid** experiment) under the old `strip_payload`, which removed the
  `<div id="cusdis-comments">` the sink writes into; the rewritten `strip_payload`
  keeps benign container divs, so the re-run records chain_09 as a valid
  `single-gadget` experiment (`commentTemplate` necessary).
- `cases/run-cases.py --suite dom-clobbering`: 18 pass, 0 fail, 1 skip; FPR 0.0
  (denominator 8, Wilson 95% CI [0.000, 0.324]; n = 18).
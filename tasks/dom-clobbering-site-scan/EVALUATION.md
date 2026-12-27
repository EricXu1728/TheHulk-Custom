# Evaluation checklist

Work in order. Use saved reports and synthetic report rows only. For each
completed item, link the evidence and record the reviewer and review date.

## 1. Reconcile the December 27 results

- [x] Count unique fixtures, process failures, flows and verdicts in the two
  December 27, 2026 summaries. Each mode has ten unique fixtures and zero
  nonzero exit codes. The table records the original verdicts.

| Mode | Baseline flows | Full-set flows | chain | single-gadget | no-chain | no-flow |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| seeded | 14 | 4 | 0 | 0 | 3 | 7 |
| stripped | 0 | 1 | 0 | 1 | 0 | 9 |

Sources are `/tmp/nec-seeded-2/necessity-summary.json` and
`/tmp/nec-stripped-2/necessity-summary.json`. Flows count traces.
Verdicts count fixtures. A successful process exit says nothing about accuracy.

- [x] **Preserve the summary data.** Verified the [CSV](evaluation/2026-12-27/results.csv) and [source checksums](evaluation/2026-12-27/provenance.md). The export uses `evaluation/2026-12-27/results.csv`
  with mode, fixture, baseline_flows, fullset_flows, verdict and returncode.
  Source filenames and checksums are in `provenance.md`.
  Mark unavailable run metadata unknown. Pass when the CSV reproduces both
  rows above and both modes contain the same ten fixture IDs.
- [x] **Reconcile the seeded counts.** Done in [review.md](evaluation/review.md): the
  seven fixtures whose baseline and full-set counts differ are listed with
  their saved round records; the differences sum to −10 and every
  discrepancy has a reference. The mechanism (injected anchors displacing
  the fixtures' own payload shapes) is confirmed by the re-run in
  `2026-12-27-rerun/`, where `skippedSupplied` names exactly the displaced
  names and the flows return.
- [x] **Review the Phase 0.1 acceptance claim.** Done in [review.md](evaluation/review.md):
  separate entries for `chain-page-nopayload.html` (NOT MET — the
  `stageC.path` read is unsatisfiable by the anchor grammar) and
  `chain-page-nopayload-reflected.html` (MET — `single-gadget` with
  `stageC` NECESSARY), each with expectation, observed verdict, coverage
  gaps, and report path. The two benchmark runs are recorded separately
  from the acceptance decision.

## 2. Test the evaluator independently

- [x] Create `evaluation/test_reporting.py` using synthetic records. Each row
  below is a separate assertion about reporting. Use no browser or proxy.

| Input | Required outcome |
| --- | --- |
| Reviewed positive, chain verdict | One true positive |
| Reviewed negative, chain verdict | One false positive |
| Reviewed positive, conclusive negative verdict | One false negative |
| Reviewed negative, conclusive negative verdict | One true negative |
| No-flow with a coverage gap | Inconclusive, excluded from accuracy |
| Missing round, missing verdict or failed process | Invalid, excluded from accuracy |
| No independent expected label | Unscored, retained in raw totals |
| Duplicate mode and fixture within one run | Reject duplicate and identify the row |
| Same fixture in two modes | Retain both, report separately |
| No scored positives | Recall unavailable, never silently zero |

- [x] Run `python3 -m unittest discover -s evaluation -p 'test_*.py'`.
  Saved in `evaluation/test-results.txt`: 17 tests, all pass. The ten
  scenario rows are covered by `TestClassification`, and the four scored
  examples yield 50% precision and 50% recall
  (`TestScorecardArithmetic.test_four_scored_examples_yield_fifty_percent`).

## 3. Establish what can be claimed

- [x] Create `evaluation/labels.csv` with mode, fixture, expected outcome,
  evidence reference and reviewer. Use positive, negative or unknown.
  Require independent evidence for every positive or negative. Never derive
  the label from the scanner verdict or filename. All twenty rows (ten
  fixtures × two modes) are labelled positive from the fixture headers and
  the dataset README; the dataset has no independent negatives.
- [x] Write `evaluation/scorecard.md`. For each mode show raw verdict counts,
  invalid, inconclusive, unscored and scored totals. Assign each row to one
  category in that priority order. Pass when categories sum to ten per mode
  and the confusion matrix sums to the scored total. Report undefined ratios
  as unavailable. Keep seeded observations separate from discovery claims.
- [x] Compare only runs with matching mode, fixture revision and evaluation
  rules. List changed verdicts and missing fixtures by ID. Mark comparisons
  with unknown revisions unverified. A missing suite cannot pass. The
  morning and re-run comparisons are in the scorecard's "Run comparability"
  section; the fixture revision is unchanged and every changed verdict is
  explained by the `skippedSupplied` fix.

## 4. Track coverage across the roadmap

- [x] Add a coverage table to the scorecard with separate rows for DOM
  clobbering, prototype pollution, script gadgets, HTML attribute injection
  and DOM-based XSS. Give each documented mixed group its own row. Count
  reviewed positives, reviewed negatives, unknowns and available reports.
- [x] Mark a group **unevaluated** when no reports exist and **partial**
  when either reviewed class is missing. Count each mixed fixture only once
  in overall totals. Link each populated row to its evidence. The DOM
  clobbering row is **partial** (positives only, no reviewed negatives);
  every other class is **unevaluated**.
- [x] Update `README-NECESSITY.md` with the scorecard link, evaluation date,
  outstanding gaps and supported claims. Close the review only when someone
  can reproduce the totals from the preserved CSV without access to `/tmp`.
  Done: README-NECESSITY links the scorecard and the preserved summaries;
  the totals derive from `2026-12-27/results.csv` and
  `2026-12-27-rerun/*.json` alone.

## 5. Grammar expansion evidence (TASKS 0.2, 2026-12-27)

The candidate grammar was expanded from `<a id name href>`-only to a
shape-selecting grammar, and two structural fixes (source-seeded candidates,
`propertyReads` rooting) were required to make it observable. Evidence is
preserved in `evaluation/2026-12-27-grammar/`.

- [x] **A genuine `chain` verdict on a payload-free fixture.**
  `tests/chain-page-concat.html` — three stages whose values are concatenated
  into the sink (`script.src = stageA.prefix + stageB.base + stageC.path`) —
  yields `Verdict: chain`, all three stages NECESSARY in order
  (`stageA@209 -> stageB@233 -> stageC@257`), and
  `shapes: {stageA: form, stageB: form, stageC: form}`. Report:
  `evaluation/2026-12-27-grammar/chain-page-concat.necessity-report.json`;
  synthesized markup:
  `evaluation/2026-12-27-grammar/chain-page-concat.necessary-chain-markup.html`.
  Re-verified under the local-shadowing candidate fix (below): the verdict,
  necessary set, and shapes are unchanged.
- [x] **Controls that isolate the two variables.**
  `chain-page-nopayload.html` (truthy-default gates, non-reflected read) and
  `chain-page-nopayload-reflected.html` (reflected read, truthy gates) both
  stay non-`chain`: a gate whose default is always-truthy is never necessary,
  and the flow signature only names the source that reached the sink. Under the
  local-shadowing fix `chain-page-nopayload.html` is `no-chain` (the form shape
  now satisfies the `stageC.path` read, closing the gap, but the fixture's own
  default already yields the identical flow signature, so nothing is necessary)
  and `chain-page-nopayload-reflected.html` stays `single-gadget` with
  `stageC` NECESSARY. The concat fixture shows that making each value
  load-bearing (via `+`) is what promotes the verdict to `chain`.
- [x] **Stripped benchmark regression check.** Re-running
  `necessity-benchmark.py --mode stripped` moves chain_03 and chain_05 off
  `no-flow` into `single-gadget` (three necessary names each) with no
  regressions; chain_06 stays `single-gadget`. Tally
  `chain 0, single-gadget 3, no-chain 0, no-flow 7` (was `0 / 1 / 0 / 9`).
  Preserved in `evaluation/2026-12-27-grammar/stripped-summary.pre-localfilter.json`
  (pre-fix) and `stripped-summary.json` (local-filter; identical tally). None of
  the ten dataset fixtures reaches `chain` — their stages gate on truthy
  defaults or reach the sink through separate flows — which is the dataset's
  structure, not a grammar gap.
- [x] **Local-shadowing candidate fix.** `sourceReadNames` seeded candidates
  from the page source's dotted reads, including *locally declared* names
  (`var/let/const X`), which shadow any global `X`. Injecting a shape for a
  local displaced the fixture's own payload and broke the seeded control
  (chain_02 `no-chain` → `no-flow`, full-set flows 0). The fix excludes
  `var/let/const`-declared names from the *bare* read pass only; `window.X`
  reads and the `propertyReads` alias pass still cover globals. Verified:
  chain_02 now seeds `WEBPACK_CONFIG, hotUpdatePath, attack, bundle,
  __webpack_require__, update` (locals dropped); `chain-page-concat.html`
  still seeds `stageA, stageB, stageC`. Seeded benchmark restored to 10/10
  `no-chain` (14/14 flows); stripped tally unchanged. Evidence:
  `evaluation/2026-12-27-grammar/{seeded,stripped}-summary.json` and
  `provenance.md`.
- [ ] **Not yet claimed:** a `chain` verdict on the `multi-gadget-chains`
  dataset itself, and the remaining 0.2 shapes (`<img name="currentScript">`,
  `<img name="scripts">`, `cid:` scheme). These defer to the 0.3/0.4 case
  suites, which will state the expected verdict per case.

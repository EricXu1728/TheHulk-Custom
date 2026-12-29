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
  Saved in `evaluation/test-results.txt`: 36 tests, all pass. The ten
  scenario rows are covered by `TestClassification`, the four scored
  examples yield 50% precision and 50% recall
  (`TestScorecardArithmetic.test_four_scored_examples_yield_fifty_percent`),
  and `TestConfidenceIntervals` plus the validity tests cover the Wilson
  intervals, the named FP/FN lists, and the rule that an invalid experiment
  is never counted as a successful negative.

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
  section. Revision equivalence remains unverified.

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
  the current totals use `evaluation/labels.csv`, both current summaries
  and `evaluation/2026-12-27-grammar/quality.csv`.

## 5. Grammar expansion evidence (TASKS 0.2, 2026-12-27)

The candidate grammar was expanded from `<a id name href>`-only to a
shape-selecting grammar, and two structural fixes (source-seeded candidates,
`propertyReads` rooting) were required to make it observable. Evidence is
preserved in `evaluation/2026-12-27-grammar/`.

- [x] **Review the concat result against both definitions.** The signature
  check passes. The recorded chain is a false positive for gated reachability.
  See [the retrospective review](evaluation/scorecard.md).
- [x] **Verify offline reporting.** Synthetic negatives exercise false positives,
  true negatives, excluded rows, duplicates and unavailable denominators.
  [Archived tests](evaluation/test_audit.py) verify totals and checksums.
- [x] **Independent negative benchmark coverage.** The benchmark dataset carries
  positive labels only, so `FP/(FP+TN)` has a zero denominator there. The case
  suite now supplies the negatives: `cases/dom-clobbering/` holds ten
  payload-free positives (one per clobbering sink, the branch-gated chain, the
  attribute-value `cid:` context, and the document-rooted `currentScript`
  primitive) and eight negatives (sanitized source, infeasible branch, unsinked
  sink, dead code, wrong element type, ordering regression, and the two
  payload-free controls), each with a `<stem>.expected.json` and a `mode=cases`
  row in `evaluation/labels.csv`. `cases/run-cases.py --summary` emits
  `cases-summary.json` (per-case rows plus the `reporting.score()` aggregates);
  `test_audit.py` asserts `false_positive_rate` is non-`None`. Current matrix
  `tp 10, fp 0, fn 0, tn 8`, **FPR 0.0** (denominator 8, Wilson 95% CI
  [0.000, 0.324]; n = 18). Keep these separate from the benchmark rates: the
  benchmark has no negatives, the cases have no dataset fixtures.
- [x] **Stripped benchmark regression check.** Re-running
  `necessity-benchmark.py --mode stripped` moves chain_03 and chain_05 off
  `no-flow` into `single-gadget` (three necessary names each) with no
  regressions; chain_06 stays `single-gadget`. Tally
  `chain 0, single-gadget 3, no-chain 0, no-flow 7` (was `0 / 1 / 0 / 9`).
  Preserved in `evaluation/2026-12-27-grammar/stripped-summary.pre-localfilter.json`
  (pre-fix) and `stripped-summary.json` (local-filter; identical tally). None of
  the ten dataset fixtures reaches `chain`. The counts alone cannot explain why.
- [x] **Cross-origin candidate carrier.** The synthesized carriers pointed at
  `baseUrl.href` (the site's own origin), so fixtures 02/08/10 — which gate on
  `!scriptUrl.startsWith(window.location.origin)` — died at branch 1.
  `--candidate-href` (default `https://candidate.hulk/x/`) moves the carrier to a
  distinct host. Stripped tally moves to `chain 0, single-gadget 7, no-chain 0,
  no-flow 3`: chain_08 gains a real flow (`SOURCE-FROM-WINDOW →
  SINK-TO-FUNCTION`, `seaInline` necessary) via the two-carrier `document.scripts`
  shape. chain_09 stays `no-flow` in that run because `strip_payload` removes
  the `<div id="cusdis-comments">` the sink writes into, so `container` is null
  and `isDOMElement(base)` fails — a strip artifact, not a grammar gap (0
  coverage gaps, so the negative is conclusive). The rewritten `strip_payload`
  keeps benign container divs, so the re-run records chain_09 as a valid
  `single-gadget` experiment; the stripped tally is now `chain 0,
  single-gadget 8, no-chain 0, no-flow 2`. Seeded tally
  `chain 0, single-gadget 0, no-chain 7, no-flow 3`. Evidence:
  `evaluation/2026-12-27-grammar/{seeded,stripped}-summary.json`,
  `quality.csv`, `provenance.md`.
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
- [x] **Not yet claimed:** a `chain` verdict on the `multi-gadget-chains`
  dataset itself, and the remaining 0.2 shapes. `<img name="currentScript">`
  landed 2026-12-28 via the document-rooted candidate seeding (see §7); the
  `cid:` context is exercised by `pos/chain-page-cid-breakout.html` (a distinct
  `cid:` *emitter* is still unimplemented). `<img name="scripts">` landed via
  the two-carrier emission. The dataset still records no `chain` verdict.

## 6. Phase 0 completion review (2026-12-27)

- [x] **Write `evaluation/PHASE-0-REVIEW.md`.** The twelve-section completion
  report: research hypothesis, formal classification definitions (single
  gadget / multiple independent observations / multi-source data flow /
  control-flow-dependent chain / inconclusive / invalid), experimental
  methodology, ground-truth methodology, sample counts, confusion matrices,
  FP/FN analysis, invalid and inconclusive experiments, regression analysis,
  known limitations, outstanding checklist items, and an explicit pass/fail
  decision. **Decision: fail** — the implementation behaves as programmed, but
  ground-truth accuracy and research support remain unresolved (no dataset
  fixture reaches `chain`, and the one synthetic `chain` verdict is a
  multi-source data flow with unconditional reads).
- [x] **Resolve the `chain-page-concat.html` conflicting classification.** It
  is a **TP** for the implementation question (its `.expected.json` says
  `chain`) and a **FP** for the research question (its reads are unconditional,
  so it is a multi-source data flow, not a control-flow-dependent chain). Both
  labels are recorded in separate matrices; neither is dropped. See
  [PHASE-0-REVIEW.md §6](evaluation/PHASE-0-REVIEW.md).
- [x] **Correct false-positive reporting.** `reporting.score()` now reports TP,
  FP, TN and FN individually, lists every FP and FN fixture by name, reports
  the denominator alongside every percentage, returns `None` (rendered `N/A`)
  for unavailable metrics, and attaches a Wilson 95% confidence interval to
  each. Synthetic reporting tests (`TestConfidenceIntervals`) are kept separate
  from the experimental observations.
- [x] **Audit experimental validity.** `quality.csv` carries a `validity`
  column; `reporting.classify` treats a non-`valid` row as invalid, so a
  malformed experiment is never counted as a successful negative. Stripped
  chain_09 was recorded **invalid** in the archived cross-origin run
  (strip_payload removed the sink's container div); the rewritten `strip_payload`
  keeps benign containers, so the re-run records it **valid** (`single-gadget`).
  Invalid experiments are excluded from accuracy.
- [x] **Resolve regression-reporting inconsistencies.** Both result sets are
  preserved (`reports/prev-*` and `reports/curr-*`, `quality.prev.csv`,
  `*-summary.prev.json`). Every changed fixture is documented in
  [PHASE-0-REVIEW.md §9](evaluation/PHASE-0-REVIEW.md). The seeded regression
  (14 → 10 flows) is **root-caused and fixed**: `namesSuppliedByPage` collected
  only `id` attributes, so fixtures supplying `currentScript` as
  `<img name="currentScript">` received a second carrier and the named access
  collapsed to an `HTMLCollection`. The fix collects both attributes; the re-run
  restores 14/14 flows and 10/10 `no-chain`.
- [x] **Establish reproducibility.** Git hashes, browser/runtime versions,
  dataset checksums (`dataset-checksums.txt`), raw reports (`reports/`),
  coverage gaps and warnings are all archived. `regenerate.py` rebuilds
  `quality.csv` and the summaries from the archived reports without `/tmp`;
  the reporting tests independently reproduce the results, and a second
  regeneration is byte-identical (`regenerate.py --check` passes).

## 7. Document-rooted candidate seeding (TASKS 0.2, 2026-12-28)

The `<img name="currentScript">` primitive was unreachable because the name
never entered the **candidate pool**: `sourceReadNames` misses a read whose base
is the host object `document`, and a local alias (`var cs =
document.currentScript`) shadows the name. The pool gained a third source,
`documentRootedValueNames(pageSource)`.

- [x] **Seeding landed and verified.** `cases/dom-clobbering/pos/chain-page-currentscript.html`
  reaches `chain` with `shapes: {currentScript: img, stageB: form, stageC:
  form}`, `currentScript` NECESSARY (0/1 flows survive its removal), and the
  carrier `<img name="currentScript" src=… data-dataset=… data-mode=…
  data-path=…>`.
- [x] **The method-call regression is root-caused.** The first attempt seeded
  from `documentRootedNames` unfiltered, which includes the IDL *methods*
  `createElement` and `querySelector`. Injecting `<img name="createElement">`
  shadows the method, so `document.createElement("script")` threw and the page
  stopped before its sink — every case calling `document.createElement`
  collapsed to `no-flow`, including three previously-passing controls. The
  diagnostic was `clobberableSources: {SOURCE-FROM-WINDOW: 3}` with
  `clobberableSinks: {}` and `taintflows: []`. The filter now excludes any name
  read as `document.X(...)`, matching the runtime's `isFunction(val)` guard.
- [x] **Offline regression tests.** `test_audit.test_document_rooted_seeding_reaches_candidate_pool`
  and `test_window_seeded_fixture_still_uses_forms` exercise the seeding rules
  without a browser.
- [x] **Suite green.** 18 pass, 0 fail, 1 skip; matrix `tp 10, fp 0, fn 0, tn 8`;
  FPR 0.0 (denominator 8, Wilson 95% CI [0.000, 0.324]; n = 18).

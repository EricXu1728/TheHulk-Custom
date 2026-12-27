# Phase 0 completion review — DOM-clobbering chain detection

Review date: 2026-12-27. Reviewer: cline (with ericx). This document is the
Phase 0 completion report required by TASKS.md. It answers three separate
questions in every section, and keeps them separate throughout:

1. **Implementation behaviour** — does the scanner do what it is programmed to
   do? (regression metrics)
2. **Ground-truth accuracy** — does its classification match an *independent*
   label? (accuracy metrics)
3. **Research support** — does the evidence support the hypothesis that the
   detector finds *control-flow-dependent* gadget chains?

---

## 1. Research hypothesis

> A DOM-clobbering gadget **chain** exists when earlier stages determine the
> *reachability* of later stages: an earlier branch governs whether a later
> source is read at all, and the chain's value reaches a sink only when every
> stage is present.

The hypothesis is **not** that several properties merely co-occur with a sink,
and **not** that several values are concatenated into one expression. It is
specifically about *control-flow dependency* between stages. The original
research corpus (`data/multi-gadget-chains`) was built around this: each fixture
header documents `Source → Branch → Source → Sink`.

## 2. Formal classification definitions

One definition set is used throughout every evaluation document. A result
satisfies **exactly one** classification:

| Classification | Definition | Decided by |
|---|---|---|
| **Single gadget** | Exactly one source contributes to a sink; the rest reach unrelated operations or the sink independently. | ablation: one necessary property |
| **Multiple independent observations** | Several properties are observed, but no dependency between them is demonstrated; removing any one leaves the flow intact. | ablation: zero necessary properties |
| **Multi-source data flow** | Several values contribute to *one* expression (e.g. `a + b + c`); the `+` merges every operand's taint. Each value is necessary for *that expression*, but no value gates another. | ablation: ≥2 necessary, **no** control-flow dependency |
| **Control-flow-dependent chain** | ≥2 necessary properties **and** an earlier stage determines the reachability of a later stage (the earlier branch governs whether the later source is read). | ablation **plus** a source reading of the branch structure |
| **Inconclusive** | Available evidence cannot establish the classification (a `no-flow` verdict that carries a coverage gap, or a run whose conditions are unknown). | report: gap present, or conditions unverified |
| **Invalid** | Experimental conditions invalidate the result (missing round, failed process, or preprocessing that removed a required component). | report: validity field |

**Necessity for an exact flow signature** vs **necessity for sink reachability.**
The ablation criterion tests whether removing a carrier makes a *recorded flow
signature* disappear. That is necessity for the **exact signature**, which is
stricter than necessity for **sink reachability**: a stage can be necessary for
the recorded signature (its value is in the signature) while a *different* value
would still reach the sink. `chain-page-concat.html` is the worked example —
each stage is necessary for the signature, but the reads are unconditional, so
no stage gates another. The scanner records the necessity result and the read
order separately; the gating claim is a manual source reading (see
`README-NECESSITY.md`, "Necessity is not gating").

**Every reported result identifies which definition it satisfies.** The
scorecard's confusion matrix is computed against the *research* definition
(control-flow-dependent chain); the case suite's `expected` labels are computed
against the *implementation* definition (the `.expected.json` verdict). The two
are reported as separate matrices and never merged.
**Every reported result identifies which definition it satisfies.** The
scorecard's confusion matrix is computed against the *research* definition
(control-flow-dependent chain); the case suite's `expected` labels are computed
against the *implementation* definition (the `.expected.json` verdict). The two
are reported as separate matrices and never merged.

## 3. Experimental methodology

- **Scanner.** `discover-chains-necessary.js` (ablation-based necessity), driven
  by `scan-necessary.sh` / `necessity-benchmark.py` / `cases/run-cases.py`.
- **Runtime.** Node v22.22.3, Chromium 123.0.6312.4 (Playwright), TheHulk proxy
  on port 8899. Git commit `1e1ec44` (branch `progress-check`); the seeded
  regression fix is committed on top (see §9 and provenance).
- **Two benchmark modes** over `data/multi-gadget-chains` (10 fixtures):
  - `seeded` — the fixture keeps its documented payload. Measures whether
    necessity analysis can *explain* a chain the fixture already demonstrates.
  - `stripped` — the region between `<body>` and the first `<script>` is
    deleted. The scanner must synthesize the markup itself. `baseline_flows: 0`
    is the control that matters.
- **Candidate carrier.** Cross-origin (`--candidate-href https://candidate.hulk/x/`)
  so fixtures gating on `!scriptUrl.startsWith(window.location.origin)` can
  reach their sink.
- **Case suite.** `cases/dom-clobbering/{pos,neg}/`, each case carrying a
  `<stem>.expected.json` with a written `why`. Scored by `cases/run-cases.py
  --summary`.

Raw per-fixture reports for every run are archived under
`evaluation/2026-12-27-grammar/reports/` (previous and current), so the
scorecard regenerates without `/tmp`.

## 4. Ground-truth methodology

Two independent label sets, never derived from the scanner's verdict:

- **Benchmark labels** (`evaluation/labels.csv`, 20 rows). Each fixture's
  `expected` comes from its **header documentation** and the dataset README —
  independent of any run. All 20 are `positive` (the dataset carries positive
  design labels only; there are no independent benchmark negatives).
- **Case labels** (`cases-summary.json` rows). Each case's `expected` comes from
  its `.expected.json` **design verdict** — a `chain` expectation is a positive,
  anything else a negative. This is the only source of scored negatives.

**Research ground truth vs implementation behaviour.** The benchmark labels
answer "does this fixture *design* a chain?" (research). The case labels answer
"what verdict *should* the scanner produce?" (implementation). `chain-page-concat.html`
is positive for the implementation (it should be `chain`) and negative for the
research question (its reads are unconditional, so it is not a
control-flow-dependent chain). Both labels are recorded; neither is dropped.

**Ambiguous cases are marked unreviewed.** A fixture whose research
classification cannot be settled from its header is left `expected=unknown` and
excluded from accuracy. None is currently ambiguous: every benchmark fixture's
header states its chain structure explicitly.

**Contradictory labels are prevented** by keying every label on
`(mode, fixture)` and rejecting duplicates in `reporting.score()` (the
`duplicates` list). The same fixture cannot silently receive two labels in one
report.

## 5. Positive and negative sample counts

| Source | Positives | Negatives | Scored | Invalid | Inconclusive | Unscored |
|---|---:|---:|---:|---:|---:|---:|
| Benchmark, seeded | 10 | 0 | 10 | 0 | 0 | 0 |
| Benchmark, stripped | 10 | 0 | 8 | 1 | 1 | 0 |
| Case suite | 1 | 2 | 3 | 0 | 0 | 0 |
| **Total scored** | **11** | **2** | **21** | **1** | **1** | **0** |

The benchmark's negative count is zero by construction (the dataset has no
independent negatives), which is why the case suite exists. The stripped
benchmark's one invalid row is `chain_09` (§8) and its one inconclusive row is
`chain_04` (six coverage gaps). The post-fix seeded run has no `no-flow`
verdicts, so it contributes no inconclusive rows.

## 6. Confusion matrices

**Implementation matrix** (case suite; `expected` from `.expected.json`):

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Expected positive | **TP 1** | FN 0 |
| Expected negative | FP 0 | **TN 2** |

Precision 1.0 (denominator 1), recall 1.0 (denominator 1), **FPR 0.0**
(denominator 2). Wilson 95% CI for FPR: [0.000, 0.614] — the denominator is 2,
so the interval is wide and the sample is small (disclosed in §7).

**Research matrix** (benchmark; `expected` from fixture headers, scored against
the control-flow definition):

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Expected positive | TP 0 | **FN 17** |
| Expected negative | FP 0 | TN 0 |

Recall 0/18 (the benchmark's one invalid row is excluded; its one inconclusive
row is retained but not scored). Precision and FPR are **N/A** (zero
denominators). No benchmark fixture reaches `chain`, so the research hypothesis
is **not yet supported on the dataset** — only on the synthetic
`chain-page-concat.html` case, and there the gating is unproven (§7).

**Retrospective matrix** (the Codex review of `chain-page-concat.html` against
the control-flow definition): one **FP** — the fixture is `chain` but its reads
are unconditional. This is the same fixture that is a TP in the implementation
matrix. The two matrices agree once the two questions are kept separate.

## 7. False-positive and false-negative analysis

**False positives (named).**

- `(retrospective, chain-page-concat.html)` — `chain` verdict against the
  control-flow definition. All three reads (`stageA.prefix`, `stageB.base`,
  `stageC.path`) occur unconditionally in one `+` expression; removing any one
  leaves one tainted flow at the same sink, only the source signature changes.
  This is a **multi-source data flow**, not a control-flow-dependent chain. The
  fixture is a correct TP for the implementation question and a correct FP for
  the research question.

**False negatives (named).** Every benchmark fixture is an FN against the
research definition (18 scored: 10 seeded + 8 stripped; the full list is those
rows, all `expected=positive`, none `chain`). The mechanism differs by mode:

- *Seeded* FNs are **control effects**, not discovery failures: the fixture's
  own payload makes every injected carrier redundant, so nothing is necessary
  and the verdict collapses to `no-chain`. The seeded mode measures
  explanation, not discovery.
- *Stripped* FNs are **grammar limits**: the candidate grammar cannot synthesize
  the markup that satisfies the chain. chain_09 is a **strip artifact** (§8);
  chain_04 carries six coverage gaps (the grammar cannot supply
  `CONFIG.unsafeRender`-style reads); the rest reach a sink but with fewer than
  two necessary properties.

**Denominators and small samples.** Every percentage in this review carries its
denominator. The case suite has **n = 3** (1 positive, 2 negatives); the
benchmark has **n = 18 scored** but **zero negatives**, so its FPR is N/A. No
rate here estimates a population: the Wilson intervals are wide (FPR CI
[0.000, 0.614] at n = 2) and are reported so the smallness is visible rather
than hidden behind a point estimate.

## 8. Invalid and inconclusive experiments

**Invalid (excluded from accuracy).**

- `(stripped, chain_09_cusdis_insertadjacenthtml.html)` — `strip_payload`
  removes the region between `<body>` and the first `<script>`, which contains
  `<div id="cusdis-comments">` (line 65, before the script at line 72). The
  sink's base is `container = getElementById("cusdis-comments")`, which is
  `null` once the div is stripped, so `checkTaintAtSinkInvokeFun`'s
  `isDOMElement(base)` fails and `insertAdjacentHTML` records no flow. The
  report carries **0 coverage gaps**, so the *grammar* satisfied every read, but
  the *experiment* removed a required application component. A direct Playwright
  probe with the div present reaches the sink and prints
  `Injecting custom template: <b>TPL</b>`. **Validity determination: invalid**
  (preprocessing artifact), recorded in `quality.csv`'s `validity` column and
  excluded from the accuracy calculation by `reporting.classify`.

**Inconclusive (retained, not scored).**

- `(stripped, chain_04)` — `no-flow` with six coverage gaps. The grammar cannot
  supply the read, so the negative is not conclusive.

The post-fix seeded run has **no** `no-flow` verdicts (all ten are `no-chain`),
so it contributes no inconclusive rows; the superseded cross-origin run had two
(seeded chain_09 and chain_10, each a single `dataset.*` gap), which the
`namesSuppliedByPage` fix removed (§9).

A `no-flow` with **zero** gaps is a *conclusive* negative, not inconclusive:
closing the coverage gaps did not by itself produce a flow. This is what dropped
the inconclusive counts and is recorded in `provenance.md`.

**No malformed or incomplete experiment is silently counted as a successful
negative:** the `validity` column and `reporting.classify`'s validity check
enforce this.

## 9. Regression analysis

Both result sets are preserved (`reports/prev-*` and `reports/curr-*`, with
`quality.prev.csv` and `*-summary.prev.json`). Every changed fixture:

| Mode | Fixture | Previous | Current | Cause |
|---|---|---|---|---|
| Seeded | chain_02 | no-chain (2 flows) | no-flow (0) | **fixed** — see below |
| Seeded | chain_09 | no-chain (1 flow) | no-flow (0) | **fixed** — see below |
| Seeded | chain_10 | no-chain (1 flow) | no-flow (0) | **fixed** — see below |
| Stripped | chain_02 | no-flow | single-gadget (2) | cross-origin carrier unblocks the gate |
| Stripped | chain_07 | no-flow | single-gadget (1) | grammar expansion |
| Stripped | chain_08 | no-flow | single-gadget (1) | two-carrier `document.scripts` shape |
| Stripped | chain_10 | no-flow | single-gadget (1) | cross-origin carrier |

**The seeded regression (14 → 10 flows) is root-caused and fixed.** The three
fixtures (02/09/10) each supply `currentScript` as `<img name="currentScript">`
— a `name`, not an `id`. `namesSuppliedByPage` collected only `id` attributes,
so the scanner injected a *second* `currentScript` carrier. Two same-named
elements turn the document's named access into an `HTMLCollection`, and the
page's `.src` / `.dataset` read failed, so the full-set round lost the baseline
flow. The fix collects both `id` and `name` attributes, so a name the page
already supplies is no longer re-injected. Verified by re-running the seeded
benchmark: **14/14 baseline flows restored, 10/10 `no-chain`** (see
`reports/` and the re-run summary). This is a seeded-mode control effect, not a
discovery regression, but it is now accounted for rather than documented as an
open effect.

**Comparability.** The previous and current runs differ in experimental
configuration (carrier origin, candidate grammar). They are reported side by
side with the configuration difference stated, **not** as a like-for-like
comparison. The fixture IDs match; source revisions and runtime versions are
recorded in `provenance.md`.

**Acceptance criteria kept open.** The Phase 0.1 literal criterion
("`script.src` carrying the anchor's `href` rather than `/local/`") stays open:
`chain-page-nopayload.html` is `no-chain` (the fixture's default already yields
the identical signature), and the reflected variant satisfies the criterion but
is recorded as a *separate* entry, not as satisfaction of the original fixture's
criterion. TASKS 0.3/0.4 remain unchecked (0.5 is complete).

## 10. Known limitations

- **Necessity ≠ gating.** Ablation proves a read must occur for the flow to be
  recorded; it does not prove one read *controls* the next. The gating claim is
  a manual source reading. This is the central limit on the research claim.
- **`strip_payload` deletes application scaffolding.** chain_09's conclusive
  negative is about the *grammar*, not the *page*. Whether to keep benign
  container divs (and re-run) or record the fixture as the limitation is an open
  design decision, deliberately deferred.
- **The candidate grammar is incomplete.** `<img name="currentScript">` and the
  `cid:` scheme are still unsynthesized (TASKS 0.2). Deeper reads stay anchors
  and surface as coverage gaps.
- **Seeded-mode displacement.** Injected markup lands *before* the fixture
  payload; a name the page supplies must not be re-injected (now fixed for
  `id`/`name`, but the general rule is a standing constraint).
- **Small samples.** The case suite has n = 3; the benchmark has zero negatives.
  No rate estimates a population.
- **`scan-necessary.sh` defaults the carrier to the site URL.** Only the
  benchmark drivers default cross-origin; single-page runs that gate on origin
  must pass `--candidate-href` explicitly.

## 11. Outstanding checklist items

From TASKS.md, still unchecked (deferred tasks remain unchecked):

- **0.1** literal acceptance criterion (open; reflected variant recorded
  separately).
- **0.2** `<img name="currentScript">` and `cid:` scheme shapes.
- **0.3** positive cases: one `pos/` case per clobbering primitive; the
  remaining 0.2 shapes.
- **0.4** negatives: necessary-but-ungated, sanitized source, infeasible branch,
  wrong element type, sink not instrumented, dead code, ordering regression.
- **0.6** (optional) distinguish necessity from gating explicitly; emit a chain
  graph.
- Phases 1–5 (prototype pollution, script gadgets, attribute injection, DOM
  XSS, consolidation) — all unevaluated.

(0.5 is now complete: both baseline numbers are recorded in `cases/README.md`
and confirmed against the archived `output/LOCAL-SITE-SCAN-12-22-*` runs.)

## 12. Explicit pass/fail decision

**Phase 0 is NOT complete.** The decision is **fail**, for three reasons that
the rules for marking tasks complete enforce:

1. **A passing unit test does not establish experimental correctness.** The 33
   tests pass, but they test reporting arithmetic and archived checksums, not
   the research claim.
2. **A recorded `chain` verdict does not independently establish a genuine
   dependent chain.** The only `chain` verdict on a payload-free fixture
   (`chain-page-concat.html`) is a *multi-source data flow* with unconditional
   reads — a false positive for control-flow dependency. No fixture on the
   dataset reaches `chain`.
3. **A zero false-positive rate does not establish general robustness.** FPR
   0.0 rests on n = 2 negatives (Wilson CI [0.000, 0.614]); the benchmark has no
   negatives at all.

**What passes:** the implementation behaves as programmed (question 1) — the
ablation criterion, the coverage-gap reporting, the validity exclusion, and the
seeded-regression fix are all verified against archived evidence. **What remains
unresolved:** ground-truth accuracy (question 2) and research support
(question 3). The research hypothesis — control-flow-dependent chains — is
**not yet supported** by any dataset fixture, and the one synthetic `chain`
verdict does not demonstrate gating.

Phase 0 proceeds to prototype pollution only after 0.3–0.4 land and the
research definition is exercised by a case whose gating is proven by source
reading, not merely by a `chain` verdict.
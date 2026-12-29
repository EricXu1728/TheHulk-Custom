# Phase 0 completion review — DOM-clobbering chain detection

**Decision, re-verified 2026-12-28 — Phase 0 remains FAIL.** The case suite now
holds eighteen implementation regression expectations (ten positives, eight
negatives) and all eighteen pass; the false-positive rate is **0.0** on a
denominator of eight (Wilson 95% CI [0.000, 0.324]), precision 1.0 and recall
1.0 on a denominator of ten. The research benchmark still has zero chain
verdicts and no independently labelled negatives: its discovery recall is 0/10
seeded and 0/9 stripped, and its false-positive rate is unavailable. The two
TASKS 0.2 primitives (`<img name="currentScript">` and the attribute-value
`cid:` context) now have passing `pos/` cases, and the scanner change that made
the first one reachable is root-caused, fixed, and covered by an offline
regression test.

[Recomputed metrics](2026-12-27-grammar/metrics.json) · [Scorecard](scorecard.md)
· [Archive verification](2026-12-27-grammar/provenance.md)

1. **Implementation behaviour** — does the scanner do what it is programmed to
   do? (regression metrics)
2. **Ground-truth accuracy** — does its classification match an *independent*
   label? (accuracy metrics)
3. **Research support** — does the evidence support the hypothesis that the
   detector finds *control-flow-dependent* gadget chains?

---

## 1. Research hypothesis and objectives

> A DOM-clobbering gadget **chain** exists when earlier stages determine the
> *reachability* of later stages: an earlier branch governs whether a later
> source is read at all, and the chain's value reaches a sink only when every
> stage is present.

The hypothesis is **not** that several properties merely co-occur with a sink,
and **not** that several values are concatenated into one expression. It is
specifically about *control-flow dependency* between stages. The original
research corpus (`data/multi-gadget-chains`) was built around this: each fixture
header documents `Source → Branch → Source → Sink`.

Phase 0's stated objective (TASKS.md) is to **harden the detector on cases it
was built for** before adding any new class, with the exit criterion: *all
`pos/` detected, all `neg/` correctly rejected, and the two baseline numbers
recorded.* That criterion is now met. What Phase 0 additionally has to answer —
and what keeps it open — is whether the hardened detector finds the chains the
*hypothesis* describes.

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

**Single-source data flow** is the degenerate case of the third row: one value
reaches the sink, so ablation cannot show a dependency at all.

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

**Recorded source order vs causal order.** `report.chain` is the
*instrumented source order* of the sink-value taint reads — the order in which
the `+` operator's taint propagation happened to record them. It is **not** the
gate order and not a causal order. `chain-page-gated.html` is the worked
example: its gates are read first (`stageA.enabled`, `stageB.active`) but the
recorded order is `stageC, stageB, stageA`. The two are reported separately in
every table below and are never merged.

**A multi-source expression is insufficient evidence of control-flow
dependency**, and **a change in flow signature is insufficient evidence that
sink reachability depends on every contributing property.** Both rules are
applied in §6 and §7.

The case suite measures agreement with implementation expectations.
The benchmark measures agreement with design labels. The retrospective
review considers a separate question about control flow.

## 3. Experimental methodology

- **Scanner.** `discover-chains-necessary.js` (ablation-based necessity), driven
  by `scan-necessary.sh` / `necessity-benchmark.py` / `cases/run-cases.py`.
- **Runtime.** Node v22.22.3, Chromium 123.0.6312.4 (Playwright), TheHulk proxy
  on port 8899. Git commit `e5fcd18` (branch `progress-check`) plus the
  uncommitted document-rooted seeding change described in §9.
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
  --summary`. The runner binds a **fresh** site port per run, which is what
  avoids the proxy's `host:port`-keyed instrumented-JS cache (TASKS.md "Known
  risks"); a reused port serves stale code and silently changes verdicts.

Raw per-fixture reports for every run are archived under
`evaluation/2026-12-27-grammar/reports/` (previous and current), so the
scorecard regenerates without `/tmp`.

## 4. Ground-truth methodology

Two label sets serve different purposes. The regression expectations are not independent research ground truth.

- **Benchmark labels** (`evaluation/labels.csv`, 38 rows: 20 benchmark + 18
  case). Each benchmark fixture's `expected` comes from its **header
  documentation** and the dataset README — independent of any run. All 20 are
  `positive` (the dataset carries positive design labels only; there are no
  independent benchmark negatives).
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
| Benchmark, stripped | 10 | 0 | 9 | 0 | 1 | 0 |
| Case suite | 10 | 8 | 18 | 0 | 0 | 0 |
| Benchmark records (two modes) | 20 | 0 | 19 | 0 | 1 | 0 |

The benchmark's negative count is zero by construction (the dataset has no
independent negatives), which is why the case suite exists. The stripped
benchmark's one inconclusive row is `chain_04` (six coverage gaps); its former
invalid row `chain_09` became a valid `single-gadget` experiment once
`strip_payload` was rewritten to keep benign container divs (§8). The post-fix
seeded run has no `no-flow` verdicts, so it contributes no inconclusive rows.

## 6. Confusion matrices

Four matrices, never merged. Each reports its denominators and Wilson 95%
intervals; `N/A` marks an unavailable metric.

**(a) Implementation regression suite** (case suite; `expected` from
`.expected.json`):

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Expected positive | **TP 10** | FN 0 |
| Expected negative | FP 0 | **TN 8** |

TP 10, FP 0, TN 8, FN 0. Invalid 0, inconclusive 0, unscored 0, scored 18.
Precision 1.0 (denominator 10, CI [0.722, 1.000]), recall 1.0 (denominator 10,
CI [0.722, 1.000]), **FPR 0.0** (denominator 8, CI [0.000, 0.324]).

**(b) Research-definition evaluation** (the retrospective reading of the same
fixtures against control-flow dependency):

| | Gated chain | Not gated |
|---|---:|---:|
| Expected gated | **TP 1** (`chain-page-gated`) | FN 0 |
| Expected not gated | **FP 9** | TN 0 |

The nine FPs are the ten `chain` verdicts minus `chain-page-gated`: the seven
per-sink cases, `chain-page-concat`, and the two new 0.2 cases
(`chain-page-cid-breakout`, `chain-page-currentscript`) — all multi-source data
flows with unconditional reads. Precision 1/10, recall 1/1, **FPR 9/9 = 1.0**
(denominator 9, CI [0.706, 1.000]). This is the *research* FPR and it is **not**
the implementation FPR in (a): the same fixture is a TP in (a) and an FP in (b).

**(c) Seeded benchmark** (control; `expected` from fixture headers):

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Expected positive | TP 0 | **FN 10** |
| Expected negative | FP 0 | TN 0 |

Recall 0/10 (CI [0.000, 0.278]). Precision N/A (denominator 0). **FPR N/A**
(denominator 0). Invalid 0, inconclusive 0.

**(d) Stripped benchmark** (discovery; `expected` from fixture headers):

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Expected positive | TP 0 | **FN 9** |
| Expected negative | FP 0 | TN 0 |

Recall 0/9 (CI [0.000, 0.299]). Precision N/A (denominator 0). **FPR N/A**
(denominator 0). Invalid 0 scored (the historical `aa23df` run is excluded, §8),
inconclusive 1 (`chain_04`).

There are 19 scored benchmark records for ten distinct pages. The two modes ask
different questions and are never pooled.

## 7. False-positive and false-negative analysis

**False positives (named), research matrix (b).**

- `(retrospective, chain-page-concat.html)` — `chain` verdict against the
  control-flow definition. All three reads (`stageA.prefix`, `stageB.base`,
  `stageC.path`) occur unconditionally in one `+` expression; removing any one
  leaves one tainted flow at the same sink, only the source signature changes.
  This is a **multi-source data flow**, not a control-flow-dependent chain.
- `(retrospective, chain-page-{eval,function,innerhtml,document-write,
  insertadjacenthtml,script-text}.html)` — the same structure, one per sink
  category. Each is a correct TP for the implementation question and a correct
  FP for the research question.
- `(retrospective, chain-page-cid-breakout.html)` — same: the three operands are
  concatenated unconditionally into an `innerHTML` attribute value.
- `(retrospective, chain-page-currentscript.html)` — same. Its `currentScript`
  link *is* a gate (`cs.dataset.mode` guards the rest), but `stageB`/`stageC`
  are read unconditionally, so the fixture is a grammar positive and a
  multi-source data flow, not a fully gated chain.

**False negatives (named).** All ten seeded records and stripped records 01,
02, 03, 05, 06, 07, 08, 09 and 10 disagree with their positive design labels.
The archived counts alone cannot establish the cause of each disagreement.
Stripped 04 is excluded as inconclusive, as detailed below.

**Denominators and small samples.** Every percentage in this review carries its
denominator. The case suite has **n = 18** (10 positives, 8 negatives); the
benchmark has **n = 19 scored** but **zero negatives**, so its FPR is N/A. No
rate here estimates a population: the Wilson intervals are wide (FPR CI
[0.000, 0.324] at n = 8) and are reported so the smallness is visible rather
than hidden behind a point estimate.

## 8. Invalid and inconclusive experiments

**Invalid (excluded from accuracy).**

- `(stripped, chain_09_cusdis_insertadjacenthtml.html)` — in the *archived*
  cross-origin run, `strip_payload` removed the region between `<body>` and the
  first `<script>`, which contains `<div id="cusdis-comments">` (line 65, before
  the script at line 72). The sink's base is `container =
  getElementById("cusdis-comments")`, which is `null` once the div is stripped,
  so `checkTaintAtSinkInvokeFun`'s `isDOMElement(base)` fails and
  `insertAdjacentHTML` records no flow. That run was recorded **invalid**. The
  `strip_payload` rewrite (which walks the payload region and drops only the
  `<img|form|a>` gadgets carrying `name=`/`id=`, keeping comments and benign
  containers) preserves the div, so the re-run records chain_09 as a **valid**
  `single-gadget` experiment (`commentTemplate` necessary). The invalid run's
  report (SHA-256 `aa23df02…e8aa`, verdict `no-flow`, 0 coverage gaps, empty
  ablations — a complete experiment whose sink container was stripped away)
  was overwritten in the working tree at `e5fcd18` and is recovered from git
  blob `877d877` as
  `reports/prev-stripped/chain_09_cusdis_insertadjacenthtml.invalid-877d877.json`;
  its `invalid` status was a hardcoded rule in `regenerate.py` at `877d877`,
  not a field of the report (see `provenance.md`, "The three distinct
  stripped chain_09 runs"). The scored `prev-stripped` record is the *other*
  earlier run (`40e068…`, `no-flow` with 4 coverage gaps, pinned by
  `quality.prev.csv` and `stripped-summary.prev.json`); the three runs are
  disambiguated there by run identifier.

**Inconclusive (retained, not scored).**

- `(stripped, chain_04)` — `no-flow` with six coverage gaps. The grammar cannot
  supply the read, so the negative is not conclusive.

The post-fix seeded run has **no** `no-flow` verdicts (all ten are `no-chain`),
so it contributes no inconclusive rows; the superseded cross-origin run had two
(seeded chain_09 and chain_10, each a single `dataset.*` gap), which the
`namesSuppliedByPage` fix removed (§9).

Zero gaps alone cannot establish validity. Both runs have truncation
warnings for case 06. Historical scores retain those rows. Excluding them
as a sensitivity check leaves recall at 0/9 seeded and 0/8 stripped.

## 9. Regression analysis

The archived seeded control dropped from 14 to 10 full-set flows on 02, 09 and
10 combined and then recovered to 14. The intermediate summary
is `seeded-summary.prev.json` with raw reports under `reports/curr-seeded/`.
The earlier local-filter pair is indexed by `quality.prev.csv`.
Stripped cases 02, 07, 08 and 10 changed from no-flow to single-gadget.
The comparison spans configuration changes and cannot isolate a single cause.

**The seeded regression (14 → 10 flows) is root-caused and fixed.** The three
fixtures (02/09/10) each supply `currentScript` as `<img name="currentScript">`
— a `name`, not an `id`. `namesSuppliedByPage` collected only `id` attributes,
so the scanner injected a *second* `currentScript` carrier. Two same-named
elements turn the document's named access into an `HTMLCollection`, and the
page's `.src` / `.dataset` read failed, so the full-set round lost the baseline
flow. The fix collects both `id` and `name` attributes, so a name the page
already supplies is no longer re-injected. Verified by re-running the seeded
benchmark: **14/14 baseline flows restored, 10/10 `no-chain`**.

**The document-rooted seeding regression (2026-12-28) is root-caused and fixed.**
TASKS 0.2's `<img name="currentScript">` primitive was unreachable because the
name never entered the *candidate pool*: `sourceReadNames` misses a read whose
base is the host object `document`, and a local alias (`var cs =
document.currentScript`) shadows the name. The pool gained a third source,
`documentRootedValueNames(pageSource)`.

The **first** attempt seeded from `documentRootedNames` unfiltered, which
returns every name read through `document` — including the IDL **methods**
`createElement` and `querySelector`. Injecting `<img name="createElement">`
shadows the method, so `var script = document.createElement("script")` threw
`is not a function` and the page stopped before its sink. The symptom was
diagnostic: the window sources still recorded (`clobberableSources:
{SOURCE-FROM-WINDOW: 3}`) but `clobberableSinks` was `{}` and `taintflows`
`[]`, so **every** case that calls `document.createElement` collapsed to
`no-flow` — including the three previously-passing controls
(`concat`, `gated`, `innerhtml`). The filter now excludes any name read as
`document.X(...)`, matching the runtime's own `isFunction(val)` guard in
`taint-sources.js`. After the fix the suite is green again (18 pass, 0 fail)
and `chain-page-currentscript` reaches `chain` with the img carrier necessary.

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
criterion.

## 10. Known limitations

- **Necessity ≠ gating.** Ablation proves a read must occur for the flow to be
  recorded; it does not prove one read *controls* the next. The gating claim is
  a manual source reading. This is the central limit on the research claim.
  `chain-page-gated.html` is the first fixture designed so the *reads themselves*
  are control-flow dependent (each stage's read sits inside a branch opened by
  the previous stage), so it is a positive for the research definition as well
  as the implementation one — but the gating is still established by a source
  reading, not by ablation alone.
- **`report.chain` is source order, not causal order.** The instrumented read
  locations give a deterministic order; they do not establish that one stage
  causes another. Reported separately throughout (§2).
- **`strip_payload` deletes application scaffolding (resolved).** The old
  `strip_payload` removed the whole region between `<body>` and the first
  `<script>`, deleting chain_09's sink container and recording an *invalid*
  experiment. The rewrite walks the payload region and drops only the
  `<img|form|a>` gadgets that carry `name=`/`id=`, keeping comments and benign
  containers, so chain_09 is now a valid `single-gadget` experiment. The
  superseded invalid run is preserved as
  `reports/prev-stripped/chain_09_cusdis_insertadjacenthtml.invalid-877d877.json`
  (recovered from git; see `provenance.md`).
- **The candidate grammar is incomplete.** The `cid:` *emitter* is not
  implemented (the case exercises the attribute-value context through
  `candidateHref` instead). Deeper reads stay anchors and surface as coverage
  gaps. A document-rooted name read only as a method gets no carrier at all —
  correct for `document.createElement`, but it means a page that clobbers a
  *method* name is invisible to the scanner.
- **Seeded-mode displacement.** Injected markup lands *before* the fixture
  payload; a name the page supplies must not be re-injected (now fixed for
  `id`/`name`, but the general rule is a standing constraint).
- **Small samples.** The case suite has n = 18; the benchmark has zero
  negatives. No rate estimates a population.
- **`scan-necessary.sh` defaults the carrier to the site URL.** Only the
  benchmark drivers default cross-origin; single-page runs that gate on origin
  must pass `--candidate-href` explicitly.
- **Proxy cache keyed by `host:port`.** Reusing a port after editing a page
  serves stale instrumented JS. `run-cases.py` binds a fresh port per run; a
  manual `scan-necessary.sh` run on a reused port can report a verdict the
  current source does not produce.

## 11. Outstanding checklist items

From TASKS.md, still unchecked:

- **0.1** literal acceptance criterion (open; the reflected variant is recorded
  separately, not as satisfaction of it).
- **0.6** (optional) distinguish necessity from gating explicitly; emit a chain
  graph.
- Phases 1–5 (prototype pollution, script gadgets, attribute injection, DOM
  XSS, consolidation) — all unevaluated.

Complete: **0.2** (all five shapes, including `<img name="currentScript">` and
the `cid:` context), **0.3** (ten `pos/` cases, one per sink plus the gated,
attribute-value and document-rooted primitives), **0.4** (eight `neg/` cases),
**0.5** (both baseline numbers recorded in `cases/README.md`).

## 12. Explicit pass/fail decision

**Phase 0 is NOT complete.** The decision is **fail**, for four reasons that
the rules for marking tasks complete enforce:

1. **A passing unit test does not establish experimental correctness.** The 39
   tests pass, but they test reporting arithmetic, archived checksums, and the
   candidate-seeding rules — not the research claim.
2. **A recorded `chain` verdict does not independently establish a genuine
   dependent chain.** Nine of the ten `chain` verdicts are *multi-source data
   flows* with unconditional reads — false positives for control-flow
   dependency. Only `chain-page-gated.html` has branch-gated reads, and its
   gating is still established by a source reading, not by ablation alone. No
   fixture on the *dataset* reaches `chain`.
3. **A zero false-positive rate does not establish general robustness.** FPR
   0.0 rests on n = 8 negatives (Wilson CI [0.000, 0.324]); the benchmark has no
   negatives at all, so its FPR is N/A.
4. **A mandatory requirement remains open.** The Phase 0.1 literal acceptance
   criterion is not met by the fixture it was written for.

**Scope of verification.** The eighteen saved case-suite regression expectations
match (ten positives detected, eight negatives rejected). This supports a narrow
implementation check across every clobbering sink, the two TASKS 0.2 primitives,
and six failure modes. It cannot establish general scanner correctness,
independent classification accuracy, or the hypothesis of automated
control-flow chain discovery.

**What would change the decision.** A dataset fixture reaching `chain` under the
control-flow definition with its gating established by ablation (TASKS 0.6), or
an independently labelled negative set on the benchmark so its FPR is computable.


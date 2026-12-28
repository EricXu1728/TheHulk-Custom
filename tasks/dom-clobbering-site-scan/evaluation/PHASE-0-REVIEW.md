# Phase 0 completion review — DOM-clobbering chain detection

**Decision on December 27, 2026 — Phase 0 remains open.** The case suite now
holds sixteen implementation regression expectations (eight positives, eight
negatives) and all sixteen pass; the false-positive rate is **0.0** on a
denominator of eight (Wilson 95% CI [0.000, 0.324]). The research benchmark
still has zero chain verdicts and no independently labelled negatives. Its
discovery recall is 0/9 on scored stripped rows. Its false-positive rate is
unavailable.

[Recomputed metrics](2026-12-27-grammar/metrics.json) · [Scorecard](scorecard.md)
· [Archive verification](2026-12-27-grammar/provenance.md)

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

The case suite measures agreement with implementation expectations.
The benchmark measures agreement with design labels. The retrospective
review considers a separate question about control flow.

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

Two label sets serve different purposes. The regression expectations are not independent research ground truth.

- **Benchmark labels** (`evaluation/labels.csv`, 36 rows: 20 benchmark + 16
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
| Case suite | 8 | 8 | 16 | 0 | 0 | 0 |
| Benchmark records (two modes) | 20 | 0 | 19 | 0 | 1 | 0 |

The benchmark's negative count is zero by construction (the dataset has no
independent negatives), which is why the case suite exists. The stripped
benchmark's one inconclusive row is `chain_04` (six coverage gaps); its former
invalid row `chain_09` became a valid `single-gadget` experiment once
`strip_payload` was rewritten to keep benign container divs (§8). The post-fix
seeded run has no `no-flow` verdicts, so it contributes no inconclusive rows.

## 6. Confusion matrices

**Implementation matrix** (case suite; `expected` from `.expected.json`):

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Expected positive | **TP 8** | FN 0 |
| Expected negative | FP 0 | **TN 8** |

Precision 1.0 (denominator 8), recall 1.0 (denominator 8), **FPR 0.0**
(denominator 8). Wilson 95% CI for FPR: [0.000, 0.324] — the denominator is 8,
so the interval is narrower than at n = 2 but the sample is still small
(disclosed in §7). The eight positives are one per clobbering sink (`eval`,
`new Function`, `innerHTML`, `document.write`, `insertAdjacentHTML`,
`script.textContent`) plus the concatenation chain and the branch-gated chain;
the eight negatives are the sanitized source, infeasible branch, unsinked sink,
dead code, wrong element type, ordering regression, and the two payload-free
controls.

**Benchmark matrices by mode**

| Mode | TP | FP | TN | FN | Recall | FPR |
|---|---:|---:|---:|---:|---:|---|
| Seeded control | 0 | 0 | 0 | 10 | 0/10 | N/A |
| Stripped discovery | 0 | 0 | 0 | 9 | 0/9 | N/A |

There are 19 scored records for ten distinct pages. Precision is unavailable
in both modes. Pooling the two modes would mix different experimental questions.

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

**False negatives by fixture ID.** All ten seeded control records and
stripped records 01, 02, 03, 05, 06, 07, 08, 09 and 10 disagree with their
positive design labels. The archived counts alone cannot establish the cause
of each disagreement. Stripped 04 is excluded as inconclusive, as detailed below.

**Denominators and small samples.** Every percentage in this review carries its
denominator. The case suite has **n = 16** (8 positives, 8 negatives); the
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
  `single-gadget` experiment (`commentTemplate` necessary). The archived
  `stripped-summary.json` and `quality.csv` carry the re-run; the superseded
  invalid run remains under `reports/prev-stripped/` and
  `stripped-summary.prev.json`.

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

The archived seeded control dropped from 14 to 10 full-set flows on
02, 09 and 10 combined and then recovered to 14. The intermediate summary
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
  `chain-page-gated.html` is the first fixture designed so the *reads themselves*
  are control-flow dependent (each stage's read sits inside a branch opened by
  the previous stage), so it is a positive for the research definition as well
  as the implementation one — but the gating is still established by a source
  reading, not by ablation alone.
- **`strip_payload` deletes application scaffolding (resolved).** The old
  `strip_payload` removed the whole region between `<body>` and the first
  `<script>`, deleting chain_09's sink container and recording an *invalid*
  experiment. The rewrite walks the payload region and drops only the
  `<img|form|a>` gadgets that carry `name=`/`id=`, keeping comments and benign
  containers, so chain_09 is now a valid `single-gadget` experiment. The
  superseded invalid run is preserved under `reports/prev-stripped/`.
- **The candidate grammar is incomplete.** `<img name="currentScript">` and the
  `cid:` scheme are still unsynthesized (TASKS 0.2). Deeper reads stay anchors
  and surface as coverage gaps.
- **Seeded-mode displacement.** Injected markup lands *before* the fixture
  payload; a name the page supplies must not be re-injected (now fixed for
  `id`/`name`, but the general rule is a standing constraint).
- **Small samples.** The case suite has n = 16; the benchmark has zero negatives.
  No rate estimates a population.
- **`scan-necessary.sh` defaults the carrier to the site URL.** Only the
  benchmark drivers default cross-origin; single-page runs that gate on origin
  must pass `--candidate-href` explicitly.

## 11. Outstanding checklist items

From TASKS.md, still unchecked (deferred tasks remain unchecked):

- **0.1** literal acceptance criterion (open; reflected variant recorded
  separately).
- **0.2** `<img name="currentScript">` and `cid:` scheme shapes.
- **0.6** (optional) distinguish necessity from gating explicitly; emit a chain
  graph.
- Phases 1–5 (prototype pollution, script gadgets, attribute injection, DOM
  XSS, consolidation) — all unevaluated.

(0.3 is now complete: `pos/` holds one case per clobbering sink — `eval`,
`new Function`, `innerHTML`, `document.write`, `insertAdjacentHTML`,
`script.textContent` — plus the concatenation chain and the branch-gated chain,
all detected as `chain`. 0.4 is now complete: `neg/` holds the sanitized source,
infeasible branch, unsinked sink, dead code, wrong element type, ordering
regression, and the two payload-free controls, all correctly rejected. 0.5 is
complete: both baseline numbers are recorded in `cases/README.md` and confirmed
against the archived `output/LOCAL-SITE-SCAN-12-22-*` runs.)

## 12. Explicit pass/fail decision

**Phase 0 is NOT complete.** The decision is **fail**, for three reasons that
the rules for marking tasks complete enforce:

1. **A passing unit test does not establish experimental correctness.** The 36
   tests pass, but they test reporting arithmetic and archived checksums, not
   the research claim.
2. **A recorded `chain` verdict does not independently establish a genuine
   dependent chain.** The `chain` verdicts on the payload-free fixtures are
   *multi-source data flows* with unconditional reads (`chain-page-concat` and
   the six sink cases) — false positives for control-flow dependency. Only
   `chain-page-gated.html` has branch-gated reads, and its gating is still
   established by a source reading, not by ablation alone. No fixture on the
   *dataset* reaches `chain`.
3. **A zero false-positive rate does not establish general robustness.** FPR
   0.0 rests on n = 8 negatives (Wilson CI [0.000, 0.324]); the benchmark has no
   negatives at all.

**Scope of verification.** The sixteen saved case-suite regression expectations
match (eight positives detected, eight negatives rejected). This supports a
narrow implementation check across every clobbering sink and six failure modes.
It cannot establish general scanner correctness, independent classification
accuracy, or the hypothesis of automated control-flow chain discovery.

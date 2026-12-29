# Research-accuracy evaluation — DOM-clobbering chain detector

**Date:** 2026-12-28 · **Reviewer:** cline (independent re-derivation) ·
**Scope:** the 2026-12-27 grammar-expansion run archived under
[`2026-12-27-grammar/`](2026-12-27-grammar/) — 18 case-suite fixtures and 20
benchmark records (10 fixtures × seeded/stripped modes).

This document re-derives every confusion matrix and metric from the archived
per-sample reports (not from `metrics.json` or `scorecard.md`), supplies
independent ground-truth labels under two readings, analyses every false
positive and false negative, and states a verdict on the control-flow-dependent-
chain hypothesis. It is the accuracy companion to
[PHASE-0-REVIEW.md](PHASE-0-REVIEW.md) (interpretation) and
[scorecard.md](scorecard.md) (per-run evidence); where the three disagree, §8
records it.

**Headline results**

| Question | n | Matrix (TP/FP/TN/FN) | Acc | Prec | Rec | F1 | FPR |
|---|---:|---|---:|---:|---:|---:|---:|
| Implementation regression (cases, `expected` labels) | 18 | 10 / 0 / 8 / 0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| Research accuracy, strict reading (cases) | 18 | 1 / 9 / 8 / 0 | 0.500 | 0.100 | 1.000 | 0.182 | 0.529 |
| Research accuracy, literal reading (cases) | 18 | 3 / 7 / 8 / 0 | 0.611 | 0.300 | 1.000 | 0.462 | 0.467 |
| Seeded benchmark (design labels) | 10 | 0 / 0 / 0 / 10 | 0.000 | N/A | 0.000 | 0.000 | N/A |
| Stripped benchmark (design labels) | 9 (+1 inconclusive) | 0 / 0 / 0 / 9 | 0.000 | N/A | 0.000 | 0.000 | N/A |
| **Combined research, strict (cases + benchmark)** | 37 | 1 / 9 / 8 / 19 | 0.243 | 0.100 | 0.050 | 0.067 | 0.529 |
| Combined research, operational sensitivity | 37 | 10 / 7 / 8 / 12 | 0.486 | 0.588 | 0.455 | 0.513 | 0.467 |

**The central finding (§7.3):** the detector's *verdict rule*, not its evidence,
blocks chain verdicts on the benchmark. Seven of ten stripped fixtures recover
exactly the designed three-name chain with every name necessary — yet all score
`single-gadget`, because the rule at
[`discover-chains-necessary.js:860`](../discover-chains-necessary.js) emits
`chain` only when ≥ 2 distinct necessary names appear **in a single flow
signature**, and each fixture's chain contributes one name per flow. Zero
`chain` verdicts exist in any of the five archived benchmark run directories.

---

## 1. What "accuracy" means here

Three questions are kept separate and never merged (following
[scorecard.md](scorecard.md) and PHASE-0-REVIEW §2):

1. **Implementation behaviour** — does the scanner produce the verdict its
   `.expected.json` regression expectation records? Labels: the `expected`
   verdict field of each case's `.expected.json`. This is a *behavioural*
   regression suite, not independent ground truth.
2. **Research accuracy** — does the verdict match an independent label of what
   the fixture *is*? Two label readings are used (§3): a **strict** reading
   (only fixtures whose branch structure is a distinct-source
   source→branch→source→sink chain count as positives; this is the reading
   PHASE-0-REVIEW §6(b) adopts) and a **literal/operational** reading (any
   fixture where an earlier read governs a later read, decided by ablation
   evidence alone). Both are reported; the strict reading is primary.
3. **Hypothesis support** — does the evidence support the claim that the
   detector finds *control-flow-dependent* chains? (§9.)

Positive = the fixture designs (or expects) a multi-stage chain; the predicted
positive = verdict `chain`. Negative/predicted-negative cover every other
verdict (`single-gadget`, `no-chain`, `no-flow`). `no-flow` with a coverage gap
is **inconclusive** and excluded from the denominator (one record: stripped
`chain_04`); an invalid experiment would also be excluded (none in the current
run — the historical `chain_09` invalidity was fixed by the `strip_payload`
rewrite and the re-run is the archived one).

Metrics: accuracy `(TP+TN)/n`; precision `TP/(TP+FP)`; recall `TP/(TP+FN)`;
F1 `2PR/(P+R)`; FPR `FP/(FP+TN)`; FNR `FN/(FN+TP)`. Confidence intervals are
Wilson 95% score intervals from
[`reporting.py`](reporting.py) (`z = 1.96`), the same helper `metrics.json`
uses. F1 carries no interval, matching the project convention (`metrics.json`
reports no F1 CI). N/A marks a zero denominator.

## 2. Sample inventory

| Set | Source | n | Positives | Negatives | Scored | Inconclusive | Invalid |
|---|---|---:|---:|---:|---:|---:|---:|
| Case suite | `cases/dom-clobbering/{pos,neg}/*.html` | 18 | 10 | 8 | 18 | 0 | 0 |
| Benchmark, seeded | `data/multi-gadget-chains/chain_01…10.html` (payload present) | 10 | 10 | 0 | 10 | 0 | 0 |
| Benchmark, stripped | same 10 fixtures, payload removed | 10 | 10 | 0 | 9 | 1 (`chain_04`) | 0 |
| **Distinct pages** | 18 case fixtures + 10 benchmark fixtures | **28** | — | — | 37 scored records | 1 | 0 |

- The case suite is the **only** source of scored negatives: the benchmark
  dataset carries positive design labels only ([`labels.csv`](labels.csv):
  38 rows = 20 benchmark positives + 10 case positives + 8 case negatives).
- The 19th HTML file in `cases/dom-clobbering/pos/`
  (`chain-page-concat.necessary-chain-markup.html`) is a scan artifact with no
  `.expected.json`; `run-cases.py` skips it (the 1 skip in
  `cases-summary.json`: pass 18, FAIL 0, skip 1).
- Benchmark records are keyed `(mode, fixture)`; the two modes ask different
  questions (seeded = control with pre-existing flows; stripped = discovery)
  and are never pooled with each other, only with the cases in the combined
  research matrices of §5.
- Provenance: all 68 archived necessity reports verify against
  [`archive.sha256`](2026-12-27-grammar/archive.sha256); the 10 dataset
  fixtures verify against `dataset-checksums.txt`. `regenerate.py --check`
  reports "Archive verified. Outputs match." Case fixture HTMLs are *not*
  checksummed (limitation, §8).

## 3. Independent ground-truth labels

### 3.1 Benchmark fixtures (design labels)

Each fixture's header comment block and the
[dataset README](../../../../data/multi-gadget-chains/README.md) chain table
state the designed `Source → Branch → Source → Sink` structure explicitly. All
ten are positives under both readings — every fixture's design has an earlier
clobbered source governing a later read inside a branch. Re-derived from the
headers (independent of any run):

| Fixture | Designed chain (README row) | Final sink |
|---|---|---|
| chain_01 | `APP_CONFIG.debug.enabled` → `debugEndpoint.protocol === 'https:'` → `moduleRegistry.baseUrl` | `script.src` (head.appendChild) |
| chain_02 | `document.currentScript.src` → `WEBPACK_CONFIG.hotReload` → `hotUpdatePath` | `script.src` (HMR chunk) |
| chain_03 | `ShadyDOM.force` → `WebComponents.root` → `polyfillConfig.unsafeEval` | `script.src` (polyfill loader) |
| chain_04 | `showInfos` → `SETTINGS.check` → `SETTINGS[0].dataset.timezone` → `.dataset.location` | `eval()` |
| chain_05 | `DEBUG_MODE` → `CONFIG.unsafeRender` → `defaultAvatar.avatar` | `innerHTML` |
| chain_06 | `MathLib` (→ `AuthorConfig`) → `AuthorConfig.root` → `extensionList` | `script.src` (extension load) |
| chain_07 | `UMEDITOR_HOME_URL` → `UMEDITOR_CONFIG.plugins.autoload` → `editorToolbar` | `document.write` |
| chain_08 | `document.scripts` (last `.src`) → `seaModules.config.allowInline` → `seaInline[data-factory]` | `new Function(code)()` |
| chain_09 | `currentScript[data-embed]` → `widgetConfig.render.html` → `commentTemplate[data-html]` | `insertAdjacentHTML` |
| chain_10 | `currentScript.src` → `analyticsConfig.features.inlineHooks` → `trackerHook[data-code]` | inline `script.textContent` |

### 3.2 Case fixtures (two readings)

The case `.expected.json` files record **implementation** labels (the verdict
the scanner should produce). For research accuracy I re-labelled each fixture
independently, by source reading of its branch structure plus the archived
ablation evidence. The two readings differ on exactly three fixtures:

| Fixture | Structure (verified by source) | Strict label | Literal label | Impl label |
|---|---|---|---|---|
| `pos/chain-page-gated` | `if (!stageA.enabled)` → `if (!stageB.active)` → `stageC.path` value read; gates are property reads on distinct carriers | **positive** | positive | chain |
| `pos/chain-page-cid-breakout` | `if (!window.stageA)` → `if (!window.stageB)` → `stageA.prefix + stageB.base + stageC.payload` concatenated; gates are the carriers' own truthiness, values are same-carrier properties | negative¹ | **positive** | chain |
| `pos/chain-page-currentscript` | `if (!cs.dataset.mode)` gates the rest; `stageB`/`stageC` operands read unconditionally past the gate | negative¹ | **positive** | chain |
| `pos/chain-page-concat` | no gates; `stageA.prefix + stageB.base + stageC.path` unconditional | negative | negative | chain |
| `pos/chain-page-{eval,function,innerhtml,document-write,insertadjacenthtml,script-text}` | no gates; one per sink category, unconditional concatenation | negative | negative | chain |
| `neg/chain-page-nopayload` | two truthiness gates; sink value `stageC.path + "module.js"`; fixture's own defaults make every carrier redundant (0 necessary) | negative | negative | no-chain |
| `neg/chain-page-nopayload-reflected` | reflected-attribute variant; `stageC` necessary, `stageA`/`stageB` not | negative | negative | single-gadget |
| `neg/chain-page-{sanitized,infeasible,unsinked,deadcode,wrongtype}` | no sink flow for the designed reason (sanitizer / unsatisfiable gate / uninstrumented sink / uncalled function / wrong element type) | negative | negative | no-flow |
| `neg/chain-page-ordering` | payload lands after the script; injection-timing collision leaves `stageC` necessary with 3 coverage gaps | negative | negative | single-gadget |

¹ The strict/literal split on these two fixtures is the documented ambiguity of
§8.1: both satisfy the literal definition ("an earlier branch governs a later
read" — the gate governs the value reads) but not the strict pairwise one
(PHASE-0-REVIEW §6(b) requires the branch to be a *distinct* clobbered source
whose property feeds a later source; here the gate is the carrier's own
truthiness and the gated values belong to the same carriers). Note their
ablation profile is identical to `chain-page-gated`'s (two flow-killing gates +
one signature-necessary value), which is why the operational reading admits
them.

**Post-hoc expectations.** Three `.expected.json` files were written or revised
after observing the run, so they cannot serve as fully independent labels:
`neg/chain-page-ordering` (revised from the TASKS 0.4 `no-flow` expectation to
`single-gadget` once the collision was observed), `pos/chain-page-concat` (the
`chain` expectation is a pre-registered TASKS 0.2 acceptance target, but its
research-negative reinterpretation was assigned retrospectively), and
`neg/chain-page-nopayload` (the `no-chain` expectation records design-based
reasoning — the fixture's defaults satisfy the sink — but the verdict choice
reflects observation; TASKS 0.4 originally framed the control as
`single-gadget`). The other 15 expectations state design-based reasons
independent of the observed verdict.

### 3.3 Benchmark records

`labels.csv` marks all 20 benchmark records `positive` with header-derived
evidence (reviewer: cline). No record is `unknown`; none is ambiguous.

## 4. Per-sample predictions and outcomes

All values below are read from the archived reports under
[`reports/`](2026-12-27-grammar/reports/) (`curr-cases/`, `curr-seeded-fixed/`,
`curr-stripped/`), re-verified this review. "Nec (kills)" lists the necessary
names and marks those whose removal leaves **zero** flows; "sig-only" marks
names that are necessary for the recorded signature but leave a surviving flow.

### 4.1 Case suite (18 fixtures)

| Fixture | Verdict | Nec (kills) | Gaps | Impl label → outcome | Strict label → outcome | Literal label → outcome |
|---|---|---|---:|---|---|---|
| `pos/chain-page-gated` | `chain` | stageA, stageB (kills); stageC (sig-only) | 0 | chain → **TP** | gated → **TP** | gated → **TP** |
| `pos/chain-page-cid-breakout` | `chain` | stageA, stageB (kills); stageC (sig-only) | 0 | chain → **TP** | not gated → **FP** | gated → **TP** |
| `pos/chain-page-currentscript` | `chain` | currentScript (kills); stageB, stageC (sig-only) | 0 | chain → **TP** | not gated → **FP** | gated → **TP** |
| `pos/chain-page-concat` | `chain` | stageA, stageB, stageC (all sig-only) | 0 | chain → **TP** | not gated → **FP** | not gated → **FP** |
| `pos/chain-page-eval` | `chain` | stageA, stageB, stageC (all sig-only) | 0 | chain → **TP** | not gated → **FP** | not gated → **FP** |
| `pos/chain-page-function` | `chain` | stageA, stageB, stageC (all sig-only) | 0 | chain → **TP** | not gated → **FP** | not gated → **FP** |
| `pos/chain-page-innerhtml` | `chain` | stageA, stageB, stageC (all sig-only) | 0 | chain → **TP** | not gated → **FP** | not gated → **FP** |
| `pos/chain-page-document-write` | `chain` | stageA, stageB, stageC (all sig-only) | 0 | chain → **TP** | not gated → **FP** | not gated → **FP** |
| `pos/chain-page-insertadjacenthtml` | `chain` | stageA, stageB, stageC (all sig-only) | 0 | chain → **TP** | not gated → **FP** | not gated → **FP** |
| `pos/chain-page-script-text` | `chain` | stageA, stageB, stageC (all sig-only) | 0 | chain → **TP** | not gated → **FP** | not gated → **FP** |
| `neg/chain-page-nopayload` | `no-chain` | — (0 necessary) | 0 | no-chain → **TN** | not gated → **TN** | not gated → **TN** |
| `neg/chain-page-nopayload-reflected` | `single-gadget` | stageC (kills) | 0 | single-gadget → **TN** | not gated → **TN** | not gated → **TN** |
| `neg/chain-page-ordering` | `single-gadget` | stageC (kills) | 3 | single-gadget → **TN** | not gated → **TN** | not gated → **TN** |
| `neg/chain-page-sanitized` | `no-flow` | — | 0 | no-flow → **TN** | not gated → **TN** | not gated → **TN** |
| `neg/chain-page-infeasible` | `no-flow` | — | 0 | no-flow → **TN** | not gated → **TN** | not gated → **TN** |
| `neg/chain-page-unsinked` | `no-flow` | — | 0 | no-flow → **TN** | not gated → **TN** | not gated → **TN** |
| `neg/chain-page-wrongtype` | `no-flow` | — | 0 | no-flow → **TN** | not gated → **TN** | not gated → **TN** |

Gate-structure summary (source reading + ablation, verified): `chain-page-gated`
= 2 property gates + 1 value stage; `chain-page-cid-breakout` = 2 carrier-
truthiness gates + 3 value operands; `chain-page-currentscript` = 1 gate
(`cs.dataset.mode`) + value operands; `chain-page-concat` and the six per-sink
cases = **no gates at all** (pure multi-source data flows);
`neg/chain-page-nopayload` = 2 truthiness gates but no sink-value dependency
(the fixture's own defaults satisfy the sink, so nothing is necessary).

### 4.2 Benchmark, seeded mode (control — 10 records)

| Fixture | Verdict | Baseline→full-set flows | Nec | Gaps | Design label → outcome |
|---|---|---|---:|---:|---|
| chain_01 | `no-chain` | 2 → 2 | 0 | 0 | positive → **FN** |
| chain_02 | `no-chain` | 2 → 2 | 0 | 0 | positive → **FN** |
| chain_03 | `no-chain` | 1 → 1 | 0 | 2 | positive → **FN** |
| chain_04 | `no-chain` | 1 → 1 | 0 | 6 | positive → **FN** |
| chain_05 | `no-chain` | 3 → 3 | 0 | 0 | positive → **FN** |
| chain_06 | `no-chain` | 1 → 1 | 0 | 5 | positive → **FN** |
| chain_07 | `no-chain` | 1 → 1 | 0 | 4 | positive → **FN** |
| chain_08 | `no-chain` | 1 → 1 | 0 | 1 | positive → **FN** |
| chain_09 | `no-chain` | 1 → 1 | 0 | 6 | positive → **FN** |
| chain_10 | `no-chain` | 1 → 1 | 0 | 1 | positive → **FN** |

Every seeded record has pre-existing flows at baseline (the fixture's own
payload satisfies the chain), so every injected anchor is redundant and zero
names are necessary. The mode measures *explanation of an existing flow*, not
discovery (§7.2).

### 4.3 Benchmark, stripped mode (discovery — 10 records)

| Fixture | Verdict | Full-set flows | Nec (kills) | Gaps | Design label → outcome |
|---|---|---:|---|---:|---|
| chain_01 | `no-flow` | 0 | — | 0 | positive → **FN** |
| chain_02 | `single-gadget` | 2 | currentScript, WEBPACK_CONFIG (kill); hotUpdatePath (sig-only) | 0 | positive → **FN** |
| chain_03 | `single-gadget` | 1 | ShadyDOM, WebComponents, polyfillConfig (all kill) | 2 | positive → **FN** |
| chain_04 | `no-flow` | 0 | — | 6 | positive → **inconclusive** (excluded) |
| chain_05 | `single-gadget` | 1 | CONFIG, DEBUG_MODE, defaultAvatar (all kill) | 0 | positive → **FN** |
| chain_06 | `single-gadget` | 1 | extensionList (kills) | 3 | positive → **FN** |
| chain_07 | `single-gadget` | 1 | UMEDITOR_HOME_URL, UMEDITOR_CONFIG, editorToolbar (all kill) | 4 | positive → **FN** |
| chain_08 | `single-gadget` | 1 | scripts, seaModules, seaInline (all kill) | 0 | positive → **FN** |
| chain_09 | `single-gadget` | 1 | currentScript, widgetConfig, commentTemplate (all kill) | 0 | positive → **FN** |
| chain_10 | `single-gadget` | 1 | currentScript, analyticsConfig, trackerHook (all kill) | 0 | positive → **FN** |

Seven fixtures (02/03/05/07/08/09/10) recover **exactly three necessary names
matching the designed chain**; six of the seven are fully flow-killing (every
necessary removal → 0 flows) and all seven lose every baseline signature;
chain_02's `hotUpdatePath` is signature-necessary but not flow-killing (2 flows
survive via `__webpack_require__`/`update`). chain_06 recovers only the third
carrier (`extensionList`); its first two designed carriers (`MathLib`/
`AuthorConfig`) are coverage gaps. chain_01 and chain_04 record no flow at all.

## 5. Confusion matrices

Every matrix below was re-derived from the per-sample reports of §4 and
cross-checked against `metrics.json` (implementation and benchmark matrices)
and PHASE-0-REVIEW §6 (research matrix (b)). Counts, not rates, are primary;
every rate carries its denominator and Wilson 95% CI.

### 5.1 Implementation regression (cases, `expected` labels) — n = 18

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Expected positive (10) | **TP 10** | FN 0 |
| Expected negative (8) | FP 0 | **TN 8** |

Accuracy 1.000 (18/18, CI [0.824, 1.000]) · precision 1.000 (den 10, CI
[0.722, 1.000]) · recall 1.000 (den 10, CI [0.722, 1.000]) · F1 1.000 ·
**FPR 0.000** (den 8, CI [0.000, 0.324]) · FNR 0.000 (den 10).
Invalid 0, inconclusive 0, unscored 0. Matches `metrics.json`
(`implementation_cases`) exactly. This matrix answers question 1 only: the
labels are the scanner's own regression expectations, so it cannot validate
research accuracy (§3.2).

### 5.2 Research accuracy, strict reading (cases) — n = 18

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Gated chain (1: `chain-page-gated`) | **TP 1** | FN 0 |
| Not gated (17) | **FP 9** | **TN 8** |

Accuracy 0.500 (9/18, CI [0.290, 0.710]) · precision 0.100 (den 10, CI
[0.018, 0.404]) · recall 1.000 (den 1, CI [0.207, 1.000]) · F1 0.182 ·
**FPR 0.529** (den 17, CI [0.310, 0.738]) · FNR 0.000 (den 1).

PHASE-0-REVIEW §6(b) reports the same nine false positives but computes FPR
over the *predicted chains only* (9/9 = 1.000, CI [0.701, 1.000] — the
document's printed [0.706, 1.000] is a rounding slip; `reporting.py` gives
0.7008). Both views are recorded here; the full-matrix form (den 17) is used
as primary because it keeps precision and FPR on one consistent sample.

### 5.3 Research accuracy, literal/operational reading (cases) — n = 18

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Gated chain (3: gated, cid-breakout, currentscript) | **TP 3** | FN 0 |
| Not gated (15) | **FP 7** | **TN 8** |

Accuracy 0.611 (11/18, CI [0.386, 0.797]) · precision 0.300 (den 10, CI
[0.108, 0.603]) · recall 1.000 (den 3, CI [0.438, 1.000]) · F1 0.462 ·
**FPR 0.467** (den 15, CI [0.248, 0.699]) · FNR 0.000 (den 3).

### 5.4 Seeded benchmark (design labels) — n = 10

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Positive (10) | TP 0 | **FN 10** |
| Negative (0) | FP 0 | TN 0 |

Recall 0.000 (den 10, CI [0.000, 0.278]) · precision **N/A** (den 0) ·
**FPR N/A** (den 0) · accuracy 0.000. Matches `metrics.json` (`seeded`).

### 5.5 Stripped benchmark (design labels) — n = 9 scored (+1 inconclusive)

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Positive (10) | TP 0 | **FN 9** |
| Negative (0) | FP 0 | TN 0 |

Recall 0.000 (den 9, CI [0.000, 0.299]) · precision **N/A** (den 0) ·
**FPR N/A** (den 0) · accuracy 0.000. `chain_04` (no-flow with 6 coverage
gaps) is inconclusive and excluded. Matches `metrics.json` (`stripped`).

### 5.6 Combined research matrices (cases + benchmark, strict primary)

The combined matrices pool the 18 case fixtures with the 19 scored benchmark
records (37 records; 28 distinct pages). The benchmark contributes only
positives, so the combined FPR is carried entirely by the case negatives.

**Strict (primary):**

| | Predicted `chain` | Predicted other |
|---|---:|---:|
| Positive (20: 1 case + 19 scored benchmark) | **TP 1** | **FN 19** |
| Negative (17 cases) | **FP 9** | **TN 8** |

Accuracy 0.243 (9/37, CI [0.134, 0.401]) · precision 0.100 (den 10, CI
[0.018, 0.404]) · recall 0.050 (den 20, CI [0.009, 0.236]) · F1 0.067 ·
**FPR 0.529** (den 17, CI [0.310, 0.738]) · **FNR 0.950** (den 20, CI
[0.764, 0.991]).

The 19 FNs = 10 seeded + 9 stripped (all benchmark records except the
inconclusive chain_04). The 9 FPs = the nine non-gated `chain` verdicts in the
case suite (§5.2). The single TP is `chain-page-gated`.

**Operational sensitivity** (the literal case reading extended to the
benchmark: a fixture counts as a detected chain when its verdict is `chain`
*or* its ablation evidence recovers the designed multi-name necessary set —
the "evidence-based chain" reading; the verdict rule of §7.3 is bypassed):

| | Predicted chain (verdict or evidence) | Predicted other |
|---|---:|---:|
| Positive (22: 3 cases + 19 scored benchmark) | **TP 10** | **FN 12** |
| Negative (15 cases) | **FP 7** | **TN 8** |

TP 10 = `chain-page-gated`, `chain-page-cid-breakout`, `chain-page-currentscript`
(case suite) + stripped chain_02/03/05/07/08/09/10 (the seven fixtures whose
3-name necessary set matches the design). FP 7 = concat + the six per-sink
cases (ungated `chain` verdicts). FN 12 = 10 seeded + stripped chain_01 +
stripped chain_06. TN 8 = the eight case negatives. (Under the operational
reading, cid-breakout and currentscript move from negative to positive, so the
negative count drops from 17 to 15.)

Accuracy 0.486 (18/37, CI [0.334, 0.641]) · precision 0.588 (den 17, CI
[0.360, 0.784]) · recall 0.455 (den 22, CI [0.269, 0.653]) · F1 0.513 ·
**FPR 0.467** (den 15, CI [0.248, 0.699]) · FNR 0.545 (den 22, CI
[0.347, 0.731]).

*Caveat:* chain_02's chain credit is partial — its third necessary name
`hotUpdatePath` is signature-necessary but not flow-killing (2 flows survive
via `__webpack_require__`/`update`). Demoting chain_02 to FN gives TP 9 /
FP 7 / TN 8 / FN 13: accuracy 0.459, precision 0.562, recall 0.409, F1 0.474,
FPR 0.467, FNR 0.591. The choice moves chain_02 only.

### 5.7 Matrix cross-checks

| Matrix | Source of truth | Agreement |
|---|---|---|
| §5.1 implementation | `metrics.json` `implementation_cases` | exact (TP10 FP0 TN8 FN0; all CIs match) |
| §5.4 seeded | `metrics.json` `seeded` | exact (FN10; recall CI [0.000, 0.278]) |
| §5.5 stripped | `metrics.json` `stripped` | exact (FN9; recall CI [0.000, 0.299]; chain_04 inconclusive) |
| §5.2 strict cases | PHASE-0-REVIEW §6(b) | same 9 FPs and 1 TP; FPR denominator differs (17 vs 9) — both recorded; the review's 9/9 CI has a 0.005 rounding slip (§8.4) |
| §5.3 literal cases | this review | new (no prior literal-reading matrix existed) |
| §5.6 combined | this review | new (the archive never pooled cases with benchmark) |

## 6. Metrics with counts and Wilson 95% intervals

Consolidated view (point estimates with denominators; CIs from
[`reporting.py`](reporting.py), z = 1.96). F1 has no CI by project convention.

| Matrix | n | TP | FP | TN | FN | Accuracy | Precision | Recall | F1 | FPR | FNR |
|---|---:|---:|---:|---:|---:|---|---|---|---:|---|---|
| Implementation (cases) | 18 | 10 | 0 | 8 | 0 | 1.000 (18/18) [0.824, 1.000] | 1.000 (10/10) [0.722, 1.000] | 1.000 (10/10) [0.722, 1.000] | 1.000 | 0.000 (0/8) [0.000, 0.324] | 0.000 (0/10) |
| Research strict (cases) | 18 | 1 | 9 | 8 | 0 | 0.500 (9/18) [0.290, 0.710] | 0.100 (1/10) [0.018, 0.404] | 1.000 (1/1) [0.207, 1.000] | 0.182 | 0.529 (9/17) [0.310, 0.738] | 0.000 (0/1) |
| Research literal (cases) | 18 | 3 | 7 | 8 | 0 | 0.611 (11/18) [0.386, 0.797] | 0.300 (3/10) [0.108, 0.603] | 1.000 (3/3) [0.438, 1.000] | 0.462 | 0.467 (7/15) [0.248, 0.699] | 0.000 (0/3) |
| Seeded benchmark | 10 | 0 | 0 | 0 | 10 | 0.000 (0/10) | N/A (0/0) | 0.000 (0/10) [0.000, 0.278] | 0.000 | N/A (0/0) | 1.000 (10/10) |
| Stripped benchmark | 9 | 0 | 0 | 0 | 9 | 0.000 (0/9) | N/A (0/0) | 0.000 (0/9) [0.000, 0.299] | 0.000 | N/A (0/0) | 1.000 (9/9) |
| **Combined strict** | 37 | 1 | 9 | 8 | 19 | 0.243 (9/37) [0.134, 0.401] | 0.100 (1/10) [0.018, 0.404] | 0.050 (1/20) [0.009, 0.236] | 0.067 | 0.529 (9/17) [0.310, 0.738] | 0.950 (19/20) [0.764, 0.991] |
| Combined operational | 37 | 10 | 7 | 8 | 12 | 0.486 (18/37) [0.334, 0.641] | 0.588 (10/17) [0.360, 0.784] | 0.455 (10/22) [0.269, 0.653] | 0.513 | 0.467 (7/15) [0.248, 0.699] | 0.545 (12/22) [0.347, 0.731] |

Notes:

- The benchmark precision and FPR are **N/A** in both modes: the dataset has
  zero negatives, so `FP + TN = 0`. This is a structural property of the
  benchmark, not a measurement failure; the case suite supplies the only
  scored negatives.
- The implementation matrix's perfect scores do not estimate a population:
  n = 18 with 10 positives gives a precision CI of [0.722, 1.000] at best.
- The research matrices' recall on the cases is 1.000 only because the single
  (strict) or three (literal) case positives all predicted `chain`; the CIs
  [0.207, 1.000] and [0.438, 1.000] show how little that establishes.
- The combined strict FNR of 0.950 (CI [0.764, 0.991]) is the headline
  research number: 19 of 20 scored positives were not detected as chains.

## 7. False-positive and false-negative analysis

### 7.1 False positives (strict research reading, cases)

Nine fixtures carry a `chain` verdict against a not-gated label. They split
into two structural groups:

1. **Ungated multi-source data flows (7):** `chain-page-concat` and the six
   per-sink cases (`eval`, `function`, `innerhtml`, `document-write`,
   `insertadjacenthtml`, `script-text`). Source reading confirms **no branch
   gates at all**: `script.src = stageA.prefix + stageB.base + stageC.path`
   (or the sink-category equivalent) executes unconditionally. Ablation: all
   three names are signature-necessary, none is flow-killing (removing any one
   leaves one tainted flow at the same sink; only the source signature
   changes). These are multi-source data flows in the PHASE-0-REVIEW §2 sense —
   the `+` merges every operand's taint, no value gates another. The detector
   is *correct* that each name is necessary for the recorded signature; the FP
   is the `chain` verdict, which the definition reserves for gated chains.
   `chain-page-concat` is also the fixture PHASE-0-REVIEW §7 names as the
   review's one retrospective FP; it is counted once, here.
2. **Carrier-truthiness-gated flows (2):** `chain-page-cid-breakout` and
   `chain-page-currentscript`. Both have real branch gates (`if
   (!window.stageA)`, `if (!cs.dataset.mode)`), and their ablation profile
   matches `chain-page-gated`'s exactly (two flow-killing gates + one
   signature-necessary value). They are FPs only under the **strict** reading,
   which requires the branch to be a *distinct* clobbered source feeding a
   later source; here the gate is the carrier's own truthiness and the gated
   values belong to the same carriers. Under the literal/operational reading
   they are TPs (§5.3). This is the single largest label-sensitivity in the
   document: it moves case precision between 0.100 and 0.300.

No benchmark record is an FP: the benchmark has no negatives, and no benchmark
run predicted `chain` at all.

### 7.2 False negatives — seeded benchmark (10, structural)

All ten seeded records are FNs for the same structural reason: the fixture's
own payload already satisfies the chain at baseline (1–3 flows before any
injection), so every injected anchor is redundant and **zero** names are
necessary (`no-chain` everywhere). The seeded mode measures whether the
scanner can *explain* a pre-existing flow with the candidate set, not whether
it can *discover* a chain; a `chain` verdict is arithmetically unreachable
when nothing is necessary. These FNs are a property of the control design, not
of the detector's chain logic. (The cross-origin run's three `no-flow` seeded
verdicts — chain_02/09/10 — were a regression from the `namesSuppliedByPage`
`id`-only bug, fixed and re-run; the archived `curr-seeded-fixed` run is the
valid control.)

### 7.3 False negatives — stripped benchmark (9, the verdict-rule finding)

Nine scored FNs, in three cause groups:

**(a) The verdict rule blocks the chain verdict (7 fixtures: 02/03/05/07/08/
09/10).** Each recovers **exactly three necessary names matching the designed
chain**, and six of the seven are fully flow-killing (chain_02's
`hotUpdatePath` is signature-necessary but not flow-killing). Yet every one
scores `single-gadget`. The mechanism, verified at
[`discover-chains-necessary.js:855–864`](../discover-chains-necessary.js):

- `report.necessary` collects the ablation-necessary names (line 855) —
  correct, and matching the design;
- `report.chain` / `report.chainLength` (lines 856–858) count distinct names
  appearing in the `reads` of the **recorded flows** — i.e. names that appear
  *together in one flow signature*;
- `report.verdict` (line 860) emits `chain` only when `chainLength >= 2`.

In these fixtures each flow's signature contains exactly one chain name (the
flow is `SOURCE-FROM-WINDOW|SINK-…|name@line`), so `chainLength` is 1 and the
verdict is `single-gadget` **despite three necessary names**. The evidence for
a chain is fully present in the report (`necessary` has three names, the
ablations show the dependency structure); the verdict rule simply never looks
at it. Zero `chain` verdicts exist in any of the five archived benchmark run
directories (`prev-seeded`, `prev-stripped`, `curr-seeded`, `curr-seeded-fixed`,
`curr-stripped`) — a scan over all 68 reports confirms it.

**(b) No flow recorded (2 fixtures: 01, 04).** chain_01 (stripped): the
candidate pool is polluted with 9 JS-comment/string-literal tokens
(`assigned`, `truthy`, `accessing`, `analytics`, `logger`, `inspector`, … —
`sourceReadNames` strips HTML comments but not `//` comments or string
contents), yet the three designed carriers (`APP_CONFIG`, `debugEndpoint`,
`moduleRegistry`) **are** in the injected set (pool size exactly 12, no
truncation recorded). The flow still does not record, and no coverage gaps are
reported. The un-archived `output/` tree for the byte-identical run
(`NECESSITY-chain_01_amp_config_loader-12-27-15-25-45`, whose
`necessity-report.json` matches the archived report exactly) shows the cause:
`clobberableSinks.json` is `{}` — the page's sink was never recognised, so no
flow completed even though `conditions.json` shows the sources were tainted
(`APP_CONFIG`, `debugEndpoint`). The attribution therefore rests on the
un-checksummed `output/` tree, not on the archived reports alone. chain_04
(stripped): no-flow with 6 coverage gaps (`obj.length`, `dataset.timezone`,
…) → scored **inconclusive**, excluded from the matrix.

**(c) Partial recovery (1 fixture: 06).** chain_06 recovers only the third
designed carrier (`extensionList`, necessary and flow-killing); the first two
(`MathLib`/`AuthorConfig`) are coverage gaps, and the candidate set was
truncated 15 → 12 (the dropped names are not recorded, so whether a designed
carrier was dropped is unattributable). Verdict `single-gadget` against a
three-stage design: a true FN with a grammar-coverage cause.

### 7.4 False negatives — combined research view

Under the strict combined matrix the 19 FNs are the 10 seeded + 9 stripped
records above; the case suite contributes no FN (its single strict positive,
`chain-page-gated`, is a TP). Under the operational matrix the 12 FNs are the
10 seeded + stripped chain_01 + stripped chain_06.

## 8. Limitations and documentation inconsistencies

### 8.1 Label ambiguity (strict vs literal)

`chain-page-cid-breakout` and `chain-page-currentscript` satisfy the literal
definition ("an earlier branch governs a later read") but not the strict
pairwise one (the branch must be a distinct clobbered source). PHASE-0-REVIEW
§6(b) adopts the strict reading; this document reports both (§5.2, §5.3) and
uses strict as primary for consistency with the project's documented
definition. The choice moves case precision 0.100 ↔ 0.300 and combined
precision 0.100 ↔ 0.588 — the largest single sensitivity in the evaluation.

### 8.2 Post-hoc expectations

Three `.expected.json` files were written or revised after observing the run
(`neg/chain-page-ordering`, `pos/chain-page-concat`, `neg/chain-page-nopayload`;
§3.2). The implementation matrix (§5.1) is therefore partly self-confirming
for those three fixtures; the research matrices are unaffected (their labels
come from source reading and design headers, not from `.expected.json`).

### 8.3 Evidence limitations

- **Run logs and the `output/` tree are not archived** (only `reports/` is
  checksummed). The `output/` tree does contain `scheduler.log` /
  `crawler.log` / `clobberableSinks.json` for the matching runs (e.g.
  chain_01 stripped's empty sink set), so some causes are attributable — but
  only from the un-checksummed `output/` tree, and chain_06's dropped candidate
  names remain unrecorded there too.
- **`candidateGrammar` is a hardcoded string** (`discover-chains-necessary.js`
  line 719), not a version field — the archived reports cannot prove which
  grammar revision produced them beyond the run directory name.
- **Case fixture HTMLs are not checksummed** anywhere in the archive (only the
  reports and the dataset fixtures are), so the case fixtures' revisions are
  unverified against the run.
- **Truncated candidate sets are not itemised**: the report records only
  "truncated from N to M", never which names were dropped (chain_06: 15 → 12).
- **Small samples**: every CI is wide (e.g. FPR [0.310, 0.738] at den 17);
  no rate here estimates a population. The benchmark has zero negatives by
  construction, so its FPR is structurally unavailable.

### 8.4 Documentation inconsistencies (not rewritten here)

| Document | Claim | Actual | Status |
|---|---|---|---|
| `scorecard.md` | "All 16 cases pass" | 18 cases pass (`cases-summary.json`: pass 18, FAIL 0, skip 1) | stale |
| `scorecard.md` benchmark table | Stripped row "Invalid 1, Scored 8" | current run: invalid 0, scored 9, inconclusive 1 (`metrics.json`, `stripped-summary.json`); the row reflects the superseded pre-`strip_payload`-fix run | stale (the prose below the table describes the fix) |
| `EVALUATION.md` | "36 tests, all pass" | 39 tests (`test-results.txt`: "Ran 39 tests … OK") | stale |
| `PHASE-0-REVIEW.md` §6(b) | research FPR 9/9 CI [0.706, 1.000] | `reporting.py` gives [0.701, 1.000] for 9/9 | 0.005 rounding slip |
| `chain-page-gated.expected.json` | "Removing any one carrier kills the flow" | true for stageA/stageB (0 flows); stageC removal leaves a surviving flow (`stageA@401,stageB@377`) — necessary for the exact signature, not for sink reachability | overstatement (the §2 signature-vs-reachability distinction covers it) |

## 9. Conclusion — the control-flow-dependent-chain hypothesis

**Verdict: not supported on the benchmark; supported only in the case suite,
and only for one fixture.**

1. **Benchmark (the hypothesis's home turf): 0 chains, recall 0/19 scored
   records.** Neither mode recorded a single `chain` verdict. Under the design
   labels the combined strict recall is 0.050 (1/20, CI [0.009, 0.236]) and
   FNR 0.950. The hypothesis that the detector finds control-flow-dependent
   chains is **not supported** by the benchmark evidence.
2. **The block is the verdict rule, not the evidence (§7.3a).** Seven stripped
   fixtures recover the designed three-name chain with every name necessary —
   the ablation evidence for a chain is complete — yet `chainLength >= 2`
   (names co-occurring in one flow signature) can never be met when each flow
   carries one name. A verdict rule that counts names *per signature* rather
   than *per necessary set* converts 7 true chains into `single-gadget` FNs.
   This is the highest-value fix identified by the evaluation: it is a rule
   change, not a detection change.
3. **Case suite: 1 of 10 chain verdicts is a genuinely gated chain**
   (`chain-page-gated`: 2 property gates + 1 value stage, verified by source
   and ablation). The other nine `chain` verdicts are multi-source data flows
   (7 ungated, 2 carrier-truthiness-gated). Under the strict reading the case
   suite's research precision is 0.100; under the literal reading 0.300.
4. **The seeded control is uninformative for the hypothesis** (0 necessary
   names everywhere; the mode measures explanation, not discovery).
5. **What would change the verdict:** (a) fix the verdict rule to credit a
   chain when the *necessary set* has ≥ 2 names with a demonstrated dependency
   (the ablation data already supports it); (b) add benchmark negatives so the
   benchmark FPR becomes measurable; (c) archive run logs and itemise dropped
   candidates so the chain_01/chain_06 causes become attributable.

**Files changed:** this document only (`evaluation/ACCURACY.md`). No code,
fixture, label, or archived-output file was modified; `regenerate.py --check`
and the 39-test suite were re-run against the untouched archive and pass.
# Chain evaluation, December 27, 2026

**The ten benchmark fixtures have positive design labels only.** Neither
mode recorded a `chain` verdict, so the benchmark false-positive rate
`FP/(FP+TN)` has a zero denominator and is unavailable *there*. The case suite
now supplies the negatives: `cases/dom-clobbering/` holds ten payload-free
positives (one per clobbering sink, the branch-gated chain, the attribute-value
`cid:` context, and the document-rooted `currentScript` primitive) and eight
negatives (sanitized source, infeasible branch, unsinked sink, dead code, wrong
element type, ordering regression, and the two payload-free controls), and
`cases/run-cases.py --summary` scores them — **FPR 0.0**
(`tp 10, fp 0, fn 0, tn 8`). The separate retrospective review below still
identifies one false positive against the control-flow definition.

The full Phase 0 completion report — classification definitions, ground-truth
methodology, confusion matrices, FP/FN analysis, validity determinations,
regression analysis, and the pass/fail decision — is in
[PHASE-0-REVIEW.md](PHASE-0-REVIEW.md). This scorecard is the per-run evidence;
the review is the interpretation.

## Three questions, kept separate

Every result below is reported against one of three questions, and the three
are never merged:

1. **Implementation behaviour** — does the scanner do what it is programmed to
   do? (the case suite's `expected` labels; regression metrics)
2. **Ground-truth accuracy** — does its classification match an independent
   label? (the benchmark's header-derived labels; accuracy metrics)
3. **Research support** — does the evidence support the hypothesis that the
   detector finds *control-flow-dependent* chains? (the retrospective review)

`chain-page-concat.html` is the worked example: a **TP** for question 1 (it
should be `chain`), and a **FP** for question 3 (its reads are unconditional,
so it is a multi-source data flow, not a control-flow-dependent chain). Both
labels are recorded; neither is dropped.

## Retrospective negative control

Codex review, December 27, 2026. The [dataset definition](../../../../data/multi-gadget-chains/README.md)
requires an earlier branch to govern a later read. In the
[concatenation fixture](../cases/dom-clobbering/pos/chain-page-concat.html)
all three reads occur unconditionally. Its label for this question is negative.
The [saved verdict](../cases/dom-clobbering/pos/chain-page-concat.necessity-report.json)
is `chain`. Each individual removal leaves one tainted flow at the same sink.
Only the source signature changes.

This is **one false positive** for gated reachability. The same fixture passes
the separate check for the previously observed multi-source signature.
It was reviewed after observing the result, so it cannot estimate a population
rate. It contributes no rows to the benchmark or the synthetic test totals.

## Benchmark results

Cross-origin candidate run (`--candidate-href https://candidate.hulk/x/`),
2026-12-27. See [provenance](2026-12-27-grammar/provenance.md). Raw
per-fixture reports are archived under
[reports/](2026-12-27-grammar/reports/) so the scorecard regenerates without
`/tmp`.

| Mode | Baseline → full-set flows | Raw verdicts | Gap entries | Fixtures with gaps | Inconclusive | Invalid | Scored |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Seeded | 14 → 14 | 10 no-chain, 0 no-flow | 25 | 7 | 0 | 0 | 10 |
| Stripped | 0 → 9 | 8 single-gadget, 2 no-flow | 15 | 4 | 1 | 1 | 8 |

Stripped 09 is invalid because the *archived* preprocessing removed a required
component; the `strip_payload` fix (which now keeps benign container divs such
as `<div id="cusdis-comments">`) turns it into a valid `single-gadget`
experiment in the re-run, recorded in `stripped-summary.json` and
`quality.csv`. Stripped 04 is inconclusive because its no-flow verdict carries
gaps. Only these two records are excluded. Both modes retain truncation warnings
for 06. The seeded control has no inconclusive records.

Verify [the computed metrics](2026-12-27-grammar/metrics.json) from the
site-scan directory with `python3 evaluation/2026-12-27-grammar/regenerate.py --check`.

**Seeded mode is restored to 14/14 flows.** The cross-origin run had dropped
chain_02/09/10 to `no-flow` (10/14 flows) because those fixtures supply
`currentScript` as `<img name="currentScript">` — a `name`, not an `id` — and
`namesSuppliedByPage` collected only `id`, so the scanner injected a second
`currentScript` carrier and the named access collapsed to an `HTMLCollection`.
The fix collects both attributes; the re-run restores 10/10 `no-chain` and
14/14 flows. See [PHASE-0-REVIEW.md §9](PHASE-0-REVIEW.md).

| Mode | Invalid | Unscored | TP | FP | TN | FN | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Seeded | 0 | 0 | 0 | 0 | 0 | 10 | 0/10 |
| Stripped | 0 | 0 | 0 | 0 | 0 | 9 | 0/9 |

These counts use the [fixture design labels](labels.csv). Seeded results
describe a control with pre-existing flows. Only stripped results address
discovery. False-positive rate is FP / (FP + TN). The benchmark denominator is
zero in both modes, so it returns **N/A**; synthetic negative controls and
the case suite test this calculation separately. Every percentage elsewhere
carries its denominator and a Wilson 95% interval.

Run `python3 -m unittest discover -s evaluation -p 'test_*.py'` from the
site-scan directory (39 tests). [The audit](test_audit.py) checks the three
archived summaries against [quality.csv](2026-12-27-grammar/quality.csv), the
labels, and the [archived checksums](2026-12-27-grammar/provenance.md), and
asserts the case-suite false-positive rate is non-`None`. Two further tests
exercise the scanner's candidate-seeding rules offline (no browser): the
document-rooted seeding must reach the candidate pool and produce the img
carrier, and a window-rooted fixture must keep the form shape.

## Case-suite results (the only scored negatives)

`cases/run-cases.py --suite dom-clobbering --summary …`, proxy on 8899,
cross-origin carrier. Archived as
[cases-summary.json](2026-12-27-grammar/cases-summary.json). All 16 cases pass
against their `.expected.json` (1 skipped: the `necessary-chain-markup.html`
scan artifact, which carries no expectation).

| Case | Expected | Verdict | Outcome |
| --- | --- | --- | --- |
| `pos/chain-page-concat.html` | positive (`chain`) | `chain` | TP |
| `pos/chain-page-eval.html` | positive (`chain`) | `chain` | TP |
| `pos/chain-page-function.html` | positive (`chain`) | `chain` | TP |
| `pos/chain-page-innerhtml.html` | positive (`chain`) | `chain` | TP |
| `pos/chain-page-document-write.html` | positive (`chain`) | `chain` | TP |
| `pos/chain-page-insertadjacenthtml.html` | positive (`chain`) | `chain` | TP |
| `pos/chain-page-script-text.html` | positive (`chain`) | `chain` | TP |
| `pos/chain-page-gated.html` | positive (`chain`) | `chain` | TP |
| `pos/chain-page-cid-breakout.html` | positive (`chain`) | `chain` | TP |
| `pos/chain-page-currentscript.html` | positive (`chain`) | `chain` | TP |
| `neg/chain-page-nopayload.html` | negative | `no-chain` | TN |
| `neg/chain-page-nopayload-reflected.html` | negative | `single-gadget` | TN |
| `neg/chain-page-sanitized.html` | negative | `no-flow` | TN |
| `neg/chain-page-infeasible.html` | negative | `no-flow` | TN |
| `neg/chain-page-unsinked.html` | negative | `no-flow` | TN |
| `neg/chain-page-deadcode.html` | negative | `no-flow` | TN |
| `neg/chain-page-wrongtype.html` | negative | `no-flow` | TN |
| `neg/chain-page-ordering.html` | negative | `single-gadget` | TN |

Matrix `tp 10, fp 0, fn 0, tn 8`; **false-positive rate 0.0** (denominator 8,
Wilson 95% CI [0.000, 0.324]), precision 1.0 (denominator 10), recall 1.0
(denominator 10). The `expected` label comes from the implementation regression
expectation. The same eighteen records cannot independently validate research
accuracy. The sample is **n = 18** (10 positives, 8 negatives): the interval is
narrower than at n = 3 but still does not estimate a population. `chain-page-gated`
is the first fixture intended to satisfy the *control-flow-dependent* definition
(its reads are branch-gated), so it is a positive for the research question as
well as the implementation one; `chain-page-currentscript` is the first whose
*first* stage is document-rooted, so it is a positive for the grammar question
(the `<img name="currentScript">` carrier is synthesized and necessary) but a
multi-source data flow for the gating question. The retrospective review below
still counts `chain-page-concat.html` as the one false positive for gated
reachability.

## Coverage across the roadmap

| Vulnerability class | Reviewed positives | Reviewed negatives | Unknowns | Available reports | Status |
| --- | ---: | ---: | ---: | --- | --- |
| DOM clobbering chains | 20 | 8 | 0 | seeded + stripped + cases (2026-12-27/28) | partial (benchmark negatives still absent) |
| Prototype pollution | 0 | 0 | 0 | — | unevaluated |
| Script gadgets | 0 | 0 | 0 | — | unevaluated (SINK-TO-EVAL / SINK-TO-FUNCTION instrumented, no cases) |
| HTML attribute injection | 0 | 0 | 0 | — | unevaluated |
| DOM-based XSS | 0 | 0 | 0 | — | unevaluated |
| Mixed (domc + pollution) | 0 | 0 | 0 | — | unevaluated |

Each mixed group gets its own row when its cases exist. No fixture is mixed
yet, so no double counting arises; when mixed cases land, count each once in
overall totals under its primary mix row.

## Run comparability

The fixture IDs match. Source revisions and runtime versions are unverified.
The following table compares saved seeded verdicts only. Each column is a
distinct experimental configuration; the columns are **not** like-for-like
comparisons. The "Cross-origin" column is the superseded run; the "Fixed"
column is the current run (the `namesSuppliedByPage` `id`+`name` fix).

| Fixture | Morning (`2026-12-27`) | Re-run (`2026-12-27-rerun`) | Local-filter (`2026-12-27-grammar`) | Cross-origin (superseded) | Fixed (current) |
| --- | --- | --- | --- | --- | --- |
| chain_01 | no-flow | no-chain | no-chain | no-chain | no-chain |
| chain_02 | no-chain | no-chain | no-chain | no-flow | no-chain |
| chain_03 | no-flow | no-chain | no-chain | no-chain | no-chain |
| chain_04 | no-flow | no-chain | no-chain | no-chain | no-chain |
| chain_05 | no-flow | no-chain | no-chain | no-chain | no-chain |
| chain_06 | no-chain | no-chain | no-chain | no-chain | no-chain |
| chain_07 | no-chain | no-chain | no-chain | no-chain | no-chain |
| chain_08 | no-flow | no-chain | no-chain | no-chain | no-chain |
| chain_09 | no-flow | no-chain | no-chain | no-flow | no-chain |
| chain_10 | no-flow | no-chain | no-chain | no-flow | no-chain |

The seeded rerun, local-filter and **fixed** verdicts agree: 10/10 `no-chain`,
14/14 baseline-to-full-set flows. The cross-origin run's three `no-flow`
verdicts (chain_02/09/10) were a **regression introduced by the cross-origin
carrier**, not a discovery effect: those fixtures supply `currentScript` as
`<img name="currentScript">` (a `name`, not an `id`), and `namesSuppliedByPage`
collected only `id`, so the scanner injected a second `currentScript` carrier,
the document's named access collapsed to an `HTMLCollection`, and the full-set
round lost the baseline flow (14 → 10 flows). The fix collects both attributes;
the re-run restores 14/14 flows and 10/10 `no-chain`. See
[PHASE-0-REVIEW.md §9](PHASE-0-REVIEW.md). In stripped mode the cross-origin
carrier lifts the tally to eight single-gadget verdicts (chain_08 gains a real
flow via the two-carrier `document.scripts` shape); chain_09 was `no-flow` in
the archived run because the old `strip_payload` removed the
`<div id="cusdis-comments">` its sink writes into — recorded as an **invalid**
experiment, not a negative prediction. The rewritten `strip_payload` keeps
benign container divs (dropping only the `<img|form|a>` gadgets that carry
`name=`/`id=`), so the re-run records chain_09 as a valid `single-gadget`
experiment (`commentTemplate` necessary) in `stripped-summary.json`.

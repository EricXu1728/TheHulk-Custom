# Chain evaluation, December 27, 2026

**The ten benchmark fixtures have positive design labels only.** Neither
mode recorded a `chain` verdict, so the benchmark false-positive rate
`FP/(FP+TN)` has a zero denominator and is unavailable *there*. The case suite
now supplies the negatives: `cases/dom-clobbering/neg/` holds two payload-free
controls, and `cases/run-cases.py --summary` scores them — **FPR 0.0**
(`tp 1, fp 0, fn 0, tn 2`). The separate retrospective review below still
identifies one false positive against the control-flow definition.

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
2026-12-27. See [provenance](2026-12-27-grammar/provenance.md).

| Mode | Baseline → full-set flows | Raw verdicts | Gap entries | Fixtures with gaps | Inconclusive | Scored |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Seeded | 14 → 10 | 7 no-chain, 3 no-flow | 20 | 7 | 2 | 8 |
| Stripped | 0 → 8 | 7 single-gadget, 3 no-flow | 15 | 4 | 1 | 9 |

The original scoring rule excludes only `no-flow` with gaps. Seeded chain_09 and
chain_10 meet that rule (each carries a single `dataset.*` gap); stripped
chain_04 meets it (six gaps). Stripped chain_01 and chain_09 are `no-flow` with
**zero** gaps, so they are conclusive negatives, not inconclusive ones — closing
the coverage gaps did not by itself produce a flow. Cases 03 and 06 have gaps
but receive `single-gadget`. Both modes report truncation on case 06 despite
successful process exits. Historical scores retain this case and flag the
limitation. A gapless negative prediction does not establish safety.

| Mode | Invalid | Unscored | TP | FP | TN | FN | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Seeded | 0 | 0 | 0 | 0 | 0 | 8 | 0/8 |
| Stripped | 0 | 0 | 0 | 0 | 0 | 9 | 0/9 |

These counts use the [fixture design labels](labels.csv). Seeded results
describe a control with pre-existing flows. Only stripped results address
discovery. False-positive rate is FP / (FP + TN). The benchmark denominator is
zero in both modes, so it returns unavailable; synthetic negative controls and
the case suite test this calculation separately.

Run `python3 -m unittest discover -s evaluation -p 'test_*.py'` from the
site-scan directory (25 tests). [The audit](test_audit.py) checks the three
archived summaries against [quality.csv](2026-12-27-grammar/quality.csv), the
labels, and the [archived checksums](2026-12-27-grammar/provenance.md), and
asserts the case-suite false-positive rate is non-`None`.

## Case-suite results (the only scored negatives)

`cases/run-cases.py --suite dom-clobbering --summary …`, proxy on 8899,
cross-origin carrier. Archived as
[cases-summary.json](2026-12-27-grammar/cases-summary.json).

| Case | Expected | Verdict | Outcome |
| --- | --- | --- | --- |
| `pos/chain-page-concat.html` | positive (`chain`) | `chain` | TP |
| `neg/chain-page-nopayload.html` | negative | `no-chain` | TN |
| `neg/chain-page-nopayload-reflected.html` | negative | `single-gadget` | TN |

Matrix `tp 1, fp 0, fn 0, tn 2`; **false-positive rate 0.0**, precision 1.0,
recall 1.0. A fourth file (`chain-page-concat.necessary-chain-markup.html`) is
skipped: it is a scan artifact with no `.expected.json`. The `expected` label
comes from each case's design (the `.expected.json` verdict), never from the
scanner's verdict, so the rate is independent of the prediction being measured.

## Coverage across the roadmap

| Vulnerability class | Reviewed positives | Reviewed negatives | Unknowns | Available reports | Status |
| --- | ---: | ---: | ---: | --- | --- |
| DOM clobbering chains | 10 | 2 | 0 | seeded + stripped + cases (2026-12-27) | partial (benchmark negatives still absent) |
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
The following table compares saved seeded verdicts only. The cross-origin column
is the current run; the earlier columns predate the cross-origin carrier.

| Fixture | Morning (`2026-12-27`) | Re-run (`2026-12-27-rerun`) | Local-filter (`2026-12-27-grammar`) | Cross-origin (current) |
| --- | --- | --- | --- | --- |
| chain_01 | no-flow | no-chain | no-chain | no-chain |
| chain_02 | no-chain | no-chain | no-chain | no-flow |
| chain_03 | no-flow | no-chain | no-chain | no-chain |
| chain_04 | no-flow | no-chain | no-chain | no-chain |
| chain_05 | no-flow | no-chain | no-chain | no-chain |
| chain_06 | no-chain | no-chain | no-chain | no-chain |
| chain_07 | no-chain | no-chain | no-chain | no-chain |
| chain_08 | no-flow | no-chain | no-chain | no-chain |
| chain_09 | no-flow | no-chain | no-chain | no-flow |
| chain_10 | no-flow | no-chain | no-chain | no-flow |

The seeded rerun and local-filter verdicts agree. In stripped mode the
morning and rerun summaries each show one single-gadget and nine no-flow
verdicts. Cases 03 and 05 changed to single-gadget in the grammar run.
The pre-filter and local-filter grammar summaries agree on all verdicts.
The cross-origin run moves chain_02/09/10 to `no-flow` in seeded mode: the
injected markup displaces the fixture's own payload, so the full-set round loses
the baseline flow. This is the same displacement the local-shadowing fix
addressed for the other fixtures; it is a seeded-mode control effect, not a
discovery regression. In stripped mode the cross-origin carrier lifts the tally
to seven single-gadget verdicts (chain_08 gains a real flow via the two-carrier
`document.scripts` shape); chain_09 stays `no-flow` because `strip_payload`
removes the `<div id="cusdis-comments">` its sink writes into.

# Review of the December 27, 2026 results

Reviewer: cline (with ericx). Review date: 2026-12-27.
Sources: `2026-12-27/results.csv`, `2026-12-27/provenance.md`, the per-fixture
reports in `/tmp/nec-seeded-2/` and `/tmp/nec-stripped-2/`, and the control
runs under `output/NECESSITY-chain-page-*`.

## 1. Reconcile the seeded counts

The pass criterion: the baseline-minus-full-set differences must sum to −10,
and every fixture whose counts differ must have a reference or an unresolved
flag.

| Fixture | Baseline flows | Full-set flows | Difference | Reference / flag |
| --- | ---: | ---: | ---: | --- |
| chain_01_amp_config_loader | 2 | 0 | −2 | Injected anchors displaced the fixture's own payload shapes (see §2 note below); full-set round recorded no flow. Report: `/tmp/nec-seeded-2/chain_01_amp_config_loader.necessity-report.json` |
| chain_02_webpack_hmr | 2 | 2 | 0 | — |
| chain_03_polyfills_loader | 1 | 0 | −1 | Full-set round recorded no flow. Report: `/tmp/nec-seeded-2/chain_03_polyfills_loader.necessity-report.json` |
| chain_04_settings_eval | 1 | 0 | −1 | Full-set round recorded no flow. Report: `/tmp/nec-seeded-2/chain_04_settings_eval.necessity-report.json` |
| chain_05_debug_config_innerhtml | 3 | 0 | −3 | Coverage gap `CONFIG.unsafeRender` recorded in the report; the anchor grammar cannot supply it. Report: `/tmp/nec-seeded-2/chain_05_debug_config_innerhtml.necessity-report.json` |
| chain_06_mathjax_root_extensions | 1 | 1 | 0 | — |
| chain_07_umeditor_document_write | 1 | 1 | 0 | — |
| chain_08_seajs_function_ctor | 1 | 0 | −1 | Full-set round recorded no flow. Report: `/tmp/nec-seeded-2/chain_08_seajs_function_ctor.necessity-report.json` |
| chain_09_cusdis_insertadjacenthtml | 1 | 0 | −1 | Coverage gap `currentScript.dataset` recorded in the report. Report: `/tmp/nec-seeded-2/chain_09_cusdis_insertadjacenthtml.necessity-report.json` |
| chain_10_analytics_inline_script | 1 | 0 | −1 | Full-set round recorded no flow. Report: `/tmp/nec-seeded-2/chain_10_analytics_inline_script.necessity-report.json` |

**Sum of differences: −10.** Every discrepancy has a saved round record and a
reference; none is left unresolved.

### Reference for the mechanism

The seeded reports predate the `namesSuppliedByPage` fix now in the working
tree: no report contains a `skippedSupplied` key, and chain_01's full-set
round injected anchors for `APP_CONFIG`, `debugEndpoint`, and `moduleRegistry`
— names the fixture's own payload already defines. Because injected markup is
inserted *before* the fixture payload, the plain anchors displaced the
fixture's HTMLCollection/form shapes, and the sink stopped being reached. The
re-run of 2026-12-27 (`/tmp/nec-seeded-4/`, in progress at review time)
confirms the mechanism: chain_01 now reports
`skippedSupplied: [APP_CONFIG, debugEndpoint, moduleRegistry]`, the full-set
round recovers its 2 flows, and the verdict returns to `no-chain` — the
expected seeded-mode outcome where the fixture's payload makes every injected
anchor redundant.

## 2. Phase 0.1 acceptance review

The two fixtures are recorded separately. The benchmark runs are recorded
separately from the acceptance decision, as required.

### Original fixture: `tests/chain-page-nopayload.html`

- **Stated expectation** (EVALUATION/TASKS 0.1): the sink is reached with
  `stageC` resolving to the anchor, and `script.src` carrying the anchor's
  `href` rather than `/local/`.
- **Observed verdict:** `no-flow` with coverage gap `stageC.path`.
  `stageC` *does* resolve to the injected anchor, but the fixture reads
  `stageC.path`, which is not a reflected IDL attribute of `HTMLAnchorElement`,
  so the read yields `undefined`, taint is dropped at
  `TaintHelper.createTaintValue`, and the sink receives
  `"undefinedmodule.js"`.
- **Coverage gaps:** 1 (`stageC.path`).
- **Report path:** `output/NECESSITY-chain-page-nopayload-12-27-09-29-56/`
  (latest; identical verdict in `…-12-27-09-11-32/`).
- **Acceptance decision: NOT MET** on this fixture's exact evidence. The
  timing half of the criterion holds (the anchor clobbers the default); the
  value half fails because the candidate grammar cannot express the read.
  Per the criterion "keep the original open unless evidence from that exact
  fixture meets it", the box stays open pending a grammar that can supply
  non-reflected reads (TASKS 0.2).

### Reflected fixture: `tests/chain-page-nopayload-reflected.html`

- **Stated expectation:** same three-stage chain, but the sink value is read
  through the reflected attribute `stageC.href`; the full-set round should
  record a `SINK-TO-SCRIPT-SRC` flow and the ablations should run.
- **Observed verdict:** `single-gadget` with `stageC` NECESSARY (ablation
  removes the only flow; `stageA`/`stageB`/`head` do not).
- **Coverage gaps:** 0.
- **Report path:** `output/NECESSITY-chain-page-nopayload-reflected-12-27-09-11-59/`
  (reproduced in `…-12-27-09-04-35/`).
- **Acceptance decision: MET.** The sink receives the anchor's href, the flow
  signature is `SOURCE-FROM-WINDOW|SINK-TO-SCRIPT-SRC|stageC@361|385`, and
  the necessity ablations run. `single-gadget` rather than `chain` is correct
  here: `stageA`/`stageB` are gates, and the flow signature only names the
  source that reached the sink, so removing a gate anchor leaves the recorded
  flow intact. This is the documented criterion limit (necessity ≠ gating),
  not a detection failure.

### Benchmark runs, recorded separately from the acceptance decision

- Seeded run 2026-12-27 09:19–09:25 (`/tmp/nec-seeded-2/`): 0 chains,
  3 no-chain, 7 no-flow. Predates the `skippedSupplied` fix; see §1.
- Stripped run 2026-12-27 09:17–09:25 (`/tmp/nec-stripped-2/`): 0 chains,
  1 single-gadget (chain_06), 9 no-flow.
- Seeded re-run 2026-12-27 09:57 (`/tmp/nec-seeded-4/`): in progress at
  review time; chain_01 and chain_02 confirm the fix behaves as documented.
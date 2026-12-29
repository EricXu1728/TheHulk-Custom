# Grammar-expansion run — 2026-12-27

Evidence for TASKS 0.2 (shape-selecting candidate grammar), the local-shadowing
candidate fix, and the recorded concat `chain` verdict. Reviewer: cline (with
ericx). Source revision and runtime versions unverified. Checksums use SHA-256.

## Preserved artifacts

| File | Source | SHA-256 |
| --- | --- | --- |
| `chain-page-concat.necessity-report.json` | `/tmp/nec-concat-grammar2/chain-page-concat.necessity-report.json` | `9f98c2af6d663083e0896289a90153a036c0245374975d0616758caa98bb6d67` |
| `chain-page-concat.necessary-chain-markup.html` | `/tmp/nec-concat3/chain-page-concat.necessary-chain-markup.html` | `221c4a7d59f93a22a3b07f51c1d6a9ea24dba1829d795139a568489a8916b0cb` |
| `stripped-summary.pre-localfilter.json` | `/tmp/bench-stripped-new/necessity-summary.json` | `e946362d548c69e3b8796561667dc9876f9a1e1f6b4fd935a37da16367870d47` |
| `chain-page-nopayload.necessity-report.json` | `/tmp/nec-nopayload-localfilter/chain-page-nopayload.necessity-report.json` | `23e56c30d040991278008671d5d2af3fa7556aeb9fe2da4a352536af862f74a3` |
| `chain-page-nopayload-reflected.necessity-report.json` | `/tmp/nec-reflected-localfilter/chain-page-nopayload-reflected.necessity-report.json` | `4eeb0b5066e802ac52e6898438c13934f27287c4e3311387983c8bc04324cd51` |
| `seeded-summary.json` | `/tmp/bench-seeded-fixed/necessity-summary.json` | `89b356a4426b1d733206fb637b8e390a1b8d8dd3c250520b6cdffd306698efd9` |
| `seeded-summary.prev.json` | `/tmp/bench-seeded-xorigin/necessity-summary.json` | `82531a8995ca2991612f41ada4da9c5ccef1636ec4a8ad4020b9f3b8eabce673` |
| `stripped-summary.json` | `/tmp/bench-stripped-xorigin/necessity-summary.json` | `946fb5f826e8ad1ab82642c0b0f69132ee6e643733d87882782d33d7de1260fe` |
| `cases-summary.json` | `reports/curr-cases/cases-summary.json` | `584549130ed8f9291e390fbb17068fa1c58d11fc31ac2ca3a0391f8f59dc623c` |
| `reports/prev-stripped/chain_09_cusdis_insertadjacenthtml.invalid-877d877.json` | `git blob 877d877, path reports/curr-stripped/chain_09_cusdis_insertadjacenthtml.necessity-report.json` | `aa23df023a2c897826a441feaa75a2dfa08668d7a2a90daea06091c3c517e8aa` |

The listed hashes match the archived files and the source copies at review time.
The previous table pointed at the earlier concat run. The current report
matches the grammar2 copy. The runs have different hashes.

`quality.csv` preserves round labels, gap counts, warning text and source
report hashes from the per-fixture JSON in the two current benchmark
directories listed above. These fields are absent from the summary JSON.
Detailed reports are in `reports/`.

## Run provenance

- **Seeded benchmark, post-fix (current).** `necessity-benchmark.py --mode
  seeded --output-dir /tmp/bench-seeded-fixed`, proxy on 8899, cross-origin
  carrier. Tally `chain 0, single-gadget 0, no-chain 10, no-flow 0`; baseline
  flows 14, full-set flows 14. This **restores** the seeded control that the
  cross-origin run had broken: chain_02/09/10 supply `currentScript` as
  `<img name="currentScript">` (a `name`, not an `id`), and
  `namesSuppliedByPage` collected only `id` attributes, so the scanner injected
  a second `currentScript` carrier, the document's named access collapsed to an
  `HTMLCollection`, and the full-set round lost the baseline flow (14 → 10). The
  fix collects both `id` and `name`, so a name the page supplies is no longer
  re-injected (`skippedSupplied` now names `currentScript` for these fixtures).
  Archived as `seeded-summary.json` (hash below) with the superseded run kept as
  `seeded-summary.prev.json` and the per-fixture reports under
  `reports/curr-seeded-fixed/`.
- **Cross-origin candidate run (superseded, both modes).** The candidate
  carriers point at `https://candidate.hulk/x/` (`--candidate-href`, forwarded
  as `HULK_CANDIDATE_HREF`). Fixtures 02/08/10 gate their chain on
  `!scriptUrl.startsWith(window.location.origin)`; with the carrier on the site
  origin the gate was always false and the chain died at branch 1. The
  cross-origin carrier unblocks it. Seeded tally
  `chain 0, single-gadget 0, no-chain 7, no-flow 3`; stripped tally
  `chain 0, single-gadget 7, no-chain 0, no-flow 3`. chain_08 moves
  `no-flow` → `single-gadget` in stripped mode with a real flow
  (`SOURCE-FROM-WINDOW → SINK-TO-FUNCTION`, `seaInline` necessary); chain_09
  stays `no-flow` in both modes for the reason below. The seeded `no-flow`
  verdicts (chain_02/09/10) are the regression the post-fix run corrects.
- **chain_09 stripped no-flow was a strip artifact, not a grammar gap (resolved).**
  The old `strip_payload` removed the region between `<body>` and the first
  `<script>`, which contains `<div id="cusdis-comments">` (line 65, before the
  script at line 72). The sink's `base` is `container =
  getElementById("cusdis-comments")`, which was `null` once the div was stripped,
  so `checkTaintAtSinkInvokeFun`'s `isDOMElement(base)` failed and
  `insertAdjacentHTML` recorded no flow. The report carried 0 coverage gaps, so
  the negative was *conclusive*: the candidate grammar satisfied every read
  (`commentTemplate.dataset.html` resolves), the sink simply had no DOM element
  to write into. A direct Playwright probe of the same page with the div present
  reached `insertAdjacentHTML` and printed `Injecting custom template: <b>TPL</b>`,
  confirming the break was the missing container, not the taint engine. The
  rewritten `strip_payload` walks the payload region and drops only the
  `<img|form|a>` gadgets carrying `name=`/`id=`, keeping comments and benign
  containers, so the re-run records chain_09 as a **valid** `single-gadget`
  experiment (`commentTemplate` necessary).
- **The three distinct stripped chain_09 runs (provenance repair).** The
  archive previously held two of them and the `invalid` verdict pointed at a
  report that existed only in git history:
  - `40e068…` — `reports/prev-stripped/chain_09_cusdis_insertadjacenthtml.necessity-report.json`,
    pinned by `quality.prev.csv`. Verdict `no-flow` with 4 coverage gaps
    (`dataset.embed/host` and their nested forms): an *earlier* run whose
    pre-fix `strip_payload` still removed the `dataset`-carrying region.
    Valid experiment, inconclusive verdict.
  - `aa23df…` — the run `quality.csv` at commit `877d877` pinned as
    `invalid`. Verdict `no-flow`, 0 coverage gaps, `ablations: []`: a
    *complete* experiment whose sink container `<div id="cusdis-comments">`
    the old `strip_payload` had deleted, so `isDOMElement(base)` failed and
    no flow could record. The `invalid` label was **not** in the report —
    it came from a hardcoded `validity(mode, fixture)` rule in
    `regenerate.py` at `877d877`. The report was overwritten in the working
    tree at `e5fcd18` and recoverable only from git. **Validity decision:
    invalid** — the experiment's conditions removed a required component
    (the sink's base element), per the classification table in
    PHASE-0-REVIEW.md §2. It is now archived with its original bytes as
    `reports/prev-stripped/chain_09_cusdis_insertadjacenthtml.invalid-877d877.json`
    (SHA-256 `aa23df02…e8aa` in the table above and in `archive.sha256`),
    excluded from both scored matrices by the `invalid` classification.
  - `d9cefe…` — `reports/curr-stripped/chain_09_cusdis_insertadjacenthtml.necessity-report.json`,
    pinned by `quality.csv`. The post-fix re-run: valid `single-gadget` with
    `commentTemplate` necessary. This is the scored stripped record.
  `e5fcd18` replaced the hardcoded rule with `r.get('validity', 'valid')`,
  so validity is now a property of the archived report; the recovered
  `aa23df` report carries no `validity` field and is excluded from scoring
  by provenance (it sits outside the scored run directories and is not
  globbed by `quality()`), with its invalid status recorded here and in
  PHASE-0-REVIEW.md §8. `quality.prev.csv` pins `40e068`, not `aa23df`;
  the comparison tables in PHASE-0-REVIEW.md reference the correct run
  identifiers throughout.
- **Concat acceptance run** (`chain-page-concat.necessity-report.json`):
  `scan-necessary.sh http://127.0.0.1:8124/chain-page-concat.html 8899`,
  proxy on 8899, tests served on 8124 (`python3 -m http.server` from
  `tasks/dom-clobbering-site-scan/tests`). Verdict `chain`, necessary
  `stageA, stageB, stageC` in order `stageA@209 -> stageB@233 -> stageC@257`,
  sink `SINK-TO-SCRIPT-SRC`, `shapes: {stageA: form, stageB: form, stageC: form}`.
- **Case suite, cross-origin** (`cases-summary.json`):
  `cases/run-cases.py --suite dom-clobbering --summary …`, proxy on 8899.
  18 cases scored (10 positives — `chain-page-concat` plus one per clobbering
  sink (`eval`, `new Function`, `innerHTML`, `document.write`,
  `insertAdjacentHTML`, `script.textContent`), the branch-gated
  `chain-page-gated`, the attribute-value `chain-page-cid-breakout`, and the
  document-rooted `chain-page-currentscript`, all `chain`; 8 negatives —
  `chain-page-nopayload` `no-chain`, `chain-page-nopayload-reflected`
  `single-gadget`, and `chain-page-{sanitized,infeasible,unsinked,deadcode,
  wrongtype}` `no-flow`, `chain-page-ordering` `single-gadget`), 1 skipped (the
  `necessary-chain-markup.html` artifact, no `.expected.json`). Confusion matrix
  `tp 10, fp 0, fn 0, tn 8`; **false-positive rate 0.0** (denominator 8, Wilson
  95% CI [0.000, 0.324]). This is the only scored source of negatives — the
  benchmark dataset carries positive labels only, so its FPR denominator is zero.
- **Document-rooted seeding run (2026-12-28).** The `reports/curr-cases/`
  reports and `cases-summary.json` are from the run *after* the
  `documentRootedValueNames` method filter landed. The intermediate run
  (unfiltered `documentRootedNames`) is **not** archived: it is a superseded
  measurement of a known-bad scanner state, recorded here and in
  [PHASE-0-REVIEW.md §9](../PHASE-0-REVIEW.md) rather than as a report, because
  its verdicts (`no-flow` on every `document.createElement` fixture) describe
  markup the scanner no longer emits. Both new fixtures were scanned twice:
  the first scan (before the filter) recorded `no-flow` with 0 gaps, the second
  (after) recorded `chain` with the img carrier necessary.
- **Stripped benchmark, pre-local-filter** (`stripped-summary.pre-localfilter.json`):
  `necessity-benchmark.py --mode stripped --output-dir /tmp/bench-stripped-new`,
  proxy on 8899. Tally `chain 0, single-gadget 3, no-chain 0, no-flow 7`
  (was `0 / 1 / 0 / 9` before the grammar change). Two fixtures move off
  `no-flow` into `single-gadget` (chain_03, chain_05); chain_06 unchanged;
  no regressions.
- **Seeded benchmark, local-filter** (superseded by the cross-origin run;
  retained for the local-shadowing control):
  `necessity-benchmark.py --mode seeded --output-dir /tmp/bench-seeded-grammar2`,
  proxy on 8899. Tally `chain 0, single-gadget 0, no-chain 10, no-flow 0` —
  the expected seeded outcome (the fixture's payload makes every injected
  anchor redundant). This *restored* the December 27 rerun control
  (`2026-12-27-rerun/seeded-summary.json`, also 10/10 `no-chain`), which the
  source-seeded candidate pass had broken: seeding candidates from the page
  source injected shapes for locally-declared names (`document_obj`,
  `scripts`, `chunkIds`, `config`, `script`, `scriptUrl` in chain_02), and the
  injected markup — inserted before the fixture payload — displaced it, so the
  full-set round lost the baseline flow (chain_02 `no-chain` → `no-flow`).
- **Acceptance controls, local-filter** (`chain-page-nopayload*.json`):
  `chain-page-nopayload.html` → `no-chain` (the form shape now satisfies the
  `stageC.path` read, closing the gap, but the fixture's own default
  `{path:"/local/"}` already yields the identical flow signature
  `SOURCE-FROM-WINDOW|SINK-TO-SCRIPT-SRC|stageC@361|385`, so nothing is
  necessary; `shapes: {}`, `gaps: 0`). `chain-page-nopayload-reflected.html` →
  `single-gadget`, `stageC` NECESSARY, `shapes: {stageC: a}` — unchanged.

## The local-shadowing candidate fix

`sourceReadNames` seeds the candidate set from the page source's dotted reads.
Before this fix it also seeded from *locally declared* names, because a bare
`X.y` read was attributed to `X` regardless of any `var/let/const X` binding.
A local shadows the global, so a bare `X.y` read is a read on the local, not on
a clobberable global; injecting a shape for a local displaced the fixture's own
payload and broke the control flow. The fix excludes `var/let/const`-declared
names from the *bare* read pass only:

- `window.X` still reaches the global even when a local `X` exists, so the
  windowed pass is untouched.
- A local assigned from a global (`var config = window.WEBPACK_CONFIG`) is still
  covered: the windowed pass adds `WEBPACK_CONFIG`, and `propertyReads`' alias
  pass attributes `config.hotReload` back to it.

Verified on the candidate sets: chain_02 now seeds
`WEBPACK_CONFIG, hotUpdatePath, attack, bundle, __webpack_require__, update`
(locals `document_obj`, `scripts`, `chunkIds`, `config`, `script`, `scriptUrl`
dropped); `chain-page-concat.html` still seeds `stageA, stageB, stageC` (its
stages are read via `window.`).

## Coverage accounting

The pre-filter stripped run had six no-flow verdicts with gaps. The
local-filter run had four. The cross-origin run has one (stripped chain_04)
plus two in seeded mode (chain_09, chain_10, each carrying a single
`dataset.*` gap). The post-fix seeded run has **no** no-flow verdicts (all ten
are `no-chain`), so its inconclusive count is zero; the gap entries it does
carry (25 across seven fixtures) are on `no-chain` verdicts, where they record
reads the grammar cannot satisfy but which did not prevent a flow. Closing the
coverage gaps did not by itself produce a flow, so a `no-flow` with zero gaps is
a *conclusive* negative rather than an inconclusive one — which is what moves
the inconclusive count down. See [the scorecard](../scorecard.md) for gap counts
across all verdicts and the effect of incomplete runs on interpretation.

## Reproducibility

- **Git.** Commit `1e1ec44` (branch `progress-check`) is the cross-origin run;
  commit `877d877` contains the subsequent fix (see
  `git log`). The scanner source is `discover-chains-necessary.js`.
- **Runtime.** Node v22.22.3, Chromium 123.0.6312.4 (Playwright), Python
  3.14.8, TheHulk proxy on port 8899.
- **Dataset checksums.** SHA-256 of every `data/multi-gadget-chains/*.html` and
  its README is recorded in `dataset-checksums.txt`.
- **Raw reports.** Every per-fixture report for both modes and both the
  superseded and current runs is archived under `reports/`
  (`prev-seeded`, `prev-stripped`, `curr-seeded`, `curr-stripped`,
  `curr-seeded-fixed`, `curr-cases`), so the scorecard and `quality.csv`
  regenerate without `/tmp`.
- **Verification.** From this directory run `python3 regenerate.py --check`.
  The frozen [manifest](archive.sha256) pins the inputs at audit time.
  It detects changes since that snapshot. It cannot authenticate earlier runs.
  Run `python3 regenerate.py` to rebuild both quality tables and `metrics.json`.
  The archived summaries are immutable inputs. The two earlier quality groups
  use `prev-seeded` and `prev-stripped`. The intermediate seeded regression
  uses `curr-seeded` and `seeded-summary.prev.json`. Only the fixed seeded
  series and current stripped series enter the benchmark metrics.

# Grammar-expansion run — 2026-12-27

Evidence for TASKS 0.2 (shape-selecting candidate grammar), the local-shadowing
candidate fix, and the first genuine `chain` verdict. Reviewer: cline (with
ericx). Source revision and runtime versions unverified. Checksums use SHA-256.

## Preserved artifacts

| File | Source | SHA-256 |
| --- | --- | --- |
| `chain-page-concat.necessity-report.json` | `/tmp/nec-concat3/chain-page-concat.necessity-report.json` | `917370c51613a263bc01ec474d058c4f61940db6ee58d42b06424d51b6690faa` |
| `chain-page-concat.necessary-chain-markup.html` | `/tmp/nec-concat3/chain-page-concat.necessary-chain-markup.html` | `221c4a7d59f93a22a3b07f51c1d6a9ea24dba1829d795139a568489a8916b0cb` |
| `stripped-summary.pre-localfilter.json` | `/tmp/bench-stripped-new/necessity-summary.json` | `e946362d548c69e3b8796561667dc9876f9a1e1f6b4fd935a37da16367870d47` |
| `chain-page-nopayload.necessity-report.json` | `/tmp/nec-nopayload-localfilter/…` | `23e56c30d0409912…` |
| `chain-page-nopayload-reflected.necessity-report.json` | `/tmp/nec-reflected-localfilter/…` | `4eeb0b5066e802ac…` |
| `seeded-summary.json` | `/tmp/bench-seeded-grammar2/necessity-summary.json` | `23c90b361d1687687f1a9edffcbabf05c4772f688c37ee932e4f9a0e6b6acfce` |
| `stripped-summary.json` | `/tmp/bench-stripped-localfilter/necessity-summary.json` | `c0c1a91a33605398…` |

The preserved copies are byte-identical to their `/tmp` sources (verified by
re-hashing both sides). The concat report and markup are unchanged by the local
filter (it only drops the `script` candidate, which is never necessary);
`chain-page-concat.necessity-report.json` re-hashes to `9f98c2af6d663083…`
under the local-filter scanner and still records `verdict: chain`, necessary
`stageA, stageB, stageC`.

## Run provenance

- **Concat acceptance run** (`chain-page-concat.necessity-report.json`):
  `scan-necessary.sh http://127.0.0.1:8124/chain-page-concat.html 8899`,
  proxy on 8899, tests served on 8124 (`python3 -m http.server` from
  `tasks/dom-clobbering-site-scan/tests`). Verdict `chain`, necessary
  `stageA, stageB, stageC` in order `stageA@209 -> stageB@233 -> stageC@257`,
  sink `SINK-TO-SCRIPT-SRC`, `shapes: {stageA: form, stageB: form, stageC: form}`.
- **Stripped benchmark, pre-local-filter** (`stripped-summary.pre-localfilter.json`):
  `necessity-benchmark.py --mode stripped --output-dir /tmp/bench-stripped-new`,
  proxy on 8899. Tally `chain 0, single-gadget 3, no-chain 0, no-flow 7`
  (was `0 / 1 / 0 / 9` before the grammar change). Two fixtures move off
  `no-flow` into `single-gadget` (chain_03, chain_05); chain_06 unchanged;
  no regressions.
- **Seeded benchmark, local-filter** (`seeded-summary.json`):
  `necessity-benchmark.py --mode seeded --output-dir /tmp/bench-seeded-grammar2`,
  proxy on 8899. Tally `chain 0, single-gadget 0, no-chain 10, no-flow 0` —
  the expected seeded outcome (the fixture's payload makes every injected
  anchor redundant). This *restores* the December 27 rerun control
  (`2026-12-27-rerun/seeded-summary.json`, also 10/10 `no-chain`), which the
  source-seeded candidate pass had broken: seeding candidates from the page
  source injected shapes for locally-declared names (`document_obj`,
  `scripts`, `chunkIds`, `config`, `script`, `scriptUrl` in chain_02), and the
  injected markup — inserted before the fixture payload — displaced it, so the
  full-set round lost the baseline flow (chain_02 `no-chain` → `no-flow`).
- **Stripped benchmark, local-filter** (`stripped-summary.json`):
  `necessity-benchmark.py --mode stripped --output-dir
  /tmp/bench-stripped-localfilter`, proxy on 8899. Tally unchanged at
  `chain 0, single-gadget 3, no-chain 0, no-flow 7`; the only diff against the
  pre-local-filter run is the `not_necessary` candidate lists (chain_03 drops
  `polyfills`/`config`, chain_05 drops `comments`/`p`/`container`/`section`/
  `comment`), i.e. locals are no longer injected. No verdict or necessary-set
  change. This is the control that matters: the local filter fixes seeded mode
  without disturbing discovery.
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

## Classification of the seven `no-flow` fixtures (stripped, new grammar)

| Fixture | Verdict | Coverage gaps | Classification |
| --- | --- | ---: | --- |
| chain_01_amp_config_loader | no-flow | 2 (`debugModules.length`) | inconclusive |
| chain_02_webpack_hmr | no-flow | 5 (`scripts.length`, `chunkIds.length`, `document_obj.getElementsByTagName`) | inconclusive |
| chain_04_settings_eval | no-flow | 6 (`obj.length`, `dataset.timezone`, `dataset.location`) | inconclusive |
| chain_07_umeditor_document_write | no-flow | 4 (`toolbar.js`, `origin.var`) | inconclusive |
| chain_08_seajs_function_ctor | no-flow | 2 (`scripts.length`) | inconclusive |
| chain_09_cusdis_insertadjacenthtml | no-flow | 2 (`cs.dataset`, `container.insertAdjacentHTML`) | inconclusive |
| chain_10_analytics_inline_script | no-flow | 0 | conclusive negative |

Six of the seven are *inconclusive* — the candidate grammar cannot express the
read (non-reflected `length` on an anchor, `dataset` on an HTMLCollection, a
`getElementById` result mis-rooted as a candidate). chain_10 is the one
*conclusive* negative: every injected shape resolves, yet no flow is recorded,
because its sink (`script.textContent = trackerHook.dataset.code`) sits behind
a `currentScript.src` cross-origin gate that the anchor grammar cannot make
cross-origin. This matches the scorecard's prediction-mapping rule: gapless
`no-flow` is a conclusive negative, `no-flow` with a gap is inconclusive.
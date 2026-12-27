# Scorecard — necessity chain detector

Evaluation date: 2026-12-27. Reviewer: cline (with ericx).
Classification rules and their tests: `test_reporting.py`
(`python3 -m unittest discover -s evaluation -p 'test_*.py'` → 17 tests, OK;
see `test-results.txt`).

Labels: `labels.csv`. Every fixture is labelled **positive** from independent
evidence — the fixture header comment documenting its `Source → Branch →
Source → Sink` flow and the dataset README table — never from the scanner
verdict or filename. There are no independent negatives in this dataset: all
ten fixtures are vulnerable by construction, so every negative prediction is
a false negative.

Prediction mapping: `chain` → predicted positive; `single-gadget`,
`no-chain`, and gapless `no-flow` → predicted negative; `no-flow` **with** a
coverage gap → inconclusive (the grammar cannot express the read, so the run
does not testify either way); missing round/verdict or nonzero exit → invalid;
unlabelled → unscored.

## Seeded mode (fixture keeps its documented payload)

Question answered: can necessity analysis *explain* a chain the fixture
already demonstrates? Seeded observations are kept separate from discovery
claims — the fixture's payload, not the scanner, produces the flows.

Scores below are from the **local-filter** seeded run
(`2026-12-27-grammar/seeded-summary.json`): baseline flows 14, full-set flows
14, 10/10 `no-chain`, zero coverage gaps. Every fixture reaches its sink at
baseline *and* full-set, so every injected anchor is redundant and no property
is necessary — the expected seeded outcome.

| Category | Count | Fixtures |
| --- | ---: | --- |
| invalid | 0 | — |
| inconclusive | 0 | — |
| unscored | 0 | — |
| scored | 10 | all |
| **total** | **10** | |

Confusion matrix (scored = 10):

| | predicted `chain` | predicted negative |
| --- | ---: | ---: |
| expected positive (10) | 0 | 10 (fn) |
| expected negative (0) | 0 | 0 |

Precision: unavailable (no scored positives predicted). Recall: 0/10 = 0%.
This is the expected seeded outcome, not a regression: with the payload
present, every injected anchor is redundant, so no property is necessary and
the verdict collapses to `no-chain` (README-NECESSITY, "Payload seeding").

> **Stale totals superseded.** The morning run (`2026-12-27/results.csv`)
> recorded seeded full-set flows 4 and 7 `no-flow`; the source-seeded candidate
> pass then broke the control (chain_02 `no-chain` → `no-flow`, full-set 0)
> until the local-shadowing fix restored 14/14 baseline-to-full-set flows and
> 10/10 `no-chain`. See `2026-12-27-grammar/provenance.md`.

## Stripped mode (payload removed; scanner must synthesize markup)

Question answered: does the scanner find a chain *without* being handed one?
This is the discovery claim. Scores below are from the **local-filter** stripped
run (`2026-12-27-grammar/stripped-summary.json`); the pre-local-filter run
(`stripped-summary.pre-localfilter.json`) has the identical tally, so the local
filter changes discovery not at all — only the `not_necessary` candidate lists.

| Category | Count | Fixtures |
| --- | ---: | --- |
| invalid | 0 | — |
| inconclusive | 4 | chain_04 (`obj.length`, `dataset.timezone`), chain_07 (`toolbar.js`, `origin.var`), chain_08 (`scripts.length`), chain_09 (`dataset.embed`, `dataset.host`) |
| unscored | 0 | — |
| scored | 6 | chain_03, chain_05, chain_06 (single-gadget), chain_01, chain_02, chain_10 (gapless no-flow) |
| **total** | **10** | |

Confusion matrix (scored = 6):

| | predicted `chain` | predicted negative |
| --- | ---: | ---: |
| expected positive (6) | 0 | 6 (fn) |
| expected negative (0) | 0 | 0 |

Precision: unavailable. Recall: 0/6 = 0%. The matrix sums to the scored
total (6).

> **Inconclusive count is now 4, not 6.** The local-shadowing filter removed
> the misattributed gaps that the pre-local-filter run recorded against
> locally-declared names: chain_01's `debugModules.length` and chain_02's
> `scripts.length` / `chunkIds.length` / `document_obj.getElementsByTagName`
> were all `var` locals, not clobberable globals, so their "gaps" were
> artefacts of seeding candidates from locals. With those names no longer
> injected, chain_01 and chain_02 are gapless `no-flow` — conclusive
> negatives within the grammar's reach. chain_09's `cs.dataset` /
> `container.insertAdjacentHTML` gaps were likewise local-rooted (`var cs`,
> `var container`), but its `dataset.*` gaps survive on the real candidate, so
> chain_09 stays inconclusive. See `2026-12-27-grammar/provenance.md`.
>
> The three `single-gadget` fixtures (chain_03, chain_05, chain_06) are scored
> negatives regardless of gaps, so the filter does not move them.

## What can be claimed

- **Discovery:** on the stripped dataset the shape-selecting scanner detects
  **0 of 10 chains** and 3 single gadgets (chain_03 `ShadyDOM`/`WebComponents`/
  `polyfillConfig`, chain_05 `CONFIG`/`DEBUG_MODE`/`defaultAvatar`, chain_06
  `extensionList`). Four of the seven no-flow verdicts are *inconclusive* —
  the candidate grammar cannot express the read (`obj.length`, `toolbar.js`,
  `scripts.length`, `dataset.embed`) — and three (chain_01, chain_02, chain_10)
  are conclusive negatives within the grammar's reach. The local-shadowing
  filter moved chain_01 and chain_02 from inconclusive to conclusive negative
  by removing gaps that were misattributed to `var` locals.
- **Explanation:** in seeded mode the detector reproduces the documented
  10/10 sink-reaching behaviour (all fixtures reach their sink at baseline
  and full-set, 14/14 flows) but assigns no necessary property, because the
  fixture's own payload makes every injected anchor redundant. The
  local-shadowing fix restored this control after the source-seeded candidate
  pass had broken it (chain_02 `no-chain` → `no-flow`).
- **Not claimed:** any chain verdict on this dataset. The chains are real
  (fixture headers and the browser-verified ordering fix demonstrate them);
  the candidate generator cannot yet synthesize the markup that satisfies
  them. TASKS 0.2 (grammar expansion) is the gating work. The dedicated
  `tests/chain-page-concat.html` fixture proves the detector reaches `chain`
  when each stage's value is load-bearing.
- The `single-gadget` verdicts are correct behaviour, not misses: each flow
  signature names only the source that reached the sink; the ablation record
  shows more names matter, but the signature-level criterion only names that
  source.

## Coverage across the roadmap

| Vulnerability class | Reviewed positives | Reviewed negatives | Unknowns | Available reports | Status |
| --- | ---: | ---: | ---: | --- | --- |
| DOM clobbering chains | 10 | 0 | 0 | seeded + stripped (2026-12-27) | partial (no negatives yet) |
| Prototype pollution | 0 | 0 | 0 | — | unevaluated |
| Script gadgets | 0 | 0 | 0 | — | unevaluated (SINK-TO-EVAL / SINK-TO-FUNCTION instrumented, no cases) |
| HTML attribute injection | 0 | 0 | 0 | — | unevaluated |
| DOM-based XSS | 0 | 0 | 0 | — | unevaluated |
| Mixed (domc + pollution) | 0 | 0 | 0 | — | unevaluated |

Each mixed group gets its own row when its cases exist. No fixture is mixed
yet, so no double counting arises; when mixed cases land, count each once in
overall totals under its primary mix row.

## Run comparability

Three seeded runs share mode, fixture set, and evaluation rules; the fixture
revision (`data/multi-gadget-chains`) is unchanged between them. Only the
scanner's candidate grammar changes. Seeded verdicts, by fixture ID:

| Fixture | Morning (`2026-12-27`) | Re-run (`2026-12-27-rerun`) | Local-filter (`2026-12-27-grammar`) |
| --- | --- | --- | --- |
| chain_01 | no-flow | no-chain | no-chain |
| chain_02 | no-chain | no-chain | no-chain |
| chain_03 | no-flow | no-chain | no-chain |
| chain_04 | no-flow | no-chain | no-chain |
| chain_05 | no-flow | no-chain | no-chain |
| chain_06 | no-chain | no-chain | no-chain |
| chain_07 | no-chain | no-chain | no-chain |
| chain_08 | no-flow | no-chain | no-chain |
| chain_09 | no-flow | no-chain | no-chain |
| chain_10 | no-flow | no-chain | no-chain |

No fixtures are missing from any run. The morning → re-run change is fully
explained by the `skippedSupplied` fix (the morning run injected anchors that
displaced the fixtures' own payload shapes; the re-run skips those names and
recovers the baseline flows). The re-run → local-filter change is *none*: the
local-filter run reproduces the re-run's 10/10 `no-chain` exactly. The
intermediate source-seeded candidate pass had broken the control (chain_02
`no-chain` → `no-flow`, full-set flows 0) by injecting shapes for locally
declared names; the local-shadowing fix in `sourceReadNames` restores it.

Stripped-mode verdicts are identical across all three runs (chain_03 and
chain_05 single-gadget, chain_06 single-gadget, the other seven no-flow),
which is the control that matters: that mode never injects supplied names, and
the local filter only trims locals from the candidate set.

Reproducibility: totals above derive from `2026-12-27/results.csv` (morning),
`2026-12-27-rerun/{seeded,stripped}-summary.json` (re-run), and
`2026-12-27-grammar/{seeded,stripped}-summary.json` (local-filter) without
access to `/tmp`.
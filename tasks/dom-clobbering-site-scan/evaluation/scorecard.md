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

## Stripped mode (payload removed; scanner must synthesize markup)

Question answered: does the scanner find a chain *without* being handed one?
This is the discovery claim.

| Category | Count | Fixtures |
| --- | ---: | --- |
| invalid | 0 | — |
| inconclusive | 6 | chain_01 (`APP_CONFIG.debug`), chain_02 (`currentScript.src`), chain_03 (`ShadyDOM.force`), chain_04 (`SETTINGS.check`), chain_05 (`CONFIG.unsafeRender`), chain_08 (`scripts.length`) |
| unscored | 0 | — |
| scored | 4 | chain_06 (single-gadget), chain_07, chain_09, chain_10 (gapless no-flow) |
| **total** | **10** | |

Confusion matrix (scored = 4):

| | predicted `chain` | predicted negative |
| --- | ---: | ---: |
| expected positive (4) | 0 | 4 (fn) |
| expected negative (0) | 0 | 0 |

Precision: unavailable. Recall: 0/4 = 0%. The matrix sums to the scored
total (4).
Precision: unavailable. Recall: 0/4 = 0%. The matrix sums to the scored
total (4).

## What can be claimed

- **Discovery:** on the stripped dataset the anchor-grammar scanner detects
  **0 of 10 chains** and 1 single gadget (chain_06, via `MathLib`). Six of
  the nine no-flow verdicts are *inconclusive* — the candidate grammar
  cannot express the read (non-reflected IDL properties such as
  `APP_CONFIG.debug`, `currentScript.src` on an `<a>`, `scripts.length`) —
  and three are conclusive negatives within the grammar's reach.
- **Explanation:** in seeded mode the detector reproduces the documented
  10/10 sink-reaching behaviour (all fixtures reach their sink at baseline
  and full-set) but assigns no necessary property, because the fixture's own
  payload makes every injected anchor redundant.
- **Not claimed:** any chain verdict. The chains are real (fixture headers
  and the browser-verified ordering fix demonstrate them); the candidate
  generator cannot yet synthesize the markup that satisfies them. TASKS 0.2
  (grammar expansion) is the gating work.
- The `single-gadget` verdict on chain_06 is correct behaviour, not a miss:
  its flow signature names only `MathLib` as the source that reached the
  sink; the ablation record shows `extensionList` also matters, but the
  signature-level criterion only names the source that reached the sink.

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

The 2026-12-27 morning run (`2026-12-27/results.csv`, sources
`/tmp/nec-*-2`) and the 2026-12-27 re-run (`2026-12-27-rerun/`, sources
`/tmp/nec-*-4`) share mode, fixture set, and evaluation rules, but the
re-run uses the working-tree scanner that adds `namesSuppliedByPage` and
`skippedSupplied`; the fixture revision (`data/multi-gadget-chains`) is
unchanged between runs. Changed verdicts, by fixture ID (seeded mode):

| Fixture | Morning | Re-run |
| --- | --- | --- |
| chain_01 | no-flow | no-chain |
| chain_03 | no-flow | no-chain |
| chain_04 | no-flow | no-chain |
| chain_05 | no-flow | no-chain |
| chain_08 | no-flow | no-chain |
| chain_09 | no-flow | no-chain |
| chain_10 | no-flow | no-chain |

No fixtures are missing from either run. The change is fully explained by
the `skippedSupplied` fix: the morning run injected anchors that displaced
the fixtures' own payload shapes; the re-run skips those names, recovers the
baseline flows, and lands on the expected `no-chain`. Stripped-mode verdicts
are identical across both runs (chain_06 single-gadget, the other nine
no-flow), which is the control that matters: that mode never injects
supplied names.

Reproducibility: totals above derive from `2026-12-27/results.csv` (morning)
and `2026-12-27-rerun/{seeded,stripped}-summary.json` (re-run) without access
to `/tmp`.
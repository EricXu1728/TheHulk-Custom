# Necessity-based chain discovery

`discover-chains.js` reports success when a recorded sink flow mentions any
property name in the injected set. That is an **association** between a name and
a sink. It cannot distinguish

```text
A ──controls──▶ B ──controls──▶ C ──▶ Sink      (dependent chain)
```

from

```text
A ──▶ unrelated operation
B ──▶ unrelated operation
C ──▶ Sink                                      (independent observations)
```

`discover-chains-necessary.js` replaces that criterion with an **ablation** one.

## Criterion

1. Run the page with **zero** injected anchors. Record its own flows and the
   named properties it reads. This is the baseline.
2. Run the page with **one anchor per observed property**. This is the
   full-set reference.
3. For each property, remove that single anchor, re-run, and compare the
   recorded flow signatures against the full-set reference.

A property is **necessary** when removing its anchor makes a flow disappear.
The necessary set is reported as the chain, ordered by the instrumented source
location of each read, which is the observed order in which the properties are
consumed.

Verdicts:

| Verdict | Meaning |
|---|---|
| `chain` | ≥ 2 necessary properties, read in a definite order |
| `single-gadget` | exactly 1 necessary property; the rest reach unrelated operations |
| `no-chain` | a flow exists but no property is necessary for it |
| `no-flow` | the full candidate set produced no sink flow at all |

A flow signature is `sourceReason|sinkReason|name@location,…|sinkLocation`. It
excludes the concrete tainted value, which legitimately varies between runs.

## Necessity is not gating

Ablation proves that a read must happen for the flow to be recorded. It does
not by itself prove that one read *controls* the next. Removing an anchor can
also change a value consumed by an unrelated operation. The report therefore
records the necessity result and the read order separately, and the gating claim
remains a manual reading of the source.

## Payload seeding

The fixtures in `data/multi-gadget-chains` ship their own documented payload.
With that payload present, removing a scanner-generated anchor changes nothing,
because the fixture's markup already supplies the clobbering. Every ablation is
then redundant and the verdict collapses to `no-chain`.

`necessity-benchmark.py` therefore supports two modes:

- `--mode seeded` — fixture keeps its payload. Measures whether necessity
  analysis can *explain* a chain the fixture already demonstrates.
- `--mode stripped` — the region between `<body>` and the first executable
  `<script>` is deleted, removing the documented payload and leaving the
  vulnerable application code. The scanner must synthesize the markup itself.

The `stripped` baseline is the control that matters: `baseline_flows: 0` shows
the scanner, not the fixture, is responsible for any flow found later.

## Running

Start the proxy, then:

```sh
cd proxy-server && ./setup.sh
```

```sh
# One page
./tasks/dom-clobbering-site-scan/scan-necessary.sh 8080 8899

# Whole fixture set, both modes
python3 tasks/dom-clobbering-site-scan/necessity-benchmark.py \
  --mode seeded   --output-dir /tmp/nec-seeded
python3 tasks/dom-clobbering-site-scan/necessity-benchmark.py \
  --mode stripped --output-dir /tmp/nec-stripped
```

Each fixture costs `2 + k` browser runs, where `k` is the number of observed
properties (`--max-ablations`, default 12, caps the ablation count).

## Outputs

Per fixture, in the report directory:

- `<stem>.necessity-report.json` — baseline, full-set, and every ablation with
  its surviving and lost flow signatures.
- `<stem>.necessary-chain-markup.html` — the anchor markup for the necessary
  set only.
- `<stem>.log` — the scanner's stdout and stderr.

Plus `necessity-summary.json` aggregating verdicts across the set.
## Results

Run 2026-12-26 against `data/multi-gadget-chains`, proxy on 8899.

### Seeded mode (`--mode seeded`)

| Fixture | Baseline flows | Verdict | Necessary |
|---|---:|---|---|
| chain_01_amp_config_loader | 2 | no-chain | — |
| chain_02_webpack_hmr | 2 | no-chain | — |
| chain_03_polyfills_loader | 1 | no-chain | — |
| chain_04_settings_eval | 1 | no-chain | — |
| chain_05_debug_config_innerhtml | 3 | no-chain | — |
| chain_06_mathjax_root_extensions | 1 | no-chain | — |
| chain_07_umeditor_document_write | 1 | no-chain | — |
| chain_08_seajs_function_ctor | 1 | no-chain | — |
| chain_09_cusdis_insertadjacenthtml | 1 | no-chain | — |
| chain_10_analytics_inline_script | 1 | no-chain | — |

**10/10 `no-chain`, 0 chains.** Every fixture already reached its sink with zero
injected anchors, so removing any anchor left the flow intact. This is the
critique confirmed quantitatively: the fixtures' documented payloads, not the
scanner, produce the flows.

### Stripped mode (`--mode stripped`)

| Fixture | Baseline flows | Full-set flows | Verdict |
|---|---:|---:|---|
| chain_01_amp_config_loader | 0 | 0 | no-flow |
| chain_02_webpack_hmr | 0 | 0 | no-flow |
| chain_03_polyfills_loader | 0 | 0 | no-flow |
| chain_04_settings_eval | 0 | 0 | no-flow |
| chain_05_debug_config_innerhtml | 0 | 0 | no-flow |
| chain_06_mathjax_root_extensions | 0 | 0 | no-flow |
| chain_07_umeditor_document_write | 0 | 0 | no-flow |
| chain_08_seajs_function_ctor | 0 | 0 | no-flow |
| chain_09_cusdis_insertadjacenthtml | 0 | 0 | no-flow |
| chain_10_analytics_inline_script | 0 | 0 | no-flow |

**10/10 `no-flow`.** `baseline_flows: 0` is the control that matters: with the
payload region removed, nothing reaches a sink. No ablations ran, because there
was no flow to ablate against.

### What the two modes together establish

The scanner's anchor grammar does not reach any sink on its own. The chains are
real — the fixtures demonstrate them — but the current candidate generator
cannot synthesize the markup that satisfies them. The original 10/10 result was
measuring the fixtures, not the tool.

### Anchor injection bug found and fixed

`callbacks/import-fragment-anchors.js` guarded on `document.documentElement`
being present. Playwright runs an init script on the initial `about:blank`
document, where the fragment exists but the parser has not yet produced a
document element, so the guard failed and **no anchor was ever injected**. The
callback now polls until a document element exists.

This fix makes injection work, but reveals a second, deeper limitation: the
imported anchor is appended *after* the page's synchronous script has already
run. A page using `window.X = window.X || default` therefore installs its
default before the anchor exists, and the anchor cannot clobber it. The
fixtures avoid this because their payload is already in the document ahead of
the script. This is why stripped mode reports `no-flow` rather than a chain.

### Control page

`tests/chain-page-nopayload.html` is a three-stage gated chain with no payload.
It reproduces the timing limitation directly: the anchor is present
(`anchors: 1`) but `window.stageC` resolves to the plain default object, and the
sink receives `/local/module.js` instead of the anchor's `href`.

### Early injection landed (Phase 0.1)

`callbacks/import-fragment-anchors.js` now rewrites the served HTML through
`page.route`, inserting the markup immediately after `<body>` and therefore
*before* the page's first `<script>`. The anchors clobber the defaults instead
of arriving after them. Set `HULK_INJECT_DEBUG=1` to see the `[HULK-INJECT]`
probes; they are off by default.

### The zero-flow round is a coverage gap, not a missed flow

With early injection working, the full-set round still reported `no-flow`. The
cause is one line in `taint-helper.js`:

```js
static createTaintValue(value, taintInfo) {
  if (value === undefined || value === null) {
    return value;              // taint dropped here
  }
```

The chain is `window.stageC` (tainted anchor) → `getField(anchor, "path")`.
`path` is **not** a reflected IDL attribute of `HTMLAnchorElement`, so the read
yields `undefined`, `createTaintValue` returns it untainted, `BinaryOps:+` sees
two untainted operands, and `putField(script, "src", "undefinedmodule.js")`
never passes the `isTainted(val)` gate in `checkTaintAtSinkPutField`.

The taint is not lost in dehydrate/moisturize, and the sink is not uninstrumented.
The read is simply unsatisfiable by the candidate grammar. Confirmed directly in
Chromium: for `<a id name href path>`, `getAttribute('path')` returns the value
while `a.path` is `undefined`, `'path' in a` is `false`, and `Object.keys(a)` is
empty.

The scanner now reports this instead of hiding it. It extracts the properties
each candidate name is read with from the page source, probes their resolved
type in the live page, and writes `clobberResolution.json` per round. Any read
resolving to `undefined` becomes a `coverageGaps` entry:

```text
[gap] stageC.path -> undefined (path is not a reflected IDL attribute of A,
                                so the candidate grammar cannot supply it.)
Verdict: no-flow
Reason:  No sink flow was recorded, and 1 read(s) the candidate grammar
         cannot satisfy: stageC.path.
```

`no-flow` with a non-empty `coverageGaps` means *the grammar cannot express this
read*, which is different from *the page is safe*.

### Reflected-attribute control

`tests/chain-page-nopayload-reflected.html` is the same three-stage chain, but
the sink value is read through `stageC.href`, a reflected attribute. It reaches
its sink and produces:

```text
[full-set] flows=1
[ablate] stageC: NECESSARY (0/1 flows survive)
Verdict: single-gadget
```

This isolates the variable: identical page, identical injection, and the only
difference is whether the read is reflected. `single-gadget` rather than `chain`
is correct here — `stageA` and `stageB` are gates that make the sink reachable,
but removing either anchor leaves the recorded flow intact, because the flow's
signature only names the source that reached the sink.

### Shape-selecting grammar and a genuine chain (2026-12-27)

The candidate grammar was expanded from `<a id name href>`-only to a
**shape-selecting** grammar (TASKS 0.2). `candidateFor(name, readInfo)` reads
the dotted chains the page makes on each candidate name and synthesizes the
element that satisfies them:

| Read shape | Synthesized markup |
|---|---|
| `N` (gate only) or `N.<reflected>` | `<a id=N name=N href=…>` |
| `N.prop` (non-reflected) | `<form id=N><input name=prop value=…></form>` |
| `N.a.b` | two same-id `<form id=N>` (collection named access) |
| `N.dataset.leaf` | `<i id=N data-leaf=…>` |

Two structural fixes were required to make this observable:

1. **Candidate sourcing.** The candidate set is seeded from the page source's
   reads (`sourceReadNames`), not only the baseline's observed inventory. A
   payload-free page whose defaults are object literals records no
   window-property source at baseline, so without the source pass the candidate
   set is empty and nothing is injected.
2. **`propertyReads` rooting.** The property read on a candidate root is the
   segment immediately after it, falling back to the regex's separate `prop`
   capture when the candidate is the last segment of the chain group. The old
   `rest[0]`-only logic recorded a spurious `null` property for reads like
   `head.appendChild`.

**Acceptance — `tests/chain-page-concat.html`.** A payload-free page whose three
stages each contribute their value to the sink:

```js
script.src = window.stageA.prefix + window.stageB.base + window.stageC.path;
```

The `+` operator merges the taint sources of both operands, so every stage's
value is load-bearing. Result:

```text
[full-set] flows=1
[ablate] stageA: NECESSARY (0/1 flows survive)
[ablate] stageB: NECESSARY (0/1 flows survive)
[ablate] stageC: NECESSARY (0/1 flows survive)
Verdict: chain
Reason:  3 necessary properties read in order stageA@209 -> stageB@233 -> stageC@257.
shapes:  {stageA: form, stageB: form, stageC: form}
```

This is the first `chain` verdict on a payload-free fixture. The contrast with
`chain-page-nopayload.html` (truthy-default gates → `no-chain`) and
`chain-page-nopayload-reflected.html` (reflected read, truthy gates →
`single-gadget`) isolates the two variables: the read must be satisfiable by the
grammar **and** each stage's value must contribute to the sink.

**Local-shadowing candidate fix.** `sourceReadNames` seeds the candidate set
from the page source's dotted reads, but it originally also seeded from
*locally declared* names (`var/let/const X`), which shadow any global `X`. A
bare `X.y` read is then a read on the local, not on a clobberable global, and
injecting a shape for a local displaced the fixture's own payload — breaking the
seeded control (chain_02 `no-chain` → `no-flow`, full-set flows 0). The fix
excludes `var/let/const`-declared names from the *bare* read pass only:

- `window.X` still reaches the global even when a local `X` exists, so the
  windowed pass is untouched.
- A local assigned from a global (`var config = window.WEBPACK_CONFIG`) is still
  covered: the windowed pass adds `WEBPACK_CONFIG`, and `propertyReads`' alias
  pass attributes `config.hotReload` back to it.

Verified on the candidate sets: chain_02 now seeds
`WEBPACK_CONFIG, hotUpdatePath, attack, bundle, __webpack_require__, update`
(locals `document_obj`, `scripts`, `chunkIds`, `config`, `script`, `scriptUrl`
dropped); `chain-page-concat.html` still seeds `stageA, stageB, stageC` (its
stages are read via `window.`). The seeded benchmark is restored to 10/10
`no-chain` (14/14 baseline-to-full-set flows) and the stripped tally is
unchanged (`chain 0, single-gadget 3, no-chain 0, no-flow 7`); the only
stripped diff is the `not_necessary` candidate lists, i.e. locals are no longer
injected. Evidence:
`evaluation/2026-12-27-grammar/{seeded,stripped}-summary.json` and
`provenance.md`.

**Stripped benchmark regression.** Re-running `necessity-benchmark.py --mode
stripped` over `data/multi-gadget-chains` after the grammar change moves two
fixtures off `no-flow` into `single-gadget` with no regressions:

| Fixture | Before | After |
|---|---|---|
| chain_03_polyfills_loader | no-flow | single-gadget (3 necessary: ShadyDOM, WebComponents, polyfillConfig) |
| chain_05_debug_config_innerhtml | no-flow | single-gadget (3 necessary: CONFIG, DEBUG_MODE, defaultAvatar) |
| chain_06_mathjax_root_extensions | single-gadget | single-gadget (unchanged) |
| the other seven | no-flow | no-flow (unchanged) |

Tally: `chain 0, single-gadget 3, no-chain 0, no-flow 7` (was `0 / 1 / 0 / 9`).
None of the ten reaches `chain`: each is a multi-gadget page whose stages gate
on truthy defaults or reach the sink through separate flows, so the necessary
set is larger than one but the reads do not co-occur in a single flow signature.
That is the dataset's structure, not a grammar gap — the dedicated
`chain-page-concat.html` fixture proves the detector reaches `chain` when the
values are load-bearing.

## Limitations

- Necessity proves a read must occur for the flow to be recorded. It does not
  prove one read *controls* the next; the gating claim still needs source
  inspection.
- The candidate grammar is now **shape-selecting** (TASKS 0.2): reflected IDL
  reads stay on an `<a id name href>` anchor, one-level reads `N.prop` become a
  single `<form id=N>` with named controls, two-level reads `N.a.b` become two
  same-id `<form id=N>` (collection named access), and `dataset.*` reads become
  an `<i id=N data-leaf>` carrier. Still not synthesized: `<img
  name="currentScript">`, `<img name="scripts">`, and the `cid:` scheme.
- A `chain` verdict requires each stage's **value to contribute to the sink**
  (e.g. via `+`), not merely to gate on truthiness. A page whose defaults are
  always-truthy objects (`window.stageA = window.stageA || { enabled: false }`)
  never makes its gates necessary, so it collapses to `single-gadget`. See
  `tests/chain-page-concat.html` (chain) vs `tests/chain-page-nopayload.html`
  (no-chain control).
- Each fixture costs `2 + k` browser runs, where `k` is the observed property
  count. A full 10-fixture pass takes roughly 15 minutes per mode.
- Hulk's proxy caches instrumented JavaScript keyed by `host:port`. Reusing a
  port after editing a page serves stale code; use a fresh port.

## Evaluation status (2026-12-27)

Full scoring, labels, and the coverage table live in
[evaluation/scorecard.md](evaluation/scorecard.md); the reconciliation of
the December 27 runs and the Phase 0.1 acceptance review are in
[evaluation/review.md](evaluation/review.md). The reporting rules are tested
independently by `evaluation/test_reporting.py` (17 tests, see
`evaluation/test-results.txt`).

Supported claims, in one paragraph each:

- **Seeded mode** (fixtures keep their payload): the detector reproduces the
  documented behaviour — all ten fixtures reach their sink at baseline and
  full-set (14/14 flows) — but no injected anchor is ever necessary, because
  the fixture's own payload already supplies the clobbering. Verdict: 10/10
  `no-chain`, which is the expected outcome, not a failure. The
  local-shadowing candidate fix restored this control after the source-seeded
  candidate pass had broken it (chain_02 `no-chain` → `no-flow`).
- **Stripped mode** (payload removed): the shape-selecting scanner detects
  0/10 chains and 3 single gadgets (chain_03, chain_05, chain_06). Four of
  the seven `no-flow` verdicts carry coverage gaps and are *inconclusive* —
  the grammar cannot express reads like `obj.length`, `toolbar.js`, or
  `dataset.embed` — and three (chain_01, chain_02, chain_10) are conclusive
  negatives within the grammar's reach. The local-shadowing filter moved
  chain_01 and chain_02 from inconclusive to conclusive negative by removing
  gaps misattributed to `var` locals.
- **Not claimed:** any chain verdict on this dataset. The chains are real;
  the candidate generator (TASKS 0.2 in [TASKS.md](TASKS.md)) is the gating
  work. The dedicated `tests/chain-page-concat.html` fixture proves the
  detector reaches `chain` when each stage's value is load-bearing.

Outstanding gaps: reviewed negative cases (the dataset is all-positive),
grammar expansion beyond `<a id name href>` (the shape-selecting grammar now
covers reflected reads, one-level `N.prop`, two-level `N.a.b`, and `dataset.*`;
still missing `<img name="currentScript">`, `<img name="scripts">`, and the
`cid:` scheme), and the Phase 0.3/0.4 case suites. Totals above reproduce from
`evaluation/2026-12-27/results.csv`,
`evaluation/2026-12-27-rerun/{seeded,stripped}-summary.json`, and
`evaluation/2026-12-27-grammar/{seeded,stripped}-summary.json` without access
to `/tmp`.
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

### The candidate carrier origin

The synthesized carriers (anchors, images, forms) point at `candidateHref`. By
default `necessity-benchmark.py` uses `https://candidate.hulk/x/` — a distinct
host — and `scan-necessary.sh` defaults to the site URL itself. Fixtures 02/08/10
gate their chain on `!scriptUrl.startsWith(window.location.origin)`, so a
same-origin carrier makes the gate false and the chain dies at branch 1. Pass
`--candidate-href <url>` to either driver to override:

```sh
./tasks/dom-clobbering-site-scan/scan-necessary.sh 8080 8899 \
  --candidate-href https://candidate.hulk/x/
python3 tasks/dom-clobbering-site-scan/necessity-benchmark.py \
  --mode stripped --candidate-href https://other.example/ --output-dir /tmp/nec
```

The benchmark's sink server answers any path, so the carrier resolves
regardless of host.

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

### Shape-selecting grammar and the concatenation control (2026-12-27)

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

The recorded verdict was `chain`. Removing each source separately changed
the three-source signature but left one tainted flow each time. This passes
the multi-source regression check and counts as a false positive for
control-flow gating. See the [scorecard](evaluation/scorecard.md).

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
None of the ten reaches `chain`. These counts do not distinguish dataset
effects from detector limitations.

**Cross-origin candidate carrier and the `document.scripts` shape.** Two changes
moved the stripped tally to `chain 0, single-gadget 7, no-chain 0, no-flow 3`:

- *Cross-origin carriers.* The synthesized carriers pointed at `baseUrl.href`
  (the site's own origin), so fixtures 02/08/10 — which gate on
  `!scriptUrl.startsWith(window.location.origin)` — died at branch 1. The
  default carrier host is now `https://candidate.hulk/x/` (`--candidate-href`).
- *Two-carrier `document.scripts` shape.* `document.scripts` resolves through
  the document's *named element collection* only when **≥2** elements share the
  name; with one, the IDL `HTMLCollection` (script elements only) wins and the
  page's own inline script stays the last member. `candidateFor` now emits two
  `<img name=N>` carriers whenever any read chain on a `document`-rooted name
  ends in `length` (the shape is selected by the read, not a hardcoded name
  list). chain_08 moved `no-flow` → `single-gadget` with a real flow
  (`SOURCE-FROM-WINDOW → SINK-TO-FUNCTION`, `seaInline` necessary).

chain_09 was `no-flow` in that run, and this was a **strip artifact, not a
grammar gap**: `strip_payload` removed the region between `<body>` and the first
`<script>`, which contains `<div id="cusdis-comments">` — the element the sink
writes into. `container = getElementById("cusdis-comments")` was then `null`, so
`checkTaintAtSinkInvokeFun`'s `isDOMElement(base)` failed and `insertAdjacentHTML`
recorded no flow. The report carried 0 coverage gaps, so the negative was
*conclusive*: the grammar satisfied every read (`commentTemplate.dataset.html`
resolves), the sink simply had no DOM element to write into. A direct Playwright
probe with the div present reached the sink and printed
`Injecting custom template: <b>TPL</b>`. The rewritten `strip_payload` walks the
payload region and drops only the `<img|form|a>` gadgets carrying `name=`/`id=`,
keeping comments and benign containers, so the re-run records chain_09 as a
**valid** `single-gadget` experiment (`commentTemplate` necessary); the stripped
tally is now `chain 0, single-gadget 8, no-chain 0, no-flow 2`. The superseded
invalid run is preserved under `reports/prev-stripped/`.

Seeded tally under the cross-origin carrier: `chain 0, single-gadget 0, no-chain
7, no-flow 3` (baseline flows 14, full-set flows 10). The three `no-flow`
fixtures (02, 09, 10) lose their baseline flow in the full-set round because the
injected markup displaces the fixture's own payload; 09 and 10 each carry a
single `dataset.*` coverage gap, so they are inconclusive rather than conclusive
negatives. **This was a regression, since fixed:** those fixtures supply
`currentScript` as `<img name="currentScript">` (a `name`, not an `id`), and
`namesSuppliedByPage` collected only `id`, so the scanner injected a second
`currentScript` carrier and the named access collapsed to an `HTMLCollection`.
The fix collects both attributes; the re-run restores `chain 0, single-gadget 0,
no-chain 10, no-flow 0` with **14/14 baseline-to-full-set flows**
(`evaluation/2026-12-27-grammar/seeded-summary.json`). See
[PHASE-0-REVIEW.md §9](evaluation/PHASE-0-REVIEW.md).

## Limitations

- Necessity proves a read must occur for the flow to be recorded. It does not
  prove one read *controls* the next; the gating claim still needs source
  inspection.
- The candidate grammar is now **shape-selecting** (TASKS 0.2): reflected IDL
  reads stay on an `<a id name href>` anchor, one-level reads `N.prop` become a
  single `<form id=N>` with named controls, two-level reads `N.a.b` become two
  same-id `<form id=N>` (collection named access), `dataset.*` reads become an
  `<i id=N data-leaf>` carrier, and `document`-rooted names read as a collection
  (a `.length` chain) become **two** `<img name=N>` carriers so the last member's
  `.src` is the carrier's. A `document`-rooted name read as a *value*
  (`document.currentScript`) becomes a **single** `<img name=N src=… data-…>`
  carrier — the webpack/mavo/mathjax primitive — and the candidate pool is
  seeded from `documentRootedValueNames` so the shape is actually selected.
  Method calls are excluded: an element named `createElement` shadows the IDL
  method and stops the page before its sink. Still not synthesized: the `cid:`
  *emitter* (the attribute-value context is exercised through `candidateHref`).
- `strip_payload` removes the clobbering gadgets between `<body>` and the first
  `<script>` but keeps comments and benign containers, so application scaffolding
  the sink needs (chain_09's `<div id="cusdis-comments">`) survives. The earlier
  version removed the whole region, deleting that container and recording an
  *invalid* experiment; the rewrite drops only the `<img|form|a>` elements that
  carry `name=`/`id=`, so chain_09 is now a valid `single-gadget` experiment.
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

The [scorecard](evaluation/scorecard.md) separates raw verdicts, coverage gaps,
inconclusive rows and retrospective controls. Neither ten-page benchmark
recorded a chain, and the benchmark dataset carries positive labels only, so
`FP/(FP+TN)` has a zero denominator there. The **case suite** now supplies the
negatives: `cases/dom-clobbering/` holds ten payload-free positives (one per
clobbering sink, the branch-gated chain, the attribute-value `cid:` context, and
the document-rooted `currentScript` primitive) and eight negatives, and
`cases/run-cases.py --summary` emits
`evaluation/2026-12-27-grammar/cases-summary.json` with the confusion matrix
(`tp 10, fp 0, fn 0, tn 8`) and a **false-positive rate of 0.0** (denominator 8,
Wilson 95% CI [0.000, 0.324]; n = 18, so the rate does not estimate a
population). The offline tests
(`python3 -m unittest discover -s evaluation -p 'test_*.py'`, 39 tests)
cover reporting, archived evidence, the Wilson intervals, the assertion
that the case-suite FPR is computable, and the candidate-seeding rules
(document-rooted names reach the pool and produce the img carrier; a
window-rooted fixture keeps the form shape).

The full Phase 0 completion report — classification definitions, ground-truth
methodology, confusion matrices, FP/FN analysis, validity determinations,
regression analysis, and the pass/fail decision — is in
[PHASE-0-REVIEW.md](evaluation/PHASE-0-REVIEW.md). **Decision: fail.** The
implementation behaves as programmed, but ground-truth accuracy and research
support remain unresolved: no dataset fixture reaches `chain`, and nine of the
ten synthetic `chain` verdicts are multi-source data flows with unconditional
reads, not control-flow-dependent chains.

**Seeded-mode regression fixed.** The cross-origin run had dropped chain_02/09/10
to `no-flow` (10/14 flows) because those fixtures supply `currentScript` as
`<img name="currentScript">` — a `name`, not an `id` — and `namesSuppliedByPage`
collected only `id`, so the scanner injected a second `currentScript` carrier
and the named access collapsed to an `HTMLCollection`. The fix collects both
attributes; the re-run restores **14/14 flows and 10/10 `no-chain`**
(`evaluation/2026-12-27-grammar/seeded-summary.json`). Raw reports for every
run are archived under `evaluation/2026-12-27-grammar/reports/`, and
`regenerate.py` rebuilds the quality tables without `/tmp`.

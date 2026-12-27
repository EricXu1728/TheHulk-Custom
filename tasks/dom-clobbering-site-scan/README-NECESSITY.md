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

## Limitations

- Necessity proves a read must occur for the flow to be recorded. It does not
  prove one read *controls* the next; the gating claim still needs source
  inspection.
- The candidate grammar is `<a id name href>` only. Nested forms,
  `HTMLCollection` shapes, `<img name="currentScript">`, `data-*` carriers, and
  the `cid:` scheme are not synthesized.
- Each fixture costs `2 + k` browser runs, where `k` is the observed property
  count. A full 10-fixture pass takes roughly 15 minutes per mode.
- Hulk's proxy caches instrumented JavaScript keyed by `host:port`. Reusing a
  port after editing a page serves stale code; use a fresh port.
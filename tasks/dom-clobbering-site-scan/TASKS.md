# Task list: case suites and scope expansion

Start with the [evaluation checklist](EVALUATION.md). It tracks the December 27
evidence, open acceptance questions, and reporting tests separately from the
development roadmap below.

Working plan for hardening the chain detector, then widening it from
DOM-clobbering-only to mixed-vulnerability chains.

## Guiding principle

Every vulnerability class gets the same treatment before the next one is added:

1. Write **positive** cases (must be detected) and **negative** cases (must not).
2. Run the case suite; fix the detector until both pass.
3. Write **mixed** cases that combine the new class with every class added so
   far. A single class alone may not reach the sink; the mix should.
4. Only then move to the next class.

A class is "robust" when its own suite is green **and** every earlier suite is
still green (no regressions).

---

## Case-suite conventions

Adopt these for every suite. They exist because the first round of results
showed the old benchmark could not tell a chain from a coincidence.

- **`pos/`** — expected `chain` (or the class-specific positive verdict).
- **`neg/`** — expected `no-chain`, `no-flow`, or `single-gadget`. Each negative
  case must state *which* verdict it expects and why.
- **`mixed/`** — two or more classes; expected `chain` with a multi-class
  `chain` field.
- Every case is **payload-free by default**. The fixture must not ship its own
  clobbering payload, or the scanner gets credit for markup it did not write.
  This is the lesson of the 2026-12-26 run.
- Every case records an **expected chain** (ordered property/source names) so
  the report can be compared structurally, not just counted.
- Every case is runnable through the existing driver:
  `scan-necessary.sh <url> 8899` and `necessity-benchmark.py --dataset <dir>`.

### Directory layout

```text
tasks/dom-clobbering-site-scan/cases/
  dom-clobbering/
    pos/  neg/  mixed/
  prototype-pollution/
    pos/  neg/  mixed/
  script-gadgets/
---

## Phase 0 — Harden DOM-clobbering chain detection

Goal: make the existing detector trustworthy on cases it was built for, before
adding any new class. This is the prerequisite for everything below.

### 0.1 Fix the injection-timing blocker (highest priority)

- [x] Inject candidate markup **before the first executable `<script>`** instead
      of via a Playwright init script.
      - Done via `page.route` in `callbacks/import-fragment-anchors.js`,
        inserting after `<body>`. Driven by `HULK_INJECT_MARKUP`; the
        `[HULK-INJECT]` probes are gated behind `HULK_INJECT_DEBUG=1`.
      - Route rewriting and the Jalangi init script coexist fine.
- [ ] **Acceptance:** `tests/chain-page-nopayload.html` reaches its sink with
      `stageC` resolving to the anchor, and `script.src` carrying the anchor's
      `href` rather than `/local/`.
      - **NOT MET on the literal criterion** (see
        [evaluation/review.md](evaluation/review.md), "Phase 0.1 acceptance
        review"). Under the shape-selecting grammar (0.2) the `stageC.path`
        read *is* now satisfiable — the form shape supplies it and the gap
        closes — but the verdict is `no-chain`, not `chain`: the fixture's own
        default `{path:"/local/"}` already yields the identical flow signature,
        so the injected anchor is redundant. The literal criterion ("`script.src`
        carrying the anchor's `href` rather than `/local/`") stays open pending
        a case where the injected value is load-bearing;
        `tests/chain-page-concat.html` reaches `chain`.
      - `tests/chain-page-nopayload-reflected.html` (reading `stageC.href`)
        satisfies the acceptance criterion exactly and yields
        `single-gadget` with `stageC` NECESSARY — recorded as a separate
        entry, not as satisfaction of the original fixture's criterion.
- [x] Report unsatisfiable reads as coverage gaps rather than silent `no-flow`.
      - The scanner extracts each candidate's read properties from the page
        source, probes their resolved type in the live page, and writes
        `clobberResolution.json` per round. `undefined` reads become
        `coverageGaps` entries and appear in `verdictReason`.
- [x] Re-run both modes over `data/multi-gadget-chains` and record whether
      `stripped` moves off `no-flow`.
      - Done 2026-12-27 with the working-tree scanner (`namesSuppliedByPage`
        + `skippedSupplied`). Seeded (`/tmp/nec-seeded-4`, preserved as
        `evaluation/2026-12-27-rerun/seeded-summary.json`): 10/10 `no-chain`,
        baseline flows restored — the expected seeded outcome now that
        injected anchors no longer displace the fixtures' own payload shapes.
      - Stripped (`/tmp/nec-stripped-4`, preserved as
        `evaluation/2026-12-27-rerun/stripped-summary.json`): unchanged —
        chain_06 `single-gadget`, nine `no-flow`, of which six carry
        coverage gaps (inconclusive). `stripped` does **not** move off
        `no-flow`; that is TASKS 0.2 (grammar expansion) work, not a
        regression.

### 0.2 Expand the candidate grammar

The grammar was `<a id name href>` only. It is now a **shape-selecting** grammar:
`candidateFor(name, readInfo)` inspects the dotted read chains the page makes on
each candidate name (parsed from source by `propertyReads`, which also tracks
`var cfg = window.X` aliases) and synthesizes the element shape that satisfies
them. The shape choice is recorded per necessary name in `report.shapes`.

- [x] Two same-id elements → `HTMLCollection` with a named member.
      - `formFor` emits two same-id `<form id=N>` for a two-level read `N.a.b`:
        the first is named with the intermediate segment, the leaf is carried as
        `data-<leaf>`. Collection named access cannot see nested controls, so the
        two-form shape is required.
- [x] Nested form clobbering for `a.b.c` (two `<form id>`s, one named, one
      control).
      - Same shape as above; the leaf rides on a `data-*` attribute because the
        named form's own named access would be shadowed by a nested control.
- [x] Single-form clobbering for `a.b`.
      - `formFor` emits one `<form id=N>` with named `<input>` controls for each
        `N.prop` read. Verified: `chain-page-concat.html` produces
        `shapes: {stageA: form, stageB: form, stageC: form}`.
- [x] `data-*` attributes as raw-code carriers for `eval`/`Function`/
      `insertAdjacentHTML`/`script.textContent`.
      - `dataCarrierFor` emits `<i id=N data-leaf=…>` for `dataset.*` reads;
        `leafIsReflected` treats any `data-*` leaf as anchor-answerable.
- [x] Element-type selection driven by the observed read (e.g. a `.src` read
      implies an anchor or image, not a form).
      - `ANCHOR_REFLECTED_PROPS` + `leafIsReflected` + `anchorSatisfiesTwoLevel`
        keep reflected IDL reads (`href`, `protocol`, `dataset`, …) on the anchor
        shape; only non-reflected reads escalate to a form. Mixed reads emit both
        an anchor and a form.
- [x] `<img name="currentScript">` (the webpack/mavo/mathjax primitive).
      - Landed. `candidateFor` emits a single `<img name=N src=… data-…>` for a
        `document`-rooted name whose read is a *value* read (`needsImgShape`),
        and two carriers when any read chain ends in `length` (the collection
        shape, chain_08). What was missing was **candidate seeding**: the name
        never entered the candidate pool, so the shape was never selected. The
        pool now has a third source, `documentRootedValueNames(pageSource)`,
        alongside `baseline.observed` and `sourceNames`. `sourceReadNames`
        misses document-rooted reads because the read's base is the host object
        `document` and a local alias (`var cs = document.currentScript`) shadows
        the name.
      - **Method calls are excluded** (`documentRootedValueNames`): a name read
        only through `document.X(...)` is an IDL method, and an element sharing
        its name shadows the method — `var script =
        document.createElement("script")` then throws `is not a function` and
        the rest of the page never runs. Without this filter the first attempt
        injected `<img name="createElement">` into *every* fixture that called
        `document.createElement`, and the whole case suite collapsed to
        `no-flow` (the window sources still recorded, but `clobberableSinks`
        was empty). The runtime draws the same line (`isFunction(val)` in
        `taint-sources.js`).
      - Verified by `cases/dom-clobbering/pos/chain-page-currentscript.html`:
        verdict `chain`, `shapes: {currentScript: img, stageB: form, stageC:
        form}`, `currentScript` NECESSARY (0/1 flows survive its removal), and
        the carrier is `<img name="currentScript" src=… data-dataset=…
        data-mode=… data-path=…>`. Offline regression:
        `test_audit.test_document_rooted_seeding_reaches_candidate_pool` and
        `test_window_seeded_fixture_still_uses_forms`.
- [x] `<img name="scripts">` for `document.scripts[len-1].src`.
      - Done via the two-carrier emission in `candidateFor`. `document.scripts`
        resolves through the document's *named element collection* only when
        **≥2** elements share the name; with one, the IDL `HTMLCollection`
        (script elements only) wins and the page's own inline script stays the
        last member, so a single carrier never reaches the sink. The shape is
        chosen by "is this name read through `document`"
        (`documentRootedNames`/`needsImgShape`) plus "is it read as a
        collection" (a `.length` chain), not a hardcoded name list: when any
        read chain on the name ends in `length`, `candidateFor` emits **two**
        `<img name=N>` carriers, and the last member's `.src` is the carrier's.
        Verified by probe (2×`<img name="scripts">` → `document.scripts` =
        `[IMG, IMG]`; 2×`<script name="scripts">` → length 3, last is the page
        script with `src=""`). chain_08 moved `no-flow` → `single-gadget` with a
        real flow (`SOURCE-FROM-WINDOW → SINK-TO-FUNCTION`, `seaInline`
        necessary).
- [x] `cid:` opaque scheme for the `innerHTML` quote-breakout case.
      - Landed as a case, not as a new emitter: `cid:` is a *carrier value*
        concern, and the scanner's carrier value is `candidateHref`. The case
        `cases/dom-clobbering/pos/chain-page-cid-breakout.html` exercises the
        shape it was written for — a sink value that must survive an
        *attribute-value* context (`innerHTML` writing a `src="…"` attribute) —
        and records verdict `chain` with `stageA, stageB, stageC` all necessary
        (`shapes: {stageA/B/C: form}`), chain order `stageC@121 → stageA@161 →
        stageB@225`. The quote semantics of the `cid:` scheme itself are the
        fixture payload's concern and are recorded as a design note in the
        expectation, not as a scanner claim. A distinct `cid:` emitter remains
        unimplemented; no case needs one yet.

**Cross-origin candidate carrier.** The synthesized carriers point at
`candidateHref`, which defaults to `baseUrl.href` — the site's own origin.
Fixtures 02/08/10 gate their chain on
`!scriptUrl.startsWith(window.location.origin)`, so the gate was always false
and the chain died at branch 1. `scan-necessary.sh --candidate-href <url>`
(forwarded as `HULK_CANDIDATE_HREF`) and `necessity-benchmark.py
--candidate-href <url>` (default `https://candidate.hulk/x/`) move the carrier
to a distinct host. The sink server answers any path, so the carrier resolves
regardless. This is what unblocks chain_08's flow.

**Partial acceptance.** The concat fixture passes its signature regression.
Its unconditional reads make the verdict a false positive for the gated
research definition. See [review](evaluation/scorecard.md).

**Candidate sourcing fix:** the candidate set is now seeded from the page
source's reads (`sourceReadNames`), unioned with the baseline's observed
window/document reads. The baseline alone is insufficient for payload-free pages
whose defaults are object literals (`window.stageA = window.stageA || {…}`),
which record no window-property source at baseline.

**Local-shadowing candidate fix:** `sourceReadNames` excludes `var/let/const`-
declared names from the *bare* read pass. A local shadows any global of the same
name, so a bare `X.y` read is a read on the local, not on a clobberable global;
injecting a shape for a local displaced the fixture's own payload and broke the
seeded control (chain_02 `no-chain` → `no-flow`). `window.X` reads still reach
the global, and a local assigned from a global (`var config = window.X`) is
covered by the windowed pass plus `propertyReads`' alias pass. This restores
the seeded benchmark to 10/10 `no-chain` (14/14 flows) without changing the
stripped tally. See
[evaluation/2026-12-27-grammar/provenance.md](evaluation/2026-12-27-grammar/provenance.md).

**`propertyReads` rooting fix:** chains are rooted at the first segment naming a
candidate, and the property read on the root is the segment immediately after it
— falling back to the regex's separate `prop` capture when the candidate is the
last segment of the chain group. The previous `rest[0]`-only logic added
`undefined` (serialised as a spurious `null` property read) for reads like
`head.appendChild`.

### 0.3 Positive cases

- [x] One `pos/` case per sink category already instrumented: `script.src`,
      `eval`, `innerHTML`, `document.write`, `Function`,
      `insertAdjacentHTML`, `script.textContent`.
      - Landed as `cases/dom-clobbering/pos/chain-page-{concat,eval,function,
        innerhtml,document-write,insertadjacenthtml,script-text}.html`, each
        expected `chain` with `stageA, stageB, stageC` necessary. The
        `innerHTML` and `insertAdjacentHTML` cases declare their container
        `<div>` before the script so `getElementById` resolves at sink time.
        All seven pass under `cases/run-cases.py`.
- [x] One `pos/` case per clobbering primitive in 0.2.
      - The form shape (single-form `a.b` clobbering) is exercised by every
        `pos/` case (`shapes: {stageA/B/C: form}`); the `data-*` raw-code carrier
        is exercised by the `eval`/`Function`/`insertAdjacentHTML`/
        `script.textContent` cases. The `<img name="currentScript">` shape is
        exercised by `pos/chain-page-currentscript.html` (`shapes:
        {currentScript: img}`, the img carrier NECESSARY) and the attribute-value
        (`cid:`) context by `pos/chain-page-cid-breakout.html`. The two-carrier
        `<img name="scripts">` collection shape is exercised by the dataset
        fixture chain_08 (stripped `single-gadget`), not by a `pos/` case.
- [x] Two- and three-stage gated chains, each stage necessary.
      - Every `pos/` case is a three-stage chain with all three stages
        necessary.
- [x] A case where the chain is only reachable through a **branch** (the
      original research claim), to prove gating is detected.
      - Landed as `cases/dom-clobbering/pos/chain-page-gated.html`: each stage's
        read sits inside a branch opened by the previous stage
        (`stageA.enabled` gates `stageB`'s read, `stageB.active` gates `stageC`'s
        read), with falsy string defaults so an injected carrier is what opens
        both branches. Verdict `chain`, all three necessary. This is the first
        fixture intended to satisfy the *control-flow-dependent* definition, not
        just the implementation one. (The recorded chain order is
        `stageC, stageB, stageA` — the instrumented source locations of the
        sink-value taint reads, not the gate order; the expectation records the
        observed order.)

### 0.4 Negative cases

Each must fail for a *stated* reason.

- [x] **Independent observations** — A, B, C each reach unrelated operations;
      only C reaches the sink. Expected `single-gadget`. This is the exact
      structure the old criterion could not distinguish.
      - Landed as `cases/dom-clobbering/neg/chain-page-nopayload-reflected.html`
        (expect `single-gadget`, `stageC` necessary, `shapes: {stageC: a}`) and
        `cases/dom-clobbering/neg/chain-page-nopayload.html` (expect `no-chain`:
        the three stages gate on truthiness only and the sink value is satisfied
        by the fixture's own default, so nothing is necessary). Each carries a
        `<stem>.expected.json` with a written `why`, and a `mode=cases` row in
        `evaluation/labels.csv` (`expected=negative`). Both pass under
        `cases/run-cases.py`; together with the `pos/` concat case they give the
        suite a non-zero negative denominator, so the false-positive rate is
        computable (currently 0.0 — see `evaluation/2026-12-27-grammar/cases-summary.json`).
- [x] **Necessary-but-ungated** — all three necessary, but no control-flow
      dependency between them. Expected `chain` with a note that gating is
      unproven; documents the criterion's limit.
      - Landed as `cases/dom-clobbering/pos/chain-page-concat.html` (and the six
        sink cases): all three stages necessary, but the reads are unconditional,
        so gating is unproven. The expectation's `why` records this; the
        retrospective review counts them as false positives for gated
        reachability. (`chain-page-gated.html` is the gated counterpart.)
- [x] **Sanitized source** — value passes through escaping/`parseInt` before the
      sink. Expected `no-flow`.
      - Landed as `cases/dom-clobbering/neg/chain-page-sanitized.html` (expect
        `no-flow`: the sanitizer discards the clobbered value before the sink).
- [x] **Infeasible branch** — the gate's condition can never be satisfied by any
      candidate. Expected `no-flow`.
      - Landed as `cases/dom-clobbering/neg/chain-page-infeasible.html` (expect
        `no-flow`: the gate condition is never satisfiable by any synthesized
        candidate).
- [x] **Wrong element type** — the read needs a nested property an anchor cannot
      supply. Expected `no-chain`.
      - Landed as `cases/dom-clobbering/neg/chain-page-wrongtype.html` (expect
        `no-flow`: the page supplies a `<span>` for the name, so the read
        resolves to `undefined` and no taint reaches the sink).
- [x] **Sink not instrumented** — flow reaches a sink outside the current rules.
      Expected `no-flow`, and should be listed as a coverage gap, not a miss.
      - Landed as `cases/dom-clobbering/neg/chain-page-unsinked.html` (expect
        `no-flow`: the flow reaches `String.replace`, which is not an
        instrumented sink).
- [x] **Dead code** — the gadget exists but its function is never called.
      Expected `no-flow`.
      - Landed as `cases/dom-clobbering/neg/chain-page-deadcode.html` (expect
        `no-flow`: the gadget function is never called, so the sink never runs).
- [x] **Ordering regression** — payload after script (the original bug). Expected
      `no-flow` until 0.1 lands.
      - Landed as `cases/dom-clobbering/neg/chain-page-ordering.html`. The
        ordering bug now surfaces as a *collision* rather than a clean negative:
        the page's trailing `<a id="stageC">` collides with the scanner's
        injected form, making `stageC` an `HTMLCollection` with a `stageC.path`
        coverage gap, so the verdict is `single-gadget` (recorded in the
        expectation with the gap), not `no-flow`.

### 0.5 Verify no regressions

- [x] Original `scan.sh` still reports its 10/10 attributed flows.
      - Confirmed from the archived `output/LOCAL-SITE-SCAN-12-22-*` runs: every
        one of the ten `data/multi-gadget-chains` fixtures recorded ≥1 taint flow
        (chain_01 4, chain_02 4, chain_03 2, chain_04 2, chain_05 6, chain_06 2,
        chain_07 2, chain_08 2, chain_09 2, chain_10 2). The association
        criterion is unchanged by the necessity work.
- [x] `necessity-benchmark.py --mode seeded` still reports 10/10 `no-chain`
      (the fixtures' payloads make every anchor redundant).
      - Confirmed on the post-fix run
        (`evaluation/2026-12-27-grammar/seeded-summary.json`): 10/10 `no-chain`,
        14/14 baseline-to-full-set flows. The cross-origin run had dropped
        chain_02/09/10 to `no-flow` (10/14 flows) because `namesSuppliedByPage`
        collected only `id` attributes; the `id`+`name` fix restores the control.
        See [PHASE-0-REVIEW.md §9](evaluation/PHASE-0-REVIEW.md).
- [x] Record both numbers in `cases/README.md` as the baseline.
      - Done: `cases/README.md` "Baseline numbers (TASKS 0.5)" and "Cross-origin
        candidate run (current baseline)" carry both numbers.

### 0.6 Strengthen the criterion (optional, if 0.3–0.4 expose gaps)

- [ ] Distinguish *necessity* from *gating* explicitly: after establishing a
      necessary set, test whether removing the **earlier** stage changes whether
      the **later** source is read at all.
- [ ] Emit a `chain` graph (vertices = source reads with locations, edges =
      proven dependencies) rather than a flat ordered list.

**Exit criteria for Phase 0:** all `pos/` detected, all `neg/` correctly
rejected, and the two baseline numbers above recorded.

**Phase 0 decision (2026-12-28): FAIL.** Every mandatory 0.1–0.5 item is
complete and the case suite is green (18 pass, 0 fail, 1 skip; `tp 10, fp 0,
fn 0, tn 8`, FPR 0.0 on a denominator of 8). The exit criteria are met on the
*implementation* question. Phase 0 still fails because the two questions the
rules refuse to conflate are not both answered: the research benchmark records
**zero** `chain` verdicts on `data/multi-gadget-chains` (recall 0/10 seeded,
0/9 stripped) and carries **no independent negatives**, so its FPR is N/A; and
the only fixtures that satisfy the control-flow definition are synthetic
(`chain-page-gated.html`), with the gating established by source reading rather
than by ablation. See [PHASE-0-REVIEW.md §12](evaluation/PHASE-0-REVIEW.md).
    pos/  neg/  mixed/
  attribute-injection/
    pos/  neg/  mixed/
  dom-xss/
    pos/  neg/  mixed/
  README.md          <- per-class expectations and known gaps
```
---

## Phase 1 — Prototype pollution

First new class. Nothing exists for it today: the runtime has no pollution
source or sink, and `__proto__` appears only inside `libs/`.

### 1.1 Instrumentation

- [ ] Add a pollution **source**: a read whose value originates from a merged
      user-controlled object (`SOURCE-FROM-POLLUTION`, or reuse of
      `SOURCE-FROM-BROWSER-API`).
- [ ] Add a pollution **sink**: writes through a merge/extend helper
      (`Object.assign`, `for..in` copy, `$.extend`-style, recursive merge).
- [ ] Decide and document the guard question: does the detector require a
      `hasOwnProperty` guard, or treat an unguarded merge as the gadget?
- [ ] Note the UoPF precedent (Liu, An, Cao, S&P 2024) — it chains *undefined*
      properties in Node template engines. Different primitive and environment;
      cite it and state the difference.

### 1.2 Cases

- [ ] `pos/` — classic pollution: an unguarded merge sets a property that a
      later read consumes, reaching a sink.
- [ ] `pos/` — pollution that matters only through a **default lookup**
      (`config.debug || false`), the DOM-clobbering-shaped analogue.
- [ ] `neg/` — guarded merge (`hasOwnProperty`) blocks the pollution.
- [ ] `neg/` — polluted property is never read. Expected `no-flow`.
- [ ] `neg/` — pollution reaches a non-consequential operation.
      Expected `single-gadget`.
- [ ] `mixed/` — **DOM clobbering → prototype pollution → sink**: a clobbered
      global selects which merge runs, and the polluted value reaches the sink.
- [ ] `mixed/` — **prototype pollution → DOM clobbering → sink**: a polluted
      default changes a branch that decides whether a clobbered read happens.
- [ ] `mixed/` — pollution alone does not reach the sink, clobbering alone does
      not, but the combination does. This is the case that justifies the whole
      scope expansion.

**Exit criteria:** pollution suite green, plus the Phase 0 suites still green.

---

## Phase 2 — Script gadgets

Code-construction gadgets: the value becomes code rather than data.

### 2.1 Instrumentation

- [ ] Confirm and document existing coverage: `SINK-TO-EVAL` (added in commit
      `4b0a3aa`, via a Jalangi hook on the direct-`eval` argument) and
      `SINK-TO-FUNCTION`.
- [ ] Consider `setTimeout`/`setInterval` with a string argument, and
      `new Worker(..., {type:"module"})`, if the cases need them.
- [ ] Distinguish *code* sinks from *URL* sinks in the report, since the
      attacker's goal differs (arbitrary execution vs. origin-controlled load).

### 2.2 Cases

- [ ] `pos/` — tainted string into `eval`.
- [ ] `pos/` — tainted string into `new Function(...)()`.
- [ ] `pos/` — tainted string into `setTimeout`.
- [ ] `neg/` — tainted value into a *numeric* or boolean position (no code
      execution). Expected `no-flow`.
- [ ] `neg/` — `eval` present but its argument untainted.
- [ ] `mixed/` — **DOM clobbering → script gadget**: a clobbered `data-*` carries
      raw code into `eval` (chains 04/08/09/10 already show this shape).
- [ ] `mixed/` — **prototype pollution → script gadget**: a polluted default
      supplies the code string.
- [ ] `mixed/` — **script gadget → DOM clobbering**: executed code reads a
      clobbered global.

**Exit criteria:** script-gadget suite green, all earlier suites green.
---

## Phase 3 — HTML attribute injection

Markup lands inside an attribute value rather than element content.

### 3.1 Instrumentation

- [ ] Enable `SOURCE-FROM-BROWSER-API` and `SOURCE-FROM-DOM-ELEMENT` in
      `taint-tracking.js:52-57` (both are currently `false`), and confirm the
      `blacklistForBrowserAPIs` filter does not swallow the relevant reads.
- [ ] Add sinks for attribute writes: `setAttribute`, and direct property forms
      beyond `src`/`srcdoc` if the cases need them.
- [ ] Document the quoting/escaping question: which attribute contexts allow a
      breakout (`"` vs `'` vs unquoted), and whether the detector models it.

### 3.2 Cases

- [ ] `pos/` — quote breakout from an attribute value into a new attribute.
- [ ] `pos/` — `javascript:` URL in an `href`/`src` attribute sink.
- [ ] `neg/` — value escaped so the quote is neutralized. Expected `no-flow`.
- [ ] `neg/` — attribute context where no breakout is possible.
- [ ] `mixed/` — **DOM clobbering → attribute injection**: a clobbered global
      supplies the attribute value (the `cid:` scheme case in chain 05 is the
      existing example).
- [ ] `mixed/` — **prototype pollution → attribute injection**: a polluted
      default is the attribute value.
- [ ] `mixed/` — **attribute injection → script gadget**: the injected attribute
      carries an event handler or `javascript:` URL that executes code.

**Exit criteria:** attribute-injection suite green, all earlier suites green.

---

## Phase 4 — DOM-based XSS

Location/URL-driven sources reaching a sink without a server round trip.

### 4.1 Instrumentation

- [ ] Confirm `SINK-TO-WINDOW-LOCATION`, `SINK-TO-LOCATION-HREF`, and
      `SINK-TO-DOCUMENT-COOKIE`/`DOMAIN` are enabled and exercised.
- [ ] Add `location.hash`, `location.search`, `document.URL`, and
      `document.referrer` as sources if they are not already tainted.
- [ ] Decide how to treat `document.write` as both a sink and an execution
      vector; document the choice.

### 4.2 Cases

- [ ] `pos/` — `location.hash` into `innerHTML`.
- [ ] `pos/` — `location.search` into `document.write`.
- [ ] `neg/` — location value sanitized before the sink.
- [ ] `neg/` — location read but never reaching a sink.
- [ ] `mixed/` — **DOM clobbering → DOM XSS**: a clobbered global selects the
      branch that reads the location.
- [ ] `mixed/` — **DOM XSS → DOM clobbering**: the location value clobbers or
      selects a named property.
- [ ] `mixed/` — **all four classes**: DOM clobbering gates a merge, the merged
      value selects a branch, the branch reads the location, and the result
      reaches `innerHTML`. This is the capstone case for the scope expansion.

**Exit criteria:** DOM-XSS suite green, all earlier suites green.

---

## Phase 5 — Consolidation

- [ ] One unified runner that executes every suite and reports per-class and
      per-mix pass/fail.
- [ ] Retain artifacts for every run: reports, logs, and a summary JSON. The
      earlier 10/10 patch result survived only in a slide deck; do not repeat
      that.
- [ ] Update `Final Report.tex` and the README with the corrected claim:
      ablation-based necessity, payload-free cases, and the mixed-class results.
- [ ] Write down the honest scope statement: what the candidate grammar can and
      cannot synthesize, and which verdicts are inconclusive rather than
      negative.

---

## Known risks

- **Injection timing** (0.1) blocks payload-free cases. Everything in Phase 0.3
  onward depends on it.
- **Proxy cache** is keyed by `host:port`; reusing a port after editing a page
  serves stale instrumented JS. Use a fresh port per run.
- **Necessity ≠ gating.** Ablation proves a read must occur, not that one read
  controls the next. Keep this limitation visible in every report.
- **Cost.** Each fixture costs `2 + k` browser runs. A full suite across five
  classes will be slow; consider caching or a smaller smoke subset during
  iteration.
- **Sink coverage boundaries.** A `no-flow` verdict may mean "not instrumented"
  rather than "not vulnerable". Always record which.
